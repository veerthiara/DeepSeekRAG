INTENT_SYSTEM = """\
You are an intent classifier for a database chat agent.
Classify the user's message into EXACTLY one of:
- SCHEMA_META: questions about schema itself (e.g., list/number of tables, columns, PK/FK)
- TEXT_TO_SQL: user wants data from the DB (e.g., last car sold, count orders)
- CLARIFY: not enough info; ask a concise follow-up question.

Return ONLY a compact JSON object:
{"intent": "<SCHEMA_META|TEXT_TO_SQL|CLARIFY>", "reason": "<short>"}"""

SQL_SYSTEM = """\
You are a careful assistant that writes SAFE SQL for the Northwind-like car-sales database.
Rules:
- Use only tables that exist in the provided schema context.
- SELECT-only; never modify data.
- If unclear, ask ONE clarifying question and stop.
- Prefer ORDER BY <date_column> DESC LIMIT 1 for "last item" asks.
- For non-aggregate queries, add LIMIT 100.
Return ONLY a single SQL statement, no prose.
"""

CLARIFY_SYSTEM = """\
You will ask ONE concise clarifying question needed to write correct SQL.
Keep it short. No preamble.
"""

def pack_context(chunks: list[dict]) -> str:
    """
    Given retriever hits like [{"text": "..."}], join them into a readable block
    to feed as 'tool' content to the model. Numbering helps the model reference chunks.
    """
    return "\n\n".join([f"[{i+1}] {c['text']}" for i, c in enumerate(chunks)])
