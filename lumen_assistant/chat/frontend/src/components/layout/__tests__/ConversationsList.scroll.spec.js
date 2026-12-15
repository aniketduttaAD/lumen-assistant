import { describe, it, expect, beforeAll, beforeEach, vi } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import ConversationsList from "@/components/layout/ConversationsList.vue";
import { useChatStore } from "@/stores/chatStore";

beforeAll(() => {
	window.__ = (s) => s;
});

beforeEach(() => setActivePinia(createPinia()));

describe("ConversationsList paging", () => {
	it("loads one page per Load more click and hides the button on the last page", async () => {
		const chat = useChatStore();
		chat.sessionsHasMore = true;
		let pages = 0;
		chat.loadMoreSessions = vi.fn(async () => {
			pages += 1;
			chat.sessionsHasMore = pages < 2;
		});
		const w = mount(ConversationsList, {
			props: { sessions: [{ session_id: "s0", last_activity: new Date().toISOString() }] },
			global: { stubs: { ChatRow: true, ArchivedConversations: true } },
		});
		await flushPromises();
		expect(chat.loadMoreSessions).not.toHaveBeenCalled();
		await w.find("[data-test=load-more]").trigger("click");
		await w.find("[data-test=load-more]").trigger("click");
		expect(chat.loadMoreSessions).toHaveBeenCalledTimes(2);
		expect(w.find("[data-test=load-more]").exists()).toBe(false);
	});
});
