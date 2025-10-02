# app/agent/policy.py
from __future__ import annotations
from typing import Dict, Any
from app.llm.ollama_client import OllamaClient
from app.llm.prompts import SQL_SYSTEM, CLARIFY_SYSTEM, pack_context
from app.agent.intent import classify_intent
from app.tools.schema_tool import list_tables
from app.rag.retriever import Retriever
from app.config import settings
from app.agent.schema_meta import plan_schema_meta, exec_schema_meta

class Step2Policy:
    """
    Step-2 orchestrator:
    - Uses retriever for schema-aware context
    - Uses LLM to classify intent
    - For SCHEMA_META: answer with exact tool (no hallucinations)
    - For CLARIFY: ask a minimal follow-up
    - For TEXT_TO_SQL: draft SQL string (execution happens in Step 3)
    """
    def __init__(self, retriever: Retriever, ollama: OllamaClient):
        self.retriever = retriever
        self.ollama = ollama

    def handle_turn(self, message: str) -> Dict[str, Any]:
        # 1) Pull top-k schema/context chunks to anchor the LLM
        hits = self.retriever.search(message, k=settings.TOP_K)

        # 2) Decide what to do next
        intent, reason = classify_intent(self.ollama, message)

        if intent == "SCHEMA_META":
            # NEW: Ask the planner which schema action to take,
            #      then execute the corresponding tool.
            action, args = plan_schema_meta(self.ollama, message)
            answer = exec_schema_meta(action, args)
            return {
                "type": "schema_meta",
                "answer": answer,
                "intent_reason": reason,
                "retrieved_context": hits,
                "sql_draft": None,
                "planned_action": action,
                "planned_args": args,
            }

        if intent == "CLARIFY":
            # Ask exactly one concise question to unblock SQL generation
            ctx = pack_context(hits)
            msgs = [
                {"role": "system", "content": CLARIFY_SYSTEM},
                {"role": "tool", "content": f"SCHEMA CONTEXT:\n{ctx}"},
                {"role": "user", "content": message},
            ]
            q = self.ollama.chat(
                model=settings.CHAT_MODEL,
                messages=msgs,
                temperature=0.3,
                max_tokens=128,
            )
            return {
                "type": "clarify",
                "answer": q.strip(),
                "intent_reason": reason,
                "retrieved_context": hits,
                "sql_draft": None,
            }

        # Default path: TEXT_TO_SQL
        ctx = pack_context(hits)
        msgs = [
            {"role": "system", "content": SQL_SYSTEM},
            {"role": "tool", "content": f"SCHEMA CONTEXT:\n{ctx}"},
            {"role": "user", "content": message},
        ]
        sql = self.ollama.chat(
            model=settings.CHAT_MODEL,
            messages=msgs,
            temperature=settings.TEMPERATURE_SQL,
            max_tokens=256,
        )
        # Belt-and-suspenders: trim accidental extra prose
        sql = sql.strip().split("\n\n")[0].strip("` ")

        return {
            "type": "sql_draft",
            "answer": "Drafted SQL (not executed yet).",
            "intent_reason": reason,
            "retrieved_context": hits,
            "sql_draft": sql,
        }
