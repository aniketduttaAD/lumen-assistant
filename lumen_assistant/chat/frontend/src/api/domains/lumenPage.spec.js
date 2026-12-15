import { beforeEach, describe, expect, it, vi } from "vitest";

const getCall = vi.fn();
vi.mock("../_core", () => ({ getCall: (...args) => getCall(...args) }));

import { lumenPage } from "./lumenPage";

describe("lumenPage", () => {
	beforeEach(() => getCall.mockReset().mockResolvedValue({}));

	it("reads a page by its record name over GET", async () => {
		await lumenPage.getPage("sales-a1b2c3");
		expect(getCall).toHaveBeenCalledWith("lumen_assistant.api.lumen_page.get_page", { slug: "sales-a1b2c3" });
	});

	it("lists every page the user can open over GET", async () => {
		await lumenPage.listPages();
		expect(getCall).toHaveBeenCalledWith("lumen_assistant.api.lumen_page.list_pages");
	});

	it("no longer lists pages with a raw get_list", () => {
		expect(lumenPage.listMine).toBeUndefined();
	});
});
