# Lumen Assistant - Chat API package
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Chat streaming, sessions, and message history.

Submodule layout (kept as a package so each topical surface has its
own file, since the original flat module exceeded 1,600 lines):

- ``messages``  — send_message, resume_interrupt, the bounded relay
                  thread pool
- ``relay``     — _relay_lumen_stream and _relay_lumen_interrupt_resume
                  background-thread bodies
- ``helpers``   — non-whitelisted internal helpers shared by both
                  paths (socket emit, Lumen Message persistence,
                  GDPR-restriction check)
- ``sessions``  — list / history / archive / continue endpoints

Every public endpoint and the internal helpers consumed by tests are
re-exported here so the dotted whitelist path
``lumen_assistant.chat.api.chat.<func>``
continues to resolve unchanged.

Re-export aggregator: F401 is globally ignored in this app's ruff
config, so no per-line noqa is necessary.
"""

from lumen_assistant.chat.api.chat.cancel import (
    cancel_stream,
    is_cancelled,
    mark_cancelled,
)
from lumen_assistant.chat.api.chat.cancel import (
    clear as clear_cancel,
)
from lumen_assistant.chat.api.chat.helpers import (
    _emit_socket_event,
    _ensure_assistant_msg,
    _find_assistant_msg_by_message_id,
    _is_processing_restricted,
    _log_conversation,
    _log_stream_error_detail,
)
from lumen_assistant.chat.api.chat.hitl import (
    get_pending_interrupt,
)
from lumen_assistant.chat.api.chat.live_turn import (
    claim_live_turn,
    get_live_turn,
    mark_turn_interrupted,
)
from lumen_assistant.chat.api.chat.messages import (
    _relay_pool,
    continue_response,
    resume_interrupt,
    retry_turn,
    send_message,
)
from lumen_assistant.chat.api.chat.relay import (
    _relay_lumen_interrupt_resume,
    _relay_lumen_stream,
)
from lumen_assistant.chat.api.chat.sessions import (
    archive_all_conversations,
    archive_session,
    clear_all_conversations,
    continue_archived_session,
    continue_in_new_chat,
    create_session,
    delete_session,
    get_archived_sessions,
    get_session_history,
    get_user_sessions,
    move_session_to_project,
    rename_session,
    search_session_messages,
)
from lumen_assistant.chat.api.chat.usage import (
    get_message_usage,
)
