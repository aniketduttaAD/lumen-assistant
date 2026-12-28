<template>
	<div
		class="widget-panel"
		@click.capture="interceptDeskLinks"
		@dragenter="fileDrop.onDragEnter"
		@dragover="fileDrop.onDragOver"
		@dragleave="fileDrop.onDragLeave"
		@drop="fileDrop.onDrop"
	>
		<FileDropOverlay v-if="fileDrop.isDragging" />
		<header class="wp-header">
			<span class="wp-brand">Lumen</span>
			<div class="wp-actions">
				<button
					type="button"
					data-test="new-chat"
					:title="t('New chat')"
					:aria-label="t('New chat')"
					:disabled="!canStartNewChat"
					@click="newChat"
				>
					<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
						<line x1="12" y1="5" x2="12" y2="19" />
						<line x1="5" y1="12" x2="19" y2="12" />
					</svg>
				</button>
				<button
					type="button"
					data-test="expand"
					:title="t('Open Lumen Chat')"
					:aria-label="t('Open Lumen Chat')"
					@click="expand"
				>
					<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
						<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
						<polyline points="15 3 21 3 21 9" />
						<line x1="10" y1="14" x2="21" y2="3" />
					</svg>
				</button>
				<button
					type="button"
					data-test="close"
					:title="t('Close')"
					:aria-label="t('Close')"
					@click="bridge.emit('close')"
				>
					<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
						<line x1="18" y1="6" x2="6" y2="18" />
						<line x1="6" y1="6" x2="18" y2="18" />
					</svg>
				</button>
			</div>
		</header>
		<!-- Lumen Chat's notification host: it polls notifications (Spotlight reads them too) and
		     shows outage and high-priority banners inside the panel, never on the Desk page. -->
		<NotificationHost />
		<ConnectionBanners
			:connection-visible="chatStore.connectionVisible"
			:socket-error="chatStore.socketError"
			:error="chatStore.error"
			:error-code="chatStore.errorCode"
			:is-admin="userStore.isAdmin"
			@retry="retryConnection"
			@dismiss-error="chatStore.clearError()"
		/>
		<div ref="scroller" class="wp-messages">
			<SpotlightHost inline />
			<WidgetWelcome
				v-if="chatStore.messages.length === 0"
				@suggestion="(text) => onSend({ message: text })"
				@open-session="openSession"
			/>
			<ChatInterface
				v-else
				:messages="chatStore.messages"
				:is-streaming="chatStore.isStreaming"
				:is-resuming="chatStore.isSubmittingInterrupts"
				@toggle-block="chatStore.toggleBlockExpansion"
				@approve="onDecision"
				@reject="onDecision"
				@continue="chatStore.continueMessage"
				@retry="chatStore.retryTurn"
				@continue-turn="onSend({ message: __('Continue') })"
				@new-chat-with-summary="carryChatOver(chatStore.currentSessionId, openSession)"
				@unqueue="chatStore.unqueueMessage"
				@suggest="(text) => onSend({ message: text })"
			/>
			<BrowserToolConfirm
				v-for="c in confirms"
				:key="c.id"
				:request="c.request"
				@decide="(decision) => settleConfirm(c, decision)"
			/>
		</div>
		<WidgetPlanStrip
			:key="latestTurn.index"
			:plan="latestTurn.plan"
			:live="latestTurn.live"
			:stopped="latestTurn.stopped"
			:waiting-on="latestTurn.waitingOn"
			:activity="chatStore.taskActivity"
			:latest-activity-id="chatStore.lastActivityTaskId"
		/>
		<InputArea
			:is-streaming="chatStore.isStreaming"
			:interaction-mode="chatStore.pendingInteractionBlock?.regime || null"
			:placeholder="composerPlaceholder"
			@send="onSend"
			@file-upload="handleFileUpload"
			@abort="chatStore.abortStream"
		/>
		<CreditMeter />
	</div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref } from "vue";
import { useChatStore } from "@/stores/chatStore";
import { useUserStore } from "@/stores/userStore";
import { useModelStore } from "@/stores/modelStore";
import { useSpotlightStore } from "@/stores/spotlightStore";
import { resolveComposerRoute } from "@/stores/chat/composerRouting";
import { resolutionFor } from "@/stores/chat/interactionRegime";
import { useMessageFileUpload } from "@/composables/useMessageFileUpload";
import { useAutoScroll } from "@/composables/useAutoScroll";
import { reconnectSocket } from "@/composables/useStreaming";
import ChatInterface from "@/components/chat/ChatInterface.vue";
import FileDropOverlay from "@/components/chat/FileDropOverlay.vue";
import { useFileDrop } from "@/composables/useComposerFileDrop";
import InputArea from "@/components/chat/InputArea.vue";
import ConnectionBanners from "@/components/chat/ConnectionBanners.vue";
import CreditMeter from "@/components/chat/CreditMeter.vue";
import WidgetWelcome from "./WidgetWelcome.vue";
import BrowserToolConfirm from "./BrowserToolConfirm.vue";
import WidgetPlanStrip from "./WidgetPlanStrip.vue";
import { bridge } from "../bridge.js";
import { getHost } from "../host/index.js";
import { usePageContext } from "../usePageContext.js";
import { handOffToFullPage } from "../desk/session.js";
import { carryChatOver } from "@/composables/carryChatOver";
import { isBlocked } from "../desk/quotaGate.js";
import { confirms, settleConfirm } from "./confirmQueue.js";
import { t } from "./i18n.js";
import { __ } from "@/utils/i18n";
import { deskRouteFor } from "./deskLinks.js";
import { isStoppedTurn, turnWaitingOn } from "@/utils/turnState";
import SpotlightHost from "@/components/spotlight/SpotlightHost.vue";
import NotificationHost from "@/components/notifications/NotificationHost.vue";

const chatStore = useChatStore();
const modelStore = useModelStore();
const userStore = useUserStore();
const spotlight = useSpotlightStore();
const { handleFileUpload, consumeUploadedFiles } = useMessageFileUpload();
// Files dragged anywhere on the chat go to the composer (reactive: the template reads isDragging).
const fileDrop = reactive(useFileDrop());
const scroller = ref(null);
useAutoScroll(
	scroller,
	computed(() => chatStore.messages),
	computed(() => chatStore.isStreaming)
);

// The plan strip follows the latest assistant turn, as Lumen Chat's Context Rail does. It is keyed by
// the turn's position so a new turn starts collapsed state afresh; a hydrated turn carries no
// isStreaming flag and so reads as finished.
const latestTurn = computed(() => {
	const list = chatStore.messages || [];
	for (let i = list.length - 1; i >= 0; i--) {
		const msg = list[i];
		if (msg?.role !== "assistant") continue;
		const plan = (msg.blocks || []).find((b) => b?.type === "plan") || null;
		return {
			index: i,
			plan,
			live: Boolean(msg.isStreaming),
			stopped: isStoppedTurn(msg),
			waitingOn: turnWaitingOn(msg.blocks, chatStore.isSubmittingInterrupts),
		};
	}
	return { index: -1, plan: null, live: false, stopped: false, waitingOn: "" };
});


const deskUser = () => getHost().user() || "";

// The boot payload lacks the admission flags the gate needs (credits_exhausted), so read the full status once.

// The widget boots without loadUser, so the quota status is what says whether this user is an admin.
const isAdmin = computed(() => userStore.isAdmin || Boolean(userStore.quotaInfo?.is_admin));

// Same routing as ChatView.handleSendMessage: answer a pending question, abandon a card, or send.
async function onSend({ message, files = [] }) {
	// Only an admin gets the Spotlight that explains a block; a member who is refused would just lose
	// their text, so theirs goes through and the server's own error shows inline.
	if (isBlocked(userStore.quotaInfo) && userStore.quotaInfo.is_admin) {
		spotlight.onQuotaExhausted();
		return;
	}
	const route = resolveComposerRoute({
		isStreaming: chatStore.isStreaming,
		pendingInteraction: chatStore.pendingInteractionBlock,
		hasFiles: files.length > 0,
	});
	if (route === "answer") {
		await chatStore.answerPendingQuestion(message);
		return;
	}
	if (route === "abort-then-send") await chatStore.abortPendingInteraction();
	const uploaded = await consumeUploadedFiles(files);
	const page = getHost().sendContext();
	await chatStore.sendMessage(message, uploaded, page ? JSON.stringify(page) : null, modelStore.currentModelId, {
		skipQueue: route === "abort-then-send",
	});
}

// Same mapping as ChatView.handleApprovalResponse.
async function onDecision(blockId, responses) {
	if (!responses?.length) return;
	const first = responses[0].response;
	await chatStore.submitInterruptDecision({
		blockId,
		resolution: resolutionFor(first),
		userResponse: first,
		response: first,
	});
}

function retryConnection() {
	chatStore.clearSocketError();
	reconnectSocket();
}
function expand() {
	handOffToFullPage(chatStore.currentSessionId || bridge.state.sessionId);
	bridge.emit("close");
	window.location.assign("/lumen");
}

// The composer names the document the user is looking at, and follows Desk navigation.
const { pageContext } = usePageContext();
const composerPlaceholder = computed(() =>
	pageContext.value.type === "Form" && pageContext.value.doctype
		? __("Ask about this {0}…", [__(pageContext.value.doctype)])
		: __("Ask anything…")
);

// Disabled while a reply is still arriving, so a half-written answer is never abandoned by accident.
const canStartNewChat = computed(
	() => chatStore.messages.length > 0 && !chatStore.isStreaming && !chatStore.isSubmittingInterrupts
);

// The welcome lists sessions it loaded earlier, which can predate the chat being left; reload it so
// that chat is offered to continue.
async function newChat() {
	if (await chatStore.createSession()) chatStore.loadSessions();
}

// The PanelApp watch on currentSessionId persists the choice and tells the launcher.
async function openSession(sessionId) {
	await chatStore.loadMessages(sessionId);
	chatStore.hydratePendingInterrupt(sessionId);
}

// Desk links in answers go through Desk's router: a full navigation would reload the page
// and lose the conversation. A modified click keeps its browser meaning (new tab).
function interceptDeskLinks(event) {
	if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
	const a = event.composedPath().find((el) => el.tagName === "A");
	const href = a && a.getAttribute("href");
	const route = deskRouteFor(href);
	if (!route) return;
	event.preventDefault();
	getHost().openDeskRoute(route, href);
}

// The launcher owns Ctrl+Shift+Space (it must work before this panel exists) and asks for the mic
// through the bridge: a flag for a request made before we mounted, an event for later ones.
function toggleMic() {
	bridge.state.micRequested = false;
	scroller.value?.getRootNode().querySelector(".mic-btn")?.click();
}
// The launcher emits "open" just before "mic"; the panel only becomes visible a tick later.
const onMicRequest = () => setTimeout(toggleMic, 0);
const stopMic = bridge.on("mic", onMicRequest);
onMounted(() => {
	if (bridge.state.micRequested) toggleMic();
	userStore.loadQuota();
});
onUnmounted(stopMic);
</script>

<style scoped>
.widget-panel {
	position: relative; /* the file drop overlay covers it */
	flex: 1;
	min-height: 0;
	display: flex;
	flex-direction: column;
}
.wp-header {
	display: flex;
	align-items: center;
	justify-content: space-between;
	padding: 10px 12px;
	border-bottom: 1px solid var(--lumen-border);
	background: var(--lumen-surface);
}
.wp-brand {
	font-family: var(--lumen-font-display);
	font-weight: 600;
	letter-spacing: 0.04em;
	color: var(--lumen-text);
}
.wp-actions {
	display: flex;
	gap: 4px;
}
.wp-actions button {
	width: 36px;
	height: 36px;
	border: none;
	border-radius: 6px;
	background: transparent;
	color: var(--lumen-text-secondary);
	display: inline-flex;
	align-items: center;
	justify-content: center;
	cursor: pointer;
}
.wp-actions svg {
	width: 16px;
	height: 16px;
}
.wp-actions button:hover:not(:disabled) {
	background: var(--lumen-accent-soft);
	color: var(--lumen-text);
}
.wp-actions button:disabled {
	opacity: 0.4;
	cursor: default;
}
/* Lumen Chat's composer is laid out for the SPA's wide page: its 64px gutters and the keyboard
   hint squeeze the toolbar pills under the right-hand group at 400px. */
:deep(.input-area-container) {
	padding: 12px 12px 14px;
}
:deep(.kbd-hint) {
	display: none;
}
.wp-messages {
	flex: 1;
	min-height: 0;
	overflow-y: auto;
	position: relative;
}
</style>
