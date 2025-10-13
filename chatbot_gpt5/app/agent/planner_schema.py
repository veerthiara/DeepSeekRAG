# app/agent/planner_schema.py
from __future__ import annotations
from typing import Dict, Set, List, Tuple
from app.tools.schema_tool import load_catalog, fk_catalog
from app.config import settings

# cap how many tables we expose to the planner if retrieval yields nothing
MAX_PLANNER_TABLES = 8

def enumerate_working_set(hit_tables: List[str]) -> Tuple[Dict[int, str], Dict[int, List[str]], Dict[str, List[dict]]]:
    """
    Build a generic working set:
      - seed = tables present in retriever hits
      - include FK neighbors so joins are possible
      - if seed is empty, fall back to first N tables from live catalog (alphabetical)
      - assign IDs alphabetically (per-request; no fixed mapping)
    """
    cat = load_catalog()        # table -> set(columns)
    fks = fk_catalog()          # table -> list of fk dicts

    seed: Set[str] = {t for t in hit_tables if t in cat}

    # if retrieval found nothing, expose a small, safe subset of the catalog
    if not seed:
        for t in sorted(cat.keys())[:MAX_PLANNER_TABLES]:
            seed.add(t)

    # pull FK neighbors (both directions) to allow joins
    for t in list(seed):
        for fk in fks.get(t, []):
            if fk["to_table"] in cat:
                seed.add(fk["to_table"])
        for src, rows in fks.items():
            for fk in rows:
                if fk["to_table"] == t and src in cat:
                    seed.add(src)

    ordered = sorted(seed)
    table_ids: Dict[int, str] = {}
    cols_by_id: Dict[int, List[str]] = {}
    i = 1
    for t in ordered:
        table_ids[i] = t
        cols_by_id[i] = sorted(cat[t])
        i += 1
    return table_ids, cols_by_id, fks
