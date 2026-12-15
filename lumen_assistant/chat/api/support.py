# Lumen - Support (Tickets & Feedback) API
# Copyright (C) 2025-2026 Aniket Dutta
#
# Proprietary License

"""Answer ratings and product feedback, kept on this site.

Ratings live on the rated Lumen Chat Message (``rating``, ``rating_reasons``, ``rating_comment``).
Product feedback and the satisfaction pulse are Comments on Lumen Chat Settings, so administrators
read them in that form's timeline. Support tickets went to the old hosted Helpdesk and are not
available; the ``support_tickets`` capability is off, so the screens are hidden.
"""

import json
import platform
import shutil
import subprocess  # nosec

import frappe
from frappe import _
from frappe.utils import add_days, cint, getdate, today
from frappe.utils.caching import redis_cache

from lumen_assistant.chat.gate import assert_chat_access as _assert_chat_access

from ..doctype.lumen_chat_user_preferences.lumen_chat_user_preferences import LumenChatUserPreferences
from ._rate_limits import rate_limit, session_user_or_ip

PREFERENCES_DOCTYPE = "Lumen Chat User Preferences"
MAX_RATING_LOOKUP = 100
PULSE_MIN_USER_MESSAGES = 5
PULSE_SHOWN_COOLDOWN_DAYS = 14
PULSE_DISMISSED_COOLDOWN_DAYS = 30
PULSE_SUBMIT_SAVEPOINT = "lumen_pulse_submit"


def _coerce_env(environment: dict | str | None) -> dict | None:
    """Accept a dict or a JSON string from form data; return a dict or None."""
    if environment in (None, ""):
        return None
    if isinstance(environment, str):
        try:
            return json.loads(environment)
        except (ValueError, TypeError):
            return {"raw": environment}
    return environment


def _coerce_ids(attachment_ids: list | str | None) -> list | None:
    """Accept a list or a JSON-string list from form data; return list or None.

    Unlike _coerce_env, malformed input drops to None rather than being
    preserved: an id that fails to parse can't reference a real File, so
    forwarding it would just be garbage. Dropping it is the safe choice.
    """
    if attachment_ids in (None, ""):
        return None
    if isinstance(attachment_ids, str):
        try:
            parsed = json.loads(attachment_ids)
        except (ValueError, TypeError):
            return None
        return parsed or None
    return attachment_ids or None


@frappe.whitelist(methods=["GET"])
def get_environment() -> dict:
    """Server-side environment metadata attached to support reports.

    Fetched when the Help & Feedback modal opens; the browser adds its own
    half (user agent, platform, language) before submitting. Ordered so the
    versions support asks for first read first, with the full app inventory
    last.
    """
    apps = _installed_app_versions()

    return {
        "lumen_version": apps.get("lumen_assistant", "unknown"),
        "frappe_version": apps.get("frappe", "unknown"),
        "erpnext_version": apps.get("erpnext", "not installed"),
        "python_version": platform.python_version(),
        "bench_version": _bench_version(),
        "installed_apps": ", ".join(f"{app} {version}" for app, version in apps.items()),
    }


def _installed_app_versions() -> dict[str, str]:
    """Return {app: version} for every app installed on this site.

    Deliberately not frappe.utils.change_log.get_versions — that shells out to
    `git rev-parse` once per app to resolve branch names we don't report, which
    turns a dictionary lookup into ~20 subprocesses.
    """
    versions = {}
    for app in sorted(frappe.get_installed_apps()):
        try:
            versions[app] = frappe.get_attr(f"{app}.__version__") or "unknown"
        except Exception:
            versions[app] = "unknown"
    return versions


@redis_cache(ttl=60 * 60 * 24)
def _bench_version() -> str:
    """Return the bench CLI version, or "unknown" if bench isn't reachable.

    Bench usually lives outside the site's virtualenv, so the import path only
    works on installs that pip-installed it alongside Frappe (frappe_docker);
    everywhere else we ask the CLI. Cached for a day — this only moves when
    bench itself is upgraded, which restarts the workers anyway.
    """
    try:
        from importlib.metadata import version

        return version("frappe-bench")
    except Exception:
        pass

    bench_bin = shutil.which("bench")
    if not bench_bin:
        return "unknown"

    try:
        # Fixed argv, resolved binary, no user input.
        result = subprocess.run(  # nosemgrep: frappe-subprocess-exec
            [bench_bin, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
    except Exception:
        return "unknown"

    return result.stdout.strip() or "unknown"


@frappe.whitelist(methods=["POST"])
def submit_feedback(
    rating: int | str | None = None,
    comment: str | None = None,
    category: str | None = None,
    environment: dict | str | None = None,
) -> dict:
    """Submit product/service feedback for the current user.

    Returns {feedback_id}. Deliberately carries no conversation
    reference: the feedback form never asks for one, so sending it would be
    undisclosed collection. Tickets ask, and attach the transcript.
    """
    return _save_feedback(
        rating=cint(rating) if rating not in (None, "") else None,
        comment=comment,
        category=category or "General",
        environment=_coerce_env(environment),
    )


FEEDBACK_MARKER = "lumen-feedback"


def _save_feedback(rating, comment, category, environment=None, contact_ok=False) -> dict:
    """One Comment on Lumen Chat Settings per piece of feedback; the JSON body keeps it listable."""
    body = {
        "marker": FEEDBACK_MARKER,
        "rating": rating,
        "category": category,
        "comment": (comment or "").strip()[:4000] or None,
        "environment": environment,
        "contact_ok": bool(contact_ok),
    }
    doc = frappe.get_doc(
        {
            "doctype": "Comment",
            "comment_type": "Info",
            "reference_doctype": "Lumen Chat Settings",
            "reference_name": "Lumen Chat Settings",
            "comment_email": frappe.session.user,
            "content": json.dumps(body),
        }
    ).insert(ignore_permissions=True)
    return {"feedback_id": doc.name}


@frappe.whitelist(methods=["POST"])
def list_my_feedback() -> list:
    """List the current user's submitted feedback."""
    rows = frappe.get_all(
        "Comment",
        filters={
            "reference_doctype": "Lumen Chat Settings",
            "comment_type": "Info",
            "owner": frappe.session.user,
            "content": ["like", f'%"{FEEDBACK_MARKER}"%'],
        },
        fields=["name", "content", "creation"],
        order_by="creation desc",
        limit=100,
    )
    result = []
    for row in rows:
        try:
            body = json.loads(row.content)
        except ValueError:
            continue
        result.append(
            {
                "feedback_id": row.name,
                "rating": body.get("rating"),
                "category": body.get("category"),
                "comment": body.get("comment"),
                "created_at": str(row.creation),
            }
        )
    return result


def _require_own_answer(message_id: str) -> None:
    """Throw unless message_id is an assistant message the caller received.

    The rating is written on the message row, so this check is what stops a crafted request
    rating another user's answer.
    """
    owned = frappe.db.exists(
        "Lumen Chat Message",
        {"message_id": message_id, "user": frappe.session.user, "role": "assistant"},
    )
    if not message_id or not owned:
        frappe.throw(_("You can only rate your own answers."), frappe.PermissionError)


def _coerce_reasons(reasons: list | str | None) -> list | None:
    """Accept a list or a JSON-string list from form data; malformed input reads as no reasons."""
    parsed = _coerce_ids(reasons)
    return parsed if isinstance(parsed, list) else None


@frappe.whitelist(methods=["POST"])
@rate_limit(session_user_or_ip, limit=30, seconds=60)
def rate_answer(
    message_id: str,
    reaction: str,
    reasons: list | str | None = None,
    comment: str | None = None,
) -> dict:
    """Record the caller's thumbs up/down on one assistant answer.

    Returns {feedback_id}.
    """
    _assert_chat_access()
    _require_own_answer(message_id)
    if reaction not in ("up", "down"):
        frappe.throw(_("Unknown reaction."), frappe.ValidationError)
    name = frappe.db.get_value("Lumen Chat Message", {"message_id": message_id, "role": "assistant"}, "name")
    frappe.db.set_value(
        "Lumen Chat Message",
        name,
        {
            "rating": reaction,
            "rating_reasons": json.dumps(_coerce_reasons(reasons) or []),
            "rating_comment": (comment or "").strip()[:2000] or None,
        },
        update_modified=False,
    )
    return {"feedback_id": name}


@frappe.whitelist(methods=["POST"])
@rate_limit(session_user_or_ip, limit=30, seconds=60)
def withdraw_answer_rating(message_id: str) -> dict:
    """Withdraw the caller's reaction to one assistant answer. Returns {withdrawn: bool}."""
    _assert_chat_access()
    _require_own_answer(message_id)
    name = frappe.db.get_value("Lumen Chat Message", {"message_id": message_id, "role": "assistant"}, "name")
    had = bool(frappe.db.get_value("Lumen Chat Message", name, "rating"))
    frappe.db.set_value(
        "Lumen Chat Message",
        name,
        {"rating": None, "rating_reasons": None, "rating_comment": None},
        update_modified=False,
    )
    return {"withdrawn": had}


@frappe.whitelist(methods=["GET"])
@rate_limit(session_user_or_ip, limit=60, seconds=60)
def answer_ratings(session_id: str) -> dict:
    """The caller's reactions to the answers in one session: {message_id: {reaction, reasons}}.

    Reads only the caller's own assistant messages in that session (the 100 most recent), so a
    crafted session_id yields nothing.
    """
    _assert_chat_access()
    rows = frappe.get_all(
        "Lumen Chat Message",
        filters={
            "session_id": session_id,
            "user": frappe.session.user,
            "role": "assistant",
            "rating": ("is", "set"),
        },
        fields=["message_id", "rating", "rating_reasons"],
        order_by="creation desc",
        limit=MAX_RATING_LOOKUP,
    )
    return {
        row.message_id: {"reaction": row.rating, "reasons": _coerce_reasons(row.rating_reasons) or []}
        for row in rows
    }


@frappe.whitelist(methods=["POST"])
@rate_limit(session_user_or_ip, limit=5, seconds=3600)
def submit_pulse(rating: int, comment: str | None = None, contact_ok: bool = False) -> dict:
    """Submit the periodic satisfaction pulse (1-5) for the current user. Returns {feedback_id}.

    Refused until the user has sent enough messages to have been shown the card. Each shown
    card takes one answer.
    """
    _assert_chat_access()
    user = frappe.session.user
    if _user_message_count(user) < PULSE_MIN_USER_MESSAGES:
        frappe.throw(_("The feedback pulse isn't available yet."), frappe.PermissionError)
    # Locks the row so two concurrent sends for one card cannot both pass the check.
    prefs = frappe.db.get_value(
        PREFERENCES_DOCTYPE,
        user,
        ["feedback_pulse_shown", "feedback_pulse_submitted"],
        as_dict=True,
        for_update=True,
    )
    if not _pulse_card_open(prefs):
        frappe.throw(_("You've already rated Lumen this time. Thank you!"), frappe.ValidationError)

    frappe.db.savepoint(PULSE_SUBMIT_SAVEPOINT)
    frappe.db.set_value(PREFERENCES_DOCTYPE, user, "feedback_pulse_submitted", today(), update_modified=False)
    try:
        return _save_feedback(
            rating=cint(rating), comment=comment, category="Pulse", contact_ok=bool(cint(contact_ok))
        )
    except Exception as e:
        # A failed save must not use up the card.
        frappe.db.rollback(save_point=PULSE_SUBMIT_SAVEPOINT)
        frappe.log_error(title="Support submit_pulse failed", message=str(e))
        frappe.throw(_("Couldn't save your rating. Please try again."))


def _pulse_card_open(prefs: dict | None) -> bool:
    """A card was shown (mark_pulse_shown stamps the day) and nothing was sent since that day."""
    if not prefs or not prefs.feedback_pulse_shown:
        return False
    submitted = prefs.feedback_pulse_submitted
    return not submitted or getdate(submitted) < getdate(prefs.feedback_pulse_shown)


@frappe.whitelist(methods=["GET"])
def pulse_state() -> dict:
    """Whether the pulse card is due: the next-pulse date has come and the user has sent enough."""
    _assert_chat_access()
    return {"due": _pulse_due(frappe.session.user)}


def _pulse_due(user: str) -> bool:
    next_date = frappe.db.get_value(PREFERENCES_DOCTYPE, user, "feedback_pulse_next")
    if next_date and getdate(next_date) > getdate(today()):
        return False
    return _user_message_count(user) >= PULSE_MIN_USER_MESSAGES


def _user_message_count(user: str) -> int:
    return frappe.db.count("Lumen Chat Message", {"user": user, "role": "user"})


def _set_pulse_dates(user: str, values: dict) -> None:
    # db.set_value skips the controller, whose validate keeps these dates out of user saves.
    LumenChatUserPreferences.get_or_create_preferences(user)
    frappe.db.set_value(PREFERENCES_DOCTYPE, user, values, update_modified=False)


@frappe.whitelist(methods=["POST"])
def mark_pulse_shown() -> dict:
    """The pulse card was shown: open its one-answer window and ask again in two weeks.

    Only a due card opens a window, so calling this at will cannot buy extra answers.
    """
    _assert_chat_access()
    user = frappe.session.user
    if _pulse_due(user):
        _set_pulse_dates(
            user,
            {
                "feedback_pulse_shown": today(),
                "feedback_pulse_next": add_days(today(), PULSE_SHOWN_COOLDOWN_DAYS),
            },
        )
    return {"ok": True}


@frappe.whitelist(methods=["POST"])
def dismiss_pulse() -> dict:
    """The user dismissed the pulse card: leave them alone for a month."""
    _assert_chat_access()
    _set_pulse_dates(
        frappe.session.user, {"feedback_pulse_next": add_days(today(), PULSE_DISMISSED_COOLDOWN_DAYS)}
    )
    return {"ok": True}
