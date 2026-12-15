"""Shapes of the relay events the engine yields: ``{"event": name, "data": payload}``.

The names and keys are what ``chat/api/chat/relay.py`` reads, so a change here is a change to the
relay. ``EVENT_NAMES`` is checked against every ``_event(...)`` call in ``tests/test_chat_engine.py``.
"""

from typing import Any, TypedDict

# Keys a relay branch reads. Extra keys are allowed; the relay ignores them.


class StreamStart(TypedDict):
    message_id: str
    model_id: str
    zero_retention: bool


class StreamChunk(TypedDict):
    content: str


class ToolCallStart(TypedDict):
    tool_id: str
    tool_name: str
    input: dict[str, Any]


class ToolResult(TypedDict):
    tool_id: str
    tool_name: str
    result: str
    status: str
    duration_ms: int


class StreamComplete(TypedDict, total=False):
    full_response: str
    model: str
    model_breakdown: list[dict[str, Any]]
    interrupted: bool
    pending_interrupts: list[str]
    tokens_used: int
    cost: float
    tokens_prompt: int
    tokens_cached: int
    tokens_completion: int
    tokens_thinking: int
    tokens_tool_prompt: int
    is_estimate: int


class StreamError(TypedDict, total=False):
    error: str
    error_code: str


class RoutingNotice(TypedDict, total=False):
    code: str
    reason: str


EVENT_NAMES = frozenset(
    {
        "stream_start",
        "stream_chunk",
        "stream_complete",
        "stream_error",
        "stream_cancelled",
        "thinking",
        "thinking_complete",
        "tool_call_start",
        "tool_result",
        "tool_cancelled",
        "approval_required",
        "changes_made",
        "sources",
        "suggested_replies",
        "routing_notice",
        "context_summarized",
    }
)
