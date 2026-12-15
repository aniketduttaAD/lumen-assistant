import { describe, it, expect, beforeAll } from "vitest";
import { mount } from "@vue/test-utils";
import ProjectContext from "@/components/projects/ProjectContext.vue";

beforeAll(() => {
	window.__ = (s) => s;
});

const stubs = {
	ProjectInstructions: { template: "<div data-test='instructions' />" },
	ProjectMemory: { template: "<div data-test='project-memory' />" },
};

const mountCtx = (props) =>
	mount(ProjectContext, {
		props: { projectId: "p1", instructions: "", saveInstructions: async () => {}, ...props },
		global: { stubs },
	});

const order = (w) => w.findAll("[data-test]").map((n) => n.attributes("data-test"));

describe("ProjectContext", () => {
	it("shows Memory after Instructions", () => {
		const w = mountCtx({ memoryEnabled: true });
		expect(order(w)).toEqual(["instructions", "project-memory"]);
	});

	it("hides Memory when its gate is off", () => {
		const w = mountCtx({ memoryEnabled: false });
		expect(order(w)).toEqual(["instructions"]);
	});
});
