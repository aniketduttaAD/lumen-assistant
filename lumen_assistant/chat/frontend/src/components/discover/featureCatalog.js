/**
 * Feature discovery: the features the rail dots and the Your Lumen panel can point to
 * (Pages, Prompt templates), with the moving preview and the
 * "Give it a try" target for each. Pure: no Vue, no network.
 *
 * The rule behind it: chat stays chat. Features are shown here, never pushed
 * inside a conversation. The "Want to try it?" question only comes after the
 * user clicked to see a feature.
 */
import { __ } from "@/utils/i18n";

/**
 * One entry per feature. `tryIt` says where "Give it a try" goes: a route,
 * or `templates` to open the prompt-template browser.
 */
export const FEATURES = [
	{
		id: "pages",
		routePrefix: "/pages",
		title: () => __("Pages"),
		blurb: () => __("Live reports from any answer"),
		popupTitle: () => __("Pages: live reports from any answer"),
		popupBody: () =>
			__(
				"Ask for numbers, then save the answer as a Page. Lumen keeps it up to date, and you can download it as PDF."
			),
		uses: () => [
			__("A sales summary your team checks each morning"),
			__("Receivables by customer, ready for the Monday meeting"),
			__("A stock report you can share as PDF"),
		],
		note: () => __("Lumen writes the question for you; you press send"),
		tryIt: { prompt: () => __("Show sales by customer for the last 3 months and save it as a Page.") },
	},
	{
		id: "templates",
		routePrefix: null,
		title: () => __("Prompt templates"),
		blurb: () => __("Reuse your best questions"),
		popupTitle: () => __("Prompt templates: ask your best questions again"),
		popupBody: () =>
			__("Pick a saved question, fill in the blanks, and send. Pin the ones you use most."),
		uses: () => [
			__("A monthly sales review with the month as a blank"),
			__("A customer summary for any customer you name"),
			__("Your team's standard stock check"),
		],
		note: () => __("Also opens from the composer's + menu"),
		tryIt: { templates: true },
	},
];

export const FEATURE_IDS = FEATURES.map((f) => f.id);

export function featureById(id) {
	return FEATURES.find((f) => f.id === id) || null;
}

/** The features this user can use. */
export function availableFeatures() {
	return FEATURES;
}

/** Which feature a route belongs to, so visiting it counts as "opened". */
export function featureForPath(path) {
	const p = String(path || "");
	const hit = FEATURES.find((f) => f.routePrefix && (p === f.routePrefix || p.startsWith(`${f.routePrefix}/`)));
	return hit ? hit.id : null;
}

/** The "show first, then ask" pop-up, in the shape SpotlightModal renders. */
export function previewContent(feature) {
	return {
		kind: "feature",
		id: `feature-${feature.id}`,
		feature: feature.id,
		eyebrow: feature.note(),
		title: feature.popupTitle(),
		body: feature.popupBody(),
		highlights: feature.uses(),
		media: { art: "feature", feature: feature.id },
		primary: { label: __("Give it a try") },
		secondary: { label: __("Maybe later") },
	};
}

/** The first-login tour: where things are, not how every feature works. */
export const COACH_STOPS = [
	{
		selector: ".welcome-composer-slot",
		title: () => __("Ask anything here"),
		text: () => __("Type a question about your business, in plain words."),
		place: "below",
	},
	{
		selector: ".qhd",
		title: () => __("Questions you can ask"),
		text: () => __("Pick a ready question, or type your own above."),
		place: "below",
	},
	{
		selector: ".chat-panel",
		title: () => __("Your chats live here"),
		text: () => __("Start a new chat, search past ones, or go back to Desk."),
		place: "right",
	},
];
