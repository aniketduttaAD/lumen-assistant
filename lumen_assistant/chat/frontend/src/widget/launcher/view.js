import css from "./launcher.css?inline";

const MARK = `<img class="lumen-mark" src="/assets/lumen_assistant/images/lumen-animated.svg" alt="" />`;

export function createLauncherView(doc) {
	const host = doc.createElement("div");
	host.id = "lumen-widget-launcher";
	doc.body.appendChild(host);
	const root = host.attachShadow({ mode: "open" });
	root.innerHTML = `<style>${css}</style>
		<div class="lumen-widget">
			<div class="lumen-tooltip"><span class="lumen-tooltip-icon"></span><span class="lumen-tooltip-text"></span></div>
			<button class="lumen-toggle-btn" type="button" aria-label="Open Lumen Chat">${MARK}
				<span class="lumen-approval-badge" aria-hidden="true"></span>
			</button>
		</div>`;
	const widgetEl = root.querySelector(".lumen-widget");
	const button = root.querySelector(".lumen-toggle-btn");
	let dot = null;
	return {
		host,
		root,
		widgetEl,
		button,
		tooltip: root.querySelector(".lumen-tooltip"),
		setOpen: (open) => widgetEl.classList.toggle("lumen-open", !!open),
		setAttention: (on) => widgetEl.classList.toggle("lumen-awaiting-approval", !!on),
		setDot(on) {
			if (on && !dot) {
				dot = doc.createElement("span");
				dot.className = "lumen-spotlight-dot";
				dot.setAttribute("aria-hidden", "true");
				button.appendChild(dot);
			} else if (!on && dot) {
				dot.remove();
				dot = null;
			}
		},
		destroy: () => host.remove(),
	};
}
