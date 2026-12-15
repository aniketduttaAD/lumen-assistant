import { describe, it, expect, beforeEach, afterEach } from "vitest";
import * as LumenWidgetSession from "./session.js";

const generate = () => "lumen_fresh_1";
const OWNER = "user@x.test";
const OTHER = "administrator@x.test";
const entry = (id, user = OWNER) => ({ id, user });

describe("LumenWidgetSession.resolve", () => {
	it("adopts the persisted session when no other tab holds it", async () => {
		const result = await LumenWidgetSession.resolve({
			stored: null,
			persisted: entry("lumen_persisted_1"),
			owner: OWNER,
			isClaimed: async () => false,
			generate,
		});
		expect(result.session_id).toBe("lumen_persisted_1");
		expect(result.restored).toBe(true);
		expect(result.consumed_handoff).toBe(false);
	});

	it("mints a fresh session when another live tab holds the persisted id", async () => {
		const result = await LumenWidgetSession.resolve({
			stored: null,
			persisted: entry("lumen_persisted_1"),
			owner: OWNER,
			isClaimed: async () => true,
			generate,
		});
		expect(result.session_id).toBe("lumen_fresh_1");
		expect(result.restored).toBe(false);
	});

	it("mints a fresh session when a cloned SPA hand-off token is already held", async () => {
		const result = await LumenWidgetSession.resolve({
			stored: entry("lumen_handoff_1"),
			persisted: null,
			owner: OWNER,
			isClaimed: async () => true,
			generate,
		});
		expect(result.session_id).toBe("lumen_fresh_1");
		expect(result.restored).toBe(false);
		expect(result.consumed_handoff).toBe(true);
	});

	it("prefers the hand-off token over the persisted session", async () => {
		const result = await LumenWidgetSession.resolve({
			stored: entry("lumen_handoff_1"),
			persisted: entry("lumen_persisted_1"),
			owner: OWNER,
			isClaimed: async () => false,
			generate,
		});
		expect(result.session_id).toBe("lumen_handoff_1");
		expect(result.consumed_handoff).toBe(true);
	});

	it("mints a fresh session when nothing is stored, without probing", async () => {
		let probed = false;
		const result = await LumenWidgetSession.resolve({
			stored: null,
			persisted: null,
			owner: OWNER,
			isClaimed: async () => {
				probed = true;
				return false;
			},
			generate,
		});
		expect(result.session_id).toBe("lumen_fresh_1");
		expect(result.restored).toBe(false);
		expect(probed).toBe(false);
	});

	it("adopts rather than discards when the claim probe throws", async () => {
		const result = await LumenWidgetSession.resolve({
			stored: null,
			persisted: entry("lumen_persisted_1"),
			owner: OWNER,
			isClaimed: async () => {
				throw new Error("BroadcastChannel unavailable");
			},
			generate,
		});
		expect(result.session_id).toBe("lumen_persisted_1");
		expect(result.restored).toBe(true);
	});
});

/**
 * sessionStorage survives a logout and is cloned into duplicated tabs, and a
 * session id names no user of its own — so without an owner the next person to
 * log in continues the last person's conversation. One widget session id
 * really did accumulate eight turns under one user and two under another.
 */
describe("LumenWidgetSession.resolve — owner binding", () => {
	it("refuses a persisted session minted by a different user", async () => {
		const result = await LumenWidgetSession.resolve({
			stored: null,
			persisted: entry("lumen_persisted_1", OTHER),
			owner: OWNER,
			isClaimed: async () => false,
			generate,
		});
		expect(result.session_id).toBe("lumen_fresh_1");
		expect(result.restored).toBe(false);
	});

	it("refuses a SPA hand-off minted by a different user", async () => {
		const result = await LumenWidgetSession.resolve({
			stored: entry("lumen_handoff_1", OTHER),
			persisted: null,
			owner: OWNER,
			isClaimed: async () => false,
			generate,
		});
		expect(result.session_id).toBe("lumen_fresh_1");
		expect(result.restored).toBe(false);
	});

	it("still consumes a refused hand-off so it cannot be retried", async () => {
		const result = await LumenWidgetSession.resolve({
			stored: entry("lumen_handoff_1", OTHER),
			persisted: null,
			owner: OWNER,
			isClaimed: async () => false,
			generate,
		});
		expect(result.consumed_handoff).toBe(true);
	});

	it("falls back to an owned persisted session when the hand-off is refused", async () => {
		const result = await LumenWidgetSession.resolve({
			stored: entry("lumen_handoff_1", OTHER),
			persisted: entry("lumen_persisted_1", OWNER),
			owner: OWNER,
			isClaimed: async () => false,
			generate,
		});
		expect(result.session_id).toBe("lumen_persisted_1");
		expect(result.restored).toBe(true);
	});

	it("refuses a candidate stored without a recorded owner", async () => {
		// Values written before ownership was recorded could belong to anyone.
		// sessionStorage clears on tab close, so dropping them costs one reload.
		const result = await LumenWidgetSession.resolve({
			stored: null,
			persisted: entry("lumen_legacy_1", null),
			owner: OWNER,
			isClaimed: async () => false,
			generate,
		});
		expect(result.session_id).toBe("lumen_fresh_1");
		expect(result.restored).toBe(false);
	});

	it("refuses everything when the current user is unknown", async () => {
		const result = await LumenWidgetSession.resolve({
			stored: null,
			persisted: entry("lumen_persisted_1", OWNER),
			owner: null,
			isClaimed: async () => false,
			generate,
		});
		expect(result.session_id).toBe("lumen_fresh_1");
		expect(result.restored).toBe(false);
	});
});

describe("LumenWidgetSession.encode / decode", () => {
	it("round-trips an id with its owner", () => {
		const raw = LumenWidgetSession.encode("sess-a", OWNER);
		expect(LumenWidgetSession.decode(raw)).toEqual({ id: "sess-a", user: OWNER });
	});

	it("decodes a legacy bare-id value as not adoptable", () => {
		expect(LumenWidgetSession.decode("lumen_1788368514319_1mp6h9vfs")).toBeNull();
	});

	it("decodes an absent value as nothing", () => {
		expect(LumenWidgetSession.decode(null)).toBeNull();
		expect(LumenWidgetSession.decode("")).toBeNull();
	});

	it("decodes a JSON value with no id as nothing", () => {
		expect(LumenWidgetSession.decode('{"user":"user@x.test"}')).toBeNull();
	});

	it("writes a shape the SPA hand-off helper reads back", () => {
		// sessionHandoff.js in the SPA parses this exact envelope.
		expect(JSON.parse(LumenWidgetSession.encode("sess-a", OWNER))).toEqual({
			id: "sess-a",
			user: OWNER,
		});
	});
});

describe("resolveWidgetSession", () => {
	beforeEach(() => {
		sessionStorage.clear();
		globalThis.frappe = { session: { user: OWNER } };
	});

	it("consumes the Lumen Chat hand-off once and persists what it adopted", async () => {
		sessionStorage.setItem("lumen_widget_session", LumenWidgetSession.encode("lumen_from_spa", OWNER));
		const out = await LumenWidgetSession.resolveWidgetSession({ isClaimed: async () => false });
		expect(out).toEqual({ session_id: "lumen_from_spa", restored: true });
		expect(sessionStorage.getItem("lumen_widget_session")).toBeNull();
		expect(LumenWidgetSession.decode(sessionStorage.getItem("lumen_widget_persistent_session")).id).toBe("lumen_from_spa");
	});

	it("starts fresh when another live tab holds the persisted session", async () => {
		sessionStorage.setItem("lumen_widget_persistent_session", LumenWidgetSession.encode("lumen_held", OWNER));
		const out = await LumenWidgetSession.resolveWidgetSession({ isClaimed: async () => true });
		expect(out.restored).toBe(false);
		expect(out.session_id).toMatch(/^lumen_\d+_[0-9a-f]{18}$/);
	});
});

describe("claim protocol", () => {
	let stops = [];
	const respond = (getter) => {
		const stop = LumenWidgetSession.startClaimResponder(getter);
		stops.push(stop);
		return stop;
	};

	afterEach(() => {
		stops.forEach((stop) => stop());
		stops = [];
	});

	it("reports a session another live tab holds", async () => {
		respond(() => "s1");
		expect(await LumenWidgetSession.makeClaimProbe(50)("s1")).toBe(true);
	});

	it("does not report a session the responder does not hold", async () => {
		respond(() => "s1");
		expect(await LumenWidgetSession.makeClaimProbe(50)("s2")).toBe(false);
	});

	it("stops answering once the responder is stopped", async () => {
		const stop = respond(() => "s1");
		stop();
		expect(await LumenWidgetSession.makeClaimProbe(50)("s1")).toBe(false);
	});

	it("does not answer while the tab holds no session", async () => {
		respond(() => null);
		expect(await LumenWidgetSession.makeClaimProbe(50)("s1")).toBe(false);
	});

	it("reads the held session at message time", async () => {
		let held = "s1";
		respond(() => held);
		held = "s3";
		expect(await LumenWidgetSession.makeClaimProbe(50)("s3")).toBe(true);
		expect(await LumenWidgetSession.makeClaimProbe(50)("s1")).toBe(false);
	});
});
