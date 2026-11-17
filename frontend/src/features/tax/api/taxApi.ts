// UC-10 and UC-11 calls. Questions and calculations are worked in the background:
// the client polls each until it completes.
import { apiClient, toApiError } from '../../../shared/lib/apiClient';
import type { components } from '../../../shared/lib/apiTypes';

type Schemas = components['schemas'];
export type Question = Schemas['QuestionResponse'];
export type QuestionSummary = Schemas['QuestionSummaryResponse'];
export type Evidence = Schemas['EvidenceResponse'];
export type QueryOutcome = Schemas['QueryOutcome'];
export type EffectiveDateSource = Schemas['EffectiveDateSource'];
export type RetrievalMode = Schemas['RetrievalMode'];
export type CalculationType = Schemas['CalculationTypeResponse'];
export type CalculationInput = Schemas['CalculationInputResponse'];
export type Calculation = Schemas['CalculationResponse'];
export type CalculationSummary = Schemas['CalculationSummaryResponse'];
export type CalculationOutcome = Schemas['CalculationOutcome'];
export type RunStatus = Schemas['RunStatus'];

export const QUESTIONS_QUERY_KEY = ['tax-questions'] as const;
export const conversationQueryKey = (conversationId: string) =>
  ['tax-conversations', conversationId] as const;
export const calculationTypesQueryKey = (taxYear: number | null) =>
  ['tax-calculation-types', taxYear] as const;
export const CALCULATIONS_QUERY_KEY = ['tax-calculations'] as const;
export const calculationQueryKey = (calculationId: string) =>
  ['tax-calculations', calculationId] as const;

/** States in which the worker still owns the request; the UI polls until it leaves them. */
export const WORKING_STATUSES: readonly RunStatus[] = ['QUEUED', 'RUNNING'];

async function call<T>(request: () => Promise<{ data: T }>): Promise<T> {
  try {
    return (await request()).data;
  } catch (error: unknown) {
    throw toApiError(error);
  }
}

export interface QuestionChoice {
  question: string;
  taxYear: number | null;
  conversationId: string | null;
}

/** UC-10 step 1; a follow-up names its conversation (A3.8). */
export function askQuestion({
  question,
  taxYear,
  conversationId,
}: QuestionChoice): Promise<Question> {
  return call(() =>
    apiClient.post<Question>('/tax-questions', {
      question,
      tax_year: taxYear,
      conversation_id: conversationId,
    }),
  );
}

export function getConversation(conversationId: string): Promise<Question[]> {
  return call(() => apiClient.get<Question[]>(`/tax-conversations/${conversationId}`));
}

export function listQuestions(): Promise<QuestionSummary[]> {
  return call(() => apiClient.get<QuestionSummary[]>('/tax-questions'));
}

/** UC-11 steps 1 and 4, pre-filled from a confirmed certificate of that year (A1.5). */
export function listCalculationTypes(taxYear: number | null): Promise<CalculationType[]> {
  return call(() =>
    apiClient.get<CalculationType[]>('/tax-calculation-types', {
      params: taxYear === null ? {} : { tax_year: taxYear },
    }),
  );
}

export interface SalaryTaxInputs {
  taxYear: number;
  taxableIncome: string;
  salaryExceeds75Percent: boolean;
  taxAlreadyDeducted: string;
}

/** UC-11 step 5; changing an input requests a new calculation (A2.10). */
export function requestCalculation(inputs: SalaryTaxInputs): Promise<Calculation> {
  return call(() =>
    apiClient.post<Calculation>('/tax-calculations', {
      rule_id: 'salary_tax',
      tax_year: inputs.taxYear,
      taxable_income: inputs.taxableIncome.replaceAll(',', '').trim(),
      salary_exceeds_75_percent: inputs.salaryExceeds75Percent,
      tax_already_deducted:
        inputs.taxAlreadyDeducted.trim() === ''
          ? null
          : inputs.taxAlreadyDeducted.replaceAll(',', '').trim(),
    }),
  );
}

export function getCalculation(calculationId: string): Promise<Calculation> {
  return call(() => apiClient.get<Calculation>(`/tax-calculations/${calculationId}`));
}

export function listCalculations(): Promise<CalculationSummary[]> {
  return call(() => apiClient.get<CalculationSummary[]>('/tax-calculations'));
}

// The chat's conversations: the history, renaming and deleting, and the
// documents, imports, runs and calculations shown in each.
export type ConversationSummaryResponse = Schemas['ConversationSummaryResponse'];
export type ConversationItem = Schemas['ConversationItemResponse'];
export type ConversationItemKind = Schemas['ConversationItemKind'];

export const CONVERSATIONS_QUERY_KEY = ['conversations'] as const;
export const conversationItemsQueryKey = (conversationId: string) =>
  ['conversations', conversationId, 'items'] as const;

export function listConversations(): Promise<ConversationSummaryResponse[]> {
  return call(() => apiClient.get<ConversationSummaryResponse[]>('/conversations'));
}

/** A chat that begins with an upload or a calculation, before any question. */
export function startConversation(): Promise<{ conversation_id: string }> {
  return call(() => apiClient.post<{ conversation_id: string }>('/conversations'));
}

export function renameConversation(
  conversationId: string,
  title: string,
): Promise<ConversationSummaryResponse> {
  return call(() =>
    apiClient.patch<ConversationSummaryResponse>(`/conversations/${conversationId}`, { title }),
  );
}

export async function deleteConversation(conversationId: string): Promise<void> {
  await call(() => apiClient.delete<undefined>(`/conversations/${conversationId}`));
}

export function listConversationItems(conversationId: string): Promise<ConversationItem[]> {
  return call(() => apiClient.get<ConversationItem[]>(`/conversations/${conversationId}/items`));
}

/** Take an item out of a chat; the document or other work stays in the account. */
export async function unlinkConversationItem(
  conversationId: string,
  itemId: string,
): Promise<void> {
  await call(() => apiClient.delete(`/conversations/${conversationId}/items/${itemId}`));
}

export function linkConversationItem(
  conversationId: string,
  kind: ConversationItemKind,
  subjectId: string,
): Promise<ConversationItem> {
  return call(() =>
    apiClient.post<ConversationItem>(`/conversations/${conversationId}/items`, {
      kind,
      subject_id: subjectId,
    }),
  );
}
