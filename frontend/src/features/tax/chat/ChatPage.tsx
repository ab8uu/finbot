// The conversation (UC-10, follow-ups A3.8). A new chat opens on a greeting and
// suggestions; once asked, the question joins the thread at once and FinBot's
// reply fills in as the worker finishes. The conversation lives in the URL.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

import { describeError } from '../../../shared/lib/problemMessages';
import { useSession } from '../../../shared/session/useSession';
import {
  askQuestion,
  conversationQueryKey,
  getConversation,
  QUESTIONS_QUERY_KEY,
  WORKING_STATUSES,
} from '../api/taxApi';
import { AssistantMessage, UserMessage } from './ChatMessages';
import { Composer } from './Composer';

export const POLL_INTERVAL_MS = 2000;

const SUGGESTIONS = [
  { title: 'How is tax on my salary worked out?', hint: 'Tax year 2026', lang: 'en' },
  { title: 'میری تنخواہ پر ٹیکس کون کاٹتا ہے؟', hint: 'Urdu', lang: 'ur' },
  { title: 'Kya 12 lakh salary par surcharge lagta hai?', hint: 'Roman Urdu', lang: 'en' },
  { title: 'What changed in salary tax for 2027?', hint: 'Compare tax years', lang: 'en' },
] as const;

function Greeting({ onPick }: { onPick: (text: string) => void }) {
  const { account } = useSession();
  const first = account?.full_name.split(' ')[0] ?? 'there';
  return (
    <div className="animate-rise space-y-8">
      <h1 className="text-4xl leading-tight font-medium tracking-tight sm:text-5xl">
        <span className="from-accent bg-gradient-to-r via-[#d98a55] to-[#7d6bd1] bg-clip-text text-transparent">
          {`Hello, ${first}`}
        </span>
        <span className="text-faint block font-serif text-3xl sm:text-4xl">
          How can I help with your taxes today?
        </span>
      </h1>
      <ul aria-label="Suggestions" className="grid gap-3 sm:grid-cols-2">
        {SUGGESTIONS.map((suggestion, index) => (
          <li
            key={suggestion.title}
            style={{ animationDelay: `${String(80 * index)}ms` }}
            className="animate-rise"
          >
            <button
              type="button"
              onClick={() => {
                onPick(suggestion.title);
              }}
              className="group border-line bg-surface hover:border-accent/50 hover:shadow-float h-full w-full rounded-2xl border p-4 text-left transition-all hover:-translate-y-0.5"
            >
              <span lang={suggestion.lang} dir="auto" className="block text-[15px]">
                {suggestion.title}
              </span>
              <span className="text-faint group-hover:text-accent mt-2 block text-xs">
                {suggestion.hint}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function ChatPage({ attach }: { attach?: ReactNode }) {
  const { conversationId } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [pending, setPending] = useState<string | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  const conversation = useQuery({
    queryKey: conversationQueryKey(conversationId ?? ''),
    queryFn: () => getConversation(conversationId ?? ''),
    enabled: conversationId !== undefined,
    refetchInterval: (query) =>
      (query.state.data ?? []).some((q) => WORKING_STATUSES.includes(q.status))
        ? POLL_INTERVAL_MS
        : false,
  });
  const settled = (conversation.data ?? []).filter(
    (q) => !WORKING_STATUSES.includes(q.status),
  ).length;
  useEffect(() => {
    void queryClient.invalidateQueries({ queryKey: QUESTIONS_QUERY_KEY });
  }, [settled, queryClient]);

  const ask = useMutation({
    mutationFn: askQuestion,
    onSuccess: async (asked) => {
      await queryClient.invalidateQueries({ queryKey: QUESTIONS_QUERY_KEY });
      await queryClient.invalidateQueries({
        queryKey: conversationQueryKey(asked.conversation_id),
      });
      setPending(null);
      if (asked.conversation_id !== conversationId) {
        await navigate(`/c/${asked.conversation_id}`);
      }
    },
    onError: () => {
      setPending(null);
    },
  });

  const send = (text: string, taxYear: number | null) => {
    setPending(text);
    ask.mutate({ question: text, taxYear, conversationId: conversationId ?? null });
  };

  const messages = conversation.data ?? [];
  // Follow the newest message as it arrives and as each reply finishes.
  const progress = messages.map((m) => m.status).join();
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages.length, pending, progress]);

  const empty = conversationId === undefined && pending === null;
  return (
    <main className="flex h-full min-h-0 flex-col">
      <div className="scroll-thin flex-1 overflow-y-auto">
        <div
          className={`mx-auto w-full max-w-3xl px-4 ${empty ? 'flex min-h-full flex-col justify-center py-10' : 'space-y-8 py-8'}`}
        >
          {empty ? (
            <Greeting
              onPick={(text) => {
                send(text, null);
              }}
            />
          ) : (
            <>
              {conversation.isPending && conversationId !== undefined && (
                <p role="status" className="text-muted text-sm">
                  Loading the conversation…
                </p>
              )}
              {conversation.isError && (
                <p className="bg-danger-soft text-danger rounded-xl px-3 py-2 text-sm">
                  {describeError(conversation.error)}
                </p>
              )}
              {messages.map((question) => (
                <section key={question.query_id} aria-label="Question" className="space-y-6">
                  <UserMessage text={question.question ?? 'Your question'} />
                  <AssistantMessage question={question} />
                </section>
              ))}
              {pending !== null && <UserMessage text={pending} />}
            </>
          )}
          <div ref={bottom} />
        </div>
      </div>
      <div className="bg-gradient-to-t from-[var(--color-paper)] via-[var(--color-paper)] to-transparent px-4 pt-2 pb-4">
        <div className="mx-auto w-full max-w-3xl space-y-2">
          {ask.isError && (
            <p className="bg-danger-soft text-danger rounded-xl px-3 py-2 text-sm">
              {describeError(ask.error)}
            </p>
          )}
          <Composer
            onSend={send}
            sending={ask.isPending}
            attach={attach}
            autoFocus
            placeholder={empty ? 'Ask FinBot anything about your tax…' : 'Ask a follow-up…'}
          />
          <p className="text-faint text-center text-xs">
            FinBot gives decision support, not legal or tax advice. Every answer is checked against
            the law before you see it.
          </p>
        </div>
      </div>
    </main>
  );
}
