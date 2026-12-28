<template>
	<Teleport to="body">
		<div v-if="open" class="tok-overlay" @click.self="$emit('close')">
			<div class="tok-modal" role="dialog" aria-modal="true" :aria-label="__('Token Optimization Settings')">
				<header class="tok-header">
					<div>
						<h2 class="tok-title">{{ __("Token Optimization Settings") }}</h2>
						<p class="tok-subtitle">{{ __("Reduce token usage without losing answer accuracy.") }}</p>
					</div>
					<button type="button" class="tok-close" :aria-label="__('Close')" @click="$emit('close')">
						<svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
							<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
						</svg>
					</button>
				</header>

				<div v-if="loading" class="tok-loading">{{ __("Loading settings...") }}</div>

				<div v-else class="tok-body">
					<label class="tok-row">
						<div class="tok-row-text">
							<span class="tok-label">{{ __("Lean Core Tool Prefix") }}</span>
							<span class="tok-desc">{{ __("Load 5 core tools upfront instead of 9; specialized tools load on demand via find_tools. Saves ~1.5k–2k input tokens per step.") }}</span>
						</div>
						<input v-model="form.lean_core_tools" type="checkbox" class="tok-check" />
					</label>

					<label class="tok-row">
						<div class="tok-row-text">
							<span class="tok-label">{{ __("Suggest Replies After Answers") }}</span>
							<span class="tok-desc">{{ __("Adds 1 extra LLM call per reply to generate follow-up chips. Keep off to save tokens.") }}</span>
						</div>
						<input v-model="form.enable_suggested_replies" type="checkbox" class="tok-check" />
					</label>

					<div class="tok-row tok-row-input">
						<div class="tok-row-text">
							<span class="tok-label">{{ __("Max Tokens Per Tool Result") }}</span>
							<span class="tok-desc">{{ __("Cap each tool output before sending it back to the model (500–16000; recommended 2000).") }}</span>
						</div>
						<input v-model.number="form.tool_result_token_limit" type="number" min="500" max="16000" step="250" class="tok-num" />
					</div>

					<div class="tok-row tok-row-input">
						<div class="tok-row-text">
							<span class="tok-label">{{ __("Skills Index Max Characters") }}</span>
							<span class="tok-desc">{{ __("Character budget for skills listed in the prompt (1000–12000; recommended 4000).") }}</span>
						</div>
						<input v-model.number="form.skills_index_max_chars" type="number" min="1000" max="12000" step="500" class="tok-num" />
					</div>

					<div class="tok-row tok-row-input">
						<div class="tok-row-text">
							<span class="tok-label">{{ __("Max Tool Steps Per Message") }}</span>
							<span class="tok-desc">{{ __("Upper bound on sequential tool-loop rounds per message (2–20; recommended 6).") }}</span>
						</div>
						<input v-model.number="form.max_tool_steps" type="number" min="2" max="20" step="1" class="tok-num" />
					</div>

					<label class="tok-row">
						<div class="tok-row-text">
							<span class="tok-label">{{ __("Classic Token Handling") }}</span>
							<span class="tok-desc">{{ __("Disables tier budgets and compact history (uses high 40k–960k ceilings). Keep off for lower token usage.") }}</span>
						</div>
						<input v-model="form.classic_token_mode" type="checkbox" class="tok-check" />
					</label>

					<p v-if="errorMsg" class="tok-error">{{ errorMsg }}</p>
					<p v-if="savedMsg" class="tok-saved">{{ savedMsg }}</p>
				</div>

				<footer class="tok-footer">
					<button type="button" class="tok-btn tok-btn-ghost" @click="$emit('close')">{{ __("Cancel") }}</button>
					<button type="button" class="tok-btn tok-btn-primary" :disabled="saving || loading" @click="save">
						{{ saving ? __("Saving...") : __("Save") }}
					</button>
				</footer>
			</div>
		</div>
	</Teleport>
</template>

<script setup>
import { ref, watch } from "vue";
import { baseCall, getCall } from "@/api/_core";
import { __ } from "@/utils/i18n";

const props = defineProps({ open: { type: Boolean, default: false } });
const emit = defineEmits(["close"]);

const loading = ref(false);
const saving = ref(false);
const errorMsg = ref("");
const savedMsg = ref("");
const form = ref({
	lean_core_tools: true,
	enable_suggested_replies: false,
	tool_result_token_limit: 1500,
	skills_index_max_chars: 1500,
	max_tool_steps: 6,
	classic_token_mode: false,
});

async function load() {
	loading.value = true;
	errorMsg.value = "";
	savedMsg.value = "";
	try {
		const res = await getCall("lumen_assistant.chat.api.settings.token_optimization.get_token_optimization_settings");
		if (res) form.value = { ...form.value, ...res };
	} catch (e) {
		errorMsg.value = e?.message || __("Failed to load settings.");
	} finally {
		loading.value = false;
	}
}

async function save() {
	saving.value = true;
	errorMsg.value = "";
	savedMsg.value = "";
	try {
		const res = await baseCall(
			"lumen_assistant.chat.api.settings.token_optimization.save_token_optimization_settings",
			{
				lean_core_tools: form.value.lean_core_tools ? 1 : 0,
				enable_suggested_replies: form.value.enable_suggested_replies ? 1 : 0,
				tool_result_token_limit: form.value.tool_result_token_limit,
				skills_index_max_chars: form.value.skills_index_max_chars,
				max_tool_steps: form.value.max_tool_steps,
				classic_token_mode: form.value.classic_token_mode ? 1 : 0,
			},
		);
		if (res) form.value = { ...form.value, ...res };
		savedMsg.value = __("Saved");
		setTimeout(() => emit("close"), 450);
	} catch (e) {
		errorMsg.value = e?.message || __("Failed to save settings.");
	} finally {
		saving.value = false;
	}
}

watch(
	() => props.open,
	(isOpen) => {
		if (isOpen) load();
	},
);
</script>

<style scoped>
.tok-overlay {
	position: fixed;
	inset: 0;
	background: rgba(15, 23, 42, 0.45);
	display: flex;
	align-items: center;
	justify-content: center;
	padding: 1rem;
	z-index: 60;
}
.tok-modal {
	width: 100%;
	max-width: 520px;
	background: var(--lumen-surface, #fff);
	border: 1px solid var(--lumen-border, #e2e8f0);
	border-radius: 0.875rem;
	box-shadow: 0 20px 45px -12px rgba(0, 0, 0, 0.25);
	overflow: hidden;
}
.tok-header {
	display: flex;
	align-items: flex-start;
	justify-content: space-between;
	gap: 1rem;
	padding: 1rem 1.25rem;
	border-bottom: 1px solid var(--lumen-border, #e2e8f0);
}
.tok-title {
	margin: 0;
	font-size: 1rem;
	font-weight: 600;
	color: var(--lumen-text, #0f172a);
}
.tok-subtitle {
	margin: 0.2rem 0 0;
	font-size: 0.8125rem;
	color: var(--lumen-text-muted, #64748b);
}
.tok-close {
	background: transparent;
	border: none;
	color: var(--lumen-text-muted, #64748b);
	cursor: pointer;
	padding: 0.25rem;
	border-radius: 0.375rem;
}
.tok-close svg {
	width: 1.125rem;
	height: 1.125rem;
}
.tok-loading,
.tok-body {
	padding: 1rem 1.25rem;
	display: flex;
	flex-direction: column;
	gap: 0.875rem;
}
.tok-row {
	display: flex;
	align-items: center;
	justify-content: space-between;
	gap: 1rem;
	cursor: pointer;
}
.tok-row-input {
	cursor: default;
}
.tok-row-text {
	display: flex;
	flex-direction: column;
	gap: 0.15rem;
}
.tok-label {
	font-size: 0.875rem;
	font-weight: 500;
	color: var(--lumen-text, #0f172a);
}
.tok-desc {
	font-size: 0.75rem;
	color: var(--lumen-text-muted, #64748b);
	line-height: 1.35;
}
.tok-check {
	width: 1.125rem;
	height: 1.125rem;
	flex-shrink: 0;
	accent-color: var(--lumen-accent, #2563eb);
}
.tok-num {
	width: 5.5rem;
	padding: 0.35rem 0.5rem;
	border: 1px solid var(--lumen-border, #cbd5e1);
	border-radius: 0.5rem;
	background: var(--lumen-surface, #fff);
	color: var(--lumen-text, #0f172a);
	font-size: 0.875rem;
	text-align: right;
	flex-shrink: 0;
}
.tok-error {
	margin: 0;
	font-size: 0.8125rem;
	color: var(--lumen-danger, #dc2626);
}
.tok-saved {
	margin: 0;
	font-size: 0.8125rem;
	color: #16a34a;
}
.tok-footer {
	display: flex;
	justify-content: flex-end;
	gap: 0.5rem;
	padding: 0.875rem 1.25rem;
	border-top: 1px solid var(--lumen-border, #e2e8f0);
}
.tok-btn {
	padding: 0.45rem 0.9rem;
	border-radius: 0.5rem;
	font-size: 0.8125rem;
	font-weight: 500;
	cursor: pointer;
	border: 1px solid transparent;
}
.tok-btn-ghost {
	background: transparent;
	border-color: var(--lumen-border, #cbd5e1);
	color: var(--lumen-text, #0f172a);
}
.tok-btn-primary {
	background: #3d4654;
	color: #fff;
}
.tok-btn-primary:disabled {
	opacity: 0.5;
	cursor: not-allowed;
}
</style>
