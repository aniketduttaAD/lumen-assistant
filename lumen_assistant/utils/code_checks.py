# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Checks on code an assistant is about to write, run before the approval card shows (plan §5.4,
§5.5). Errors go back to the model so it fixes the code first; warnings ride on the card.

- Python (Server Script, Script Report, run_python_code, Notification condition): sandbox
  check and compile().
- Jinja (Print Format, Notification, Email Template, Web Page, Web Template): parsed with the
  site's Jinja environment; Print Formats and Notifications also render against the latest record
  inside a savepoint that is rolled back.
- JS (Client Script, Custom HTML Block, Web Page, Web Form, Lumen Page, Page): frm.<name> and
  frappe.<namespace> checked against client_api_reference, frm.doc.<field> and
  frm.set_value("<field>") against the DocType's fields. Unknown names are warnings. The browser
  checks syntax on the card.
- HTML: tag balance (warnings).
"""

import ast
import re
from collections.abc import Iterable
from html.parser import HTMLParser
from typing import Any, Optional

import frappe
from frappe import _

from lumen_assistant.chat.api.current_code import (
    CARD_CODE_KEYS_BY_DOCTYPE,
    CODE_KEYS_BY_DOCTYPE,
    ROW_CODE_COLUMNS_BY_DOCTYPE,
)

# Records that run code or render templates: approval-required even in auto mode (§5.4).
CODE_DOCTYPES = frozenset(
    (
        *CODE_KEYS_BY_DOCTYPE,
        *CARD_CODE_KEYS_BY_DOCTYPE,
        *ROW_CODE_COLUMNS_BY_DOCTYPE,
        "Custom HTML Block",
        "Web Page",
        "Web Form",
        "Web Template",
        "Page",
        "Email Template",
        "Webhook",
        "Assignment Rule",
    )
)
WRITE_TOOLS = ("create_document", "update_document")
JS_FIELDS = {
    "Client Script": ("script",),
    "Custom HTML Block": ("script",),
    "Web Page": ("javascript",),
    "Web Form": ("client_script",),
    "Lumen Page": ("script",),
    "Page": ("script",),
    "Report": ("javascript",),
}
JINJA_FIELDS = {
    "Print Format": ("html",),
    "Notification": ("subject", "message"),
    "Email Template": ("subject", "response", "response_html"),
    "Web Page": ("main_section",),
    "Web Template": ("template",),
}
HTML_FIELDS = {
    "Custom HTML Block": ("html",),
    "Web Page": ("main_section_html",),
    "Lumen Page": ("html",),
    "Print Format": ("html",),
}
STANDARD_FIELDS = {
    "name",
    "owner",
    "creation",
    "modified",
    "modified_by",
    "docstatus",
    "idx",
    "doctype",
    "parent",
    "parentfield",
    "parenttype",
    "amended_from",
    "__islocal",
    "__unsaved",
    "__last_sync_on",
    "_comments",
    "_assign",
    "_liked_by",
    "_user_tags",
}
VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
}
FRM_CALL = re.compile(r"\bfrm\.([A-Za-z_]\w*)\b(?!\s*=[^=])")
FRM_DOC = re.compile(r"\bfrm\.doc\.([A-Za-z_]\w*)")
SET_VALUE = re.compile(
    r"\bfrm\.(?:set_value|set_df_property|toggle_display|toggle_reqd|toggle_enable|refresh_field)\(\s*[\"'](\w+)[\"']"
)
FRAPPE_NAME = re.compile(r"\bfrappe((?:\.[A-Za-z_]\w*)+)")
JINJA_TAG = re.compile(r"{%.*?%}|{{.*?}}|{#.*?#}", re.S)


def _payloads(tool_name: str, args: dict[str, Any]) -> Iterable[tuple[str, dict[str, Any], str | None]]:
    """(doctype, data, stored name) for each record a write tool call writes."""
    if not isinstance(args, dict):
        return
    doctype = args.get("doctype")
    if isinstance(args.get("data"), dict) and isinstance(doctype, str):
        yield doctype, args["data"], args.get("name") if tool_name == "update_document" else None
    for rec in args.get("records") or []:
        if isinstance(rec, dict):
            if isinstance(rec.get("data"), dict):
                yield rec.get("doctype") or doctype, rec["data"], None
            elif isinstance(doctype, str):
                yield doctype, rec, None


def _value(doctype: str, data: dict, name: str | None, field: str) -> Any:
    if field in data:
        return data[field]
    if name and isinstance(name, str):
        try:
            return frappe.db.get_value(doctype, name, field)
        except Exception:
            return None
    return None


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


# ── Python ───────────────────────────────────────────────────────────────────


def python_errors(code: str, label: str, mode: str = "exec") -> list[str]:
    try:
        ast.parse(code, filename=label, mode=mode)
        return []
    except SyntaxError as e:
        return [_("{0} line {1}: {2}").format(label, e.lineno, e.msg)]


# ── Jinja ────────────────────────────────────────────────────────────────────


def jinja_errors(source: str, label: str) -> list[str]:
    from jinja2 import TemplateSyntaxError

    try:
        frappe.get_jenv().parse(source)
        return []
    except TemplateSyntaxError as e:
        return [_("{0} line {1}: {2}").format(label, e.lineno, e.message)]


def render_errors(source: str, doctype: str | None, label: str) -> list[str]:
    """Render against the latest record the user can read, then roll back whatever it did."""
    if not doctype or not frappe.db.exists("DocType", doctype):
        return []
    try:
        latest = frappe.get_list(doctype, order_by="modified desc", limit_page_length=1, pluck="name")
    except frappe.PermissionError:
        return []
    if not latest:
        return []
    frappe.db.savepoint("lumen_render_check")
    try:
        # Dry-run render inside a rolled-back savepoint for authorised Desk users previewing templates.
        frappe.render_template(source, {"doc": frappe.get_doc(doctype, latest[0])})  # nosemgrep: frappe-ssti
        return []
    except Exception as e:
        return [_("{0} fails to render against {1} {2}: {3}").format(label, doctype, latest[0], str(e)[:300])]
    finally:
        frappe.db.rollback(save_point="lumen_render_check")


# ── HTML ─────────────────────────────────────────────────────────────────────


class _TagBalance(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack: list[tuple[str, int]] = []
        self.problems: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID_TAGS:
            self.stack.append((tag, self.getpos()[0]))

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        if not any(t == tag for t, _l in self.stack):
            self.problems.append(
                _("line {0}: </{1}> closes a tag that was never opened").format(self.getpos()[0], tag)
            )
            return
        while self.stack:
            open_tag, line = self.stack.pop()
            if open_tag == tag:
                break
            self.problems.append(_("line {0}: <{1}> is never closed").format(line, open_tag))


def html_warnings(html: str, label: str) -> list[str]:
    parser = _TagBalance()
    try:
        parser.feed(JINJA_TAG.sub("", html))
        parser.close()
    except Exception:
        return []
    problems = parser.problems + [
        _("line {0}: <{1}> is never closed").format(line, tag) for tag, line in parser.stack
    ]
    return [f"{label} {p}" for p in problems[:10]]


# ── JS ───────────────────────────────────────────────────────────────────────


def js_warnings(code: str, form_doctype: str | None, label: str) -> list[str]:
    from lumen_assistant.chat.engine.app_knowledge.references import client_api

    try:
        api = client_api()
    except Exception:
        return []
    warnings = []
    frm_names = set(api["frm_methods"]) | set(api["frm_properties"])
    for m in FRM_CALL.finditer(code):
        if m.group(1) not in frm_names:
            warnings.append(
                _("{0} line {1}: frm.{2} is not a form method or property on this site").format(
                    label, _line(code, m.start()), m.group(1)
                )
            )
    known = {n for names in api["names_by_app"].values() for n in names}
    # shortcut: checks the first namespace level only (frappe.db, frappe.ui), since object-literal
    # members are not parsed; parse them if wrong names slip through in practice.
    namespaces = {".".join(n.split(".")[:2]) for n in known if n.startswith("frappe.")}
    for m in FRAPPE_NAME.finditer(code):
        first = "frappe." + m.group(1).lstrip(".").split(".")[0]
        if first not in namespaces and first not in known:
            warnings.append(
                _("{0} line {1}: {2} is not defined by any installed app").format(
                    label, _line(code, m.start()), first
                )
            )
    if form_doctype and frappe.db.exists("DocType", form_doctype):
        fields = {f.fieldname for f in frappe.get_meta(form_doctype).fields} | STANDARD_FIELDS
        for m in list(FRM_DOC.finditer(code)) + list(SET_VALUE.finditer(code)):
            if m.group(1) not in fields:
                warnings.append(
                    _("{0} line {1}: {2} has no field {3}").format(
                        label, _line(code, m.start()), form_doctype, m.group(1)
                    )
                )
    return list(dict.fromkeys(warnings))[:20]


# ── entry point ──────────────────────────────────────────────────────────────


def check_record(doctype: str, data: dict, name: str | None = None) -> dict[str, list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    def val(field):
        return _value(doctype, data, name, field)

    if doctype == "Server Script" and isinstance(data.get("script"), str):
        from lumen_assistant.utils.sandbox_check import sandbox_problems

        errors += sandbox_problems(data["script"])
    if doctype == "Report" and isinstance(data.get("report_script"), str):
        errors += python_errors(data["report_script"], "report_script")
    if doctype == "Notification" and isinstance(data.get("condition"), str) and data["condition"].strip():
        errors += python_errors(data["condition"], "condition", "eval")

    for field in JINJA_FIELDS.get(doctype, ()):
        source = data.get(field)
        if not isinstance(source, str) or not source.strip():
            continue
        if doctype == "Web Page" and not val("dynamic_template"):
            continue
        parse = jinja_errors(source, field)
        errors += parse
        if not parse and doctype in ("Print Format", "Notification"):
            target = val("doc_type") if doctype == "Print Format" else val("document_type")
            errors += render_errors(source, target, field)

    for field in HTML_FIELDS.get(doctype, ()):
        if isinstance(data.get(field), str):
            warnings += html_warnings(data[field], field)

    for field in JS_FIELDS.get(doctype, ()):
        code = data.get(field)
        if isinstance(code, str) and code.strip():
            form_doctype = val("dt") if doctype == "Client Script" else None
            warnings += js_warnings(code, form_doctype, field)
    return {"errors": errors, "warnings": warnings}


def check_call(tool_name: str, args: Any) -> dict[str, list[str]]:
    """Errors and warnings for one tool call; empty lists when it writes no code."""
    out: dict[str, list[str]] = {"errors": [], "warnings": []}
    try:
        if tool_name == "run_python_code" and isinstance(args, dict) and isinstance(args.get("code"), str):
            out["errors"] += python_errors(args["code"], "code")
        if tool_name in WRITE_TOOLS:
            for doctype, data, name in _payloads(tool_name, args):
                if doctype in CODE_DOCTYPES:
                    found = check_record(doctype, data, name)
                    out["errors"] += found["errors"]
                    out["warnings"] += found["warnings"]
    except Exception:
        # A check that breaks must never block the write; the card and the save still guard it.
        frappe.log_error(title="Lumen code check failed", message=frappe.get_traceback())
    return out
