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
      className="animate-slide-in fixed inset-0 z-40 flex flex-col p-0 lg:static lg:z-auto lg:w-[min(46%,40rem)] lg:p-3 lg:pl-0"
    >
      {/* A floating sheet of glass over the page's own sky, like the cards. */}
      <div className="border-line bg-solid/75 flex min-h-0 flex-1 flex-col overflow-hidden border shadow-[0_24px_60px_-30px_rgb(22_38_61/0.45)] backdrop-blur-xl lg:rounded-[1.5rem]">
        <header className="flex items-center gap-3 px-5 pt-4 pb-2">
          <p className="ui-mono text-muted flex-1 truncate text-xs tracking-wider uppercase">
            {content.title}
          </p>
          <button
            type="button"
            onClick={close}
            aria-label="Close panel"
            className="text-muted hover:bg-raised hover:text-ink flex h-8 w-8 items-center justify-center rounded-full transition-all hover:rotate-90"
          >
            <X size={17} aria-hidden />
          </button>
        </header>
        <div className="scroll-thin flex-1 overflow-y-auto px-5 pb-6">{content.body}</div>
      </div>
    </aside>
  );
}
