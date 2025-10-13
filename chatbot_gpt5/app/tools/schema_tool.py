from sqlalchemy import create_engine, inspect
from typing import List, Dict, Set
from app.config import settings

def _insp():
    engine = create_engine(settings.DATABASE_URL, future=True)
    return engine, inspect(engine)

def list_tables() -> List[str]:
    engine, insp = _insp()
    try:
        return sorted(insp.get_table_names())
    finally:
        engine.dispose()

def list_columns(table: str) -> List[Dict[str, str]]:
    engine, insp = _insp()
    try:
        cols = insp.get_columns(table)
        return [{"name": c["name"], "type": str(c.get("type")), "nullable": bool(c.get("nullable", True))} for c in cols]
    finally:
        engine.dispose()

def primary_keys(table: str) -> List[str]:
    engine, insp = _insp()
    try:
        return insp.get_pk_constraint(table).get("constrained_columns", []) or []
    finally:
        engine.dispose()

def foreign_keys(table: str) -> List[Dict[str, str]]:
    engine, insp = _insp()
    try:
        out = []
        for fk in insp.get_foreign_keys(table):
            out.append({
                "columns": ",".join(fk.get("constrained_columns", []) or []),
                "referred_table": fk.get("referred_table") or "",
                "referred_columns": ",".join(fk.get("referred_columns", []) or []),
            })
        return out
    finally:
        engine.dispose()

def table_exists(table: str) -> bool:
    engine, insp = _insp()
    try:
        return insp.has_table(table)
    finally:
        engine.dispose()

def describe_table(table: str) -> str:
    cols = list_columns(table)
    pks = primary_keys(table)
    fks = foreign_keys(table)
    col_lines = [f"- {c['name']} {c['type']} (nullable={c['nullable']})" for c in cols] or ["(no columns)"]
    pk_line = f"Primary Key: {', '.join(pks) or '(none)'}"
    if fks:
        fk_lines = [f"- ({fk['columns']}) → {fk['referred_table']}({fk['referred_columns']})" for fk in fks]
        fk_block = "FOREIGN KEYS:\n" + "\n".join(fk_lines)
    else:
        fk_block = "FOREIGN KEYS: (none)"
    return f"TABLE {table}\n{pk_line}\nCOLUMNS:\n" + "\n".join(col_lines) + "\n" + fk_block

def load_catalog() -> dict[str, set[str]]:
    cat: dict[str, set[str]] = {}
    for t in list_tables():
        cat[t] = {c["name"] for c in list_columns(t)}
    return cat

def fk_catalog() -> Dict[str, List[Dict[str, str]]]:
    engine, insp = _insp()
    try:
        out: Dict[str, List[Dict[str, str]]] = {}
        for t in sorted(insp.get_table_names()):
            rows = []
            for fk in insp.get_foreign_keys(t):
                rows.append({
                    "from_table": t,
                    "from_cols": ",".join(fk.get("constrained_columns", []) or []),
                    "to_table": fk.get("referred_table") or "",
                    "to_cols": ",".join(fk.get("referred_columns", []) or []),
                })
            out[t] = rows
        return out
    finally:
        engine.dispose()
