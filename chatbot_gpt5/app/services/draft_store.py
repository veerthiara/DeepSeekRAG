# app/services/draft_store.py
# Purpose:
#   Minimal in-memory store mapping session_id -> last drafted SQL.
#   In production, persist to your app DB. This is enough to learn the flow.

from __future__ import annotations
from typing import Dict, Optional

class DraftStore:
    def __init__(self):
        self._by_session: Dict[str, str] = {}

    def put(self, session_id: str, sql: str) -> None:
        self._by_session[session_id] = sql

    def get(self, session_id: str) -> Optional[str]:
        return self._by_session.get(session_id)

    def clear(self, session_id: str) -> None:
        self._by_session.pop(session_id, None)

# A module-level singleton for Step 3 simplicity
DRAFTS = DraftStore()
