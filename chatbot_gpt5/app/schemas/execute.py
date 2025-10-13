# app/api/schemas/execute.py
from pydantic import BaseModel
from typing import Optional, List, Any

class ConfirmRunIn(BaseModel):
    session_id: str
    # Optional override: if you want to execute a different SQL than the stored draft
    sql: Optional[str] = None

class ConfirmRunOut(BaseModel):
    session_id: str
    executed_sql: str
    headers: List[str]
    rows: List[List[Any]]
    row_count: int
    elapsed_ms: int
