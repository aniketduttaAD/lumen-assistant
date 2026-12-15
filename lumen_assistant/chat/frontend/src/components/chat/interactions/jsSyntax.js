import { baseToolName } from "@/utils/toolNames";

// Fields that hold JavaScript, per DocType. Mirrors JS_FIELDS in utils/code_checks.py.
const JS_FIELDS = {
	"Client Script": ["script"],
	"Custom HTML Block": ["script"],
	"Web Page": ["javascript"],
	"Web Form": ["client_script"],
	"Lumen Page": ["script"],
	Page: ["script"],
	Report: ["javascript"],
};

function records(input) {
	if (!input || typeof input !== "object") return [];
	const out = [];
	if (input.data && typeof input.data === "object") out.push([input.doctype, input.data]);
	for (const rec of input.records || []) {
		if (rec && typeof rec === "object") {
			out.push(rec.data ? [rec.doctype || input.doctype, rec.data] : [input.doctype, rec]);
		}
	}
	return out;
}

// Syntax errors in the JavaScript a write would save. `new Function` parses the code and does
// not run it: the function it returns is never called.
export function jsSyntaxErrors(toolName, input) {
	if (!["create_document", "update_document"].includes(baseToolName(toolName))) return [];
	const errors = [];
	for (const [doctype, data] of records(input)) {
		for (const field of JS_FIELDS[doctype] || []) {
			const code = data?.[field];
			if (typeof code !== "string" || !code.trim()) continue;
			try {
				new Function(code); // eslint-disable-line no-new-func
			} catch (e) {
				errors.push(`${field}: ${e.message}`);
			}
		}
	}
	return errors;
}
