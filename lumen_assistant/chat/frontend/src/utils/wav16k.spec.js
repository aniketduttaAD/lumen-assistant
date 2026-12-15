import { describe, it, expect } from "vitest";
import { wavBytes } from "./wav16k";

describe("encodeWav", () => {
	it("writes a 16 kHz mono 16-bit PCM header and clamps samples", () => {
		const bytes = new Uint8Array(wavBytes(new Float32Array([0, 1, -1, 2]), 16000));
		const view = new DataView(bytes.buffer);
		const text = (o, n) => String.fromCharCode(...bytes.slice(o, o + n));
		expect(text(0, 4)).toBe("RIFF");
		expect(text(8, 4)).toBe("WAVE");
		expect(view.getUint16(22, true)).toBe(1); // mono
		expect(view.getUint32(24, true)).toBe(16000);
		expect(view.getUint16(34, true)).toBe(16);
		expect(view.getUint32(40, true)).toBe(8);
		expect(view.getInt16(44, true)).toBe(0);
		expect(view.getInt16(46, true)).toBe(32767);
		expect(view.getInt16(48, true)).toBe(-32768);
		expect(view.getInt16(50, true)).toBe(32767);
	});
});
