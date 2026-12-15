# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

"""
Resources handlers for MCP protocol - Skill-based implementation.
Handles resources/list and resources/read requests backed by the settings store.
"""

import re
from typing import Any, Dict, List, Optional

import frappe
from frappe import _

from lumen_assistant.utils.logger import api_logger

_SKILL_URI_PREFIX = "lumen://skills/"
_SKILL_ID_RE = re.compile(r"^[a-z0-9_-]+$")


class SkillManager:
    """
    Stateless helper for skill queries, filtering, and permission checks.
    Construct per call — no shared state across requests.
    """

    _LIST_FIELDS = (
        "name",
        "skill_id",
        "title",
        "description",
        "status",
        "skill_type",
        "linked_tool",
        "category",
        "owner_user",
        "visibility",
        "is_system",
        "requires_app",
        "modified",
    )

    def get_user_accessible_skills(self, user: str = None) -> List[Dict[str, Any]]:
        """
        Return all skills accessible to ``user``. A skill is accessible when:

        - the user owns it (any status), OR
        - it is Published AND one of: Public, is_system, or Shared with a role
          the user has.

        Results are deduplicated by ``skill_id``.
        """
        from lumen_assistant.utils import settings_store

        user = user or frappe.session.user
        user_roles = set(frappe.get_roles(user))
        installed = set(frappe.get_installed_apps())

        deduped: List[Dict[str, Any]] = []
        seen_ids = set()
        for raw in settings_store.get_skills().values():
            s = frappe._dict(raw)
            sid = s.get("skill_id")
            if not sid or sid in seen_ids:
                continue
            if s.get("requires_app") and s.get("requires_app") not in installed:
                continue
            is_owner = s.get("owner_user") == user
            is_published = s.get("status") == "Published"
            if not is_owner:
                if not is_published:
                    continue
                vis = s.get("visibility")
                if not (
                    s.get("is_system")
                    or vis == "Public"
                    or (vis == "Shared" and bool(user_roles & set(s.get("shared_with_roles") or [])))
                ):
                    continue
            seen_ids.add(sid)
            deduped.append(s)
        return deduped

    def get_skill_as_resource(self, skill_info: Dict) -> Dict[str, Any]:
        """Convert a skill row to an MCP resource descriptor."""
        return {
            "uri": f"{_SKILL_URI_PREFIX}{skill_info['skill_id']}",
            "name": skill_info["title"],
            "description": skill_info["description"],
            "mimeType": "text/markdown",
        }

    def read_skill_content(self, skill_id: str) -> Optional[str]:
        """
        Return a skill's markdown content. Published skills are readable per
        the standard permission model; Drafts are readable only by the owner.

        Raises ``frappe.PermissionError`` when the caller is not permitted.
        Returns None when the skill does not exist.
        """
        from lumen_assistant.utils import settings_store

        skill = settings_store.get_skill(skill_id)
        if not skill:
            return None

        if skill.get("requires_app") and skill.get("requires_app") not in frappe.get_installed_apps():
            return None
        user = frappe.session.user

        is_owner = skill.get("owner_user") == user
        if skill.get("status") != "Published" and not is_owner:
            frappe.throw(_("You don't have permission to access this skill"), frappe.PermissionError)

        if not settings_store.user_can_access_skill(skill, user):
            frappe.throw(_("You don't have permission to access this skill"), frappe.PermissionError)

        self.increment_usage(skill.get("skill_id") or skill_id)

        return skill.get("content") or ""

    def get_accessible_skill(self, skill_id: str) -> Optional[Dict[str, Any]]:
        """
        Return a Published skill row, including ``content``, when the session user may read it.
        """
        for skill in self.get_user_accessible_skills():
            if skill.skill_id == skill_id and skill.status == "Published":
                row = dict(skill)
                row.setdefault("content", "")
                return row
        return None

    def get_skill_by_tool(self, tool_name: str, user: str = None) -> Optional[Dict[str, Any]]:
        """
        Find the Published skill linked to ``tool_name`` that ``user`` can see.
        """
        user = user or frappe.session.user
        candidates = [
            s
            for s in self.get_user_accessible_skills(user)
            if s.get("status") == "Published" and s.get("linked_tool") == tool_name
        ]
        if not candidates:
            return None

        top = self._sort_by_precedence(candidates)[0]
        return {
            "name": top.get("name") or top.get("skill_id"),
            "skill_id": top.get("skill_id"),
            "title": top.get("title"),
            "description": top.get("description"),
            "content": top.get("content") or "",
            "skill_type": top.get("skill_type"),
            "linked_tool": top.get("linked_tool"),
        }

    def increment_usage(self, skill_name: str):
        """Increment usage counter for analytics."""
        try:
            from lumen_assistant.utils import settings_store

            skill = settings_store.get_skill(skill_name)
            if skill:
                settings_store.upsert_skill(
                    skill["skill_id"],
                    {
                        "use_count": int(skill.get("use_count") or 0) + 1,
                        "last_used": frappe.utils.now(),
                    },
                )
        except Exception as e:
            frappe.logger("skill_manager").warning(f"Failed to increment usage for {skill_name}: {e}")

    @staticmethod
    def _sort_by_precedence(skills: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Order skills so that competing entries for the same tool resolve the same
        way every time: app-shipped ``is_system`` skills first, then the most
        recently modified, then ``name`` as a final tie-break.

        Implemented as a stable multi-pass sort — lowest-priority key sorted first,
        highest last.
        """
        ordered = sorted(skills, key=lambda s: s.get("name") or "")
        ordered.sort(key=lambda s: str(s.get("modified") or ""), reverse=True)
        ordered.sort(key=lambda s: 0 if s.get("is_system") else 1)
        return ordered

    def _user_can_access_skill(self, skill_doc) -> bool:
        """Check if current user can access the skill."""
        user = frappe.session.user

        if skill_doc.owner_user == user:
            return True

        if "System Manager" in frappe.get_roles(user):
            return True

        if skill_doc.visibility == "Public" and skill_doc.status == "Published":
            return True

        if skill_doc.visibility == "Shared" and skill_doc.status == "Published":
            user_roles = set(frappe.get_roles(user))
            shared_roles = {r.role for r in skill_doc.shared_with_roles}
            if user_roles & shared_roles:
                return True

        if skill_doc.is_system and skill_doc.status == "Published":
            return True

        return False

    def get_tool_skill_map(self, user: str = None) -> Dict[str, Dict[str, str]]:
        """
        Map of ``tool_name -> {description, skill_id}`` for Published Tool-Usage
        skills accessible to ``user``. Drives token-optimization in replace mode.

        Scoped through ``get_user_accessible_skills`` so a Private (or
        Shared-to-a-role-the-user-lacks) skill can never be substituted into
        another user's tool description — see security issue #225.

        When multiple accessible skills target the same tool, precedence is
        deterministic: app-shipped ``is_system`` skills win first, then the
        most recently modified, then ``name`` as a final tie-break.
        """
        user = user or frappe.session.user
        skills = [
            s
            for s in self.get_user_accessible_skills(user)
            if s.get("status") == "Published" and s.get("skill_type") == "Tool Usage" and s.get("linked_tool")
        ]

        tool_map: Dict[str, Dict[str, str]] = {}
        for s in self._sort_by_precedence(skills):
            if s["linked_tool"] not in tool_map:
                tool_map[s["linked_tool"]] = {"description": s["description"], "skill_id": s["skill_id"]}
        return tool_map


def get_skill_manager() -> SkillManager:
    """Construct a fresh SkillManager. Kept for backwards compatibility."""
    return SkillManager()


def handle_resources_list(request_id: Optional[Any] = None) -> Dict[str, Any]:
    """Handle resources/list request - return available skill resources."""
    try:
        from lumen_assistant.mcp.skill_audience import visible_to_caller

        manager = SkillManager()
        visible = visible_to_caller()
        skill_infos = [s for s in manager.get_user_accessible_skills() if visible(s)]

        resources = [manager.get_skill_as_resource(s) for s in skill_infos if s.get("status") == "Published"]

        api_logger.info(f"Resources list request completed, returned {len(resources)} resources")
        return {"resources": resources}

    except Exception as e:
        api_logger.error(f"Error in handle_resources_list: {e}")
        return {"resources": []}


def handle_resources_read(params: Dict[str, Any], request_id: Optional[Any] = None) -> Dict[str, Any]:
    """Handle resources/read request - return skill content by URI."""
    uri = params.get("uri", "")

    if not uri.startswith(_SKILL_URI_PREFIX):
        raise ValueError(f"Unknown resource URI scheme: {uri}")

    skill_id = uri[len(_SKILL_URI_PREFIX) :]
    if not skill_id or not _SKILL_ID_RE.match(skill_id):
        raise ValueError(f"Invalid skill_id in URI: {uri!r}")

    from lumen_assistant.mcp.skill_audience import visible_to_caller
    from lumen_assistant.utils import settings_store

    linked_tool = (settings_store.get_skill(skill_id) or {}).get("linked_tool")
    if not visible_to_caller()({"skill_id": skill_id, "linked_tool": linked_tool}):
        # Answered exactly as a skill that does not exist.
        raise ValueError(f"Skill not found: {skill_id}")

    try:
        manager = SkillManager()
        content = manager.read_skill_content(skill_id)
    except frappe.PermissionError:
        raise
    except Exception as e:
        api_logger.error(f"Error in handle_resources_read: {e}")
        raise

    if content is None:
        raise ValueError(f"Skill not found: {skill_id}")

    return {
        "contents": [
            {
                "uri": uri,
                "mimeType": "text/markdown",
                "text": content,
            }
        ]
    }
