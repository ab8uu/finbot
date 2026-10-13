import type { DocumentStatus } from '../api/documentsApi';
import { STATUS_LABELS } from '../documentWording';

const TONES: Record<DocumentStatus, string> = {
  UPLOADED: 'bg-gray-100 text-gray-800',
  MASKED: 'bg-gray-100 text-gray-800',
  EXTRACTING: 'bg-gray-100 text-gray-800',
  NEEDS_REVIEW: 'bg-amber-100 text-amber-900',
  EXTRACTED: 'bg-green-100 text-green-900',
  REJECTED: 'bg-red-100 text-red-900',
  DISCARDED: 'bg-gray-100 text-gray-600',
};

/** A document's state in words, coloured by whether it needs the user. */
export function StatusBadge({ status }: { status: DocumentStatus }) {
  return (
    <span className={`rounded px-2 py-0.5 text-sm font-medium ${TONES[status]}`}>
      {STATUS_LABELS[status]}
    </span>
  );
}
