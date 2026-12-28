// Lumen data-viz palette. Callers: ChartRenderer.vue, pageCharts.js, dataVizPalette.spec.js.
export const LUMEN_VIZ_SEQUENCE = [
	"#4F46E5",
	"#0891B2",
	"#6366F1",
	"#0E7490",
	"#4338CA",
	"#64748B",
	"#0F766E",
	"#DC2626",
];

export const LUMEN_VIZ_SEQUENCE_DARK = [
	"#818CF8",
	"#22D3EE",
	"#A5B4FC",
	"#67E8F9",
	"#6366F1",
	"#94A3B8",
	"#2DD4BF",
	"#F87171",
];

export const LUMEN_VIZ_PEAK = { light: "#4F46E5", dark: "#818CF8" };
export const LUMEN_VIZ_FADE = { light: "#C7D2FE", dark: "#3730A3" };

export function vizSequence(isDark) {
	return isDark ? LUMEN_VIZ_SEQUENCE_DARK : LUMEN_VIZ_SEQUENCE;
}
export function vizColor(index, isDark) {
	const seq = vizSequence(isDark);
	return seq[index % seq.length];
}
export function vizPeak(isDark) {
	return isDark ? LUMEN_VIZ_PEAK.dark : LUMEN_VIZ_PEAK.light;
}
export function vizFade(isDark) {
	return isDark ? LUMEN_VIZ_FADE.dark : LUMEN_VIZ_FADE.light;
}
