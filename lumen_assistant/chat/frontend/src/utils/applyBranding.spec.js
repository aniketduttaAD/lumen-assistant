import { afterEach, describe, expect, it } from "vitest";
import { applyBrandingAccent, DEFAULT_LUMEN_ACCENT } from "./applyBranding";

describe("applyBrandingAccent", () => {
	afterEach(() => {
		document.documentElement.removeAttribute("style");
		document.documentElement.removeAttribute("data-theme");
	});

	it("leaves the default indigo accent on the theme tokens", () => {
		document.documentElement.style.setProperty("--lumen-accent", "#111111");
		applyBrandingAccent({
			accent: DEFAULT_LUMEN_ACCENT,
			accent_hover: "#4338CA",
			accent_soft: "rgba(79, 70, 229, 0.10)",
		});
		expect(document.documentElement.style.getPropertyValue("--lumen-accent")).toBe("");
		expect(document.documentElement.style.getPropertyValue("--lumen-accent-hover")).toBe("");
		expect(document.documentElement.style.getPropertyValue("--lumen-accent-soft")).toBe("");
	});

	it("applies a custom Chat Settings accent", () => {
		applyBrandingAccent({
			accent: "#0F766E",
			accent_hover: "#115E59",
			accent_soft: "rgba(15, 118, 110, 0.10)",
		});
		expect(document.documentElement.style.getPropertyValue("--lumen-accent")).toBe("#0F766E");
		expect(document.documentElement.style.getPropertyValue("--lumen-accent-hover")).toBe("#115E59");
		expect(document.documentElement.style.getPropertyValue("--lumen-accent-soft")).toBe(
			"rgba(15, 118, 110, 0.10)"
		);
	});
});
