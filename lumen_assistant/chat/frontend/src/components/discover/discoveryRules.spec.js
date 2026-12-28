import { describe, expect, it } from "vitest";
import {
	availablePowers,
	emptyState,
	parseState,
	powerColor,
	progressOf,
	ringSegments,
	safeRoute,
} from "./discoveryRules";

describe("parseState", () => {
	it("keeps only known keys and ids; old tip fields are dropped", () => {
		const state = parseState({
			seen: ["pages", 3, "", "pages"],
			used: ["x".repeat(141), "ask"],
			coach_done: "yes",
			tip_hidden_on: "2026-11-12",
			first_day: "2026-11-01",
			extra: "dropped",
		});
		expect(state).toEqual({
			...emptyState(),
			seen: ["pages"],
			used: ["ask"],
		});
	});

	it("reads anything that is not an object as empty", () => {
		expect(parseState(null)).toEqual(emptyState());
		expect(parseState("{}")).toEqual(emptyState());
	});
});

describe("availablePowers and progressOf", () => {
	const caps = {
		discovery: {
			progress_enabled: true,
			powers: [
				{ id: "setup", label: "Set up Lumen" },
				{ id: "ask", label: "Ask your data" },
				{ id: "templates", label: "Prompt templates", try_route: "/chat" },
				{ id: "knowledge", label: "Knowledge" },
				{ id: "agents", label: "Agents" },
				{ id: "mystery", label: "Unknown to the site" },
				{ id: "ask", label: "Duplicate" },
			],
		},
	};

	it("keeps Lumen Chat's order, drops unknown ids (including the retired Knowledge and Agents) and duplicates", () => {
		const powers = availablePowers(caps);
		expect(powers.map((p) => p.id)).toEqual(["setup", "ask", "templates"]);
		expect(powers[2].tryRoute).toBe("/chat");
	});

	it("nothing when Lumen Chat sends no discovery block or switches progress off", () => {
		expect(availablePowers({})).toEqual([]);
		expect(availablePowers({ discovery: { ...caps.discovery, progress_enabled: false } })).toEqual([]);
	});

	it("starts at 1 (setup counts) and names the next power to try", () => {
		const powers = availablePowers(caps);
		expect(progressOf(powers, [])).toMatchObject({ done: 1, total: 3, next: { id: "ask" } });
		expect(progressOf(powers, ["ask"])).toMatchObject({ done: 2, next: { id: "templates" } });
	});
});

describe("safeRoute", () => {
	it("allows only routes inside Lumen Chat", () => {
		expect(safeRoute("/pages")).toBe("/pages");
		for (const bad of ["//evil", "/\\evil", "https://x", "/a b", null]) expect(safeRoute(bad)).toBeNull();
	});
});

describe("powerColor and ringSegments", () => {
	const powers = ["setup", "ask", "templates", "pages", "p5", "p6", "p7"].map((id) => ({ id }));

	it("gives each power its own colour, going round after six", () => {
		expect(powers.map((_, i) => powerColor(i))).toEqual([
			"var(--lumen-power-1)",
			"var(--lumen-power-2)",
			"var(--lumen-power-3)",
			"var(--lumen-power-4)",
			"var(--lumen-power-5)",
			"var(--lumen-power-6)",
			"var(--lumen-power-1)",
		]);
	});

	it("splits the ring into one arc per power, in order, with a gap between arcs", () => {
		const segs = ringSegments(powers.slice(0, 4), ["pages"], { circ: 120, gap: 4 });
		expect(segs.map((s) => [s.id, s.done])).toEqual([
			["setup", true],
			["ask", false],
			["templates", false],
			["pages", true],
		]);
		expect(segs[0]).toMatchObject({ dasharray: "26 94", dashoffset: -2, color: "var(--lumen-power-1)" });
		expect(segs[3]).toMatchObject({ dashoffset: -92, color: "var(--lumen-power-4)" });
	});

	it("draws nothing for an empty list", () => {
		expect(ringSegments([], [], { circ: 120, gap: 4 })).toEqual([]);
	});
});
