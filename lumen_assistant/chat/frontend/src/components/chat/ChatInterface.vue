<template>
	<div class="lumen-chat-doc">
		<template v-for="(message, index) in messages" :key="(message.message_id && `${message.role}:${message.message_id}`) || message.name || index">
			<!-- Context Summarized Divider -->
			<div v-if="message.role === 'divider'" class="context-divider">
				<div class="divider-line"></div>
				<span class="divider-text">{{ message.content }}</span>
				<div class="divider-line"></div>
			</div>

			<!-- Regular Message Bubble -->
			<MessageBubble
				v-else
				:message="message"
				:message-index="index"
				:is-streaming="isStreaming && index === lastAssistantIndex"
				:is-latest="index === lastAssistantIndex"
				:is-resuming="isResuming && index === lastAssistantIndex"
				:can-retry="!isStreaming && index === retry?.index"
				@toggle-block="(msgIdx, blockId) => $emit('toggleBlock', msgIdx, blockId)"
				@approve="(blockId, responses) => $emit('approve', blockId, responses)"
				@reject="(blockId, responses) => $emit('reject', blockId, responses)"
				@preview-document="onPreviewDocument"
				@continue="(messageId) => $emit('continue', messageId)"
				@retry="$emit('retry', retry.userMessage)"
				@continue-turn="$emit('continue-turn')"
				@new-chat-with-summary="$emit('new-chat-with-summary')"
				@unqueue="(id) => $emit('unqueue', id)"
				@suggest="(text) => $emit('suggest', text)"
			/>
		</template>

		<PulseCard v-if="pulse.canRender" />

		<!-- Document Preview: opens when user clicks a citation pill's "Open
         document" link or a source card's Open button. DocumentPreviewPanel
         auto-fetches via documents.getContentUrl when given just document_id.
         Non-critical decorative fields (file_size_mb, visibility, is_owner)
         render as empty when absent — no extra fetch required. -->
		<DocumentPreviewPanel v-if="previewDoc" :doc="previewDoc" @close="previewDoc = null" />
	</div>
</template>

<script setup>
import { ref, computed, watch, onBeforeUnmount } from "vue";
import MessageBubble from "./MessageBubble.vue";
import DocumentPreviewPanel from "@/components/chat/DocumentPreviewPanel.vue";
import PulseCard from "./feedback/PulseCard.vue";
import { usePulseStore } from "@/stores/pulseStore";
import { retryTarget } from "@/stores/chat/retryTurn";

const props = defineProps({
	messages: {
		type: Array,
		default: () => [],
	},
	isStreaming: {
		type: Boolean,
		default: false,
	},
	// An answered card's resume is in flight (chatStore.isSubmittingInterrupts).
	isResuming: {
		type: Boolean,
		default: false,
	},
});

defineEmits([
	"toggleBlock",
	"approve",
	"reject",
	"continue",
	"retry",
	"unqueue",
	"continue-turn",
	"new-chat-with-summary",
	"suggest",
]);

const pulse = usePulseStore();
pulse.attach();
onBeforeUnmount(() => pulse.detach());

// A turn finished when the stream stops; the store decides whether to ask.
watch(
	() => props.isStreaming,
	(streaming, wasStreaming) => {
		if (wasStreaming && !streaming) pulse.maybeShow();
	}
);

const retry = computed(() => retryTarget(props.messages));

// The active turn's own index, not "last item in the array" — a queued
// message (or a context-summary divider) can trail the live assistant
// bubble, and streaming/continue affordances must stay pinned to it.
const lastAssistantIndex = computed(() => {
	for (let i = props.messages.length - 1; i >= 0; i--) {
		if (props.messages[i]?.role === "assistant") return i;
	}
	return -1;
});

const previewDoc = ref(null);

function onPreviewDocument(sourceItem) {
	if (!sourceItem) return;

	// Generated documents (PDFs from generate_document) carry only file_url —
	// they live in Frappe's File doctype. Hand them straight to the preview panel.
	if (sourceItem.file_url) {
		previewDoc.value = {
			file_url: sourceItem.file_url,
			file_name: sourceItem.file_name,
			document_type: sourceItem.document_type || "PDF",
		};
	}
}
</script>

<style scoped>
/* Single centered reading column (Lumen §3.1) */
.lumen-chat-doc {
	max-width: var(--lumen-read-width);
	width: 100%;
	margin: 0 auto;
	padding: 22px var(--lumen-read-pad-x) 32px;
	font-family: var(--lumen-font-ui);
}

.context-divider {
	display: flex;
	align-items: center;
	gap: 12px;
	margin: 24px 0;
	user-select: none;
}

.divider-line {
	flex: 1;
	height: 1px;
	background: var(--lumen-border);
}

.divider-text {
	font-size: 12px;
	color: var(--lumen-text-muted);
	white-space: nowrap;
}
</style>
