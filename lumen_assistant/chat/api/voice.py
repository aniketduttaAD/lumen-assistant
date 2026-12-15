# Lumen Assistant - Voice API
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Voice-to-text with faster-whisper, on this server. The call is logged as a ``voice`` row in
Lumen Chat Usage Log and counts toward the daily token limits."""

from __future__ import annotations

import frappe
from frappe import _

from lumen_assistant.chat.gate import is_chat_enabled

MAX_AUDIO_BYTES = 2_097_152  # 2 MB: 16 kHz mono 16-bit WAV, 60 s cap is ~1.9 MB


@frappe.whitelist(methods=["POST"])
def transcribe(duration_ms: int = 0, language: str | None = None) -> dict:
    """Transcribe the uploaded ``audio`` file.

    Args:
        duration_ms: Client-reported audio duration (advisory).
        language: ISO-639-1 hint from older clients; Gemini detects the language itself.

    Returns:
        {"text": str, "duration_seconds": float, "credits_consumed": 0}
    """
    if not is_chat_enabled():
        frappe.throw(_("Lumen Chat is disabled."), frappe.PermissionError)
    if frappe.session.user == "Guest":
        frappe.throw(_("Please log in."), frappe.PermissionError)

    audio_file = frappe.request.files.get("audio")
    if not audio_file:
        frappe.throw(_("No audio file provided."), frappe.ValidationError)
    audio_bytes = audio_file.read()
    if not audio_bytes:
        frappe.throw(_("Audio file is empty."), frappe.ValidationError)
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        frappe.throw(
            _("Audio file too large ({0} bytes, max {1}).").format(len(audio_bytes), MAX_AUDIO_BYTES),
            frappe.ValidationError,
        )

    from lumen_assistant.chat.engine import whisper_stt

    text = whisper_stt.transcribe_wav(audio_bytes, language)
    return {"text": text, "duration_seconds": int(duration_ms or 0) / 1000, "credits_consumed": 0}
