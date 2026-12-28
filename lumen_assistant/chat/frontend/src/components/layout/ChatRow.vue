<template>
	<div class="conversation-item" data-test="chat-row" :title="rowTitle" :class="{ active }" @click="$emit('select')">
		<div class="conversation-content">
			<div class="conversation-title">
				<span
					v-if="showProject && session.project_title"
					class="project-dot"
					data-test="project-dot"
					role="img"
					:title="session.project_title"
					:aria-label="session.project_title"
				/>
				<span class="title-text">{{ displayTitle }}</span>
			</div>
			<div v-if="showTime" class="conversation-time">{{ timeLabel }}</div>
		</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { __ } from "@/utils/i18n";
import { formatConversationTime } from "@/utils/formatConversationTime";

const props = defineProps({
	session: { type: Object, required: true },
	active: { type: Boolean, default: false },
	showProject: { type: Boolean, default: true },
	showTime: { type: Boolean, default: false },
});

defineEmits(["select"]);

const displayTitle = computed(() => props.session.title || props.session.preview || __("New conversation"));
const timeLabel = computed(() => formatConversationTime(props.session.last_activity || props.session.modified));
const rowTitle = computed(() => (timeLabel.value ? `${displayTitle.value} · ${timeLabel.value}` : displayTitle.value));
</script>

<style scoped>
.conversation-item {
	position: relative;
	padding: 0.5rem 0.75rem;
	border-radius: 0.5rem;
	cursor: pointer;
	margin-bottom: 0.25rem;
	transition: all 0.15s ease;
	display: flex;
	align-items: center;
	gap: 0.25rem;
}

.conversation-item:hover {
	background-color: var(--lumen-subtle);
}

.conversation-item.active {
	background-color: var(--lumen-accent-soft);
}

.conversation-content {
	flex: 1;
	min-width: 0;
}

.conversation-title {
	display: flex;
	align-items: center;
	gap: 0.5rem;
	font-size: 0.875rem;
	font-weight: 500;
	color: var(--lumen-text);
}

.title-text {
	min-width: 0;
	white-space: nowrap;
	overflow: hidden;
	text-overflow: ellipsis;
}

.project-dot {
	width: 6px;
	height: 6px;
	border-radius: 50%;
	background-color: var(--lumen-accent);
	flex: none;
}

.conversation-time {
	font-size: 0.75rem;
	color: var(--lumen-text-muted);
	margin-top: 0.125rem;
}
</style>
