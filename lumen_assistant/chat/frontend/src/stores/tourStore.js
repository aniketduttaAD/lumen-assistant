import { defineStore } from "pinia";
import { ref } from "vue";

export const LAST_TOUR_VERSION = "2.0";

const STORAGE_KEY = "lumen.lastSeenTourVersion";

function writeSeenVersion(v) {
	try {
		window.localStorage.setItem(STORAGE_KEY, v);
	} catch {
		// Best-effort. Storage can throw in private mode.
	}
}

// The home coach is the only tour left. isOpen stays false so Spotlight and the
// pulse card can keep waiting on it without a separate flag.
export const useTourStore = defineStore("tour", () => {
	const isOpen = ref(false);
	// The 3-stop "where things are" tour on Home (HomeCoachTour). Kept here, not in the discovery
	// store, so the Spotlight (shared with the Desk widget) can wait for it without pulling that in.
	const coachOpen = ref(false);

	function setCoachOpen(open) {
		coachOpen.value = !!open;
	}

	function open() {
		isOpen.value = true;
	}

	function close() {
		isOpen.value = false;
		writeSeenVersion(LAST_TOUR_VERSION);
	}

	function init() {
		writeSeenVersion(LAST_TOUR_VERSION);
	}

	return { isOpen, coachOpen, setCoachOpen, open, close, init };
});
