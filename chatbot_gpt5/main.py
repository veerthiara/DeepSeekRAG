from fastapi import FastAPI
from app.routers import admin
from app.routers import chat
from app.routers import execute

app = FastAPI(title="RAG SQL Backend - Step 2 (LLM wired)")

# Step 1 routes
app.include_router(admin.router)
# Step 2 chat route
app.include_router(chat.router)

# Step 3 execute route
app.include_router(execute.router)

@app.get("/health")
def health():
    return {"ok": True}
