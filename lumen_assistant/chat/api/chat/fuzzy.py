# Lumen Assistant - Chat search matching
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Typo-tolerant matching for chat search, on the standard library alone."""

from __future__ import annotations

import re
from difflib import get_close_matches

WORD = re.compile(r"\w+")
# Shorter words have too many near neighbours ("tax" / "tap") to correct safely.
FUZZY_MIN_LENGTH = 4
FUZZY_CUTOFF = 0.75


def rank(query: str, texts: list[str]) -> list[float]:
    """One score per text: 1.0 holds the whole query, less for word or near-word hits, 0 for no match.

    Every word of the query has to be found. A query with punctuation ("50%", "SO-0001") is
    matched literally, so codes and figures never match something merely similar.
    """
    needle = " ".join(query.lower().split())
    lowered = [(t or "").lower() for t in texts]
    literal_only = bool(re.search(r"[^\w\s]", needle))
    tokens = [] if literal_only else WORD.findall(needle)

    words = [set(WORD.findall(t)) for t in lowered] if tokens else []
    vocabulary = set().union(*words) if words else set()
    near = {
        token: set(get_close_matches(token, vocabulary, n=10, cutoff=FUZZY_CUTOFF))
        if len(token) >= FUZZY_MIN_LENGTH
        else set()
        for token in tokens
    }

    scores = []
    for i, text in enumerate(lowered):
        if needle in text:
            scores.append(1.0)
            continue
        hits = [0.8 if t in text else 0.5 if words[i] & near[t] else 0.0 for t in tokens]
        scores.append(0.9 * sum(hits) / len(hits) if hits and all(hits) else 0.0)
    return scores


def snippet(query: str, text: str, width: int = 90) -> str:
    """The part of ``text`` around the first query word found in it."""
    flat = " ".join((text or "").split())
    low = flat.lower()
    starts = [low.find(w) for w in [query.lower().strip(), *WORD.findall(query.lower())] if w and w in low]
    start = max(0, (starts[0] if starts else 0) - width // 3)
    part = flat[start : start + width]
    return f"{'…' if start else ''}{part}{'…' if start + width < len(flat) else ''}"
