import { describeDraftBuilder } from "@/utils/__tests__/lumenPageDraftCases";
import { lumen_page_draft_frame, lumen_page_draft_srcdoc, lumen_page_shown_theme } from "./lumenPageDraft";

describeDraftBuilder("SPA module", { srcdoc: lumen_page_draft_srcdoc, frame: lumen_page_draft_frame, shownTheme: lumen_page_shown_theme });
