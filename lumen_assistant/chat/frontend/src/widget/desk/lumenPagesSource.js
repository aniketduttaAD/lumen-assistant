import { readFileSync } from "node:fs";
import { resolve } from "node:path";

// The app package root, which render_include resolves "lumen_assistant/<path>" against.
const APP_ROOT = resolve(import.meta.dirname, "../../../../..");
const INCLUDE = /\{% include "lumen_assistant\/([^"]+)" %\}/g;

/** lumen_pages.js as Desk serves it: each include expanded in place, as Frappe's render_include does. */
export function lumenPagesSource() {
	const source = readFileSync(resolve(APP_ROOT, "lumen/page/lumen_pages/lumen_pages.js"), "utf-8");
	return source.replace(INCLUDE, (_, path) => readFileSync(resolve(APP_ROOT, path), "utf-8"));
}
