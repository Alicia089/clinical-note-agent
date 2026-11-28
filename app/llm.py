import os
from typing import Protocol

import httpx


class LLMClient(Protocol):
    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        """Return the assistant message: {"content": ..., "tool_calls": [...]}."""
        ...


class ChatCompletionsClient:
    """Calls any OpenAI-compatible /chat/completions endpoint with function calling."""

    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 60.0):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "messages": messages,
                "tools": [{"type": "function", "function": tool} for tool in tools],
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]


def client_from_env() -> LLMClient:
    try:
        return ChatCompletionsClient(
            base_url=os.environ["LLM_BASE_URL"],
            api_key=os.environ["LLM_API_KEY"],
            model=os.environ["LLM_MODEL"],
        )
    except KeyError as missing:
        raise RuntimeError(f"LLM backend not configured: set {missing.args[0]}") from None
