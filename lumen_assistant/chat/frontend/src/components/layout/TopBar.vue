<template>
	<header class="top-bar">
		<div class="top-bar-content">
			<!-- Left Section -->
			<div class="top-bar-left">
				<button
					@click="onHamburger(() => $emit('toggle-sidebar'))"
					class="sidebar-toggle-btn"
					aria-label="Toggle navigation"
				>
					<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
						<path
							stroke-linecap="round"
							stroke-linejoin="round"
							stroke-width="2"
							d="M4 6h16M4 12h16M4 18h16"
						/>
					</svg>
				</button>
				<div class="chat-title">
					<template v-if="project">
						<RouterLink
							data-test="crumb-project"
							:to="'/chat/project/' + project.name"
							class="crumb"
						>
							<VectorIcon name="folder" :size="14" /> {{ project.title }}
						</RouterLink>
						<span class="crumb-sep">/</span>
					</template>
					<input
						v-if="editing"
						ref="inputRef"
						v-model="draft"
						class="title-input"
						data-test="title-input"
						:maxlength="TITLE_MAX_LENGTH"
						:aria-label="__('Rename chat')"
						@keydown.enter.prevent="commit"
						@keydown.esc.stop.prevent="cancel"
						@blur="commit"
					/>
					<button
						v-else
						class="title-btn"
						data-test="chat-title"
						:disabled="!renamable"
						:title="renamable ? __('Rename chat') : undefined"
						@click="start"
					>
						{{ title }}
					</button>
				</div>
			</div>

			<!-- Right Section - Actions (hidden when user has no access) -->
			<div class="top-bar-actions">
				<label class="display-toggle">
					<input
						type="checkbox"
						:checked="preferences.highContrast"
						@change="toggleHighContrast"
					/>
					{{ __("High contrast") }}
				</label>
				<label class="display-toggle">
					<input type="checkbox" :checked="preferences.largeText" @change="toggleLargeText" />
					{{ __("Large text") }}
				</label>
				<slot v-if="showActions" name="actions"></slot>
			</div>
		</div>
	</header>
</template>

<script setup>
import { useNavToggle } from "@/composables/useNavToggle";
import { useInlineTitleEdit, TITLE_MAX_LENGTH } from "@/composables/useInlineTitleEdit";
import { usePreferences } from "@/composables/usePreferences";
import { __ } from "@/utils/i18n";
import VectorIcon from "@/components/common/VectorIcon.vue";

const { preferences, savePreferences } = usePreferences();
const toggleHighContrast = () => {
	preferences.highContrast = !preferences.highContrast;
	savePreferences();
};
const toggleLargeText = () => {
	preferences.largeText = !preferences.largeText;
	savePreferences();
};

const { onHamburger } = useNavToggle();

const props = defineProps({
	project: {
		type: Object,
		default: null,
	},
	// Text the rename editor opens with; defaults to `title`. Differs when `title` is a placeholder.
	renameValue: {
		type: String,
		default: null,
	},
	renamable: {
		type: Boolean,
		default: false,
	},
	title: {
		type: String,
		default: "Chat",
	},
	showActions: {
		type: Boolean,
		default: true,
	},
});

const emit = defineEmits(["toggle-sidebar", "rename"]);

const { editing, draft, inputRef, start, commit, cancel } = useInlineTitleEdit(
	() => (props.renameValue === null ? props.title : props.renameValue),
	(title) => emit("rename", title)
);
</script>

<style scoped>
.top-bar {
	background: var(--lumen-surface);
	border-bottom: 1px solid var(--lumen-border);
	height: var(--lumen-topbar-height,56px);
	flex-shrink: 0;
	position: sticky;
	top: 0;
	z-index: 20;
}

/* While the composer has the keyboard on a phone, the conversation gets the header's room
   (useComposerFocus). It returns as soon as the composer loses focus. */
@media (max-width: 640px) {
	:global(html.lumen-composer-focused .top-bar) {
		display: none;
	}
}

.top-bar-content {
	height: 100%;
	padding: 0 1rem;
	display: flex;
	align-items: center;
	justify-content: space-between;
	gap: 1rem;
}

.top-bar-left {
	display: flex;
	align-items: center;
	gap: 0.75rem;
	flex: 1;
	min-width: 0;
}

.top-bar-actions {
	display: flex;
	align-items: center;
	gap: 0.5rem;
}

.sidebar-toggle-btn {
	flex-shrink: 0;
	padding: 0.5rem;
	color: var(--lumen-text-muted);
	background: transparent;
	border: none;
	border-radius: 0.5rem;
	cursor: pointer;
	transition: all 0.15s ease;
}

.sidebar-toggle-btn:hover {
	background-color: var(--lumen-subtle);
	color: var(--lumen-text);
}

.chat-title {
	font-size: 1rem;
	font-weight: 600;
	color: var(--lumen-text);
	white-space: nowrap;
	overflow: hidden;
	text-overflow: ellipsis;
}

.crumb {
	display: inline-flex;
	align-items: center;
	gap: 4px;
	color: var(--lumen-text-muted);
	text-decoration: none;
}

.crumb:hover {
	color: var(--lumen-text);
}

.crumb-sep {
	margin: 0 0.375rem;
	color: var(--lumen-text-muted);
}

.title-btn {
	font: inherit;
	color: inherit;
	background: none;
	border: none;
	padding: 0;
	max-width: 100%;
	overflow: hidden;
	text-overflow: ellipsis;
	white-space: nowrap;
	cursor: text;
}

.title-btn:disabled {
	cursor: default;
}

.title-input {
	font: inherit;
	color: var(--lumen-text);
	background: var(--lumen-surface);
	border: 1px solid var(--lumen-accent);
	border-radius: 0.25rem;
	padding: 0 0.25rem;
	min-width: 12rem;
	outline: none;
}

.action-btn {
	display: flex;
	align-items: center;
	gap: 0.5rem;
	padding: 0.5rem 0.75rem;
	font-size: 0.875rem;
	font-weight: 500;
	color: var(--lumen-text);
	background: var(--lumen-subtle);
	border: none;
	border-radius: 0.5rem;
	cursor: pointer;
	transition: all 0.15s ease;
}

.action-btn:hover {
	background-color: var(--lumen-border-hover);
}
</style>
