<template>
	<div class="processing-indicator" role="status" aria-live="polite">
		<div class="processing-pill">
			<svg class="processing-sparkle" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
				<path d="M12 2l2.2 5.8L20 10l-5.8 2.2L12 18l-2.2-5.8L4 10l5.8-2.2L12 2z" />
			</svg>
			<span class="processing-text">{{ statusMessage }}</span>
			<span class="processing-dots" aria-hidden="true">
				<span></span>
				<span></span>
				<span></span>
			</span>
		</div>

		<!-- Tip shown after delay -->
		<transition name="fade">
			<div v-if="showTip" class="processing-tip">
				<svg class="tip-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true">
					<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
						d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
				</svg>
				<span>{{ currentTip }}</span>
			</div>
		</transition>
	</div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from "vue";
import { storeToRefs } from "pinia";
import { useChatStore } from "@/stores/chatStore";
import { __ } from "@/utils/i18n";

const props = defineProps({
	blocks: {
		type: Array,
		default: () => [],
	},
	lastBlockType: {
		type: String,
		default: null,
	},
	busyRetrying: {
		type: Boolean,
		default: false,
	},
});

const chatStore = useChatStore();
const { lastActivityTime } = storeToRefs(chatStore);

// Tips collection
const tips = [
	"Tip: Use Shift+Enter for multi-line messages",
	"Tip: Attach a file or photo and ask about it",
	"Tip: Click a thinking or tool block to see its details",
	"Tip: Use the Stop button to cancel a long-running request",
	"Tip: Ask about any installed app or custom page on this site",
];

// Time tracking
const elapsedSeconds = ref(0);
const currentTipIndex = ref(Math.floor(Math.random() * tips.length));
let elapsedTimer = null;
let tipRotationTimer = null;

// Contextual status message based on last block type
const statusMessage = computed(() => {
	if (props.busyRetrying) {
		return __("The AI model is busy, retrying…");
	}

	if (!props.blocks || props.blocks.length === 0) {
		return "Processing your request...";
	}

	const lastBlock = props.blocks[props.blocks.length - 1];

	if (lastBlock.type === "thinking" && !lastBlock.isStreaming) {
		return "Analyzing results...";
	}

	if (lastBlock.type === "tool_call") {
		if (lastBlock.status === "success") {
			return "Preparing response...";
		}
		if (lastBlock.status === "error") {
			return "Handling error...";
		}
		if (lastBlock.status === "cancelled") {
			return "Processing...";
		}
	}

	return "Working on it...";
});

// Show tip after 5 seconds
const showTip = computed(() => elapsedSeconds.value >= 5);

// Current tip
const currentTip = computed(() => tips[currentTipIndex.value]);

// Start elapsed time tracking
function startElapsedTimer() {
	elapsedTimer = setInterval(() => {
		const now = Date.now();
		const lastActivity = lastActivityTime.value || now;
		elapsedSeconds.value = Math.floor((now - lastActivity) / 1000);
	}, 1000);
}

// Rotate tips every 8 seconds
function startTipRotation() {
	tipRotationTimer = setInterval(() => {
		currentTipIndex.value = (currentTipIndex.value + 1) % tips.length;
	}, 8000);
}

// Reset elapsed time when activity happens
watch(lastActivityTime, () => {
	elapsedSeconds.value = 0;
});

onMounted(() => {
	startElapsedTimer();
	startTipRotation();
});

onUnmounted(() => {
	if (elapsedTimer) {
		clearInterval(elapsedTimer);
	}
	if (tipRotationTimer) {
		clearInterval(tipRotationTimer);
	}
});
</script>

<style scoped>
.processing-indicator {
	display: flex;
	flex-direction: column;
	align-items: flex-start;
	gap: 0.5rem;
	padding: 0.375rem 0;
}

.processing-pill {
	display: inline-flex;
	align-items: center;
	gap: 0.5rem;
	padding: 0.375rem 0.75rem;
	background: var(--lumen-subtle);
	border: 1px solid var(--lumen-border);
	border-radius: 9999px;
}

.processing-sparkle {
	width: 0.9375rem;
	height: 0.9375rem;
	color: var(--lumen-accent);
	flex-shrink: 0;
	animation: sparkle-glow 2s ease-in-out infinite;
}

.processing-text {
	font-size: 0.8125rem;
	font-weight: 500;
	color: var(--lumen-text-secondary);
	letter-spacing: -0.005em;
}

.processing-dots {
	display: inline-flex;
	align-items: center;
	gap: 3px;
	margin-left: 1px;
}

.processing-dots span {
	width: 4px;
	height: 4px;
	border-radius: 9999px;
	background: var(--lumen-text-muted);
	animation: dot-bounce 1.2s ease-in-out infinite;
}

.processing-dots span:nth-child(2) {
	animation-delay: 0.16s;
}

.processing-dots span:nth-child(3) {
	animation-delay: 0.32s;
}

.processing-tip {
	display: inline-flex;
	align-items: center;
	gap: 0.375rem;
	font-size: 0.75rem;
	color: var(--lumen-text-muted);
	padding: 0.125rem 0.25rem;
	line-height: 1.4;
}

.tip-icon {
	width: 0.875rem;
	height: 0.875rem;
	flex-shrink: 0;
	opacity: 0.75;
}

/* Animation */
@keyframes sparkle-glow {
	0%,
	100% {
		opacity: 0.65;
		transform: scale(0.92);
	}
	50% {
		opacity: 1;
		transform: scale(1.08);
	}
}

@keyframes dot-bounce {
	0%,
	80%,
	100% {
		opacity: 0.3;
		transform: translateY(0);
	}
	40% {
		opacity: 1;
		transform: translateY(-2.5px);
	}
}

@media (prefers-reduced-motion: reduce) {
	.processing-sparkle,
	.processing-dots span {
		animation: none;
	}
}

/* Fade transition for tips */
.fade-enter-active,
.fade-leave-active {
	transition: opacity 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
	opacity: 0;
}
</style>
