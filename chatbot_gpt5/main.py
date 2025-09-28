from fastapi import FastAPI
from app.routers import admin
from app.routers import chat

app = FastAPI(title="RAG SQL Backend - Step 2 (LLM wired)")

# Step 1 routes
app.include_router(admin.router)
# Step 2 chat route
app.include_router(chat.router)

@app.get("/health")
def health():
    return {"ok": True}
