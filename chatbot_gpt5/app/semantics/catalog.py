# app/semantics/catalog.py
# -------------------------------------------------------------
# PURPOSE:
#   This module creates a semantic catalog of all columns in your
#   database, stores their vector embeddings in a local JSON file
#   (semantic_columns.json), and can load this catalog later for
#   fast semantic search.
#
# WHY:
#   When the user says something like “weight” but your schema only
#   has “freight”, the LLM doesn’t automatically know the relationship.
#   By embedding column *descriptions* once, we can later retrieve
#   columns that are semantically similar to the user query.
# -------------------------------------------------------------

from __future__ import annotations
from typing import List, Dict
import json
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

from app.tools.schema_tool import list_tables, list_columns  # ✅ your schema introspection tool
from app.config import settings

# Where we will store the vectorized catalog
CATALOG_PATH = Path(settings.VECTOR_DIR) / "semantic_columns.json"


def _describe_column(table: str, col: Dict[str, str]) -> str:
    """
    Generate a short description sentence for each column.
    This description is what we embed and later use for similarity search.

    Example:
        products.unit_price -> "products.unit_price: column of type real (monetary)"
    """
    name = col["name"]
    typ = (col.get("type") or "").lower()
    hints = []

    # very light heuristics to enrich description — no hardcoding for specific schemas
    if "date" in name or "time" in name or "date" in typ or "time" in typ:
        hints.append("date/time")
    if "id" in name:
        hints.append("identifier")
    if any(k in name for k in ["qty", "quantity", "count", "number"]):
        hints.append("quantity")
    if any(k in name for k in ["price", "cost", "amount", "total", "charge", "freight"]):
        hints.append("monetary")

    tag = f" ({', '.join(hints)})" if hints else ""
    return f"{table}.{name}: column of type {typ}{tag}"


def build_semantic_catalog(force_rebuild: bool = False) -> List[Dict]:
    """
    Introspect the database schema and build semantic vectors for all columns.
    We store them locally in a JSON file for fast lookup.
    """

    # If we already have a catalog file and don't want to rebuild, just load it
    if CATALOG_PATH.exists() and not force_rebuild:
        with open(CATALOG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)

    model = SentenceTransformer(settings.EMBED_MODEL)
    rows: List[Dict] = []

    # Go through every table and column in your DB
    for t in list_tables():
        for c in list_columns(t):
            desc = _describe_column(t, c)
            print(f"Description of Column: {c} => {desc}. \n")
            emb = model.encode(desc, normalize_embeddings=True).tolist()
            rows.append({
                "table": t,
                "column": c["name"],
                "type": c.get("type", ""),
                "desc": desc,
                "emb": emb,  # vector embedding
            })

    # Save to disk — no need for a vector DB for small schemas
    with open(CATALOG_PATH, "w", encoding="utf-8") as f:
        json.dump(rows, f)

    return rows


def load_semantic_catalog() -> List[Dict]:
    """
    Load the semantic catalog from disk (build if needed).
    This will be used later in query-time column ranking.
    """
    if not CATALOG_PATH.exists():
        return build_semantic_catalog()
    with open(CATALOG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)
