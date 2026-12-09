import { useQuery } from '@tanstack/react-query';
import { useSyncExternalStore } from 'react';

import { refreshSession } from './sessionApi';
import { sessionStore, type SessionState } from './sessionStore';

export const RESTORE_SESSION_QUERY_KEY = ['session', 'restore'] as const;

export function useSession(): SessionState {
  return useSyncExternalStore(sessionStore.subscribe, sessionStore.getSnapshot);
}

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
