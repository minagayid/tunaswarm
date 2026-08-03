"""Optional local OpenAI-compatible chat client.

The default is disabled. When configured, it can talk to local Ollama, vLLM,
llama.cpp, or another OpenAI-compatible server without adding dependencies.
"""

from __future__ import annotations

import json
from typing import Any, Dict
from urllib.error import URLError
from urllib.request import Request, urlopen


class LocalLLMUnavailable(RuntimeError):
    """Raised when the optional local model is disabled or unreachable."""


class LocalLLMClient:
    def __init__(self, endpoint: str, model: str = "gpt-oss-20b", api_key: str = "", timeout: int = 30) -> None:
        self.endpoint = endpoint.strip().rstrip("/")
        self.model = model.strip() or "gpt-oss-20b"
        self.api_key = api_key.strip()
        self.timeout = max(int(timeout), 1)

    @property
    def available(self) -> bool:
        return bool(self.endpoint)

    @property
    def chat_endpoint(self) -> str:
        if self.endpoint.endswith("/chat/completions"):
            return self.endpoint
        return f"{self.endpoint}/chat/completions"

    def complete(self, prompt: str, *, system: str = "") -> str:
        if not self.available:
            raise LocalLLMUnavailable("local LLM endpoint is not configured")
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        payload: Dict[str, Any] = {"model": self.model, "messages": messages, "temperature": 0.2}
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = Request(self.chat_endpoint, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        try:
            with urlopen(request, timeout=self.timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (OSError, URLError, ValueError) as exc:
            raise LocalLLMUnavailable(f"local LLM request failed: {exc}") from exc
        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LocalLLMUnavailable("local LLM returned an invalid chat response") from exc
        return str(content)
