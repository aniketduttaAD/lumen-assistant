import { describe, expect, it } from "vitest";
import {
	FEATURE_IDS,
	availableFeatures,
	featureForPath,
	previewContent,
	featureById,
	COACH_STOPS,
} from "./featureCatalog";

const ALL = ["pages", "templates"];

describe("availableFeatures", () => {
	it("offers Pages and Prompt templates only", () => {
		expect(availableFeatures().map((f) => f.id)).toEqual(ALL);
	});
});

describe("featureForPath", () => {
	it("maps a feature's routes, and nothing else", () => {
		expect(featureForPath("/pages/sales")).toBe("pages");
		expect(featureForPath("/pages")).toBe("pages");
		expect(featureForPath("/pagesx")).toBe(null);
		expect(featureForPath("/knowledge")).toBe(null);
		expect(featureForPath("/agents/WF-1")).toBe(null);
		expect(featureForPath("/chat")).toBe(null);
		expect(featureForPath(undefined)).toBe(null);
	});
});

describe("previewContent", () => {
	it("is the SpotlightModal shape: three uses and Give it a try / Maybe later", () => {
		for (const id of FEATURE_IDS) {
			const c = previewContent(featureById(id));
			expect(c.media).toEqual({ art: "feature", feature: id });
			expect(c.highlights).toHaveLength(3);
			expect(c.primary.label).toBe("Give it a try");
			expect(c.secondary.label).toBe("Maybe later");
		}
	});
});

describe("COACH_STOPS", () => {
	it("points the last stop at the chat panel, not the icon rail", () => {
		expect(COACH_STOPS.some((s) => s.selector === ".nav-rail")).toBe(false);
		expect(COACH_STOPS.some((s) => s.selector === ".chat-panel")).toBe(true);
	});
});
