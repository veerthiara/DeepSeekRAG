from fastapi import FastAPI
from api.routers import admin

app = FastAPI(title="RAG SQL Backend - Step 1 (Schema→FAISS)")

app.include_router(admin.router)

@app.get("/health")
def health():
    return {"ok": True}
