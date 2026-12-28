<template>
	<div v-if="store.isOpen" class="support-overlay" @click.self="onClose">
		<div class="support-modal" role="dialog" aria-modal="true" aria-label="Send feedback">
			<header class="modal-head">
				<h2>Send feedback</h2>
				<button type="button" class="close" aria-label="Close" @click="onClose">×</button>
			</header>

			<template v-if="!confirmation">
				<FeedbackForm
					:submitting="submitting"
					@submit="onSubmitFeedback" @cancel="onClose" />
			</template>

			<SupportConfirmation v-else
				:title="confirmation.title"
				@done="onClose" />
		</div>
	</div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { api } from "@/api/client";
import { useToast } from "@/composables/useToast";
import { collectEnvironment, loadServerEnvironment } from "@/utils/collectEnvironment";
import { useSupportStore } from "@/stores/supportStore";
import { useModelStore } from "@/stores/modelStore";
import FeedbackForm from "./support/FeedbackForm.vue";
import SupportConfirmation from "./support/SupportConfirmation.vue";

const store = useSupportStore();
onMounted(store.registerHost);
onUnmounted(store.unregisterHost);
const toast = useToast();
const modelStore = useModelStore();

const submitting = ref(false);
const confirmation = ref(null);

const serverEnvironment = ref({});

const environment = computed(() =>
	collectEnvironment(serverEnvironment.value, {
		model: modelStore.currentModelId || "unknown",
	})
);

// Versions cost a round-trip, so pay for it only once the user opens the modal.
watch(
	() => store.isOpen,
	(open) => {
		if (open) {
			loadServerEnvironment().then((env) => {
				serverEnvironment.value = env || {};
			});
		}
	},
	{ immediate: true }
);

function onClose() {
	confirmation.value = null;
	submitting.value = false;
	store.close();
}

async function onSubmitFeedback(payload) {
	submitting.value = true;
	try {
		await api.support.submitFeedback({
			rating: payload.rating,
			comment: payload.comment,
			category: payload.category,
			environment: environment.value,
		});
		confirmation.value = {
			title: "Thanks for your feedback",
			ticketId: null,
		};
	} catch (err) {
		toast.showError(err?.message || "Couldn't submit your feedback. Please try again.");
	} finally {
		submitting.value = false;
	}
}
</script>

<style scoped>
.support-overlay {
	position: fixed; inset: 0; background: rgba(16, 24, 40, 0.5);
	display: flex; align-items: center; justify-content: center; z-index: 1000;
}
.support-modal {
	background: var(--lumen-surface); color: var(--lumen-text); border: 1px solid var(--lumen-border);
	border-radius: var(--lumen-radius-xl); width: min(520px, 92vw);
	max-height: 88vh; overflow-y: auto; padding: 1.25rem; box-shadow: 0 20px 48px rgba(0, 0, 0, 0.25);
}
.modal-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 1rem; }
.modal-head h2 { margin: 0; font-size: 1.1rem; color: var(--lumen-text); }
.close { background: none; border: none; font-size: 1.5rem; cursor: pointer; line-height: 1; color: var(--lumen-text-muted); }
.close:hover { color: var(--lumen-text); }
.mode-toggle { display: flex; gap: 0.25rem; background: var(--lumen-subtle); padding: 0.25rem; border-radius: var(--lumen-radius-md); margin-bottom: 1rem; }
.mode-toggle button { flex: 1; padding: 0.4rem; border: none; background: none; border-radius: var(--lumen-radius-sm); cursor: pointer; font: inherit; color: var(--lumen-text-secondary); }
.mode-toggle button.active { background: var(--lumen-surface); color: var(--lumen-text); font-weight: 600; box-shadow: 0 1px 2px rgba(0, 0, 0, 0.12); }
</style>
