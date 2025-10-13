# app/agent/sql_build.py
from __future__ import annotations
from typing import Dict, Any

def build_sql_from_plan(plan: Dict[str, Any], table_ids: Dict[int, str]) -> str:
    """
    Convert a validated plan into a SQL string deterministically.
    """
    if plan.get("action") == "clarify":
        return ""
    tbls = plan.get("tables", [])
    from_clause = f"{table_ids[tbls[0]['id']]} {tbls[0]['alias']}"
    joins_sql = []
    for t in tbls[1:]:
        joins_sql.append(f"JOIN {table_ids[t['id']]} {t['alias']}")
    for idx, j in enumerate(plan.get("joins", [])):
        joins_sql[idx] += f" ON {j['left_alias']}.{j['on_left']} = {j['right_alias']}.{j['on_right']}"

    select_items = []
    for s in plan.get("select", []):
        a = next(t["alias"] for t in tbls if t["id"] == s["table_id"])
        alias_sql = f" AS {s['alias']}" if s.get("alias") else ""
        select_items.append(f"{a}.{s['column']}{alias_sql}")

    order_sql = ""
    if plan.get("order_by"):
        parts = [f"{o['alias']}.{o['column']} {o.get('direction','ASC')}" for o in plan["order_by"]]
        order_sql = " ORDER BY " + ", ".join(parts)
    limit_sql = f" LIMIT {int(plan['limit'])}" if "limit" in plan else ""

    sql = f"SELECT {', '.join(select_items)}\nFROM {from_clause}\n"
    if joins_sql:
        sql += "\n".join(joins_sql) + "\n"
    sql += order_sql + limit_sql + ";"
    return sql