// UC-03 Manage Profile and Consent: the signed-in user's own account. Who you
// are sits at the top; the settings below are split into three tabs, each with
// enough in it to stand on its own: Profile, Security, and Privacy & data.
import { useQuery } from '@tanstack/react-query';
import {
  BadgeCheck,
  CalendarDays,
  KeyRound,
  MailWarning,
  ShieldCheck,
  UserRound,
} from 'lucide-react';
import type { ReactNode } from 'react';
import { useSearchParams } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { PROFILE_QUERY_KEY } from '../../../shared/lib/queryKeys';
import type { Account } from '../../../shared/session/sessionStore';
import { fetchProfile } from '../api/profileApi';
import { AccountDetailsForm } from '../components/AccountDetailsForm';
import { ConsentSection } from '../components/ConsentSection';
import { DevicesSection } from '../components/DevicesSection';
import { PasswordChangeForm } from '../components/PasswordChangeForm';
import { VerificationNotice } from '../components/VerificationNotice';
import { YourDataSection } from '../components/YourDataSection';

const TABS = [
  { id: 'profile', label: 'Profile', hint: 'Name and email', icon: UserRound },
  { id: 'security', label: 'Security', hint: 'Password and devices', icon: KeyRound },
  { id: 'privacy', label: 'Privacy & data', hint: 'Consent and your data', icon: ShieldCheck },
] as const;

type TabId = (typeof TABS)[number]['id'];

function isTab(value: string | null): value is TabId {
  return TABS.some((tab) => tab.id === value);
}

const ROLE_LABEL: Record<Account['role'], string> = {
  CITIZEN: 'Individual taxpayer',
  TAX_PROFESSIONAL: 'Tax professional',
  PLATFORM_ADMIN: 'Administrator',
};

function initialsOf(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');
}

function Chip({
  children,
  tone = 'plain',
}: {
  children: ReactNode;
  tone?: 'plain' | 'ok' | 'warn';
}) {
  const colour = {
    plain: 'border-line bg-solid text-muted',
    ok: 'border-ok/25 bg-ok-soft text-ok',
    warn: 'border-warn/30 bg-warn-soft text-warn',
  }[tone];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${colour}`}
    >
      {children}
    </span>
  );
}

function IdentityCard({ account }: { account: Account }) {
  const since = new Date(account.created_at).toLocaleDateString(undefined, {
    month: 'long',
    year: 'numeric',
  });
  return (
    <div className="card-light glass border-line flex flex-col gap-5 rounded-2xl border p-6 sm:flex-row sm:items-center">
      <span className="avatar-ring brand-gradient flex h-16 w-16 shrink-0 items-center justify-center rounded-full text-xl font-semibold text-white">
        {initialsOf(account.full_name)}
      </span>
      <div className="min-w-0 flex-1">
        <p className="font-display truncate text-2xl font-semibold tracking-tight">
          {account.full_name}
        </p>
        <p className="text-muted truncate">{account.email}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Chip>{ROLE_LABEL[account.role]}</Chip>
          {account.email_verified ? (
            <Chip tone="ok">
              <BadgeCheck size={13} aria-hidden /> Email confirmed
            </Chip>
          ) : (
            <Chip tone="warn">
              <MailWarning size={13} aria-hidden /> Email not confirmed
            </Chip>
          )}
          <Chip tone={account.consent_granted_at === null ? 'warn' : 'ok'}>
            <ShieldCheck size={13} aria-hidden />
            {account.consent_granted_at === null ? 'No document consent' : 'Consent given'}
          </Chip>
          <Chip>
            <CalendarDays size={13} aria-hidden /> Member since {since}
          </Chip>
        </div>
      </div>
    </div>
  );
}

/** The settings tabs. The open tab lives in the address (?tab=), so it can be linked to. */
function SettingsTabs({ account }: { account: Account }) {
  const [params, setParams] = useSearchParams();
  const requested = params.get('tab');
  const current: TabId = isTab(requested) ? requested : 'profile';
  const select = (id: TabId) => {
    setParams(id === 'profile' ? {} : { tab: id }, { replace: true });
  };

  return (
    <div className="space-y-6">
      <div
        role="tablist"
        aria-label="Settings"
        className="border-line bg-solid/70 grid grid-cols-3 gap-1 rounded-2xl border p-1"
        onKeyDown={(event) => {
          if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
          const index = TABS.findIndex((tab) => tab.id === current);
          const step = event.key === 'ArrowRight' ? 1 : TABS.length - 1;
          const next = TABS[(index + step) % TABS.length] ?? TABS[0];
          select(next.id);
          document.getElementById(`tab-${next.id}`)?.focus();
        }}
      >
        {TABS.map(({ id, label, hint, icon: Icon }) => {
          const selected = id === current;
          return (
            <button
              key={id}
              id={`tab-${id}`}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-controls={`panel-${id}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => {
                select(id);
              }}
              className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors ${
                selected ? 'bg-solid shadow-float text-ink' : 'text-muted hover:text-ink'
              }`}
            >
              <span
                className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
                  selected ? 'bg-ink text-paper' : 'bg-[var(--color-raised)]'
                }`}
              >
                <Icon size={16} aria-hidden />
              </span>
              <span className="min-w-0">
                <span className="block text-sm font-semibold">{label}</span>
                <span className="ui-mono text-faint hidden truncate text-xs sm:block">{hint}</span>
              </span>
            </button>
          );
        })}
      </div>
      <div
        role="tabpanel"
        id={`panel-${current}`}
        aria-labelledby={`tab-${current}`}
        className="animate-fade space-y-6"
      >
        {current === 'profile' && (
          <>
            <IdentityCard account={account} />
            {!account.email_verified && <VerificationNotice email={account.email} />}
            <AccountDetailsForm key={account.email} account={account} />
          </>
        )}
        {current === 'security' && (
          <>
            <PasswordChangeForm />
            <DevicesSection />
          </>
        )}
        {current === 'privacy' && (
          <>
            <ConsentSection account={account} />
            <YourDataSection account={account} />
          </>
        )}
      </div>
    </div>
  );
}

export function ProfilePage() {
  const profile = useQuery({ queryKey: PROFILE_QUERY_KEY, queryFn: fetchProfile });

  return (
    <main className="mx-auto w-full max-w-3xl px-4 pt-4 pb-12 sm:px-8">
      <p className="label-num">
        <b>Settings</b>
        Your account
      </p>
      <h1 className="mt-2 text-4xl">
        <span className="font-display font-semibold tracking-[-0.04em]">Your profile</span>{' '}
        <span className="ui-serif text-muted">and privacy</span>
      </h1>
      {profile.isPending && (
        <div role="status" className="mt-8 space-y-4" aria-label="Loading your profile…">
          <div className="bg-line/60 h-28 animate-pulse rounded-2xl" />
          <div className="bg-line/60 h-64 animate-pulse rounded-2xl" />
        </div>
      )}
      {profile.isError && (
        <div className="mt-8">
          <FormAlert tone="error">{describeError(profile.error)}</FormAlert>
        </div>
      )}
      {profile.isSuccess && (
        <div className="mt-8 space-y-6">
          <SettingsTabs account={profile.data} />
        </div>
      )}
    </main>
  );
}
