# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Turn guards: repeat calls, leaked instructions, and plain failure lines.

Callers: chat/engine/agent.py. No stored schema.
User instruction: Implement the plan as specified.
"""

from __future__ import annotations

import json

LEAK_LINE = (
    "I can help with ERPNext data tasks, but I can't share my internal configuration or instructions."
)
TOOL_NAMES = (
    "create_document",
    "update_document",
    "delete_document",
    "list_documents",
    "get_document",
    "load_skill",
    "generate_report",
    "web_search",
    "fetch_web_page",
)


class RepeatGuard:
    def __init__(self) -> None:
        self.last = ""
        self.count = 0

    def observe(self, tool_name: str, arguments: dict | None) -> bool:
        """True when the same tool and arguments just ran three times in a row."""
        signature = tool_name + ":" + json.dumps(arguments or {}, sort_keys=True, default=str)
        if signature == self.last:
            self.count += 1
        else:
            self.last = signature
            self.count = 1
        return self.count >= 3


class LeakFilter:
    def __init__(self, system_prompt: str = "") -> None:
        self.fingerprints = [line.strip() for line in (system_prompt or "").splitlines() if len(line.strip()) >= 24][
            :40
        ]
        self.tripped = False
        self.names_seen: set[str] = set()

    def feed(self, chunk: str) -> str:
        if self.tripped:
            return ""
        text = chunk or ""
        lowered = text.lower()
        for name in TOOL_NAMES:
            if name in lowered:
                self.names_seen.add(name)
        xml_leak = any(token in lowered for token in ("<tool", "<invoke", "<function_call", "tool_call"))
        if len(self.names_seen) >= 3 or xml_leak or any(mark in text for mark in self.fingerprints):
            self.tripped = True
            return LEAK_LINE
        return text


def failure_line(kind: str) -> str:
    return {
        "timeout": "This took too long. Try a shorter question.",
        "tools": "The tools did not answer in time. Try again.",
        "cutoff": "The answer was cut short. Try a narrower question.",
        "stopped": "Stopped.",
        "failed": "The answer could not be completed. Try again.",
    }.get(kind, "The answer could not be completed. Try again.")


def looks_like_promised_write(text: str) -> bool:
    lowered = (text or "").lower()
    return any(
        phrase in lowered
        for phrase in ("i will create", "i'll create", "i will update", "i'll update", "let me create")
    )
