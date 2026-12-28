import { describe, it, expect } from "vitest";
import {
	LUMEN_VIZ_SEQUENCE,
	LUMEN_VIZ_SEQUENCE_DARK,
	vizSequence,
	vizColor,
	vizPeak,
	vizFade,
} from "./dataVizPalette";

describe("dataVizPalette", () => {
	it("anchors the light sequence on the brand indigo", () => {
		expect(LUMEN_VIZ_SEQUENCE[0]).toBe("#4F46E5");
		expect(LUMEN_VIZ_SEQUENCE[1]).toBe("#0891B2");
	});

	it("uses the dark indigo sequence", () => {
		expect(LUMEN_VIZ_SEQUENCE_DARK[0]).toBe("#818CF8");
		expect(LUMEN_VIZ_SEQUENCE_DARK[1]).toBe("#22D3EE");
	});

	it("contains NO leftover forest or rainbow colors", () => {
		const banned = ["#0ea5e9", "#a855f7", "#22c55e", "#ef4444", "#ec4899", "#0f6e5c"];
		for (const seq of [LUMEN_VIZ_SEQUENCE, LUMEN_VIZ_SEQUENCE_DARK]) {
			for (const c of seq) {
				expect(banned).not.toContain(c.toLowerCase());
			}
		}
	});

	it("vizSequence switches on isDark", () => {
		expect(vizSequence(false)).toBe(LUMEN_VIZ_SEQUENCE);
		expect(vizSequence(true)).toBe(LUMEN_VIZ_SEQUENCE_DARK);
	});

	it("vizColor wraps modulo the sequence length", () => {
		expect(vizColor(0, false)).toBe("#4F46E5");
		expect(vizColor(LUMEN_VIZ_SEQUENCE.length, false)).toBe(LUMEN_VIZ_SEQUENCE[0]);
	});

	it("peak/fade resolve per theme", () => {
		expect(vizPeak(false)).toBe("#4F46E5");
		expect(vizPeak(true)).toBe("#818CF8");
		expect(vizFade(false)).toBe("#C7D2FE");
		expect(vizFade(true)).toBe("#3730A3");
	});
});
