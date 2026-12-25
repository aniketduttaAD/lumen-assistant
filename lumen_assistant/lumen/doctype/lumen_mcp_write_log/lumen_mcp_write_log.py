# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Controller for Lumen MCP Write Log. Called by Frappe on trash. User instruction: Implement the plan as specified."""

import frappe
from frappe import _
from frappe.model.document import Document


class LumenMCPWriteLog(Document):
    def on_trash(self):
        frappe.throw(_("MCP write log rows cannot be deleted."))
