import { ChevronDown, Download, LoaderCircle } from 'lucide-react';
import { useState, type ReactNode } from 'react';

export type ChatCardTone = 'working' | 'done' | 'attention' | 'failed';

const TONE: Record<ChatCardTone, string> = {
  working: 'bg-raised text-muted',
  done: 'bg-ok-soft text-ok',
  attention: 'bg-warn-soft text-warn',
  failed: 'bg-danger-soft text-danger',
};

export interface CardDetails {
  label: string;
  content: ReactNode;
  startOpen?: boolean;
}

interface ChatCardProps {
  icon: ReactNode;
  kind: string;
  title: string;
  status: string;
  tone: ChatCardTone;
  children?: ReactNode;
  details?: CardDetails | undefined;
  download?: (() => Promise<void>) | undefined;
}

export function ChatCard({
  icon,
  kind,
  title,
  status,
  tone,
  children,
  details,
  download,
}: ChatCardProps) {
  const [open, setOpen] = useState(details?.startOpen ?? false);
  const [saving, setSaving] = useState(false);
  return (
    <article
      aria-label={kind}
      className="animate-rise card-light bg-solid/90 border-line ml-11 rounded-2xl border p-4"
    >
      <header className="flex items-start gap-3">
        <span className="bg-raised text-ink flex h-9 w-9 shrink-0 items-center justify-center rounded-xl">
          {icon}
        </span>
        <div className="min-w-0 flex-1">
          <p className="ui-mono text-faint text-[11px] tracking-wider uppercase">{kind}</p>
          <p className="truncate font-medium">{title}</p>
        </div>
        {download !== undefined && (
          <button
            type="button"
            title="Download as PDF"
            aria-label={`Download the ${kind.toLowerCase()} report as PDF`}
            disabled={saving}
            onClick={() => {
              setSaving(true);
              void download().finally(() => {
                setSaving(false);
              });
            }}
            className="text-faint hover:text-ink hover:bg-raised shrink-0 rounded-lg p-1.5 transition-colors disabled:opacity-50"
          >
            {saving ? (
              <LoaderCircle size={14} aria-hidden className="animate-spin" />
            ) : (
              <Download size={14} aria-hidden />
            )}
          </button>
        )}
        <span
          role="status"
          className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${TONE[tone]}`}
        >
          {tone === 'working' && <LoaderCircle size={12} aria-hidden className="animate-spin" />}
          {status}
        </span>
      </header>
      {children !== undefined && <div className="mt-3 space-y-2 text-sm">{children}</div>}
      {details !== undefined && (
        <>
          <button
            type="button"
            aria-expanded={open}
            onClick={() => {
              setOpen((current) => !current);
            }}
            className="text-link mt-3 inline-flex items-center gap-1 text-sm font-medium hover:underline"
          >
            {open ? 'Hide details' : details.label}
            <ChevronDown
              size={14}
              aria-hidden
              className={`transition-transform ${open ? 'rotate-180' : ''}`}
            />
          </button>
          {open && (
            <div className="border-line mt-3 space-y-3 border-t pt-3 text-sm">
              {details.content}
            </div>
          )}
        </>
      )}
    </article>
  );
}
