// The Pages gallery the lumen-pages Desk page shows at /app/lumen-pages. Keep this first line a comment:
// lumen_pages.js inlines the file through Frappe's render_include from a line that starts with "//".
//
// It lists what list_pages returns, which is what get_page would open, so the user only sees pages
// that open. Desk is the one place a user without Lumen Chat can find a page shared with them. The
// cards come from lumen_page_card.js; this file lays them out with search and filters. Tested by
// chat/frontend/src/widget/desk/lumenPageIndex.spec.js.

// Each filter chip: its label and which pages it keeps.
const LUMEN_PAGE_INDEX_FILTERS = [
	["all", "All", () => true],
	["mine", "Mine", (page) => page.visibility !== "Shared"],
	["shared", "Shared", (page) => page.visibility === "Shared" && !page.draft],
	["drafts", "Drafts", (page) => page.draft],
];

// eslint-disable-next-line no-unused-vars
function lumen_page_index({ pages, href, updated, kit_css, can_chat, actions = {} } = {}) {
	const root = lumen_page_index_el("div", "lumen-page-index", "display:flex;flex-direction:column;gap:16px;padding:16px;");
	const all = lumen_page_index_order(pages || []);
	const card_options = { href, updated, kit_css, can_chat, actions };
	if (!all.length) {
		root.append(
			lumen_page_index_el("p", "text-muted lumen-page-index-empty", "margin:0;", __("No pages have been shared with you yet."))
		);
		if (can_chat && actions.new_page) root.append(lumen_page_index_grid([lumen_page_index_new_tile(actions.new_page)]));
		return root;
	}

	const state = { filter: "all", query: "" };
	const search = lumen_page_index_el("input", "form-control input-sm lumen-page-index-search", "max-width:320px;");
	search.type = "search";
	search.placeholder = __("Search pages…");
	search.setAttribute("aria-label", __("Search pages"));

	const chips = lumen_page_index_el("div", "lumen-page-index-chips", "display:flex;flex-wrap:wrap;gap:6px;");
	const chip_buttons = [];
	for (const [key, label, keeps] of LUMEN_PAGE_INDEX_FILTERS) {
		const count = all.filter(keeps).length;
		if (key === "drafts" && !count) continue;
		const chip = lumen_page_index_el("button", "btn btn-default btn-xs lumen-page-index-chip", "border-radius:999px;", `${__(label)} ${count}`);
		chip.type = "button";
		chip.dataset.filter = key;
		chip._lumen_label = __(label);
		chip._lumen_keeps = keeps;
		chip.addEventListener("click", () => {
			state.filter = key;
			apply();
		});
		chip_buttons.push(chip);
		chips.append(chip);
	}

	const cards = all.map((page) => {
		const card = lumen_page_card(page, card_options);
		card.dataset.search = lumen_page_index_search_text(page);
		card._lumen_page = page;
		return card;
	});
	const tiles = can_chat && actions.new_page ? [lumen_page_index_new_tile(actions.new_page)] : [];
	const grid = lumen_page_index_grid([...cards, ...tiles]);
	const nomatch = lumen_page_index_el("p", "text-muted lumen-page-index-nomatch", "margin:0;");
	nomatch.hidden = true;

	function apply() {
		const keeps = LUMEN_PAGE_INDEX_FILTERS.find(([key]) => key === state.filter)[2];
		const query = state.query.trim().toLowerCase();
		let shown = 0;
		for (const card of cards) {
			card.hidden = !(keeps(card._lumen_page) && (!query || card.dataset.search.includes(query)));
			if (!card.hidden) shown++;
		}
		// Each chip counts the pages it would show for the current search, so the numbers match
		// the cards on screen.
		const matching = all.filter((page) => !query || lumen_page_index_search_text(page).includes(query));
		for (const chip of chip_buttons) {
			chip.classList.toggle("active", chip.dataset.filter === state.filter);
			chip.textContent = `${chip._lumen_label} ${matching.filter(chip._lumen_keeps).length}`;
		}
		nomatch.hidden = shown > 0;
		nomatch.textContent = query ? __("No pages match “{0}”", [state.query.trim()]) : __("No pages here yet.");
	}
	search.addEventListener("input", () => {
		state.query = search.value;
		apply();
	});

	root.append(search, chips, grid, nomatch);
	lumen_page_index_scale_previews(grid);
	apply();
	return root;
}

function lumen_page_index_search_text(page) {
	return `${page.title || page.name} ${page.description || ""}`.toLowerCase();
}

// The user's own pages first, then shared ones, each in the order list_pages gave.
function lumen_page_index_order(pages) {
	return [...pages.filter((page) => page.visibility !== "Shared"), ...pages.filter((page) => page.visibility === "Shared")];
}

function lumen_page_index_grid(items) {
	const grid = lumen_page_index_el(
		"ul",
		"lumen-page-index-list",
		"display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px;margin:0;padding:0;list-style:none;"
	);
	grid.append(...items);
	return grid;
}

function lumen_page_index_new_tile(new_page) {
	const tile = lumen_page_index_el(
		"li",
		"lumen-page-index-new",
		"display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;min-height:180px;cursor:pointer;" +
			"border:1px dashed var(--border-color);border-radius:var(--border-radius-lg);color:var(--text-color);"
	);
	tile.setAttribute("role", "button");
	tile.tabIndex = 0;
	tile.append(
		lumen_page_index_el("span", "lumen-page-index-new-label", "font-weight:600;", __("+ New page")),
		lumen_page_index_el("span", "text-muted small", "", __("Describe it to Lumen"))
	);
	tile.addEventListener("click", () => new_page());
	tile.addEventListener("keydown", (event) => {
		if (event.key === "Enter" || event.key === " ") {
			event.preventDefault();
			new_page();
		}
	});
	return tile;
}

// A preview lays the page out LUMEN_PAGE_PREVIEW_WIDTH wide and is scaled to its card's width.
function lumen_page_index_scale_previews(grid) {
	if (typeof ResizeObserver === "undefined") return;
	new ResizeObserver(() => {
		const box = grid.querySelector(".lumen-page-index-preview");
		if (box && box.clientWidth) grid.style.setProperty("--lumen-preview-scale", String(box.clientWidth / LUMEN_PAGE_PREVIEW_WIDTH));
	}).observe(grid);
}
