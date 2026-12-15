# Web Forms

## Overview

A Web Form lets website users (or guests) create or edit records of one DocType at its `route`. It is a `Web Form` record: `doc_type`, `route`, `published`, `login_required`, `allow_edit`, `allow_multiple` and the `web_form_fields` table.

## Workflow

1. Check the DocType's fields with `get_doctype_info`; each web form field names one of them.
2. Decide access: `login_required` for logged-in users only; guests also need the DocType's create permission for Guest, which is a security decision for the user to make.
3. Add behaviour in `client_script`:

```js
frappe.web_form.after_load = () => {
	frappe.web_form.set_value("country", "India");
};

frappe.web_form.on("qty", (field, value) => {
	if (value > 100) {
		frappe.msgprint(__("Large orders are reviewed before confirmation."));
	}
});

frappe.web_form.validate = () => {
	const data = frappe.web_form.get_values();
	if (!data.email) {
		frappe.msgprint(__("Email is required"));
		return false;
	}
	return true;
};
```

## Checks

The client script is checked for unknown names on save, and the card refuses code that does not parse. Rules that must always hold belong in a Server Script, since a web form's script runs in the visitor's browser.
