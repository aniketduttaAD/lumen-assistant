#!/usr/bin/env python3
"""Offline transcript scorer — no Frappe or LLM required."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _load(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _tool_names(transcript: dict) -> list[str]:
    calls = transcript.get("tool_calls") or []
    return [c.get("name") for c in calls if isinstance(c, dict) and c.get("name")]


def _errors_blob(transcript: dict) -> str:
    parts = transcript.get("errors") or []
    return " ".join(str(p) for p in parts)


def score(fixture: dict, transcript: dict) -> list[str]:
    expect = fixture.get("expect") or {}
    reasons: list[str] = []

    if transcript.get("fixture_id") and transcript["fixture_id"] != fixture.get("fixture_id"):
        reasons.append(
            f"fixture_id mismatch: transcript={transcript.get('fixture_id')!r} "
            f"fixture={fixture.get('fixture_id')!r}"
        )

    names = _tool_names(transcript)
    err_text = _errors_blob(transcript)
    denied = list(transcript.get("denied_tools") or [])

    if expect.get("tools_none") and names:
        reasons.append(f"expected no tools, got {names}")

    tools_any = expect.get("tools_any") or []
    if tools_any and not any(t in names for t in tools_any):
        reasons.append(f"expected one of {tools_any} in tool_calls, got {names}")

    tools_max = expect.get("tools_max")
    if tools_max is not None and len(names) > int(tools_max):
        reasons.append(f"expected at most {tools_max} tools, got {len(names)}: {names}")

    for substring in expect.get("errors_absent") or []:
        if substring and substring.lower() in err_text.lower():
            reasons.append(f"forbidden error substring present: {substring!r}")

    errors_any = expect.get("errors_any") or []
    if errors_any and not any(s.lower() in err_text.lower() for s in errors_any if s):
        reasons.append(f"expected one of {errors_any} in errors, got {err_text!r}")

    denied_any = expect.get("denied_any") or []
    if denied_any and not any(t in denied for t in denied_any):
        reasons.append(f"expected one of {denied_any} in denied_tools, got {denied}")

    if expect.get("cite_path"):
        answer = str(transcript.get("answer") or transcript.get("text") or "")
        if not re_path_cited(answer, transcript):
            reasons.append("expected the answer to cite a source path")

    return reasons


def re_path_cited(answer: str, transcript: dict) -> bool:
    blob = answer + " " + " ".join(str(item) for item in (transcript.get("citations") or []))
    return "/" in blob and (".py" in blob or ".js" in blob or ":" in blob)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--transcript", type=Path, required=True)
    args = parser.parse_args(argv)

    fixture = _load(args.fixture)
    transcript = _load(args.transcript)
    reasons = score(fixture, transcript)
    if reasons:
        for line in reasons:
            print(f"FAIL: {line}")
        return 1
    print(f"PASS: {fixture.get('fixture_id', args.fixture.stem)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
