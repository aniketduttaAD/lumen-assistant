# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Request-id correlation for chat and MCP. Secrets and session ids are never logged.

Callers: chat/api/chat/messages.py send_message, api/lumen_endpoint.py handle_mcp.
No existing chat request-id helper. Reads inbound X-Request-ID; writes frappe.local.lumen_request_id.
User instruction: Implement the plan as specified.
"""

from __future__ import annotations

import re
import uuid

import frappe

_SAFE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def current() -> str:
    existing = getattr(frappe.local, "lumen_request_id", None)
    if existing:
        return existing
    incoming = ""
    request = getattr(frappe.local, "request", None)
    if request is not None:
        incoming = (
            request.headers.get("X-Request-ID") or request.headers.get("X-Frappe-Request-Id") or ""
        ).strip()
    request_id = incoming if _SAFE.match(incoming) else uuid.uuid4().hex
    frappe.local.lumen_request_id = request_id
    return request_id


def bind() -> str:
    request_id = current()
    frappe.logger("lumen_assistant").info(f"request_id={request_id}")
    from lumen_assistant.chat.otel import span

    span("lumen.request")
    return request_id
