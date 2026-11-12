// The message box: grows with what is typed, sends on Enter (Shift+Enter for a
// new line), writes right to left as soon as Urdu script appears, and carries
// the tax year and an attach slot that the shell fills.
import { ArrowUp, ChevronDown } from 'lucide-react';
import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';

import { isUrduScript } from './language';

export const TAX_YEARS = [2027, 2026] as const;
const MAX_LENGTH = 1000;
const MAX_HEIGHT_PX = 220;

interface ComposerProps {
  onSend: (text: string, taxYear: number | null) => void;
  sending: boolean;
  placeholder?: string;
  attach?: ReactNode;
  autoFocus?: boolean;
}

export function Composer({ onSend, sending, placeholder, attach, autoFocus }: ComposerProps) {
  const [text, setText] = useState('');
  const [taxYear, setTaxYear] = useState<string>('');
  const box = useRef<HTMLTextAreaElement>(null);
  const trimmed = text.trim();
  const tooLong = text.length > MAX_LENGTH;

  useEffect(() => {
    const element = box.current;
    if (element !== null) {
      element.style.height = 'auto';
      element.style.height = `${String(Math.min(element.scrollHeight, MAX_HEIGHT_PX))}px`;
    }
  }, [text]);

  const send = () => {
    if (trimmed === '' || sending || tooLong) {
      return;
    }
    onSend(trimmed, taxYear === '' ? null : Number(taxYear));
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
      className="border-line bg-surface shadow-float focus-within:border-accent/50 focus-within:shadow-glow rounded-3xl border p-2 transition-shadow"
    >
      <label htmlFor="composer" className="sr-only">
        Your question
      </label>
      <textarea
        id="composer"
        ref={box}
        rows={1}
        value={text}
        autoFocus={autoFocus}
        dir={isUrduScript(text) ? 'rtl' : 'auto'}
        lang={isUrduScript(text) ? 'ur' : undefined}
        placeholder={placeholder ?? 'Ask FinBot about your taxes…'}
        onChange={(event) => {
          setText(event.target.value);
        }}
        onKeyDown={onKeyDown}
        className="scroll-thin placeholder:text-faint block w-full resize-none bg-transparent px-3 py-2 text-[15px] outline-none"
      />
      <div className="flex items-center gap-1 px-1">
        {attach}
        <label className="text-muted hover:bg-raised relative flex items-center gap-1 rounded-full px-3 py-1.5 text-sm transition-colors">
          <span className="sr-only">Tax year</span>
          <select
            value={taxYear}
            onChange={(event) => {
              setTaxYear(event.target.value);
            }}
            className="cursor-pointer appearance-none bg-transparent pr-4 outline-none"
          >
            <option value="">Tax year: current</option>
            {TAX_YEARS.map((year) => (
              <option key={year} value={year}>
                {`Tax year ${String(year)}`}
              </option>
            ))}
          </select>
          <ChevronDown size={14} aria-hidden className="pointer-events-none absolute right-2" />
        </label>
        <span className="flex-1" />
        {tooLong && (
          <span className="text-danger text-xs">{`${String(text.length)} / ${String(MAX_LENGTH)}`}</span>
        )}
        <button
          type="submit"
          aria-label="Send"
          disabled={trimmed === '' || sending || tooLong}
          className="bg-accent hover:bg-accent-strong disabled:bg-raised disabled:text-faint flex h-9 w-9 items-center justify-center rounded-full text-white transition-all active:scale-95"
        >
          <ArrowUp size={18} aria-hidden />
        </button>
      </div>
    </form>
  );
}
