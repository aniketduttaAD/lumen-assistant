# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Controller for Lumen Proposed Change. Frappe loads this from lumen_proposed_change.json module field. Called when approve_proposal in lumen_assistant/chat/customisation_queue.py saves the doc. No existing controller serves this doctype. User instruction: Implement the plan as specified."""

from frappe.model.document import Document


class LumenProposedChange(Document):
    pass
