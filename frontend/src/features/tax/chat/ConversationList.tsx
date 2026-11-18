// The sidebar's history: a search box, pinned chats first, then the rest by date,
// the open one marked with a bar. Each chat's menu pins, renames or deletes it.
// Pins are a convenience kept in this browser; names and deletions are saved.
import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  MessageSquare,
  MoreHorizontal,
  Pencil,
  Pin,
  PinOff,
  Search,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { NavLink, useNavigate, useParams } from 'react-router-dom';

import { describeError } from '../../../shared/lib/problemMessages';
import { Dropdown, type DropdownOption } from '../../../shared/components/Dropdown';
import { CONVERSATIONS_QUERY_KEY, deleteConversation, renameConversation } from '../api/taxApi';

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

type ChatAction = 'pin' | 'rename' | 'delete';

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
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { conversationId: openId } = useParams();
  const [mode, setMode] = useState<'view' | 'rename' | 'delete'>('view');
  const [title, setTitle] = useState(conversation.title);
  const id = conversation.conversationId;
  const refresh = () => queryClient.invalidateQueries({ queryKey: CONVERSATIONS_QUERY_KEY });

  const rename = useMutation({
    mutationFn: () => renameConversation(id, title),
    onSuccess: async () => {
      await refresh();
      setMode('view');
    },
  });
  const remove = useMutation({
    mutationFn: () => deleteConversation(id),
    onSuccess: async () => {
      if (pinned) onPin();
      if (openId === id) await navigate('/');
      await refresh();
    },
  });

  const options: DropdownOption<ChatAction>[] = [
    {
      value: 'pin',
      label: pinned ? 'Unpin' : 'Pin',
      icon: pinned ? <PinOff size={14} aria-hidden /> : <Pin size={14} aria-hidden />,
    },
    { value: 'rename', label: 'Rename', icon: <Pencil size={14} aria-hidden /> },
    { value: 'delete', label: 'Delete', icon: <Trash2 size={14} aria-hidden /> },
  ];

  if (mode === 'rename') {
    return (
      <li className="mx-2">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (title.trim() !== '') rename.mutate();
          }}
        >
          <input
            autoFocus
            value={title}
            maxLength={80}
            aria-label={`New name for ${conversation.title}`}
            onChange={(event) => {
              setTitle(event.target.value);
            }}
            onKeyDown={(event) => {
              if (event.key === 'Escape') {
                setTitle(conversation.title);
                setMode('view');
              }
            }}
            onBlur={() => {
              if (!rename.isPending && !rename.isError) setMode('view');
            }}
            className="border-accent/50 bg-surface w-full rounded-lg border px-3 py-1.5 text-sm outline-none"
          />
          {rename.isError && (
            <p role="alert" className="text-danger mt-1 px-1 text-xs">
              {describeError(rename.error, { inline: true })}
            </p>
          )}
        </form>
      </li>
    );
  }

  if (mode === 'delete') {
    return (
      <li className="bg-danger-soft mx-2 rounded-lg px-3 py-2 text-sm">
        <p className="truncate">{`Delete “${conversation.title}”?`}</p>
        <p className="text-muted text-xs">Its questions go too; documents you added stay.</p>
        {remove.isError && (
          <p role="alert" className="text-danger mt-1 text-xs">
            {describeError(remove.error)}
          </p>
        )}
        <div className="mt-2 flex gap-2">
          <button
            type="button"
            disabled={remove.isPending}
            onClick={() => {
              remove.mutate();
            }}
            className="bg-danger rounded-md px-2.5 py-1 text-xs font-medium text-white disabled:opacity-60"
          >
            {remove.isPending ? 'Deleting…' : 'Delete'}
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('view');
            }}
            className="border-line rounded-md border px-2.5 py-1 text-xs"
          >
            Cancel
          </button>
        </div>
      </li>
    );
  }

  return (
    <li
      className="group/chat animate-rise relative focus-within:z-30"
      style={{ animationDelay: `${String(Math.min(index, 12) * 35)}ms` }}
    >
      <NavLink
        to={`/c/${id}`}
        onClick={onNavigate}
        className={({ isActive }) =>
          `chat-link mx-2 flex items-center gap-2 rounded-lg py-1.5 pr-9 pl-3 text-sm transition-all duration-200 ${
            isActive
              ? 'chat-link-active bg-raised text-ink'
              : 'text-muted hover:bg-raised hover:text-ink hover:translate-x-0.5'
          }`
        }
      >
        {pinned ? (
          <Pin size={13} aria-hidden className="shrink-0 opacity-60" />
        ) : (
          <MessageSquare size={14} aria-hidden className="shrink-0 opacity-60" />
        )}
        <span className="truncate">{conversation.title}</span>
      </NavLink>
      <div className="absolute top-1/2 right-3 -translate-y-1/2 opacity-0 transition-opacity duration-200 group-hover/chat:opacity-100 focus-within:opacity-100">
        <Dropdown
          label={`Options for ${conversation.title}`}
          options={options}
          placement="below"
          align="end"
          compact
          onChoose={(action) => {
            if (action === 'pin') onPin();
            else setMode(action);
          }}
          triggerClassName="text-faint hover:text-ink hover:bg-solid flex h-6 w-6 items-center justify-center rounded-md transition-colors"
          trigger={() => <MoreHorizontal size={13} aria-hidden />}
        />
      </div>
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
