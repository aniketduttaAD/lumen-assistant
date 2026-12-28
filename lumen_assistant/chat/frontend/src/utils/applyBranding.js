// Callers: userStore.init (SPA) and widget/main.js loadWidgetSettings (Desk widget).
// Default Lumen accent stays on the theme tokens so dark mode can use #818CF8.
// A custom Chat Settings accent still overrides the tokens on the given root.

export const DEFAULT_LUMEN_ACCENT = "#4F46E5";

const ACCENT_VARS = ["--lumen-accent", "--lumen-accent-hover", "--lumen-accent-soft"];

export const isDefaultLumenAccent = (accent) =>
	String(accent || "")
		.trim()
		.toUpperCase() === DEFAULT_LUMEN_ACCENT;

export const applyBrandingAccent = (branding, root = document.documentElement) => {
	if (!root || !branding) return;
	if (!branding.accent || isDefaultLumenAccent(branding.accent)) {
		ACCENT_VARS.forEach((name) => root.style.removeProperty(name));
		return;
	}
	root.style.setProperty("--lumen-accent", branding.accent);
	if (branding.accent_hover) {
		root.style.setProperty("--lumen-accent-hover", branding.accent_hover);
	}
	if (branding.accent_soft) {
		root.style.setProperty("--lumen-accent-soft", branding.accent_soft);
	}
};
