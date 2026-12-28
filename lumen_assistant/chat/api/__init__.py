# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

# Lumen Chat — REST and streaming API endpoints.

"""
API endpoints for Lumen Chat.

This package was refactored from a single ``api.py`` monolith into
feature-based modules for maintainability.  Every public function is
re-exported here so that existing Frappe API paths
(``lumen_assistant.chat.api.<function>``)
continue to resolve without any callsite changes.

Modules
-------
- chat       — Streaming chat relay (to the in-site engine, chat/engine), session management
- auth       — Session auth status, user info
- settings   — Access checks, local feature flags, widget config
- prompts    — Prompt templates, suggested prompts
- models     — AI model listing & preference
- memories   — The user's saved memories
- team_instructions — Team instructions every chat follows
- events     — Event history & tool stats, from stored messages
"""

# ── Auto-approve mode ───────────────────────────────────────────────
from .approval_mode import (
    acknowledge_approval_mode,
    get_approval_mode,
    set_approval_mode,
)

# ── Auth ───────────────────────────────────────────────────────
from .auth import (
    get_user_auth_status,
    oauth_callback,
)

# ── Chat & Streaming ────────────────────────────────────────────────
from .chat import (
    archive_all_conversations,
    archive_session,
    cancel_stream,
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
    resume_interrupt,
    search_session_messages,
    send_message,
)

# ── Lumen Admin chat card ────────────────────────────────────────────────
from .discovery import (
    get_chat_analytics,
    get_chat_status,
    toggle_chat,
)

# ── Events ───────────────────────────────────────────────────────────
from .events import (
    get_message_events,
    get_tool_stats,
)

# ── Home ─────────────────────────────────────────────────────────────
from .home import (
    get_home_preferences,
    get_home_signals,
    hide_home_signal,
    save_discovery_state,
    update_home_preferences,
)

# ── SPA Initialization ─────────────────────────────────────────────
from .init import get_quota_status, initialize_spa

# ── Memories (User Memory Viewer) ────────────────────────────────────
from .memories import (
    delete_all_memories,
    delete_memory,
    get_memory_stats,
    list_memories,
    update_memory,
)

# ── Models ───────────────────────────────────────────────────────────
from .models import (
    get_available_models,
    set_preferred_model,
    set_selected_model,
)

# ── Profile ──────────────────────────────────────────────────────────
from .profile import (
    get_profile,
    update_profile,
)

# ── Prompts ──────────────────────────────────────────────────────────
from .prompts import (
    get_prompt_templates,
    get_rendered_prompt,
    get_suggested_prompts,
    update_pinned_templates,
)

# ── Settings & Config ───────────────────────────────────────────────
from .settings import (
    can_use_lumen,
    get_capabilities,
    get_lumen_chat_status,
    get_widget_settings,
    update_user_preference,
    upload_message_file,
)

# ── Shared Knowledge ──────────────────────────────────────────────────
from .team_instructions import (
    get_shared_knowledge,
    share_memory_to_knowledge,
    update_shared_knowledge,
)

# ── Tool loading ─────────────────────────────────────────────────────
from .tool_loading import (
    get_tool_loading,
    set_tool_loading,
)
from .voice import transcribe as voice_transcribe  # noqa: F401
