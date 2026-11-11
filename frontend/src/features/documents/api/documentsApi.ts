// UC-04 and UC-06 calls. The upload sends the file itself as the request body
// (not a multipart form), matching the backend, which keeps uploads in memory.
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

/** States in which the worker still owns the document; the UI polls until it leaves them. */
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
  documentType: DocumentType;
  taxYear: number;
}

/** UC-04 steps 1-3. The document is processed in the background. */
export function uploadDocument({
  file,
  documentType,
  taxYear,
}: UploadRequest): Promise<DocumentSummary> {
  return call(() =>
    apiClient.post<DocumentSummary>('/documents', file, {
      params: { document_type: documentType, tax_year: taxYear },
      headers: { 'Content-Type': file.type },
    }),
  );
}

/** FR-DOC-01: a confirmed statement's rows, offered for mapping like an uploaded CSV. */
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

/** One page as an image. Fetched with the session's token, so it cannot be a plain <img src>. */
export function getPageImage(documentId: string, page: number): Promise<Blob> {
  return call(() =>
    apiClient.get<Blob>(`/documents/${documentId}/pages/${String(page)}`, {
      responseType: 'blob',
    }),
  );
}

/** UC-06 step 6: would this value be accepted? Nothing is saved. */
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

/** UC-06 steps 7-8: every correction and the confirmation, saved together. */
export function confirmDocument(
  documentId: string,
  corrections: Record<string, string>,
): Promise<DocumentSummary> {
  return call(() =>
    apiClient.post<DocumentSummary>(`/documents/${documentId}/confirmation`, { corrections }),
  );
}

/** UC-04 A3.11: the content is destroyed; the record remains for the audit trail. */
export async function discardDocument(documentId: string): Promise<void> {
  await call(() => apiClient.delete(`/documents/${documentId}`));
}
