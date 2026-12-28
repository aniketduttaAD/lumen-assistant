/** Shared 24×24 stroke icons. Callers: VectorIcon.vue, SlashMenu, templates, launcher tooltips. */

export const ICON_PATHS = {
	search: ["M21 21l-4.3-4.3", "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16z"],
	"file-text": [
		"M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z",
		"M14 2v6h6",
		"M16 13H8",
		"M16 17H8",
		"M10 9H8",
	],
	"chart-bar": ["M3 3v18h18", "M7 16v-5", "M12 16V8", "M17 16v-9"],
	users: [
		"M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2",
		"M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
		"M22 21v-2a4 4 0 0 0-3-3.87",
		"M16 3.13a4 4 0 0 1 0 7.75",
	],
	package: [
		"M16.5 9.4 7.55 4.24",
		"M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z",
		"M3.27 6.96 12 12.01l8.73-5.05",
		"M12 22.08V12",
	],
	factory: [
		"M2 20a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V8l-7 5V8l-7 5V4a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2Z",
		"M17 18h1",
		"M12 18h1",
		"M7 18h1",
	],
	"shopping-cart": [
		"M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z",
		"M3 6h18",
		"M16 10a4 4 0 0 1-8 0",
	],
	briefcase: ["M16 20V4a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16", "M2 8h20v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2Z"],
	"heart-pulse": [
		"M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z",
		"M3.22 12H9.5l.5-1 2 4.5 2-7 1.5 3.5h5.27",
	],
	"hard-hat": [
		"M2 18a1 1 0 0 0 1 1h18a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1H3a1 1 0 0 0-1 1z",
		"M10 10V5a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v5",
		"M4 15v-3a6 6 0 0 1 6-6",
		"M14 6a6 6 0 0 1 6 6v3",
	],
	"graduation-cap": [
		"M22 10v6",
		"M2 10l10-5 10 5-10 5z",
		"M6 12v5c3 3 9 3 12 0v-5",
	],
	clipboard: [
		"M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2",
		"M8 2h8v4H8z",
	],
	"message-circle": ["M7.9 20A9 9 0 1 0 4 16.1L2 22Z"],
	book: ["M4 19.5A2.5 2.5 0 0 1 6.5 17H20", "M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"],
	mic: ["M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z", "M19 10v2a7 7 0 0 1-14 0v-2", "M12 19v3"],
	lock: ["M7 11V7a5 5 0 0 1 10 0v4", "M5 11h14v10H5z"],
	rocket: [
		"M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z",
		"m12 15-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z",
		"M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0",
		"M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5",
	],
	folder: ["M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"],
	plus: ["M5 12h14", "M12 5v14"],
	"more-horizontal": ["M12 12h.01", "M19 12h.01", "M5 12h.01"],
	check: ["M20 6 9 17l-5-5"],
	x: ["M18 6 6 18", "M6 6l12 12"],
	square: ["M3 3h18v18H3z"],
	loader: ["M21 12a9 9 0 1 1-6.219-8.56"],
	ban: ["M4.93 4.93 19.07 19.07", "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z"],
	image: ["M21 15V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4", "m21 15-5-5L5 21", "M8.5 10a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3z"],
	circle: ["M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z"],
};

export const CATEGORY_ICON = {
	"data-quality": "search",
	documentation: "file-text",
	"sales-crm": "chart-bar",
	"hr-payroll": "users",
	purchasing: "package",
	manufacturing: "factory",
};

export const PACK_ICON = {
	manufacturing: "factory",
	"retail-distribution": "shopping-cart",
	services: "briefcase",
	healthcare: "heart-pulse",
	construction: "hard-hat",
	education: "graduation-cap",
};

export const TASK_ICON = {
	pending: "square",
	running: "loader",
	unfinished: "loader",
	done: "check",
	failed: "x",
	skipped: "ban",
	stopped: "ban",
};

export const categoryIconName = (category) => CATEGORY_ICON[category] || "clipboard";

export const packIconName = (pack) => PACK_ICON[pack] || "package";

export const taskIconName = (status) => TASK_ICON[status] || TASK_ICON.pending;

export function vectorIconHtml(name, { size = 16, motion = "" } = {}) {
	const paths = ICON_PATHS[name] || ICON_PATHS.circle;
	const motionAttr = motion ? ` data-motion="${motion}"` : "";
	const inner = paths.map((d) => `<path d="${d}"></path>`).join("");
	return `<svg class="vector-icon"${motionAttr} width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${inner}</svg>`;
}
