// Turns a recorded clip (webm/mp4/ogg) into the 16 kHz mono 16-bit WAV that the STT engine reads.
// The browser decodes and resamples, so the server needs no ffmpeg.

const RATE = 16000;

export async function blobToWav16k(blob) {
	const ctx = new AudioContext();
	const decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
	await ctx.close();
	const offline = new OfflineAudioContext(1, Math.ceil(decoded.duration * RATE), RATE);
	const source = offline.createBufferSource();
	source.buffer = decoded;
	source.connect(offline.destination);
	source.start();
	const rendered = await offline.startRendering();
	return new Blob([wavBytes(rendered.getChannelData(0), RATE)], { type: "audio/wav" });
}

export function wavBytes(samples, rate) {
	const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
	const put = (offset, text) => {
		for (let i = 0; i < text.length; i++) view.setUint8(offset + i, text.charCodeAt(i));
	};
	put(0, "RIFF");
	view.setUint32(4, 36 + samples.length * 2, true);
	put(8, "WAVE");
	put(12, "fmt ");
	view.setUint32(16, 16, true); // PCM chunk size
	view.setUint16(20, 1, true); // PCM
	view.setUint16(22, 1, true); // mono
	view.setUint32(24, rate, true);
	view.setUint32(28, rate * 2, true); // byte rate
	view.setUint16(32, 2, true); // block align
	view.setUint16(34, 16, true); // bits per sample
	put(36, "data");
	view.setUint32(40, samples.length * 2, true);
	for (let i = 0, o = 44; i < samples.length; i++, o += 2) {
		const s = Math.max(-1, Math.min(1, samples[i]));
		view.setInt16(o, s < 0 ? s * 0x8000 : s * 0x7fff, true);
	}
	return view.buffer;
}
