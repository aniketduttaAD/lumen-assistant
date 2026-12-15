import { createRouter, createWebHistory } from "vue-router";

const routes = [
	{
		path: "/",
		redirect: "/chat",
	},
	{
		path: "/chat",
		name: "chat",
		component: () => import("@/views/ChatView.vue"),
	},
	{
		path: "/chat/:sessionId",
		name: "chat-session",
		component: () => import("@/views/ChatView.vue"),
		props: true,
	},
	{
		path: "/chat/project/:projectId",
		name: "chat-project",
		component: () => import("@/views/ChatView.vue"),
		props: true,
	},
	{
		path: "/pages",
		name: "pages",
		component: () => import("@/views/PagesView.vue"),
	},
	{
		path: "/pages/:name",
		name: "page",
		component: () => import("@/views/PagesView.vue"),
		props: true,
	},
	{
		path: "/:pathMatch(.*)*",
		redirect: "/chat",
	},
];

const router = createRouter({
	history: createWebHistory("/copilot/"),
	routes,
});

export default router;
