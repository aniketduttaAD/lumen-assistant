<template>
	<Teleport :to="teleportTarget">
	<div
		v-if="open"
		class="file-lightbox"
		role="dialog"
		aria-modal="true"
		:aria-label="title || 'File preview'"
		@click.self="emit('close')"
	>
		<div class="file-lightbox-card">
			<header class="file-lightbox-bar">
				<span class="file-lightbox-title">{{ title }}</span>
				<div class="file-lightbox-actions">
					<a
						v-if="href"
						class="file-lightbox-link"
						:href="href"
						target="_blank"
						rel="noopener noreferrer"
					>
						Open
					</a>
					<button type="button" class="file-lightbox-close" aria-label="Close preview" @click="emit('close')">
						<svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
							<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
						</svg>
					</button>
				</div>
			</header>
			<img v-if="src" class="file-lightbox-image" :src="src" :alt="title || 'Preview'" />
		</div>
	</div>
	</Teleport>
</template>

<script setup>
import { onMounted, onUnmounted } from "vue";
import { useTeleportTarget } from "@/composables/useTeleportTarget";

const teleportTarget = useTeleportTarget();

const props = defineProps({
	open: { type: Boolean, default: false },
	src: { type: String, default: "" },
	title: { type: String, default: "" },
	href: { type: String, default: "" },
});

const emit = defineEmits(["close"]);

function handleKeydown(event) {
	if (event.key === "Escape" && props.open) emit("close");
}

onMounted(() => document.addEventListener("keydown", handleKeydown));
onUnmounted(() => document.removeEventListener("keydown", handleKeydown));
</script>

<style scoped>
.file-lightbox {
	position: fixed;
	inset: 0;
	z-index: 80;
	display: flex;
	align-items: center;
	justify-content: center;
	padding: 1.25rem;
	background: color-mix(in srgb, #0b1020 62%, transparent);
}

.file-lightbox-card {
	display: flex;
	flex-direction: column;
	max-width: min(920px, 100%);
	max-height: min(86vh, 100%);
	background: var(--lumen-surface);
	border: 1px solid var(--lumen-border);
	border-radius: 1rem;
	overflow: hidden;
	box-shadow: 0 24px 48px rgba(15, 23, 42, 0.28);
}

.file-lightbox-bar {
	display: flex;
	align-items: center;
	justify-content: space-between;
	gap: 0.75rem;
	padding: 0.7rem 0.85rem;
	border-bottom: 1px solid var(--lumen-border);
}

.file-lightbox-title {
	min-width: 0;
	overflow: hidden;
	text-overflow: ellipsis;
	white-space: nowrap;
	font-size: 0.875rem;
	font-weight: 600;
	color: var(--lumen-text);
}

.file-lightbox-actions {
	display: flex;
	align-items: center;
	gap: 0.4rem;
	flex-shrink: 0;
}

.file-lightbox-link {
	font-size: 0.75rem;
	font-weight: 600;
	color: var(--lumen-accent);
	text-decoration: none;
}

.file-lightbox-close {
	display: inline-flex;
	align-items: center;
	justify-content: center;
	width: 1.75rem;
	height: 1.75rem;
	border: none;
	border-radius: 0.5rem;
	background: transparent;
	color: var(--lumen-text-muted);
	cursor: pointer;
}

.file-lightbox-close:hover {
	background: var(--lumen-subtle);
	color: var(--lumen-text);
}

.file-lightbox-close svg {
	width: 1rem;
	height: 1rem;
}

.file-lightbox-image {
	display: block;
	max-width: 100%;
	max-height: calc(86vh - 3.25rem);
	object-fit: contain;
	background: var(--lumen-subtle);
}
</style>
