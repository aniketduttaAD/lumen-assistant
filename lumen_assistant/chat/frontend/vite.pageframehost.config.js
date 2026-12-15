import { defineConfig } from "vite";
import { resolve } from "path";

// The host side of a personal page's frame (src/utils/pageFrameHost.js) for the lumen-pages Desk
// page, which cannot import a module: one classic script that sets window.lumen_page_frame_host.
export default defineConfig({
	publicDir: false,
	define: { "process.env.NODE_ENV": JSON.stringify("production") },
	resolve: {
		alias: [{ find: /^@\//, replacement: resolve(import.meta.dirname, "src") + "/" }],
	},
	build: {
		outDir: resolve(import.meta.dirname, "../../public/js"),
		emptyOutDir: false,
		sourcemap: false,
		target: "es2019",
		lib: {
			entry: resolve(import.meta.dirname, "src/utils/pageFrameHost.js"),
			name: "lumen_page_frame_host",
			formats: ["iife"],
			fileName: () => "lumen_page_frame_host.js",
		},
	},
});
