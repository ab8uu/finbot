// Query keys used by more than one feature. A feature that changes the account
// (confirming an email, say) invalidates the key another feature reads.

/** The signed-in user's own account, as GET /profile returns it. */
export const PROFILE_QUERY_KEY = ['profile'] as const;
