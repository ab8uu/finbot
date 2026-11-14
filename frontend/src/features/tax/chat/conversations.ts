// The user's conversations, most recently active first: each titled by the
// user's own name for it, or else by its first question (as masked) or the
// first thing done in it.
import { useQuery } from '@tanstack/react-query';

import {
  CONVERSATIONS_QUERY_KEY,
  listConversations,
  type ConversationSummaryResponse,
} from '../api/taxApi';

export interface ConversationSummary {
  conversationId: string;
  title: string;
  lastActivityAt: Date;
}

export interface ConversationGroup {
  label: string;
  conversations: ConversationSummary[];
}

const DAY_MS = 24 * 60 * 60 * 1000;

/** The server's history, as the sidebar lists it. */
export function summarise(
  conversations: readonly ConversationSummaryResponse[],
): ConversationSummary[] {
  return conversations.map((conversation) => ({
    conversationId: conversation.conversation_id,
    title: conversation.title,
    lastActivityAt: new Date(conversation.last_activity_at),
  }));
}

/** Today, Yesterday, Previous 7 days, Older - as both assistants group them. */
export function groupByDate(
  conversations: readonly ConversationSummary[],
  now: Date,
): ConversationGroup[] {
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const groups: ConversationGroup[] = [
    { label: 'Today', conversations: [] },
    { label: 'Yesterday', conversations: [] },
    { label: 'Previous 7 days', conversations: [] },
    { label: 'Older', conversations: [] },
  ];
  for (const conversation of conversations) {
    const at = conversation.lastActivityAt.getTime();
    const index =
      at >= startOfToday
        ? 0
        : at >= startOfToday - DAY_MS
          ? 1
          : at >= startOfToday - 7 * DAY_MS
            ? 2
            : 3;
    groups[index]?.conversations.push(conversation);
  }
  return groups.filter((group) => group.conversations.length > 0);
}

export function useConversations() {
  return useQuery({
    queryKey: CONVERSATIONS_QUERY_KEY,
    queryFn: listConversations,
    select: summarise,
  });
}
