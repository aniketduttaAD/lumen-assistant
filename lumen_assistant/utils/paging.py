"""One way for a tool that returns a list to page it and say how much was left out."""

OFFSET_SCHEMA = {
    "type": "integer",
    "minimum": 0,
    "default": 0,
    "description": "Entries to skip. Pass next_offset from the last answer to read on.",
}


def _whole(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def page(items: list, arguments: dict, default: int = 50, maximum: int = 100) -> tuple[list, dict]:
    """(the asked-for slice, the fields that describe it)."""
    limit = min(max(_whole(arguments.get("limit"), default), 1), maximum)
    offset = max(_whole(arguments.get("offset"), 0), 0)
    shown = items[offset : offset + limit]
    return shown, page_info(len(items), offset, len(shown))


def page_info(total: int, offset: int, shown: int) -> dict:
    info = {"total_count": total, "has_more": offset + shown < total}
    if info["has_more"]:
        info["next_offset"] = offset + shown
    return info
