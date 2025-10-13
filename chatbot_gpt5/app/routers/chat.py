# app/api/routers/chat.py
from fastapi import APIRouter
import uuid
from app.schemas.chat import ChatTurnIn, ChatTurnOut, Hit
from app.rag.retriever import Retriever
from app.llm.ollama_client import OllamaClient
from app.agent.policy import Step2Policy
from app.services.draft_store import DRAFTS

router = APIRouter(prefix="/chat", tags=["chat"])

@router.post("/turn", response_model=ChatTurnOut)
def chat_turn(payload: ChatTurnIn):
    sid = payload.session_id or str(uuid.uuid4())
    retriever = Retriever()
    ollama = OllamaClient()
    try:
        policy = Step2Policy(retriever, ollama)
        outcome = policy.handle_turn(payload.message)

        # store draft if produced
        if outcome["type"] == "sql_draft" and outcome.get("sql_draft"):
            DRAFTS.put(sid, outcome["sql_draft"])

        hits = [Hit(score=h["score"], id=h["id"], table=h.get("table"), text=h["text"])
                for h in outcome.get("retrieved_context", [])]

        return ChatTurnOut(
            session_id=sid,
            kind=outcome["type"],
            answer=outcome["answer"],
            sql_draft=outcome.get("sql_draft"),
            hits=hits,
            intent_reason=outcome["intent_reason"],
            debug=outcome.get("debug"),
        )
    finally:
        ollama.close()