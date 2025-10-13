# app/agent/sql_exec.py
# Purpose:
#   Execute validated SELECT safely:
#   - Set statement_timeout
#   - Return headers, rows (capped), elapsed ms
#   - No transactions needed for read-only queries

import time
from typing import Dict, Any, List
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Result
from app.config import settings

def _engine():
    return create_engine(settings.DATABASE_URL, future=True)

def execute_select(sql: str) -> Dict[str, Any]:
    engine = _engine()
    start = time.perf_counter()
    try:
        with engine.connect() as conn:
            conn.execute(text(f"SET LOCAL statement_timeout = {settings.STATEMENT_TIMEOUT_MS}"))
            conn.execute(text("SET LOCAL default_transaction_read_only = on"))
            result: Result = conn.execute(text(sql))
            rows = result.fetchall()
            headers: List[str] = list(result.keys()) if result.keys() else []
            if len(rows) > settings.MAX_ROWS:
                rows = rows[:settings.MAX_ROWS]
            return {
                "headers": headers,
                "rows": [list(r) for r in rows],
                "row_count": len(rows),
                "elapsed_ms": int((time.perf_counter() - start) * 1000),
            }
    finally:
        engine.dispose()
