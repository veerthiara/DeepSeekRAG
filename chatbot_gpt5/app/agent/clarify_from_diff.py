# app/agent/clarify_from_diff.py
# Purpose:
#   Turn a diff (missing tables/columns) into ONE concise clarifying question.
#   Optionally, propose alternatives based on simple heuristics/synonyms.

from typing import Dict, List, Set

def build_clarifying_question(diff: Dict[str, object], catalog: Dict[str, Set[str]]) -> str:
    mt = diff.get("missing_tables", []) or []
    mc = diff.get("missing_columns", {}) or {}
    ut = diff.get("unknown_targets", []) or []

    if mt:
        return f"I can't find table(s) {', '.join(mt)}. Please confirm the table names."
    if mc:
        parts = [f"{t}.{','.join(cols)}" for t, cols in mc.items()]
        return f"These columns don't exist: {', '.join(parts)}. Which columns should I use?"
    if ut:
        return f"Unknown qualifiers/aliases: {', '.join(ut)}. Which tables/aliases should I reference?"
    return "Some identifiers were unclear. Which exact tables/columns should I use?"
