<template>
	<div class="access-denied-screen">
		<div class="access-denied-content">
			<div class="access-icon">
				<svg width="48" height="48" fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path
						stroke-linecap="round"
						stroke-linejoin="round"
						stroke-width="1.5"
						d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"
					/>
				</svg>
			</div>
			<template v-if="reasonCode === 'lumen_disabled'">
				<h2 class="access-title">Lumen Chat is off for this user</h2>
				<p class="access-description">
					Lumen Chat is turned off on your user record, so Lumen cannot work with this
					site for you. Ask a system administrator to turn it back on.
				</p>
				<div class="access-hint">
					An admin can tick <strong>Enable Lumen Chat</strong> on your User record
				</div>
			</template>
			<template v-else>
				<h2 class="access-title">Lumen Chat is unavailable</h2>
				<p class="access-description">
					You are signed in, but Lumen Chat is not available for this account. Ask a
					system administrator to enable Lumen Chat for you.
				</p>
				<div class="access-hint">
					An admin can enable it from <strong>Lumen Settings</strong>
				</div>
			</template>
		</div>
	</div>
</template>

<script setup>
defineProps({
	// "lumen_disabled" when Enable Lumen Chat is off for this user;
	// null when Lumen Chat is otherwise unavailable.
	reasonCode: { type: String, default: null },
});
</script>

<style scoped>
.access-denied-screen {
	display: flex;
	align-items: center;
	justify-content: center;
	min-height: 100%;
	padding: 2rem;
}

.access-denied-content {
	display: flex;
	flex-direction: column;
	align-items: center;
	text-align: center;
	max-width: 400px;
	gap: 1rem;
}

.access-icon {
	color: var(--lumen-text-muted);
	opacity: 0.6;
}

.access-title {
	font-size: 1.5rem;
	font-weight: 700;
	color: var(--lumen-text);
	margin: 0;
}

.access-description {
	font-size: 0.9375rem;
	color: var(--lumen-text-muted);
	line-height: 1.6;
	margin: 0;
}

.access-hint {
	font-size: 0.8125rem;
	color: var(--lumen-text-muted);
	background: var(--lumen-surface);
	border: 1px solid var(--lumen-border);
	border-radius: 0.5rem;
	padding: 0.75rem 1.25rem;
}

.access-hint strong {
	color: var(--lumen-text);
}

/* Responsive */
@media (max-width: 640px) {
	.access-denied-screen {
		padding: 1.5rem;
	}

	.access-title {
		font-size: 1.25rem;
	}
}
</style>
