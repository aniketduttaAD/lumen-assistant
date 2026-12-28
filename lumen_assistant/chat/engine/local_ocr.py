# Lumen Assistant - local OCR with RapidOCR (PP-OCRv6 on ONNX Runtime). No API, no tokens.
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Read text from pictures and PDFs on this server, OCR first.

A confident read goes to the model as text. A doubtful read (handwriting, poor scan, no text)
is flagged, and that picture or PDF page is also sent to the model as an image.
"""

from __future__ import annotations

import hashlib
import io
import os
import pathlib
import threading
from collections import OrderedDict
from dataclasses import dataclass

from lumen_assistant.chat.engine import order_doc

MAX_SEND_SIDE = 1600  # pictures sent to the model
MIN_PAGE_CHARS = 20  # less real text than this and the page counts as scanned
RENDER_DPI = 300  # scanned PDF pages
CACHE_SIZE = 32  # results kept per process, keyed by file content

DET_MODEL = "PP-OCRv6_det_medium.onnx"  # higher accuracy than the bundled small models
REC_MODEL = "PP-OCRv6_rec_medium.onnx"

_engine = None
_lock = threading.Lock()
_lock_run = threading.Lock()  # one engine, one caller at a time
_cache: OrderedDict = OrderedDict()
_cache_lock = threading.Lock()


@dataclass(frozen=True)
class Reading:
    text: str
    is_order: bool
    confident: bool


@dataclass(frozen=True)
class PdfPage:
    number: int
    text: str
    confident: bool
    jpeg: bytes | None  # the page image, sent when the OCR read is doubtful


def _memo(kind: str, content: bytes, compute):
    """Run OCR once per file content. The same file is read for the eligibility check and the extract."""
    key = (kind, hashlib.sha256(content).hexdigest())
    with _cache_lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    value = compute()
    with _cache_lock:
        _cache[key] = value
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    return value


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def _model_dir() -> pathlib.Path:
    """Where the medium models live: LUMEN_OCR_MODEL_DIR, else the site's private folder."""
    override = os.environ.get("LUMEN_OCR_MODEL_DIR")
    if override:
        return pathlib.Path(override)
    import frappe

    return pathlib.Path(frappe.get_site_path("private", "ocr"))


def _engine_params() -> dict:
    # Word boxes keep table cells apart; line boxes merge "2" and "150" into "2150".
    params = {"Global.return_word_box": True}
    folder = _model_dir()
    det, rec = folder / DET_MODEL, folder / REC_MODEL
    if det.exists() and rec.exists():
        params["Det.model_path"] = str(det)
        params["Rec.model_path"] = str(rec)
    return params


def _ocr_engine():
    global _engine
    with _lock:
        if _engine is None:
            try:
                from rapidocr import RapidOCR
            except ImportError as exc:
                raise RuntimeError(
                    "Local OCR needs the optional ocr extra: pip install 'lumen_assistant[ocr]'"
                ) from exc

            _engine = RapidOCR(params=_engine_params())
    return _engine


def load_picture(content: bytes):
    """A picture as RGB, turned by its EXIF tag, with transparency pasted onto a contrasting plain
    background (black text on a transparent PNG is otherwise unreadable)."""
    from PIL import Image, ImageOps, ImageStat

    with Image.open(io.BytesIO(content)) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info:
            img = img.convert("RGBA")
            alpha = img.getchannel("A")
            visible = alpha.point(lambda v: 255 if v > 32 else 0)
            light = visible.getbbox() and ImageStat.Stat(img.convert("L"), visible).mean[0] > 160
            background = Image.new("RGBA", img.size, "black" if light else "white")
            img = Image.alpha_composite(background, img)
        return img.convert("RGB")


def _pixels(picture):
    import numpy as np

    # RapidOCR takes BGR. Not enlarged: 1600 px gave extra glyphs.
    return np.ascontiguousarray(np.asarray(picture)[:, :, ::-1])


def upright_angle(engine, pixels) -> int:
    """Degrees (counter-clockwise) to turn a picture so its text reads normally; 0 when unsure.

    Rotated text is often read with high confidence but in scrambled order, so this looks at the
    layout instead: text lines standing on end mean a quarter turn, and the line-direction
    classifier says which way up they are.
    """
    try:
        from rapidocr.utils.process_img import get_rotate_crop_image

        boxes = engine(pixels, use_det=True, use_cls=False, use_rec=False).boxes
        if boxes is None or len(boxes) < 2:
            return 0
        boxes = sorted(
            boxes, key=lambda b: -(b[:, 0].max() - b[:, 0].min()) * (b[:, 1].max() - b[:, 1].min())
        )
        boxes = boxes[:12]
        tall = sum(1 for b in boxes if b[:, 1].max() - b[:, 1].min() > 1.5 * (b[:, 0].max() - b[:, 0].min()))
        crops = [get_rotate_crop_image(pixels, b.astype("float32")) for b in boxes]
        labels = [label for label, _score in engine.text_cls(crops).cls_res]
        flipped = sum(1 for label in labels if str(label) == "180") > 0.6 * len(labels)
    except Exception:
        return 0  # an engine without these parts: keep the picture as it is
    if tall > 0.6 * len(boxes):
        return 270 if flipped else 90
    return 180 if flipped else 0


def upright_picture(content: bytes):
    """The picture as a person would hold it: EXIF, transparency and text orientation applied."""
    picture = load_picture(content)
    with _lock_run:
        angle = upright_angle(_ocr_engine(), _pixels(picture))
    return picture.rotate(angle, expand=True) if angle else picture


def model_jpeg(picture) -> bytes:
    """A picture sized for the model: at most MAX_SEND_SIDE on its long side."""
    picture = picture.copy()
    picture.thumbnail((MAX_SEND_SIDE, MAX_SEND_SIDE))
    out = io.BytesIO()
    picture.save(out, format="JPEG", quality=85)
    return out.getvalue()


def is_blank(picture) -> bool:
    low, high = picture.convert("L").getextrema()
    return high - low < 24


def _read_pixels(pixels) -> Reading:
    with _lock_run:
        # The flags stick to a RapidOCR engine, so every call names all three.
        return _reading(_ocr_engine()(pixels, use_det=True, use_cls=True, use_rec=True))


def _words(result) -> list[tuple]:
    """(text, x0, y0, x1, y1, score) per word, from word boxes when RapidOCR gave them."""
    words = []
    for entry in getattr(result, "word_results", None) or ():
        # A blank page gives one bare word (text, score, None) where a line of words is expected.
        is_bare_word = len(entry) == 3 and isinstance(entry[1], (int, float))
        for word in [entry] if is_bare_word else entry:
            if not word or word[2] is None:
                continue
            text, score, box = word
            text = (text or "").strip()
            if not text:
                continue
            xs = [float(p[0]) for p in box]
            ys = [float(p[1]) for p in box]
            words.append((text, min(xs), min(ys), max(xs), max(ys), float(score)))
    if words:
        return words
    boxes = getattr(result, "boxes", None)
    texts = getattr(result, "txts", None) or ()
    scores = getattr(result, "scores", None) or ()
    if boxes is None:
        return []
    for box, text, score in zip(boxes, texts, scores, strict=False):
        text = (text or "").strip()
        if not text:
            continue
        xs = [float(p[0]) for p in box]
        ys = [float(p[1]) for p in box]
        words.append((text, min(xs), min(ys), max(xs), max(ys), float(score)))
    return words


def _reading(result) -> Reading:
    words = _words(result)
    if not words:
        return Reading("", False, False)
    scores = [w[5] for w in words]
    is_order = order_doc.is_order(order_doc.summarize(words))
    return Reading(
        text=order_doc.document_text(words),
        is_order=is_order,
        confident=order_doc.is_confident(scores),
    )


def ocr_document_bytes(content: bytes) -> Reading:
    """OCR one picture. Cached per content."""
    return _memo("image", content, lambda: _read_pixels(_pixels(upright_picture(content))))


def _pdf_pages(content: bytes, max_pages: int) -> tuple[list[PdfPage], int]:
    """A page with its own text is read from the file: exact, and thousands of times faster than OCR.
    Only pages without usable text are rendered and OCR'd, and a doubtful one keeps its picture.
    Blank pages are left out."""
    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError(
            "PDF OCR needs the optional ocr extra: pip install 'lumen_assistant[ocr]'"
        ) from exc
    from PIL import Image

    doc = fitz.open(stream=content, filetype="pdf")
    try:
        total = doc.page_count
        pages = []
        for index in range(min(total, max_pages)):
            page = doc[index]
            words = [(w[4], w[0], w[1], w[2], w[3]) for w in page.get_text("words")]
            if sum(len(w[0]) for w in words) >= MIN_PAGE_CHARS:
                pages.append(PdfPage(index + 1, order_doc.document_text(words), True, None))
                continue
            pixmap = page.get_pixmap(dpi=RENDER_DPI)
            picture = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            if is_blank(picture):
                continue
            reading = ocr_document_bytes(pixmap.tobytes("png"))
            jpeg = None if reading.confident else model_jpeg(picture)
            pages.append(PdfPage(index + 1, reading.text, reading.confident, jpeg))
        return pages, total
    finally:
        doc.close()


def ocr_pdf_pages(content: bytes, max_pages: int = 50) -> tuple[list[PdfPage], int]:
    return _memo(f"pdf:{max_pages}", content, lambda: _pdf_pages(content, max_pages))


def ocr_pdf_bytes(content: bytes, max_pages: int = 50) -> tuple[str, int, int, bool]:
    """Returns (text, pages_read, pages_total, confident). Doubtful pages are marked in the text."""
    pages, total = ocr_pdf_pages(content, max_pages)
    parts = []
    for page in pages:
        body = page.text
        if not page.confident:
            note = "[Low OCR confidence: text may be wrong.]"
            body = f"{body}\n{note}" if body else note
        if body:
            parts.append(f"--- Page {page.number} ---\n{body}")
    confident = bool(pages) and all(p.confident for p in pages)
    return "\n\n".join(parts), len(pages), total, confident


def pdf_page_images(content: bytes, budget: int, max_pages: int = 50) -> list[bytes]:
    """JPEG of each doubtful scanned page, in page order, at most budget of them."""
    pages, _total = ocr_pdf_pages(content, max_pages)
    return [p.jpeg for p in pages if p.jpeg][:budget]


def render_pdf_page(content: bytes, number: int) -> bytes:
    """One page (1-based) as a JPEG sized for the model."""
    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError(
            "PDF OCR needs the optional ocr extra: pip install 'lumen_assistant[ocr]'"
        ) from exc
    from PIL import Image

    doc = fitz.open(stream=content, filetype="pdf")
    try:
        if not 1 <= number <= doc.page_count:
            raise ValueError(f"The file has {doc.page_count} page(s).")
        pixmap = doc[number - 1].get_pixmap(dpi=150)
        return model_jpeg(Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples))
    finally:
        doc.close()
