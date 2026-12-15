import { ref } from "vue";

/**
 * What this user did in this tab that Your Lumen counts but no list can tell: a prompt template they
 * used (not only pinned). A plain ref, so the Desk widget's chat can bump them without loading any store.
 */
export const templatesUsed = ref(0);

/** A prompt template rendered into the ask box: the user picked it to ask its question. */
export function noteTemplateUsed() {
	templatesUsed.value += 1;
}
