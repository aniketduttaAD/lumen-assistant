import { describe, it, expect, vi } from "vitest";
import { reloadOnStaleChunk } from "./staleChunks";

describe("reloadOnStaleChunk", () => {
	it("reloads once, then leaves the error alone so it cannot loop", () => {
		sessionStorage.clear();
		const reload = vi.fn();
		vi.spyOn(window, "location", "get").mockReturnValue({ reload });
		reloadOnStaleChunk();
		window.dispatchEvent(new Event("vite:preloadError", { cancelable: true }));
		window.dispatchEvent(new Event("vite:preloadError", { cancelable: true }));
		expect(reload).toHaveBeenCalledTimes(1);
	});
});
