// The user's conversations, built from their questions (newest first): each is
// titled by its first question, as masked, and dated by its latest one.
import { useQuery } from '@tanstack/react-query';

import { listQuestions, QUESTIONS_QUERY_KEY, type QuestionSummary } from '../api/taxApi';

export interface ConversationSummary {
  conversationId: string;
  title: string;
  lastAskedAt: Date;
}

export interface ConversationGroup {
  label: string;
  conversations: ConversationSummary[];
}

const DAY_MS = 24 * 60 * 60 * 1000;
const TITLE_LENGTH = 60;

export function summarise(questions: readonly QuestionSummary[]): ConversationSummary[] {
  const byConversation = new Map<string, QuestionSummary[]>();
  for (const question of questions) {
    const list = byConversation.get(question.conversation_id) ?? [];
    list.push(question);
    byConversation.set(question.conversation_id, list);
  }
  return [...byConversation.entries()]
    .map(([conversationId, asked]) => {
      const ordered = [...asked].sort((a, b) => a.asked_at.localeCompare(b.asked_at));
      const first = ordered[0]?.question ?? 'New conversation';
      const last = ordered[ordered.length - 1]?.asked_at ?? '';
      return {
        conversationId,
        title: first.length > TITLE_LENGTH ? `${first.slice(0, TITLE_LENGTH).trimEnd()}…` : first,
        lastAskedAt: new Date(last),
      };
    })
    .sort((a, b) => b.lastAskedAt.getTime() - a.lastAskedAt.getTime());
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
    const at = conversation.lastAskedAt.getTime();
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
    queryKey: QUESTIONS_QUERY_KEY,
    queryFn: listQuestions,
    select: summarise,
  });
}
