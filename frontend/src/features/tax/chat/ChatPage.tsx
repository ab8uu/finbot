// The conversation (UC-10, follow-ups A3.8). A new chat opens on a greeting and
// suggestions; once asked, the question joins the thread at once and FinBot's
// reply fills in as the worker finishes. The conversation lives in the URL.
//
// Everything is done from the one chat box: the message's own words make it a
// calculation (UC-11) or a reconciliation (UC-08) (see intent.ts), and the + menu adds a
// document or bank records (UC-04, UC-07); they wait in the composer until
// the message is sent, so a question can go with them. Each is linked to the conversation and
// shown in the thread, in order with the questions, when the chat is reopened.
// Work from other features is drawn by the route that composes this page.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError, UserFacingError } from '../../../shared/lib/problemMessages';
import { useSession } from '../../../shared/session/useSession';
import {
  askQuestion,
  conversationItemsQueryKey,
  conversationQueryKey,
  CONVERSATIONS_QUERY_KEY,
  getConversation,
  linkConversationItem,
  unlinkConversationItem,
  listConversationItems,
  QUESTIONS_QUERY_KEY,
  requestCalculation,
  startConversation,
  WORKING_STATUSES,
  type ConversationItem,
  type ConversationItemKind,
  type Question,
} from '../api/taxApi';
import { CalculationCard } from './CalculationCard';
import { AssistantMessage, UserMessage, WorkingIndicator } from './ChatMessages';
import type { Attachment } from './Attachments';
import { Composer } from './Composer';
import { ItemActions } from './ItemActions';
import { currentTaxYear, readIncome } from './income';
import { detectIntent, withoutYears } from './intent';
import { POLL_INTERVAL_MS } from './polling';

export { POLL_INTERVAL_MS };

/** What a composing route may do in the chat: add work to it. */
export interface ChatActions {
  /** Link the user's own work to this chat, starting the chat first if it is new. */
  attach: (kind: ConversationItemKind, subjectId: string) => Promise<void>;
  /** Add a file to the composer; it is uploaded when the message is sent. */
  stage: (attachment: Attachment) => void;
  /** Do some work for the chat: the composer waits, and a failure is shown above it. */
  run: (task: () => Promise<void>) => void;
  /** The tax year chosen in the composer, or the current one. */
  taxYear: number;
}

export interface ChatPageProps {
  /** The + menu, given what it may do. */
  plus?: (actions: ChatActions) => ReactNode;
  /** Work other features own: documents, imports, reconciliation runs. */
  renderItem?: (item: ConversationItem) => ReactNode;
  /** Erase an item's work from the account (documents); absent means it can only be removed. */
  deleteItem?: (item: ConversationItem) => Promise<void>;
  /** Reconcile mode: start a run from the user's records and attach it. */
  reconcile?: (actions: ChatActions) => Promise<void>;
}

type ThreadEntry =
  | { at: string; key: string; question: Question }
  | { at: string; key: string; item: ConversationItem };

const NO_INCOME =
  'Tell me the income to calculate on - for example “tax on a salary of 36 lakh” or “1.5 lakh a month”.';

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
      <h1 className="font-display text-4xl leading-tight font-semibold tracking-[-0.03em] sm:text-6xl">
        <span className="brand-gradient brand-text">{`Hello, ${first}`}</span>
        <span className="ui-serif text-muted mt-1 block text-2xl font-medium sm:text-[2.6rem] sm:leading-tight">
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
              className="group glass card-light border-line hover:border-ink/40 hover:shadow-float h-full w-full rounded-2xl border p-4 text-left transition-all hover:-translate-y-1"
            >
              <span lang={suggestion.lang} dir="auto" className="block text-[15px]">
                {suggestion.title}
              </span>
              <span className="ui-mono text-faint group-hover:text-accent mt-2 block text-xs">
                {suggestion.hint}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function ChatPage({ plus, renderItem, deleteItem, reconcile }: ChatPageProps) {
  const { conversationId } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [pending, setPending] = useState<string | null>(null);
  // What was typed, by question id: the server shows a question's text only once
  // its personal details are masked, so until then the thread shows this instead.
  const [typed, setTyped] = useState<ReadonlyMap<string, string>>(new Map());
  const remember = (queryId: string, text: string) => {
    setTyped((known) => new Map(known).set(queryId, text));
  };
  const [taxYear, setTaxYear] = useState<number | null>(null);
  // Switching chats forgets the year the last chat named.
  const [yearChat, setYearChat] = useState(conversationId);
  if (yearChat !== conversationId) {
    setYearChat(conversationId);
    // A new chat becoming saved keeps the year it was started with.
    if (yearChat !== undefined) setTaxYear(null);
  }
  const bottom = useRef<HTMLDivElement>(null);
  const [staged, setStaged] = useState<Attachment[]>([]);

  const conversation = useQuery({
    queryKey: conversationQueryKey(conversationId ?? ''),
    queryFn: () => getConversation(conversationId ?? ''),
    enabled: conversationId !== undefined,
    refetchInterval: (query) =>
      (query.state.data ?? []).some((q) => WORKING_STATUSES.includes(q.status))
        ? POLL_INTERVAL_MS
        : false,
  });
  const items = useQuery({
    queryKey: conversationItemsQueryKey(conversationId ?? ''),
    queryFn: () => listConversationItems(conversationId ?? ''),
    enabled: conversationId !== undefined,
  });
  const settled = (conversation.data ?? []).filter(
    (q) => !WORKING_STATUSES.includes(q.status),
  ).length;
  useEffect(() => {
    void queryClient.invalidateQueries({ queryKey: CONVERSATIONS_QUERY_KEY });
  }, [settled, queryClient]);

  const refreshHistory = async (id: string) => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: QUESTIONS_QUERY_KEY }),
      queryClient.invalidateQueries({ queryKey: CONVERSATIONS_QUERY_KEY }),
      queryClient.invalidateQueries({ queryKey: conversationQueryKey(id) }),
      queryClient.invalidateQueries({ queryKey: conversationItemsQueryKey(id) }),
    ]);
    if (id !== conversationId) {
      await navigate(`/c/${id}`);
    }
  };

  const attach = async (kind: ConversationItemKind, subjectId: string) => {
    const id = conversationId ?? (await startConversation()).conversation_id;
    await linkConversationItem(id, kind, subjectId);
    await refreshHistory(id);
  };
  const work = useMutation({ mutationFn: (task: () => Promise<void>) => task() });
  const actions: ChatActions = {
    attach,
    stage: (attachment) => {
      setStaged((files) => [...files, attachment]);
    },
    run: (task) => {
      work.mutate(task);
    },
    taxYear: taxYear ?? currentTaxYear(),
  };

  const ask = useMutation({
    mutationFn: askQuestion,
    onSuccess: async (asked, variables) => {
      remember(asked.query_id, variables.question);
      await refreshHistory(asked.conversation_id);
      setPending(null);
    },
    onError: () => {
      setPending(null);
    },
  });

  // Calculate and reconcile modes: the work is started, then attached to the chat.
  const calculate = async (text: string, year: number) => {
    const income = readIncome(withoutYears(text));
    if (income === null) {
      throw new UserFacingError(NO_INCOME);
    }
    const calculation = await requestCalculation({
      taxYear: year,
      taxableIncome: income.yearly,
      salaryExceeds75Percent: true,
      taxAlreadyDeducted: '',
    });
    await attach('TAX_CALCULATION', calculation.calculation_id);
  };

  const send = (text: string) => {
    // What the message asks for, and its tax year, come from its words.
    // A chat keeps the last year a message named, so "for 2025-26" said once
    // covers the files and questions that follow.
    const intent = detectIntent(text);
    const mode = intent.mode;
    const year = intent.taxYear ?? taxYear;
    setTaxYear(year);
    work.reset();
    const files = staged;
    if (files.length > 0) {
      // The files go first, so a question about them is asked in the same chat.
      setStaged([]);
      if (text !== '' && mode === 'ask') setPending(text);
      work.mutate(async () => {
        let chat: string;
        try {
          // One chat for every file and the question sent with them.
          chat = conversationId ?? (await startConversation()).conversation_id;
          for (const file of files) {
            const linked = await file.upload(year ?? currentTaxYear());
            await linkConversationItem(chat, linked.kind, linked.subjectId);
          }
          await refreshHistory(chat);
        } finally {
          files.forEach((file) => {
            if (file.previewUrl !== undefined) URL.revokeObjectURL(file.previewUrl);
          });
        }
        if (text === '') return;
        if (mode === 'ask') {
          const asked = await askQuestion({
            question: text,
            taxYear: year,
            conversationId: chat,
          });
          remember(asked.query_id, text);
          await refreshHistory(asked.conversation_id);
          setPending(null);
        } else if (mode === 'calculate') {
          await calculate(text, year ?? currentTaxYear());
        } else if (reconcile !== undefined) {
          await reconcile({ ...actions, taxYear: year ?? currentTaxYear() });
        }
      });
      return;
    }
    if (mode === 'ask') {
      setPending(text);
      ask.mutate({ question: text, taxYear: year, conversationId: conversationId ?? null });
    } else if (mode === 'calculate') {
      work.mutate(() => calculate(text, year ?? currentTaxYear()));
    } else if (reconcile !== undefined) {
      work.mutate(() => reconcile({ ...actions, taxYear: year ?? currentTaxYear() }));
    }
  };

  const entries: ThreadEntry[] = [
    ...(conversation.data ?? []).map((question) => ({
      at: question.asked_at,
      key: question.query_id,
      question,
    })),
    ...(items.data ?? []).map((item) => ({ at: item.created_at, key: item.item_id, item })),
  ].sort((a, b) => a.at.localeCompare(b.at));

  // Follow the newest message as it arrives and as each reply finishes.
  const progress = (conversation.data ?? []).map((m) => m.status).join();
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [entries.length, pending, progress]);

  const busy = ask.isPending || work.isPending;
  const failure = ask.error ?? work.error;
  const empty = conversationId === undefined && pending === null && !work.isPending;
  return (
    <main className="flex h-full min-h-0 flex-col">
      <div className="scroll-thin flex-1 overflow-y-auto">
        <div
          className={`mx-auto w-full max-w-3xl px-4 ${empty ? 'flex min-h-full flex-col justify-center py-10' : 'space-y-8 py-8'}`}
        >
          {empty ? (
            <Greeting
              onPick={(text) => {
                send(text);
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
                <FormAlert tone="error">{describeError(conversation.error)}</FormAlert>
              )}
              {entries.map((entry) =>
                'question' in entry ? (
                  <section key={entry.key} aria-label="Question" className="space-y-6">
                    <UserMessage
                      text={
                        entry.question.question ??
                        typed.get(entry.question.query_id) ??
                        'Your question'
                      }
                    />
                    <AssistantMessage question={entry.question} />
                  </section>
                ) : (
                  <ItemActions
                    key={entry.key}
                    item={entry.item}
                    busy={busy}
                    onRemove={() => {
                      const { item } = entry;
                      const chat = conversationId ?? '';
                      work.mutate(async () => {
                        await unlinkConversationItem(chat, item.item_id);
                        await refreshHistory(chat);
                      });
                    }}
                    onDelete={
                      deleteItem === undefined || entry.item.kind !== 'DOCUMENT'
                        ? undefined
                        : () => {
                            const { item } = entry;
                            const chat = conversationId ?? '';
                            work.mutate(async () => {
                              await unlinkConversationItem(chat, item.item_id);
                              await deleteItem(item);
                              await refreshHistory(chat);
                            });
                          }
                    }
                  >
                    {entry.item.kind === 'TAX_CALCULATION' ? (
                      <CalculationCard calculationId={entry.item.subject_id} />
                    ) : (
                      renderItem?.(entry.item)
                    )}
                  </ItemActions>
                ),
              )}
              {pending !== null && <UserMessage text={pending} />}
              {(pending !== null || work.isPending) && (
                <div className="ml-11">
                  <WorkingIndicator />
                </div>
              )}
            </>
          )}
          <div ref={bottom} />
        </div>
      </div>
      <div className="px-4 pt-2 pb-4">
        <div className="mx-auto w-full max-w-3xl space-y-2">
          {failure !== null && (
            <FormAlert tone="error">{describeError(failure, { inline: true })}</FormAlert>
          )}
          <Composer
            onSend={send}
            sending={busy}
            plus={plus?.(actions)}
            attachments={staged}
            onRemoveAttachment={(id) => {
              setStaged((files) => files.filter((file) => file.id !== id));
            }}
            autoFocus
            followUp={!empty}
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
