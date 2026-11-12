// The sidebar's history: conversations by date, the open one highlighted.
import { MessageSquare } from 'lucide-react';
import { NavLink } from 'react-router-dom';

import { groupByDate, useConversations } from './conversations';

export function ConversationList({ onNavigate }: { onNavigate?: () => void }) {
  const conversations = useConversations();
  if (conversations.isPending) {
    return (
      <div className="space-y-2 px-3" aria-hidden>
        {[0, 1, 2].map((row) => (
          <div key={row} className="bg-raised h-7 animate-pulse rounded-lg" />
        ))}
      </div>
    );
  }
  if (conversations.isError || conversations.data.length === 0) {
    return <p className="text-faint px-4 text-sm">Your conversations will appear here.</p>;
  }
  return (
    <nav aria-label="Conversations" className="space-y-4">
      {groupByDate(conversations.data, new Date()).map((group) => (
        <section key={group.label}>
          <h3 className="text-faint px-4 pb-1 text-xs font-medium">{group.label}</h3>
          <ul>
            {group.conversations.map((conversation) => (
              <li key={conversation.conversationId}>
                <NavLink
                  to={`/c/${conversation.conversationId}`}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    `mx-2 flex items-center gap-2 rounded-lg px-2 py-1.5 text-sm transition-colors ${
                      isActive ? 'bg-raised text-ink' : 'text-muted hover:bg-raised hover:text-ink'
                    }`
                  }
                >
                  <MessageSquare size={14} aria-hidden className="shrink-0 opacity-60" />
                  <span className="truncate">{conversation.title}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </nav>
  );
}
