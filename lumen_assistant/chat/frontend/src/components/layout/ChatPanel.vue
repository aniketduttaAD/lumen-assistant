<template>
	<section class="chat-panel" :aria-label="__('Chats')">
		<div class="panel-brand">
			<img :src="logoSrc" alt="" class="panel-logo" />
			<span class="panel-brand-name">{{ brandName }}</span>
			<span v-if="brandByline" class="panel-brand-byline">{{ brandByline }}</span>
		</div>

		<ConversationSearch
			class="panel-search"
			:model-value="conversationsStore.searchQuery"
			@update:model-value="conversationsStore.setSearch($event)"
		/>

		<ProjectsSection ref="projectsSectionRef" />

		<div class="panel-scroll">
			<ConversationsList
				:sessions="sessions"
				:archived-sessions="archivedSessions"
				:active-session-id="activeSessionId"
				:loading="loading"
				@select-session="$emit('session-selected', $event)"
				@delete-session="$emit('delete-session', $event)"
				@continue-archived="$emit('continue-archived', $event)"
				@load-archived="$emit('load-archived')"
				@new-chat="$emit('new-chat')"
				@new-project="createProjectFor"
			/>
		</div>

		<button
			v-if="showNewChat"
			type="button"
			class="new-chat-btn"
			data-test="new-chat"
			@click="$emit('new-chat')"
		>
			<svg class="new-chat-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
				<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
			</svg>
			{{ __("New chat") }}
		</button>

		<button type="button" class="panel-home" @click="$emit('return-to-desk')">
			<svg class="panel-home-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
				<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
					d="M3 10.5L12 3l9 7.5V20a1 1 0 01-1 1h-5v-6H9v6H4a1 1 0 01-1-1v-9.5z" />
			</svg>
			{{ __("Back to home") }}
		</button>
	</section>
</template>

<script setup>
import { computed, ref } from "vue";
import ProjectsSection from "./ProjectsSection.vue";
import ConversationSearch from "./ConversationSearch.vue";
import ConversationsList from "./ConversationsList.vue";
import { useConversationsStore } from "@/stores/conversationsStore";
import { __ } from "@/utils/i18n";

defineProps({
	sessions: { type: Array, default: () => [] },
	archivedSessions: { type: Array, default: () => [] },
	activeSessionId: { type: String, default: null },
	loading: { type: Boolean, default: false },
	showNewChat: { type: Boolean, default: false },
});

defineEmits(["session-selected", "new-chat", "delete-session", "continue-archived", "load-archived", "return-to-desk"]);

const conversationsStore = useConversationsStore();
const projectsSectionRef = ref(null);
const branding = () => (typeof window !== "undefined" && window.branding) || {};
const logoSrc = computed(
	() => branding().logo || (typeof window !== "undefined" && window.app_logo) || "/assets/lumen_assistant/images/lumen-animated.svg"
);
const brandName = computed(() => branding().name || "Lumen");
const brandByline = computed(() => branding().byline || "");

function createProjectFor(sessionId) {
	projectsSectionRef.value?.startCreate({ moveSessionId: sessionId });
}
</script>

<style scoped>
.chat-panel {
	display: flex;
	flex-direction: column;
	width: var(--lumen-panel-width, 268px);
	flex-shrink: 0;
	min-height: 0;
	height: 100%;
	background-color: var(--lumen-surface);
	border-right: 1px solid var(--lumen-border);
	padding-top: 0.85rem;
	box-sizing: border-box;
}

.panel-brand {
	display: flex;
	align-items: center;
	gap: 0.55rem;
	margin: 0 0.9rem 0.85rem;
}

.panel-logo {
	width: 28px;
	height: 28px;
	object-fit: contain;
	flex: none;
}

.panel-brand-name {
	font-family: var(--lumen-font-sans);
	font-size: 1.15rem;
	font-weight: 700;
	letter-spacing: -0.02em;
	color: var(--lumen-text);
}

.new-chat-btn {
	display: flex;
	align-items: center;
	justify-content: center;
	gap: 0.5rem;
	margin: 0.65rem 0.85rem 0.35rem;
	flex: none;
	min-height: 2.5rem;
	padding: 0.55rem 0.85rem;
	border: none;
	border-radius: 12px;
	background-color: var(--lumen-accent);
	color: #fff;
	font-size: 0.9rem;
	font-weight: 600;
	cursor: pointer;
	transition: background-color 0.15s ease, filter 0.15s ease;
}

.new-chat-btn:hover {
	background-color: var(--lumen-accent-hover);
}

.new-chat-icon {
	width: 1rem;
	height: 1rem;
}

.panel-search {
	padding-bottom: 0.25rem;
	flex: none;
}

.panel-scroll {
	flex: 1;
	min-height: 0;
	display: flex;
	flex-direction: column;
	overflow: hidden;
}

.panel-home {
	display: flex;
	align-items: center;
	gap: 0.5rem;
	margin-top: auto;
	margin-inline: 0.5rem;
	margin-bottom: 0.65rem;
	padding: 0.65rem 0.75rem;
	border: none;
	border-radius: 10px;
	background: transparent;
	color: var(--lumen-text-secondary);
	font-size: 0.875rem;
	font-weight: 500;
	cursor: pointer;
	text-align: left;
}

.panel-home:hover {
	background: var(--lumen-surface);
	color: var(--lumen-text);
}

.panel-home-icon {
	width: 1.05rem;
	height: 1.05rem;
	flex: none;
}
</style>
