// Lumen Assistant - AI Assistant integration for Frappe Framework
// Copyright (C) 2025-2026 Aniket Dutta
// AGPL-3.0 License

frappe.query_reports["Lumen Token Usage"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.month_start(),
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
			reqd: 1,
		},
		{
			fieldname: "group_by",
			label: __("Group By"),
			fieldtype: "Select",
			options: ["Message", "User", "Provider", "Model", "Purpose", "Day"].join("\n"),
			default: "Message",
		},
		{
			fieldname: "provider",
			label: __("Provider"),
			fieldtype: "Select",
			options: ["", "Gemini", "OpenRouter"].join("\n"),
		},
		{ fieldname: "user", label: __("User"), fieldtype: "Link", options: "User" },
		{ fieldname: "session_id", label: __("Conversation"), fieldtype: "Data" },
	],
};
