// The admin dashboard's calls. The server refuses every one of them unless the
// signed-in account is a Platform Admin.
import { apiClient, toApiError } from '../../../shared/lib/apiClient';
import type { components } from '../../../shared/lib/apiTypes';

type Schemas = components['schemas'];
export type Overview = Schemas['OverviewResponse'];
export type AdminUser = Schemas['AdminUserResponse'];
export type UserPage = Schemas['UserPageResponse'];
export type AuditEntry = Schemas['AuditEntryResponse'];
export type Escalation = Schemas['EscalationResponse'];
export type Insight = Schemas['InsightResponse'];
export type InsightArea = Insight['area'];
export type Role = AdminUser['role'];
export type AccountAction = 'suspend' | 'reinstate' | 'unlock' | 'sign-out';

export const ADMIN_QUERY_KEY = ['admin'] as const;

async function call<T>(request: () => Promise<{ data: T }>): Promise<T> {
  try {
    return (await request()).data;
  } catch (error: unknown) {
    throw toApiError(error);
  }
}

/** The detailed page behind one of the overview's four tiles. */
export function fetchInsight(area: InsightArea): Promise<Insight> {
  return call(() => apiClient.get<Insight>(`/admin/insights/${area}`));
}

export function fetchOverview(): Promise<Overview> {
  return call(() => apiClient.get<Overview>('/admin/overview'));
}

/** The user list's search, filters and order; empty values mean "any". */
export interface UserFilters {
  search: string;
  role: '' | 'CITIZEN' | 'TAX_PROFESSIONAL' | 'PLATFORM_ADMIN';
  state: '' | 'active' | 'suspended' | 'locked' | 'unverified' | 'no_consent';
  sort: 'newest' | 'oldest' | 'name' | 'last_seen';
}

export const NO_FILTERS: UserFilters = { search: '', role: '', state: '', sort: 'newest' };

export function fetchUsers(filters: UserFilters, offset: number, limit = 25): Promise<UserPage> {
  const params = {
    search: filters.search,
    sort: filters.sort,
    offset,
    limit,
    ...(filters.role === '' ? {} : { role: filters.role }),
    ...(filters.state === '' ? {} : { state: filters.state }),
  };
  return call(() => apiClient.get<UserPage>('/admin/users', { params }));
}

export function fetchAudit(action: string, limit = 100): Promise<AuditEntry[]> {
  return call(() => apiClient.get<AuditEntry[]>('/admin/audit', { params: { action, limit } }));
}

export function fetchEscalations(): Promise<Escalation[]> {
  return call(() => apiClient.get<Escalation[]>('/admin/escalations', { params: { limit: 100 } }));
}

export async function actOnAccount(userId: string, action: AccountAction): Promise<void> {
  await call(() => apiClient.post<unknown>(`/admin/users/${userId}/${action}`));
}

export async function setRole(userId: string, role: Role): Promise<void> {
  await call(() => apiClient.put<unknown>(`/admin/users/${userId}/role`, { role }));
}
