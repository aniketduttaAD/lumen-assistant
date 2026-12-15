frappe.query_reports["Lumen Activity"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From"),
			fieldtype: "Date",
			default: frappe.datetime.add_days(frappe.datetime.get_today(), -30),
		},
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{
			fieldname: "user",
			label: __("User"),
			fieldtype: "Link",
			options: "User",
			depends_on: "eval:frappe.user.has_role(['System Manager', 'Assistant Admin'])",
		},
	],
};
