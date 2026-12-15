import { describe, it, expect } from "vitest";
import { isBlocked } from "./quotaGate.js";

// The gate asks the server's `credits_exhausted` (the daily token limit is spent).
describe("widget send gate", () => {
	it("blocks when the daily limit is spent", () => {
		expect(isBlocked({ percentage_used: 100, credits_exhausted: true })).toBe(true);
	});

	it("allows the turn below the limit", () => {
		expect(isBlocked({ percentage_used: 100, credits_exhausted: false })).toBe(false);
	});

	it("never blocks an unlimited tenant", () => {
		expect(isBlocked({ is_unlimited: true, credits_exhausted: true })).toBe(false);
	});

	it("does not block when the quota status is missing", () => {
		expect(isBlocked(null)).toBe(false);
		expect(isBlocked(undefined)).toBe(false);
		expect(isBlocked({})).toBe(false);
	});
});
