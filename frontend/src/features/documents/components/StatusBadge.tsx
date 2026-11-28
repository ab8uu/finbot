import type { DocumentStatus } from '../api/documentsApi';
import { STATUS_LABELS } from '../documentWording';

const TONES: Record<DocumentStatus, string> = {
  UPLOADED: 'bg-raised text-ink',
  MASKED: 'bg-raised text-ink',
  EXTRACTING: 'bg-raised text-ink',
  NEEDS_REVIEW: 'bg-warn-soft text-warn',
  EXTRACTED: 'bg-ok-soft text-ok',
  REJECTED: 'bg-danger-soft text-danger',
  DISCARDED: 'bg-raised text-muted',
};

/** A document's state in words, coloured by whether it needs the user. */
export function StatusBadge({ status }: { status: DocumentStatus }) {
  return (
    <span className={`rounded px-2 py-0.5 text-sm font-medium ${TONES[status]}`}>
      {STATUS_LABELS[status]}
    </span>
  );
}
