import { apiClient, toApiError } from '../../../shared/lib/apiClient';
import type { components } from '../../../shared/lib/apiTypes';

type Schemas = components['schemas'];
export type TransactionImport = Schemas['ImportResponse'];
export type ImportPreview = Schemas['ImportPreviewResponse'];
export type ColumnMapping = Schemas['MappingBody'];
export type ImportStatus = Schemas['ImportStatus'];
export type RecordField = Schemas['RecordField'];
export type DateFormat = Schemas['DateFormat'];

export const IMPORTS_QUERY_KEY = ['transaction-imports'] as const;
export const importQueryKey = (importId: string) => ['transaction-imports', importId] as const;
export const previewQueryKey = (importId: string) =>
  ['transaction-imports', importId, 'preview'] as const;

export const WORKING_STATUSES: readonly ImportStatus[] = ['IMPORTING'];
export const XLSX_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';

async function call<T>(request: () => Promise<{ data: T }>): Promise<T> {
  try {
    return (await request()).data;
  } catch (error: unknown) {
    throw toApiError(error);
  }
}

export function recordFileType(file: File): string {
  const name = file.name.toLowerCase();
  if (name.endsWith('.xlsx')) return XLSX_TYPE;
  return name.endsWith('.json') ? 'application/json' : 'text/csv';
}

export function uploadRecords(file: File): Promise<ImportPreview> {
  return call(() =>
    apiClient.post<ImportPreview>('/transaction-imports', file, {
      params: { filename: file.name },
      headers: { 'Content-Type': recordFileType(file) },
    }),
  );
}

export function listImports(): Promise<TransactionImport[]> {
  return call(() => apiClient.get<TransactionImport[]>('/transaction-imports'));
}

export function getImport(importId: string): Promise<TransactionImport> {
  return call(() => apiClient.get<TransactionImport>(`/transaction-imports/${importId}`));
}

export function getPreview(importId: string): Promise<ImportPreview> {
  return call(() => apiClient.get<ImportPreview>(`/transaction-imports/${importId}/preview`));
}

export function confirmMapping(
  importId: string,
  mapping: ColumnMapping,
): Promise<TransactionImport> {
  return call(() =>
    apiClient.put<TransactionImport>(`/transaction-imports/${importId}/mapping`, mapping),
  );
}

export function downloadRejectedRows(importId: string): Promise<Blob> {
  return call(() =>
    apiClient.get<Blob>(`/transaction-imports/${importId}/rejected-rows`, {
      responseType: 'blob',
    }),
  );
}
