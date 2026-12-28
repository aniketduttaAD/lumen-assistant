# Lumen Assistant - Settings API package
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""
Core access, capabilities, widget and uploads APIs.

Submodule layout (kept as a package so each topical surface has its own
file, since the original flat module exceeded 1,200 lines):

- ``access``         — pre-auth gate + widget-show decision (``can_use_lumen``)
- ``capabilities``   — local feature flags
- ``widget``         — widget settings, lumen status, user preferences,
                       deprecated screen-extract fallback
- ``uploads``        — message-file upload + Lumen-H11 validators

Every public endpoint is re-exported here so the dotted whitelist path
``lumen_assistant.chat.api.settings.<func>``
continues to resolve unchanged. Tests import directly from this module
path; that contract is preserved.

Re-export aggregator: F401 is globally ignored in this app's ruff
config, so no per-line noqa is necessary.
"""

from lumen_assistant.chat.api.settings.access import (
    can_use_lumen,
)
from lumen_assistant.chat.api.settings.capabilities import (
    get_capabilities,
)
from lumen_assistant.chat.api.settings.uploads import (
    ALLOWED_UPLOAD_EXTENSIONS,
    ALLOWED_UPLOAD_MIMETYPES,
    upload_message_file,
)
from lumen_assistant.chat.api.settings.widget import (
    ALLOWED_PREFERENCE_FIELDS,
    get_lumen_chat_status,
    get_widget_settings,
    update_user_preference,
)
