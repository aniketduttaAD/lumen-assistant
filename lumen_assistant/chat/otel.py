# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Optional OpenTelemetry span when an endpoint is configured.

Callers: lumen_assistant/chat/request_id.py bind(), used by chat send_message and handle_mcp.
No existing Lumen tracer. Reads site_config otel_exporter_otlp_endpoint or OTEL_EXPORTER_OTLP_ENDPOINT.
User instruction: Implement the plan as specified.
"""

from __future__ import annotations

import os

import frappe


def span(name: str) -> None:
    endpoint = frappe.conf.get("otel_exporter_otlp_endpoint") or os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT")
    if not endpoint:
        return
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        provider = trace.get_tracer_provider()
        if not isinstance(provider, TracerProvider):
            provider = TracerProvider()
            provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
            trace.set_tracer_provider(provider)
        trace.get_tracer("lumen_assistant").start_span(name).end()
    except Exception:
        frappe.logger("lumen_assistant").debug("otel skipped", exc_info=True)
