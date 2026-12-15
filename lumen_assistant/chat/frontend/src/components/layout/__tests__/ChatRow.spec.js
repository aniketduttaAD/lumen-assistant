import { describe, it, expect, beforeAll } from "vitest";
import { mount } from "@vue/test-utils";
import ChatRow from "@/components/layout/ChatRow.vue";

beforeAll(() => {
	window.__ = (s) => s;
});

const session = { session_id: "a", title: "Overdue invoices", preview: "Overdue invoices", project: "p1" };
const projects = [
	{ name: "p1", title: "Q3 Close" },
	{ name: "p2", title: "Onboarding" },
];
const mountRow = () =>
	mount(ChatRow, { props: { session, active: false, projects }, global: { mocks: { __: (s) => s } } });

describe("ChatRow", () => {
	it("emits select on click", async () => {
		const w = mountRow();
		await w.find("[data-test=chat-row]").trigger("click");
		expect(w.emitted("select")).toBeTruthy();
	});

	it("offers no row menu", () => {
		expect(mountRow().find("button").exists()).toBe(false);
	});

	it("shows a dot titled with the project name for a project chat", () => {
		const w = mount(ChatRow, {
			props: { session: { ...session, project_title: "Q3 Close" }, projects },
			global: { mocks: { __: (s) => s } },
		});
		const dot = w.find('[data-test="project-dot"]');
		expect(dot.exists()).toBe(true);
		expect(dot.attributes("title")).toBe("Q3 Close");
		expect(dot.attributes("aria-label")).toBe("Q3 Close");
		// aria-label on a bare span is not exposed; role="img" makes the name announced.
		expect(dot.attributes("role")).toBe("img");
	});

	it("shows no dot for a chat outside a project", () => {
		const w = mount(ChatRow, {
			props: { session: { ...session, project: null, project_title: null }, projects },
			global: { mocks: { __: (s) => s } },
		});
		expect(w.find('[data-test="project-dot"]').exists()).toBe(false);
	});

	it("showProject=false hides the dot", () => {
		const w = mount(ChatRow, {
			props: { session: { ...session, project_title: "Q3 Close" }, projects, showProject: false },
			global: { mocks: { __: (s) => s } },
		});
		expect(w.find('[data-test="project-dot"]').exists()).toBe(false);
	});

	it("keeps the time out of the visible row and puts it in the title tooltip", () => {
		const w = mount(ChatRow, {
			props: { session: { ...session, last_activity: "2026-06-15 09:00:00" }, projects },
			global: { mocks: { __: (s) => s } },
		});
		expect(w.find(".conversation-time").exists()).toBe(false);
		expect(w.find('[data-test="chat-row"]').attributes("title")).toMatch(/^Overdue invoices · .+/);
	});

	it("showTime renders the time under the title", () => {
		const w = mount(ChatRow, {
			props: { session: { ...session, last_activity: "2026-06-15 09:00:00" }, projects, showTime: true },
			global: { mocks: { __: (s) => s } },
		});
		expect(w.find(".conversation-time").exists()).toBe(true);
	});
});
