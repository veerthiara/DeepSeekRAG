from fastapi import APIRouter, Query
from app.rag.indexer import build_index
from app.rag.retriever import Retriever

router = APIRouter(prefix="/admin", tags=["admin"])

@router.post("/reindex")
def reindex():
    info = build_index()
    return {"status": "ok", **info}

@router.get("/search")
def search(q: str = Query(..., description="natural language question")):
    r = Retriever()
    hits = r.search(q, k=5)
    # Trim text in response for readability
    for h in hits:
        h["text"] = h["text"][:600] + ("..." if len(h["text"]) > 600 else "")
    return {"query": q, "hits": hits}
