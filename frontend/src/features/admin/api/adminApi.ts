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

export function fetchOverview(): Promise<Overview> {
  return call(() => apiClient.get<Overview>('/admin/overview'));
}

export function fetchUsers(search: string, offset: number, limit = 25): Promise<UserPage> {
  return call(() => apiClient.get<UserPage>('/admin/users', { params: { search, offset, limit } }));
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
