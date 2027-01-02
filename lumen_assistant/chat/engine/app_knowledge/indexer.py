# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Build the app knowledge index (plan §5.6) from every installed app's source and the site's
customisation records.

Rows live in the Lumen App Knowledge Entry DocType, one Lumen App Knowledge Sync row per app.
Incremental: every row of a file carries that file's SHA-1 (file_hash); a file whose hash is
unchanged is not re-parsed, a deleted file's rows are dropped.
Runs as a background job after migrate (``sync_after_migrate``), daily (incremental rebuild), and from
the Refetch / Rebuild buttons in Lumen Chat Settings; each site record re-indexes on save (doc_events).
"""

import ast
import hashlib
import json
import os
import re

import frappe
from frappe.utils import now_datetime

from lumen_assistant.chat.engine import app_knowledge as ak
from lumen_assistant.chat.engine.constants import (
    INDEX_EXCLUDE_SUFFIXES,
    INDEX_EXCLUDES,
    INDEX_MAX_FILE_BYTES,
    SOURCE_EXTENSIONS,
)

CONTENT_CHARS = 20000
FLUSH_ROWS = 500  # rows buffered before one bulk insert
PATH_CHARS = 255  # the Entry's path, symbol and title columns
SHORT_CHARS = 140  # every other Data column
BULK_FIELDS = ("name", "owner", "creation", "modified", "modified_by", "docstatus", "idx", *ak.COLUMNS)
LIFECYCLE = {
    "autoname",
    "before_naming",
    "before_validate",
    "validate",
    "before_save",
    "before_insert",
    "after_insert",
    "on_update",
    "on_update_after_submit",
    "before_submit",
    "on_submit",
    "before_cancel",
    "on_cancel",
    "on_trash",
    "after_delete",
    "before_rename",
    "after_rename",
    "on_change",
    "db_insert",
    "db_update",
    "onload",
}
STANDARD_JSON_KINDS = (
    "workspace",
    "print_format",
    "web_form",
    "notification",
    "dashboard_chart",
    "number_card",
    "workflow",
    "dashboard",
)
CODE_FIELDS = (
    "html",
    "css",
    "style",
    "script",
    "javascript",
    "condition",
    "message",
    "subject",
    "query",
    "report_script",
    "response",
    "response_html",
    "main_section",
    "main_section_html",
    "client_script",
    "template",
    "topic",
    "content",
    "assign_condition",
    "unassign_condition",
    "request_url",
    "header",
    "document_type",
    "workflow_state_field",
)
# Site records tied to an app through their module (plan §5.6): DocType -> (title field, filters).
# Keep in sync with hooks.py doc_events for on_update / on_trash.
SITE_RECORDS = {
    "Page": ("title", {"standard": "No"}),
    "Web Page": ("title", {}),
    "Web Template": ("name", {"standard": 0}),
    "Workspace": ("label", {}),
    "Custom HTML Block": ("name", {}),
    "Report": ("report_name", {"is_standard": "No"}),
    "Print Format": ("name", {"standard": "No"}),
    "Server Script": ("name", {"disabled": 0}),
    "Client Script": ("name", {"enabled": 1}),
    "Lumen Page": ("title", {}),
    "Lumen Knowledge": ("title", {"enabled": 1}),
    "Custom Field": ("label", {}),
    "Property Setter": ("name", {}),
    "Workflow": ("workflow_name", {}),
    "DocType": ("name", {"custom": 1}),
    "Notification": ("name", {"enabled": 1}),
    "Web Form": ("title", {}),
    "Dashboard": ("dashboard_name", {}),
    "Dashboard Chart": ("chart_name", {}),
    "Number Card": ("label", {}),
    "Letter Head": ("letter_head_name", {}),
    "Assignment Rule": ("name", {"disabled": 0}),
    "Webhook": ("name", {"enabled": 1}),
    "Email Template": ("name", {}),
    "Auto Email Report": ("name", {}),
    "Scheduled Job Type": ("method", {"stopped": 0}),
    "Auto Repeat": ("name", {"disabled": 0}),
}
# Child tables / full docs required for useful search content.
RICH_SITE_RECORDS = frozenset({"Workflow", "DocType", "Web Form", "Notification", "Webhook"})


# ── per-file extraction ──────────────────────────────────────────────────────


def _row(kind, path, line_start=1, line_end=None, symbol="", title="", summary="", content=""):
    return {
        "kind": kind,
        "path": path,
        "line_start": line_start,
        "line_end": line_end or line_start,
        "symbol": symbol,
        "title": title,
        "summary": summary[:2000],
        "content": content[:CONTENT_CHARS],
        "record_doctype": None,
        "record_name": None,
    }


def _module_path(path: str) -> str:
    mod = path[:-3].replace("/", ".")
    return mod[: -len(".__init__")] if mod.endswith(".__init__") else mod


def _decorator_name(node) -> str:
    target = node.func if isinstance(node, ast.Call) else node
    return ast.unparse(target)


def _kw(node, name):
    if isinstance(node, ast.Call):
        for kw in node.keywords:
            if kw.arg == name:
                return ast.unparse(kw.value)
    return None


def _python_rows(
    path: str, text: str, doctype_folder: str | None, include_helpers: bool = False
) -> list[dict]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    lines = text.splitlines()
    rows = []

    def segment(node):
        return "\n".join(lines[node.lineno - 1 : getattr(node, "end_lineno", node.lineno)])

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        whitelist = next((d for d in node.decorator_list if _decorator_name(d).endswith("whitelist")), None)
        if whitelist is None:
            continue
        params = [a.arg for a in node.args.args + node.args.kwonlyargs if a.arg not in ("self", "cls")]
        dotted = f"{_module_path(path)}.{node.name}"
        rows.append(
            _row(
                "api",
                path,
                node.lineno,
                node.end_lineno,
                symbol=dotted,
                title=node.name,
                summary=f"{dotted}({', '.join(params)}) methods={_kw(whitelist, 'methods') or 'any'} "
                f"allow_guest={_kw(whitelist, 'allow_guest') or 'False'}. {ast.get_docstring(node) or ''}",
                content=segment(node),
            )
        )

    if doctype_folder:
        for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
            methods = [n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            hooks = sorted(m.name for m in methods if m.name in LIFECYCLE)
            rows.append(
                _row(
                    "controller",
                    path,
                    cls.lineno,
                    cls.end_lineno,
                    symbol=doctype_folder,
                    title=cls.name,
                    summary=f"class {cls.name}({', '.join(ast.unparse(b) for b in cls.bases)}); "
                    f"lifecycle hooks: {', '.join(hooks) or 'none'}; "
                    f"methods: {', '.join(m.name for m in methods)}",
                    content=segment(cls)[:4000],
                )
            )
            for m in methods:
                rows.append(
                    _row(
                        "controller",
                        path,
                        m.lineno,
                        m.end_lineno,
                        symbol=doctype_folder,
                        title=f"{cls.name}.{m.name}",
                        summary=(ast.get_docstring(m) or "").split("\n")[0],
                        content=segment(m),
                    )
                )
    if include_helpers:
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if any(_decorator_name(d).endswith("whitelist") for d in node.decorator_list):
                continue
            rows.append(
                _row(
                    "controller",
                    path,
                    node.lineno,
                    node.end_lineno,
                    symbol=doctype_folder or frappe.scrub(node.name),
                    title=node.name,
                    summary=(ast.get_docstring(node) or "Override helper").split("\n")[0],
                    content=segment(node),
                )
            )
    return rows


def _hooks_rows(path: str, text: str) -> list[dict]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    lines = text.splitlines()
    rows = []
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [getattr(node, "target", None)]
        for t in targets:
            if isinstance(t, ast.Name):
                src = "\n".join(lines[node.lineno - 1 : node.end_lineno])
                rows.append(
                    _row("hooks", path, node.lineno, node.end_lineno, symbol=t.id, title=t.id, content=src)
                )
    return rows


FORM_ON = re.compile(r"frappe\.ui\.form\.on\(\s*[\"']([^\"']+)[\"']")
LIST_SETTINGS = re.compile(r"frappe\.listview_settings\[\s*[\"']([^\"']+)[\"']\s*\]")
FORM_EVENT = re.compile(r"^\s*(?:async\s+)?([a-z_]\w*)\s*(?::\s*(?:async\s+)?function\s*)?\(\s*(?:frm|listview)\b", re.M)
BUTTON = re.compile(r"(?:add_custom_button|add_inner_button|add_action_item|add_menu_item|add_button)\(\s*(?:__\()?\s*[\"']([^\"']+)")
SET_QUERY = re.compile(r"set_query\(\s*[\"']([^\"']+)")


def _form_script_row(path: str, text: str, symbol: str) -> dict:
    targets = sorted(set(FORM_ON.findall(text)) | set(LIST_SETTINGS.findall(text)))
    events = sorted(set(FORM_EVENT.findall(text)) - {"if", "for", "while", "function"})
    buttons = sorted(set(BUTTON.findall(text)))
    queries = sorted(set(SET_QUERY.findall(text)))
    return _row(
        "form_script",
        path,
        1,
        text.count("\n") + 1,
        symbol=symbol,
        title=os.path.basename(path),
        summary=f"form.on: {', '.join(targets) or '-'}; events: {', '.join(events) or '-'}; "
        f"buttons: {', '.join(buttons) or '-'}; queries: {', '.join(queries) or '-'}",
        content=text,
    )


PROVIDE = re.compile(r"frappe\.provide\(\s*[\"']([\w.]+)[\"']")
ASSIGN = re.compile(
    r"^\s*((?:[A-Za-z_$][\w$]*\.)+[\w$]+)\s*=\s*(?:async\s+)?(?:function|class|\(|\{|[\w$]+\s*=>)", re.M
)
DECL = re.compile(r"^(?:export\s+)?(?:async\s+)?(?:function|class)\s+([\w$]+)", re.M)


def public_js_names(text: str) -> list[str]:
    """Namespaces, functions and classes a public JS file defines (client_api_reference uses it)."""
    return sorted(set(PROVIDE.findall(text)) | set(ASSIGN.findall(text)) | set(DECL.findall(text)))


def _json_rows(kind: str, path: str, text: str, folder: str) -> list[dict]:
    try:
        data = json.loads(text)
    except ValueError:
        return []
    if not isinstance(data, dict):
        return []
    if kind == "doctype":
        fields = [
            f"{f.get('fieldname')}:{f.get('fieldtype')}"
            + (
                f"({f.get('options')})"
                if f.get("options") and f.get("fieldtype") in ("Link", "Table", "Select")
                else ""
            )
            for f in data.get("fields") or []
            if f.get("fieldname")
        ]
        roles = sorted({p.get("role") for p in data.get("permissions") or [] if p.get("role")})
        flags = [k for k in ("istable", "issingle", "is_submittable", "is_tree", "custom") if data.get(k)]
        return [
            _row(
                "doctype",
                path,
                symbol=folder,
                title=data.get("name") or folder,
                summary=f"module {data.get('module')}; {', '.join(flags) or 'regular'}; "
                f"naming {data.get('autoname') or 'hash'}; roles {', '.join(roles)}",
                content="fields: " + ", ".join(fields),
            )
        ]
    if kind == "report":
        cols = [c.get("fieldname") or c.get("label") for c in data.get("columns") or []]
        filters = [f.get("fieldname") for f in data.get("filters") or []]
        return [
            _row(
                "report",
                path,
                symbol=folder,
                title=data.get("name") or folder,
                summary=f"{data.get('report_type')} on {data.get('ref_doctype')}; "
                f"columns {', '.join([c for c in cols if c]) or '-'}; "
                f"filters {', '.join([f for f in filters if f]) or '-'}",
                content=data.get("query") or data.get("report_script") or "",
            )
        ]
    if kind == "desk_page":
        roles = [r.get("role") for r in data.get("roles") or []]
        return [
            _row(
                "desk_page",
                path,
                symbol=data.get("name") or folder,
                title=data.get("title") or data.get("name") or folder,
                summary=f"Desk page /app/{data.get('name') or folder}; roles {', '.join([r for r in roles if r]) or 'all'}",
            )
        ]
    links = [
        lk.get("link_to") or lk.get("label")
        for lk in (data.get("links") or []) + (data.get("shortcuts") or [])
    ]
    code = {k: data[k] for k in CODE_FIELDS if isinstance(data.get(k), str) and data[k]}
    return [
        _row(
            kind,
            path,
            symbol=data.get("name") or folder,
            title=data.get("title") or data.get("label") or data.get("name") or folder,
            summary=f"{kind} for {data.get('doc_type') or data.get('document_type') or data.get('module') or '-'}; "
            f"links {', '.join([lk for lk in links if lk])[:500] or '-'}",
            content=json.dumps(code)[:CONTENT_CHARS],
        )
    ]


TEMPLATE_TAG = re.compile(r"{%-?\s*(extends|include|block|import|from)\s+([^%]+?)-?%}")
HEADING = re.compile(r"^(#{1,3})\s+(.+)$", re.M)


def _doc_rows(path: str, text: str) -> list[dict]:
    marks = [(m.start(), m.group(2).strip()) for m in HEADING.finditer(text)] or [(0, os.path.basename(path))]
    rows = []
    for i, (start, title) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        body = text[start:end]
        line = text.count("\n", 0, start) + 1
        rows.append(_row("doc", path, line, line + body.count("\n"), symbol=title, title=title, content=body))
    return rows


def extract(app: str, path: str, text: str, root: str) -> list[dict]:
    """Rows for one file; `path` is relative to the app's repository root."""
    parts = path.split("/")
    name = parts[-1]
    stem, ext = os.path.splitext(name)
    folder = parts[-2] if len(parts) > 1 else ""
    parent = parts[-3] if len(parts) > 2 else ""

    if name == "modules.txt":
        mods = [m.strip() for m in text.splitlines() if m.strip()]
        return [_row("module", path, symbol=app, title=f"{app} modules", summary=", ".join(mods))]
    if name == "patches.txt":
        rows = []
        for i, line in enumerate(text.splitlines(), 1):
            mod = line.split("#")[0].strip()
            if not mod or mod.startswith("["):
                continue
            real_root = os.path.realpath(root)
            mod_path = os.path.realpath(os.path.join(real_root, *mod.split()[0].split(".")) + ".py")
            doc = ""
            if (
                os.path.commonpath([real_root, mod_path]) == real_root
                and os.path.isfile(mod_path)
                and not os.path.islink(mod_path)
            ):
                try:
                    with open(mod_path, encoding="utf-8") as fh:  # nosemgrep: frappe-security-file-traversal
                        doc = ast.get_docstring(ast.parse(fh.read())) or ""
                except (OSError, SyntaxError, ValueError):
                    doc = ""
            rows.append(
                _row("patch", path, i, symbol=mod, title=mod, summary=doc.split("\n")[0], content=doc)
            )
        return rows
    if stem.lower().startswith("readme") or (ext == ".md" and "docs" in parts):
        return _doc_rows(path, text)
    if name == "hooks.py" and len(parts) == 2:
        return _hooks_rows(path, text)

    base = re.sub(r"_(list|tree)$", "", stem)
    if parent == "doctype" and (stem == folder or base == folder):
        if ext == ".json" and stem == folder:
            return _json_rows("doctype", path, text, folder)
        if ext == ".py" and stem == folder:
            return _python_rows(path, text, folder)
        if ext == ".js":
            return [_form_script_row(path, text, folder)]
    if parent == "report" and stem == folder:
        if ext == ".json":
            return _json_rows("report", path, text, folder)
        if ext == ".js":
            filters = sorted(set(re.findall(r"fieldname\s*:\s*[\"'](\w+)", text)))
            return [
                _row(
                    "report",
                    path,
                    1,
                    symbol=folder,
                    title=name,
                    summary="filters " + ", ".join(filters),
                    content=text,
                )
            ]
        if ext == ".py":
            return [
                _row("report", path, 1, symbol=folder, title=name, summary="Script Report Python", content=text)
            ]
    if parent == "page" and stem == folder:
        if ext == ".json":
            return _json_rows("desk_page", path, text, folder)
        if ext in (".js", ".html", ".py"):
            return [_row("desk_page", path, 1, symbol=folder, title=name, content=text)] + (
                _python_rows(path, text, None) if ext == ".py" else []
            )
    if parent in STANDARD_JSON_KINDS and stem == folder and ext == ".json":
        return _json_rows(parent, path, text, folder)
    if "www" in parts:
        idx = parts.index("www")
        route = "/".join(parts[idx + 1 :])
        route = re.sub(r"(/?index)?\.(html|py|md|js|css)$", "", route)
        rows = [_row("www_page", path, 1, symbol="/" + route, title="/" + route, content=text)]
        return rows + (_python_rows(path, text, None) if ext == ".py" else [])
    if "templates" in parts and ext in (".html", ".jinja"):
        tags = [f"{t} {v.strip()}" for t, v in TEMPLATE_TAG.findall(text)]
        return [
            _row("template", path, 1, symbol=path, title=name, summary="; ".join(tags)[:2000], content=text)
        ]
    if ext == ".js":
        rows = []
        targets = sorted(set(FORM_ON.findall(text)) | set(LIST_SETTINGS.findall(text)))
        if targets:
            for target in targets:
                rows.append(_form_script_row(path, text, frappe.scrub(target)))
        elif BUTTON.search(text) or SET_QUERY.search(text):
            rows.append(_form_script_row(path, text, stem))
        if "public" in parts:
            names = public_js_names(text)
            rows.append(
                _row(
                    "public_js",
                    path,
                    1,
                    symbol=(names or [name])[0],
                    title=name,
                    summary=", ".join(names),
                    content=text,
                )
            )
        return rows
    if ext == ".py":
        override_file = "override" in parts or "overrides" in parts
        folder_hint = frappe.scrub(stem) if override_file else None
        return _python_rows(path, text, folder_hint, include_helpers=override_file)
    return []


# ── walking an app ───────────────────────────────────────────────────────────


def app_root(app: str) -> str:
    return os.path.realpath(os.path.dirname(frappe.get_app_path(app)))


def app_version(app: str, root: str) -> str:
    """Git commit when the app is a git checkout, else its __version__."""
    real_root = os.path.realpath(root)
    head = os.path.realpath(os.path.join(real_root, ".git", "HEAD"))
    try:
        if os.path.commonpath([real_root, head]) != real_root:
            raise OSError("path outside app root")
        with open(head) as fh:  # nosemgrep: frappe-security-file-traversal
            ref = fh.read().strip()
        if ref.startswith("ref: "):
            ref_path = os.path.realpath(os.path.join(real_root, ".git", ref[5:]))
            if os.path.commonpath([real_root, ref_path]) != real_root:
                raise OSError("ref outside app root")
            with open(ref_path) as fh:  # nosemgrep: frappe-security-file-traversal
                return fh.read().strip()[:12]
        return ref[:12]
    except OSError:
        try:
            return str(frappe.get_attr(f"{app}.__version__"))
        except Exception:
            return ""


def indexable(path: str) -> bool:
    name = os.path.basename(path)
    if any(part in INDEX_EXCLUDES or part.startswith(".") for part in path.split("/")):
        return False
    if name.endswith(INDEX_EXCLUDE_SUFFIXES):
        return False
    return (
        name.endswith(SOURCE_EXTENSIONS)
        or name in ("modules.txt", "patches.txt")
        or name.lower().startswith("readme")
    )


def iter_files(root: str):
    """Relative paths of indexable files. Symlinks are never followed, so nothing outside the app."""
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames if d not in INDEX_EXCLUDES and not d.startswith(".")]
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if os.path.islink(full) or not indexable(rel):
                continue
            try:
                if os.path.getsize(full) > INDEX_MAX_FILE_BYTES:
                    continue
            except OSError:
                continue
            yield rel, full


# ── storage (Lumen App Knowledge Entry / Sync) ──────────────────────────────


def _entry_table():
    return frappe.qb.DocType(ak.ENTRY)


def _delete_entries(conditions) -> None:
    """DELETE FROM Entry WHERE every condition `conditions(table)` returns."""
    table = _entry_table()
    query = frappe.qb.from_(table).delete()
    for condition in conditions(table):
        query = query.where(condition)
    query.run()


def _delete_app_files(app: str) -> None:
    """Every file-derived entry of an app; site-record entries stay."""
    _delete_entries(lambda t: [t.app == app, t.record_doctype.isnull()])


def _delete_paths(app: str, paths: list[str]) -> None:
    for start in range(0, len(paths), FLUSH_ROWS):
        chunk = paths[start : start + FLUSH_ROWS]
        _delete_entries(lambda t, chunk=chunk: [t.app == app, t.path.isin(chunk)])


def _entry_values(app: str, version: str, rows: list[dict], file_hash: str | None) -> list[tuple]:
    """Bulk-insert tuples in BULK_FIELDS order; Data columns are clipped to their length."""
    stamp, user = now_datetime(), frappe.session.user or "Administrator"
    values = []
    for row in rows:
        row = {**row, "app": app, "app_version": version, "file_hash": file_hash, "last_indexed": stamp}
        row["content_hash"] = hashlib.sha1((row.get("content") or "").encode()).hexdigest()[:16]
        for column in ("path", "symbol", "title"):
            row[column] = (row.get(column) or "")[:PATH_CHARS]
        for column in ("app", "app_version", "kind", "record_doctype", "record_name"):
            row[column] = (row.get(column) or None) and str(row[column])[:SHORT_CHARS]
        name = frappe.generate_hash(length=10)
        values.append((name, user, stamp, stamp, user, 0, 0, *[row.get(c) for c in ak.COLUMNS]))
    return values


def _flush(values: list[tuple]) -> None:
    if values:
        frappe.db.bulk_insert(ak.ENTRY, list(BULK_FIELDS), values)
        values.clear()


def _insert(app: str, version: str, rows: list[dict], file_hash: str | None = None) -> None:
    """Write rows now in one bulk insert. The file walk batches across files with _entry_values and _flush."""
    _flush(_entry_values(app, version, rows, file_hash))


def _write_sync(app: str, **values) -> None:
    """Create or update the app's Lumen App Knowledge Sync row (no commit; the caller decides)."""
    values.setdefault("is_custom", int(ak.is_custom_app(app)))
    if frappe.db.exists(ak.SYNC, app):
        frappe.db.set_value(ak.SYNC, app, values, update_modified=False)
        return
    frappe.get_doc({"doctype": ak.SYNC, "app": app, **values}).insert(ignore_permissions=True)


def _count_app_entries(app: str) -> int:
    return frappe.db.count(
        ak.ENTRY,
        {"app": app, "record_doctype": ("is", "not set"), "kind": ("!=", ak.FILE_MARKER)},
    )


def _known_hashes(app: str) -> dict:
    """path -> file_hash for every file of the app that is already indexed."""
    rows = frappe.get_all(
        ak.ENTRY,
        filters={"app": app, "file_hash": ("is", "set")},
        fields=["path", "file_hash"],
        distinct=True,
        limit_page_length=0,
    )
    return {r["path"]: r["file_hash"] for r in rows}


def index_app(app: str, full: bool = False) -> dict:
    """Re-parse the app's changed files into Entry rows and refresh its Sync row.

    An unchanged file (same SHA-1 as the file_hash on its rows) is skipped; a changed file has its
    rows replaced; a file that is gone has its rows removed. Does not commit: rebuild() does.
    """
    root = app_root(app)
    version = app_version(app, root)
    if full:
        _delete_app_files(app)
    known = {} if full else _known_hashes(app)
    seen, parsed, buffer = set(), 0, []
    for rel, full_path in iter_files(root):
        seen.add(rel)
        try:
            # iter_files walks `root` with followlinks=False, so `full_path` stays inside the app.
            with open(full_path, "rb") as fh:  # nosemgrep: frappe-security-file-traversal
                raw = fh.read()
        except OSError:
            continue
        digest = hashlib.sha1(raw).hexdigest()
        if known.get(rel) == digest:
            continue
        rows = extract(app, rel, raw.decode("utf-8", errors="replace"), root)
        if rel in known:
            frappe.db.delete(ak.ENTRY, {"app": app, "path": rel})
        buffer += _entry_values(app, version, rows or [_row(ak.FILE_MARKER, rel)], digest)
        parsed += 1
        if len(buffer) >= FLUSH_ROWS:
            _flush(buffer)
    _flush(buffer)
    gone = sorted(set(known) - seen)
    _delete_paths(app, gone)
    table = _entry_table()
    (
        frappe.qb.update(table)
        .set(table.app_version, version)
        .where(table.app == app)
        .where(table.record_doctype.isnull())
        .where(table.app_version.isnull() | (table.app_version != version))
        .run()
    )
    _write_sync(
        app,
        app_version=version,
        last_synced=now_datetime(),
        file_count=len(seen),
        entry_count=_count_app_entries(app),
        status="Idle",
        last_error="",
    )
    return {"parsed": parsed, "removed": len(gone)}


# ── site records ─────────────────────────────────────────────────────────────


def _module_apps() -> dict:
    return {m.name: m.app_name for m in frappe.get_all("Module Def", fields=["name", "app_name"])}


def _record_is_active(doctype: str, doc) -> bool:
    """Whether a site customisation should stay in the searchable index."""
    if doctype == "DocType":
        return bool(int(doc.get("custom") or 0))
    if doctype in ("Workflow", "Email Template", "Letter Head", "Dashboard"):
        return True
    if int(doc.get("disabled") or 0):
        return False
    if doc.get("enabled") is not None and not int(doc.get("enabled") or 0):
        return False
    if doc.get("stopped") is not None and int(doc.get("stopped") or 0):
        return False
    return True


def _rich_record_payload(doctype: str, name: str) -> dict:
    """Load child tables / field lists so Workflows and Desk DocTypes are searchable."""
    full = frappe.get_doc(doctype, name)
    data = full.as_dict()
    if doctype == "Workflow":
        return {
            "document_type": full.document_type,
            "is_active": full.is_active,
            "workflow_state_field": full.workflow_state_field,
            "override_status": getattr(full, "override_status", None),
            "states": [
                {
                    "state": s.state,
                    "doc_status": s.doc_status,
                    "allow_edit": s.allow_edit,
                    "style": getattr(s, "style", None),
                }
                for s in (full.states or [])
            ],
            "transitions": [
                {
                    "state": t.state,
                    "action": t.action,
                    "next_state": t.next_state,
                    "allowed": t.allowed,
                    "condition": t.condition,
                    "allow_self_approval": getattr(t, "allow_self_approval", None),
                }
                for t in (full.transitions or [])
            ],
        }
    if doctype == "DocType":
        fields = [
            f"{f.fieldname}:{f.fieldtype}"
            + (f"({f.options})" if f.options and f.fieldtype in ("Link", "Table", "Select") else "")
            for f in (full.fields or [])
            if f.fieldname
        ]
        return {
            "module": full.module,
            "issingle": full.issingle,
            "is_submittable": full.is_submittable,
            "istable": full.istable,
            "autoname": full.autoname,
            "fields": fields,
            "permissions": sorted({p.role for p in (full.permissions or []) if p.role}),
        }
    if doctype == "Web Form":
        return {
            "doc_type": full.doc_type,
            "route": full.route,
            "published": full.published,
            "client_script": full.client_script,
            "fields": [
                f"{r.fieldname}:{r.fieldtype}" for r in (full.web_form_fields or []) if r.fieldname
            ],
        }
    if doctype == "Notification":
        return {
            "document_type": full.document_type,
            "event": full.event,
            "channel": full.channel,
            "enabled": full.enabled,
            "condition": full.condition,
            "subject": full.subject,
            "message": full.message,
            "recipients": [
                {"receiver_by_document_field": r.receiver_by_document_field, "receiver_by_role": r.receiver_by_role}
                for r in (full.recipients or [])
            ],
        }
    if doctype == "Webhook":
        return {
            "webhook_doctype": full.webhook_doctype,
            "webhook_docevent": full.webhook_docevent,
            "enabled": full.enabled,
            "request_url": full.request_url,
            "request_method": getattr(full, "request_method", None),
            "condition": full.condition,
        }
    return {k: data.get(k) for k in CODE_FIELDS if data.get(k)}


def record_rows(doctype: str, doc: dict, module_apps: dict) -> tuple[str, list[dict]]:
    title_field = SITE_RECORDS[doctype][0]
    target = (
        doc.get("dt")
        or doc.get("reference_doctype")
        or doc.get("doc_type")
        or doc.get("document_type")
        or doc.get("webhook_doctype")
        or doc.get("ref_doctype")
        or ""
    )
    app = module_apps.get(doc.get("module")) or "site"
    if doctype in RICH_SITE_RECORDS:
        try:
            code = _rich_record_payload(doctype, doc["name"])
            target = (
                code.get("document_type")
                or code.get("doc_type")
                or code.get("webhook_doctype")
                or target
            )
        except Exception:
            extra = ("options", "value", "depends_on", "fetch_from", "fieldname", "fieldtype", "reqd", "default")
            code = {k: doc[k] for k in CODE_FIELDS + extra if doc.get(k) not in (None, "")}
    else:
        extra = ("options", "value", "depends_on", "fetch_from", "fieldname", "fieldtype", "reqd", "default")
        code = {k: doc[k] for k in CODE_FIELDS + extra if doc.get(k) not in (None, "")}
    summary_bits = [f"{doctype} {doc['name']}"]
    if target:
        summary_bits.append(f"on {target}")
    if doctype == "Workflow" and isinstance(code, dict):
        states = [s.get("state") for s in code.get("states") or [] if s.get("state")]
        actions = sorted({t.get("action") for t in code.get("transitions") or [] if t.get("action")})
        summary_bits.append(f"states {', '.join(states) or '-'}")
        summary_bits.append(f"actions {', '.join(actions) or '-'}")
        summary_bits.append("active" if code.get("is_active") else "inactive")
    row = _row(
        frappe.scrub(doctype),
        "",
        0,
        symbol=target or doc["name"],
        title=str(doc.get(title_field) or doc["name"]),
        summary="; ".join(summary_bits),
        content=json.dumps(code, default=str),
    )
    row["record_doctype"], row["record_name"] = doctype, doc["name"]
    return app, [row]


def _record_fields(doctype: str) -> list[str]:
    meta = frappe.get_meta(doctype)
    wanted = (
        "name",
        "module",
        "dt",
        "reference_doctype",
        "doc_type",
        "document_type",
        "webhook_doctype",
        "ref_doctype",
        "fieldname",
        "property",
        "enabled",
        "disabled",
        "stopped",
        "is_active",
        "custom",
        SITE_RECORDS[doctype][0],
    )
    return list(
        dict.fromkeys(
            f
            for f in (
                *wanted,
                *CODE_FIELDS,
                "options",
                "value",
                "depends_on",
                "fetch_from",
                "fieldname",
                "fieldtype",
                "reqd",
                "default",
            )
            if f == "name" or meta.has_field(f)
        )
    )



def _record_digest(rows: list[dict]) -> str:
    """Stable hash for a site record's indexed rows (matches _entry_values content_hash)."""
    parts = sorted(
        hashlib.sha1((row.get("content") or "").encode()).hexdigest()[:16] for row in rows
    )
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


def _known_record_hashes() -> dict[tuple[str, str], str]:
    """(record_doctype, record_name) -> digest for every site-record entry group."""
    rows = frappe.get_all(
        ak.ENTRY,
        filters={"record_doctype": ("is", "set")},
        fields=["record_doctype", "record_name", "content_hash"],
        limit_page_length=0,
    )
    grouped: dict[tuple[str, str], list[str]] = {}
    for row in rows:
        key = (row["record_doctype"], row["record_name"])
        grouped.setdefault(key, []).append(row.get("content_hash") or "")
    return {key: hashlib.sha1("|".join(sorted(parts)).encode()).hexdigest()[:16] for key, parts in grouped.items()}


def index_site_records() -> int:
    """Upsert site-record entries: skip unchanged records, drop ones that no longer exist."""
    if not frappe.db.table_exists(ak.ENTRY):
        return 0
    module_apps = _module_apps()
    known = _known_record_hashes()
    seen: set[tuple[str, str]] = set()
    updated, buffer = 0, []
    for doctype, (_title, filters) in SITE_RECORDS.items():
        if not frappe.db.exists("DocType", doctype):
            continue
        meta = frappe.get_meta(doctype)
        filters = {k: v for k, v in filters.items() if meta.has_field(k)}
        for doc in frappe.get_all(
            doctype, filters=filters, fields=_record_fields(doctype), limit_page_length=5000
        ):
            key = (doctype, doc["name"])
            seen.add(key)
            app, rows = record_rows(doctype, doc, module_apps)
            digest = _record_digest(rows)
            if known.get(key) == digest:
                continue
            frappe.db.delete(ak.ENTRY, {"record_doctype": doctype, "record_name": doc["name"]})
            buffer += _entry_values(app, "", rows, None)
            updated += 1
            if len(buffer) >= FLUSH_ROWS:
                _flush(buffer)
    _flush(buffer)
    for doctype, name in set(known) - seen:
        frappe.db.delete(ak.ENTRY, {"record_doctype": doctype, "record_name": name})
    return updated


def index_site_record(doc, method=None):
    """doc_events hook: re-index one customisation record on save, drop it on delete.

    Runs inside the saving request, so it neither commits nor raises.
    """
    if doc.doctype not in SITE_RECORDS:
        return
    try:
        frappe.db.delete(ak.ENTRY, {"record_doctype": doc.doctype, "record_name": doc.name})
        if method != "on_trash" and _record_is_active(doc.doctype, doc):
            values = {f: doc.get(f) for f in _record_fields(doc.doctype)}
            app, rows = record_rows(doc.doctype, values, _module_apps())
            _insert(app, "", rows)
    except Exception:
        # Before the first migrate the Entry table does not exist yet; nothing to keep in sync.
        if frappe.db.table_exists(ak.ENTRY):
            frappe.log_error(title="Lumen app index: record update failed", message=frappe.get_traceback())


# ── jobs ─────────────────────────────────────────────────────────────────────


def _drop_uninstalled(installed: list[str]) -> None:
    """Remove the entries and Sync rows of apps that are no longer installed."""
    _delete_entries(lambda t: [t.record_doctype.isnull(), t.app.notin(installed)])
    sync = frappe.qb.DocType(ak.SYNC)
    frappe.qb.from_(sync).delete().where(sync.app.notin(installed)).run()


def _index_apps(apps: list[str], full: bool) -> dict:
    """Index each app in its own transaction, so one failure leaves the others (and itself) intact."""
    totals = {"apps": 0, "parsed": 0, "removed": 0}
    for app in apps:
        _write_sync(app, status="Running")
        frappe.db.commit()  # nosemgrep: frappe-manual-commit - background job: Frappe does not commit for us
        try:
            counts = index_app(app, full=full)
        except Exception:
            frappe.db.rollback()
            error = frappe.get_traceback()
            frappe.log_error(title=f"Lumen app index: {app} failed", message=error)
            _write_sync(app, status="Error", last_error=error[-1000:])
            frappe.db.commit()  # nosemgrep: frappe-manual-commit - background job: persist error status per app
            continue
        frappe.db.commit()  # nosemgrep: frappe-manual-commit - background job: commit each indexed app independently
        totals["apps"] += 1
        totals["parsed"] += counts["parsed"]
        totals["removed"] += counts["removed"]
    return totals


def _record_status(label: str, totals: dict) -> None:
    entries = frappe.db.count(ak.ENTRY, {"kind": ("!=", ak.FILE_MARKER)})
    status = (
        f"{now_datetime().strftime('%Y-%m-%d %H:%M')}: {label}: {entries} entries stored in the database; "
        f"{totals['apps']} apps indexed, {totals.get('records', 0)} site records, "
        f"{totals['parsed']} files re-read, {totals['removed']} files removed."
    )
    frappe.db.set_single_value("Lumen Chat Settings", "knowledge_index_status", status, update_modified=False)
    frappe.db.commit()  # nosemgrep: frappe-manual-commit - background job: Frappe does not commit for us


def rebuild(full: bool = False) -> dict:
    """Background job: bring the index up to date for every installed app and the site records.

    `full=True` also drops and re-reads every file, instead of skipping files whose hash is unchanged.
    """
    installed = frappe.get_installed_apps()
    _drop_uninstalled(installed)
    totals = _index_apps(installed, full)
    try:
        totals["records"] = index_site_records()
    except Exception:
        frappe.db.rollback()
        frappe.log_error(title="Lumen app index: site records failed", message=frappe.get_traceback())
        totals["records"] = 0
    frappe.db.commit()  # nosemgrep: frappe-manual-commit - background job: commit site records before status update
    _record_status("Full rebuild" if full else "Update", totals)
    return totals


def refetch(custom_only: bool = True, full: bool = False) -> dict:
    """Background job: re-read custom apps plus Desk customisations (Workflow, scripts, …).

    Unchanged app files are skipped unless `full`. Site records are always re-synced so
    Workflow/Notification/etc. appear even after fixture imports that skipped doc_events.
    """
    installed = frappe.get_installed_apps()
    apps = [a for a in installed if not custom_only or ak.is_custom_app(a)]
    totals = _index_apps(apps, full)
    try:
        totals["records"] = index_site_records()
    except Exception:
        frappe.db.rollback()
        frappe.log_error(title="Lumen app index: site records failed", message=frappe.get_traceback())
        totals["records"] = 0
    frappe.db.commit()  # nosemgrep: frappe-manual-commit - background job: commit site records before status update
    _record_status("Refetch of custom apps" if custom_only else "Refetch", totals)
    return totals


def _migrated_apps() -> list[str] | None:
    """Apps bench migrate just touched, when the framework exposes the list."""
    for source in (
        getattr(frappe.flags, "migrated_apps", None),
        getattr(getattr(frappe.local, "flags", None), "migrated_apps", None),
    ):
        if source:
            return [app for app in source if isinstance(app, str)]
    return None


def sync_after_migrate() -> dict:
    """Background job after bench migrate: index migrated apps incrementally and sync site records.

    When Frappe does not publish ``migrated_apps``, only custom apps are re-read (same as Refetch
    Custom Apps in Lumen Chat Settings); site records are still updated incrementally.
    """
    installed = frappe.get_installed_apps()
    _drop_uninstalled(installed)
    migrated = _migrated_apps()
    if migrated is not None:
        apps = [app for app in migrated if app in installed]
        totals = _index_apps(apps, full=False) if apps else {"apps": 0, "parsed": 0, "removed": 0}
        label = f"After migrate ({', '.join(apps) or 'none'})"
    else:
        apps = [a for a in installed if ak.is_custom_app(a)]
        totals = _index_apps(apps, full=False)
        label = "After migrate (custom apps; use Refetch Custom Apps any time)"
    try:
        totals["records"] = index_site_records()
    except Exception:
        frappe.db.rollback()
        frappe.log_error(title="Lumen app index: site records failed", message=frappe.get_traceback())
        totals["records"] = 0
    frappe.db.commit()  # nosemgrep: frappe-manual-commit - background job: commit site records before status update
    _record_status(label, totals)
    return totals


def _enqueue(method: str, **kwargs):
    frappe.enqueue(
        f"lumen_assistant.chat.engine.app_knowledge.indexer.{method}",
        queue="long",
        job_id="lumen-knowledge-index",  # one writer at a time, whichever button asked
        deduplicate=True,
        enqueue_after_commit=True,
        **kwargs,
    )


def enqueue_rebuild(*args, **kwargs):
    """Daily scheduler hook: queue an incremental rebuild of every installed app."""
    _enqueue("rebuild", full=False)


def enqueue_after_migrate(*args, **kwargs):
    """after_migrate / post-install hook: migrated apps, or custom apps when the list is hidden."""
    _enqueue("sync_after_migrate")


def enqueue_refetch_custom(*args, **kwargs):
    """Queue a refetch of custom apps only (unchanged files skipped). Used from Chat Settings."""
    _enqueue("refetch", custom_only=True, full=False)


def enqueue_refetch(*args, **kwargs):
    """Alias for enqueue_refetch_custom."""
    enqueue_refetch_custom(*args, **kwargs)
