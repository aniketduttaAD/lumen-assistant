import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
	cycleStart, quotaThreshold, pickAnnouncement, quotaContent, announcementContent,
	formatResetDate, nextResetDate, localDate, storage, PLANS_ROUTE, USAGE_BUY_ROUTE, DAILY_KEY,
} from "./spotlightRules";

const NOW = new Date(2026, 9, 3, 12, 0, 0); // 3 Oct 2026 local

// Reset dates roll forward with the clock, so every test in this file runs on NOW.
beforeEach(() => {
	vi.useFakeTimers();
	vi.setSystemTime(NOW);
});
afterEach(() => vi.useRealTimers());

describe("quotaThreshold", () => {
	it("is 0 for missing, unlimited or fallback status", () => {
		expect(quotaThreshold(null)).toBe(0);
		expect(quotaThreshold({ is_unlimited: true, percentage_used: 99 })).toBe(0);
		expect(quotaThreshold({ is_fallback: true, credits_exhausted: true })).toBe(0);
	});
	it("is 100 only when every credit is gone", () => {
		expect(quotaThreshold({ credits_exhausted: true, percentage_used: 100 })).toBe(100);
	});});

describe("cycleStart / nextResetDate", () => {
	it("uses Lumen Chat's cycle start, else the first of the month", () => {
		expect(cycleStart({ billing_cycle_start: "2026-09-24 00:00:00" }, NOW)).toBe("2026-09-24");
		expect(cycleStart({}, NOW)).toBe("2026-10-01");
	});
	it("resets one month after the cycle start", () => {
		expect(nextResetDate({ billing_cycle_start: "2026-09-24" })).toBe("2026-10-24");
		expect(nextResetDate({})).toBeNull();
	});
	it("clamps month-end overflow", () => {
		const at = (y, m, d) => new Date(y, m, d, 12);
		expect(nextResetDate({ billing_cycle_start: "2026-01-31" }, at(2026, 0, 31))).toBe("2026-02-28");
		expect(nextResetDate({ billing_cycle_start: "2025-12-31" }, at(2025, 11, 31))).toBe("2026-01-31");
		expect(nextResetDate({ billing_cycle_start: "2026-03-31" }, at(2026, 2, 31))).toBe("2026-04-30");
	});
	describe("when the cycle has not rolled yet", () => {
		beforeEach(() => {
			vi.useFakeTimers();
			vi.setSystemTime(new Date(2026, 9, 27, 12));
		});
		afterEach(() => vi.useRealTimers());

		it("returns the first date strictly after today", () => {
			expect(nextResetDate({ billing_cycle_start: "2026-09-26" })).toBe("2026-11-26");
			expect(nextResetDate({ billing_cycle_start: "2026-10-05" })).toBe("2026-11-05");
			expect(nextResetDate({ billing_cycle_start: "2026-09-27" })).toBe("2026-11-27");
		});
		it("keeps clamping short months while rolling forward", () => {
			expect(nextResetDate({ billing_cycle_start: "2026-01-31" })).toBe("2026-10-31");
			expect(nextResetDate({ billing_cycle_start: "2026-01-31" }, new Date(2026, 10, 15))).toBe("2026-11-30");
		});
	});	it("localDate is the viewer's calendar day", () => {
		expect(localDate(NOW)).toBe("2026-10-03");
	});
});

describe("pickAnnouncement", () => {
	it("returns the first undismissed modal-style item", () => {
		const list = [
			{ id: "a", display_style: "banner" },
			{ id: "b", display_style: "modal", dismissed: true },
			{ id: "c", display_style: "modal" },
		];
		expect(pickAnnouncement(list).id).toBe("c");
		expect(pickAnnouncement([])).toBeNull();
		expect(pickAnnouncement(undefined)).toBeNull();
	});
});




describe("announcementContent", () => {
	it("maps an Lumen Chat notification", () => {
		const c = announcementContent({
			id: "n1", title: "Agents", message: "Build **agents**", eyebrow: "New",
			highlights: ["One"], media_url: "https://ar/files/a.mp4", media_type: "video", media_alt: "Demo",
			action_label: "Try it", action_route: "/pages", action_url: null,
		});
		expect(c).toMatchObject({
			kind: "announcement", id: "n1", eyebrow: "New", title: "Agents",
			media: { url: "https://ar/files/a.mp4", type: "video", alt: "Demo" },
			primary: { label: "Try it", route: "/pages" },
			secondary: { label: "Not now" },
		});
	});
	it("no media gives media null; url target kept", () => {
		const c = announcementContent({ id: "n2", title: "t", action_label: "Read", action_url: "https://x.com" });
		expect(c.media).toBeNull();
		expect(c.primary).toEqual({ label: "Read", url: "https://x.com" });
	});
	it("rejects malicious route and url targets", () => {
		const c1 = announcementContent({ id: "n3", title: "t", action_label: "Go", action_route: "//evil.com" });
		expect(c1.primary).toEqual({ label: "Go" });
		const c2 = announcementContent({ id: "n4", title: "t", action_label: "Go", action_route: "https://evil" });
		expect(c2.primary).toEqual({ label: "Go" });
		const c3 = announcementContent({ id: "n5", title: "t", action_label: "Go", action_url: "javascript:alert(1)" });
		expect(c3.primary).toEqual({ label: "Go" });
	});
	it("uses 'Got it' when action_label is empty", () => {
		const c = announcementContent({ id: "n6", title: "t", action_label: "", action_route: "/test" });
		expect(c.primary).toEqual({ label: "Got it", route: "/test" });
	});
	it("no targets and no label uses 'Got it'", () => {
		const c = announcementContent({ id: "n7", title: "t", action_label: "" });
		expect(c.primary).toEqual({ label: "Got it" });
	});
});

describe("storage", () => {
	beforeEach(() => vi.restoreAllMocks());
	it("swallows localStorage errors", () => {
		vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked"); });
		vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("blocked"); });
		expect(storage.get("k")).toBeNull();
		expect(() => storage.set("k", "v")).not.toThrow();
	});
});

describe("DAILY_KEY", () => {
	it("scopes the daily cap to one surface", () => {
		expect(DAILY_KEY("u@acme.com", "spa")).toBe("lumen_spotlight_last_shown:u@acme.com:spa");
		expect(DAILY_KEY("u@acme.com", "widget")).toBe("lumen_spotlight_last_shown:u@acme.com:widget");
	});

	it("keeps the two surfaces from consuming each other's showing", () => {
		expect(DAILY_KEY("u@acme.com", "spa")).not.toBe(DAILY_KEY("u@acme.com", "widget"));
	});
});


describe("quotaThreshold uses the same rounding as the title", () => {
	it("does not fire at a server-rounded 80% when used/total is still under 80%", () => {
		expect(quotaThreshold({ quota_used: 7999.6, quota_total: 10000, percentage_used: 80.0, in_overage: false })).toBe(0);
	});

	it("fires once used/total reaches 80%", () => {
		expect(quotaThreshold({ quota_used: 8000, quota_total: 10000, percentage_used: 80.0, in_overage: false })).toBe(80);
	});
});

describe("quotaContent", () => {
	it("says the daily limit is reached at 100%, with a plain dismiss", () => {
		const c = quotaContent({ quota_total: 100, quota_used: 100, quota_remaining: 0, credits_exhausted: true });
		expect(c.threshold).toBe(100);
		expect(c.title).toContain("today's usage limit");
		expect(c.primary).toEqual({ label: "Got it" });
		expect(c.secondary).toBeNull();
	});

	it("states the real percentage below the limit", () => {
		const c = quotaContent({ quota_total: 1000, quota_used: 870, quota_remaining: 130 });
		expect(c.threshold).toBe(80);
		expect(c.title).toBe("You've used 87% of today's usage limit");
	});
});
