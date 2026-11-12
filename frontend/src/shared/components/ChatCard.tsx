// Work shown in the chat - a document being read, records imported, a
// reconciliation or a calculation - as one consistent card: what it is, where it
// stands, what it found, and a way to open it in full.
import { ArrowUpRight, LoaderCircle } from 'lucide-react';
import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';

export type ChatCardTone = 'working' | 'done' | 'attention' | 'failed';

const TONE: Record<ChatCardTone, string> = {
  working: 'bg-raised text-muted',
  done: 'bg-ok-soft text-ok',
  attention: 'bg-warn-soft text-warn',
  failed: 'bg-danger-soft text-danger',
};

interface ChatCardProps {
  icon: ReactNode;
  kind: string;
  title: string;
  status: string;
  tone: ChatCardTone;
  children?: ReactNode;
  open?: { to: string; label: string } | undefined;
}

export function ChatCard({ icon, kind, title, status, tone, children, open }: ChatCardProps) {
  return (
    <article
      aria-label={kind}
      className="animate-rise card-light bg-solid/90 border-line ml-11 rounded-2xl border p-4 backdrop-blur"
    >
      <header className="flex items-start gap-3">
        <span className="bg-raised text-ink flex h-9 w-9 shrink-0 items-center justify-center rounded-xl">
          {icon}
        </span>
        <div className="min-w-0 flex-1">
          <p className="ui-mono text-faint text-[11px] tracking-wider uppercase">{kind}</p>
          <p className="truncate font-medium">{title}</p>
        </div>
        <span
          role="status"
          className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${TONE[tone]}`}
        >
          {tone === 'working' && <LoaderCircle size={12} aria-hidden className="animate-spin" />}
          {status}
        </span>
      </header>
      {children !== undefined && <div className="mt-3 space-y-2 text-sm">{children}</div>}
      {open !== undefined && (
        <Link
          to={open.to}
          className="text-link mt-3 inline-flex items-center gap-1 text-sm font-medium hover:underline"
        >
          {open.label} <ArrowUpRight size={14} aria-hidden />
        </Link>
      )}
    </article>
  );
}
