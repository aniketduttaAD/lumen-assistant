import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describeDraftBuilder } from "@/utils/__tests__/lumenPageDraftCases";

// The Desk page inlines this plain script with Frappe's render_include, so the test loads it the same way:
// as source text, evaluated for the functions it declares.
const SOURCE = readFileSync(
	resolve(import.meta.dirname, "../../../../../lumen/page/lumen_pages/lumen_page_draft.js"),
	"utf-8",
);
const { lumen_page_draft_srcdoc, lumen_page_draft_frame, lumen_page_shown_theme } = new Function(
	`${SOURCE}\nreturn { lumen_page_draft_srcdoc, lumen_page_draft_frame, lumen_page_shown_theme };`,
)();

describeDraftBuilder("Desk copy", { srcdoc: lumen_page_draft_srcdoc, frame: lumen_page_draft_frame, shownTheme: lumen_page_shown_theme });
