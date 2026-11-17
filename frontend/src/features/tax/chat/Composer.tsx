// The message box, after the Gemini and Claude composers: a + menu for adding
// things, a mode picker for what the message is for, the tax year, and send.
// It grows with what is typed, sends on Enter (Shift+Enter for a new line) and
// writes right to left as soon as Urdu script appears.
import {
  ArrowUp,
  Calculator,
  CalendarDays,
  ChevronDown,
  GitCompareArrows,
  MessageCircleQuestion,
  Plus,
} from 'lucide-react';
import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';

import { Dropdown, type DropdownOption } from '../../../shared/components/Dropdown';
import { AttachmentTray, type Attachment } from './Attachments';
import { isUrduScript } from './language';

const MAX_LENGTH = 1000;
const MAX_HEIGHT_PX = 220;
const NEWEST_TAX_YEAR = 2027;
const YEARS_OFFERED = 5;

// What the message is for; adding a document or records is the + menu's job.
export type ChatMode = 'ask' | 'calculate' | 'reconcile';

const MODES: readonly DropdownOption<ChatMode>[] = [
  {
    value: 'ask',
    label: 'Ask a tax question',
    description: 'Answered from the law, every claim checked',
    icon: <MessageCircleQuestion size={17} aria-hidden />,
  },
  {
    value: 'calculate',
    label: 'Calculate my tax',
    description: 'A figure from FinBot’s tested rules, step by step',
    icon: <Calculator size={17} aria-hidden />,
  },
  {
    value: 'reconcile',
    label: 'Reconcile my records',
    description: 'Compare documents with bank records for discrepancies',
    icon: <GitCompareArrows size={17} aria-hidden />,
  },
];

const PLACEHOLDERS: Record<ChatMode, string> = {
  ask: 'Ask FinBot about your tax…',
  calculate: 'e.g. “Tax on a salary of 36 lakh for 2026”',
  reconcile: 'e.g. “Compare my salary certificate with my bank statement”',
};

// 'current', or a year such as '2026'.
export type TaxYearChoice = string;

export const TAX_YEARS: readonly DropdownOption<TaxYearChoice>[] = [
  { value: 'current', label: 'Current tax year', description: 'FinBot picks the year in force' },
  ...Array.from({ length: YEARS_OFFERED }, (_, index) => {
    const year = NEWEST_TAX_YEAR - index;
    return {
      value: String(year),
      label: `Tax year ${String(year)}`,
      description: `July ${String(year - 1)} – June ${String(year)}`,
    };
  }),
];

interface ComposerProps {
  onSend: (text: string, taxYear: number | null, mode: ChatMode) => void;
  sending: boolean;
  plus?: ReactNode;
  /** Files waiting to go with the next message. */
  attachments?: readonly Attachment[];
  onRemoveAttachment?: (id: string) => void;
  autoFocus?: boolean;
  followUp?: boolean;
}

const CHIP =
  'ui-mono text-muted hover:bg-raised hover:text-ink flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm transition-colors';

export function Composer({
  onSend,
  sending,
  plus,
  autoFocus,
  followUp = false,
  attachments = [],
  onRemoveAttachment,
}: ComposerProps) {
  const [text, setText] = useState('');
  const [taxYear, setTaxYear] = useState<TaxYearChoice>('current');
  const [mode, setMode] = useState<ChatMode>('ask');
  const box = useRef<HTMLTextAreaElement>(null);
  const trimmed = text.trim();
  const tooLong = text.length > MAX_LENGTH;
  const urdu = isUrduScript(text);
  const modeOption = MODES.find((option) => option.value === mode) ?? MODES[0];
  const yearOption = TAX_YEARS.find((option) => option.value === taxYear);

  useEffect(() => {
    const element = box.current;
    if (element !== null) {
      element.style.height = 'auto';
      element.style.height = `${String(Math.min(element.scrollHeight, MAX_HEIGHT_PX))}px`;
    }
  }, [text]);

  const send = () => {
    if ((trimmed === '' && attachments.length === 0) || sending || tooLong) {
      return;
    }
    onSend(trimmed, taxYear === 'current' ? null : Number(taxYear), mode);
    setText('');
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      send();
    }
  };

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        send();
      }}
      className="composer border-line focus-within:border-accent/35 rounded-[1.75rem] border p-2 shadow-sm transition-colors"
    >
      <AttachmentTray
        attachments={attachments}
        disabled={sending}
        onRemove={(id) => {
          onRemoveAttachment?.(id);
        }}
      />
      <label htmlFor="composer" className="sr-only">
        Your question
      </label>
      <textarea
        id="composer"
        ref={box}
        rows={1}
        value={text}
        autoFocus={autoFocus}
        dir={urdu ? 'rtl' : 'auto'}
        lang={urdu ? 'ur' : undefined}
        placeholder={
          attachments.length > 0 && mode === 'ask'
            ? 'Add a question about your file, or just send it…'
            : followUp && mode === 'ask'
              ? 'Ask a follow-up…'
              : PLACEHOLDERS[mode]
        }
        onChange={(event) => {
          setText(event.target.value);
        }}
        onKeyDown={onKeyDown}
        className="scroll-thin placeholder:text-faint block w-full resize-none bg-transparent px-3 py-2.5 text-[15px] outline-none"
      />
      <div className="flex items-center gap-1 px-1">
        {plus}
        <Dropdown
          label="What is this message for"
          heading="What would you like to do?"
          options={MODES}
          selected={mode}
          onChoose={setMode}
          triggerClassName={CHIP}
          trigger={(open) => (
            <>
              <span className="text-accent">{modeOption?.icon}</span>
              <span className="hidden sm:inline">{modeOption?.label}</span>
              <ChevronDown
                size={14}
                aria-hidden
                className={`transition-transform ${open ? 'rotate-180' : ''}`}
              />
            </>
          )}
        />
        <Dropdown
          label="Tax year"
          heading="Which tax year?"
          options={TAX_YEARS}
          selected={taxYear}
          onChoose={setTaxYear}
          triggerClassName={CHIP}
          trigger={(open) => (
            <>
              <CalendarDays size={15} aria-hidden />
              <span>{taxYear === 'current' ? 'Current year' : yearOption?.label}</span>
              <ChevronDown
                size={14}
                aria-hidden
                className={`transition-transform ${open ? 'rotate-180' : ''}`}
              />
            </>
          )}
        />
        <span className="flex-1" />
        {tooLong && (
          <span className="text-danger text-xs">{`${String(text.length)} / ${String(MAX_LENGTH)}`}</span>
        )}
        <button
          type="submit"
          aria-label="Send"
          disabled={trimmed === '' || sending || tooLong}
          className="brand-gradient disabled:bg-raised disabled:text-faint flex h-9 w-9 items-center justify-center rounded-full text-white shadow-[0_4px_14px_-4px_rgb(14_159_126/0.7)] transition-all hover:scale-105 active:scale-95 disabled:[background-image:none] disabled:shadow-none"
        >
          <ArrowUp size={18} aria-hidden />
        </button>
      </div>
    </form>
  );
}

/** The + button's look, for the menu the page fills in. */
export function PlusTrigger({ open }: { open: boolean }) {
  return (
    <Plus
      size={19}
      aria-hidden
      className={`transition-transform duration-200 ${open ? 'rotate-45' : ''}`}
    />
  );
}
