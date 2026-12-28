/**
 * Which Spotlight to show, and what it says. Pure: no Vue, no network.
 * The Desk widget's panel shares this module (surface "widget"), so there is one copy of the rules.
 */

import { percentUsed } from "@/utils/creditPercent";

export const DAILY_KEY = (user, surface) => `lumen_spotlight_last_shown:${user}:${surface}`;
export const QUOTA_KEY = (user, cycle, threshold) => `lumen_quota_moment:${user}:${cycle}:${threshold}`;

const pad = (n) => String(n).padStart(2, "0");

export function localDate(now = new Date()) {
	return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

export function cycleStart(status, now = new Date()) {
	const raw = status?.billing_cycle_start;
	if (raw) return String(raw).slice(0, 10);
	return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-01`;
}

/**
 * The first cycle date strictly after today. Lumen Chat only moves `billing_cycle_start` when the cycle
 * rolls, so a stale start is walked forward month by month (clamping to short months).
 */
export function nextResetDate(status, now = new Date()) {
	const raw = status?.billing_cycle_start;
	if (!raw) return null;
	const [y, m, d] = String(raw).slice(0, 10).split("-").map(Number);
	const today = localDate(now);
	for (let step = 1; ; step++) {
		const last = new Date(y, m - 1 + step + 1, 0).getDate();
		const candidate = localDate(new Date(y, m - 1 + step, Math.min(d, last)));
		if (candidate > today) return candidate;
	}
}

export function formatResetDate(iso) {
	const [y, m, d] = iso.split("-").map(Number);
	return new Date(y, m - 1, d).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

export function quotaThreshold(status) {
	if (!status || status.is_unlimited || status.is_fallback) return 0;
	if (status.credits_exhausted === true) return 100;
	if (percentUsed(status) >= 80) return 80;
	return 0;
}

export function pickAnnouncement(notifications) {
	return (notifications || []).find((n) => n.display_style === "modal" && !n.dismissed) || null;
}

const fmt = (n) => Math.max(0, Math.round(Number(n) || 0)).toLocaleString();

/** The quota Spotlight: the daily token limit is reached or close. */
export function quotaContent(status) {
	const threshold = quotaThreshold(status);
	const exhausted = threshold === 100;
	return {
		kind: "quota",
		id: `quota-${threshold}`,
		threshold,
		eyebrow: "Daily limit",
		title: exhausted
			? "You've reached today's usage limit"
			: `You've used ${percentUsed(status)}% of today's usage limit`,
		body: exhausted
			? "Chat is paused until the limit resets tomorrow. Ask an administrator to raise it if you need more."
			: `${fmt(status?.quota_remaining)} tokens left today.`,
		highlights: [],
		media: { art: "quota" },
		primary: { label: "Got it" },
		secondary: null,
	};
}

export function announcementContent(n) {
	const label = n.action_label && String(n.action_label).trim() ? n.action_label : "Got it";
	const primary = { label };

	// Validate route: must start with / (not // or /\) and have no whitespace
	if (n.action_route && /^\/(?![/\\])/.test(n.action_route) && !/\s/.test(n.action_route)) {
		primary.route = n.action_route;
	} else if (n.action_url) {
		// Validate URL: must parse and have http/https protocol
		try {
			const url = new URL(n.action_url);
			if (url.protocol === "http:" || url.protocol === "https:") {
				primary.url = n.action_url;
			}
		} catch {
			// Invalid URL or not a URL, skip
		}
	}

	return {
		kind: "announcement",
		id: n.id,
		eyebrow: n.eyebrow || "",
		title: n.title,
		body: n.message || "",
		highlights: Array.isArray(n.highlights) ? n.highlights : [],
		media: n.media_url ? { url: n.media_url, type: n.media_type || "image", alt: n.media_alt || "" } : null,
		primary,
		secondary: { label: "Not now" },
	};
}

export const storage = {
	get(key) {
		try {
			return window.localStorage.getItem(key);
		} catch {
			return null;
		}
	},
	set(key, value) {
		try {
			window.localStorage.setItem(key, value);
		} catch {
			// Storage disabled: the cap and once-per-cycle rules hold for this page load only.
		}
	},
};
