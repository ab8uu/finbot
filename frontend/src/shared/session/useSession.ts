import { useQuery } from '@tanstack/react-query';
import { useSyncExternalStore } from 'react';

import { refreshSession } from './sessionApi';
import { sessionStore, type SessionState } from './sessionStore';

export const RESTORE_SESSION_QUERY_KEY = ['session', 'restore'] as const;

/** The current session; components re-render when it starts, changes or ends. */
export function useSession(): SessionState {
  return useSyncExternalStore(sessionStore.subscribe, sessionStore.getSnapshot);
}

/**
 * Restore the session from the refresh cookie once per page load. Run as a
 * query so React's development double-mount shares one request instead of
 * spending the single-use refresh cookie twice.
 */
export function useRestoreSession(): { isRestoring: boolean } {
  const { isPending } = useQuery({
    queryKey: RESTORE_SESSION_QUERY_KEY,
    queryFn: refreshSession,
    staleTime: Infinity,
    gcTime: Infinity,
    retry: false,
  });
  return { isRestoring: isPending };
}
