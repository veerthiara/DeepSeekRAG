from __future__ import annotations
import httpx
from typing import List, Dict, Any, Optional
from app.config import settings

class OllamaClient:
    """
    Minimal wrapper around Ollama's /api/chat endpoint.
    You pass a model name and a list of {role, content} messages;
    it returns the assistant's text.
    """
    def __init__(self, base_url: str | None = None):
        self.base_url = base_url or settings.OLLAMA_BASE_URL
        self._client = httpx.Client(timeout=60.0)

    def chat(self, model: str, messages: List[Dict[str, str]], temperature: float = 0.2,
             max_tokens: Optional[int] = None) -> str:
        """
        Sends a chat completion request to Ollama.

        Args:
          model: e.g., "llama3:8b-instruct"
          messages: [{"role": "system"/"user"/"assistant"/"tool", "content": "..."}]
          temperature: sampling temperature (keep low for SQL)
          max_tokens: cap predicted tokens if you want shorter outputs

        Returns:
          assistant text content (string)
        """
        # Convert messages to a single prompt for /api/generate
        prompt_parts = []
        for message in messages:
            role = message.get("role", "user")
            content = message.get("content", "")
            if role == "system":
                prompt_parts.append(f"System: {content}")
            elif role == "user":
                prompt_parts.append(f"User: {content}")
            elif role == "assistant":
                prompt_parts.append(f"Assistant: {content}")
        
        prompt = "\n".join(prompt_parts) + "\nAssistant:"
        
        payload: Dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "options": {"temperature": temperature},
            "stream": False,  # Step 2 uses non-streaming for simplicity
        }
        if max_tokens is not None:
            # Ollama uses "num_predict" to limit generation length
            payload["options"]["num_predict"] = max_tokens

        resp = self._client.post(f"{self.base_url}/api/generate", json=payload)
        resp.raise_for_status()
        data = resp.json()
        # Ollama generate API returns {"response": "..."}
        return data.get("response", "")

    def close(self):
        """Close underlying HTTP connections."""
        self._client.close()
