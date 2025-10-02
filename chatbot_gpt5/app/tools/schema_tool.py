# app/tools/schema_tool.py
# Purpose:
#   Ground-truth access to database schema using SQLAlchemy Inspector.
#   These are SAFE, metadata-only calls (no table scans, no data).
#   The agent can call these to answer "schema meta" questions without guessing.

from __future__ import annotations
from typing import List, Dict
from sqlalchemy import create_engine, inspect
from app.config import settings

def _insp():
    """
    Helper that returns (engine, inspector).
    Caller MUST dispose the engine (we do it inside each function below).
    """
    engine = create_engine(settings.DATABASE_URL, future=True)
    return engine, inspect(engine)

def list_tables() -> List[str]:
    """Return an alphabetized list of all table names in the connected DB."""
    engine, insp = _insp()
    try:
        return sorted(insp.get_table_names())
    finally:
        engine.dispose()

def count_tables() -> int:
    """Return the total number of tables in the DB."""
    return len(list_tables())

def list_columns(table: str) -> List[Dict[str, str]]:
    """
    Return column metadata for a given table.
    Each item: {"name": "col", "type": "INTEGER", "nullable": True/False}
    """
    engine, insp = _insp()
    try:
        cols = insp.get_columns(table)
        out: List[Dict[str, str]] = []
        for c in cols:
            out.append({
                "name": c["name"],
                "type": str(c.get("type")),
                "nullable": bool(c.get("nullable", True)),
            })
        return out
    finally:
        engine.dispose()

def primary_keys(table: str) -> List[str]:
    """Return primary key column names for a table."""
    engine, insp = _insp()
    try:
        pks = insp.get_pk_constraint(table).get("constrained_columns", []) or []
        return pks
    finally:
        engine.dispose()

def foreign_keys(table: str) -> List[Dict[str, str]]:
    """
    Return foreign key info for a table.
    Each item: {"columns": "colA,colB", "referred_table": "t2", "referred_columns": "id"}
    """
    engine, insp = _insp()
    try:
        fks = insp.get_foreign_keys(table)
        out: List[Dict[str, str]] = []
        for fk in fks:
            out.append({
                "columns": ",".join(fk.get("constrained_columns", []) or []),
                "referred_table": fk.get("referred_table") or "",
                "referred_columns": ",".join(fk.get("referred_columns", []) or []),
            })
        return out
    finally:
        engine.dispose()

def table_exists(table: str) -> bool:
    """Return True if the table exists (case-sensitive on most DBs)."""
    engine, insp = _insp()
    try:
        return insp.has_table(table)
    finally:
        engine.dispose()

def describe_table(table: str) -> str:
    """
    Human-readable summary of a table:
      - columns with types + nullability
      - primary keys
      - foreign keys
    """
    cols = list_columns(table)
    pks = primary_keys(table)
    fks = foreign_keys(table)

    col_lines = [f"- {c['name']} {c['type']} (nullable={c['nullable']})" for c in cols] or ["(no columns)"]
    pk_line = f"Primary Key: {', '.join(pks)}" if pks else "Primary Key: (none)"
    if fks:
        fk_lines = [f"- ({fk['columns']}) → {fk['referred_table']}({fk['referred_columns']})" for fk in fks]
        fk_block = "FOREIGN KEYS:\n" + "\n".join(fk_lines)
    else:
        fk_block = "FOREIGN KEYS: (none)"

    return f"TABLE {table}\n{pk_line}\nCOLUMNS:\n" + "\n".join(col_lines) + "\n" + fk_block
