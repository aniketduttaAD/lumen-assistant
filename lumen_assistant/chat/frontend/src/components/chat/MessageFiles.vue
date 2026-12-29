<template>
	<div v-if="files.length" class="message-files">
		<template v-for="file in files" :key="file.url || file.name || file.file_name">
			<button
				v-if="isImage(file) && file.url"
				type="button"
				class="message-image"
				:aria-label="`Preview ${displayName(file)}`"
				@click="openPreview(file)"
			>
				<img :src="file.url" :alt="displayName(file)" />
				<span class="message-image-name">{{ displayName(file) }}</span>
			</button>
			<a
				v-else-if="file.url"
				class="message-file"
				:href="file.url"
				target="_blank"
				rel="noopener noreferrer"
			>
				<span class="message-file-kind">{{ fileKindLabel(displayName(file)) }}</span>
				<span class="message-file-copy">
					<span class="message-file-name">{{ displayName(file) }}</span>
					<span class="message-file-action">Open file</span>
				</span>
			</a>
			<div v-else class="message-file">
				<span class="message-file-kind">{{ fileKindLabel(displayName(file)) }}</span>
				<span class="message-file-copy">
					<span class="message-file-name">{{ displayName(file) }}</span>
				</span>
			</div>
		</template>
		<FilePreviewLightbox
			:open="!!preview"
			:src="preview?.url || ''"
			:title="preview ? displayName(preview) : ''"
			:href="preview?.url || ''"
			@close="preview = null"
		/>
	</div>
</template>

<script setup>
import { ref } from "vue";
import FilePreviewLightbox from "@/components/chat/FilePreviewLightbox.vue";
import { fileKindLabel, isImageFile } from "@/composables/fileKind";

defineProps({
	files: { type: Array, default: () => [] },
});

const preview = ref(null);

function displayName(file) {
	return file.name || file.file_name || "Attachment";
}

function isImage(file) {
	return isImageFile(displayName(file), file.type || "");
}

function openPreview(file) {
	preview.value = file;
}
</script>

<style scoped>
.message-files {
	display: flex;
	flex-wrap: wrap;
	gap: 0.5rem;
	margin-bottom: 0.6rem;
}

.message-image {
	display: flex;
	flex-direction: column;
	width: 148px;
	padding: 0;
	overflow: hidden;
	border: 1px solid var(--lumen-border);
	border-radius: 0.75rem;
	background: var(--lumen-surface);
	cursor: pointer;
	text-align: left;
}

.message-image img {
	display: block;
	width: 100%;
	height: 96px;
	object-fit: cover;
	background: var(--lumen-subtle);
}

.message-image-name {
	padding: 0.4rem 0.55rem 0.5rem;
	overflow: hidden;
	text-overflow: ellipsis;
	white-space: nowrap;
	font-size: 0.72rem;
	color: var(--lumen-text-secondary);
}

.message-file {
	display: inline-flex;
	align-items: center;
	gap: 0.6rem;
	min-width: 0;
	max-width: 240px;
	padding: 0.5rem 0.65rem;
	border: 1px solid var(--lumen-border);
	border-radius: 0.75rem;
	background: var(--lumen-surface);
	color: inherit;
	text-decoration: none;
}

.message-file-kind {
	display: inline-flex;
	align-items: center;
	justify-content: center;
	min-width: 2.4rem;
	height: 2.1rem;
	padding: 0 0.35rem;
	border-radius: 0.5rem;
	background: var(--lumen-accent-soft);
	color: var(--lumen-accent);
	font-size: 0.65rem;
	font-weight: 700;
	letter-spacing: 0.02em;
}

.message-file-copy {
	display: flex;
	flex-direction: column;
	min-width: 0;
}

.message-file-name {
	overflow: hidden;
	text-overflow: ellipsis;
	white-space: nowrap;
	font-size: 0.78rem;
	font-weight: 600;
	color: var(--lumen-text);
}

.message-file-action {
	font-size: 0.68rem;
	color: var(--lumen-text-muted);
}
</style>
