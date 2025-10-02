# app/agent/schema_meta.py
# Purpose:
#   Use the LLM to choose ONE schema tool action for a given user message,
#   execute that tool, and return a natural-language answer.
#   Keeps Step 2 flexible for many schema questions (not just "how many tables").

from __future__ import annotations
import json
from typing import Dict, Any, Tuple
from app.llm.ollama_client import OllamaClient
from app.llm.prompts import SCHEMA_META_PLANNER_SYSTEM
from app.config import settings
from app.tools import schema_tool as tool

def plan_schema_meta(ollama: OllamaClient, message: str) -> Tuple[str, Dict[str, Any]]:
    """
    Ask the LLM to emit a JSON plan: {"action": "...", "args": {...}}.
    If parsing fails, fallback to LIST_TABLES (safe default).
    """
    msgs = [
        {"role": "system", "content": SCHEMA_META_PLANNER_SYSTEM},
        {"role": "user", "content": message},
    ]
    raw = ollama.chat(
        model=settings.CLASSIFIER_MODEL,
        messages=msgs,
        temperature=0.0,     # deterministic planner
        max_tokens=200,
    )
    # Try to parse JSON from first non-empty line
    try:
        line = next(l for l in raw.splitlines() if l.strip())
        j = json.loads(line)
        action = j.get("action", "LIST_TABLES")
        args = j.get("args", {}) or {}
        return action, args
    except Exception:
        # If planner misbehaves, default to simple list
        return "LIST_TABLES", {}

def exec_schema_meta(action: str, args: Dict[str, Any]) -> str:
    """
    Dispatch the chosen action to the appropriate tool function and
    format a compact, human-readable answer string.
    """
    action = action.upper()

    if action == "COUNT_TABLES":
        n = tool.count_tables()
        return f"There are {n} tables."

    if action == "LIST_TABLES":
        tables = tool.list_tables()
        return f"Tables ({len(tables)}): " + ", ".join(tables)

    if action == "LIST_COLUMNS":
        table = args.get("table")
        if not table:
            return "Which table's columns should I list?"
        if not tool.table_exists(table):
            return f"Table '{table}' does not exist."
        cols = tool.list_columns(table)
        if not cols:
            return f"Table '{table}' has no columns."
        items = [f"{c['name']} {c['type']}{' NULL' if c['nullable'] else ' NOT NULL'}" for c in cols]
        return f"Columns in {table} ({len(items)}): " + ", ".join(items)

    if action == "PRIMARY_KEYS":
        table = args.get("table")
        if not table:
            return "Which table's primary keys?"
        if not tool.table_exists(table):
            return f"Table '{table}' does not exist."
        pks = tool.primary_keys(table)
        return f"Primary key(s) for {table}: " + (", ".join(pks) if pks else "(none)")

    if action == "FOREIGN_KEYS":
        table = args.get("table")
        if not table:
            return "Which table's foreign keys?"
        if not tool.table_exists(table):
            return f"Table '{table}' does not exist."
        fks = tool.foreign_keys(table)
        if not fks:
            return f"No foreign keys on {table}."
        lines = [f"({fk['columns']}) → {fk['referred_table']}({fk['referred_columns']})" for fk in fks]
        return f"Foreign keys for {table}:\n- " + "\n- ".join(lines)

    if action == "DESCRIBE_TABLE":
        table = args.get("table")
        if not table:
            return "Which table should I describe?"
        if not tool.table_exists(table):
            return f"Table '{table}' does not exist."
        return tool.describe_table(table)

    if action == "TABLE_EXISTS":
        table = args.get("table")
        if not table:
            return "Which table are you checking?"
        exists = tool.table_exists(table)
        return f"Yes, '{table}' exists." if exists else f"No, '{table}' does not exist."

    if action == "CLARIFY":
        # Planner decided we need a single clarifying question (e.g., missing table name)
        q = (args or {}).get("question") or "Could you specify the table name?"
        return q

    # Fallback (planner returned unknown action)
    return "I can list tables, columns, primary/foreign keys, or describe a table. What would you like?"
