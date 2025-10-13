# app/api/schemas/chat.py
from pydantic import BaseModel
from typing import Optional, Any, List, Dict

class ChatTurnIn(BaseModel):
    """
    Input to /chat/turn.
    session_id is reserved for Step 3+, where you'll keep state/history.
    """
    session_id: Optional[str] = None
    message: str

class Hit(BaseModel):
    """
    A single retriever hit (what context we fed the LLM).
    Useful for debugging and transparency in the UI.
    """
    score: float
    id: str
    table: Optional[str] = None
    text: str

class ChatTurnOut(BaseModel):
    """
    Output from /chat/turn.
    kind: schema_meta | sql_draft | clarify
    answer: natural-language string (or the clarification question)
    sql_draft: present only when kind == "sql_draft"
    hits: the retrieved context used to guide the LLM
    intent_reason: why the classifier picked that intent (for observability)
    """
    session_id: str
    kind: str                 # "schema_meta" | "clarify" | "sql_draft"
    answer: str
    sql_draft: Optional[str] = None
    hits: List[Hit]
    intent_reason: str
    debug: Optional[Dict[str, Any]] = None
