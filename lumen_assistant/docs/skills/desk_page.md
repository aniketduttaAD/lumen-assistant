# Desk Pages

## Overview

A Desk Page is a full page at `/app/<page-name>`. Apps ship them as files in `<module>/page/<page_name>/` (`.json`, `.js`, optional `.html` and `.py`); a site can also hold `Page` records made in Desk. Check what exists with `search_app_knowledge` using `kind: desk_page`, and the Page fields with `get_doctype_info` on `Page`.

## Page script

```js
frappe.pages["sales-dashboard"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Sales Dashboard"),
		single_column: true,
	});
	page.set_primary_action(__("Refresh"), () => load(page));
	load(page);
};

function load(page) {
	frappe.xcall("my_app.api.sales_summary").then((data) => {
		$(page.body).html(`<p>${__("Orders today")}: ${data.count}</p>`);
	});
}
```

## Workflow

1. Roles on the Page decide who may open it; a page without roles is open to every Desk user.
2. Server data comes from a whitelisted method (`@frappe.whitelist(methods=["GET"])`) that checks permission itself.
3. For a simpler page in chat or Desk without app code, prefer a Lumen Page (`load_skill("lumen-page")`).

## Checks

The page script is checked for unknown names, and the card refuses code that does not parse.
