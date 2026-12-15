import { describe, it, expect, beforeEach, vi } from "vitest";
import { createPinia, setActivePinia } from "pinia";

const getMessages = vi.fn();
vi.mock("@/api/client", () => ({ api: { chat: { getMessages: (...a) => getMessages(...a), getLiveTurn: async () => null } } }));

import { useChatStore } from "@/stores/chatStore";

const row = (n) => ({ name: `m${n}`, role: "user", content: `message ${n}` });

describe("chatStore history paging", () => {
	beforeEach(() => setActivePinia(createPinia()));

	it("prepends the earlier page, skips repeats, and stops at the start", async () => {
		getMessages.mockResolvedValueOnce({ messages: [row(3), row(4)], has_more: true });
		const store = useChatStore();
		await store.loadMessages("s1");
		expect(store.hasOlderMessages).toBe(true);

		getMessages.mockResolvedValueOnce({ messages: [row(1), row(2), row(3)], has_more: false });
		await store.loadOlderMessages();
		expect(getMessages).toHaveBeenLastCalledWith("s1", { offset: 2 });
		expect(store.messages.map((m) => m.name)).toEqual(["m1", "m2", "m3", "m4"]);
		expect(store.hasOlderMessages).toBe(false);
	});
});
