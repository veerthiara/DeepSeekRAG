from __future__ import annotations
from sqlalchemy import create_engine, inspect
from pathlib import Path
from typing import List, Dict, Any
import json, os
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer
from app.config import settings

DOCS_JSON = Path(settings.VECTOR_DIR) / "docs.json"
INDEX_FILE = Path(settings.VECTOR_DIR) / "faiss.index"
EMB_NPY   = Path(settings.VECTOR_DIR) / "embeddings.npy"

def _schema_docs() -> List[Dict[str, Any]]:
    """Introspect DB and produce small, readable schema chunks."""
    engine = create_engine(settings.DATABASE_URL, future=True)
    insp = inspect(engine)

    docs: List[Dict[str, Any]] = []
    for table in sorted(insp.get_table_names()):
        cols = insp.get_columns(table)
        pks  = insp.get_pk_constraint(table).get("constrained_columns", []) or []
        fks  = insp.get_foreign_keys(table)
        fk_lines = []
        for fk in fks:
            fk_cols = ", ".join(fk.get("constrained_columns", []))
            ref_table = fk.get("referred_table")
            ref_cols  = ", ".join(fk.get("referred_columns", []))
            fk_lines.append(f"- FK: ({fk_cols}) → {ref_table}({ref_cols})")

        col_lines = [f"- {c['name']} {c.get('type')}" for c in cols]
        pk_line = f"Primary Key: {', '.join(pks)}" if pks else "Primary Key: (none)"

        text = (
            f"TABLE {table}\n"
            f"{pk_line}\n"
            "COLUMNS:\n" + "\n".join(col_lines) + "\n" +
            ("FOREIGN KEYS:\n" + "\n".join(fk_lines) if fk_lines else "FOREIGN KEYS: none")
        )
        docs.append({"id": f"schema:{table}", "table": table, "text": text})
    engine.dispose()
    return docs

def _load_embedder() -> SentenceTransformer:
    return SentenceTransformer(settings.EMBED_MODEL)

def _normalize(v: np.ndarray) -> np.ndarray:
    # cosine sim via inner product on L2-normalized vectors
    norms = np.linalg.norm(v, axis=1, keepdims=True) + 1e-12
    return v / norms

def build_index() -> Dict[str, Any]:
    docs = _schema_docs()

    model = _load_embedder()
    texts = [d["text"] for d in docs]
    embs = model.encode(texts, convert_to_numpy=True, show_progress_bar=True)
    embs = _normalize(embs.astype(np.float32))

    d = embs.shape[1]
    index = faiss.IndexFlatIP(d)
    index.add(embs)

    # persist
    faiss.write_index(index, str(INDEX_FILE))
    np.save(EMB_NPY, embs)
    with open(DOCS_JSON, "w", encoding="utf-8") as f:
        json.dump(docs, f, ensure_ascii=False, indent=2)

    return {"docs": len(docs), "dim": d, "index_file": str(INDEX_FILE)}
