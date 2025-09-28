from __future__ import annotations
from typing import List, Dict, Any
import json
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer
from app.config import settings
from pathlib import Path

DOCS_JSON = Path(settings.VECTOR_DIR) / "docs.json"
INDEX_FILE = Path(settings.VECTOR_DIR) / "faiss.index"

class Retriever:
    def __init__(self):
        if not INDEX_FILE.exists() or not DOCS_JSON.exists():
            raise RuntimeError("Index not found. Hit /admin/reindex first.")
        self.index = faiss.read_index(str(INDEX_FILE))
        with open(DOCS_JSON, "r", encoding="utf-8") as f:
            self.docs = json.load(f)
        self.model = SentenceTransformer(settings.EMBED_MODEL)

    def _normalize(self, v: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(v, axis=1, keepdims=True) + 1e-12
        return v / norms

    def search(self, query: str, k: int = None) -> List[Dict[str, Any]]:
        k = k or settings.TOP_K
        q = self.model.encode([query], convert_to_numpy=True).astype(np.float32)
        q = self._normalize(q)
        scores, idxs = self.index.search(q, k)
        out = []
        for score, idx in zip(scores[0], idxs[0]):
            if idx == -1: continue
            doc = self.docs[idx]
            out.append({"score": float(score), "id": doc["id"], "table": doc.get("table"), "text": doc["text"]})
        return out
