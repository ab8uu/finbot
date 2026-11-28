// Signed-in devices: how many browsers hold a session for this account, and a
// way to end all of them but this one - for a shared or lost computer, without
// having to change the password.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { MonitorSmartphone } from 'lucide-react';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { fetchActiveSessions, signOutOtherDevices } from '../api/profileApi';

const SESSIONS_KEY = ['profile', 'sessions'] as const;

function describeCount(active: number): string {
  if (active <= 1) return 'Only this browser is signed in.';
  const others = active - 1;
  return `This browser and ${String(others)} other ${others === 1 ? 'session' : 'sessions'} are signed in.`;
}

export function DevicesSection() {
  const queryClient = useQueryClient();
  const sessions = useQuery({ queryKey: SESSIONS_KEY, queryFn: fetchActiveSessions });
  const signOut = useMutation({
    mutationFn: signOutOtherDevices,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: SESSIONS_KEY }),
  });
  const others = (sessions.data ?? 1) - 1;

  return (
    <section
      aria-labelledby="devices-heading"
      id="devices"
      className="card-light bg-solid/90 border-line scroll-mt-6 space-y-4 rounded-2xl border p-6 backdrop-blur"
    >
      <header>
        <h2 id="devices-heading" className="font-display text-lg font-semibold tracking-tight">
          Signed-in devices
        </h2>
        <p className="text-muted mt-0.5 text-sm">
          Used FinBot on a shared or lost computer? Sign it out from here.
        </p>
      </header>
      <div className="border-line bg-paper/60 flex items-center gap-3 rounded-xl border px-4 py-3">
        <MonitorSmartphone size={20} aria-hidden className="text-muted shrink-0" />
        <p className="text-sm" aria-live="polite">
          {sessions.isPending
            ? 'Checking…'
            : sessions.isError
              ? 'Could not check your sessions just now.'
              : describeCount(sessions.data)}
        </p>
      </div>
      {signOut.isSuccess && (
        <FormAlert tone="success">Every other device has been signed out.</FormAlert>
      )}
      {signOut.isError && <FormAlert tone="error">{describeError(signOut.error)}</FormAlert>}
      <button
        type="button"
        disabled={signOut.isPending || others < 1}
        onClick={() => {
          signOut.mutate();
        }}
        className="border-line bg-solid hover:border-ink/30 rounded-xl border px-4 py-2 text-sm font-medium transition-colors disabled:opacity-50"
      >
        {signOut.isPending ? 'Signing out…' : 'Sign out of all other devices'}
      </button>
    </section>
  );
}
