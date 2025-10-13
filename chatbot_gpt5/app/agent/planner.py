# app/agent/planner.py
# app/agent/planner.py
import json
from typing import Dict, Any, List, Tuple
from app.llm.ollama_client import OllamaClient
from app.llm.prompts import TABLE_PLAN_SYSTEM
from app.config import settings

def build_plan_context(table_ids: Dict[int, str], cols_by_id: Dict[int, List[str]], fks: Dict[str, List[dict]]) -> str:
    """
    Compact, explicit context containing TABLES, COLUMNS, FK_HINTS.
    If TABLES is non-empty, the planner must produce a plan.
    """
    lines = []
    lines.append("TABLES:")
    for i, name in table_ids.items():
        lines.append(f"- [{i}] {name}")
    lines.append("COLUMNS:")
    for i, cols in cols_by_id.items():
        lines.append(f"- table [{i}] columns: {', '.join(cols)}")
    lines.append("FK_HINTS:")
    for t, rows in fks.items():
        for fk in rows:
            lines.append(f"- {fk['from_table']}({fk['from_cols']}) -> {fk['to_table']}({fk['to_cols']})")
    return "\n".join(lines)

def plan_with_llm(ollama: OllamaClient, user_text: str, ctx: str) -> Dict[str, Any]:
    """
    IMPORTANT: Ollama does NOT support a 'tool' role.
    Provide ctx with a supported role ('assistant') so the model actually sees TABLES/COLUMNS.
    """
    msgs = [
        {"role": "system", "content": TABLE_PLAN_SYSTEM},
        {"role": "assistant", "content": ctx},   # <-- was 'tool'; must be assistant/system
        {"role": "user", "content": user_text},
    ]
    raw = ollama.chat(model=settings.CHAT_MODEL, messages=msgs, temperature=0.0, max_tokens=400).strip()

    # Try strict JSON first
    try:
        plan = json.loads(raw)
        print("PLAN (raw):", plan)
        return plan
    except Exception:
        # Heuristic JSON rescue (handles occasional prose-wrapped JSON)
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                plan = json.loads(raw[start:end+1])
                print("PLAN (rescued):", plan)
                return plan
            except Exception:
                pass
        return {"action": "clarify", "question": "I couldn't parse a plan from the provided TABLES/COLUMNS."}

def replan_once(ollama: OllamaClient, user_text: str, ctx: str) -> Dict[str, Any]:
    # Append a brief reminder; keep roles supported
    reminder = "\n\nREMINDER: The TABLES list above is non-empty. Return action:\"plan\" using ONLY those IDs."
    msgs = [
        {"role": "system", "content": TABLE_PLAN_SYSTEM},
        {"role": "assistant", "content": ctx + reminder},
        {"role": "user", "content": user_text},
    ]
    raw = ollama.chat(model=settings.CHAT_MODEL, messages=msgs, temperature=0.0, max_tokens=400).strip()
    try:
        return json.loads(raw)
    except Exception:
        return {"action": "clarify", "question": "I still couldn't produce a plan from the provided TABLES/COLUMNS."}


def validate_plan(plan: Dict[str, Any], table_ids: Dict[int, str], cols_by_id: Dict[int, List[str]]) -> Tuple[bool, str]:
    """
    Ensure plan references only our IDs and legal columns for those tables.
    Return (ok, reason). The 'reason' now includes table names and sample columns.
    """
    if plan.get("action") == "clarify":
        return True, ""
    id2name = table_ids

    aliases = set()
    for t in plan.get("tables", []):
        tid = t.get("id")
        alias = t.get("alias", "")
        if tid not in id2name:
            return False, f"Unknown table id {tid} (known: {id2name})"
        if alias in aliases:
            return False, f"Duplicate alias '{alias}'"
        aliases.add(alias)

    for s in plan.get("select", []):
        tid = s.get("table_id")
        col = s.get("column", "")
        if tid not in id2name:
            return False, f"Unknown select table id {tid} (known: {id2name})"
        allowed = set(cols_by_id[tid])
        if col not in allowed:
            tname = id2name[tid]
            sample = ", ".join(list(allowed)[:8])
            return False, f"Column '{col}' not in table [{tid}] '{tname}'. Allowed include: {sample}"

    alias2tid = {t["alias"]: t["id"] for t in plan.get("tables", [])}
    for j in plan.get("joins", []):
        la, ra = j.get("left_alias"), j.get("right_alias")
        lc, rc = j.get("on_left",""), j.get("on_right","")
        if la not in alias2tid or ra not in alias2tid:
            return False, f"Join references unknown alias (have: {list(alias2tid)})"
        left_allowed = set(cols_by_id[alias2tid[la]])
        right_allowed = set(cols_by_id[alias2tid[ra]])
        if lc not in left_allowed or rc not in right_allowed:
            return False, f"Join uses unknown columns: {la}.{lc} or {ra}.{rc}"
    return True, ""

def append_semantic_hints(ctx: str, hints: List[tuple[int, str, float, str]]) -> str:
    """
    Append SEMANTIC_HINTS section like:
      - [5].freight (0.73): orders.freight: column of type real (monetary)
    """
    if not hints:
        return ctx
    lines = [ctx, "SEMANTIC_HINTS:"]
    for tid, col, score, desc in hints:
        lines.append(f"- [{tid}].{col} ({score:.2f}): {desc}")
    return "\n".join(lines)

def replan_with_hints_once(ollama: OllamaClient, user_text: str, ctx: str, why: str) -> Dict[str, Any]:
    reminder = "\n\nVALIDATION_FEEDBACK:\n" + why + "\nPlease choose columns only from COLUMNS and SEMANTIC_HINTS.\n"
    msgs = [
        {"role": "system", "content": TABLE_PLAN_SYSTEM},
        {"role": "assistant", "content": ctx + reminder},
        {"role": "user", "content": user_text},
    ]
    raw = ollama.chat(model=settings.CHAT_MODEL, messages=msgs, temperature=0.0, max_tokens=400).strip()
    try:
        return json.loads(raw)
    except Exception:
        return {"action": "clarify", "question": "I couldn't generate a valid plan from the available columns."}
