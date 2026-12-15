import { mount } from "@vue/test-utils";
import { describe, it, expect, vi } from "vitest";

const continueInNewChat = vi.fn();
vi.mock("@/api/client", () => ({ api: { chat: { continueInNewChat: (id) => continueInNewChat(id) } } }));

import TurnCreditNotices from "../TurnCreditNotices.vue";
import ChangesBlock from "../ChangesBlock.vue";
import { carryChatOver } from "@/composables/carryChatOver";
import { createPinia, setActivePinia } from "pinia";

describe("an expensive chat", () => {
	it("offers a new chat that carries the summary", async () => {
		const wrapper = mount(TurnCreditNotices, {
			props: { message: { chatCostWarning: true }, isLatest: true },
		});
		await wrapper.find("button").trigger("click");
		expect(wrapper.emitted("new-chat-with-summary")).toBeTruthy();
	});

	it("opens the chat the server made", async () => {
		continueInNewChat.mockResolvedValue({ success: true, session_id: "new-1" });
		const open = vi.fn();
		await carryChatOver("old-1", open);
		expect(continueInNewChat).toHaveBeenCalledWith("old-1");
		expect(open).toHaveBeenCalledWith("new-1");
	});

	it("offers Undo on an update whose earlier values were kept", () => {
		setActivePinia(createPinia());
		const changes = [{ doctype: "ToDo", name: "T-1", action: "update", undo: "restore" }];
		const wrapper = mount(ChangesBlock, { props: { block: { changes }, messageId: "m" } });
		expect(wrapper.find(".cb-undo").exists()).toBe(true);
	});
});
