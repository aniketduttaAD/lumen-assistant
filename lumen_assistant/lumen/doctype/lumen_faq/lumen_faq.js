// Lumen Assistant - AI Assistant integration for Frappe Framework
// Copyright (C) 2025-2026 Aniket Dutta
// AGPL-3.0 License

const FAQ_SECTIONS = [
	{
		category: "Getting Started & API Keys",
		items: [
			{
				q: "Which API keys do I need to run Lumen Chat?",
				a: "You need at least one LLM provider key configured in <b>Lumen Chat Settings</b>: either a <b>Google Gemini API Key</b> (<code>gemini_api_key</code>) or an <b>OpenRouter API Key</b> (<code>openrouter_api_key</code>, default model <code>@preset/lumen</code>). You can also configure a backup provider key and daily token/cost limits.",
			},
			{
				q: "Which user roles are required to access Lumen?",
				a: "Assign <b>Lumen User</b> to people who should chat and use tools within their Frappe permissions, or <b>Lumen Admin</b> (alongside System Manager) to manage plugins, tools, skills, prompts, and settings. Also ensure <code>lumen_enabled</code> is checked on the User record.",
			},
			{
				q: "Where do users open Lumen Chat?",
				a: "Users can open the full-page workspace at <code>/lumen</code> or click the floating <b>Lumen</b> widget in the bottom-right corner of Frappe Desk (and in Helpdesk, Insights, or CRM if enabled in <b>Lumen Widget Embed App</b>).",
			},
		],
	},
	{
		category: "Installation & Frappe Cloud",
		items: [
			{
				q: "How do I install and build Lumen Assistant on Frappe Bench or Frappe Cloud?",
				a: "Run <code>bench get-app https://github.com/aniketduttaAD/lumen-assistant.git</code>, <code>bench --site &lt;site&gt; install-app lumen_assistant</code>, <code>bench --site &lt;site&gt; migrate</code>, and <code>bench build --app lumen_assistant</code>. Note that Vite 8 requires <b>Node.js &gt;= 22.12</b> on the build bench.",
			},
			{
				q: "Do I need a dedicated lumen_relay worker on Frappe Cloud?",
				a: "No. Dedicated <code>bench worker --queue lumen_relay</code> workers are optional (useful on Private Benches / Docker). On shared Frappe Cloud benches where <code>lumen_relay</code> is not configured, Lumen automatically falls back to its in-process relay pool.",
			},
		],
	},
	{
		category: "Custom Apps & Knowledge Base",
		items: [
			{
				q: "How does Lumen know about my custom Frappe apps and Desk customisations?",
				a: "Lumen indexes all installed apps (Python AST, <code>@frappe.whitelist</code> APIs, <code>hooks.py</code>, DocTypes, Reports, Workspaces, Workflows) and 27 live Desk customisation DocTypes (Server Scripts, Client Scripts, Custom Fields, Property Setters, Workflows, Web Forms, Notifications, <b>Lumen Knowledge</b>, <b>Lumen Page</b>) into MariaDB (<code>Lumen App Knowledge Entry</code>).",
			},
			{
				q: "Do we use vector embeddings or an external vector database?",
				a: "No. Lumen uses MariaDB <code>InnoDB FULLTEXT</code> search with a 2-stage strict-then-OR query and symbol/title boosting, plus structural AST extraction. This avoids external vector DBs, keeps exact ERPNext DocType/field names accurate, and updates a single row immediately on save.",
			},
			{
				q: "How do I rebuild or refresh the Custom App Knowledge Base from Desk?",
				a: "Open <b>Lumen Chat Settings</b> and click <b>Refetch Custom Apps</b> (incremental—skips unchanged files using SHA-1 hashes) or <b>Rebuild Full Knowledge Index</b> (full re-parse). Check <b>Knowledge Index Status</b> (or the dashboard timestamp indicator) and <b>Lumen App Knowledge Sync</b> for per-app <code>last_synced</code> timestamps and errors.",
			},
			{
				q: "How do I add custom company docs or SOPs for standard users?",
				a: "Create records in <b>Lumen Knowledge</b> (with <code>title</code>, <code>topic</code>, <code>enabled</code>, and Markdown <code>content</code>). They are indexed immediately on save and searchable by standard users without exposing internal Python/JS source code.",
			},
		],
	},
	{
		category: "MCP & ERPNext Authentication",
		items: [
			{
				q: "How do external MCP clients (Claude, Cursor, etc.) authenticate?",
				a: "Lumen uses <b>ERPNext default authentication only</b> (no OAuth setup needed). Copy the <b>MCP Endpoint URL</b> from <b>Lumen Settings</b> (<code>/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp</code>) and pass <code>Authorization: token &lt;api_key&gt;:&lt;api_secret&gt;</code> (generated from User → API Access) or an active ERPNext session cookie.",
			},
			{
				q: "Why are browser_* tools hidden from external MCP clients?",
				a: "Browser tools (<code>lumen</code> plugin) act inside the logged-in user's active Desk tab and are marked <code>chat_ui_only</code>, so they are automatically stripped from external MCP callers.",
			},
		],
	},
	{
		category: "Skills, Tools & Write Safety",
		items: [
			{
				q: "Why are run_python_code and run_database_query off by default?",
				a: "For production safety, <code>run_python_code</code> and <code>run_database_query</code> start disabled on fresh installs. System Managers / Lumen Admins can enable them in <b>Lumen Settings → Plugins &amp; Tools</b> if needed.",
			},
			{
				q: "How do I control whether Lumen can create, update, or delete ERPNext records?",
				a: "Set the write governance mode in <b>Lumen Chat Settings</b> (<code>Read only</code>, <code>Auto-approve creates and updates</code>, or <code>Auto-approve all changes</code>). Protected system DocTypes are always blocked, and deletes / outbound emails ask for confirmation.",
			},
		],
	},
	{
		category: "Token Optimization & Cost Control",
		items: [
			{
				q: "How does Lumen minimize LLM token usage and cost?",
				a: "Keep <b>Classic Token Mode</b> unchecked in <b>Lumen Chat Settings</b>. Lumen uses tiered routing (<code>FAST</code> / <code>WORK</code> / <code>DEEP</code>), lean progressive tool loading (3–7 intent-matched tools), prompt prefix snapshot caching, tool result truncation (1,500 tokens default), automatic history compaction, and disables hidden reasoning tokens when thinking is off.",
			},
		],
	},
	{
		category: "Troubleshooting & Support",
		items: [
			{
				q: "The chat widget is not appearing on Desk—what should I check?",
				a: "1) Verify <b>Enable Lumen Chat</b> is checked in <b>Lumen Settings</b>. 2) Confirm your User has the <b>Lumen User</b> or <b>Lumen Admin</b> role and <code>lumen_enabled</code> is checked. 3) Run <code>bench build --app lumen_assistant</code> and clear browser cache.",
			},
			{
				q: "How do I run a full health check of DB, Redis, Socket.IO, and API keys?",
				a: "Open <b>Lumen Chat Settings</b> and click <b>Setup Check</b> in the toolbar, or check <b>Usage (7 days)</b> and <b>Error Log</b> for any provider or worker errors.",
			},
			{
				q: "Who do I contact for help, bug reports, or publishing support?",
				a: "Email <b><a href='mailto:aniketdutta318@gmail.com'>aniketdutta318@gmail.com</a></b> or open an issue at <a href='https://github.com/aniketduttaAD/lumen-assistant/issues' target='_blank' rel='noopener'>github.com/aniketduttaAD/lumen-assistant/issues</a>.",
			},
		],
	},
];

frappe.ui.form.on("Lumen FAQ", {
	refresh(frm) {
		frm.disable_save();
		frm.add_custom_button(__("Open Lumen Settings"), () => {
			frappe.set_route("Form", "Lumen Settings");
		}, __("Go To"));
		frm.add_custom_button(__("Open Lumen Chat Settings"), () => {
			frappe.set_route("Form", "Lumen Chat Settings");
		}, __("Go To"));
		_render_faqs(frm);
	},
});

function _render_faqs(frm) {
	const field = frm.get_field("faq_html");
	if (!field) return;

	const sectionsHtml = FAQ_SECTIONS.map(
		(sec) => `
		<div class="lumen-faq-section" style="margin-bottom: 20px;">
			<h4 style="margin: 0 0 10px 0; font-size: 15px; font-weight: 600; color: var(--heading-color);">
				${frappe.utils.escape_html(sec.category)}
			</h4>
			${sec.items
				.map(
					(item) => `
				<details class="lumen-faq-item" open style="border: 1px solid var(--border-color); border-radius: 8px; padding: 10px 14px; margin-bottom: 8px; background: var(--card-bg);">
					<summary style="cursor: pointer; font-weight: 600; font-size: 13.5px; color: var(--text-color);">
						${frappe.utils.escape_html(item.q)}
					</summary>
					<div style="margin-top: 8px; font-size: 13px; line-height: 1.55; color: var(--text-muted);">
						${item.a}
					</div>
				</details>`
				)
				.join("")}
		</div>`
	).join("");

	field.$wrapper.html(`
		<div style="max-width: 920px; padding: 8px 4px;">
			<div style="display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 18px; padding: 14px 16px; border: 1px solid var(--border-color); border-radius: 10px; background: var(--subtle-fg);">
				<div>
					<div style="font-size: 16px; font-weight: 700;">Lumen Assistant — Setup, Troubleshooting &amp; FAQs</div>
					<div style="font-size: 12.5px; color: var(--text-muted); margin-top: 2px;">
						Need help? Contact <a href="mailto:aniketdutta318@gmail.com">aniketdutta318@gmail.com</a>
					</div>
				</div>
				<input type="search" class="form-control lumen-faq-search" placeholder="Filter FAQs (e.g. Frappe Cloud, API key, MCP, knowledge, token)..." style="max-width: 340px;" />
			</div>
			<div class="lumen-faq-list">${sectionsHtml}</div>
		</div>
	`);

	field.$wrapper.find(".lumen-faq-search").on("input", function () {
		const term = ($(this).val() || "").toLowerCase().trim();
		field.$wrapper.find(".lumen-faq-section").each(function () {
			let visible = 0;
			$(this)
				.find(".lumen-faq-item")
				.each(function () {
					const match = !term || $(this).text().toLowerCase().includes(term);
					$(this).toggle(match);
					if (match) visible += 1;
				});
			$(this).toggle(visible > 0);
		});
	});
}
