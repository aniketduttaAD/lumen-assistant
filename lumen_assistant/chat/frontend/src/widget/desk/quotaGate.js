/**
 * Should this turn be refused before it is sent? Gates on the server's `credits_exhausted`
 * (the daily token limit is spent). An absent answer never blocks: a stale bundle
 * meeting a newer server is routine, and "the server didn't say" is not "the server said no".
 */
export function isBlocked(status) {
	if (!status || status.is_unlimited) return false;
	return status.credits_exhausted === true;
}
