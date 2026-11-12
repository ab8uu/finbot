// The panel beside the conversation (like a canvas): any feature can open its
// detail there - a cited provision, a document to review, a finding - without
// leaving the chat. One panel at a time; Escape or the close button shuts it.
import { X } from 'lucide-react';
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

interface PanelContent {
  title: string;
  body: ReactNode;
}

interface SidePanelApi {
  open: (content: PanelContent) => void;
  close: () => void;
  content: PanelContent | null;
}

const SidePanelContext = createContext<SidePanelApi | null>(null);

export function SidePanelProvider({ children }: { children: ReactNode }) {
  const [content, setContent] = useState<PanelContent | null>(null);
  const close = useCallback(() => {
    setContent(null);
  }, []);
  const api = useMemo(() => ({ open: setContent, close, content }), [close, content]);
  return <SidePanelContext.Provider value={api}>{children}</SidePanelContext.Provider>;
}

/** Open or close the side panel; outside a provider it does nothing. */
export function useSidePanel(): SidePanelApi {
  return (
    useContext(SidePanelContext) ?? {
      open: () => undefined,
      close: () => undefined,
      content: null,
    }
  );
}

export function SidePanel() {
  const { content, close } = useSidePanel();

  useEffect(() => {
    if (content === null) {
      return undefined;
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        close();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('keydown', onKey);
    };
  }, [content, close]);

  if (content === null) {
    return null;
  }
  return (
    <aside
      aria-label={content.title}
      className="animate-slide-in border-line fixed inset-0 z-40 flex flex-col bg-[linear-gradient(180deg,#dcecfc_0%,#eef4f8_45%,#f6f0e2_100%)] shadow-[-12px_0_32px_-24px_rgb(22_38_61/0.35)] lg:static lg:z-auto lg:w-[min(46%,40rem)] lg:border-l"
    >
      <header className="border-line flex items-center gap-3 border-b px-5 py-3">
        <h2 className="flex-1 truncate font-semibold">{content.title}</h2>
        <button
          type="button"
          onClick={close}
          aria-label="Close panel"
          className="text-muted hover:bg-raised hover:text-ink rounded-lg p-1.5 transition-colors"
        >
          <X size={18} aria-hidden />
        </button>
      </header>
      <div className="scroll-thin flex-1 overflow-y-auto px-5 py-4">{content.body}</div>
    </aside>
  );
}
