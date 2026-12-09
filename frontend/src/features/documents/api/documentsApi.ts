import { apiClient, toApiError } from '../../../shared/lib/apiClient';
import type { components } from '../../../shared/lib/apiTypes';

type Schemas = components['schemas'];
export type DocumentSummary = Schemas['DocumentResponse'];
export type DocumentDetail = Schemas['DocumentDetailResponse'];
export type DocumentField = Schemas['FieldResponse'];
export type FieldCheck = Schemas['FieldCheckResponse'];
export type DocumentStatus = DocumentSummary['status'];
export type DocumentType = DocumentSummary['document_type'];
export type RejectionReason = NonNullable<DocumentSummary['rejection_reason']>;

export const DOCUMENTS_QUERY_KEY = ['documents'] as const;
export const documentQueryKey = (documentId: string) => ['documents', documentId] as const;

export const PROCESSING_STATUSES: readonly DocumentStatus[] = ['UPLOADED', 'MASKED', 'EXTRACTING'];

async function call<T>(request: () => Promise<{ data: T }>): Promise<T> {
  try {
    return (await request()).data;
  } catch (error: unknown) {
    throw toApiError(error);
  }
}

export interface UploadRequest {
  file: File;
  documentType?: DocumentType;
  taxYear: number;
}

export function uploadDocument({
  file,
  documentType,
  taxYear,
}: UploadRequest): Promise<DocumentSummary> {
  return call(() =>
    apiClient.post<DocumentSummary>('/documents', file, {
      params: {
        tax_year: taxYear,
        ...(documentType === undefined ? {} : { document_type: documentType }),
      },
      headers: { 'Content-Type': file.type },
    }),
  );
}

export function importStatementRecords(documentId: string): Promise<{ importId: string }> {
  return call(async () => {
    const { data } = await apiClient.post<Schemas['ImportPreviewResponse']>(
      `/transaction-imports/from-document/${documentId}`,
    );
    return { data: { importId: data.transaction_import.import_id } };
  });
}

export function listDocuments(): Promise<DocumentSummary[]> {
  return call(() => apiClient.get<DocumentSummary[]>('/documents'));
}

export function getDocument(documentId: string): Promise<DocumentDetail> {
  return call(() => apiClient.get<DocumentDetail>(`/documents/${documentId}`));
}

export function getPageImage(documentId: string, page: number): Promise<Blob> {
  return call(() =>
    apiClient.get<Blob>(`/documents/${documentId}/pages/${String(page)}`, {
      responseType: 'blob',
    }),
  );
}

export function checkField(
  documentId: string,
  fieldName: string,
  value: string,
): Promise<FieldCheck> {
  return call(() =>
    apiClient.post<FieldCheck>(`/documents/${documentId}/field-checks`, {
      field_name: fieldName,
      value,
    }),
  );
}

export function confirmDocument(
  documentId: string,
  corrections: Record<string, string>,
): Promise<DocumentSummary> {
  return call(() =>
    apiClient.post<DocumentSummary>(`/documents/${documentId}/confirmation`, { corrections }),
  );
}

export async function discardDocument(documentId: string): Promise<void> {
  await call(() => apiClient.delete(`/documents/${documentId}`));
}
