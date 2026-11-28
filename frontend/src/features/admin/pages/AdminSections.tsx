// The admin dashboard's sections: what is happening on FinBot and the controls a
// Platform Admin holds. Each section is its own page inside the admin layout
// (routes/AdminLayout): Overview, Users, Escalations, Activity log, Law & rules
// and Model spend. The server enforces the role on every call; these pages only
// arrange what it returns.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ArrowUpRight,
  BookOpen,
  CircleDollarSign,
  FileText,
  GitCompareArrows,
  KeyRound,
  LogOut,
  MessageCircleQuestion,
  Search,
  ShieldCheck,
  UserRound,
  Users,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { useState, type ReactNode } from 'react';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { useSession } from '../../../shared/session/useSession';
import {
  actOnAccount,
  ADMIN_QUERY_KEY,
  fetchAudit,
  fetchEscalations,
  fetchInsight,
  type InsightArea,
  fetchOverview,
  fetchUsers,
  NO_FILTERS,
  type UserFilters,
  setRole,
  type AccountAction,
  type AdminUser,
  type Overview,
  type Role,
} from '../api/adminApi';
import { Loading } from '../../../shared/components/Loading';

const ROLE_LABEL: Record<Role, string> = {
  CITIZEN: 'Individual',
  TAX_PROFESSIONAL: 'Tax professional',
  PLATFORM_ADMIN: 'Administrator',
};

const CARD =
  'rounded-2xl border border-[var(--admin-line)] bg-[var(--admin-card)] p-5 shadow-[0_1px_2px_rgb(16_24_40/0.06)]';
const TABLE =
  'overflow-x-auto rounded-2xl border border-[var(--admin-line)] bg-[var(--admin-card)]';

function total(counts: Record<string, number>): number {
  return Object.values(counts).reduce((sum, value) => sum + value, 0);
}

// Codes whose plain reading is not just the words in them.
const NAMES: Readonly<Record<string, string>> = {
  EN: 'English',
  UR: 'Urdu',
  ROMAN_UR: 'Roman Urdu',
  PLATFORM_ADMIN: 'Admin',
  'application/pdf': 'PDF',
  'image/png': 'PNG image',
  'image/jpeg': 'JPEG image',
};

function words(key: string): string {
  const named = NAMES[key];
  if (named !== undefined) return named;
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
  to,
}: {
  icon: ReactNode;
  label: string;
  value: string;
  note?: string;
  /** The tile's own detailed page; the whole tile is the link. */
  to?: string;
}) {
  const body = (
    <>
      <div className="text-muted flex items-center gap-2 text-sm">
        {icon}
        {label}
        {to !== undefined && (
          <ArrowUpRight
            size={15}
            aria-hidden
            className="ml-auto opacity-40 transition-all duration-200 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:opacity-100"
          />
        )}
      </div>
      <p className="font-display mt-3 text-3xl font-semibold tracking-tight tabular-nums">
        {value}
      </p>
      {note !== undefined && note !== '' && <p className="text-muted mt-1 text-xs">{note}</p>}
    </>
  );
  if (to === undefined) return <div className={CARD}>{body}</div>;
  return (
    <Link
      to={to}
      aria-label={`${label}: ${value}. Open the details`}
      className={`${CARD} group block transition-all duration-200 hover:-translate-y-0.5 hover:shadow-[0_8px_24px_rgb(31_102_196/0.14)] focus-visible:ring-4 focus-visible:ring-[#1f66c4]/20 focus-visible:outline-none`}
    >
      {body}
    </Link>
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
                  className="h-full rounded-full bg-[var(--admin-accent)]"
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

const SERIES = [
  { key: 'questions', label: 'Questions', colour: '#1f66c4' },
  { key: 'documents', label: 'Documents', colour: '#5fb3a1' },
  { key: 'registrations', label: 'Sign-ups', colour: 'var(--color-brand)' },
] as const;

type SeriesKey = (typeof SERIES)[number]['key'];

/** A round number at or above ``value`` for the top of a chart's scale. */
function niceMax(value: number): number {
  if (value <= 5) return 5;
  const step = 10 ** Math.floor(Math.log10(value));
  return Math.ceil(value / step) * step;
}

function shortDate(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
  });
}

function BarChart({
  title,
  days,
  series,
  format = (n) => String(n),
}: {
  title: string;
  days: readonly ({ day: string } & Partial<Record<SeriesKey | 'value', number>>)[];
  series: readonly { key: SeriesKey | 'value'; label: string; colour: string }[];
  format?: (n: number) => string;
}) {
  const totals = series.map((item) => days.reduce((sum, d) => sum + (d[item.key] ?? 0), 0));
  const top = niceMax(
    Math.max(0, ...days.map((d) => series.reduce((sum, item) => sum + (d[item.key] ?? 0), 0))),
  );
  const ticks = [top, top / 2, 0];
  return (
    <div className={CARD}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <h3 className="font-display text-lg font-semibold">{title}</h3>
        <ul className="flex flex-wrap gap-5">
          {series.map((item, index) => (
            <li key={item.key} className="text-sm">
              <span className="text-muted flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm" style={{ background: item.colour }} />
                {item.label}
              </span>
              <span className="font-display text-xl font-semibold tabular-nums">
                {format(totals[index] ?? 0)}
              </span>
            </li>
          ))}
        </ul>
      </div>
      <div className="mt-5 flex gap-3">
        <div className="text-faint flex h-52 flex-col justify-between text-right text-xs tabular-nums">
          {ticks.map((tick) => (
            <span key={tick}>{format(tick)}</span>
          ))}
        </div>
        <div className="relative h-52 flex-1">
          {ticks.map((tick, index) => (
            <div
              key={tick}
              className="absolute inset-x-0 border-t border-dashed border-[var(--admin-line)]"
              style={{ top: `${String((index / (ticks.length - 1)) * 100)}%` }}
            />
          ))}
          <div className="relative flex h-full items-end gap-[3px]" role="img" aria-label={title}>
            {days.map((day) => (
              <div
                key={day.day}
                className="group relative flex h-full flex-1 flex-col-reverse"
                tabIndex={0}
              >
                {series.map((item) => (
                  <div
                    key={item.key}
                    className="first:rounded-b-[2px] last:rounded-t-[3px]"
                    style={{
                      height: `${String(((day[item.key] ?? 0) / top) * 100)}%`,
                      background: item.colour,
                    }}
                  />
                ))}
                <div className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-2 hidden -translate-x-1/2 rounded-lg border border-[var(--admin-line)] bg-[#16263d] px-3 py-2 text-xs whitespace-nowrap text-white shadow-lg group-hover:block group-focus:block">
                  <p className="font-semibold">{shortDate(day.day)}</p>
                  {series.map((item) => (
                    <p key={item.key}>{`${item.label}: ${format(day[item.key] ?? 0)}`}</p>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
      <div className="text-faint mt-2 ml-10 flex justify-between text-xs">
        {days
          .filter((_, index) => index % 5 === 0 || index === days.length - 1)
          .map((day) => (
            <span key={day.day}>{shortDate(day.day)}</span>
          ))}
      </div>
    </div>
  );
}

function ActivityChart({ overview }: { overview: Overview }) {
  return <BarChart title="Activity, last 30 days" days={overview.activity} series={SERIES} />;
}

function OverviewTab() {
  const overview = useQuery({ queryKey: [...ADMIN_QUERY_KEY, 'overview'], queryFn: fetchOverview });
  if (overview.isPending) return <Loading>Loading the overview…</Loading>;
  if (overview.isError) return <FormAlert tone="error">{describeError(overview.error)}</FormAlert>;
  const { counts } = overview.data;
  const users = total(counts.users_by_role);
  const questions = total(counts.questions_by_outcome);
  const answered =
    (counts.questions_by_outcome.ANSWERED ?? 0) +
    (counts.questions_by_outcome.DEGRADED_RETRIEVAL ?? 0);
  const openFindings = counts.findings_by_status.OPEN ?? 0;
  return (
    <div className="space-y-5">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat
          icon={<Users size={16} aria-hidden />}
          label="Accounts"
          to="/admin/accounts"
          value={String(users)}
          note={`${String(counts.users_verified)} confirmed · ${String(counts.users_consented)} gave consent · ${String(counts.users_suspended)} suspended`}
        />
        <Stat
          icon={<MessageCircleQuestion size={16} aria-hidden />}
          label="Tax questions"
          to="/admin/questions"
          value={String(questions)}
          note={`${String(answered)} answered with verified law`}
        />
        <Stat
          icon={<FileText size={16} aria-hidden />}
          label="Documents"
          to="/admin/documents"
          value={String(total(counts.documents_by_status))}
          note={`${String(counts.documents_by_status.NEEDS_REVIEW ?? 0)} waiting for the user's review`}
        />
        <Stat
          icon={<GitCompareArrows size={16} aria-hidden />}
          label="Reconciliations"
          to="/admin/reconciliations"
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

const ROLE_FILTERS: readonly { value: UserFilters['role']; label: string }[] = [
  { value: '', label: 'All roles' },
  { value: 'CITIZEN', label: 'Citizens' },
  { value: 'TAX_PROFESSIONAL', label: 'Tax professionals' },
  { value: 'PLATFORM_ADMIN', label: 'Admins' },
];
const STATE_FILTERS: readonly { value: UserFilters['state']; label: string }[] = [
  { value: '', label: 'Any status' },
  { value: 'active', label: 'Active' },
  { value: 'suspended', label: 'Suspended' },
  { value: 'locked', label: 'Locked out' },
  { value: 'unverified', label: 'Email not confirmed' },
  { value: 'no_consent', label: 'No consent given' },
];
const SORTS: readonly { value: UserFilters['sort']; label: string }[] = [
  { value: 'newest', label: 'Newest first' },
  { value: 'oldest', label: 'Oldest first' },
  { value: 'name', label: 'Name (A–Z)' },
  { value: 'last_seen', label: 'Recently active' },
];

function FilterSelect<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: readonly { value: T; label: string }[];
  onChange: (value: T) => void;
}) {
  return (
    <label className="text-muted flex flex-col gap-1 text-xs font-medium">
      {label}
      <select
        value={value}
        onChange={(event) => {
          onChange(event.target.value as T);
        }}
        className="border-line bg-solid text-ink rounded-xl border px-3 py-2 text-sm outline-none focus:ring-4 focus:ring-[#1f66c4]/15"
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

function UsersTab() {
  const { account } = useSession();
  const [filters, setFilters] = useState<UserFilters>(NO_FILTERS);
  const [page, setPage] = useState(0);
  const size = 25;
  const users = useQuery({
    queryKey: [...ADMIN_QUERY_KEY, 'users', filters, page],
    queryFn: () => fetchUsers(filters, page * size, size),
    placeholderData: (previous) => previous,
  });
  const change = (next: Partial<UserFilters>) => {
    setFilters((current) => ({ ...current, ...next }));
    setPage(0);
  };
  const filtered = filters.role !== '' || filters.state !== '' || filters.search !== '';
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="relative min-w-[16rem] flex-1 sm:max-w-md">
          <Search
            size={15}
            aria-hidden
            className="text-faint pointer-events-none absolute top-1/2 left-3 -translate-y-1/2"
          />
          <input
            type="search"
            aria-label="Search accounts"
            placeholder="Search by name or email"
            value={filters.search}
            onChange={(event) => {
              change({ search: event.target.value });
            }}
            className="border-line bg-solid w-full rounded-xl border py-2 pr-3 pl-9 text-sm outline-none focus:ring-4 focus:ring-[#1f66c4]/15"
          />
        </div>
        <FilterSelect
          label="Role"
          value={filters.role}
          options={ROLE_FILTERS}
          onChange={(role) => {
            change({ role });
          }}
        />
        <FilterSelect
          label="Status"
          value={filters.state}
          options={STATE_FILTERS}
          onChange={(state) => {
            change({ state });
          }}
        />
        <FilterSelect
          label="Sort by"
          value={filters.sort}
          options={SORTS}
          onChange={(sort) => {
            change({ sort });
          }}
        />
        {(filtered || filters.sort !== 'newest') && (
          <button
            type="button"
            onClick={() => {
              setFilters(NO_FILTERS);
              setPage(0);
            }}
            className="text-link py-2 text-sm hover:underline"
          >
            Clear filters
          </button>
        )}
      </div>
      {users.data !== undefined && (
        <p className="text-muted text-sm" aria-live="polite">
          {`${String(users.data.total)} ${users.data.total === 1 ? 'account' : 'accounts'}${filtered ? ' match' : ''}`}
        </p>
      )}
      {users.isError && <FormAlert tone="error">{describeError(users.error)}</FormAlert>}
      <div className={TABLE}>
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
  if (escalations.isPending) return <Loading>Loading escalations…</Loading>;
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
      <div className={TABLE}>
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

function LawSection() {
  const overview = useQuery({ queryKey: [...ADMIN_QUERY_KEY, 'overview'], queryFn: fetchOverview });
  if (overview.isPending) return <Loading>Loading…</Loading>;
  if (overview.isError) return <FormAlert tone="error">{describeError(overview.error)}</FormAlert>;
  const { knowledge_base: kb, rules } = overview.data;
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <div className={CARD}>
        <h3 className="font-display flex items-center gap-2 text-lg font-semibold">
          <BookOpen size={18} aria-hidden /> Law library
        </h3>
        {kb === null ? (
          <p className="text-danger mt-3">
            No law library is published. Questions cannot be answered.
          </p>
        ) : (
          <dl className="mt-4 divide-y divide-[var(--admin-line)]">
            {[
              ['Name', kb.label],
              ['Covers', `${kb.coverage_start} to ${kb.coverage_end}`],
              ['Law versions', String(kb.provision_count)],
              ['Published', when(kb.published_at)],
              ['Search model', kb.embedding_model],
            ].map(([term, value]) => (
              <div key={term} className="flex justify-between gap-6 py-2.5 text-sm">
                <dt className="text-muted">{term}</dt>
                <dd className="text-right break-all">{value}</dd>
              </div>
            ))}
          </dl>
        )}
      </div>
      <div className={CARD}>
        <h3 className="font-display flex items-center gap-2 text-lg font-semibold">
          <ShieldCheck size={18} aria-hidden /> Tax calculation rules
        </h3>
        <p className="text-muted mt-1 text-sm">
          Each rule checks itself against worked examples when the worker starts; a failing rule is
          blocked and never used.
        </p>
        <table className="mt-4 w-full text-left text-sm">
          <thead className="text-muted text-xs">
            <tr>
              <th className="py-2 font-medium">Tax year</th>
              <th className="py-2 font-medium">Version</th>
              <th className="py-2 font-medium">Status</th>
            </tr>
          </thead>
          <tbody>
            {rules.map((rule) => (
              <tr
                key={`${rule.rule_id}-${rule.version}`}
                className="border-t border-[var(--admin-line)]"
              >
                <td className="py-2.5">{rule.tax_year}</td>
                <td className="text-muted py-2.5 font-mono text-xs">{rule.version}</td>
                <td className="py-2.5">
                  {rule.active ? (
                    <span className="bg-ok-soft text-ok rounded-full px-2.5 py-0.5 text-xs font-medium">
                      Passing its checks
                    </span>
                  ) : (
                    <span
                      className="bg-danger-soft text-danger rounded-full px-2.5 py-0.5 text-xs font-medium"
                      title={rule.failing_case ?? ''}
                    >
                      Blocked
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function SpendSection() {
  const overview = useQuery({ queryKey: [...ADMIN_QUERY_KEY, 'overview'], queryFn: fetchOverview });
  if (overview.isPending) return <Loading>Loading…</Loading>;
  if (overview.isError) return <FormAlert tone="error">{describeError(overview.error)}</FormAlert>;
  const { spend, activity } = overview.data;
  const share = spend.budget_usd === 0 ? 0 : spend.spent_usd / spend.budget_usd;
  const dollars = (n: number) => `$${n.toFixed(2)}`;
  const days = activity.map((day) => ({ day: day.day, value: spend.by_day[day.day] ?? 0 }));
  const purposes = Object.entries(spend.by_purpose);
  const largest = Math.max(1e-9, ...purposes.map(([, value]) => value));
  return (
    <div className="space-y-5">
      <div className="grid gap-5 lg:grid-cols-3">
        <div className={CARD}>
          <p className="text-muted flex items-center gap-2 text-sm">
            <CircleDollarSign size={16} aria-hidden /> Spent of the budget
          </p>
          <p className="font-display mt-3 text-4xl font-semibold tabular-nums">
            {dollars(spend.spent_usd)}
          </p>
          <p className="text-muted text-sm">{`of ${dollars(spend.budget_usd)} · FinBot stops calling the model at the budget`}</p>
          <div className="mt-4 h-3 overflow-hidden rounded-full bg-[var(--admin-track)]">
            <div
              className={`h-full rounded-full ${share > 0.85 ? 'bg-danger' : 'bg-[var(--admin-accent)]'}`}
              style={{ width: `${String(Math.min(100, share * 100))}%` }}
            />
          </div>
          <p className="text-muted mt-2 text-sm tabular-nums">{`${(share * 100).toFixed(1)}% used · ${dollars(Math.max(0, spend.budget_usd - spend.spent_usd))} left`}</p>
        </div>
        <div className={`${CARD} lg:col-span-2`}>
          <h3 className="font-display text-lg font-semibold">Spend by purpose</h3>
          <ul className="mt-4 space-y-3">
            {purposes.map(([purpose, value]) => (
              <li key={purpose}>
                <div className="flex justify-between gap-4 text-sm">
                  <span className="truncate">{purpose}</span>
                  <span className="tabular-nums">{dollars(value)}</span>
                </div>
                <div className="mt-1 h-2 overflow-hidden rounded-full bg-[var(--admin-track)]">
                  <div
                    className="h-full rounded-full bg-[var(--admin-accent)]"
                    style={{ width: `${String((value / largest) * 100)}%` }}
                  />
                </div>
              </li>
            ))}
            {purposes.length === 0 && <li className="text-muted text-sm">Nothing spent yet.</li>}
          </ul>
        </div>
      </div>
      <BarChart
        title="Spend per day, last 30 days"
        days={days}
        series={[{ key: 'value', label: 'Spend', colour: '#1f66c4' }]}
        format={dollars}
      />
    </div>
  );
}

const INSIGHT_ICONS: Record<InsightArea, ReactNode> = {
  accounts: <Users size={16} aria-hidden />,
  questions: <MessageCircleQuestion size={16} aria-hidden />,
  documents: <FileText size={16} aria-hidden />,
  reconciliations: <GitCompareArrows size={16} aria-hidden />,
};

/** ISO times read as dates; enum values read as words. */
function cell(value: string): string {
  if (/^\d{4}-\d{2}-\d{2}T/.test(value)) return when(value);
  if (/^[A-Z][A-Z_]+$/.test(value) || value in NAMES) return words(value);
  return value;
}

/** The detailed page behind one of the overview's tiles. */
function InsightTab({ area }: { area: InsightArea }) {
  const insight = useQuery({
    queryKey: [...ADMIN_QUERY_KEY, 'insight', area],
    queryFn: () => fetchInsight(area),
  });
  const [filter, setFilter] = useState('');
  if (insight.isPending) return <Loading>Loading the details…</Loading>;
  if (insight.isError) return <FormAlert tone="error">{describeError(insight.error)}</FormAlert>;
  const { tiles, breakdowns, daily, daily_label: dailyLabel, columns, rows } = insight.data;
  const needle = filter.trim().toLowerCase();
  const shown =
    needle === ''
      ? rows
      : rows.filter((row) => row.some((v) => cell(v).toLowerCase().includes(needle)));
  return (
    <div className="space-y-5">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {tiles.map((tile, index) => (
          <Stat
            key={tile.label}
            icon={index === 0 ? INSIGHT_ICONS[area] : null}
            label={tile.label}
            value={tile.value}
            note={tile.note}
          />
        ))}
      </div>
      <BarChart
        title={`${dailyLabel}, last 30 days`}
        days={daily.map((d) => ({ day: d.day, value: d.count }))}
        series={[{ key: 'value', label: dailyLabel, colour: '#1f66c4' }]}
      />
      <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-3">
        {breakdowns.map((breakdown) => (
          <Breakdown key={breakdown.title} title={breakdown.title} counts={breakdown.counts} />
        ))}
      </div>
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-display text-lg font-semibold">{`Latest ${String(rows.length)}`}</h2>
          <input
            type="search"
            aria-label="Filter the latest rows"
            placeholder="Filter these rows"
            value={filter}
            onChange={(event) => {
              setFilter(event.target.value);
            }}
            className="border-line bg-solid w-full max-w-xs rounded-xl border px-3 py-2 text-sm outline-none focus:ring-4 focus:ring-[#1f66c4]/15"
          />
        </div>
        <div className={TABLE}>
          <table className="w-full min-w-[48rem] text-left text-sm">
            <thead className="text-muted border-line border-b text-xs">
              <tr>
                {columns.map((column) => (
                  <th key={column} className="px-4 py-3 font-medium">
                    {column}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {shown.map((row, index) => (
                <tr key={index} className="border-line border-b last:border-0">
                  {row.map((value, column) => (
                    <td
                      key={column}
                      className={`px-4 py-2.5 ${column === 0 ? 'text-muted text-xs whitespace-nowrap' : ''}`}
                    >
                      {cell(value)}
                    </td>
                  ))}
                </tr>
              ))}
              {shown.length === 0 && (
                <tr>
                  <td colSpan={columns.length} className="text-muted px-4 py-6">
                    Nothing to show.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

function AccountsInsight() {
  return <InsightTab area="accounts" />;
}
function QuestionsInsight() {
  return <InsightTab area="questions" />;
}
function DocumentsInsight() {
  return <InsightTab area="documents" />;
}
function ReconciliationsInsight() {
  return <InsightTab area="reconciliations" />;
}

export {
  AccountsInsight,
  QuestionsInsight,
  DocumentsInsight,
  ReconciliationsInsight,
  ActivityTab as ActivitySection,
  EscalationsTab as EscalationsSection,
  LawSection,
  OverviewTab as OverviewSection,
  SpendSection,
  UsersTab as UsersSection,
};
