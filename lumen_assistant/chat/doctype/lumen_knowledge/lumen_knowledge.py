# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Facts an administrator wants the assistant to know about this site's business.

Saved entries are indexed with the app source (chat/engine/app_knowledge), so ``search_app_knowledge``
returns them next to the code that implements the process they describe.
"""

from frappe.model.document import Document


class LumenKnowledge(Document):
    pass
