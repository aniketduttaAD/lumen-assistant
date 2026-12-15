# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""One searchable fact about an installed app's source or a site customisation record.

A cache, not data: rebuildable at any time from the installed source and the site's records.
Written only by chat/engine/app_knowledge/indexer.py, in bulk, so the controller stays empty.
"""

from frappe.model.document import Document


class LumenAppKnowledgeEntry(Document):
    pass
