# app/agent/canonicalize.py
# Purpose:
#   Deterministically "snap" unknown table/column identifiers in a SQL string
#   to the closest valid names from the live catalog — BEFORE any LLM repair.
#
# How it works:
#   1) Parse SQL with sqlglot (Postgres dialect).
#   2) Build alias -> base table map.
#   3) For each Table node: if not in catalog, fuzzy-match to a catalog table and rewrite.
#   4) For each Column node: resolve to a base table (via alias). If missing in that table,
#      fuzzy-match to a known column and rewrite.
#   5) Return the rewritten SQL string and a small "changes" report for observability.
#
# Notes:
#   - This is conservative: only rewrites when match ratio >= threshold (default 0.85).
#   - If no match reaches threshold, we leave the identifier unchanged (will be caught later).
#   - This does not change query intent — only identifier spelling.
#
from typing import Dict, Set, Tuple, List
import difflib
import sqlglot
from sqlglot import exp

def _lower(s: str | None) -> str:
    return (s or "").strip().strip('"').lower()

def _best_match(name: str, choices: List[str], cutoff: float = 0.85) -> str | None:
    matches = difflib.get_close_matches(name, choices, n=1, cutoff=cutoff)
    return matches[0] if matches else None

def _collect_aliases(ast: exp.Expression) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for t in ast.find_all(exp.Table):
        base = _lower(t.name)
        alias = _lower(t.alias)
        if alias and base:
            out[alias] = base
    return out

def canonicalize_sql_identifiers(sql: str, catalog: Dict[str, Set[str]], *, cutoff: float = 0.88) -> Tuple[str, List[str]]:
    try:
        ast = sqlglot.parse_one(sql, read="postgres")
    except Exception:
        return sql, []
    report: List[str] = []
    catalog_tables = set(catalog.keys())
    for t in ast.find_all(exp.Table):
        base = _lower(t.name)
        if base and base not in catalog_tables:
            best = _best_match(base, sorted(catalog_tables), cutoff=cutoff)
            if best and best != base:
                t.set("this", exp.to_identifier(best))
                report.append(f"table: {base} -> {best}")
    alias_to_table = _collect_aliases(ast)
    for c in ast.find_all(exp.Column):
        col = _lower(c.name)
        qual = _lower(c.table)
        base = alias_to_table.get(qual, qual) if qual else None
        if base and base in catalog and col not in catalog[base]:
            best = _best_match(col, sorted(catalog[base]), cutoff=cutoff)
            if best and best != col:
                c.set("this", exp.to_identifier(best))
                report.append(f"column: {base}.{col} -> {base}.{best}")
    return ast.sql(dialect="postgres"), report
