import {
  BookOpen,
  Calculator,
  Check,
  ChevronDown,
  Copy,
  ExternalLink,
  MessageCircleQuestion,
  Info,
  ShieldCheck,
} from 'lucide-react';
import { useState } from 'react';

import { LogoMark } from '../../../shared/components/Logo';
import { useSidePanel } from '../../../shared/panel/SidePanel';
import { WORKING_STATUSES, type Evidence, type Question } from '../api/taxApi';
import {
  CASE_REASON_TEXT,
  DATE_SOURCE_TEXT,
  DEGRADED_TEXT,
  ESCALATION_TEXT,
  FAILURE_TEXT,
  OUTCOME_TEXT,
  percent,
  QUESTION_EXPLAINED,
} from '../taxWording';
import { isUrduScript } from './language';

export const STAGES = [
  'Understanding your question',
  'Finding the law that applies',
  'Drafting an answer from it',
  'Checking every claim against the law',
] as const;
export function UserMessage({ text }: { text: string }) {
  const urdu = isUrduScript(text);
  return (
    <div className="animate-rise flex justify-end">
      <p
        dir={urdu ? 'rtl' : 'auto'}
        lang={urdu ? 'ur' : undefined}
        className="bg-accent-soft border-accent/15 max-w-[85%] rounded-[var(--radius-bubble)] rounded-br-md border px-4 py-2.5 whitespace-pre-line"
      >
        {text}
      </p>
    </div>
  );
}

export function WorkingIndicator() {
  return (
    <div role="status" className="flex items-center gap-2.5">
      <span aria-hidden className="bg-accent animate-breathe h-2 w-2 rounded-full" />
      <span className="shimmer-text text-sm font-medium">Thinking…</span>
    </div>
  );
}

function Thinking({ question }: { question: Question }) {
  const working = WORKING_STATUSES.includes(question.status);
  const [open, setOpen] = useState(false);
  const checked = question.confidence !== null && question.status === 'COMPLETED';

  if (working) {
    return <WorkingIndicator />;
  }
  if (question.status !== 'COMPLETED' || question.outcome === 'GENERAL_REPLY') {
    return null;
  }
  return (
    <div>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => {
          setOpen((value) => !value);
        }}
        className="text-muted hover:text-ink flex items-center gap-1.5 text-sm transition-colors"
      >
        <ShieldCheck size={15} aria-hidden />
        {checked
          ? `Checked against the law: ${percent(question.confidence ?? 0)} of claims verified`
          : 'Show how FinBot worked'}
        <ChevronDown
          size={14}
          aria-hidden
          className={`transition-transform ${open ? 'rotate-180' : ''}`}
        />
      </button>
      {open && (
        <ol className="animate-fade border-line text-muted mt-2 space-y-1 border-l pl-4 text-sm">
          {STAGES.map((label) => (
            <li key={label} className="flex items-center gap-2">
              <Check size={13} aria-hidden className="text-ok" />
              {label}
            </li>
          ))}
          {question.effective_date !== null && question.effective_date_source !== null && (
            <li className="pt-1">{`Read the law as it stood on ${question.effective_date}, ${DATE_SOURCE_TEXT[question.effective_date_source]}.`}</li>
          )}
        </ol>
      )}
    </div>
  );
}

function SourcePanel({ item }: { item: Evidence }) {
  return (
    <article className="space-y-5">
      <div className="space-y-2">
        <p className="text-muted flex items-center gap-2 text-sm">
          <BookOpen size={15} aria-hidden /> {item.source_title}
        </p>
        <h3 className="font-display text-3xl font-semibold tracking-[-0.03em]">
          {item.section_ref}
        </h3>
        <span className="ui-tag">{`In force from ${item.effective_date}`}</span>
      </div>
      <figure className="border-line rounded-2xl border bg-white/90 p-5 shadow-[0_10px_30px_-20px_rgb(22_38_61/0.35)]">
        <blockquote className="ui-serif text-ink/90 text-[17px] leading-8">
          {item.snippet}
        </blockquote>
        <figcaption className="text-faint border-line mt-4 flex items-center gap-1.5 border-t pt-3 text-xs">
          <ShieldCheck size={13} aria-hidden className="text-ok" />
          Copied word for word from the FBR edition, and checked against it.
        </figcaption>
      </figure>
      <a
        href={item.source_url}
        target="_blank"
        rel="noreferrer"
        className="group inline-flex items-center gap-2 rounded-xl bg-[#0a0a0a] px-4 py-2.5 text-sm font-medium text-white transition-transform hover:-translate-y-px"
      >
        Open the official text
        <ExternalLink
          size={14}
          aria-hidden
          className="transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
        />
      </a>
    </article>
  );
}

function Sources({ items, label }: { items: readonly Evidence[]; label: string }) {
  const panel = useSidePanel();
  if (items.length === 0) {
    return null;
  }
  return (
    <div className="space-y-2">
      <p className="ui-mono text-muted text-xs font-medium tracking-wide uppercase">{label}</p>
      <ul aria-label={label} className="flex flex-wrap gap-2">
        {items.map((item, index) => (
          <li key={item.evidence_id}>
            <button
              type="button"
              onClick={() => {
                panel.open({ title: item.section_ref, body: <SourcePanel item={item} /> });
              }}
              className="group glass card-light border-line hover:border-ink/40 hover:shadow-float flex max-w-xs items-center gap-2 rounded-xl border px-3 py-2 text-left text-sm transition-all hover:-translate-y-px"
            >
              <span className="brand-gradient flex h-5 w-5 shrink-0 items-center justify-center rounded-md text-[11px] font-semibold text-white">
                {index + 1}
              </span>
              <span className="truncate">{item.section_ref}</span>
              <BookOpen
                size={13}
                aria-hidden
                className="text-faint group-hover:text-accent shrink-0"
              />
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Actions({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="text-faint flex items-center gap-1">
      <button
        type="button"
        aria-label={copied ? 'Copied' : 'Copy answer'}
        onClick={() => {
          void navigator.clipboard.writeText(text).then(() => {
            setCopied(true);
            window.setTimeout(() => {
              setCopied(false);
            }, 1500);
          });
        }}
        className="hover:bg-raised hover:text-ink rounded-lg p-1.5 transition-colors"
      >
        {copied ? <Check size={15} aria-hidden /> : <Copy size={15} aria-hidden />}
      </button>
    </div>
  );
}

function Answer({ question }: { question: Question }) {
  const text = question.answer ?? '';
  const urdu = isUrduScript(text);
  const degraded =
    question.retrieval_mode === null ? undefined : DEGRADED_TEXT[question.retrieval_mode];
  return (
    <div className="space-y-4">
      <h2 className="border-ok/25 bg-ok-soft text-ok inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold">
        <ShieldCheck size={14} aria-hidden />
        {OUTCOME_TEXT[question.outcome ?? 'ANSWERED']}
      </h2>
      <p
        dir={urdu ? 'rtl' : 'auto'}
        lang={urdu ? 'ur' : undefined}
        className="text-[16px] leading-7 whitespace-pre-line"
      >
        {text}
      </p>
      {question.confidence !== null && (
        <p className="sr-only">{`Confidence: ${percent(question.confidence)}`}</p>
      )}
      {degraded !== undefined && (
        <p className="border-line bg-solid/80 text-muted rounded-xl border px-3 py-2 text-sm">
          {degraded}
        </p>
      )}
      <Sources items={question.citations} label="Sources" />
    </div>
  );
}

function GeneralReply({ question }: { question: Question }) {
  const text = question.answer ?? '';
  const urdu = isUrduScript(text);
  return (
    <div className="space-y-2">
      <p
        dir={urdu ? 'rtl' : 'auto'}
        lang={urdu ? 'ur' : undefined}
        className="text-[16px] leading-7 whitespace-pre-line"
      >
        {text}
      </p>
      <p className="text-faint text-xs">{OUTCOME_TEXT.GENERAL_REPLY}</p>
    </div>
  );
}

function NoAnswer({ question }: { question: Question }) {
  const outcome = question.outcome;
  const reason = question.case_summary?.reason;
  return (
    <div className="space-y-4">
      <div className="border-line bg-solid/80 space-y-2 rounded-2xl border p-4 shadow-[0_10px_30px_-22px_rgb(22_38_61/0.4)]">
        <h2 className="text-ink flex items-center gap-2 font-semibold">
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#e6f0fc] text-[#1d3f73]">
            <Info size={14} aria-hidden />
          </span>
          {outcome !== null ? OUTCOME_TEXT[outcome] : 'No verified answer'}
        </h2>
        {outcome !== null && QUESTION_EXPLAINED[outcome] !== undefined && (
          <p className="text-sm">{QUESTION_EXPLAINED[outcome]}</p>
        )}
        {typeof reason === 'string' && CASE_REASON_TEXT[reason] !== undefined && (
          <p className="text-muted text-sm">{CASE_REASON_TEXT[reason]}</p>
        )}
        {question.case_summary !== null && <p className="text-sm">{ESCALATION_TEXT}</p>}
      </div>
      <Sources items={question.evidence} label="Law FinBot found" />
    </div>
  );
}

function FollowUps({ questions }: { questions: readonly string[] }) {
  return (
    <div className="border-accent/30 bg-accent-soft/40 space-y-2 rounded-xl border px-4 py-3 text-sm">
      <p className="flex items-center gap-1.5 font-medium">
        <MessageCircleQuestion size={15} aria-hidden className="text-accent" />
        To answer this fully, I need to know:
      </p>
      <ol className="list-decimal space-y-1 pl-5">
        {questions.map((text) => (
          <li key={text}>{text}</li>
        ))}
      </ol>
      <p className="text-muted text-xs">Reply below and I will complete the answer.</p>
    </div>
  );
}

export function AssistantMessage({
  question,
  onAsk,
}: {
  question: Question;
  onAsk?: (text: string) => void;
}) {
  const working = WORKING_STATUSES.includes(question.status);
  const supported = question.answer !== null && question.support_status === 'SUPPORTED';
  const general = question.outcome === 'GENERAL_REPLY' && question.answer !== null;
  return (
    <article aria-label="FinBot's reply" className="animate-rise flex gap-3">
      <LogoMark size={30} thinking={working} />
      <div className="min-w-0 flex-1 space-y-4 pt-0.5">
        <Thinking question={question} />
        {question.status === 'FAILED' && (
          <p className="bg-danger-soft text-danger rounded-xl px-3 py-2 text-sm">
            {FAILURE_TEXT[question.failure_reason ?? ''] ?? FAILURE_TEXT.processing_failed ?? ''}
          </p>
        )}
        {question.status === 'COMPLETED' && question.outcome !== null && (
          <>
            {general ? (
              <GeneralReply question={question} />
            ) : supported ? (
              <Answer question={question} />
            ) : (
              <NoAnswer question={question} />
            )}
            {(question.follow_up_questions ?? []).length > 0 && (
              <FollowUps questions={question.follow_up_questions ?? []} />
            )}
            {question.calculation_offer !== null && (
              <button
                type="button"
                onClick={() => {
                  const year = question.calculation_offer?.tax_year ?? null;
                  onAsk?.(
                    year === null
                      ? 'Calculate my income tax'
                      : `Calculate my income tax for tax year ${String(year)}`,
                  );
                }}
                className="glass border-line hover:border-accent/50 inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm transition-all hover:-translate-y-px"
              >
                <Calculator size={15} aria-hidden className="text-accent" />
                Calculate the figure with FinBot’s tested rule
              </button>
            )}
            {!general && <p className="text-faint text-xs">{question.disclaimer}</p>}
            {(supported || general) && <Actions text={question.answer ?? ''} />}
          </>
        )}
      </div>
    </article>
  );
}
