import { describe, it, expect, beforeAll, vi } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import NavRail from "@/components/layout/NavRail.vue";
import { usePagesStore } from "@/stores/pagesStore";
import { useUserStore } from "@/stores/userStore";
import { useChatStore } from "@/stores/chatStore";
import { useDiscoveryStore } from "@/stores/discoveryStore";
import { useNotificationStore } from "@/stores/notificationStore";
import { useSuggestionStore } from "@/stores/suggestionStore";
import { useToast } from "@/composables/useToast";
import { getCall } from "@/api/_core";
import { noteTemplateUsed, templatesUsed } from "@/composables/usageSignals";

const { baseCall } = vi.hoisted(() => ({ baseCall: vi.fn().mockResolvedValue({}) }));
vi.mock("@/api/domains/lumenPage", () => ({
	lumenPage: { listPages: vi.fn().mockResolvedValue([]), getPage: vi.fn() },
}));
vi.mock("@/api/_core", () => ({ baseCall, getCall: vi.fn().mockResolvedValue({}) }));

beforeAll(() => {
	window.__ = (s, args) => (args ? s.replace(/\{(\d+)\}/g, (_, i) => args[i]) : s);
});

const USER = "jane@example.com";
const POWERS = {
	progress_enabled: true,
	powers: [
		{ id: "setup", label: "Set up Lumen" },
		{ id: "ask", label: "Ask your data" },
		{ id: "templates", label: "Prompt templates" },
		{ id: "pages", label: "Pages" },
	],
};
async function mountRail({ state = {}, switches = {}, discovery = POWERS, notifications = [], sessions = [], pages = [], before = () => {} } = {}) {
	const pinia = createPinia();
	setActivePinia(pinia);
	baseCall.mockReset().mockResolvedValue({});
	Object.assign(useUserStore(), {
		user: USER,
		memoryEnabled: true,
		capabilities: discovery ? { discovery } : {},
		discoveryPrefs: { show_progress: true, ...switches, state },
	});
	Object.assign(usePagesStore(), { pages, loaded: true });
	before();
	useChatStore().hydrateSessions(sessions);
	useNotificationStore().notifications = notifications.map((n) => ({ ...n }));
	const router = createRouter({
		history: createMemoryHistory(),
		routes: ["/chat", "/chat/:sessionId", "/pages", "/settings/home"].map((path) => ({
			path,
			component: { template: "<div />" },
		})),
	});
	router.push("/chat");
	await router.isReady();
	useDiscoveryStore().init();
	const w = mount(NavRail, {
		global: { plugins: [pinia, router], stubs: { LumenMark: true, UserDropdown: true, teleport: true } },
	});
	await flushPromises();
	w.router = router;
	w.pinia = pinia;
	return w;
}

describe("Features not opened yet", () => {
	it("shows no dot on Chat or Pages, and has no Knowledge or Agents item", async () => {
		const w = await mountRail({ pages: [{ name: "x" }] });
		expect(w.find(".rail-dot").exists()).toBe(false);
		expect(w.find('[data-test="rail-knowledge"]').exists()).toBe(false);
		expect(w.find('[data-test="rail-agents"]').exists()).toBe(false);
	});

	it("counts Pages as opened once visited, and remembers it on the user's preferences", async () => {
		vi.useFakeTimers();
		await mountRail();
		const store = useDiscoveryStore();
		expect(store.showDot("pages")).toBe(true);

		// App.vue reports every route; opening Pages clears its dot at once.
		store.markRoute("/pages/sales");
		await flushPromises();
		expect(store.showDot("pages")).toBe(false);
		vi.runOnlyPendingTimers();
		const [method, args] = baseCall.mock.calls.at(-1);
		expect(method).toBe("lumen_assistant.chat.api.save_discovery_state");
		expect(JSON.parse(args.state).seen).toEqual(["pages"]);
		vi.useRealTimers();
	});

	it("shows no dot while the first-login tour is open", async () => {
		await mountRail();
		useDiscoveryStore().setCoachOpen(true);
		await flushPromises();
		expect(useDiscoveryStore().showDot("pages")).toBe(false);
	});
});

describe("NavRail bot", () => {
	it("is a plain home link: the progress ring is not part of this build", async () => {
		const w = await mountRail();

		expect(w.find(".rail-bot").attributes("aria-label")).toBe("Home");
		expect(w.find("[data-test='rail-bot']").exists()).toBe(false);
	});
});

describe("Your Lumen state: an upgrade, two tabs, and a page opened before start", () => {
	const unlockToasts = () => useToast().toasts.value.filter((t) => t.message.startsWith("Unlocked"));
	const saves = () => baseCall.mock.calls.filter(([m]) => m.endsWith("save_discovery_state"));


	it("takes in what another tab saved, so that tab's unlock is not celebrated again here", async () => {
		vi.useFakeTimers();
		try {
			const w = await mountRail();
			const fromServer = { seen: ["templates"], used: ["pages"], celebrated: ["pages"], guides_dismissed: [], coach_done: true };
			baseCall.mockImplementation(async (method) => (method.endsWith("save_discovery_state") ? fromServer : {}));
			const store = useDiscoveryStore(w.pinia);
			store.markSeen("templates");
			vi.runOnlyPendingTimers();
			await flushPromises();
			expect(store.state.used).toContain("pages");
			expect(store.state.celebrated).toContain("pages");
			expect(store.state.coach_done).toBe(true);
		} finally {
			vi.useRealTimers();
		}
	});

	it("keeps a page the user opened before the store started", async () => {
		// App.vue reports the landing route as soon as the router is ready, before access (and init) resolve.
		const w = await mountRail({ state: { seen: ["templates"] }, before: () => useDiscoveryStore().markRoute("/pages") });
		expect(useDiscoveryStore(w.pinia).state.seen).toEqual(expect.arrayContaining(["templates", "pages"]));
		expect(useDiscoveryStore(w.pinia).showDot("pages")).toBe(false);
	});
});
