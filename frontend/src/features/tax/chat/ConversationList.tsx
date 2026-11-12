// The sidebar's history: a search box, pinned chats first, then the rest by date,
// the open one marked with a bar. Pins are a convenience kept in this browser.
import { MessageSquare, Pin, PinOff, Search, Sparkles, X } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { NavLink } from 'react-router-dom';

import { groupByDate, useConversations, type ConversationSummary } from './conversations';

const PINS_KEY = 'finbot.pinned-chats';

function readPins(): string[] {
  try {
    const parsed: unknown = JSON.parse(window.localStorage.getItem(PINS_KEY) ?? '[]');
    return Array.isArray(parsed) ? parsed.filter((id): id is string => typeof id === 'string') : [];
  } catch {
    return [];
  }
}

function usePins(): [Set<string>, (id: string) => void] {
  const [pins, setPins] = useState<string[]>(readPins);
  const toggle = (id: string) => {
    setPins((current) => {
      const next = current.includes(id) ? current.filter((pin) => pin !== id) : [id, ...current];
      try {
        window.localStorage.setItem(PINS_KEY, JSON.stringify(next));
      } catch {
        // Storage refused (a private window): pins last for this visit only.
      }
      return next;
    });
  };
  return [useMemo(() => new Set(pins), [pins]), toggle];
}

function ChatLink({
  conversation,
  pinned,
  onPin,
  onNavigate,
  index,
}: {
  conversation: ConversationSummary;
  pinned: boolean;
  onPin: () => void;
  onNavigate?: (() => void) | undefined;
  index: number;
}) {
  return (
    <li
      className="group/chat animate-rise relative"
      style={{ animationDelay: `${String(Math.min(index, 12) * 35)}ms` }}
    >
      <NavLink
        to={`/c/${conversation.conversationId}`}
        onClick={onNavigate}
        className={({ isActive }) =>
          `chat-link mx-2 flex items-center gap-2 rounded-lg py-1.5 pr-8 pl-3 text-sm transition-all duration-200 ${
            isActive
              ? 'chat-link-active bg-raised text-ink'
              : 'text-muted hover:bg-raised hover:text-ink hover:translate-x-0.5'
          }`
        }
      >
        <MessageSquare size={14} aria-hidden className="shrink-0 opacity-60" />
        <span className="truncate">{conversation.title}</span>
      </NavLink>
      <button
        type="button"
        aria-label={pinned ? `Unpin ${conversation.title}` : `Pin ${conversation.title}`}
        onClick={onPin}
        className={`text-faint hover:text-ink absolute top-1/2 right-3.5 -translate-y-1/2 rounded-md p-1 transition-all duration-200 ${
          pinned
            ? 'opacity-100'
            : 'opacity-0 group-hover/chat:opacity-100 focus-visible:opacity-100'
        }`}
      >
        {pinned ? <PinOff size={13} aria-hidden /> : <Pin size={13} aria-hidden />}
      </button>
    </li>
  );
}

export function ConversationList({ onNavigate }: { onNavigate?: () => void }) {
  const conversations = useConversations();
  const [pins, togglePin] = usePins();
  const [query, setQuery] = useState('');
  const search = useRef<HTMLInputElement>(null);

  // "/" jumps to the search box, as in many chat apps, unless the user is typing.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const typing =
        event.target instanceof HTMLElement &&
        (event.target.isContentEditable || ['INPUT', 'TEXTAREA'].includes(event.target.tagName));
      if (event.key === '/' && !typing) {
        event.preventDefault();
        search.current?.focus();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('keydown', onKey);
    };
  }, []);

  const searchBox = (
    <div className="relative mx-3 mb-3">
      <Search
        size={14}
        aria-hidden
        className="text-faint pointer-events-none absolute top-1/2 left-3 -translate-y-1/2"
      />
      <input
        ref={search}
        type="search"
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
        }}
        placeholder="Search chats"
        aria-label="Search chats"
        className="border-line bg-surface placeholder:text-faint focus:border-accent/50 focus:shadow-glow w-full rounded-lg border py-1.5 pr-8 pl-8 text-sm transition-all duration-200 outline-none [&::-webkit-search-cancel-button]:hidden"
      />
      {query === '' ? (
        <kbd className="ui-mono border-line text-faint absolute top-1/2 right-2 -translate-y-1/2 rounded border px-1.5 text-[10px]">
          /
        </kbd>
      ) : (
        <button
          type="button"
          aria-label="Clear search"
          onClick={() => {
            setQuery('');
          }}
          className="text-faint hover:text-ink absolute top-1/2 right-2 -translate-y-1/2"
        >
          <X size={14} aria-hidden />
        </button>
      )}
    </div>
  );

  if (conversations.isPending) {
    return (
      <>
        {searchBox}
        <div className="space-y-2 px-3" aria-hidden>
          {[0, 1, 2].map((row) => (
            <div key={row} className="bg-raised h-7 animate-pulse rounded-lg" />
          ))}
        </div>
      </>
    );
  }
  if (conversations.isError || conversations.data.length === 0) {
    return (
      <div className="border-line mx-3 rounded-xl border border-dashed p-4 text-center">
        <Sparkles size={18} aria-hidden className="text-accent mx-auto mb-2 animate-pulse" />
        <p className="text-muted text-sm">No chats yet</p>
        <p className="ui-mono text-faint mt-1 text-[11px]">
          Ask a question or add a document to begin
        </p>
      </div>
    );
  }

  const needle = query.trim().toLowerCase();
  const matching = conversations.data.filter((c) => c.title.toLowerCase().includes(needle));
  const pinned = matching.filter((c) => pins.has(c.conversationId));
  const groups = groupByDate(
    matching.filter((c) => !pins.has(c.conversationId)),
    new Date(),
  );
  let index = 0;

  return (
    <>
      {searchBox}
      <nav aria-label="Conversations" className="space-y-4">
        {matching.length === 0 && (
          <p className="text-faint animate-fade px-4 text-sm">{`No chats match “${query}”.`}</p>
        )}
        {pinned.length > 0 && (
          <section>
            <h3 className="ui-mono text-faint flex items-center gap-1.5 px-4 pb-1 text-[11px] tracking-wider uppercase">
              <Pin size={11} aria-hidden /> Pinned
            </h3>
            <ul>
              {pinned.map((conversation) => (
                <ChatLink
                  key={conversation.conversationId}
                  conversation={conversation}
                  pinned
                  onPin={() => {
                    togglePin(conversation.conversationId);
                  }}
                  onNavigate={onNavigate}
                  index={index++}
                />
              ))}
            </ul>
          </section>
        )}
        {groups.map((group) => (
          <section key={group.label}>
            <h3 className="ui-mono text-faint px-4 pb-1 text-[11px] tracking-wider uppercase">
              {group.label}
            </h3>
            <ul>
              {group.conversations.map((conversation) => (
                <ChatLink
                  key={conversation.conversationId}
                  conversation={conversation}
                  pinned={false}
                  onPin={() => {
                    togglePin(conversation.conversationId);
                  }}
                  onNavigate={onNavigate}
                  index={index++}
                />
              ))}
            </ul>
          </section>
        ))}
      </nav>
    </>
  );
}
