from __future__ import annotations
from typing import Dict, Any, List, Tuple
import json, time

from app.llm.ollama_client import OllamaClient
from app.agent.intent import classify_intent
from app.agent.planner_schema import enumerate_working_set
from app.agent.planner import (
    append_semantic_hints,
    build_plan_context,
    plan_with_llm,
    replan_once,
    replan_with_hints_once,
    validate_plan,
)
from app.agent.sql_build import build_sql_from_plan
from app.tools import schema_tool
from app.agent.schema_check import diff_against_catalog
from app.agent.sql_repair import repair_sql_with_feedback
from app.agent.canonicalize import canonicalize_sql_identifiers
from app.agent.clarify_from_diff import build_clarifying_question
from app.config import settings
from app.rag.retriever import Retriever
from app.semantics.resolver import topk_columns_for_query

# ---------------------------
# Small print helpers
# ---------------------------

def _banner(title: str) -> None:
    print("\n" + "=" * 80)
    print(f"{title}")
    print("=" * 80)

def _pp(label: str, obj: Any, maxlen: int | None = None) -> None:
    """
    Pretty-print JSON-ish objects.
    Optionally truncate long multi-line text to keep logs readable.
    """
    try:
        text = json.dumps(obj, indent=2, ensure_ascii=False, default=str)
    except Exception:
        text = str(obj)
    if maxlen and len(text) > maxlen:
        text = text[:maxlen] + " ... [truncated]"
    print(f"{label}: {text}")

def _time_ms(since: float) -> int:
    return int((time.perf_counter() - since) * 1000)


class Step2Policy:
    def __init__(self, retriever: Retriever, ollama: OllamaClient):
        self.retriever = retriever
        self.ollama = ollama

    def handle_turn(self, message: str) -> Dict[str, Any]:
        t0 = time.perf_counter()
        _banner("STEP2 START")
        print(f"USER MESSAGE: {message!r}")

        # 1) Intent classification (cheap)
        t = time.perf_counter()
        intent, reason = classify_intent(self.ollama, message)
        print(f"[1] classify_intent -> intent={intent}, reason={reason!r} ({_time_ms(t)} ms)")

        # 2) SCHEMA_META: answer via tools directly (bypasses planning)
        if intent == "SCHEMA_META":
            t = time.perf_counter()
            tables = schema_tool.list_tables()
            print(f"[2] schema_meta -> list_tables: {len(tables)} tables ({_time_ms(t)} ms)")
            return {
                "type": "schema_meta",
                "answer": f"Tables ({len(tables)}): " + ", ".join(tables),
                "intent_reason": reason,
                "retrieved_context": [],
                "sql_draft": None,
            }

        # 3) Retrieval (to ground the planner)
        t = time.perf_counter()
        hits = self.retriever.search(message, k=settings.TOP_K)
        print(f"[3] retrieval -> {len(hits)} hits ({_time_ms(t)} ms)")
        # Show just the table names + top scores to keep logs tidy
        _pp("[3] hits (table, score)", [(h.get("table"), round(float(h.get("score", 0.0)), 4)) for h in hits])

        # 4) Build planner working set (IDs) from hits + FK neighbors (generic)
        t = time.perf_counter()
        hit_tables = [h.get("table") for h in hits if h.get("table")]
        table_ids, cols_by_id, fks = enumerate_working_set(hit_tables)
        print(f"[4] working_set -> {len(table_ids)} tables ({_time_ms(t)} ms)")
        _pp("      table_ids", table_ids)
        # Print first 5 columns per table to avoid noisy logs
        cols_preview = {tid: cols[:5] + (["..."] if len(cols) > 5 else []) for tid, cols in cols_by_id.items()}
        _pp("      cols_by_id (preview)", cols_preview)

        # 5) Semantic hints (optional, generic; reduces clarifies)
        t = time.perf_counter()
        hints = topk_columns_for_query(message, table_ids, cols_by_id, k=10)
        print(f"[5] semantic_hints -> {len(hints)} items ({_time_ms(t)} ms)")
        _pp("      hints (tid, col, score)", [(tid, col, round(score, 3)) for (tid, col, score, _desc) in hints])

        # 6) Build planner context block and call the planner
        plan_ctx = build_plan_context(table_ids, cols_by_id, fks)
        plan_ctx = append_semantic_hints(plan_ctx, hints)
        _pp("[6] PLAN CONTEXT", plan_ctx, maxlen=2500)  # cap length for logs
        t = time.perf_counter()
        plan = plan_with_llm(self.ollama, message, plan_ctx)
        print(f"[6] plan_with_llm returned in {_time_ms(t)} ms")
        _pp("      PLAN", plan)

        # If the model chickened out even though we provided TABLES, try one gentle nudge
        if plan.get("action") == "clarify" and table_ids:
            t = time.perf_counter()
            plan = replan_once(self.ollama, message, plan_ctx)
            print(f"[6a] replan_once -> {_time_ms(t)} ms")
            _pp("       REPLAN", plan)

        # 7) Validate the plan against IDs and columns
        t = time.perf_counter()
        ok, why = validate_plan(plan, table_ids, cols_by_id)
        print(f"[7] validate_plan -> ok={ok}, why={why!r} ({_time_ms(t)} ms)")

        if not ok:
            # One final auto-replan with validator feedback + same hints
            t = time.perf_counter()
            replan = replan_with_hints_once(self.ollama, message, plan_ctx, why)
            ok2, why2 = validate_plan(replan, table_ids, cols_by_id)
            print(f"[7a] replan_with_hints_once -> ok={ok2}, why={why2!r} ({_time_ms(t)} ms)")
            if ok2 and replan.get("action") == "plan":
                plan = replan
            else:
                _banner("STEP2 CLARIFY (invalid plan)")
                return {
                    "type": "clarify",
                    "answer": f"I produced a plan that referenced unknown items ({why}). Which tables/columns should I use?",
                    "intent_reason": reason,
                    "retrieved_context": hits,
                    "sql_draft": None,
                    "debug": {"plan": plan, "table_ids": table_ids, "cols_by_id": cols_by_id},
                }

        # 8) Deterministically build SQL from the (validated) plan
        t = time.perf_counter()
        sql = build_sql_from_plan(plan, table_ids).strip()
        print(f"[8] build_sql_from_plan -> {_time_ms(t)} ms")
        print("      SQL (raw draft):", sql)

        # 9) Canonicalize small typos (purely deterministic)
        t = time.perf_counter()
        catalog = schema_tool.load_catalog()
        cat_text = (
            schema_tool.format_catalog_readable(catalog)
            if hasattr(schema_tool, "format_catalog_readable")
            else "\n".join([f"- {t}: {', '.join(sorted(cols))}" for t, cols in catalog.items()])
        )
        snap_sql, changes = canonicalize_sql_identifiers(sql, catalog, cutoff=0.88)
        print(f"[9] canonicalize_sql_identifiers -> {_time_ms(t)} ms")
        _pp("      canonicalize changes", changes)
        attempt_sql = snap_sql or sql
        print("      SQL (after canonicalize):", attempt_sql)

        # 10) Validate; if still off, run bounded LLM repair with concrete diffs
        t = time.perf_counter()
        valid = False
        last_diff = None
        for attempt in range(settings.MAX_REPAIR_ATTEMPTS + 1):
            diff = diff_against_catalog(attempt_sql, catalog)
            last_diff = diff
            still_bad = (
                not diff.get("parse_ok")
                or diff.get("missing_tables")
                or diff.get("missing_columns")
                or diff.get("unknown_targets")
            )
            print(f"[10] diff attempt {attempt} -> still_bad={bool(still_bad)}; diff={diff}")
            if not still_bad:
                valid = True
                break
            if attempt == settings.MAX_REPAIR_ATTEMPTS:
                break
            # one repair turn
            attempt_sql = repair_sql_with_feedback(self.ollama, attempt_sql, cat_text, diff)
            attempt_sql = attempt_sql.strip().split("\n\n")[0].strip("` ")
            print(f"      repaired_sql: {attempt_sql}")

        print(f"[10] repair loop total: {_time_ms(t)} ms")

        # 11) If we couldn’t get to a valid statement, ask a targeted clarify
        if not valid:
            question = build_clarifying_question(last_diff, catalog)
            _banner("STEP2 CLARIFY (post-repair)")
            print("Clarify question:", question)
            print(f"TOTAL ELAPSED: {_time_ms(t0)} ms")
            return {
                "type": "clarify",
                "answer": question,
                "intent_reason": reason,
                "retrieved_context": hits,
                "sql_draft": None,
                "debug": {"plan": plan, "table_ids": table_ids, "cols_by_id": cols_by_id, "diff": last_diff},
            }

        # 12) Success — return a draft to be confirmed/executed in Step 3
        _banner("STEP2 SUCCESS")
        print("Final drafted SQL:", attempt_sql)
        print(f"TOTAL ELAPSED: {_time_ms(t0)} ms")

        return {
            "type": "sql_draft",
            "answer": "Drafted SQL (not executed yet).",
            "intent_reason": reason,
            "retrieved_context": hits,
            "sql_draft": attempt_sql,
            "debug": {"plan": plan, "table_ids": table_ids, "cols_by_id": cols_by_id},
        }
