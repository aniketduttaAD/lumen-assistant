# Lumen Assistant - offline speech-to-text with faster-whisper, no external API.
# AGPL-3.0 License

"""Transcribe 16 kHz mono 16-bit WAV with faster-whisper (base.en, INT8).

Models are stored in the site's ``private/whisper`` directory so they persist
across redeploys, loaded once per worker process, and kept in memory.
"""

from __future__ import annotations

import glob
import io
import os
import threading
import wave

import frappe
import numpy as np
from frappe import _

SAMPLE_RATE = 16000
DEFAULT_MODEL = "base.en"
COMPUTE_TYPE = "int8"

# Biases the Whisper decoder toward ERPNext / Frappe terminology without
# restricting free-form speech.
ERP_INITIAL_PROMPT = (
    "ERPNext, Frappe, Sales Order, Purchase Order, Delivery Note, Sales Invoice, "
    "Purchase Invoice, Purchase Receipt, Stock Entry, Material Request, Quotation, "
    "Customer, Supplier, Item, Item Code, Warehouse, BOM, Work Order, Journal Entry, "
    "Payment Entry, Accounting, Ledger, GST, HSN."
)

_models: dict[str, object] = {}
_lock = threading.Lock()


def _cached_snapshot(download_root: str, model_name: str) -> str | None:
    """Return local snapshot path if the model is already cached in ``download_root``."""
    pattern = os.path.join(download_root, f"models--*--faster-whisper-{model_name}", "snapshots", "*")
    matches = sorted(p for p in glob.glob(pattern) if os.path.isfile(os.path.join(p, "model.bin")))
    return matches[-1] if matches else None


def _model(model_name: str = DEFAULT_MODEL):
    with _lock:
        if model_name not in _models:
            download_root = frappe.get_site_path("private", "whisper")
            os.makedirs(download_root, exist_ok=True)
            # Supervisord workers often inherit HOME=/root where frappe lacks read/write access;
            # pin HuggingFace cache/token paths inside the site's writable private/whisper dir.
            os.environ["HF_HOME"] = download_root
            os.environ["HF_HUB_CACHE"] = download_root
            os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise RuntimeError(
                    "Voice transcription needs the optional voice extra: pip install 'lumen_assistant[voice]'"
                ) from exc

            local_path = _cached_snapshot(download_root, model_name)
            _models[model_name] = WhisperModel(
                local_path or model_name,
                device="cpu",
                compute_type=COMPUTE_TYPE,
                download_root=download_root,
                local_files_only=bool(local_path),
            )
        return _models[model_name]


def _decode_pcm_wav(wav_bytes: bytes) -> np.ndarray:
    """Validate 16 kHz mono 16-bit PCM WAV bytes and decode to normalized float32 samples."""
    try:
        wf = wave.open(io.BytesIO(wav_bytes), "rb")
    except (wave.Error, EOFError):
        frappe.throw(_("Audio must be a WAV file."), frappe.ValidationError)
    with wf:
        if wf.getnchannels() != 1 or wf.getsampwidth() != 2 or wf.getframerate() != SAMPLE_RATE:
            frappe.throw(_("Audio must be 16 kHz mono 16-bit WAV."), frappe.ValidationError)
        pcm = wf.readframes(wf.getnframes())
    if len(pcm) % 2:
        frappe.throw(_("Audio must be a WAV file."), frappe.ValidationError)
    # Decode directly to float32 so faster-whisper skips av.open (broken on PyAV >=19 with metadata_errors).
    return np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0


def transcribe_wav(wav_bytes: bytes, language: str | None = None) -> str:
    """Validate 16 kHz mono 16-bit WAV bytes and return the transcribed text."""
    audio = _decode_pcm_wav(wav_bytes)
    if not audio.size:
        return ""
    model = _model()
    lang = (language or "en").replace("_", "-").split("-")[0].lower() or "en"
    segments, _info = model.transcribe(
        audio,
        language=lang,
        beam_size=5,
        vad_filter=True,
        initial_prompt=ERP_INITIAL_PROMPT,
    )
    return " ".join(seg.text.strip() for seg in segments if seg.text and seg.text.strip()).strip()
