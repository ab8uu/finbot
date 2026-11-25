// UC-10: ask a tax question in English, Urdu or Roman Urdu, and follow up in the
// same conversation (A3.8). The conversation lives in the URL, so a refresh keeps
// it; it is polled while any question in it is still being worked on.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { SubmitButton } from '../../../shared/components/SubmitButton';
import { ApiError } from '../../../shared/lib/http';
import { describeError, describeFieldProblem } from '../../../shared/lib/problemMessages';
import {
  askQuestion,
  conversationQueryKey,
  getConversation,
  QUESTIONS_QUERY_KEY,
  WORKING_STATUSES,
} from '../api/taxApi';
import { QuestionCard } from '../components/QuestionCard';
import { FIELD_REASON_TEXT } from '../taxWording';
import { Loading } from '../../../shared/components/Loading';

export const POLL_INTERVAL_MS = 2000;
export const TAX_YEARS = [2027, 2026] as const;
const MAX_QUESTION_LENGTH = 1000;

function askProblem(error: unknown): string {
  const field = error instanceof ApiError ? error.fieldProblems[0] : undefined;
  if (field === undefined) {
    return describeError(error);
  }
  if (field.field === 'question' && field.reason === 'too_long') {
    return 'Keep the question under 1,000 characters.';
  }
  return FIELD_REASON_TEXT[field.reason] ?? describeFieldProblem(field);
}

function Conversation({ conversationId }: { conversationId: string }) {
  const conversation = useQuery({
    queryKey: conversationQueryKey(conversationId),
    queryFn: () => getConversation(conversationId),
    refetchInterval: (query) =>
      (query.state.data ?? []).some((q) => WORKING_STATUSES.includes(q.status))
        ? POLL_INTERVAL_MS
        : false,
  });
  if (conversation.isPending) {
    return <Loading>Loading the conversation…</Loading>;
  }
  if (conversation.isError) {
    return <FormAlert tone="error">{describeError(conversation.error)}</FormAlert>;
  }
  return (
    <div className="space-y-4">
      {conversation.data.map((question) => (
        <QuestionCard key={question.query_id} question={question} />
      ))}
    </div>
  );
}

export function AskPage() {
  const [search, setSearch] = useSearchParams();
  const conversationId = search.get('conversation');
  const queryClient = useQueryClient();
  const [question, setQuestion] = useState('');
  const [taxYear, setTaxYear] = useState<string>('');
  const ask = useMutation({
    mutationFn: askQuestion,
    onSuccess: async (asked) => {
      setQuestion('');
      await queryClient.invalidateQueries({ queryKey: QUESTIONS_QUERY_KEY });
      await queryClient.invalidateQueries({
        queryKey: conversationQueryKey(asked.conversation_id),
      });
      setSearch({ conversation: asked.conversation_id });
    },
  });

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    ask.mutate({
      question,
      taxYear: taxYear === '' ? null : Number(taxYear),
      conversationId,
    });
  };

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-8">
      <h1 className="text-2xl font-bold">Ask a tax question</h1>
      <p className="text-gray-700">
        Ask about income tax on salary in English, اردو or Roman Urdu. FinBot answers only from the
        Income Tax Ordinance, 2001, and shows an answer only when it has checked every claim against
        the law.
      </p>
      {conversationId !== null && (
        <>
          <Conversation conversationId={conversationId} />
          <p>
            <Link to="/ask" className="underline">
              Start a new conversation
            </Link>
          </p>
        </>
      )}
      <form noValidate onSubmit={submit} className="space-y-4">
        <div className="space-y-1">
          <label htmlFor="question" className="block font-medium">
            {conversationId === null ? 'Your question' : 'Ask a follow-up question'}
          </label>
          <textarea
            id="question"
            dir="auto"
            rows={3}
            maxLength={MAX_QUESTION_LENGTH}
            value={question}
            onChange={(event) => {
              setQuestion(event.target.value);
            }}
            className="w-full rounded border border-gray-400 px-3 py-2"
          />
          <p className="text-sm text-gray-600">
            Leave out names, CNICs and account numbers. FinBot removes any it finds before anything
            else reads your question.
          </p>
        </div>
        <div className="space-y-1">
          <label htmlFor="tax-year" className="block font-medium">
            Tax year
          </label>
          <select
            id="tax-year"
            value={taxYear}
            onChange={(event) => {
              setTaxYear(event.target.value);
            }}
            className="rounded border border-gray-400 px-3 py-2"
          >
            <option value="">The one my question names, or the current one</option>
            {TAX_YEARS.map((year) => (
              <option key={year} value={String(year)}>
                {`Tax year ${String(year)} (July ${String(year - 1)} – June ${String(year)})`}
              </option>
            ))}
          </select>
        </div>
        {ask.isError && <FormAlert tone="error">{askProblem(ask.error)}</FormAlert>}
        <SubmitButton isPending={ask.isPending} label="Ask" pendingLabel="Sending…" />
      </form>
    </main>
  );
}
