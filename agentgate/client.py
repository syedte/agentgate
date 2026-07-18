"""Minimal model clients.

Two providers:
  - AnthropicClient: Anthropic Messages API (ANTHROPIC_API_KEY)
  - GroqClient: Groq's OpenAI-compatible chat API (GROQ_API_KEY, free tier)

Both expose `complete(prompt) -> str` so the runner is provider-agnostic.
"""

import os
import time

import requests

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


class _RetryMixin:
    def _post(self, url, payload, headers):
        for attempt in range(self.max_retries):
            resp = requests.post(url, json=payload, headers=headers, timeout=60)
            if resp.status_code == 429 or resp.status_code >= 500:
                time.sleep(2 ** attempt + 1)
                continue
            resp.raise_for_status()
            return resp.json()
        raise RuntimeError(f"API failed after {self.max_retries} retries: {resp.status_code} {resp.text[:200]}")


class AnthropicClient(_RetryMixin):
    def __init__(self, model: str = "claude-haiku-4-5", max_tokens: int = 300,
                 api_key: str | None = None, max_retries: int = 4):
        self.model = model
        self.max_tokens = max_tokens
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise RuntimeError("Set ANTHROPIC_API_KEY")
        self.max_retries = max_retries

    def complete(self, prompt: str) -> str:
        data = self._post(
            ANTHROPIC_URL,
            {"model": self.model, "max_tokens": self.max_tokens,
             "messages": [{"role": "user", "content": prompt}]},
            {"x-api-key": self.api_key, "anthropic-version": "2023-06-01",
             "content-type": "application/json"},
        )
        return "".join(b["text"] for b in data["content"] if b["type"] == "text")


class GroqClient(_RetryMixin):
    def __init__(self, model: str = "llama-3.3-70b-versatile", max_tokens: int = 300,
                 api_key: str | None = None, max_retries: int = 4):
        self.model = model
        self.max_tokens = max_tokens
        self.api_key = api_key or os.environ.get("GROQ_API_KEY")
        if not self.api_key:
            raise RuntimeError("Set GROQ_API_KEY (free at console.groq.com)")
        self.max_retries = max_retries

    def complete(self, prompt: str) -> str:
        data = self._post(
            GROQ_URL,
            {"model": self.model, "max_tokens": self.max_tokens,
             "messages": [{"role": "user", "content": prompt}]},
            {"Authorization": f"Bearer {self.api_key}",
             "content-type": "application/json"},
        )
        return data["choices"][0]["message"]["content"]


def make_client(provider: str, model: str | None, max_tokens: int = 300):
    if provider == "anthropic":
        return AnthropicClient(model=model or "claude-haiku-4-5", max_tokens=max_tokens)
    if provider == "groq":
        return GroqClient(model=model or "llama-3.3-70b-versatile", max_tokens=max_tokens)
    raise ValueError(f"unknown provider: {provider}")
