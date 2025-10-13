# app/semantics/resolver.py
# -------------------------------------------------------------
# PURPOSE:
#   Given a user question and the *current working set* of tables
#   (table_ids + columns), rank which columns are semantically
#   closest to the query using cosine similarity between
#   embeddings.
#
#   This lets the planner see something like:
#       SEMANTIC_HINTS:
#       - [5].freight (0.74): orders.freight: column of type real (monetary)
# -------------------------------------------------------------

from __future__ import annotations
from typing import Dict, List, Tuple
import numpy as np
from sentence_transformers import SentenceTransformer

from app.config import settings
from app.semantics.catalog import load_semantic_catalog


def _cos(a: np.ndarray, b: np.ndarray) -> float:
    """Compute cosine similarity between two vectors."""
    return float(np.dot(a, b))


def topk_columns_for_query(
    query: str,
    table_ids: Dict[int, str],
    cols_by_id: Dict[int, List[str]],
    k: int = 10,
) -> List[Tuple[int, str, float, str]]:
    """
    Return top-k semantically closest columns (within the working set)
    for a given query string.

    Output format:
        [(table_id, column_name, score, description), ...]
    """
    # Load our prebuilt semantic catalog (from semantic_columns.json)
    rows = load_semantic_catalog()

    # Encode the user query to compare it with column embeddings
    model = SentenceTransformer(settings.EMBED_MODEL)
    print(f" Query is : {query} \n")
    q_emb = model.encode(query, normalize_embeddings=True)
    # Example: q_emb will be a numpy array of floats, e.g.
    # array([ 0.0123, -0.0456, 0.0789, ..., 0.0345], dtype=float32)
    # Its shape depends on the embedding model, commonly (384,) or (768,)
    print("q_emb shape:", q_emb.shape)
    print("q_emb sample values:", q_emb[:5])

    # Only allow columns that are in the *current working set*
    allowed = set()
    id2name = table_ids
    for tid, cols in cols_by_id.items():
        tname = id2name[tid]
        for c in cols:
            allowed.add((tname, c))

    # Score columns by cosine similarity
    scored = []
    for r in rows:
        key = (r["table"], r["column"])
        if key not in allowed:
            continue
        score = _cos(q_emb, np.array(r["emb"], dtype=np.float32))
        scored.append((key[0], key[1], score, r["desc"]))

    # Sort by similarity descending
    scored.sort(key=lambda x: x[2], reverse=True)

    # Map table name back to table_id
    name2id = {v: k for k, v in id2name.items()}
    out = []
    # t stands for table, c for column, s for score, d for description
    for t, c, s, d in scored[:k]:
        out.append((name2id[t], c, s, d))

    return out
