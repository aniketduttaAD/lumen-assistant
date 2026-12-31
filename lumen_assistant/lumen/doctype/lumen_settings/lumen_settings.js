// Copyright (c) 2025-2026, Aniket Dutta and contributors
// For license information, please see license.txt

frappe.ui.form.on("Lumen Settings", {
	refresh(frm) {
		frm.disable_save_on_enter = true;

		// Add quick action buttons in the form toolbar
		frm.add_custom_button(__("Refresh Plugins & Tools"), () => {
			frappe.call({
				method: "refresh_plugins",
				doc: frm.doc,
				callback: (r) => {
					if (!r.exc) {
						frappe.show_alert({ message: __("Plugin system refreshed"), indicator: "green" });
						if (frappe.lumen_admin && frappe.lumen_admin.loadToolRegistry) {
							frappe.lumen_admin.loadToolRegistry();
						}
					}
				},
			});
		}, __("Actions"));

		frm.add_custom_button(__("Open Lumen Chat Settings"), () => {
			frappe.set_route("Form", "Lumen Chat Settings");
		}, __("Go To"));

		frm.add_custom_button(__("Open Lumen Knowledge"), () => {
			frappe.set_route("List", "Lumen Knowledge");
		}, __("Go To"));

		frm.add_custom_button(__("Open Lumen Pages"), () => {
			frappe.set_route("lumen-pages");
		}, __("Go To"));

		frm.add_custom_button(__("FAQs & Help"), () => {
			frappe.set_route("Form", "Lumen FAQ");
		}, __("Go To"));

		_init_namespace(frm);

		// Render all interactive tab shells immediately so tabs are never blank
		_render_overview_header(frm);
		_render_plugins_tools_tab(frm);
		_render_skills_tab(frm);
		_render_prompts_tab(frm);

		// Load Skills & Prompts data right away (independent of external JS bundles)
		_load_skills(frm);
		_load_prompts(frm);

		// Load admin CSS & tool-registry JS modules using Frappe's callback-safe require
		frappe.require("/assets/lumen_assistant/css/lumen_admin.css");
		frappe.require("/assets/lumen_assistant/js/lumen_admin_utils.js", () => {
			frappe.require("/assets/lumen_assistant/js/lumen_admin_tools.js", () => {
				const ns = frappe.lumen_admin;
				if (ns.loadServerStatus) ns.loadServerStatus();
				Promise.resolve(ns.loadAvailableRoles && ns.loadAvailableRoles()).then(() => {
					if (ns.loadToolRegistry) ns.loadToolRegistry();
				});
			});
		});
	},
});

function _icon(name) {
	if (frappe.lumen_admin && typeof frappe.lumen_admin.icon === "function") {
		return frappe.lumen_admin.icon(name);
	}
	return "";
}

function _init_namespace(frm) {
	if (!frappe.lumen_admin) {
		frappe.lumen_admin = {
			page: frm.page,
			state: {
				toggleInProgress: {},
				refreshInProgress: false,
				autoRefreshEnabled: false,
				viewMode: "plugins",
				activeTab: "tools",
				availableRoles: [],
				openConfigPanels: {},
				promptsData: [],
				skillsData: [],
			},
		};
	} else {
		frappe.lumen_admin.page = frm.page;
	}
}

function _render_overview_header(frm) {
	const ns = frappe.lumen_admin;
	const field = frm.get_field("dashboard_header_html");
	if (!field) return;

	field.$wrapper.html(`
		<div class="lumen-settings-overview" style="margin-bottom: 16px;">
			<div class="lumen-page-header" style="border: 1px solid var(--border-color); border-radius: 10px; padding: 14px 18px; background: var(--card-bg); display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;">
				<div class="lumen-page-title" style="display: flex; align-items: center; gap: 10px;">
					<span id="server-status-icon" class="lumen-status-indicator"></span>
					<span id="server-status-text" style="font-weight: 600;">Lumen MCP Server</span>
					<span id="server-status-pill" class="lumen-status-pill" role="status" aria-live="polite"></span>
				</div>
				<div class="lumen-page-actions" style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap;">
					<span id="lumen-last-refreshed" class="lumen-last-refreshed"></span>
					<button type="button" class="btn btn-xs btn-default" id="lumen-open-chat-settings">
						${__("Chat UI Settings")}
					</button>
					<button type="button" class="btn btn-xs btn-default" id="lumen-open-knowledge">
						${__("Knowledge Base")}
					</button>
					<button type="button" class="btn btn-xs btn-default" id="lumen-refresh-all" aria-label="Refresh">
						${_icon("refresh-cw")} ${__("Refresh")}
					</button>
					<button type="button" class="btn btn-xs btn-primary" id="toggle-server">
						<span id="toggle-server-text">${frm.doc.server_enabled ? __("Disable") : __("Enable")}</span>
					</button>
				</div>
			</div>
			<div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-top: 10px;">
				<div class="lumen-stat-pill" style="padding: 10px 14px; border: 1px solid var(--border-color); border-radius: 8px; background: var(--card-bg);">
					<div style="font-size: 11px; color: var(--text-muted); text-transform: uppercase;">${__("Tools")}</div>
					<div style="font-size: 18px; font-weight: 600;" id="tab-count-tools">–</div>
				</div>
				<div class="lumen-stat-pill" style="padding: 10px 14px; border: 1px solid var(--border-color); border-radius: 8px; background: var(--card-bg);">
					<div style="font-size: 11px; color: var(--text-muted); text-transform: uppercase;">${__("Published Skills")}</div>
					<div style="font-size: 18px; font-weight: 600;" id="lumen-stat-skills">–</div>
				</div>
				<div class="lumen-stat-pill" style="padding: 10px 14px; border: 1px solid var(--border-color); border-radius: 8px; background: var(--card-bg);">
					<div style="font-size: 11px; color: var(--text-muted); text-transform: uppercase;">${__("Published Prompts")}</div>
					<div style="font-size: 18px; font-weight: 600;" id="lumen-stat-prompts">–</div>
				</div>
			</div>
		</div>
	`);

	field.$wrapper.find("#toggle-server").on("click", () => ns.toggleServer && ns.toggleServer());
	field.$wrapper.find("#lumen-refresh-all").on("click", () => {
		if (ns.loadServerStatus) ns.loadServerStatus();
		if (ns.loadToolRegistry) ns.loadToolRegistry();
		_load_skills(frm);
		_load_prompts(frm);
	});
	field.$wrapper.find("#lumen-open-chat-settings").on("click", () => frappe.set_route("Form", "Lumen Chat Settings"));
	field.$wrapper.find("#lumen-open-knowledge").on("click", () => frappe.set_route("List", "Lumen Knowledge"));
}

function _render_plugins_tools_tab(frm) {
	const ns = frappe.lumen_admin;
	const field = frm.get_field("plugin_status_html");
	if (!field) return;

	field.$wrapper.html(`
		<div class="lumen-admin-container" style="padding: 0; max-width: 100%;">
			<div class="lumen-view-tabs" role="tablist" aria-label="Tool registry view mode" style="margin-bottom: 12px; display: flex; gap: 8px;">
				<button type="button" class="btn btn-sm btn-default lumen-view-tab active" data-view="plugins" role="tab" aria-selected="true">
					${_icon("box")} ${__("Plugins")}
				</button>
				<button type="button" class="btn btn-sm btn-default lumen-view-tab" data-view="tools" role="tab" aria-selected="false">
					${_icon("wrench")} ${__("Individual Tools")}
				</button>
			</div>

			<div class="lumen-filter-bar" id="tools-filter-bar" style="display: none; margin-bottom: 12px;">
				<input type="text" class="lumen-filter-input" id="tool-search" placeholder="${__("Search tools...")}">
				<select class="lumen-filter-select" id="category-filter">
					<option value="">${__("All Categories")}</option>
					<option value="read_only">${__("Read Only")}</option>
					<option value="write">${__("Write")}</option>
					<option value="read_write">${__("Read & Write")}</option>
					<option value="privileged">${__("Privileged")}</option>
				</select>
				<select class="lumen-filter-select" id="plugin-filter">
					<option value="">${__("All Plugins")}</option>
				</select>
				<span id="bulk-scope-count" class="lumen-bulk-scope"></span>
				<button type="button" class="btn btn-xs btn-success" id="bulk-enable-btn" disabled>
					${_icon("check")} ${__("Enable matching")}
				</button>
				<button type="button" class="btn btn-xs btn-warning" id="bulk-disable-btn" disabled>
					${_icon("x")} ${__("Disable matching")}
				</button>
			</div>

			<div id="tool-registry" class="lumen-scroll-area" style="max-height: 640px; overflow-y: auto;">
				<div class="text-muted" style="padding: 16px;">${__("Loading plugins and tools...")}</div>
			</div>
		</div>
	`);

	const $wrap = field.$wrapper;
	$wrap.find(".lumen-view-tab").on("click", function () {
		const view = $(this).data("view");
		ns.state.viewMode = view;
		$wrap.find(".lumen-view-tab").removeClass("active").attr("aria-selected", "false");
		$(this).addClass("active").attr("aria-selected", "true");
		$wrap.find("#tools-filter-bar").toggle(view === "tools");
		if (ns.loadToolRegistry) ns.loadToolRegistry();
	});

	const bulkScope = () => [$wrap.find("#category-filter").val(), $wrap.find("#plugin-filter").val()];
	$wrap.find("#tool-search").on("input", () => ns.renderToolsList && ns.renderToolsList());
	$wrap.find("#category-filter, #plugin-filter").on("change", () => {
		if (ns.renderToolsList) ns.renderToolsList();
		if (ns.updateBulkScopeCount) ns.updateBulkScopeCount();
	});
	$wrap.find("#bulk-enable-btn").on("click", () => {
		const [category, plugin] = bulkScope();
		if (ns.bulkToggleByCategory) ns.bulkToggleByCategory(category, plugin, true);
	});
	$wrap.find("#bulk-disable-btn").on("click", () => {
		const [category, plugin] = bulkScope();
		if (ns.bulkToggleByCategory) ns.bulkToggleByCategory(category, plugin, false);
	});
}

function _render_skills_tab(frm) {
	const field = frm.get_field("skills_manager_html");
	if (!field) return;

	field.$wrapper.html(`
		<div class="lumen-admin-container" style="padding: 0; max-width: 100%;">
			<div class="lumen-filter-bar" style="display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 12px;">
				<input type="text" class="form-control input-sm" id="lumen-skill-search" placeholder="${__("Search skills...")}" style="flex: 1; min-width: 180px;">
				<select class="form-control input-sm" id="lumen-skill-type-filter" style="width: auto;">
					<option value="">${__("All Types")}</option>
					<option value="Tool Usage">${__("Tool Usage")}</option>
					<option value="Workflow">${__("Workflow")}</option>
				</select>
				<select class="form-control input-sm" id="lumen-skill-status-filter" style="width: auto;">
					<option value="">${__("All Statuses")}</option>
					<option value="Published">${__("Published")}</option>
					<option value="Draft">${__("Draft")}</option>
				</select>
				<button type="button" class="btn btn-sm btn-primary" id="lumen-new-skill-btn">
					+ ${__("New Skill")}
				</button>
			</div>
			<div id="lumen-skills-list" class="lumen-scroll-area" style="max-height: 640px; overflow-y: auto;">
				<div class="text-muted" style="padding: 16px;">${__("Loading skills...")}</div>
			</div>
		</div>
	`);

	const $wrap = field.$wrapper;
	$wrap.find("#lumen-skill-search").on("input", () => _draw_skills(frm));
	$wrap.find("#lumen-skill-type-filter, #lumen-skill-status-filter").on("change", () => _draw_skills(frm));
	$wrap.find("#lumen-new-skill-btn").on("click", () => _open_skill_dialog(frm, null));
}

function _load_skills(frm) {
	frappe.call({
		method: "lumen_assistant.api.admin.skills.get_skills_list",
		callback: (r) => {
			const msg = r.message || {};
			frappe.lumen_admin.state.skillsData = msg.skills || [];
			$("#lumen-stat-skills").text(`${msg.published || 0} / ${msg.total || 0}`);
			_draw_skills(frm);
		},
	});
}

function _draw_skills(frm) {
	const $list = $("#lumen-skills-list");
	if (!$list.length) return;
	const q = ($("#lumen-skill-search").val() || "").toLowerCase();
	const typeFilter = $("#lumen-skill-type-filter").val() || "";
	const statusFilter = $("#lumen-skill-status-filter").val() || "";

	const items = (frappe.lumen_admin.state.skillsData || []).filter((s) => {
		if (typeFilter && s.skill_type !== typeFilter) return false;
		if (statusFilter && s.status !== statusFilter) return false;
		if (q) {
			const hay = `${s.title} ${s.skill_id} ${s.description || ""} ${s.linked_tool || ""}`.toLowerCase();
			if (!hay.includes(q)) return false;
		}
		return true;
	});

	if (!items.length) {
		$list.html(`<div class="text-muted" style="padding: 24px; text-align: center;">${__("No matching skills found.")}</div>`);
		return;
	}

	$list.html(
		items
			.map((s) => {
				const isPub = s.status === "Published";
				const badgeColor = isPub ? "green" : "orange";
				const sysBadge = s.is_system ? `<span class="indicator-pill gray" style="margin-left: 6px;">System</span>` : "";
				return `
				<div class="lumen-item-card" data-skill="${frappe.utils.escape_html(s.skill_id)}" style="border: 1px solid var(--border-color); border-radius: 8px; padding: 12px 14px; margin-bottom: 8px; background: var(--card-bg); display: flex; justify-content: space-between; align-items: flex-start; gap: 12px;">
					<div style="flex: 1; min-width: 0;">
						<div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
							<strong>${frappe.utils.escape_html(s.title)}</strong>
							<code style="font-size: 11px;">${frappe.utils.escape_html(s.skill_id)}</code>
							<span class="indicator-pill ${badgeColor}">${frappe.utils.escape_html(s.status)}</span>
							<span class="indicator-pill blue">${frappe.utils.escape_html(s.skill_type || "Workflow")}</span>
							${sysBadge}
						</div>
						${s.description ? `<div class="text-muted" style="font-size: 12px; margin-top: 4px;">${frappe.utils.escape_html(s.description)}</div>` : ""}
						<div class="text-muted" style="font-size: 11px; margin-top: 4px;">
							${s.linked_tool ? `${__("Tool")}: <code>${frappe.utils.escape_html(s.linked_tool)}</code> &middot; ` : ""}
							${__("Uses")}: ${s.use_count || 0}
						</div>
					</div>
					<div style="display: flex; gap: 6px; flex-shrink: 0;">
						<button type="button" class="btn btn-xs btn-default lumen-skill-edit">${__("Edit")}</button>
						<button type="button" class="btn btn-xs ${isPub ? "btn-warning" : "btn-success"} lumen-skill-toggle">
							${isPub ? __("Unpublish") : __("Publish")}
						</button>
						${!s.is_system ? `<button type="button" class="btn btn-xs btn-danger lumen-skill-delete">${__("Delete")}</button>` : ""}
					</div>
				</div>`;
			})
			.join("")
	);

	$list.find(".lumen-skill-edit").on("click", function () {
		const sid = $(this).closest(".lumen-item-card").data("skill");
		const skill = (frappe.lumen_admin.state.skillsData || []).find((x) => x.skill_id === sid);
		_open_skill_dialog(frm, skill);
	});

	$list.find(".lumen-skill-toggle").on("click", function () {
		const sid = $(this).closest(".lumen-item-card").data("skill");
		const skill = (frappe.lumen_admin.state.skillsData || []).find((x) => x.skill_id === sid);
		frappe.call({
			method: "lumen_assistant.api.admin.skills.toggle_skill_status",
			args: { name: sid, publish: skill.status !== "Published" ? 1 : 0 },
			callback: (r) => {
				if (r.message && r.message.success) {
					frappe.show_alert({ message: r.message.message, indicator: "green" });
					_load_skills(frm);
				} else {
					frappe.msgprint((r.message && r.message.message) || __("Failed to update skill"));
				}
			},
		});
	});

	$list.find(".lumen-skill-delete").on("click", function () {
		const sid = $(this).closest(".lumen-item-card").data("skill");
		frappe.confirm(__("Delete skill '{0}'?", [sid]), () => {
			frappe.call({
				method: "lumen_assistant.api.admin.skills.delete_skill",
				args: { name: sid },
				callback: (r) => {
					if (r.message && r.message.success) {
						frappe.show_alert({ message: r.message.message, indicator: "green" });
						_load_skills(frm);
					} else {
						frappe.msgprint((r.message && r.message.message) || __("Failed to delete skill"));
					}
				},
			});
		});
	});
}

function _open_skill_dialog(frm, skill) {
	const isNew = !skill;
	const d = new frappe.ui.Dialog({
		title: isNew ? __("New Skill") : __("Edit Skill: {0}", [skill.title]),
		size: "large",
		fields: [
			{ fieldname: "skill_id", label: __("Skill ID"), fieldtype: "Data", reqd: 1, read_only: !isNew, default: skill ? skill.skill_id : "" },
			{ fieldname: "title", label: __("Title"), fieldtype: "Data", reqd: 1, default: skill ? skill.title : "" },
			{ fieldname: "col1", fieldtype: "Column Break" },
			{ fieldname: "skill_type", label: __("Type"), fieldtype: "Select", options: "Workflow\nTool Usage", default: skill ? skill.skill_type : "Workflow" },
			{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "Published\nDraft", default: skill ? skill.status : "Published" },
			{ fieldname: "visibility", label: __("Visibility"), fieldtype: "Select", options: "Public\nPrivate\nShared", default: skill ? skill.visibility : "Public" },
			{ fieldname: "sec1", fieldtype: "Section Break" },
			{ fieldname: "linked_tool", label: __("Linked Tool (optional)"), fieldtype: "Data", default: skill ? (skill.linked_tool || "") : "" },
			{ fieldname: "requires_app", label: __("Requires App (optional)"), fieldtype: "Data", default: skill ? (skill.requires_app || "") : "" },
			{ fieldname: "description", label: __("Description"), fieldtype: "Small Text", default: skill ? (skill.description || "") : "" },
			{ fieldname: "content", label: __("Content (Markdown)"), fieldtype: "Markdown Editor", default: skill ? (skill.content || "") : "" },
		],
		primary_action_label: __("Save Skill"),
		primary_action(values) {
			frappe.call({
				method: "lumen_assistant.api.admin.skills.save_skill",
				args: { skill_data: values },
				callback: (r) => {
					if (r.message && r.message.success) {
						d.hide();
						frappe.show_alert({ message: r.message.message, indicator: "green" });
						_load_skills(frm);
					} else {
						frappe.msgprint((r.message && r.message.message) || __("Failed to save skill"));
					}
				},
			});
		},
	});
	d.show();
}

function _render_prompts_tab(frm) {
	const field = frm.get_field("prompts_manager_html");
	if (!field) return;

	field.$wrapper.html(`
		<div class="lumen-admin-container" style="padding: 0; max-width: 100%;">
			<div class="lumen-filter-bar" style="display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 12px;">
				<input type="text" class="form-control input-sm" id="lumen-prompt-search" placeholder="${__("Search prompt templates...")}" style="flex: 1; min-width: 180px;">
				<select class="form-control input-sm" id="lumen-prompt-status-filter" style="width: auto;">
					<option value="">${__("All Statuses")}</option>
					<option value="Published">${__("Published")}</option>
					<option value="Draft">${__("Draft")}</option>
				</select>
				<button type="button" class="btn btn-sm btn-primary" id="lumen-new-prompt-btn">
					+ ${__("New Prompt Template")}
				</button>
			</div>
			<div id="lumen-prompts-list" class="lumen-scroll-area" style="max-height: 640px; overflow-y: auto;">
				<div class="text-muted" style="padding: 16px;">${__("Loading prompt templates...")}</div>
			</div>
		</div>
	`);

	const $wrap = field.$wrapper;
	$wrap.find("#lumen-prompt-search").on("input", () => _draw_prompts(frm));
	$wrap.find("#lumen-prompt-status-filter").on("change", () => _draw_prompts(frm));
	$wrap.find("#lumen-new-prompt-btn").on("click", () => _open_prompt_dialog(frm, null));
}

function _load_prompts(frm) {
	frappe.call({
		method: "lumen_assistant.api.admin.prompts.get_prompt_templates_list",
		callback: (r) => {
			const msg = r.message || {};
			frappe.lumen_admin.state.promptsData = msg.templates || [];
			$("#lumen-stat-prompts").text(`${msg.published || 0} / ${msg.total || 0}`);
			_draw_prompts(frm);
		},
	});
}

function _draw_prompts(frm) {
	const $list = $("#lumen-prompts-list");
	if (!$list.length) return;
	const q = ($("#lumen-prompt-search").val() || "").toLowerCase();
	const statusFilter = $("#lumen-prompt-status-filter").val() || "";

	const items = (frappe.lumen_admin.state.promptsData || []).filter((p) => {
		if (statusFilter && p.status !== statusFilter) return false;
		if (q) {
			const hay = `${p.title} ${p.prompt_id} ${p.description || ""} ${p.category || ""}`.toLowerCase();
			if (!hay.includes(q)) return false;
		}
		return true;
	});

	if (!items.length) {
		$list.html(`<div class="text-muted" style="padding: 24px; text-align: center;">${__("No matching prompt templates found.")}</div>`);
		return;
	}

	$list.html(
		items
			.map((p) => {
				const isPub = p.status === "Published";
				const badgeColor = isPub ? "green" : "orange";
				const sysBadge = p.is_system ? `<span class="indicator-pill gray" style="margin-left: 6px;">System</span>` : "";
				return `
				<div class="lumen-item-card" data-prompt="${frappe.utils.escape_html(p.prompt_id)}" style="border: 1px solid var(--border-color); border-radius: 8px; padding: 12px 14px; margin-bottom: 8px; background: var(--card-bg); display: flex; justify-content: space-between; align-items: flex-start; gap: 12px;">
					<div style="flex: 1; min-width: 0;">
						<div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
							<strong>${frappe.utils.escape_html(p.title)}</strong>
							<code style="font-size: 11px;">${frappe.utils.escape_html(p.prompt_id)}</code>
							<span class="indicator-pill ${badgeColor}">${frappe.utils.escape_html(p.status)}</span>
							${p.category ? `<span class="indicator-pill blue">${frappe.utils.escape_html(p.category)}</span>` : ""}
							${sysBadge}
						</div>
						${p.description ? `<div class="text-muted" style="font-size: 12px; margin-top: 4px;">${frappe.utils.escape_html(p.description)}</div>` : ""}
					</div>
					<div style="display: flex; gap: 6px; flex-shrink: 0;">
						<button type="button" class="btn btn-xs btn-default lumen-prompt-edit">${__("Edit")}</button>
						<button type="button" class="btn btn-xs ${isPub ? "btn-warning" : "btn-success"} lumen-prompt-toggle">
							${isPub ? __("Unpublish") : __("Publish")}
						</button>
						${!p.is_system ? `<button type="button" class="btn btn-xs btn-danger lumen-prompt-delete">${__("Delete")}</button>` : ""}
					</div>
				</div>`;
			})
			.join("")
	);

	$list.find(".lumen-prompt-edit").on("click", function () {
		const pid = $(this).closest(".lumen-item-card").data("prompt");
		const prompt = (frappe.lumen_admin.state.promptsData || []).find((x) => x.prompt_id === pid);
		_open_prompt_dialog(frm, prompt);
	});

	$list.find(".lumen-prompt-toggle").on("click", function () {
		const pid = $(this).closest(".lumen-item-card").data("prompt");
		const prompt = (frappe.lumen_admin.state.promptsData || []).find((x) => x.prompt_id === pid);
		frappe.call({
			method: "lumen_assistant.api.admin.prompts.toggle_prompt_template_status",
			args: { name: pid, publish: prompt.status !== "Published" ? 1 : 0 },
			callback: (r) => {
				if (r.message && r.message.success) {
					frappe.show_alert({ message: r.message.message, indicator: "green" });
					_load_prompts(frm);
				} else {
					frappe.msgprint((r.message && r.message.message) || __("Failed to update prompt"));
				}
			},
		});
	});

	$list.find(".lumen-prompt-delete").on("click", function () {
		const pid = $(this).closest(".lumen-item-card").data("prompt");
		frappe.confirm(__("Delete prompt template '{0}'?", [pid]), () => {
			frappe.call({
				method: "lumen_assistant.api.admin.prompts.delete_prompt_template",
				args: { name: pid },
				callback: (r) => {
					if (r.message && r.message.success) {
						frappe.show_alert({ message: r.message.message, indicator: "green" });
						_load_prompts(frm);
					} else {
						frappe.msgprint((r.message && r.message.message) || __("Failed to delete prompt"));
					}
				},
			});
		});
	});
}

function _open_prompt_dialog(frm, prompt) {
	const isNew = !prompt;
	const d = new frappe.ui.Dialog({
		title: isNew ? __("New Prompt Template") : __("Edit Prompt: {0}", [prompt.title]),
		size: "large",
		fields: [
			{ fieldname: "prompt_id", label: __("Prompt ID"), fieldtype: "Data", reqd: 1, read_only: !isNew, default: prompt ? prompt.prompt_id : "" },
			{ fieldname: "title", label: __("Title"), fieldtype: "Data", reqd: 1, default: prompt ? prompt.title : "" },
			{ fieldname: "col1", fieldtype: "Column Break" },
			{ fieldname: "category", label: __("Category"), fieldtype: "Data", default: prompt ? (prompt.category || "") : "" },
			{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "Published\nDraft", default: prompt ? prompt.status : "Published" },
			{ fieldname: "rendering_engine", label: __("Rendering Engine"), fieldtype: "Select", options: "Jinja2\nFormat String\nRaw", default: prompt ? (prompt.rendering_engine || "Jinja2") : "Jinja2" },
			{ fieldname: "sec1", fieldtype: "Section Break" },
			{ fieldname: "description", label: __("Description"), fieldtype: "Small Text", default: prompt ? (prompt.description || "") : "" },
			{ fieldname: "template_content", label: __("Template Content"), fieldtype: "Code", options: "Jinja", default: prompt ? (prompt.template_content || "") : "" },
			{ fieldname: "arguments", label: __("Arguments (JSON)"), fieldtype: "Code", options: "JSON", default: JSON.stringify(prompt ? (prompt.arguments || []) : [], null, 2) },
		],
		primary_action_label: __("Save Prompt"),
		primary_action(values) {
			frappe.call({
				method: "lumen_assistant.api.admin.prompts.save_prompt_template",
				args: { prompt_data: values },
				callback: (r) => {
					if (r.message && r.message.success) {
						d.hide();
						frappe.show_alert({ message: r.message.message, indicator: "green" });
						_load_prompts(frm);
					} else {
						frappe.msgprint((r.message && r.message.message) || __("Failed to save prompt"));
					}
				},
			});
		},
	});
	d.show();
}
