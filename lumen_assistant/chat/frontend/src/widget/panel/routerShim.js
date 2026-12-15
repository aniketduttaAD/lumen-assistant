import { createRouter, createMemoryHistory } from "vue-router";

// Lumen Chat's named routes (src/router/index.js). Importing that module would pull every view into
// the widget bundle, so the names live here; panel.spec.js fails when the two drift apart.
const NAMED_ROUTES = [
	["chat", "/chat"],
	["chat-session", "/chat/:sessionId"],
	["chat-project", "/chat/project/:projectId"],
	["pages", "/pages"],
	["page", "/pages/:name"],
];

const Blank = { render: () => null };

/**
 * Shared components push Lumen Chat routes (billing, workflow builder). In Desk
 * there is no Lumen Chat router, so every navigation opens Lumen Chat instead.
 */
export function createRouterShim() {
	const router = createRouter({
		history: createMemoryHistory(),
		routes: [
			...NAMED_ROUTES.map(([name, path]) => ({ name, path, component: Blank })),
			{ path: "/:rest(.*)*", component: Blank },
		],
	});
	router.beforeEach((to) => {
		if (to.fullPath === "/") return true;
		window.open(`/copilot${to.fullPath}`, "_blank", "noopener");
		return false;
	});
	return router;
}
