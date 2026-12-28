<template>
	<div class="app-layout" :class="{ 'onboarding-mode': isOnboarding }">
		<!-- Navigation Sidebar (hidden during onboarding). Owns its own mobile
		     drawer, scrim, and scroll-lock. -->
		<NavigationSidebar
			v-if="!isOnboarding"
			:sessions="sortedSessions"
			:archived-sessions="archivedSessions"
			:active-session-id="currentSessionId"
			:collapsed="sidebarCollapsed"
			:loading="isLoading"
			@session-selected="handleSessionSelect"
			@new-chat="handleNewChat"
			@delete-session="handleDeleteSession"
			@continue-archived="handleContinueArchived"
			@load-archived="chatStore.loadArchivedSessions()"
			@toggle-sidebar="sidebarCollapsed = !sidebarCollapsed"
		/>

		<!-- Main Content Area -->
		<main class="main-content">
			<!-- Top Bar stays on the welcome home so navigation, theme, and display controls remain reachable. -->
			<TopBar
				v-if="!isOnboarding"
				:title="currentChatTitle"
				:project="topBarProject"
				:rename-value="chatRenameSeed(currentSession)"
				:renamable="!!currentSession && !route.params.projectId"
				@rename="renameCurrentChat"
				:show-actions="registrationStatus === 'ready' && isUserSetupComplete"
				@toggle-sidebar="sidebarCollapsed = !sidebarCollapsed"
			>
				<template #actions>
					<ChatSearch
						v-if="currentSessionId && messages.length && !route.params.projectId"
						:session-id="currentSessionId"
						@jump="jumpToMessage"
					/>
				</template>
			</TopBar>

			<ProjectPage v-if="route.params.projectId" :project-id="route.params.projectId" />

			<!-- Chat area -->
			<template v-else>
			<div class="chat-shell" :style="readWidthStyle">
			<div
				class="chat-area"
				@dragenter="fileDrop.onDragEnter"
				@dragover="fileDrop.onDragOver"
				@dragleave="fileDrop.onDragLeave"
				@drop="fileDrop.onDrop"
			>
				<FileDropOverlay v-if="fileDrop.isDragging" />
				<!-- Connection + error banners -->
				<ConnectionBanners
					:connection-visible="connectionVisible"
					:socket-error="socketError"
					:error="error"
					:error-code="chatStore.errorCode"
					:is-admin="isAdmin"
					@retry="retryConnection"
					@dismiss-error="chatStore.clearError()"
				/>

				<!-- Messages / onboarding stages / welcome screen -->
				<div class="messages-container" ref="messagesContainer">
					<button
						v-if="chatStore.hasOlderMessages && messages.length"
						type="button"
						class="load-earlier"
						data-test="load-earlier"
						:disabled="chatStore.isLoadingOlder"
						@click="loadEarlier"
					>
						{{ chatStore.isLoadingOlder ? __("Loading…") : __("Load earlier messages") }}
					</button>
					<ChatStagePicker
						:registration-status="registrationStatus"
						:access-reason-code="accessReasonCode"
						:is-admin="isAdmin"
						:is-user-setup-complete="isUserSetupComplete"
						:privacy-consent-complete="privacyConsentComplete"
						:messages="messages"
						:is-loading="isLoading"
						:is-streaming="isStreaming"
						:is-resuming="chatStore.isSubmittingInterrupts"
						@feature-tour-complete="handleFeatureTourComplete"
						@suggestion="handleSuggestion"
						@navigate="handleNavigate"
						@open-session="handleSessionSelect"
						@toggle-block="handleToggleBlock"
						@approve="handleApprovalResponse"
						@reject="handleApprovalResponse"
						@continue="handleContinueResponse"
						@retry="chatStore.retryTurn"
						@continue-turn="sendOrKeep(__('Continue'))"
						@new-chat-with-summary="handleCarryOver"
						@unqueue="handleUnqueue"
					>
						<template #composer>
							<InputArea v-if="composerInHero" v-bind="composerBindings" />
						</template>
					</ChatStagePicker>
				</div>

				<transition name="fade">
					<button
						v-if="!isFollowing && isStreaming"
						class="latest-pill"
						@click="resumeFollow"
					>
						↓ Latest · streaming
					</button>
				</transition>

				<!-- Input Area - bottom dock once a conversation exists -->
				<InputArea
					v-if="
						registrationStatus === 'ready' &&
						isUserSetupComplete &&
						privacyConsentComplete &&
						!composerInHero
					"
					v-bind="composerBindings"
					class="composer-dock-enter"
				/>
			</div>

			<PageDock
				:messages="messages"
				:session-id="currentSessionId"
				:can-share="isAdmin"
				:user="user || ''"
				@share="prefillComposer"
			/>

			</div>
			</template>
		</main>

		<!-- Template Browser Modal -->
		<TemplateBrowserModal
			:is-open="showTemplateBrowser"
			@close="closeTemplateBrowser"
			@use-template="useTemplate"
		/>

		<!-- Parameter Modal -->
		<ParameterModal
			:is-open="showParameterModal"
			:template="selectedTemplate"
			@close="closeParameterModal"
			@submit="submitParameters"
		/>

		<!-- Help & Feedback modal (self-gates on supportStore.isOpen) -->
		<SupportModal />
	</div>
</template>

<script setup>
import { ref, computed, watch, nextTick, defineAsyncComponent, reactive } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useChatStore } from "@/stores/chatStore";
import { useUserStore } from "@/stores/userStore";
import { useModelStore } from "@/stores/modelStore";
import { useSuggestionStore } from "@/stores/suggestionStore";
import { useDiscoveryStore } from "@/stores/discoveryStore";
import { resolveComposerRoute } from "@/stores/chat/composerRouting";
import { resolutionFor } from "@/stores/chat/interactionRegime";
import { useToast } from "@/composables/useToast";
import { __ } from "@/utils/i18n";
import { storeToRefs } from "pinia";
import NavigationSidebar from "@/components/layout/NavigationSidebar.vue";
import TopBar from "@/components/layout/TopBar.vue";
import { chatDisplayTitle, chatRenameSeed } from "@/utils/chatTitle";
import ProjectPage from "@/components/projects/ProjectPage.vue";
import { useConversationsStore } from "@/stores/conversationsStore";
import { useProjectsStore } from "@/stores/projectsStore";
import InputArea from "@/components/chat/InputArea.vue";
import FileDropOverlay from "@/components/chat/FileDropOverlay.vue";
import { useFileDrop } from "@/composables/useComposerFileDrop";
import ConnectionBanners from "@/components/chat/ConnectionBanners.vue";
import ChatStagePicker from "@/components/chat/ChatStagePicker.vue";
import ChatSearch from "@/components/chat/ChatSearch.vue";
import SupportModal from "@/components/support/SupportModal.vue";

// Modals + nudge only render on user action — lazy keeps them out of the
// initial chat bundle.
const TemplateBrowserModal = defineAsyncComponent(
	() => import("@/components/templates/TemplateBrowserModal.vue"),
);
const ParameterModal = defineAsyncComponent(
	() => import("@/components/templates/ParameterModal.vue"),
);
import { useStreaming, reconnectSocket } from "@/composables/useStreaming";
import { useAutoScroll } from "@/composables/useAutoScroll";
import { useTemplateExecution } from "@/composables/useTemplateExecution";
import { usePromptFromRoute } from "@/composables/usePromptFromRoute";
import { useSupportFromRoute } from "@/composables/useSupportFromRoute";
import { useSupportStore } from "@/stores/supportStore";
import { useChatViewInit } from "@/composables/useChatViewInit";
import { useMessageFileUpload } from "@/composables/useMessageFileUpload";
import { carryChatOver } from "@/composables/carryChatOver";
import { useChatSessionActions } from "@/composables/useChatSessionActions";
import { useComposerFocus } from "@/composables/useComposerFocus";
import PageDock from "@/components/chat/pages/PageDock.vue";
import { isNarrow, usePagePanel } from "@/composables/usePagePanel";
import { logger } from "@/utils/logger";
import { usePreferences } from "@/composables/usePreferences";
import { resolveReadWidth } from "@/utils/chatWidth";

useComposerFocus();

const route = useRoute();
const router = useRouter();
const chatStore = useChatStore();
const userStore = useUserStore();
const conversationsStore = useConversationsStore();
const projectsStore = useProjectsStore();
const modelStore = useModelStore();
// Files dragged anywhere on the chat go to the composer (reactive: the template reads isDragging).
const fileDrop = reactive(useFileDrop());
const suggestionStore = useSuggestionStore();
const { showError } = useToast();

function renameCurrentChat(title) {
	conversationsStore
		.renameSession(currentSessionId.value, title)
		.catch((err) => showError(err?.message || __("Something went wrong")));
}

const {
	currentSessionId,
	currentProjectId,
	messages,
	isLoading,
	isStreaming,
	sortedSessions,
	currentSession,
	socketError,
	connectionVisible,
	error,
	archivedSessions,
} = storeToRefs(chatStore);

const {
	registrationStatus,
	accessReasonCode,
	isAdmin,
	isUserSetupComplete,
	userAuthStatus,
	privacyConsentComplete,
	user,
} = storeToRefs(userStore);

// Initialize streaming listener for realtime events
useStreaming();

function retryConnection() {
	chatStore.clearSocketError();
	reconnectSocket();
}

const sidebarCollapsed = ref(false);
const messagesContainer = ref(null);
const currentContext = ref(null);

// Template execution flow (browser modal + parameter modal + rendered prompt)
const {
	showTemplateBrowser,
	showParameterModal,
	selectedTemplate,
	pendingPrompt,
	openTemplateBrowser,
	closeTemplateBrowser,
	useTemplate,
	submitParameters,
	closeParameterModal,
} = useTemplateExecution();

// Home's "Prompt templates" card: "Give it a try" opens the same template browser as the + menu.
watch(
	() => useDiscoveryStore().templatesRequested,
	() => openTemplateBrowser()
);

usePromptFromRoute({
	route,
	router,
	pendingPrompt,
	isNewChat: () => !route.params.sessionId && messages.value.length === 0,
	// On a phone the page would cover the composer the prompt waits in, as PagesView's share says.
	openPage: (name) => {
		if (!isNarrow()) usePagePanel().open(name);
	},
});

useSupportFromRoute({ route, router, supportStore: useSupportStore() });

// File pre-upload flow (matches widget — upload on select, attach on send)
const { handleFileUpload, consumeUploadedFiles } = useMessageFileUpload();

// True during onboarding screens (registration, user setup, feature tour) — hides sidebar & topbar
const isOnboarding = computed(() => {
	if (registrationStatus.value === "no_role") return true;
	if (registrationStatus.value === "checking") return true;
	if (
		registrationStatus.value === "ready" &&
		isUserSetupComplete.value &&
		!privacyConsentComplete.value
	)
		return true;
	return false;
});

const topBarProject = computed(() =>
	currentProjectId.value && !route.params.projectId
		? {
				name: currentProjectId.value,
				title:
					projectsStore.byId(currentProjectId.value)?.title ||
					currentSession.value?.project_title ||
					"",
			}
		: null
);

const currentChatTitle = computed(() => {
	if (route.params.projectId) return projectsStore.byId(route.params.projectId)?.title || __("Project");
	return chatDisplayTitle(currentSession.value, messages.value.length > 0);
});

const { openName: openPageName } = usePagePanel();
const pageOpen = computed(() => Boolean(openPageName.value));
// The sidebar folds while a page is open on a desktop, so the chat keeps a readable column, and
// unfolds on close only if the page folded it.
let pageFoldedSidebar = false;
watch(pageOpen, (open) => {
	if (open && !sidebarCollapsed.value && window.matchMedia?.("(min-width: 1024px)").matches) {
		sidebarCollapsed.value = true;
		pageFoldedSidebar = true;
	} else if (!open && pageFoldedSidebar) {
		sidebarCollapsed.value = false;
		pageFoldedSidebar = false;
	}
});
const { preferences } = usePreferences();
const readWidthStyle = computed(() => ({
	"--lumen-read-width": resolveReadWidth(preferences.chatWidth),
}));

// Share… puts its request in the composer to send; clearing first lets the same text land again.
function prefillComposer(text) {
	pendingPrompt.value = "";
	nextTick(() => (pendingPrompt.value = text));
}

// Mount-time initialization + route watcher (sessions hydrate, suggestions/models,
// widget handoff, billing deep-link). Extracted for clarity — see composable.
useChatViewInit(
	{ chatStore, userStore, modelStore, suggestionStore },
	{ route, router },
	{ registrationStatus, isUserSetupComplete },
	{ onFirstMessage: (text) => sendOrKeep(text), onFirstDraft: (text) => prefillComposer(text) }
);

// Auto-scroll to bottom on new messages / streaming chunks
const { isFollowing, scrollToBottom } = useAutoScroll(messagesContainer, messages, isStreaming);

// Prepending keeps the reader on the same line.
async function loadEarlier() {
	const el = messagesContainer.value;
	const fromBottom = el ? el.scrollHeight - el.scrollTop : 0;
	const added = await chatStore.loadOlderMessages();
	await nextTick();
	if (el && added) el.scrollTop = el.scrollHeight - fromBottom;
}

// A match can be older than what is loaded, so page back until its row is here.
async function jumpToMessage(name) {
	isFollowing.value = false;
	const indexOf = () => messages.value.findIndex((m) => m.name === name);
	while (indexOf() < 0 && chatStore.hasOlderMessages) {
		if (!(await chatStore.loadOlderMessages())) break;
	}
	await nextTick();
	const el = messagesContainer.value?.querySelector(`[data-turn-index="${indexOf()}"]`);
	if (!el) return;
	el.scrollIntoView({ block: "start" });
	el.classList.add("lumen-jump-flash");
	setTimeout(() => el.classList.remove("lumen-jump-flash"), 1500);
}

function resumeFollow() {
	isFollowing.value = true;
	scrollToBottom();
}

// --- Handlers ---

async function handleFeatureTourComplete(payload) {
	// Only treat the tour as done in-session when consent actually saved. If it
	// failed, leave the flag unset so the tour reappears to retry — matching the
	// server, which likewise did not set privacy_consent_complete on failure.
	if (payload?.consentSaved !== false) {
		userStore.privacyConsentComplete = true;
	}
	if (payload?.seedPrompt) {
		pendingPrompt.value = payload.seedPrompt;
	}
	// Fresh-from-onboarding users often hit empty lists (models, sidebar menus
	// gated by capabilities, etc.) because the initial fetches ran before Lumen Chat
	// had fully provisioned the subscription. Re-fetch everything now that
	// the tour is done and the tenant is guaranteed to be ready.
	await userStore.loadCapabilities();
	chatStore.loadSessions();
	suggestionStore.loadSuggestions({}, { force: true });
	setTimeout(() => modelStore.loadModels(), 500);
}

function handleNavigate(target) {
	router.push(target);
}

function handleCarryOver() {
	return carryChatOver(chatStore.currentSessionId, (sessionId) => {
		router.push(`/chat/${sessionId}`);
		chatStore.loadSessions();
	});
}

async function handleNewChat() {
	const sessionId = await chatStore.createSession();
	if (sessionId) {
		router.push(`/chat/${sessionId}`);
	}
}

// Session lifecycle — select, delete (recurses into handleNewChat when list empties),
// continue-archived. Extracted to keep ChatView under its size budget.
const { handleSessionSelect, handleDeleteSession, handleContinueArchived } = useChatSessionActions(
	{ chatStore, route, router, handleNewChat }
);

// One InputArea instance: hero slot on the empty state, bottom dock in a
// conversation. The swap happens at first send, when the draft is empty, so
// component re-creation is harmless (spec §4).
const composerInHero = computed(
	() =>
		messages.value.length === 0 &&
		!isLoading.value &&
		registrationStatus.value === "ready" &&
		isUserSetupComplete.value &&
		privacyConsentComplete.value
);

// Shared bindings so hero and dock are guaranteed identical. camelCase on*
// keys are treated as listeners by v-bind.
const composerBindings = computed(() => ({
	isStreaming: isStreaming.value,
	interactionMode: chatStore.pendingInteractionBlock?.regime || null,
	context: currentContext.value,
	initialMessage: pendingPrompt.value,
	onSend: handleSendMessage,
	onFileUpload: handleFileUpload,
	onAbort: handleAbortStream,
	onPickTemplate: useTemplate,
	onBrowseTemplates: openTemplateBrowser,
}));

async function handleSendMessage({ message, files = [] }) {
	pendingPrompt.value = "";
	const route = resolveComposerRoute({
		isStreaming: isStreaming.value,
		pendingInteraction: chatStore.pendingInteractionBlock,
		hasFiles: files.length > 0,
	});
	if (route === "answer") {
		await chatStore.answerPendingQuestion(message);
		return;
	}
	if (route === "abort-then-send") {
		await chatStore.abortPendingInteraction();
	}
	const modelId = modelStore.currentModelId;
	const uploaded = await consumeUploadedFiles(files);
	// Abandoning a card means "send this now" — isStreaming can still read true
	// at this point (see chatStore.sendMessage), so route the same signal that
	// picked this branch straight through rather than letting it get queued.
	await chatStore.sendMessage(message, uploaded, currentContext.value, modelId, {
		skipQueue: route === "abort-then-send",
	});
}

function handleAbortStream() {
	chatStore.abortStream();
}

function handleSuggestion(suggestion) {
	sendOrKeep(suggestion);
}

function handleToggleBlock(messageIndex, blockId) {
	chatStore.toggleBlockExpansion(messageIndex, blockId);
}

// HITL approval/rejection handler.
// Delegates to chatStore.submitInterruptDecision which records the user's
// decision on this card and batches the actual resume_interrupt HTTP call
// until every pending interaction card on this turn has been decided. See
// the action in chatStore.js for why batching is required.
async function handleApprovalResponse(blockId, responses) {
	if (!responses?.length) return;

	const firstResponse = responses[0].response;

	await chatStore.submitInterruptDecision({
		blockId,
		resolution: resolutionFor(firstResponse),
		userResponse: firstResponse,
		response: firstResponse,
	});
}

// Text that never sat in the composer (a suggestion, a project's first message) waits there when held.
function sendOrKeep(text) {
	handleSendMessage({ message: text, files: [] });
}

function handleContinueResponse(messageId) {
	chatStore.continueMessage(messageId);
}

function handleUnqueue(queueId) {
	chatStore.unqueueMessage(queueId);
}
</script>

<style scoped>
.app-layout {
	display: flex;
	height: 100%;
	min-height: 0;
	overflow: hidden;
	background-color: var(--lumen-bg);
}

.main-content {
	flex: 1;
	display: flex;
	flex-direction: column;
	min-width: 0;
	min-height: 0;
	overflow: hidden;
}

.chat-area {
	position: relative;
	flex: 1;
	display: flex;
	flex-direction: column;
	min-width: 0;
	min-height: 0;
	overflow: hidden;
}

.messages-container {
	flex: 1;
	min-height: 0;
	overflow-y: auto;
	-webkit-overflow-scrolling: touch;
	scrollbar-width: thin;
	scrollbar-color: var(--lumen-border) transparent;
}

.messages-container::-webkit-scrollbar {
	width: 6px;
}

.messages-container::-webkit-scrollbar-track {
	background: transparent;
}

.messages-container::-webkit-scrollbar-thumb {
	background-color: var(--lumen-border);
	border-radius: 3px;
}

.messages-container::-webkit-scrollbar-thumb:hover {
	background-color: var(--lumen-text-muted);
}

.load-earlier {
	display: block;
	margin: 12px auto 0;
	padding: 6px 16px;
	font-size: 12px;
	font-weight: 500;
	color: var(--lumen-text-secondary);
	background: var(--lumen-surface);
	border: 1px solid var(--lumen-border);
	border-radius: 999px;
	cursor: pointer;
}

.latest-pill {
	position: absolute;
	left: 50%;
	transform: translateX(-50%);
	bottom: 132px;
	z-index: 15;
	font-size: 12px;
	font-weight: 500;
	color: var(--lumen-text-secondary);
	background: var(--lumen-surface);
	border: 1px solid var(--lumen-border);
	border-radius: 999px;
	padding: 7px 16px;
	box-shadow: 0 1px 3px rgb(0 0 0 / 0.05);
	cursor: pointer;
}
.fade-enter-active, .fade-leave-active { transition: opacity 0.15s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }

/* At <1024 the sidebar is a fixed off-canvas drawer. Keep the shell as a
   column flex so .messages-container still gets a bounded height and can
   scroll. Switching to display:block used to let the transcript grow past
   the viewport while ancestors clipped it — the thread looked frozen.
   min-height: 0 on the column is set on the base rules so tablet *tab mode*
   (768–1279, including iPad landscape at 1024) can scroll too — not only phones. */
@media (max-width: 1023px) {
	.app-layout {
		position: relative;
	}
	.main-content,
	.chat-shell,
	.chat-area {
		width: 100%;
	}
	/* App shell already has padding-bottom: env(safe-area-inset-bottom). The
	   dock repeating that inset left a home-indicator-sized gap under the
	   textarea. Keep a short breath so it sits on the bottom, not in it. */
	.chat-area > .composer-dock-enter :deep(.input-area-container) {
		padding-bottom: 0.5rem;
	}
}

/* Let the chat column shrink below its content's intrinsic width on phones so
   long cards/titles wrap instead of forcing a horizontal page scroll. */
@media (max-width: 767px) {
	.chat-shell,
	.chat-area,
	.main-content {
		min-width: 0;
	}
}

.chat-shell {
	position: relative; /* anchors the page dock beside .chat-area */
	display: flex;
	flex-direction: row;
	align-items: stretch;
	flex: 1;
	min-height: 0;
	min-width: 0;
	overflow: hidden;
}
.chat-shell > * {
	min-height: 0;
}
/* Reading column stays calm at ~720px and re-centers when no rail is shown.
   Targets ChatInterface's real root (.lumen-chat-doc) — the messages-container's
   reading column — so it stays capped and centered with or without the rail. */
.messages-container :deep(.lumen-chat-doc) {
	max-width: var(--lumen-read-width, 720px);
	margin-inline: auto;
	width: 100%;
}
/* Dock the composer to the same reading width as the message column so the
   input box lines up with the conversation instead of overhanging it. The
   hero (welcome-screen) composer keeps its own wider column. */
.chat-area > .composer-dock-enter :deep(.input-column) {
	/* Less the column's own side padding, so both edges match the message cards. */
	max-width: calc(var(--lumen-read-width, 720px) - 2 * var(--lumen-read-pad-x, 24px));
}
.composer-dock-enter {
	flex-shrink: 0;
	animation: composer-dock-fade 0.2s ease;
}
@keyframes composer-dock-fade {
	from { opacity: 0; transform: translateY(8px); }
	to { opacity: 1; transform: translateY(0); }
}
</style>
