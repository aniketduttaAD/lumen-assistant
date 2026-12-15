import { defineConfig } from "vite";
import { resolve } from "path";

// lumen.chart and lumen.report for the lumen-pages Desk page and a personal page's frame:
// utils/pageLumenBundle.js as one classic script that sets window.lumen_page_charts. The chat panel
// imports the same modules, so every host draws the same chart and reads a report the same way.
export default defineConfig({
	// public/ holds the SPA's PWA files; they do not belong next to Desk's scripts.
	publicDir: false,
	// Library mode leaves ECharts' process.env.NODE_ENV checks in, and a browser has no process.
	define: { "process.env.NODE_ENV": JSON.stringify("production") },
	resolve: {
		alias: [{ find: /^@\//, replacement: resolve(import.meta.dirname, "src") + "/" }],
	},
	build: {
		outDir: resolve(import.meta.dirname, "../../public/js"),
		// public/js also holds Lumen's hand-written Desk scripts.
		emptyOutDir: false,
		sourcemap: false,
		target: "es2019",
		lib: {
			entry: resolve(import.meta.dirname, "src/utils/pageLumenBundle.js"),
			name: "lumen_page_charts",
			formats: ["iife"],
			fileName: () => "lumen_page_charts.js",
		},
	},
});
