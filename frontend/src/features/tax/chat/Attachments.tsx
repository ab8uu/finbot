// Files added with + wait in the composer, like attachments in Claude or Gemini:
// a small page-shaped preview with the file's type, its name, and an x to take
// it out. Nothing is uploaded until the message is sent, so the user can add a
// question first, or several files, or change their mind.
import { X } from 'lucide-react';

import type { ConversationItemKind } from '../api/taxApi';

export interface Attachment {
  id: string;
  name: string;
  /** What it is, in the user's words: "Salary certificate", "Bank records". */
  label: string;
  /** PDF, PNG, JPG, CSV, XLSX or JSON. */
  badge: string;
  /** An object URL for an image, shown as the preview. */
  previewUrl?: string | undefined;
  /** Upload it for the given tax year; what to link to the chat. */
  upload: (taxYear: number) => Promise<{ kind: ConversationItemKind; subjectId: string }>;
}

/** The type shown on the preview, from the file's name. */
export function badgeOf(name: string): string {
  const extension = name.split('.').pop()?.toUpperCase() ?? '';
  return ['PDF', 'PNG', 'JPG', 'JPEG', 'CSV', 'XLSX', 'JSON'].includes(extension)
    ? extension.replace('JPEG', 'JPG')
    : 'FILE';
}

function Page() {
  // A miniature document page: a title line, then text.
  return (
    <div aria-hidden className="absolute inset-2 rounded-md bg-white p-2 shadow-sm">
      <div className="mx-auto mb-1.5 h-1 w-3/5 rounded bg-[#c5cfdc]" />
      {[90, 100, 80, 95, 70, 100, 85, 60].map((width, index) => (
        <div
          key={index}
          className="mb-1 h-[3px] rounded bg-[#e1e7ef]"
          style={{ width: `${String(width)}%` }}
        />
      ))}
    </div>
  );
}

export function AttachmentTray({
  attachments,
  onRemove,
  disabled,
}: {
  attachments: readonly Attachment[];
  onRemove: (id: string) => void;
  disabled: boolean;
}) {
  if (attachments.length === 0) {
    return null;
  }
  return (
    <ul
      aria-label="Files to send"
      className="scroll-thin flex gap-3 overflow-x-auto px-2 pt-2 pb-1"
    >
      {attachments.map((file) => (
        <li key={file.id} className="group relative w-28 shrink-0">
          <div
            className="border-line relative h-28 overflow-hidden rounded-2xl border bg-[#1f2633]"
            title={`${file.label}: ${file.name}`}
          >
            {file.previewUrl === undefined ? (
              <Page />
            ) : (
              <img src={file.previewUrl} alt="" className="h-full w-full object-cover" />
            )}
            <span className="absolute bottom-2 left-2 rounded-md bg-black/70 px-2 py-0.5 text-[11px] font-semibold tracking-wide text-white backdrop-blur">
              {file.badge}
            </span>
            <button
              type="button"
              disabled={disabled}
              aria-label={`Remove ${file.name}`}
              onClick={() => {
                onRemove(file.id);
              }}
              className="absolute top-1.5 right-1.5 flex h-6 w-6 items-center justify-center rounded-full bg-black/60 text-white opacity-0 transition-opacity group-hover:opacity-100 focus-visible:opacity-100 disabled:hidden"
            >
              <X size={13} aria-hidden />
            </button>
          </div>
          <p className="text-muted mt-1 truncate px-0.5 text-xs" title={file.name}>
            {file.name}
          </p>
        </li>
      ))}
    </ul>
  );
}
