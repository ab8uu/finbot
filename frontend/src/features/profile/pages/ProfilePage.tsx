// UC-03 Manage Profile and Consent: the signed-in user's own account, laid out
// as settings pages usually are - who you are at the top, then one card per
// concern, with a section index beside them on wide screens.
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

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { PROFILE_QUERY_KEY } from '../../../shared/lib/queryKeys';
import type { Account } from '../../../shared/session/sessionStore';
import { fetchProfile } from '../api/profileApi';
import { AccountDetailsForm } from '../components/AccountDetailsForm';
import { ConsentSection } from '../components/ConsentSection';
import { PasswordChangeForm } from '../components/PasswordChangeForm';
import { VerificationNotice } from '../components/VerificationNotice';

const SECTIONS = [
  { href: '#account', label: 'Account', icon: UserRound },
  { href: '#privacy', label: 'Privacy & consent', icon: ShieldCheck },
  { href: '#security', label: 'Password', icon: KeyRound },
] as const;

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

export function ProfilePage() {
  const profile = useQuery({ queryKey: PROFILE_QUERY_KEY, queryFn: fetchProfile });

  return (
    <main className="mx-auto w-full max-w-5xl px-4 pt-4 pb-12 sm:px-8">
      <p className="ui-mono text-muted text-xs tracking-wider uppercase md:pl-[calc(13rem+1.5rem)]">
        Settings
      </p>
      <h1 className="mt-2 text-4xl md:pl-[calc(13rem+1.5rem)]">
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
        <div className="mt-8">
          <div className="grid items-start gap-6 md:grid-cols-[13rem_minmax(0,1fr)]">
            <nav aria-label="Settings sections" className="hidden self-stretch md:block">
              <ul className="sticky top-6 space-y-1">
                {SECTIONS.map(({ href, label, icon: Icon }) => (
                  <li key={href}>
                    <a
                      href={href}
                      className="text-muted hover:text-ink hover:bg-solid/80 flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors"
                    >
                      <Icon size={16} aria-hidden /> {label}
                    </a>
                  </li>
                ))}
              </ul>
            </nav>
            <div className="min-w-0 space-y-6">
              <IdentityCard account={profile.data} />
              {!profile.data.email_verified && <VerificationNotice email={profile.data.email} />}
              <AccountDetailsForm key={profile.data.email} account={profile.data} />
              <ConsentSection account={profile.data} />
              <PasswordChangeForm />
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
