// The "…" menu on a document, import, run or calculation shown in a chat:
// "Remove from chat" takes the card out of this conversation and keeps the work
// in the account; "Delete permanently…" (documents only) asks first, then erases
// the file and the values read from it.
import { MoreHorizontal } from 'lucide-react';
import { useState, type ReactNode } from 'react';

import { Dropdown, type DropdownOption } from '../../../shared/components/Dropdown';
import type { ConversationItem } from '../api/taxApi';

type ItemAction = 'remove' | 'delete';

export function ItemActions({
  item,
  children,
  onRemove,
  onDelete,
  busy,
}: {
  item: ConversationItem;
  children: ReactNode;
  onRemove: () => void;
  /** Present only for work that can be erased from the account. */
  onDelete?: (() => void) | undefined;
  busy: boolean;
}) {
  const [confirming, setConfirming] = useState(false);
  const options: DropdownOption<ItemAction>[] = [
    { value: 'remove', label: 'Remove from chat' },
    ...(onDelete === undefined ? [] : [{ value: 'delete' as const, label: 'Delete permanently…' }]),
  ];
  return (
    <div className="group/item relative">
      {children}
      <div className="absolute top-3 right-3 opacity-0 transition-opacity group-hover/item:opacity-100 focus-within:opacity-100">
        <Dropdown
          label={`Options for this ${item.kind === 'DOCUMENT' ? 'document' : 'item'}`}
          options={options}
          placement="below"
          align="end"
          compact
          onChoose={(action) => {
            if (action === 'remove') onRemove();
            else setConfirming(true);
          }}
          triggerClassName="text-faint hover:text-ink hover:bg-raised flex h-7 w-7 items-center justify-center rounded-md transition-colors"
          trigger={() => <MoreHorizontal size={15} aria-hidden />}
        />
      </div>
      {confirming && onDelete !== undefined && (
        <div
          role="alertdialog"
          aria-label="Delete this document permanently?"
          className="bg-danger-soft ml-11 mt-2 rounded-xl px-4 py-3 text-sm"
        >
          <p className="font-medium">Delete this document permanently?</p>
          <p className="text-muted text-xs">
            The file and the values read from it are erased and can&rsquo;t be recovered. Answers
            and calculations already made stay as they were.
          </p>
          <div className="mt-2 flex gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                onDelete();
                setConfirming(false);
              }}
              className="bg-danger rounded-md px-2.5 py-1 text-xs font-medium text-white disabled:opacity-60"
            >
              Delete
            </button>
            <button
              type="button"
              onClick={() => {
                setConfirming(false);
              }}
              className="border-line rounded-md border px-2.5 py-1 text-xs"
            >
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
