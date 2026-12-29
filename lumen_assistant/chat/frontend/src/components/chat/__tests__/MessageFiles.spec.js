import { describe, it, expect } from "vitest";
import { mount } from "@vue/test-utils";
import MessageFiles from "../MessageFiles.vue";

describe("MessageFiles", () => {
	it("renders an image preview button and a document open link", () => {
		const wrapper = mount(MessageFiles, {
			props: {
				files: [
					{ name: "chart.png", url: "/private/files/chart.png" },
					{ name: "invoice.pdf", url: "/private/files/invoice.pdf" },
				],
			},
		});

		expect(wrapper.find(".message-image").exists()).toBe(true);
		expect(wrapper.find(".message-file").attributes("href")).toBe("/private/files/invoice.pdf");
		expect(wrapper.text()).toContain("PDF");
		expect(wrapper.text()).toContain("Open file");
	});

	it("opens the image lightbox from the preview button", async () => {
		const wrapper = mount(MessageFiles, {
			props: { files: [{ name: "chart.png", url: "/private/files/chart.png" }] },
			attachTo: document.body,
		});

		await wrapper.find(".message-image").trigger("click");
		expect(document.body.textContent).toContain("chart.png");
		expect(document.body.querySelector(".file-lightbox")).toBeTruthy();
		wrapper.unmount();
	});
});
