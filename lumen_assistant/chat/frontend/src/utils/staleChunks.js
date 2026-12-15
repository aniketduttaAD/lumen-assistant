// A rebuild renames the hashed chunks, so a tab opened before it asks for files that are
// gone. Reload onto the new build, at most once per 10s so a truly missing file cannot loop.
export function reloadOnStaleChunk() {
	window.addEventListener("vite:preloadError", (event) => {
		const last = Number(sessionStorage.getItem("lumen-chunk-reload")) || 0;
		if (Date.now() - last < 10000) return;
		sessionStorage.setItem("lumen-chunk-reload", String(Date.now()));
		event.preventDefault();
		window.location.reload();
	});
}
