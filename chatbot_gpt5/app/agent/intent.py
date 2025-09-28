# app/agent/intent.py
from __future__ import annotations
import json
from typing import Tuple
from app.llm.ollama_client import OllamaClient
from app.llm.prompts import INTENT_SYSTEM
from app.config import settings

def classify_intent(ollama: OllamaClient, text: str) -> Tuple[str, str]:
    """
    Use the LLM to classify the user's goal:
      - SCHEMA_META: questions about the schema itself
      - TEXT_TO_SQL: needs SQL generation
      - CLARIFY: insufficient info; ask a follow-up question

    Returns:
      (intent, reason)
    """
    messages = [
        {"role": "system", "content": INTENT_SYSTEM},
        {"role": "user", "content": text},
    ]
    raw = ollama.chat(
        model=settings.CLASSIFIER_MODEL,
        messages=messages,
        temperature=settings.TEMPERATURE_CLASSIFY,
        max_tokens=200,
    )
    # Ollama may add extra whitespace/newlines. We parse the first JSON-looking line.
    try:
        first_line = raw.strip().splitlines()[0]
        j = json.loads(first_line)
        intent = j.get("intent", "TEXT_TO_SQL")
        reason = j.get("reason", "")
        # Sanity guard: restrict to known intents
        if intent not in {"SCHEMA_META", "TEXT_TO_SQL", "CLARIFY"}:
            intent = "TEXT_TO_SQL"
        return intent, reason
    except Exception:
        # In case the model didn't obey strictly, default to TEXT_TO_SQL
        return "TEXT_TO_SQL", "fallback"
