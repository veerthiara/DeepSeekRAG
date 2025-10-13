# app/agent/schema_check.py
# Purpose:
#   Parse SQL with sqlglot (Postgres dialect), resolve table aliases,
#   and verify identifiers against the live catalog:
#     catalog: Dict[str, Set[str]] where keys are LOWERCASE table names
#              and each set contains LOWERCASE column names for that table.
#
#   Output a precise diff:
#     {
#       "parse_ok": bool,
#       "tables": ["orders","order_details"],            # base tables referenced
#       "missing_tables": ["..."],                      # base table names not in catalog
#       "missing_columns": { "orders": ["orderdate"],   # per BASE TABLE (after alias mapping)
#                            "order_details": ["weight"] }
#       "unknown_targets": ["x", "y"]                   # qualifiers that aren't aliases or tables
#     }
#
# Notes:
#   - We read with `read="postgres"` to avoid dialect surprises.
#   - We map alias -> base table using FROM/JOIN nodes.
#   - For unqualified columns (no table/alias), we record them under the
#     special key "" (empty string) so you can decide how to handle them.
#
from typing import Dict, Set, Tuple, List
import sqlglot
from sqlglot import exp

def _lower(s: str | None) -> str:
    return (s or "").strip().strip('"').lower()

def _collect_aliases(ast: exp.Expression) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for t in ast.find_all(exp.Table):
        base = _lower(t.name)
        alias = _lower(t.alias)
        if alias and base:
            out[alias] = base
    return out

def _extract_tables(ast: exp.Expression) -> Set[str]:
    tables: Set[str] = set()
    for t in ast.find_all(exp.Table):
        base = _lower(t.name)
        if base:
            tables.add(base)
    return tables

def _extract_columns_per_target(ast: exp.Expression) -> Dict[str, Set[str]]:
    cols_by_target: Dict[str, Set[str]] = {}
    for c in ast.find_all(exp.Column):
        col = _lower(c.name)
        tgt = _lower(c.table)
        if col:
            cols_by_target.setdefault(tgt, set()).add(col)
    return cols_by_target

def extract_tables_and_columns(sql: str) -> Tuple[Set[str], Dict[str, Set[str]], Dict[str, str]]:
    try:
        ast = sqlglot.parse_one(sql, read="postgres")
    except Exception:
        return set(), {}, {}
    alias_to_table = _collect_aliases(ast)
    tables = _extract_tables(ast)
    cols_by_target = _extract_columns_per_target(ast)
    return tables, cols_by_target, alias_to_table

def diff_against_catalog(sql: str, catalog: Dict[str, Set[str]]) -> Dict[str, object]:
    tables, cols_by_target, alias_to_table = extract_tables_and_columns(sql)
    if not tables and not cols_by_target:
        return {"parse_ok": False, "tables": [], "missing_tables": [], "missing_columns": {}, "unknown_targets": []}

    missing_tables = sorted([t for t in tables if t not in catalog])
    missing_columns: Dict[str, List[str]] = {}
    unknown_targets: Set[str] = set()

    for target, cols in cols_by_target.items():
        if target == "":
            continue
        base = alias_to_table.get(target, target)
        if base not in catalog:
            unknown_targets.add(target)
            continue
        bad = sorted([c for c in cols if c not in catalog[base]])
        if bad:
            missing_columns[base] = bad

    return {
        "parse_ok": True,
        "tables": sorted(tables),
        "missing_tables": missing_tables,
        "missing_columns": missing_columns,
        "unknown_targets": sorted(unknown_targets),
    }
