import { describe, expect, it } from "vitest";
import { categoryIconName, packIconName, taskIconName, vectorIconHtml } from "../vectorIcons.js";

describe("vectorIcons", () => {
	it("maps categories, packs, and task states to icon names", () => {
		expect(categoryIconName("data-quality")).toBe("search");
		expect(packIconName("healthcare")).toBe("heart-pulse");
		expect(taskIconName("running")).toBe("loader");
		expect(taskIconName("stopped")).toBe("ban");
	});

	it("renders an SVG string for vanilla callers", () => {
		const html = vectorIconHtml("message-circle", { size: 16, motion: "pulse" });
		expect(html).toContain("<svg");
		expect(html).toContain('data-motion="pulse"');
		expect(html).not.toContain("💬");
	});
});
