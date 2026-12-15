import { afterEach, describe, expect, it, vi } from "vitest";
import { createRouterShim } from "./routerShim.js";

describe("router shim", () => {
	afterEach(() => vi.restoreAllMocks());

	// Shared components push routes from the Desk widget, where there is no Lumen Chat router.
	it("opens the page in Lumen Chat instead of navigating", async () => {
		const open = vi.spyOn(window, "open").mockReturnValue(null);
		const router = createRouterShim();
		await router.push({ path: "/pages", query: { view: "me" } });
		expect(open).toHaveBeenCalledWith("/copilot/pages?view=me", "_blank", "noopener");
		expect(router.currentRoute.value.fullPath).toBe("/");
	});
});
