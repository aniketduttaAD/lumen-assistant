<template>
	<div class="input-toolbar">
		<!-- Left cluster: attach + modes menu + markdown toggle + context chip -->
		<div class="toolbar-left">
			<button
				@click="$emit('attach')"
				data-composer-attach-trigger
				class="toolbar-btn"
				:disabled="isStreaming"
				aria-label="Attach a file"
				title="Attach a file"
			>
				<svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
						d="M15.172 7l-6.586 6.586a2 2 0 102.828 2.828l6.414-6.586a4 4 0 00-5.656-5.656l-6.415 6.585a6 6 0 108.486 8.486L20.5 13" />
				</svg>
			</button>

			<button
				@click="$emit('toggle-plus')"
				data-composer-plus-trigger
				class="toolbar-btn toolbar-btn-plus"
				:class="{ 'toolbar-btn-active': plusOpen || webSearch || thinkingLevel !== 'off' }"
				:disabled="isStreaming"
				:aria-pressed="plusOpen"
				aria-label="Composer options"
				title="Web search, Thinking & Attach"
			>
				<svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 5v14M5 12h14" />
				</svg>
				<span
					v-if="webSearch || thinkingLevel !== 'off'"
					class="plus-active-dot"
					aria-hidden="true"
				></span>
			</button>

			<button
				v-if="hasMarkdown"
				@click="$emit('toggle-markdown')"
				class="toolbar-btn"
				:class="{ 'toolbar-btn-active': showMarkdownPreview }"
				:aria-pressed="showMarkdownPreview"
				aria-label="Toggle markdown preview"
				title="Toggle markdown preview"
			>
				<svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path
						stroke-linecap="round"
						stroke-linejoin="round"
						stroke-width="2"
						d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"
					/>
					<path
						stroke-linecap="round"
						stroke-linejoin="round"
						stroke-width="2"
						d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"
					/>
				</svg>
			</button>

			<div
				v-if="context"
				class="context-chip"
				:title="`${context.type}: ${context.doctype || context.name}`"
			>
				<svg class="context-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path
						stroke-linecap="round"
						stroke-linejoin="round"
						stroke-width="2"
						d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
					/>
				</svg>
				<span class="context-text">{{ context.doctype || context.name }}</span>
			</div>
		</div>

		<!-- Right cluster: hint + auto-approve + mic + send/stop -->
		<div class="toolbar-right">
			<span class="kbd-hint" aria-hidden="true">
				<kbd>⏎</kbd> send
				<span class="kbd-sep">·</span>
				<kbd>⇧⏎</kbd> new line
			</span>

			<button
				v-if="autoApproveAvailable"
				@click="$emit('toggle-auto-approve')"
				class="toolbar-btn toolbar-btn-pill toolbar-btn-auto-approve"
				:class="{ 'toolbar-btn-active': autoApprove }"
				:disabled="autoApproveSaving"
				:aria-pressed="autoApprove"
				:aria-label="autoApprove ? 'Auto-approve' : 'Ask before changes'"
				data-auto-approve-toggle
				:title="
					autoApprove
						? 'Auto-approve is on: everyday changes run without asking and are listed in the reply. Submitting, deleting, emailing, publishing and admin changes still ask.'
						: 'Auto-approve is off: every change asks first.'
				"
			>
				<svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
						d="M12 3l7 3v5c0 4.4-2.9 8.4-7 10-4.1-1.6-7-5.6-7-10V6l7-3z" />
					<path v-if="autoApprove" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
						d="M9 12l2 2 4-4" />
				</svg>
				<span class="pill-label">{{ autoApprove ? "Auto-approve" : "Ask before changes" }}</span>
			</button>

			<MicButton
				@transcribed="$emit('transcribed', $event)"
				@error="$emit('voice-error', $event)"
			/>

			<button
				v-if="isStreaming"
				@click="$emit('stop')"
				class="send-btn send-btn-stop"
				title="Stop generating"
				aria-label="Stop generating"
			>
				<svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<rect x="7" y="7" width="10" height="10" rx="1.5" fill="currentColor" stroke="none" />
				</svg>
			</button>
			<button
				v-else
				@click="$emit('send')"
				:disabled="!canSend"
				class="send-btn"
				:class="{ 'send-btn-enabled': canSend }"
				aria-label="Send message"
			>
				<svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path
						stroke-linecap="round"
						stroke-linejoin="round"
						stroke-width="2.25"
						d="M12 19V5m0 0l-6 6m6-6l6 6"
					/>
				</svg>
			</button>
		</div>
	</div>
</template>

<script setup>
import MicButton from "@/components/chat/MicButton.vue";

defineProps({
	isStreaming: { type: Boolean, default: false },
	canSend: { type: Boolean, default: false },
	hasMarkdown: { type: Boolean, default: false },
	showMarkdownPreview: { type: Boolean, default: false },
	context: { type: Object, default: null },
	plusOpen: { type: Boolean, default: false },
	webSearch: { type: Boolean, default: false },
	thinkingLevel: { type: String, default: "off" },
	thinkingLabel: { type: String, default: "Thinking" },
	thinkingOpen: { type: Boolean, default: false },
	webSearchAvailable: { type: Boolean, default: false },
	thinkingAvailable: { type: Boolean, default: true },
	// Auto-approve mode: shown only when this site offers it. `autoApprove` is whether
	// it applies to the next message, which it does not until its notice has been seen.
	autoApproveAvailable: { type: Boolean, default: false },
	autoApprove: { type: Boolean, default: false },
	autoApproveSaving: { type: Boolean, default: false },
});

defineEmits([
	"attach",
	"toggle-plus",
	"toggle-web-search",
	"toggle-thinking",
	"toggle-auto-approve",
	"transcribed",
	"voice-error",
	"toggle-markdown",
	"send",
	"stop",
]);
</script>

<style scoped>
.input-toolbar {
	/* The Desk widget is a narrow panel in a wide window, so the row is sized by its own width. */
	container-type: inline-size;
	display: flex;
	align-items: center;
	justify-content: space-between;
	gap: 0.5rem;
	padding: 0.375rem 0.625rem 0.5rem;
	min-height: 2.5rem;
}

.toolbar-left,
.toolbar-right {
	display: flex;
	align-items: center;
	gap: 0.375rem;
	min-width: 0;
}

.toolbar-left {
	flex: 1;
	min-width: 0;
}

.toolbar-btn {
	display: inline-flex;
	align-items: center;
	justify-content: center;
	width: 2rem;
	height: 2rem;
	background: transparent;
	border: none;
	border-radius: 0.5rem;
	color: var(--lumen-text-muted);
	cursor: pointer;
	transition: all 0.15s ease;
	flex-shrink: 0;
}

.toolbar-btn:hover:not(:disabled) {
	color: var(--lumen-text);
	background: var(--lumen-subtle);
}

.toolbar-btn:disabled {
	opacity: 0.4;
	cursor: not-allowed;
}

.toolbar-btn-active {
	color: var(--lumen-accent);
	background: var(--lumen-accent-soft);
}

.toolbar-btn svg {
	width: 1.125rem;
	height: 1.125rem;
}

.toolbar-btn-plus {
	position: relative;
}

.toolbar-btn-plus svg {
	width: 1.25rem;
	height: 1.25rem;
}

.plus-active-dot {
	position: absolute;
	top: 0.25rem;
	right: 0.25rem;
	width: 0.375rem;
	height: 0.375rem;
	border-radius: 9999px;
	background: var(--lumen-accent);
}

.toolbar-btn-pill {
	width: auto;
	gap: 0.375rem;
	padding: 0 0.625rem;
	flex-shrink: 0;
}

.toolbar-btn-auto-approve {
	border: 1px solid var(--lumen-border);
	border-radius: 9999px;
	height: 1.875rem;
	padding: 0 0.6875rem;
}

.toolbar-btn-auto-approve.toolbar-btn-active {
	border-color: transparent;
}

.pill-label {
	font-size: 0.75rem;
	font-weight: 500;
	white-space: nowrap;
}

.context-chip {
	display: inline-flex;
	align-items: center;
	gap: 0.375rem;
	padding: 0.25rem 0.5rem;
	background: var(--lumen-subtle);
	border: 1px solid var(--lumen-border);
	border-radius: 0.5rem;
	font-size: 0.75rem;
	color: var(--lumen-text);
	min-width: 0;
	flex-shrink: 1;
}

.context-icon {
	width: 0.75rem;
	height: 0.75rem;
	color: var(--lumen-text-muted);
	flex-shrink: 0;
}

.context-text {
	overflow: hidden;
	text-overflow: ellipsis;
	white-space: nowrap;
	max-width: 200px;
}

.kbd-hint {
	display: inline-flex;
	align-items: center;
	gap: 0.25rem;
	font-size: 0.6875rem;
	color: var(--lumen-text-muted);
	white-space: nowrap;
	opacity: 0;
	transition: opacity 0.2s ease;
	pointer-events: none;
}

.kbd-hint kbd {
	display: inline-block;
	padding: 0.0625rem 0.25rem;
	font-family: inherit;
	font-size: 0.6875rem;
	color: var(--lumen-text);
	background: var(--lumen-surface);
	border: 1px solid var(--lumen-border);
	border-radius: 0.25rem;
	line-height: 1;
}

.kbd-sep {
	color: var(--lumen-border);
	margin: 0 0.125rem;
}

.send-btn {
	display: inline-flex;
	align-items: center;
	justify-content: center;
	width: 2.15rem;
	height: 2.15rem;
	border: none;
	border-radius: 10px;
	background: #3D4654;
	color: #fff;
	cursor: not-allowed;
	opacity: 0.45;
	transition: all 0.15s ease;
	flex-shrink: 0;
}

.send-btn svg {
	width: 1rem;
	height: 1rem;
}

.send-btn-enabled {
	background: #3D4654;
	color: #fff;
	opacity: 1;
	cursor: pointer;
}

.send-btn-enabled:hover {
	background: #2F3743;
}

.send-btn-enabled:active {
	transform: scale(0.94);
}

.send-btn-stop {
	background: var(--lumen-danger);
	color: #fff;
	cursor: pointer;
}

.send-btn-stop:hover {
	filter: brightness(1.08);
}

/* Three labelled pills do not fit a narrow composer (the Desk widget, a small window). The
   auto-approve pill gives up its label first, then all of them do, as on a phone, so none runs
   under the send button. */
@container (max-width: 560px) {
	.kbd-hint {
		display: none;
	}
	.toolbar-left {
		gap: 0.25rem;
	}
	.toolbar-btn-pill {
		padding: 0 0.5rem;
	}
	.toolbar-btn-auto-approve .pill-label {
		display: none;
	}
	.toolbar-btn-auto-approve {
		width: 2rem;
		padding: 0;
		justify-content: center;
	}
}

@container (max-width: 330px) {
	.pill-label {
		display: none;
	}
	.toolbar-btn-pill {
		width: 2rem;
		padding: 0;
		justify-content: center;
	}
}

@media (max-width: 640px) {
	.kbd-hint {
		display: none;
	}
	.context-text {
		max-width: 120px;
	}
	.pill-label {
		display: none;
	}
	.toolbar-btn-pill {
		width: 2rem;
		padding: 0;
		justify-content: center;
	}
}
</style>
