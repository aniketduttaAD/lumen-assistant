# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""What the agent needs from a model provider.

``stream()`` yields normalised chunks, each a dict with a ``type``:

- ``text``       {"text"}
- ``thinking``   {"text"}            thought summary
- ``tool_call``  {"id", "name", "args"}
- ``grounding``  {"sources": [{"title", "url"}]}
- ``usage``      {"prompt", "cached", "completion", "thinking", "tool_prompt", "total"}
- ``finish``     {"reason", "content"}  content = the model turn, serialised for exact replay
"""

from __future__ import annotations

from collections.abc import Iterator


class ProviderError(Exception):
    """A failed provider call. ``retryable`` covers 429, 5xx and transport errors."""

    def __init__(self, message: str, *, status: int | None = None, retryable: bool = False, retry_after=None):
        super().__init__(message)
        self.status = status
        self.retryable = retryable
        self.retry_after = retry_after


class SafetyBlocked(ProviderError):
    """The provider refused the prompt or answer for safety; never retried."""


class BaseLLMProvider:
    name = "gemini"
    # True when the provider picks its own model and fallbacks, so the engine's model chain
    # (router tiers, fallback_of, circuit breaker) must not act on it.
    own_routing = False

    def stream(
        self,
        *,
        model: str,
        system: str,
        contents: list[dict],
        tools: list[dict],
        thinking_level: str | None,
        web_search: bool,
        max_output: int,
        timeout: float | None = None,
    ) -> Iterator[dict]:
        """One attempt, no retries (the gateway owns those). Yields ``text``, ``thinking``,
        ``tool_call``, ``grounding``, ``usage`` and last ``finish`` chunks."""
        raise NotImplementedError

    def generate(self, *, model: str, system: str, prompt: str, max_output: int = 1024) -> tuple[str, dict]:
        """One short non-streamed call: (text, usage)."""
        raise NotImplementedError
