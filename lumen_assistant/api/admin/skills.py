# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
#
# AGPL-3.0-or-later — see <https://www.gnu.org/licenses/>.

import frappe
from frappe import _


@frappe.whitelist()
def get_skills_list() -> dict:
    """List all Lumen Skills stored in Lumen Settings."""
    frappe.only_for(["System Manager", "Assistant Admin"])
    from lumen_assistant.utils import settings_store

    try:
        skills = [
            {
                "name": s.get("name") or s.get("skill_id"),
                "title": s.get("title") or s.get("skill_id"),
                "skill_id": s.get("skill_id"),
                "status": s.get("status") or "Draft",
                "skill_type": s.get("skill_type") or "Workflow",
                "linked_tool": s.get("linked_tool") or "",
                "description": s.get("description") or "",
                "content": s.get("content") or "",
                "use_count": s.get("use_count") or 0,
                "last_used": s.get("last_used"),
                "is_system": s.get("is_system") or 0,
                "visibility": s.get("visibility") or "Public",
                "requires_app": s.get("requires_app") or "",
            }
            for s in settings_store.get_skills().values()
        ]
        skills.sort(key=lambda x: (x.get("title") or "").lower())
        published = sum(1 for s in skills if s.get("status") == "Published")
        return {
            "success": True,
            "skills": skills,
            "total": len(skills),
            "published": published,
        }
    except Exception as e:
        frappe.log_error(f"Failed to get skills list: {str(e)}")
        return {"success": False, "error": str(e), "skills": [], "total": 0, "published": 0}


@frappe.whitelist(methods=["POST"])
def toggle_skill_status(name: str, publish: bool):
    """Toggle a Lumen Skill between Draft and Published."""
    frappe.only_for(["System Manager", "Assistant Admin"])
    from lumen_assistant.utils import settings_store

    try:
        skill = settings_store.get_skill(name)
        if not skill:
            return {"success": False, "message": _("Lumen Skill '{0}' not found").format(name)}

        publish_int = frappe.utils.cint(publish)
        new_status = "Published" if publish_int else "Draft"

        settings_store.upsert_skill(skill["skill_id"], {"status": new_status})
        frappe.db.commit()
        frappe.cache.hdel("skills", frappe.local.site)

        return {
            "success": True,
            "message": _("Lumen Skill '{0}' set to {1}").format(skill.get("title") or name, new_status),
            "new_status": new_status,
        }
    except Exception as e:
        frappe.log_error(f"Failed to toggle skill '{name}': {str(e)}")
        return {"success": False, "message": f"Error: {str(e)}"}


@frappe.whitelist(methods=["POST"])
def save_skill(skill_data: dict | str) -> dict:
    """Create or update a Lumen Skill inside Lumen Settings."""
    frappe.only_for(["System Manager", "Assistant Admin"])
    from lumen_assistant.utils import settings_store

    try:
        if isinstance(skill_data, str):
            skill_data = frappe.parse_json(skill_data)
        skill_id = (skill_data.get("skill_id") or "").strip()
        title = (skill_data.get("title") or "").strip()
        if not skill_id or not title:
            return {"success": False, "message": _("Skill ID and Title are required")}

        existing = settings_store.get_skill(skill_id) or {}
        payload = {
            **existing,
            "name": skill_id,
            "skill_id": skill_id,
            "title": title,
            "status": skill_data.get("status") or existing.get("status") or "Published",
            "skill_type": skill_data.get("skill_type") or existing.get("skill_type") or "Workflow",
            "linked_tool": (skill_data.get("linked_tool") or "").strip(),
            "description": (skill_data.get("description") or "").strip(),
            "content": skill_data.get("content") or "",
            "visibility": skill_data.get("visibility") or existing.get("visibility") or "Public",
            "requires_app": (skill_data.get("requires_app") or "").strip(),
            "is_system": int(skill_data.get("is_system", existing.get("is_system", 0)) or 0),
            "owner_user": existing.get("owner_user") or frappe.session.user,
            "modified": frappe.utils.now(),
        }
        settings_store.upsert_skill(skill_id, payload)
        frappe.db.commit()
        frappe.cache.hdel("skills", frappe.local.site)
        return {"success": True, "message": _("Skill '{0}' saved").format(title), "skill": payload}
    except Exception as e:
        frappe.log_error(f"Failed to save skill: {str(e)}")
        return {"success": False, "message": f"Error: {str(e)}"}


@frappe.whitelist(methods=["POST"])
def delete_skill(name: str) -> dict:
    """Delete a Lumen Skill from Lumen Settings."""
    frappe.only_for(["System Manager", "Assistant Admin"])
    from lumen_assistant.utils import settings_store

    try:
        skill = settings_store.get_skill(name)
        if not skill:
            return {"success": False, "message": _("Skill '{0}' not found").format(name)}
        if skill.get("is_system"):
            return {"success": False, "message": _("System skills cannot be deleted; set to Draft instead.")}
        settings_store.delete_skill(skill["skill_id"])
        frappe.db.commit()
        frappe.cache.hdel("skills", frappe.local.site)
        return {"success": True, "message": _("Skill '{0}' deleted").format(skill.get("title") or name)}
    except Exception as e:
        frappe.log_error(f"Failed to delete skill '{name}': {str(e)}")
        return {"success": False, "message": f"Error: {str(e)}"}
