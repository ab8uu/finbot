// Documents, bank-record imports and reconciliation runs, as the chat shows
// them. Each card follows its subject until the worker is done with it, then
// says what came of it and links to its own page for the full review. They
// live here, not in a feature, because the chat (tax) shows other features' work.
import { useQuery } from '@tanstack/react-query';
import { FileText, GitCompareArrows, ReceiptText } from 'lucide-react';

import {
  documentQueryKey,
  getDocument,
  PROCESSING_STATUSES,
} from '../../features/documents/api/documentsApi';
import { documentTitle, STATUS_LABELS } from '../../features/documents/documentWording';
import { getImport } from '../../features/reconciliation/api/importsApi';
import {
  getReport,
  runQueryKey,
  WORKING_RUN_STATUSES,
} from '../../features/reconciliation/api/reconciliationApi';
import {
  IMPORT_STATUS_TEXT,
  RUN_FAILURE_TEXT,
  RUN_STATUS_TEXT,
  SEVERITY_TEXT,
} from '../../features/reconciliation/reconciliationWording';
import type { ConversationItem } from '../../features/tax/api/taxApi';
import { POLL_INTERVAL_MS } from '../../features/tax/chat/polling';
import { ChatCard, type ChatCardTone } from '../../shared/components/ChatCard';
import { describeError } from '../../shared/lib/problemMessages';

function Unavailable({
  icon,
  kind,
  error,
}: {
  icon: React.ReactNode;
  kind: string;
  error: unknown;
}) {
  return (
    <ChatCard icon={icon} kind={kind} title="No longer available" status="Gone" tone="failed">
      <p>{describeError(error)}</p>
    </ChatCard>
  );
}

function DocumentCard({ documentId }: { documentId: string }) {
  const document = useQuery({
    queryKey: documentQueryKey(documentId),
    queryFn: () => getDocument(documentId),
    refetchInterval: (query) =>
      query.state.data !== undefined && PROCESSING_STATUSES.includes(query.state.data.status)
        ? POLL_INTERVAL_MS
        : false,
  });
  const icon = <FileText size={17} aria-hidden />;
  const kind = 'Document';
  if (document.isPending) {
    return <ChatCard icon={icon} kind={kind} title="Loading…" status="Loading" tone="working" />;
  }
  if (document.isError) {
    return <Unavailable icon={icon} kind={kind} error={document.error} />;
  }
  const data = document.data;
  const tone: ChatCardTone = PROCESSING_STATUSES.includes(data.status)
    ? 'working'
    : data.status === 'NEEDS_REVIEW'
      ? 'attention'
      : data.status === 'EXTRACTED'
        ? 'done'
        : 'failed';
  const message: Partial<Record<ChatCardTone, string>> = {
    working: 'FinBot is reading it - masking your ID numbers first, then extracting the values.',
    attention: 'Some values need your confirmation before FinBot uses them.',
    done: 'Read and confirmed. FinBot can use it in answers, calculations and reconciliation.',
  };
  return (
    <ChatCard
      icon={icon}
      kind={kind}
      title={documentTitle(data)}
      status={STATUS_LABELS[data.status]}
      tone={tone}
      open={{
        to: `/documents/${documentId}`,
        label: tone === 'attention' ? 'Review the values' : 'Open the document',
      }}
    >
      {message[tone] !== undefined && <p className="text-muted">{message[tone]}</p>}
    </ChatCard>
  );
}

function ImportCard({ importId }: { importId: string }) {
  const found = useQuery({
    queryKey: ['transaction-imports', importId],
    queryFn: () => getImport(importId),
    refetchInterval: (query) =>
      query.state.data?.status === 'IMPORTING' ? POLL_INTERVAL_MS : false,
  });
  const icon = <ReceiptText size={17} aria-hidden />;
  const kind = 'Bank records';
  if (found.isPending) {
    return <ChatCard icon={icon} kind={kind} title="Loading…" status="Loading" tone="working" />;
  }
  if (found.isError) {
    return <Unavailable icon={icon} kind={kind} error={found.error} />;
  }
  const data = found.data;
  const tone: ChatCardTone =
    data.status === 'IMPORTING'
      ? 'working'
      : data.status === 'AWAITING_MAPPING'
        ? 'attention'
        : data.status === 'IMPORTED'
          ? 'done'
          : 'failed';
  return (
    <ChatCard
      icon={icon}
      kind={kind}
      title={data.source_filename}
      status={IMPORT_STATUS_TEXT[data.status]}
      tone={tone}
      open={{
        to: `/transactions/${importId}`,
        label: tone === 'attention' ? 'Match the columns' : 'Open the import',
      }}
    >
      {tone === 'attention' && (
        <p className="text-muted">
          Check which column holds the date, description and amount, then FinBot imports the rows.
        </p>
      )}
      {data.status === 'IMPORTED' && (
        <p className="text-muted">
          {`${String(data.accepted_count)} of ${String(data.total_rows)} rows imported${
            data.rejected_count > 0 ? `, ${String(data.rejected_count)} set aside` : ''
          }.`}
        </p>
      )}
    </ChatCard>
  );
}

function RunCard({ runId }: { runId: string }) {
  const report = useQuery({
    queryKey: runQueryKey(runId),
    queryFn: () => getReport(runId),
    refetchInterval: (query) =>
      query.state.data !== undefined && WORKING_RUN_STATUSES.includes(query.state.data.run.status)
        ? POLL_INTERVAL_MS
        : false,
  });
  const icon = <GitCompareArrows size={17} aria-hidden />;
  const kind = 'Reconciliation';
  if (report.isPending) {
    return <ChatCard icon={icon} kind={kind} title="Loading…" status="Loading" tone="working" />;
  }
  if (report.isError) {
    return <Unavailable icon={icon} kind={kind} error={report.error} />;
  }
  const { run, findings } = report.data;
  const title = `${String(run.document_ids.length)} document(s) against ${String(run.import_ids.length)} import(s)`;
  const open = { to: `/reconciliation/${runId}`, label: 'Open the full report' };
  if (WORKING_RUN_STATUSES.includes(run.status)) {
    return (
      <ChatCard
        icon={icon}
        kind={kind}
        title={title}
        status={RUN_STATUS_TEXT[run.status]}
        tone="working"
      >
        <p className="text-muted">Comparing your documents with your bank records…</p>
      </ChatCard>
    );
  }
  if (run.status === 'FAILED') {
    return (
      <ChatCard icon={icon} kind={kind} title={title} status="Failed" tone="failed" open={open}>
        <p>{RUN_FAILURE_TEXT[run.failure_reason ?? ''] ?? 'The run could not be completed.'}</p>
      </ChatCard>
    );
  }
  const bySeverity = new Map<string, number>();
  for (const finding of findings) {
    const label = SEVERITY_TEXT[finding.severity];
    bySeverity.set(label, (bySeverity.get(label) ?? 0) + 1);
  }
  return (
    <ChatCard
      icon={icon}
      kind={kind}
      title={title}
      status={findings.length === 0 ? 'All matched' : `${String(findings.length)} to review`}
      tone={findings.length === 0 ? 'done' : 'attention'}
      open={open}
    >
      <p className="text-muted">
        {findings.length === 0
          ? `Every one of ${String(run.record_count)} records matched your documents.`
          : `${String(run.matched_count)} matched; FinBot found ${String(findings.length)} discrepanc${findings.length === 1 ? 'y' : 'ies'} to look at.`}
      </p>
      {bySeverity.size > 0 && (
        <ul className="flex flex-wrap gap-2">
          {[...bySeverity.entries()].map(([label, count]) => (
            <li key={label} className="bg-raised rounded-full px-2.5 py-0.5 text-xs">
              {`${label}: ${String(count)}`}
            </li>
          ))}
        </ul>
      )}
    </ChatCard>
  );
}

/** The card for one item the chat shows; calculations are drawn by the chat itself. */
export function ItemCard({ item }: { item: ConversationItem }) {
  switch (item.kind) {
    case 'DOCUMENT':
      return <DocumentCard documentId={item.subject_id} />;
    case 'TRANSACTION_IMPORT':
      return <ImportCard importId={item.subject_id} />;
    case 'RECONCILIATION_RUN':
      return <RunCard runId={item.subject_id} />;
    case 'TAX_CALCULATION':
      return null;
  }
}
