# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""One row per installed app: when its source was last indexed, how much, and whether the run failed.

Written only by chat/engine/app_knowledge/indexer.py.
"""

from frappe.model.document import Document


class LumenAppKnowledgeSync(Document):
    pass
