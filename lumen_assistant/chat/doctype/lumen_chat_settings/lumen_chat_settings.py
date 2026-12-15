# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Lumen Chat Settings: the Gemini key, the default model, token limits and team instructions."""

import frappe
from frappe import _
from frappe.model.document import Document


class LumenChatSettings(Document):
    def validate(self):
        from lumen_assistant.chat.engine.tokens import policy

        lines = [line for line in (self.role_daily_cost_limits or "").splitlines() if line.strip()]
        if len(policy.parse_role_limits(self.role_daily_cost_limits)) != len(lines):
            frappe.throw(_("Write each role limit as: Role = amount, one per line."))
        if self.model_prices_json:
            try:
                prices = frappe.parse_json(self.model_prices_json)
                for entry in prices.values():
                    priced = [k for k in ("price_input", "price_cached", "price_output") if k in entry]
                    assert len(priced) in (0, 3)
                    assert all(float(entry[k]) >= 0 for k in priced)
                    assert all(int(entry[k]) > 0 for k in ("context_window", "max_output") if k in entry)
            except (ValueError, TypeError, KeyError, AttributeError, AssertionError):
                frappe.throw(
                    _(
                        "Each model needs all of price_input, price_cached and price_output, or none. context_window and max_output must be positive numbers."
                    )
                )

        for fieldname in ("read_only_doctypes", "always_ask_doctypes"):
            for line in (self.get(fieldname) or "").replace(",", "\n").split("\n"):
                if line.strip() and not frappe.db.exists("DocType", line.strip(), cache=True):
                    frappe.throw(_("{0} is not a DocType.").format(line.strip()))

    def on_update(self):
        from lumen_assistant.chat.embed.apps import clear_routes_cache

        clear_routes_cache()


@frappe.whitelist(methods=["POST"])
def rebuild_knowledge_index() -> dict:
    """Queue a full rebuild of the app knowledge index: every installed app and the site records."""
    frappe.only_for("System Manager")
    frappe.enqueue(
        "lumen_assistant.chat.engine.app_knowledge.indexer.rebuild",
        queue="long",
        full=True,
        job_id="lumen-knowledge-index",
        deduplicate=True,
    )
    return {"queued": True}


@frappe.whitelist(methods=["POST"])
def refetch_app_knowledge() -> dict:
    """Queue a refetch of the custom apps only; files whose hash is unchanged are skipped."""
    frappe.only_for("System Manager")
    from lumen_assistant.chat.engine.app_knowledge.indexer import enqueue_refetch_custom

    enqueue_refetch_custom()
    return {"queued": True}
