<template>
	<div class="chat-search">
		<button
			v-if="!open"
			type="button"
			class="search-toggle"
			data-test="chat-search-toggle"
			:title="__('Search this chat')"
			:aria-label="__('Search this chat')"
			@click="openPanel"
		>
			<svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
				<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-4.35-4.35M17 11a6 6 0 11-12 0 6 6 0 0112 0z" />
			</svg>
		</button>
		<div v-else class="search-panel" @keydown.esc.stop="close">
			<div class="search-head">
				<input
					ref="inputRef"
					v-model="query"
					class="search-input"
					data-test="chat-search-input"
					:placeholder="__('Search this chat')"
					:aria-label="__('Search this chat')"
					@input="onInput"
				/>
				<button type="button" class="search-close" :aria-label="__('Close search')" @click="close">×</button>
			</div>
			<p v-if="note" class="search-note">{{ note }}</p>
			<ul v-if="results.length" class="search-results">
				<li v-for="hit in results" :key="hit.name">
					<button type="button" class="search-hit" data-test="chat-search-hit" @click="$emit('jump', hit.name)">
						<span class="hit-role">{{ hit.role === "user" ? __("You") : "Lumen" }}</span>
						{{ hit.snippet }}
					</button>
				</li>
			</ul>
			<button v-if="hasMore" type="button" class="search-hit" @click="search(results.length)">
				{{ __("Load more") }}
			</button>
		</div>
	</div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import { api } from "@/api/client";
import { __ } from "@/utils/i18n";
import { logger } from "@/utils/logger";

const props = defineProps({ sessionId: { type: String, required: true } });
defineEmits(["jump"]);

const open = ref(false);
const query = ref("");
const results = ref([]);
const hasMore = ref(false);
const status = ref("idle");
const inputRef = ref(null);
let timer = null;
let latest = 0;

const note = computed(() => {
	if (status.value === "searching") return __("Searching…");
	if (status.value === "failed") return __("Search failed. Try again.");
	if (status.value === "done" && !results.value.length) return __("No matches");
	return "";
});

async function search(offset = 0) {
	const ticket = ++latest;
	try {
		const page = await api.chat.searchMessages(props.sessionId, query.value.trim(), offset);
		if (ticket !== latest) return;
		results.value = offset ? [...results.value, ...page.results] : page.results;
		hasMore.value = page.has_more;
		status.value = "done";
	} catch (err) {
		if (ticket !== latest) return;
		status.value = "failed";
		logger.error("Chat search failed:", err);
	}
}

function reset() {
	clearTimeout(timer);
	latest++;
	results.value = [];
	hasMore.value = false;
	status.value = "idle";
}

function onInput() {
	reset();
	if (query.value.trim().length < 2) return;
	status.value = "searching";
	timer = setTimeout(search, 300);
}

async function openPanel() {
	open.value = true;
	await nextTick();
	inputRef.value?.focus();
}

function close() {
	open.value = false;
	query.value = "";
	reset();
}

watch(() => props.sessionId, close);
onBeforeUnmount(() => clearTimeout(timer));
</script>

<style scoped>
.chat-search {
	position: relative;
}
.search-toggle,
.search-panel {
	background: var(--lumen-surface);
	border: 1px solid var(--lumen-border);
	border-radius: 8px;
	color: var(--lumen-text-secondary);
}
.search-toggle {
	display: flex;
	align-items: center;
	justify-content: center;
	width: 36px;
	height: 36px;
	cursor: pointer;
}
.search-panel {
	position: absolute;
	top: 0;
	right: 0;
	z-index: 20;
	width: min(320px, calc(100vw - 28px));
	max-height: 60vh;
	overflow-y: auto;
	padding: 8px;
	box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
}
.search-head {
	display: flex;
	gap: 6px;
}
.search-input {
	flex: 1;
	min-width: 0;
	font-size: 13px;
	color: var(--lumen-text);
	background: var(--lumen-bg);
	border: 1px solid var(--lumen-border);
	border-radius: 6px;
	padding: 5px 8px;
}
.search-close {
	font-size: 18px;
	background: none;
	border: none;
	color: var(--lumen-text-muted);
	cursor: pointer;
}
.search-note {
	font-size: 12px;
	color: var(--lumen-text-muted);
	padding: 8px 4px 2px;
}
.search-hit {
	display: block;
	width: 100%;
	text-align: left;
	font-size: 12px;
	color: var(--lumen-text);
	background: none;
	border: none;
	border-radius: 6px;
	padding: 6px 4px;
	cursor: pointer;
}
.search-hit:hover {
	background: var(--lumen-subtle);
}
.hit-role {
	display: block;
	font-size: 11px;
	color: var(--lumen-text-muted);
}
</style>
