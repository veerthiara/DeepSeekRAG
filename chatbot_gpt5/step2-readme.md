# Step 2 - How the pieces work together (flow)

## Schema Metadata Query Flow

**Client** → POST `/chat/turn` with `{"message": "how many tables?"}`

1. **Retriever** returns top-k schema docs to ground the LLM.
2. **Intent classifier** (LLM) returns `SCHEMA_META`.
3. **Policy** calls `list_tables()` (exact count), crafts the answer string.
4. **Response** returns: `kind="schema_meta"`, `answer="There are N tables..."`, `hits=[...]`.

## Text-to-SQL Query Flow

For "last car sold":

1. **Intent** → `TEXT_TO_SQL`
2. **Policy** → creates SQL prompt w/ context
3. **LLM** → returns a single SQL statement (not run yet)
4. **Response** → `kind="sql_draft"`, includes `sql_draft`.

## Clarification Flow

For ambiguous queries:

1. **Intent** → `CLARIFY`
2. **Policy** → ask one short question
3. **Response** → `kind="clarify"` with the question.
