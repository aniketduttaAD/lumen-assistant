<template>
	<nav class="nav-rail" :aria-label="__('Main')">
		<RailBot />

		<div class="rail-group">
			<router-link v-slot="{ href, navigate }" to="/chat" custom>
				<a
					:href="href"
					class="rail-item"
					:class="{ active: isChatRoute }"
					data-test="rail-chat"
					:aria-label="__('Chat')"
					:title="__('Chat')"
					@click="onChatClick($event, navigate)"
				>
					<svg class="rail-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
						<path
							stroke-linecap="round"
							stroke-linejoin="round"
							stroke-width="2"
							d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"
						/>
					</svg>
				</a>
			</router-link>

			<router-link
				v-if="pagesStore.hasPages"
				to="/pages"
				class="rail-item"
				:class="{ active: route.path.startsWith('/pages') }"
				data-test="rail-pages"
				:aria-label="__('Pages')"
				:title="__('Pages')"
			>
				<svg class="rail-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
					<rect x="3" y="3" width="7" height="7" rx="1.5" stroke-width="2" />
					<rect x="14" y="3" width="7" height="7" rx="1.5" stroke-width="2" />
					<rect x="3" y="14" width="7" height="7" rx="1.5" stroke-width="2" />
					<rect x="14" y="14" width="7" height="7" rx="1.5" stroke-width="2" />
				</svg>
			</router-link>
		</div>

		<div class="rail-group rail-bottom">
			<button
				v-if="isAdmin"
				type="button"
				class="rail-item"
				data-test="rail-token-settings"
				:aria-label="__('Token Optimization Settings')"
				:title="__('Token Optimization Settings')"
				@click="tokenSettingsOpen = true"
			>
				<svg class="rail-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
					<path
						stroke-linecap="round"
						stroke-linejoin="round"
						stroke-width="2"
						d="M12 6V4m0 2a2 2 0 100 4m0-4a2 2 0 110 4m-6 8a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4m6 6v10m6-2a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4"
					/>
				</svg>
			</button>
			<button
				type="button"
				class="rail-item"
				data-test="rail-desk"
				:aria-label="__('Back to Desk')"
				:title="__('Back to Desk')"
				@click="$emit('return-to-desk')"
			>
				<svg class="rail-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
					<path
						stroke-linecap="round"
						stroke-linejoin="round"
						stroke-width="2"
						d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"
					/>
				</svg>
			</button>
		</div>
		<TokenOptimizationModal :open="tokenSettingsOpen" @close="tokenSettingsOpen = false" />
	</nav>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { storeToRefs } from "pinia";
import { useRoute } from "vue-router";
import { usePagesStore } from "@/stores/pagesStore";
import { useUserStore } from "@/stores/userStore";
import { __ } from "@/utils/i18n";
import RailBot from "@/components/discover/RailBot.vue";
import TokenOptimizationModal from "@/components/layout/TokenOptimizationModal.vue";

const props = defineProps({
	panelCollapsed: { type: Boolean, default: false },
});

const emit = defineEmits(["return-to-desk", "toggle-sidebar"]);

const route = useRoute();
const userStore = useUserStore();
const { isAdmin } = storeToRefs(userStore);
const tokenSettingsOpen = ref(false);
const pagesStore = usePagesStore();

onMounted(() => pagesStore.ensureLoaded());

const isChatRoute = computed(() => route.path.startsWith("/chat") || route.path === "/");

// On a chat route with the panel collapsed, Chat only reopens the panel: navigating to
// /chat would drop the open chat or project page.
function onChatClick(event, navigate) {
	if (props.panelCollapsed && isChatRoute.value) {
		event.preventDefault();
		emit("toggle-sidebar");
		return;
	}
	navigate(event);
}
</script>

<style scoped>
.nav-rail {
	display: flex;
	flex-direction: column;
	align-items: center;
	gap: 0.75rem;
	width: var(--lumen-rail-width, 52px);
	flex-shrink: 0;
	padding: 0.75rem 0;
	background-color: var(--lumen-surface);
	border-right: 1px solid var(--lumen-border);
	height: 100%;
	box-sizing: border-box;
}

.rail-group {
	display: flex;
	flex-direction: column;
	align-items: center;
	gap: 0.25rem;
}

.rail-bottom {
	margin-top: auto;
	gap: 0.5rem;
}

.rail-item {
	position: relative;
	display: flex;
	align-items: center;
	justify-content: center;
	width: 2.25rem;
	height: 2.25rem;
	border-radius: 0.5rem;
	color: var(--lumen-text-muted);
	background: none;
	border: none;
	cursor: pointer;
	text-decoration: none;
	transition: background-color 0.15s ease, color 0.15s ease;
}

.rail-item:hover {
	background-color: var(--lumen-subtle);
	color: var(--lumen-text);
}

.rail-item.active {
	background-color: var(--lumen-accent-soft);
	color: var(--lumen-accent);
}

.rail-icon {
	width: 1.25rem;
	height: 1.25rem;
}
</style>
