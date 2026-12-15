import { describe, expect, it } from "vitest";
import { jsSyntaxErrors } from "./jsSyntax";

describe("jsSyntaxErrors", () => {
	it("flags a Client Script that does not parse", () => {
		const input = { doctype: "Client Script", data: { script: "frappe.ui.form.on('X', { refresh(frm) {" } };
		expect(jsSyntaxErrors("create_document", input)).toHaveLength(1);
	});

	it("passes valid code and never runs it", () => {
		const input = { doctype: "Client Script", data: { script: "throw new Error('ran')" } };
		expect(jsSyntaxErrors("update_document", input)).toEqual([]);
	});

	it("ignores tools and doctypes that carry no JavaScript", () => {
		expect(jsSyntaxErrors("create_document", { doctype: "ToDo", data: { script: "{{" } })).toEqual([]);
		expect(jsSyntaxErrors("get_document", { doctype: "Client Script", data: { script: "{{" } })).toEqual([]);
	});
});
