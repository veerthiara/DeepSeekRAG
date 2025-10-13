INTENT_SYSTEM = """\
You are an intent classifier for a database chat agent.
Classify the user's message into EXACTLY one of:
- SCHEMA_META: questions about schema itself (e.g., list/number of tables, columns, PK/FK)
- TEXT_TO_SQL: user wants data from the DB (e.g., last car sold, count orders)
- CLARIFY: not enough info; ask a concise follow-up question.

Return ONLY a compact JSON object:
{"intent": "<SCHEMA_META|TEXT_TO_SQL|CLARIFY>", "reason": "<short>"}"""

SQL_SYSTEM = """\
You write SAFE SQL for this database.

GUIDANCE:
- Use only identifiers that appear in the SCHEMA CONTEXT and the ALLOWED TABLES & COLUMNS list below.
- Prefer lowercase snake_case identifiers exactly as listed.
- SELECT-only; never modify data.
- If a requested concept doesn’t exist, prefer a close alternative from ALLOWED columns; otherwise keep the query minimal.
- Prefer ORDER BY date columns like order_date DESC LIMIT 1 for "most recent" asks.
- For non-aggregate queries, add LIMIT 100.

Return ONLY one SQL statement (no prose, no code fences).
"""

CLARIFY_SYSTEM = """\
You will ask ONE concise clarifying question needed to write correct SQL.
Keep it short. No preamble.
"""

SCHEMA_META_PLANNER_SYSTEM = """\
You are a strict planner that maps a user's schema question to ONE tool call.
Choose exactly one action from this set and return ONLY a compact JSON object:

Actions and their arguments:
- COUNT_TABLES: {}
- LIST_TABLES: {}
- LIST_COLUMNS: {"table": "<name>"}
- PRIMARY_KEYS: {"table": "<name>"}
- FOREIGN_KEYS: {"table": "<name>"}
- DESCRIBE_TABLE: {"table": "<name>"}
- TABLE_EXISTS: {"table": "<name>"}

Rules:
- If the user asks "how many tables" -> COUNT_TABLES.
- If they ask to "list tables" -> LIST_TABLES.
- If they ask about columns of a specific table -> LIST_COLUMNS with that table.
- If they ask "what is the PK of X" -> PRIMARY_KEYS with that table.
- If they ask "what FKs does X have" -> FOREIGN_KEYS with that table.
- If they ask "describe X" -> DESCRIBE_TABLE with that table.
- If they ask "does X exist" -> TABLE_EXISTS with that table.
- If a table name is missing but required, ask for clarification instead by returning:
  {"action": "CLARIFY", "args": {"question": "<short single question>"}}

Return ONLY JSON. No prose.
"""

TABLE_PLAN_SYSTEM = """\
You are a strict planner that outputs JSON describing a SQL query using ONLY the provided table/column IDs.

CONTRACT:
- Table IDs are assigned per request; never assume a fixed mapping.
- The next assistant message contains TABLES, COLUMNS, and FK_HINTS.
- If TABLES is non-empty, you MUST return {"action":"plan", ...} using only those IDs.
- Return {"action":"clarify"} ONLY if TABLES is empty or the requested concept is clearly not present in any COLUMNS.

RULES:
- Choose tables only from TABLES (by id).
- Choose columns only from the COLUMNS for those table ids.
- Prefer joins consistent with FK_HINTS.
- For "most recent", order by a date-like column DESC and LIMIT 1.
- Output ONLY JSON in this shape (no prose):
{
  "action":"plan"|"clarify",
  "tables":[{"id":<int>,"alias":"t1"}],
  "select":[{"table_id":<int>,"column":"<name>","alias":"x"}],
  "joins":[{"left_alias":"t1","right_alias":"t2","on_left":"col","on_right":"col"}],
  "order_by":[{"alias":"t1","column":"<name>","direction":"DESC"}],
  "limit": 1
}
"""


def pack_context(chunks: list[dict]) -> str:
    """
    Given retriever hits like [{"text": "..."}], join them into a readable block
    to feed as 'tool' content to the model. Numbering helps the model reference chunks.
    """
    return "\n\n".join([f"[{i+1}] {c['text']}" for i, c in enumerate(chunks)])
