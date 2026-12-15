import { getCall } from "../_core";

export const lumenPage = {
	// `name` is the record name, which for a personal page is not its slug.
	getPage: (name) => getCall("lumen_assistant.api.lumen_page.get_page", { slug: name }),

	// Every page the user may open: their own first, then shared ones, newest first.
	listPages: () => getCall("lumen_assistant.api.lumen_page.list_pages"),
};
