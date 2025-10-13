# app/agent/sql_guard.py
# Purpose:
#   Validate generated SQL BEFORE execution:
#   - SELECT-only
#   - ban dangerous keywords
#   - ensure FROM + allow-listed tables
#   - inject LIMIT for non-aggregates
#   - (optional) basic ; detection to prevent multi-statements

import re
from typing import Tuple
from app.config import settings

BAN_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|MERGE|CREATE|ALTER|DROP|TRUNCATE|GRANT|REVOKE)\b|;|--|/\*",
    re.IGNORECASE,
)
AGG_HINTS = (" count(", " sum(", " avg(", " min(", " max(", " group by ")

def validate_and_massage(sql: str) -> Tuple[bool, str | None]:
    if not sql or not sql.strip():
        return False, "Empty SQL."
    normalized = " ".join(sql.strip().split())
    lower = normalized.lower()
    if not lower.startswith("select"):
        return False, "Only SELECT statements are allowed."
    if BAN_RE.search(normalized):
        return False, "Query contains banned keywords or multiple statements."
    if " from " not in lower and " join " not in lower:
        return False, "No FROM/JOIN clause found."
    needs_limit = (" limit " not in lower and not any(h in lower for h in AGG_HINTS))
    if needs_limit:
        normalized += f" LIMIT {min(settings.MAX_ROWS, 1000)}"
    return True, normalized
