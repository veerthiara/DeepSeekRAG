# app/api/routers/execute.py
from fastapi import APIRouter, HTTPException
from app.schemas.execute import ConfirmRunIn, ConfirmRunOut
from app.services.draft_store import DRAFTS
from app.agent.sql_guard import validate_and_massage
from app.agent.sql_exec import execute_select

router = APIRouter(prefix="/chat", tags=["chat"])

@router.post("/confirm", response_model=ConfirmRunOut)
def confirm_and_run(payload: ConfirmRunIn):
    sql = payload.sql or DRAFTS.get(payload.session_id)
    if not sql:
        raise HTTPException(400, "No drafted SQL found for this session.")

    ok, res = validate_and_massage(sql)
    if not ok:
        raise HTTPException(400, f"Rejected SQL: {res}")

    safe_sql = res
    try:
        result = execute_select(safe_sql)
    except Exception as e:
        raise HTTPException(500, f"Execution failed: {e}")

    return ConfirmRunOut(
        session_id=payload.session_id,
        executed_sql=safe_sql,
        headers=result["headers"],
        rows=result["rows"],
        row_count=result["row_count"],
        elapsed_ms=result["elapsed_ms"],
    )
