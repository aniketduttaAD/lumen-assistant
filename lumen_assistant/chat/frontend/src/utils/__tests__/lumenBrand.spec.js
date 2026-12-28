import { describe, expect, it } from "vitest";
import { LUMEN_ANIMATED, lumenMarkSrc } from "../lumenBrand.js";

describe("lumenMarkSrc", () => {
	it("uses the animated SVG mark for every UI size", () => {
		expect(lumenMarkSrc(28)).toBe(LUMEN_ANIMATED);
		expect(lumenMarkSrc(40)).toBe(LUMEN_ANIMATED);
		expect(lumenMarkSrc(96)).toBe(LUMEN_ANIMATED);
	});
});
