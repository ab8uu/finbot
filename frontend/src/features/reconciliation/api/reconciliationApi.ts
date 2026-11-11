// UC-08 and UC-09 calls. Runs are worked in the background: the client polls
// a run until it completes, which is how the user is told the report is ready.
import { apiClient, toApiError } from '../../../shared/lib/apiClient';
import type { components } from '../../../shared/lib/apiTypes';

type Schemas = components['schemas'];
export type Run = Schemas['RunResponse'];
export type RunReport = Schemas['RunReportResponse'];
export type Finding = Schemas['FindingResponse'];
export type FindingDetail = Schemas['FindingDetailResponse'];
export type Thresholds = Schemas['ThresholdsBody'];
export type RunStatus = Schemas['RunStatus'];
export type FindingType = Schemas['FindingType'];
export type Severity = Schemas['Severity'];
export type MatchMethod = Schemas['MatchMethod'];
export type ResolutionStatus = Schemas['ResolutionStatus'];
export type PairedMonth = Schemas['PairedMonthResponse'];
export type RecordView = Schemas['RecordResponse'];
export type ReconcilableDocument = Schemas['DocumentResponse'];

export const RUNS_QUERY_KEY = ['reconciliation-runs'] as const;
export const runQueryKey = (runId: string) => ['reconciliation-runs', runId] as const;
export const findingQueryKey = (findingId: string) => ['findings', findingId] as const;
export const RECONCILABLE_DOCUMENTS_QUERY_KEY = ['documents', 'reconcilable'] as const;

/** States in which the worker still owns the run; the UI polls until it leaves them. */
export const WORKING_RUN_STATUSES: readonly RunStatus[] = ['QUEUED', 'RUNNING'];
export const DEFAULT_THRESHOLDS: Thresholds = {
  match_threshold: 0.85,
  probable_threshold: 0.6,
  amount_tolerance: 0.1,
};

async function call<T>(request: () => Promise<{ data: T }>): Promise<T> {
  try {
    return (await request()).data;
  } catch (error: unknown) {
    throw toApiError(error);
  }
}

/** Certificates a run may cover: confirmed ones only (UC-08 precondition 2). */
export async function listReconcilableDocuments(): Promise<ReconcilableDocument[]> {
  const documents = await call(() => apiClient.get<ReconcilableDocument[]>('/documents'));
  // A statement is reconciled through its imported rows, not as a document.
  return documents.filter(
    (document) => document.status === 'EXTRACTED' && document.document_type !== 'BANK_STATEMENT',
  );
}

export interface RunChoice {
  documentIds: string[];
  importIds: string[];
  thresholds: Thresholds;
}

/** UC-08 step 3. */
export function requestRun({ documentIds, importIds, thresholds }: RunChoice): Promise<Run> {
  return call(() =>
    apiClient.post<Run>('/reconciliation-runs', {
      document_ids: documentIds,
      import_ids: importIds,
      thresholds,
    }),
  );
}

/** A2.11: the same choice with new thresholds, as a new run. */
export function rerun(runId: string, thresholds: Thresholds): Promise<Run> {
  return call(() => apiClient.post<Run>(`/reconciliation-runs/${runId}/reruns`, { thresholds }));
}

export function listRuns(): Promise<Run[]> {
  return call(() => apiClient.get<Run[]>('/reconciliation-runs'));
}

export function getReport(runId: string): Promise<RunReport> {
  return call(() => apiClient.get<RunReport>(`/reconciliation-runs/${runId}`));
}

export function getFinding(findingId: string): Promise<FindingDetail> {
  return call(() => apiClient.get<FindingDetail>(`/findings/${findingId}`));
}

/** UC-09 step 6. */
export function acceptFinding(findingId: string, reason: string): Promise<Finding> {
  return call(() => apiClient.post<Finding>(`/findings/${findingId}/acceptance`, { reason }));
}

/** UC-09 step 7: no case is created; the case summary is stored for later. */
export function escalateFinding(findingId: string): Promise<Finding> {
  return call(() => apiClient.post<Finding>(`/findings/${findingId}/escalation`));
}

export type Correction = { recordId: string; amount: string } | { recordId: string; remove: true };

/** UC-09 step 5: correct the record; the server re-checks this finding only. */
export function resolveFinding(findingId: string, correction: Correction): Promise<Finding> {
  const body =
    'amount' in correction
      ? { record_id: correction.recordId, amount: correction.amount }
      : { record_id: correction.recordId, remove: true };
  return call(() => apiClient.post<Finding>(`/findings/${findingId}/resolution`, body));
}
