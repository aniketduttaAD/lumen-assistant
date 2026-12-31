// Lumen Assistant - AI Assistant integration for Frappe Framework
// Copyright (C) 2025-2026 Aniket Dutta
//
// This program is free software: you can redistribute it and/or modify
// it under the terms of the GNU Affero General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.
//
// This program is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU Affero General Public License for more details.
//
// You should have received a copy of the GNU Affero General Public License
// along with this program.  If not, see <https://www.gnu.org/licenses/>.

frappe.ui.form.on("Lumen Chat Settings", {
	refresh(frm) {
		frappe.require("/assets/lumen_assistant/css/lumen_desk.css");
		frm.trigger("show_server_setup");
		frm.trigger("show_knowledge_index_status");
		frm.trigger("add_operations_buttons");
		frm.add_custom_button(__("Open Lumen Settings"), () => {
			frappe.set_route("Form", "Lumen Settings");
		}, __("Go To"));
		frm.add_custom_button(__("Open Lumen Knowledge"), () => {
			frappe.set_route("List", "Lumen Knowledge");
		}, __("Go To"));
		frm.add_custom_button(__("FAQs & Help"), () => {
			frappe.set_route("Form", "Lumen FAQ");
		}, __("Go To"));
	},

	add_operations_buttons(frm) {
		frm.add_custom_button(__("My Assistant Activity"), () => {
			frappe.set_route("query-report", "Lumen Activity");
		}, __("Go To"));
		if (!frappe.user.has_role(["System Manager", "Lumen Admin"])) return;

		const esc = (value) => frappe.utils.escape_html(String(value));
		const table = (rows) =>
			`<table class="table table-sm">${rows
				.map((row) => `<tr>${row.map((cell) => `<td>${esc(cell)}</td>`).join("")}</tr>`)
				.join("")}</table>`;
		const show = (method, title, args, render) =>
			frappe.call({
				method: `lumen_assistant.api.health.${method}`,
				type: "GET",
				args,
				callback: ({ message }) => frappe.msgprint({ title, message: render(message), wide: true }),
			});

		frm.add_custom_button(__("Setup Check"), () => {
			show("setup_checklist", __("Setup Check"), {}, (steps) =>
				table(steps.map((s) => [s.done ? "✓" : "○", s.step]))
			);
		});
		frm.add_custom_button(__("Usage (7 days)"), () => {
			show("metrics", __("Usage, last 7 days"), { hours: 168 }, (m) =>
				table([
					[__("Turns"), m.turns],
					[__("Model calls"), m.model_calls],
					[__("Failed calls"), m.failed_calls],
					[__("Fallbacks"), m.fallbacks],
					[__("Cost (USD)"), m.cost],
					[__("Median cost per turn"), m.cost_per_turn_median],
					[__("95th percentile cost per turn"), m.cost_per_turn_p95],
					[__("Cached share of input"), `${Math.round(m.cached_input_share * 100)}%`],
				]) +
				table(Object.entries(m.cost_by_tier).map(([tier, cost]) => [tier, cost])) +
				table(m.tools.slice(0, 15).map((t) => [t.tool, t.calls, t.failed, `${t.p95_seconds}s`]))
			);
		});
	},

	refetch_app_knowledge(frm) {
		frappe.call({
			method: "lumen_assistant.chat.doctype.lumen_chat_settings.lumen_chat_settings.refetch_app_knowledge",
			callback: () => {
				frappe.show_alert({
					message: __("Custom app index queued — unchanged files are skipped"),
					indicator: "green",
				});
				setTimeout(() => frm.reload_doc(), 2500);
			},
		});
	},

	rebuild_knowledge_index(frm) {
		frappe.call({
			method: "lumen_assistant.chat.doctype.lumen_chat_settings.lumen_chat_settings.rebuild_knowledge_index",
			callback: () => {
				frappe.show_alert({
					message: __("Full index rebuild queued — all apps and site records"),
					indicator: "green",
				});
				setTimeout(() => frm.reload_doc(), 2500);
			},
		});
	},

	show_knowledge_index_status(frm) {
		if (!frappe.user.has_role("System Manager")) return;
		const status = frm.doc.knowledge_index_status || "";
		if (status.toLowerCase().includes("not built")) {
			frm.dashboard.add_indicator(__("App knowledge: not built yet"), "orange");
			return;
		}
		if (status) {
			const stamp = status.split(": ", 1)[0];
			frm.dashboard.add_indicator(__("App knowledge: {0}", [stamp]), "blue");
		}
		frm.add_custom_button(__("App Knowledge Sync"), () => {
			frappe.set_route("List", "Lumen App Knowledge Sync");
		}, __("Go To"));
	},

	show_server_setup(frm) {
		if (!frappe.user.has_role("System Manager")) return;

		frappe.call({
			method: "lumen_assistant.chat.server_setup.get_server_setup",
			type: "GET",
			callback: ({ message }) => {
				const reasons = [];
				if (message?.status === "warning") {
					frm.dashboard.add_indicator(__("Web server setup needs attention"), "orange");
					reasons.push(...message.reasons);
				}
				if (message?.relay?.status === "warning") {
					frm.dashboard.add_indicator(__("Chat relay workers need attention"), "orange");
					reasons.push(...message.relay.reasons);
				}
				if (reasons.length) {
					frm.dashboard.set_headline_alert(
						reasons.map((reason) => frappe.utils.escape_html(reason)).join("<br>"),
						"orange"
					);
				}
			},
		});
	}
});
