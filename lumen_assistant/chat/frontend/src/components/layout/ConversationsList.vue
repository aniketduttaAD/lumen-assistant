<template>
	<div class="conversations-section">
		<div class="conversations-list">
			<!-- Loading State -->
			<div v-if="loading" class="flex items-center justify-center py-8">
				<div
					class="animate-spin w-5 h-5 border-2 border-lumen-accent border-t-transparent rounded-full"
				></div>
			</div>

			<!-- Search results -->
			<template v-else-if="isSearchActive">
				<div v-if="conversations.isSearching" class="empty-hint search-status">
					{{ __("Searching…") }}
				</div>
				<div v-else-if="conversations.searchResults.length === 0" class="empty-conversations">
					<p>{{ __("No chats match") }}</p>
				</div>
				<ChatRow
					v-for="session in conversations.searchResults"
					:key="session.session_id"
					:session="session"
					:active="activeSessionId === session.session_id"
					@select="$emit('select-session', session.session_id)"
				/>
				<button
					v-if="conversations.searchHasMore && !conversations.isSearching"
					type="button"
					class="load-more"
					@click="conversations.loadMoreSearch()"
				>
					{{ __("Load more") }}
				</button>
			</template>

			<!-- Empty State -->
			<div v-else-if="groupedSessions.length === 0" class="empty-conversations">
				<p>{{ __("No conversations yet") }}</p>
				<p class="empty-hint">{{ __("Start a new chat to begin") }}</p>
				<button type="button" class="empty-new-chat" @click="$emit('new-chat')">
					{{ __("New chat") }}
				</button>
			</div>

			<!-- Sessions by Date -->
			<template v-else>
				<template v-for="group in groupedSessions" :key="group.label">
					<div class="date-label">{{ group.label }}</div>
					<ChatRow
						v-for="session in group.sessions"
						:key="session.session_id"
						:session="session"
						:active="activeSessionId === session.session_id"
						@select="$emit('select-session', session.session_id)"
					/>
				</template>
				<button
					v-if="chatStore.sessionsHasMore"
					type="button"
					class="load-more"
					data-test="load-more"
					:disabled="chatStore.isLoadingMoreSessions"
					@click="chatStore.loadMoreSessions()"
				>
					{{ chatStore.isLoadingMoreSessions ? __("Loading…") : __("Load more") }}
				</button>
			</template>

			<ArchivedConversations
				:sessions="archivedSessions"
				@load-archived="$emit('load-archived')"
				@continue-archived="$emit('continue-archived', $event)"
			/>
		</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import ChatRow from "./ChatRow.vue";
import ArchivedConversations from "./ArchivedConversations.vue";
import { __ } from "@/utils/i18n";
import { useChatStore } from "@/stores/chatStore";
import { useConversationsStore } from "@/stores/conversationsStore";

const SEARCH_MIN_LENGTH = 2;

const props = defineProps({
	sessions: {
		type: Array,
		default: () => [],
	},
	activeSessionId: {
		type: String,
		default: null,
	},
	loading: {
		type: Boolean,
		default: false,
	},
	archivedSessions: {
		type: Array,
		default: () => [],
	},
});

defineEmits(["select-session", "continue-archived", "load-archived", "new-chat"]);

const chatStore = useChatStore();
const conversations = useConversationsStore();
const isSearchActive = computed(
	() => conversations.searchQuery.trim().length >= SEARCH_MIN_LENGTH
);

// Group sessions by date
const groupedSessions = computed(() => {
	const groups = {};
	const today = new Date();
	today.setHours(0, 0, 0, 0);
	const yesterday = new Date(today);
	yesterday.setDate(yesterday.getDate() - 1);
	const lastWeek = new Date(today);
	lastWeek.setDate(lastWeek.getDate() - 7);

	props.sessions.forEach((session) => {
		// Use last_activity from backend (fallback to modified for backwards compat)
		const dateStr = session.last_activity || session.modified;
		const date = new Date(dateStr);
		date.setHours(0, 0, 0, 0);

		let label;
		if (isNaN(date.getTime())) {
			label = "Recent";
		} else if (date.getTime() === today.getTime()) {
			label = "Today";
		} else if (date.getTime() === yesterday.getTime()) {
			label = "Yesterday";
		} else if (date >= lastWeek) {
			label = "This Week";
		} else {
			// All history is reachable, so "Oct 1" from two years must not merge into one group.
			const options = { month: "short", day: "numeric" };
			if (date.getFullYear() !== today.getFullYear()) options.year = "numeric";
			label = date.toLocaleDateString("en-US", options);
		}

		if (!groups[label]) {
			groups[label] = [];
		}
		groups[label].push(session);
	});

	return Object.entries(groups).map(([label, sessions]) => ({
		label,
		sessions,
	}));
});
</script>

<style scoped>
.conversations-section {
	flex: 1;
	display: flex;
	flex-direction: column;
	overflow: hidden;
}

.conversations-list {
	flex: 1;
	overflow-y: auto;
	padding: 0.5rem;
}

.date-label {
	font-size: 0.75rem;
	font-weight: 600;
	color: var(--lumen-text-muted);
	padding: 0.5rem 0.5rem 0.25rem;
	text-transform: uppercase;
	letter-spacing: 0.05em;
}

.search-status {
	text-align: center;
	padding: 1rem;
	color: var(--lumen-text-muted);
}

.load-more {
	width: 100%;
	margin: 0.25rem 0;
	padding: 0.4rem;
	font-size: 0.8rem;
	font-weight: 500;
	color: var(--lumen-text-muted);
	background: none;
	border: 1px solid var(--lumen-border);
	border-radius: 0.5rem;
	cursor: pointer;
}

.load-more:hover:not(:disabled) {
	color: var(--lumen-text);
	background-color: var(--lumen-subtle);
}

.empty-conversations {
	text-align: center;
	padding: 2rem 1rem;
	color: var(--lumen-text-muted);
}

.empty-conversations p {
	font-size: 0.875rem;
}

.empty-hint {
	font-size: 0.75rem;
	margin-top: 0.25rem;
	opacity: 0.7;
}

.empty-new-chat {
	margin-top: 0.75rem;
	padding: 0.4rem 0.85rem;
	border: 1px solid var(--lumen-border);
	border-radius: 0.5rem;
	background: var(--lumen-accent);
	color: #fff;
	font-size: 0.8125rem;
	cursor: pointer;
}

/* Scrollbar styling */
.conversations-list::-webkit-scrollbar {
	width: 4px;
}

.conversations-list::-webkit-scrollbar-track {
	background: transparent;
}

.conversations-list::-webkit-scrollbar-thumb {
	background-color: var(--lumen-border);
	border-radius: 4px;
}

.conversations-list::-webkit-scrollbar-thumb:hover {
	background-color: var(--lumen-text-muted);
}
</style>
