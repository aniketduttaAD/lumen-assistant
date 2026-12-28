<template>
	<div class="lumen-turn group" :class="`lumen-turn-${message.role}`" :data-turn-index="messageIndex">
		<!-- Avatar rail -->
		<div class="lumen-turn-avatar">
			<div v-if="isUser" class="lumen-user-avatar">{{ userInitial }}</div>
			<LumenMark v-else :size="28" />
		</div>

		<!-- Turn content -->
		<div class="lumen-turn-content">
			<div class="lumen-turn-label" :class="{ 'lumen-turn-label-lumen': !isUser }">
				{{ turnLabel(message) }}
			</div>

			<!-- File Attachments -->
			<div v-if="message.files?.length" class="message-files">
				<div v-for="file in message.files" :key="file.url || file.name" class="file-attachment">
					<svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
						<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
							d="M15.172 7l-6.586 6.586a2 2 0 102.828 2.828l6.414-6.586a4 4 0 00-5.656-5.656l-6.415 6.585a6 6 0 108.486 8.486L20.5 13" />
				</svg>
					<span>{{ file.name || file.file_name }}</span>
				</div>
			</div>

			<!-- Single render path: block renderer handles both structured blocks
			     and a lone text/markdown block. -->
			<MessageBlockRenderer
				:blocks="renderBlocks"
				:message-index="messageIndex"
				:is-streaming="isStreaming"
				:is-resuming="isResuming"
				:busy-retrying="!!message.busyRetrying"
				:message-id="message.message_id || null"
				@toggle-block="(msgIdx, blockId) => $emit('toggleBlock', msgIdx, blockId)"
				@approve="(blockId, responses) => $emit('approve', blockId, responses)"
				@reject="(blockId, responses) => $emit('reject', blockId, responses)"
				@preview-document="(doc) => $emit('previewDocument', doc)"
			/>

			<!-- Transient turn status, e.g. a re-send while the server restarts -->
			<div v-if="message.statusNote" class="status-note" role="status">{{ message.statusNote }}</div>

			<!-- Queued indicator (compose-while-streaming) -->
			<span v-if="message.queued" class="queued-chip">
				Queued
				<button
					class="queued-remove"
					title="Remove from queue"
					aria-label="Remove queued message"
					@click="$emit('unqueue', message._queueId)"
				>
					✕
				</button>
			</span>

			<!-- Truncation Notice -->
			<div v-if="message.truncated" class="truncation-notice">
				<svg class="truncation-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
						d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
				</svg>
				<span>Response was cut short due to length limits.</span>
				<button
					v-if="isLatest"
					class="continue-btn"
					@click="$emit('continue', message.message_id)"
				>
					Continue response
				</button>
			</div>

			<!-- Retry: the latest turn ended in an error or an interruption -->
			<ReportFailedTurn v-if="canRetry" :last-error="message.lastError" @retry="$emit('retry')" />

			<!-- Answers the latest reply offered; a tap sends one as the user's message (#35327) -->
			<SuggestedReplies v-if="suggested.length" :replies="suggested" @pick="(text) => $emit('suggest', text)" />

			<TurnCreditNotices
				:message="message"
				:is-latest="isLatest"
				@continue-turn="$emit('continue-turn')"
				@new-chat-with-summary="$emit('new-chat-with-summary')"
			/>

			<!-- Message Actions (only for assistant) -->
			<div v-if="!isUser" class="message-actions">
				<button @click="copyMessage" class="action-btn" title="Copy message" aria-label="Copy message">
					<svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
						<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
							d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
				</svg>
				</button>
				<AnswerRating v-if="canRateAnswer(message, userStore.capabilities)" :message-id="message.message_id" />
			</div>
			<MessageFooter :message="message" :is-user="isUser" />
		</div>
	</div>
</template>

<script setup>
import { computed, ref, onMounted } from "vue";
import { useUserStore } from "@/stores/userStore";
import MessageBlockRenderer from "./MessageBlockRenderer.vue";
import MessageFooter from "./MessageFooter.vue";
import AnswerRating from "./feedback/AnswerRating.vue";
import ReportFailedTurn from "./feedback/ReportFailedTurn.vue";
import TurnCreditNotices from "./TurnCreditNotices.vue";
import SuggestedReplies from "./SuggestedReplies.vue";
import { repliesToShow } from "@/stores/chat/suggestedReplies";
import LumenMark from "@/components/common/LumenMark.vue";
import { ensureHljs } from "@/utils/markdown.js";
import { __ } from "@/utils/i18n";
import { canRateAnswer, turnLabel, userInitial as deriveInitial } from "./turns.js";

const props = defineProps({
	message: {
		type: Object,
		required: true,
	},
	messageIndex: {
		type: Number,
		default: 0,
	},
	isStreaming: {
		type: Boolean,
		default: false,
	},
	isLatest: {
		type: Boolean,
		default: false,
	},
	// An answered card's resume is in flight for this turn.
	isResuming: {
		type: Boolean,
		default: false,
	},
	// The latest turn errored and can be run again (retryTarget).
	canRetry: {
		type: Boolean,
		default: false,
	},
});

defineEmits([
	"toggleBlock",
	"approve",
	"reject",
	"previewDocument",
	"continue",
	"retry",
	"unqueue",
	"continue-turn",
	"new-chat-with-summary",
	"suggest",
]);

const userStore = useUserStore();

const suggested = computed(() =>
	repliesToShow(props.message, { isLatest: props.isLatest, isStreaming: props.isStreaming }),
);

// Bump on hljs load so renderBlocks re-renders with syntax highlighting
// once the chunk arrives.
const hljsReady = ref(0);
onMounted(() => {
	ensureHljs().then(() => {
		hljsReady.value++;
	});
});

const isUser = computed(() => props.message.role === "user");

const userInitial = computed(() => deriveInitial(userStore.user));

// Single render path: if the message already carries structured blocks, use
// them; otherwise synthesize a single text block from raw content so the
// block renderer (which parses rich blocks + markdown) is the ONE code path.
// Reading hljsReady creates a reactive dep so output re-runs once highlight.js
// finishes loading.
const renderBlocks = computed(() => {
	// eslint-disable-next-line no-unused-expressions
	hljsReady.value;
	if (props.message.blocks && props.message.blocks.length > 0) {
		return props.message.blocks;
	}
	const content = props.message.content || "";
	if (!content) return [];
	return [{ id: "text", type: "text", content }];
});

function copyMessage() {
	const content = props.message.content || "";
	navigator.clipboard.writeText(content);
}
</script>

<style scoped>
.status-note {
	font-size: 13px;
	color: var(--lumen-text-muted);
	margin-top: 4px;
}

.lumen-turn {
	display: flex;
	align-items: flex-start;
	gap: var(--lumen-turn-gap);
	/* Both speakers share this box, so avatars and text line up in one column. */
	padding: 14px 16px;
	border: 1px solid transparent;
	border-radius: 14px;
	margin-bottom: 10px;
	font-family: var(--lumen-font-ui);
	transition: background-color 0.15s ease, border-color 0.15s ease;
}

.lumen-turn-user {
	background: var(--lumen-surface);
	border-color: var(--lumen-border);
	box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}

.lumen-turn-avatar {
	flex-shrink: 0;
	width: var(--lumen-avatar-size);
	display: flex;
	justify-content: center;
}

.lumen-turn-avatar :deep(.lumen-mark) {
	object-fit: contain;
}

.lumen-user-avatar {
	width: 28px;
	height: 28px;
	border-radius: 8px;
	background: var(--lumen-accent-soft);
	color: var(--lumen-accent);
	display: flex;
	align-items: center;
	justify-content: center;
	font-size: 13px;
	font-weight: 600;
}

.lumen-turn-content {
	flex: 1;
	min-width: 0;
}

/* The name sits level with the top half of the 28px avatar. */
.lumen-turn-label {
	font-size: 13px;
	line-height: 18px;
	font-weight: 600;
	color: var(--lumen-text);
	margin-bottom: 5px;
}

.lumen-turn-user .lumen-turn-label {
	font-size: 11px;
	letter-spacing: 0.05em;
	text-transform: uppercase;
	color: var(--lumen-text-muted);
	margin-bottom: 4px;
}

.lumen-turn-content :deep(p) {
	text-wrap: pretty;
}

.lumen-turn-content :deep(p:first-child) {
	margin-top: 0;
}

.lumen-turn-content :deep(p:last-child) {
	margin-bottom: 0;
}

/* User prompt reads at 16px ink, assistant body 15px — applied to the
	rendered block content via deep selectors. */
.lumen-turn-user .lumen-turn-content :deep(p) {
	font-size: var(--lumen-prompt-size);
	color: var(--lumen-text);
	line-height: 1.5;
	font-weight: 500;
}

.lumen-turn-assistant .lumen-turn-content :deep(p) {
	font-size: var(--lumen-body-size);
	color: var(--lumen-text);
	line-height: var(--lumen-body-leading);
}

/* ERP figures / money align on the decimal; other table cells read in the message font */
.lumen-turn-content :deep(td.md-num),
.lumen-turn-content :deep(.lumen-num) {
	font-variant-numeric: tabular-nums;
	font-family: var(--lumen-font-mono);
}

.message-files {
	display: flex;
	flex-wrap: wrap;
	gap: 0.5rem;
	margin-bottom: 0.5rem;
}

.file-attachment {
	display: inline-flex;
	align-items: center;
	gap: 0.375rem;
	padding: 0.25rem 0.5rem;
	background-color: var(--lumen-subtle);
	border-radius: 0.375rem;
	font-size: 0.75rem;
	color: var(--lumen-text-secondary);
}

.queued-chip {
	display: inline-flex;
	align-items: center;
	gap: 0.375rem;
	margin-top: 0.5rem;
	padding: 0.25rem 0.5rem;
	background-color: var(--lumen-subtle);
	border-radius: 1rem;
	font-size: 0.75rem;
	color: var(--lumen-text-muted);
}

.queued-remove {
	background: none;
	border: none;
	color: var(--lumen-text-muted);
	cursor: pointer;
	font-size: 0.75rem;
	line-height: 1;
	padding: 0;
}

.queued-remove:hover {
	color: var(--lumen-danger);
}

.truncation-notice {
	display: flex;
	align-items: center;
	gap: 0.5rem;
	margin-top: 0.75rem;
	padding: 0.5rem 0.75rem;
	background-color: var(--lumen-gold-soft);
	border: 1px solid var(--lumen-gold-soft);
	border-radius: 0.5rem;
	font-size: 0.8125rem;
	color: var(--lumen-text-secondary);
	line-height: 1.4;
}

.truncation-icon {
	flex-shrink: 0;
	width: 1rem;
	height: 1rem;
	color: var(--lumen-warning);
}

.continue-btn {
	margin-left: auto;
	padding: 0.3rem 0.75rem;
	background-color: var(--lumen-surface);
	border: 1px solid var(--lumen-border);
	border-radius: 0.375rem;
	font-size: 0.8125rem;
	font-weight: 500;
	color: var(--lumen-text);
	cursor: pointer;
	transition: color 0.15s ease, background-color 0.15s ease, border-color 0.15s ease;
}

.continue-btn:hover {
	background-color: var(--lumen-subtle);
	border-color: var(--lumen-text-muted);
}

.message-actions {
	display: flex;
	gap: 0.25rem;
	margin-top: 0.5rem;
	opacity: 0;
	transition: opacity 0.15s ease;
}

.lumen-turn:hover .message-actions {
	opacity: 1;
}

.action-btn {
	padding: 0.5rem;
	color: var(--lumen-text-muted);
	background: none;
	border: none;
	border-radius: 0.375rem;
	cursor: pointer;
	transition: color 0.15s ease, background-color 0.15s ease, border-color 0.15s ease;
}

.action-btn:hover {
	color: var(--lumen-text);
	background-color: var(--lumen-subtle);
}
</style>
