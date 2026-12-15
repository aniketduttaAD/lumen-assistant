# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
#
# AGPL-3.0-or-later — see <https://www.gnu.org/licenses/>.

import frappe
from frappe import _


@frappe.whitelist()
def get_prompt_templates_list() -> dict:
    """List all Prompt Templates stored in Lumen Settings."""
    frappe.only_for(["System Manager", "Assistant Admin"])
    from lumen_assistant.utils import settings_store

    try:
        templates = [
            {
                "name": p.get("name") or p.get("prompt_id"),
                "title": p.get("title") or p.get("prompt_id"),
                "prompt_id": p.get("prompt_id"),
                "status": p.get("status") or "Draft",
                "category": p.get("category") or "",
                "description": p.get("description") or "",
                "template_content": p.get("template_content") or "",
                "rendering_engine": p.get("rendering_engine") or "Jinja2",
                "arguments": p.get("arguments") or [],
                "use_count": p.get("use_count") or 0,
                "last_used": p.get("last_used"),
                "is_system": p.get("is_system") or 0,
                "visibility": p.get("visibility") or "Public",
            }
            for p in settings_store.get_prompts().values()
        ]
        templates.sort(key=lambda x: (x.get("title") or "").lower())
        published = sum(1 for t in templates if t.get("status") == "Published")
        return {
            "success": True,
            "templates": templates,
            "total": len(templates),
            "published": published,
        }
    except Exception as e:
        frappe.log_error(f"Failed to get prompt templates list: {str(e)}")
        return {"success": False, "error": str(e), "templates": [], "total": 0, "published": 0}


@frappe.whitelist(methods=["POST"])
def toggle_prompt_template_status(name: str, publish: bool):
    """Toggle a Prompt Template between Draft and Published."""
    frappe.only_for(["System Manager", "Assistant Admin"])
    from lumen_assistant.utils import settings_store

    try:
        prompt = settings_store.get_prompt(name)
        if not prompt:
            return {"success": False, "message": _("Prompt Template '{0}' not found").format(name)}

        publish_int = frappe.utils.cint(publish)
        new_status = "Published" if publish_int else "Draft"

        settings_store.upsert_prompt(prompt["prompt_id"], {"status": new_status})
        frappe.db.commit()

        return {
            "success": True,
            "message": _("Prompt Template '{0}' set to {1}").format(prompt.get("title") or name, new_status),
            "new_status": new_status,
        }
    except Exception as e:
        frappe.log_error(f"Failed to toggle prompt template '{name}': {str(e)}")
        return {"success": False, "message": f"Error: {str(e)}"}


@frappe.whitelist()
def preview_prompt_template(name: str):
    """Fetch a Prompt Template's content and arguments for inline preview."""
    frappe.only_for(["System Manager", "Assistant Admin"])
    from lumen_assistant.utils import settings_store

    try:
        prompt = settings_store.get_prompt(name)
        if not prompt:
            return {"success": False, "message": _("Prompt Template '{0}' not found").format(name)}

        return {
            "success": True,
            "name": prompt.get("name") or prompt.get("prompt_id"),
            "prompt_id": prompt.get("prompt_id"),
            "title": prompt.get("title"),
            "description": prompt.get("description") or "",
            "category": prompt.get("category") or "",
            "status": prompt.get("status") or "Draft",
            "visibility": prompt.get("visibility") or "Public",
            "template_content": prompt.get("template_content") or "",
            "rendering_engine": prompt.get("rendering_engine") or "Jinja2",
            "arguments": prompt.get("arguments") or [],
        }
    except Exception as e:
        frappe.log_error(f"Failed to preview prompt template '{name}': {str(e)}")
        return {"success": False, "message": f"Error: {str(e)}"}


@frappe.whitelist(methods=["POST"])
def save_prompt_template(prompt_data: dict | str) -> dict:
    """Create or update a Prompt Template inside Lumen Settings."""
    frappe.only_for(["System Manager", "Assistant Admin"])
    from lumen_assistant.utils import settings_store

    try:
        if isinstance(prompt_data, str):
            prompt_data = frappe.parse_json(prompt_data)
        prompt_id = (prompt_data.get("prompt_id") or "").strip()
        title = (prompt_data.get("title") or "").strip()
        if not prompt_id or not title:
            return {"success": False, "message": _("Prompt ID and Title are required")}

        existing = settings_store.get_prompt(prompt_id) or {}
        arguments = prompt_data.get("arguments")
        if isinstance(arguments, str):
            arguments = frappe.parse_json(arguments) if arguments.strip() else []
        payload = {
            **existing,
            "name": prompt_id,
            "prompt_id": prompt_id,
            "title": title,
            "status": prompt_data.get("status") or existing.get("status") or "Published",
            "category": (prompt_data.get("category") or "").strip(),
            "description": (prompt_data.get("description") or "").strip(),
            "template_content": prompt_data.get("template_content") or "",
            "rendering_engine": prompt_data.get("rendering_engine") or existing.get("rendering_engine") or "Jinja2",
            "arguments": arguments if arguments is not None else (existing.get("arguments") or []),
            "visibility": prompt_data.get("visibility") or existing.get("visibility") or "Public",
            "is_system": int(prompt_data.get("is_system", existing.get("is_system", 0)) or 0),
            "owner_user": existing.get("owner_user") or frappe.session.user,
        }
        settings_store.upsert_prompt(prompt_id, payload)
        frappe.db.commit()
        return {"success": True, "message": _("Prompt '{0}' saved").format(title), "prompt": payload}
    except Exception as e:
        frappe.log_error(f"Failed to save prompt template: {str(e)}")
        return {"success": False, "message": f"Error: {str(e)}"}


@frappe.whitelist(methods=["POST"])
def delete_prompt_template(name: str) -> dict:
    """Delete a Prompt Template from Lumen Settings."""
    frappe.only_for(["System Manager", "Assistant Admin"])
    from lumen_assistant.utils import settings_store

    try:
        prompt = settings_store.get_prompt(name)
        if not prompt:
            return {"success": False, "message": _("Prompt Template '{0}' not found").format(name)}
        if prompt.get("is_system"):
            return {"success": False, "message": _("System prompts cannot be deleted; set to Draft instead.")}
        settings_store.delete_prompt(prompt["prompt_id"])
        frappe.db.commit()
        return {"success": True, "message": _("Prompt '{0}' deleted").format(prompt.get("title") or name)}
    except Exception as e:
        frappe.log_error(f"Failed to delete prompt template '{name}': {str(e)}")
        return {"success": False, "message": f"Error: {str(e)}"}
