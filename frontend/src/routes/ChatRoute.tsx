// The chat, with the composer's attach button: add a document or bank records
// to work on. Both open their own pages for now; FinBot reads them there.
import { FileUp, Paperclip, ReceiptText } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';

import { ChatPage } from '../features/tax/chat/ChatPage';

function AttachMenu() {
  const [open, setOpen] = useState(false);
  const menu = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) {
      return undefined;
    }
    const onClick = (event: MouseEvent) => {
      if (menu.current !== null && !menu.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', onClick);
    return () => {
      document.removeEventListener('mousedown', onClick);
    };
  }, [open]);

  return (
    <div ref={menu} className="relative">
      <button
        type="button"
        aria-label="Add a document or records"
        aria-expanded={open}
        onClick={() => {
          setOpen((value) => !value);
        }}
        className="text-muted hover:bg-raised hover:text-ink rounded-full p-2 transition-colors"
      >
        <Paperclip size={18} aria-hidden />
      </button>
      {open && (
        <div
          role="menu"
          className="animate-rise border-line bg-surface shadow-float absolute bottom-11 left-0 z-20 w-64 rounded-2xl border p-1.5"
        >
          <Link
            role="menuitem"
            to="/documents"
            className="hover:bg-raised flex items-start gap-3 rounded-xl px-3 py-2.5 transition-colors"
          >
            <FileUp size={18} aria-hidden className="text-accent mt-0.5" />
            <span>
              <span className="block text-sm font-medium">Upload a document</span>
              <span className="text-faint block text-xs">
                Salary or withholding certificate, invoice, statement
              </span>
            </span>
          </Link>
          <Link
            role="menuitem"
            to="/transactions"
            className="hover:bg-raised flex items-start gap-3 rounded-xl px-3 py-2.5 transition-colors"
          >
            <ReceiptText size={18} aria-hidden className="text-accent mt-0.5" />
            <span>
              <span className="block text-sm font-medium">Import bank records</span>
              <span className="text-faint block text-xs">CSV, XLSX or JSON export</span>
            </span>
          </Link>
        </div>
      )}
    </div>
  );
}

export function ChatRoute() {
  return <ChatPage attach={<AttachMenu />} />;
}
