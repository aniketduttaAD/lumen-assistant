# Writing form JavaScript (Client API)

## Overview

How to write the JavaScript of a Client Script, a DocType's form script or a list view setting with names that exist on this site. Check every `frm.*` and `frappe.*` name with `client_api_reference` first; names differ between Frappe versions, and the reference reads the version installed here.

## Form events

```js
frappe.ui.form.on("Sales Invoice", {
	setup(frm) {
		// Runs once per form: set queries here.
		frm.set_query("customer", () => ({ filters: { disabled: 0 } }));
	},
	refresh(frm) {
		if (!frm.is_new() && frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Send Reminder"), () => {
				frappe.call({
					method: "my_app.api.send_reminder",
					args: { invoice: frm.doc.name },
					callback: (r) => frappe.show_alert(r.message || __("Sent")),
				});
			});
		}
	},
	customer(frm) {
		frm.set_df_property("customer_address", "reqd", frm.doc.customer ? 1 : 0);
	},
});
```

- `setup` runs once, `onload` when the record loads, `refresh` after every load and save, `validate` before save (call `frappe.throw` to stop it), a field name when that field changes.
- `frm.set_query(field, fn)` filters a Link field; for a field in a child table, `frm.set_query(field, table_fieldname, fn)`.
- `frappe.call` takes `method` and `args`; `frappe.xcall(method, args)` returns a promise.

## Child table events

```js
frappe.ui.form.on("Sales Invoice Item", {
	qty(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		frappe.model.set_value(cdt, cdn, "amount", row.qty * row.rate);
	},
	items_add(frm, cdt, cdn) {
		frappe.model.set_value(cdt, cdn, "qty", 1);
	},
});
```

A child row's handler goes on the child DocType; use `frappe.model.set_value(cdt, cdn, ...)` for the row, and `frm.set_value` for the parent.

## List view settings

A Client Script with view `List`:

```js
frappe.listview_settings["ToDo"] = {
	add_fields: ["status", "priority"],
	get_indicator(doc) {
		return doc.status === "Open" ? [__("Open"), "orange", "status,=,Open"] : [__("Closed"), "green", "status,=,Closed"];
	},
};
```

## Checks

- A save of JavaScript is checked: unknown `frm.*` names, unknown `frappe.*` namespaces and `frm.doc.<field>` fields the DocType does not have come back as `code_warnings`. The approval card refuses code that does not parse.
- Field names always come from `get_doctype_info`, never from memory.
