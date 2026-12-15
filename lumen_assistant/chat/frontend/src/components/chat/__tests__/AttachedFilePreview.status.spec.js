import { mount, flushPromises } from "@vue/test-utils";
import { describe, it, expect, vi } from "vitest";

const status = vi.fn();
const retry = vi.fn().mockResolvedValue({ status: "reading" });
vi.mock("@/api/client", () => ({
	api: { chat: { attachmentStatus: (...a) => status(...a), retryAttachment: (...a) => retry(...a) } },
}));

import AttachedFilePreview from "../AttachedFilePreview.vue";
import { followAttachment } from "@/composables/attachmentStatus";

const chip = (file) => mount(AttachedFilePreview, { props: { files: [file] } });

describe("attachment chip status", () => {
	it("says a file is ready and how many pages it has", async () => {
		const file = new File(["x"], "order.pdf");
		const wrapper = chip(file);
		status.mockResolvedValue({ status: "ready", pages: 3 });
		await followAttachment(file, "/private/files/order.pdf");
		await flushPromises();
		expect(wrapper.find('[data-test="file-status"]').text()).toBe("Ready, 3 pages");
	});

	it("offers Retry when the file could not be read", async () => {
		const file = new File(["x"], "broken.pdf");
		const wrapper = chip(file);
		status.mockResolvedValueOnce({ status: "failed" }).mockResolvedValue({ status: "ready", pages: 1 });
		await followAttachment(file, "/private/files/broken.pdf");
		await flushPromises();
		await wrapper.find(".file-retry").trigger("click");
		await flushPromises();
		expect(retry).toHaveBeenCalledWith("/private/files/broken.pdf");
		expect(wrapper.find('[data-test="file-status"]').text()).toBe("Ready");
	});
});
