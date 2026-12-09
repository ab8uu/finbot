// The message box, after the Gemini and Claude composers: a + menu for adding
// things and send. What a message is for, and its tax year, are read from its
// words (see intent.ts), so there is nothing to pick.
// It grows with what is typed, sends on Enter (Shift+Enter for a new line) and
// writes right to left as soon as Urdu script appears.
import { ArrowUp, Plus } from 'lucide-react';
import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';

import { AttachmentTray, type Attachment } from './Attachments';
import { isUrduScript } from './language';

const MAX_LENGTH = 1000;
const MAX_HEIGHT_PX = 220;
interface ComposerProps {
  onSend: (text: string) => void;
  sending: boolean;
  plus?: ReactNode;
  /** Files waiting to go with the next message. */
  attachments?: readonly Attachment[];
  onRemoveAttachment?: (id: string) => void;
  autoFocus?: boolean;
  followUp?: boolean;
}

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
  const box = useRef<HTMLTextAreaElement>(null);
  const trimmed = text.trim();
  const tooLong = text.length > MAX_LENGTH;
  const urdu = isUrduScript(text);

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
    onSend(trimmed);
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
          attachments.length > 0
            ? 'Add a question about your file, or just send it…'
            : followUp
              ? 'Ask a follow-up…'
              : 'Ask a tax question, or say “calculate tax on 36 lakh salary”…'
        }
        onChange={(event) => {
          setText(event.target.value);
        }}
        onKeyDown={onKeyDown}
        className="scroll-thin placeholder:text-faint block w-full resize-none bg-transparent px-3 py-2.5 text-[15px] outline-none"
      />
      <div className="flex items-center gap-1 px-1">
        {plus}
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
