# app/api/routers/chat.py
from fastapi import APIRouter
import uuid
from app.schemas.chat import ChatTurnIn, ChatTurnOut, Hit
from app.rag.retriever import Retriever
from app.llm.ollama_client import OllamaClient
from app.agent.policy import Step2Policy

router = APIRouter(prefix="/chat", tags=["chat"])

@router.post("/turn", response_model=ChatTurnOut)
def chat_turn(payload: ChatTurnIn):
    """
    1) Build retriever and LLM client
    2) Let Step2Policy decide: schema_meta / clarify / sql_draft
    3) Return a typed payload the frontend can render
    """
    sid = payload.session_id or str(uuid.uuid4())

    retriever = Retriever()
    ollama = OllamaClient()
    try:
        policy = Step2Policy(retriever, ollama)
        outcome = policy.handle_turn(payload.message)

        hits = [
            Hit(score=h["score"], id=h["id"], table=h.get("table"), text=h["text"])
            for h in outcome["retrieved_context"]
        ]
        return ChatTurnOut(
            session_id=sid,
            kind=outcome["type"],
            answer=outcome["answer"],
            sql_draft=outcome.get("sql_draft"),
            hits=hits,
            intent_reason=outcome["intent_reason"],
        )
    except Exception as e:
        print(f"ERROR in chat_turn: {e}")
        print(f"ERROR type: {type(e)}")
        import traceback
        traceback.print_exc()
        return ChatTurnOut(
            session_id=sid,
            kind="error",
            answer=f"An error occurred: {str(e)}",
            sql_draft=None,
            hits=[],
            intent_reason="exception"
        )
    finally:
        # Make sure sockets are closed
        ollama.close()
