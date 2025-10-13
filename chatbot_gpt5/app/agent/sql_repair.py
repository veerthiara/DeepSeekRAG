from typing import Dict, List
from app.llm.ollama_client import OllamaClient
from app.config import settings

REPAIR_SYSTEM = """\
You repair SQL so it uses identifiers that exist in the provided SCHEMA CATALOG.
- Keep intent the same.
- Do not invent columns; use only catalog names.
- Return ONE SQL statement only (no prose, no fences).
"""

def _format_diff_hints(diff: Dict[str, object]) -> str:
    mt = diff.get("missing_tables", []) or []
    mc = diff.get("missing_columns", {}) or {}
    ut = diff.get("unknown_targets", []) or []
    lines: List[str] = []
    if mt:
      lines.append("Missing tables: " + ", ".join(mt))
    for base, cols in mc.items():
      lines.append(f"Missing columns on {base}: " + ", ".join(cols))
    if ut:
      lines.append("Unknown qualifiers: " + ", ".join(ut))
    return "\n".join(lines) if lines else "No hints."

def repair_sql_with_feedback(ollama: OllamaClient, bad_sql: str, catalog_text: str, diff: Dict[str, object]) -> str:
    hints = _format_diff_hints(diff)
    msgs = [
        {"role": "system", "content": REPAIR_SYSTEM},
        {"role": "tool", "content": f"SCHEMA CATALOG:\n{catalog_text}"},
        {"role": "tool", "content": f"WHAT TO FIX:\n{hints}"},
        {"role": "user", "content": f"Original SQL:\n{bad_sql}\n\nOutput corrected SQL only."},
    ]
    fixed = ollama.chat(model=settings.CHAT_MODEL, messages=msgs, temperature=0.0, max_tokens=300)
    return fixed.strip().split("\n\n")[0].strip("` ")
