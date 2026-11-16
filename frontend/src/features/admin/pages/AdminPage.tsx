// The admin dashboard: what is happening on FinBot and the controls a Platform
// Admin holds. Overview (counts, 30 days of activity, the law library, the tax
// rules, model spend), Users (search, suspend, unlock, sign out, change role),
// Escalations (work FinBot handed to a person) and the Activity log (audit).
// The server enforces the role on every call; this page only arranges it.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  BadgeCheck,
  BookOpen,
  CircleDollarSign,
  FileText,
  GitCompareArrows,
  KeyRound,
  LayoutDashboard,
  LogOut,
  MessageCircleQuestion,
  Search,
  ShieldAlert,
  ShieldCheck,
  UserRound,
  Users,
} from 'lucide-react';
import { useState, type ReactNode } from 'react';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { useSession } from '../../../shared/session/useSession';
import {
  actOnAccount,
  ADMIN_QUERY_KEY,
  fetchAudit,
  fetchEscalations,
  fetchOverview,
  fetchUsers,
  setRole,
  type AccountAction,
  type AdminUser,
  type Overview,
  type Role,
} from '../api/adminApi';

type Tab = 'overview' | 'users' | 'escalations' | 'activity';

const TABS: readonly { id: Tab; label: string; icon: ReactNode }[] = [
  { id: 'overview', label: 'Overview', icon: <LayoutDashboard size={16} aria-hidden /> },
  { id: 'users', label: 'Users', icon: <Users size={16} aria-hidden /> },
  { id: 'escalations', label: 'Escalations', icon: <ShieldAlert size={16} aria-hidden /> },
  { id: 'activity', label: 'Activity log', icon: <Activity size={16} aria-hidden /> },
];

const ROLE_LABEL: Record<Role, string> = {
  CITIZEN: 'Individual',
  TAX_PROFESSIONAL: 'Tax professional',
  PLATFORM_ADMIN: 'Administrator',
};

const CARD = 'card-light bg-solid/85 border-line rounded-2xl border p-5 backdrop-blur';

function total(counts: Record<string, number>): number {
  return Object.values(counts).reduce((sum, value) => sum + value, 0);
}

function words(key: string): string {
  const text = key.replaceAll('_', ' ').toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** Audit details can list many ids; the row shows the start and the tooltip the rest. */
function brief(details: Record<string, unknown>): string {
  const text = JSON.stringify(details);
  return text.length > 180 ? `${text.slice(0, 180)}…` : text;
}

function when(iso: string | null | undefined): string {
  if (iso === null || iso === undefined) return '-';
  return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}

function Stat({
  icon,
  label,
  value,
  note,
}: {
  icon: ReactNode;
  label: string;
  value: string;
  note?: string;
}) {
  return (
    <div className={CARD}>
      <div className="text-muted flex items-center gap-2 text-sm">
        {icon}
        {label}
      </div>
      <p className="font-display mt-3 text-3xl font-semibold tracking-tight tabular-nums">
        {value}
      </p>
      {note !== undefined && <p className="text-muted mt-1 text-xs">{note}</p>}
    </div>
  );
}

function Breakdown({ title, counts }: { title: string; counts: Record<string, number> }) {
  const all = total(counts);
  const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  return (
    <div className={CARD}>
      <h3 className="font-display font-semibold">{title}</h3>
      {entries.length === 0 ? (
        <p className="text-muted mt-3 text-sm">Nothing yet.</p>
      ) : (
        <ul className="mt-3 space-y-2">
          {entries.map(([key, value]) => (
            <li key={key} className="space-y-1">
              <div className="flex justify-between text-sm">
                <span>{words(key)}</span>
                <span className="text-muted tabular-nums">{value}</span>
              </div>
              <div className="bg-raised h-1.5 overflow-hidden rounded-full">
                <div
                  className="h-full rounded-full bg-[#1f66c4]"
                  style={{ width: `${String(all === 0 ? 0 : (value / all) * 100)}%` }}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function ActivityChart({ overview }: { overview: Overview }) {
  const days = overview.activity;
  const peak = Math.max(1, ...days.map((d) => d.questions + d.documents + d.registrations));
  return (
    <div className={CARD}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-display font-semibold">Last 30 days</h3>
        <ul className="text-muted flex gap-4 text-xs">
          <li className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#1f66c4]" /> Questions
          </li>
          <li className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#7fb2ff]" /> Documents
          </li>
          <li className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#16263d]" /> Sign-ups
          </li>
        </ul>
      </div>
      <div className="mt-4 flex h-40 items-end gap-1" role="img" aria-label="Daily activity">
        {days.map((day) => (
          <div
            key={day.day}
            className="group relative flex h-full flex-1 flex-col-reverse"
            title={`${day.day}: ${String(day.questions)} questions, ${String(day.documents)} documents, ${String(day.registrations)} sign-ups`}
          >
            <div
              className="bg-[#1f66c4]"
              style={{ height: `${String((day.questions / peak) * 100)}%` }}
            />
            <div
              className="bg-[#7fb2ff]"
              style={{ height: `${String((day.documents / peak) * 100)}%` }}
            />
            <div
              className="rounded-t-sm bg-[#16263d]"
              style={{ height: `${String((day.registrations / peak) * 100)}%` }}
            />
          </div>
        ))}
      </div>
      <div className="text-faint mt-2 flex justify-between text-xs">
        <span>{days[0]?.day}</span>
        <span>{days[days.length - 1]?.day}</span>
      </div>
    </div>
  );
}

function OverviewTab() {
  const overview = useQuery({ queryKey: [...ADMIN_QUERY_KEY, 'overview'], queryFn: fetchOverview });
  if (overview.isPending) return <p role="status">Loading the overview…</p>;
  if (overview.isError) return <FormAlert tone="error">{describeError(overview.error)}</FormAlert>;
  const { counts, knowledge_base: kb, rules, spend } = overview.data;
  const users = total(counts.users_by_role);
  const questions = total(counts.questions_by_outcome);
  const answered =
    (counts.questions_by_outcome.ANSWERED ?? 0) +
    (counts.questions_by_outcome.DEGRADED_RETRIEVAL ?? 0);
  const openFindings = counts.findings_by_status.OPEN ?? 0;
  const spentShare = spend.budget_usd === 0 ? 0 : spend.spent_usd / spend.budget_usd;
  return (
    <div className="space-y-5">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat
          icon={<Users size={16} aria-hidden />}
          label="Accounts"
          value={String(users)}
          note={`${String(counts.users_verified)} confirmed · ${String(counts.users_consented)} gave consent · ${String(counts.users_suspended)} suspended`}
        />
        <Stat
          icon={<MessageCircleQuestion size={16} aria-hidden />}
          label="Tax questions"
          value={String(questions)}
          note={`${String(answered)} answered with verified law`}
        />
        <Stat
          icon={<FileText size={16} aria-hidden />}
          label="Documents"
          value={String(total(counts.documents_by_status))}
          note={`${String(counts.documents_by_status.NEEDS_REVIEW ?? 0)} waiting for the user's review`}
        />
        <Stat
          icon={<GitCompareArrows size={16} aria-hidden />}
          label="Reconciliations"
          value={String(total(counts.runs_by_status))}
          note={`${String(openFindings)} findings still open`}
        />
      </div>
      <ActivityChart overview={overview.data} />
      <div className="grid gap-4 lg:grid-cols-3">
        <Breakdown title="Question outcomes" counts={counts.questions_by_outcome} />
        <Breakdown title="Documents by state" counts={counts.documents_by_status} />
        <Breakdown title="Findings by decision" counts={counts.findings_by_status} />
        <Breakdown title="Calculations" counts={counts.calculations_by_outcome} />
        <Breakdown title="Bank record imports" counts={counts.imports_by_status} />
        <Breakdown title="Background jobs" counts={counts.jobs_by_status} />
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <div className={CARD}>
          <h3 className="font-display flex items-center gap-2 font-semibold">
            <BookOpen size={16} aria-hidden /> Law library
          </h3>
          {kb === null ? (
            <p className="text-warn mt-3 text-sm">
              No law library is published. Questions cannot be answered.
            </p>
          ) : (
            <dl className="mt-3 space-y-1.5 text-sm">
              <div className="flex justify-between gap-3">
                <dt className="text-muted">Covers</dt>
                <dd>{`${kb.coverage_start} to ${kb.coverage_end}`}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-muted">Law versions</dt>
                <dd>{kb.provision_count}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-muted">Published</dt>
                <dd>{when(kb.published_at)}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-muted">Search model</dt>
                <dd className="truncate">{kb.embedding_model.split('@')[0]}</dd>
              </div>
            </dl>
          )}
        </div>
        <div className={CARD}>
          <h3 className="font-display flex items-center gap-2 font-semibold">
            <ShieldCheck size={16} aria-hidden /> Tax rules
          </h3>
          <ul className="mt-3 space-y-1.5 text-sm">
            {rules.map((rule) => (
              <li
                key={`${rule.rule_id}-${rule.version}`}
                className="flex items-center justify-between gap-3"
              >
                <span>{`Salary tax, ${String(rule.tax_year)}`}</span>
                {rule.active ? (
                  <span className="bg-ok-soft text-ok rounded-full px-2 py-0.5 text-xs font-medium">
                    Passing its checks
                  </span>
                ) : (
                  <span
                    className="bg-danger-soft text-danger rounded-full px-2 py-0.5 text-xs font-medium"
                    title={rule.failing_case ?? ''}
                  >
                    Blocked
                  </span>
                )}
              </li>
            ))}
          </ul>
        </div>
        <div className={CARD}>
          <h3 className="font-display flex items-center gap-2 font-semibold">
            <CircleDollarSign size={16} aria-hidden /> Language model spend
          </h3>
          <p className="font-display mt-3 text-2xl font-semibold tabular-nums">
            {`$${spend.spent_usd.toFixed(2)}`}
            <span className="text-muted text-sm font-normal">{` of $${spend.budget_usd.toFixed(2)}`}</span>
          </p>
          <div className="bg-raised mt-2 h-2 overflow-hidden rounded-full">
            <div
              className={`h-full rounded-full ${spentShare > 0.85 ? 'bg-danger' : 'bg-[#1f66c4]'}`}
              style={{ width: `${String(Math.min(100, spentShare * 100))}%` }}
            />
          </div>
          <ul className="mt-3 space-y-1 text-sm">
            {Object.entries(spend.by_purpose)
              .slice(0, 5)
              .map(([purpose, dollars]) => (
                <li key={purpose} className="flex justify-between gap-3">
                  <span className="text-muted truncate">{purpose}</span>
                  <span className="tabular-nums">{`$${dollars.toFixed(2)}`}</span>
                </li>
              ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

function StatusChips({ user }: { user: AdminUser }) {
  const locked = user.locked_until !== null && new Date(user.locked_until) > new Date();
  return (
    <div className="flex flex-wrap gap-1">
      {user.suspended_at !== null && (
        <span className="bg-danger-soft text-danger rounded-full px-2 py-0.5 text-xs">
          Suspended
        </span>
      )}
      {locked && (
        <span className="bg-warn-soft text-warn rounded-full px-2 py-0.5 text-xs">Locked</span>
      )}
      {user.email_verified ? (
        <span className="bg-ok-soft text-ok rounded-full px-2 py-0.5 text-xs">Confirmed</span>
      ) : (
        <span className="bg-raised text-muted rounded-full px-2 py-0.5 text-xs">Unconfirmed</span>
      )}
      {user.consent_granted_at !== null && <span className="ui-tag">Consent</span>}
    </div>
  );
}

function UserActions({ user, isSelf }: { user: AdminUser; isSelf: boolean }) {
  const queryClient = useQueryClient();
  const refresh = () => queryClient.invalidateQueries({ queryKey: ADMIN_QUERY_KEY });
  const act = useMutation({
    mutationFn: (action: AccountAction) => actOnAccount(user.user_id, action),
    onSuccess: refresh,
  });
  const role = useMutation({
    mutationFn: (next: Role) => setRole(user.user_id, next),
    onSuccess: refresh,
  });
  const locked = user.locked_until !== null && new Date(user.locked_until) > new Date();
  const button =
    'border-line hover:border-ink/30 bg-solid rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors disabled:opacity-50';
  if (isSelf) {
    return <span className="text-faint text-xs">This is you</span>;
  }
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <label className="sr-only" htmlFor={`role-${user.user_id}`}>{`Role of ${user.email}`}</label>
      <select
        id={`role-${user.user_id}`}
        value={user.role}
        disabled={role.isPending}
        onChange={(event) => {
          role.mutate(event.target.value as Role);
        }}
        className="border-line bg-solid rounded-lg border px-2 py-1 text-xs"
      >
        {(Object.keys(ROLE_LABEL) as Role[]).map((value) => (
          <option key={value} value={value}>
            {ROLE_LABEL[value]}
          </option>
        ))}
      </select>
      {user.suspended_at === null ? (
        <button
          type="button"
          disabled={act.isPending}
          onClick={() => {
            act.mutate('suspend');
          }}
          className={`${button} text-danger`}
        >
          Suspend
        </button>
      ) : (
        <button
          type="button"
          disabled={act.isPending}
          onClick={() => {
            act.mutate('reinstate');
          }}
          className={button}
        >
          Reinstate
        </button>
      )}
      {locked && (
        <button
          type="button"
          disabled={act.isPending}
          onClick={() => {
            act.mutate('unlock');
          }}
          className={button}
        >
          <KeyRound size={12} aria-hidden className="mr-1 inline" />
          Unlock
        </button>
      )}
      <button
        type="button"
        disabled={act.isPending}
        onClick={() => {
          act.mutate('sign-out');
        }}
        className={button}
        title="End every session"
      >
        <LogOut size={12} aria-hidden className="mr-1 inline" />
        Sign out
      </button>
      {(act.isError || role.isError) && (
        <span className="text-danger text-xs">{describeError(act.error ?? role.error)}</span>
      )}
    </div>
  );
}

function UsersTab() {
  const { account } = useSession();
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(0);
  const size = 25;
  const users = useQuery({
    queryKey: [...ADMIN_QUERY_KEY, 'users', search, page],
    queryFn: () => fetchUsers(search, page * size, size),
  });
  return (
    <div className="space-y-4">
      <div className="relative max-w-md">
        <Search
          size={15}
          aria-hidden
          className="text-faint pointer-events-none absolute top-1/2 left-3 -translate-y-1/2"
        />
        <input
          type="search"
          aria-label="Search accounts"
          placeholder="Search by name or email"
          value={search}
          onChange={(event) => {
            setSearch(event.target.value);
            setPage(0);
          }}
          className="border-line bg-solid w-full rounded-xl border py-2 pr-3 pl-9 text-sm outline-none focus:ring-4 focus:ring-[#1f66c4]/15"
        />
      </div>
      {users.isError && <FormAlert tone="error">{describeError(users.error)}</FormAlert>}
      <div className="border-line bg-solid/85 overflow-x-auto rounded-2xl border">
        <table className="w-full min-w-[56rem] text-left text-sm">
          <thead className="text-muted border-line border-b text-xs">
            <tr>
              <th className="px-4 py-3 font-medium">Account</th>
              <th className="px-4 py-3 font-medium">Role</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 text-right font-medium">Docs</th>
              <th className="px-4 py-3 text-right font-medium">Questions</th>
              <th className="px-4 py-3 font-medium">Last seen</th>
              <th className="px-4 py-3 font-medium">Controls</th>
            </tr>
          </thead>
          <tbody>
            {users.isPending && (
              <tr>
                <td colSpan={7} className="text-muted px-4 py-6" role="status">
                  Loading accounts…
                </td>
              </tr>
            )}
            {users.data?.users.map((user) => (
              <tr key={user.user_id} className="border-line border-b last:border-0">
                <td className="px-4 py-3">
                  <p className="font-medium">{user.full_name}</p>
                  <p className="text-muted text-xs">{user.email}</p>
                </td>
                <td className="px-4 py-3">{ROLE_LABEL[user.role]}</td>
                <td className="px-4 py-3">
                  <StatusChips user={user} />
                </td>
                <td className="px-4 py-3 text-right tabular-nums">{user.documents}</td>
                <td className="px-4 py-3 text-right tabular-nums">{user.questions}</td>
                <td className="text-muted px-4 py-3 text-xs">{when(user.last_seen_at)}</td>
                <td className="px-4 py-3">
                  <UserActions user={user} isSelf={user.user_id === account?.user_id} />
                </td>
              </tr>
            ))}
            {users.data?.users.length === 0 && (
              <tr>
                <td colSpan={7} className="text-muted px-4 py-6">
                  No accounts match.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {users.data !== undefined && users.data.total > size && (
        <div className="flex items-center gap-3 text-sm">
          <button
            type="button"
            disabled={page === 0}
            onClick={() => {
              setPage((p) => p - 1);
            }}
            className="border-line bg-solid rounded-lg border px-3 py-1 disabled:opacity-40"
          >
            Previous
          </button>
          <span className="text-muted">{`${String(page * size + 1)}–${String(Math.min((page + 1) * size, users.data.total))} of ${String(users.data.total)}`}</span>
          <button
            type="button"
            disabled={(page + 1) * size >= users.data.total}
            onClick={() => {
              setPage((p) => p + 1);
            }}
            className="border-line bg-solid rounded-lg border px-3 py-1 disabled:opacity-40"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}

function EscalationsTab() {
  const escalations = useQuery({
    queryKey: [...ADMIN_QUERY_KEY, 'escalations'],
    queryFn: fetchEscalations,
  });
  if (escalations.isPending) return <p role="status">Loading escalations…</p>;
  if (escalations.isError)
    return <FormAlert tone="error">{describeError(escalations.error)}</FormAlert>;
  if (escalations.data.length === 0) {
    return (
      <div className={CARD}>
        <p className="text-muted">
          Nothing has been escalated. Every question was answered and no finding was handed on.
        </p>
      </div>
    );
  }
  return (
    <ul className="space-y-3">
      {escalations.data.map((item) => (
        <li key={`${item.kind}-${item.subject_id}`} className={CARD}>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="ui-tag">
              {item.kind === 'question' ? 'Unanswered question' : 'Escalated finding'}
            </span>
            <span className="text-muted">{words(item.reason)}</span>
            <span className="text-faint ml-auto">{when(item.occurred_at)}</span>
          </div>
          <p className="mt-2">{item.summary}</p>
          <p className="text-muted mt-1 flex items-center gap-1.5 text-xs">
            <UserRound size={12} aria-hidden />
            {item.user_email}
          </p>
        </li>
      ))}
    </ul>
  );
}

const AUDIT_FILTERS = [
  { value: '', label: 'Everything' },
  { value: 'session.', label: 'Sign-ins' },
  { value: 'account.', label: 'Accounts' },
  { value: 'consent.', label: 'Consent' },
  { value: 'document.', label: 'Documents' },
  { value: 'reconciliation.', label: 'Reconciliation' },
  { value: 'finding.', label: 'Findings' },
  { value: 'tax_', label: 'Tax' },
  { value: 'admin.', label: 'Admin actions' },
] as const;

function ActivityTab() {
  const [filter, setFilter] = useState('');
  const audit = useQuery({
    queryKey: [...ADMIN_QUERY_KEY, 'audit', filter],
    queryFn: () => fetchAudit(filter),
  });
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter the activity log">
        {AUDIT_FILTERS.map((item) => (
          <button
            key={item.value}
            type="button"
            aria-pressed={filter === item.value}
            onClick={() => {
              setFilter(item.value);
            }}
            className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${filter === item.value ? 'border-[#0a0a0a] bg-[#0a0a0a] text-white' : 'border-line bg-solid text-muted hover:text-ink'}`}
          >
            {item.label}
          </button>
        ))}
      </div>
      {audit.isError && <FormAlert tone="error">{describeError(audit.error)}</FormAlert>}
      <div className="border-line bg-solid/85 overflow-x-auto rounded-2xl border">
        <table className="w-full min-w-[44rem] text-left text-sm">
          <thead className="text-muted border-line border-b text-xs">
            <tr>
              <th className="px-4 py-3 font-medium">When</th>
              <th className="px-4 py-3 font-medium">What</th>
              <th className="px-4 py-3 font-medium">Who</th>
              <th className="px-4 py-3 font-medium">Details</th>
            </tr>
          </thead>
          <tbody>
            {audit.isPending && (
              <tr>
                <td colSpan={4} className="text-muted px-4 py-6" role="status">
                  Loading the log…
                </td>
              </tr>
            )}
            {audit.data?.map((entry) => (
              <tr key={entry.entry_id} className="border-line border-b last:border-0 align-top">
                <td className="text-muted px-4 py-2.5 text-xs whitespace-nowrap">
                  {when(entry.occurred_at)}
                </td>
                <td className="px-4 py-2.5 font-mono text-xs">{entry.action}</td>
                <td className="px-4 py-2.5 text-xs">{entry.actor_email ?? 'System'}</td>
                <td className="text-muted px-4 py-2.5 font-mono text-[11px] break-all">
                  {Object.keys(entry.details).length === 0 ? '-' : brief(entry.details)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminPage() {
  const [tab, setTab] = useState<Tab>('overview');
  return (
    <main className="mx-auto w-full max-w-7xl px-4 pt-4 pb-12 sm:px-8">
      <p className="ui-mono text-muted text-xs tracking-wider uppercase">Platform administration</p>
      <h1 className="mt-2 flex items-center gap-3 text-4xl">
        <span className="font-display font-semibold tracking-[-0.04em]">Admin dashboard</span>
        <BadgeCheck size={22} aria-hidden className="text-[#1f66c4]" />
      </h1>
      <p className="ui-serif text-muted mt-1 text-lg">
        Everything happening on FinBot, and the controls you hold.
      </p>
      <nav
        aria-label="Dashboard sections"
        className="border-line mt-6 flex gap-1 overflow-x-auto border-b"
      >
        {TABS.map((item) => (
          <button
            key={item.id}
            type="button"
            aria-current={tab === item.id ? 'page' : undefined}
            onClick={() => {
              setTab(item.id);
            }}
            className={`-mb-px flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium whitespace-nowrap transition-colors ${tab === item.id ? 'border-[#1f66c4] text-ink' : 'text-muted hover:text-ink border-transparent'}`}
          >
            {item.icon}
            {item.label}
          </button>
        ))}
      </nav>
      <div className="mt-6">
        {tab === 'overview' && <OverviewTab />}
        {tab === 'users' && <UsersTab />}
        {tab === 'escalations' && <EscalationsTab />}
        {tab === 'activity' && <ActivityTab />}
      </div>
    </main>
  );
}
