# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Installed-app knowledge: Lumen App Knowledge Entry rows built from installed source and site
records (indexer.py), searched here. A cache, not data: rebuildable at any time.

Storage is MariaDB (the Entry and Sync DocTypes), so it is shared by every worker and survives a
bench move, with no file on disk.
"""

import re
from functools import lru_cache, reduce
from operator import add, or_

import frappe
from pypika import Order
from pypika.terms import Case

from lumen_assistant.chat.engine.constants import KNOWLEDGE_SECONDARY_APPS

ENTRY = "Lumen App Knowledge Entry"
SYNC = "Lumen App Knowledge Sync"
# A file that yields no rows still gets one of these, so its hash is remembered and the file is not
# re-read on every run. Never returned by search() or entries_for() unless asked for by kind.
FILE_MARKER = "file_marker"
COLUMNS = (
    "app",
    "app_version",
    "kind",
    "path",
    "line_start",
    "line_end",
    "symbol",
    "title",
    "summary",
    "content",
    "content_hash",
    "file_hash",
    "last_indexed",
    "record_doctype",
    "record_name",
)
SNIPPET_CHARS = 1200
MAX_QUERY_WORDS = 12
_FT_INDEX = "lumen_ak_content_ft"


def is_custom_app(app: str) -> bool:
    return app not in KNOWLEDGE_SECONDARY_APPS


def is_built() -> bool:
    """True once at least one entry exists (the index has run)."""
    return bool(frappe.get_all(ENTRY, pluck="name", limit=1))


def _app_info(app: str) -> dict:
    hooks = frappe.get_hooks(app_name=app)
    title = (hooks.get("app_title") or [app])[0]
    description = (hooks.get("app_description") or [""])[0]
    try:
        version = frappe.get_attr(f"{app}.__version__")
    except Exception:
        version = ""
    try:
        modules = frappe.get_module_list(app)
    except Exception:
        modules = []
    return {"app": app, "title": title, "description": description, "version": version, "modules": modules}


def installed_apps() -> list[dict]:
    """Every installed app with title, description, version and modules; custom apps first."""
    apps = [_app_info(app) for app in frappe.get_installed_apps()]
    return sorted(apps, key=lambda a: (a["app"] in KNOWLEDGE_SECONDARY_APPS, a["app"]))


@lru_cache(maxsize=1)
def _fulltext_index_ready() -> bool:
    table = f"tab{ENTRY}"
    return bool(
        frappe.db.sql(
            """
            SELECT 1 FROM information_schema.STATISTICS
            WHERE table_schema = DATABASE()
              AND table_name = %s
              AND index_name = %s
              AND index_type = 'FULLTEXT'
            LIMIT 1
            """,
            (table, _FT_INDEX),
        )
    )


def _boolean_fulltext(words: list[str], *, require_all: bool = True) -> str:
    parts = []
    for word in words:
        cleaned = re.sub(r"[^\w]+", "", word)
        if len(cleaned) < 2:
            continue
        token = cleaned + "*" if len(cleaned) > 3 else cleaned
        parts.append(f"+{token}" if require_all else token)
    return " ".join(parts)


def _run_fulltext_query(
    boolean_q: str,
    first_word: str,
    *,
    app: str | None,
    kind: str | None,
    kinds: tuple | None,
    limit: int,
) -> list[dict] | None:
    table = f"tab{ENTRY}"
    field_list = ", ".join(f"`{c}`" for c in COLUMNS)
    conditions = ["MATCH(`title`, `summary`, `content`, `path`, `symbol`) AGAINST (%s IN BOOLEAN MODE)"]
    values: list = [boolean_q]
    if app:
        conditions.append("`app` = %s")
        values.append(app)
    if kind:
        conditions.append("`kind` = %s")
        values.append(kind)
    else:
        conditions.append("`kind` != %s")
        values.append(FILE_MARKER)
    if kinds:
        placeholders = ", ".join(["%s"] * len(kinds))
        conditions.append(f"`kind` IN ({placeholders})")
        values.extend(kinds)
    secondary_apps = list(KNOWLEDGE_SECONDARY_APPS)
    secondary_placeholders = ", ".join(["%s"] * len(secondary_apps))
    custom_first = f"CASE WHEN `app` IN ({secondary_placeholders}) THEN 1 ELSE 0 END"
    symbol_boost = "(CASE WHEN `symbol` LIKE %s THEN 2 ELSE 0 END + CASE WHEN `title` LIKE %s THEN 1 ELSE 0 END)"
    order = (
        f"({custom_first}) ASC, "
        f"{symbol_boost} DESC, "
        "MATCH(`title`, `summary`, `content`, `path`, `symbol`) AGAINST (%s IN BOOLEAN MODE) DESC"
    )
    values.extend(secondary_apps)
    prefix = f"{first_word}%"
    values.extend([prefix, prefix, boolean_q, limit])
    sql = (
        f"SELECT {field_list} FROM `{table}` WHERE "
        + " AND ".join(conditions)
        + f" ORDER BY {order} LIMIT %s"
    )
    try:
        return frappe.db.sql(sql, values, as_dict=True)
    except Exception:
        frappe.log_error(title="App knowledge FULLTEXT search failed")
        return None


def _search_fulltext(
    words: list[str],
    *,
    app: str | None,
    kind: str | None,
    kinds: tuple | None,
    limit: int,
) -> list[dict] | None:
    strict_q = _boolean_fulltext(words, require_all=True)
    if not strict_q:
        return None
    first_word = re.sub(r"[^\w]+", "", words[0])
    rows = _run_fulltext_query(strict_q, first_word, app=app, kind=kind, kinds=kinds, limit=limit)
    if rows:
        return rows
    # Relaxed OR-scored FULLTEXT pass avoids falling back to full-table LIKE scans on multi-word NL queries
    if len(words) > 1:
        relaxed_q = _boolean_fulltext(words, require_all=False)
        if relaxed_q and relaxed_q != strict_q:
            return _run_fulltext_query(relaxed_q, first_word, app=app, kind=kind, kinds=kinds, limit=limit)
    return rows


def _search_like(
    words: list[str],
    *,
    app: str | None,
    kind: str | None,
    kinds: tuple | None,
    limit: int,
) -> list[dict]:
    entry = frappe.qb.DocType(ENTRY)
    matches = []
    for word in words:
        pattern = f"%{word}%"
        matches.append(
            entry.symbol.like(pattern)
            | entry.title.like(pattern)
            | entry.summary.like(pattern)
            | entry.path.like(pattern)
            | entry.content.like(pattern)
        )
    score = reduce(add, [Case().when(m, 1).else_(0) for m in matches])
    secondary = Case().when(entry.app.isin(list(KNOWLEDGE_SECONDARY_APPS)), 1).else_(0)

    sql = frappe.qb.from_(entry).select(*[entry.field(c) for c in COLUMNS]).where(reduce(or_, matches))
    if app:
        sql = sql.where(entry.app == app)
    if kind:
        sql = sql.where(entry.kind == kind)
    else:
        sql = sql.where(entry.kind != FILE_MARKER)
    if kinds:
        sql = sql.where(entry.kind.isin(list(kinds)))
    return sql.orderby(secondary).orderby(score, order=Order.desc).limit(limit).run(as_dict=True)




def ensure_fulltext_index() -> bool:
    """Create FULLTEXT index lumen_ak_content_ft on Entry if missing (MariaDB/InnoDB)."""
    import frappe

    if frappe.db.db_type != "mariadb" and getattr(frappe.db, "db_type", None) not in (None, "mariadb", "mysql"):
        # SQLite/Postgres benches: skip; search uses LIKE fallback
        try:
            if frappe.conf.get("db_type") not in (None, "mariadb", "mysql"):
                return False
        except Exception:
            pass
    try:
        rows = frappe.db.sql(
            """
            SELECT INDEX_NAME FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA = DATABASE()
              AND TABLE_NAME = %s AND INDEX_NAME = %s
            LIMIT 1
            """,
            ("tabLumen App Knowledge Entry", "lumen_ak_content_ft"),
        )
        if rows:
            columns = frappe.db.sql(
                """
                SELECT COLUMN_NAME FROM information_schema.STATISTICS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = %s AND INDEX_NAME = %s
                ORDER BY SEQ_IN_INDEX
                """,
                ("tabLumen App Knowledge Entry", "lumen_ak_content_ft"),
            )
            names = [row[0] for row in columns]
            if names == ["title", "summary", "content", "path", "symbol"]:
                return True
            frappe.db.sql("ALTER TABLE `tabLumen App Knowledge Entry` DROP INDEX `lumen_ak_content_ft`")
            _fulltext_index_ready.cache_clear()
        frappe.db.sql(
            """
            ALTER TABLE `tabLumen App Knowledge Entry`
            ADD FULLTEXT INDEX `lumen_ak_content_ft` (`title`, `summary`, `content`, `path`, `symbol`)
            """
        )
        _fulltext_index_ready.cache_clear()
        frappe.logger("app_knowledge").info("Created FULLTEXT index lumen_ak_content_ft")
        return True
    except Exception as e:
        frappe.logger("app_knowledge").warning(f"FULLTEXT index ensure skipped: {e}")
        return False

def search(
    query: str,
    app: str | None = None,
    kind: str | None = None,
    limit: int = 20,
    kinds: tuple | None = None,
) -> list[dict]:
    """Ranked hits: custom apps first, then by relevance across symbol, title, path and content.

    `kinds` limits to those kinds. Uses MariaDB FULLTEXT on title/content/path when the index
    exists; otherwise falls back to LIKE scoring in the query builder.
    """
    words = re.findall(r"\w+", query or "")[:MAX_QUERY_WORDS]
    if not words:
        return []
    if _fulltext_index_ready():
        rows = _search_fulltext(words, app=app, kind=kind, kinds=kinds, limit=limit)
        if rows:
            return rows
    return _search_like(words, app=app, kind=kind, kinds=kinds, limit=limit)


def entries_for(*, app: str | None = None, kind: str | None = None, symbol: str | None = None) -> list[dict]:
    """Exact lookups (an app's DocTypes, a DocType's controller) without ranking."""
    filters = {col: value for col, value in (("app", app), ("kind", kind), ("symbol", symbol)) if value}
    if not kind:
        filters["kind"] = ("!=", FILE_MARKER)
    return frappe.get_all(ENTRY, filters=filters, fields=list(COLUMNS), order_by="path asc, line_start asc")


def cite(row: dict) -> str:
    """path:line, or the site record it came from."""
    if row.get("record_doctype"):
        return f"{row['record_doctype']}: {row['record_name']}"
    line = row.get("line_start")
    return f"{row['app']}/{row['path']}:{line}" if line else f"{row['app']}/{row['path']}"
