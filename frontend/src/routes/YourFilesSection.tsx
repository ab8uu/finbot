import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { FileText, ReceiptText, Trash2 } from 'lucide-react';
import { useState } from 'react';

import {
  discardDocument,
  DOCUMENTS_QUERY_KEY,
  listDocuments,
  type DocumentSummary,
} from '../features/documents/api/documentsApi';
import { documentTitle, STATUS_LABELS } from '../features/documents/documentWording';
import { IMPORTS_QUERY_KEY, listImports } from '../features/reconciliation/api/importsApi';
import { IMPORT_STATUS_TEXT } from '../features/reconciliation/reconciliationWording';
import { describeError } from '../shared/lib/problemMessages';

function day(value: string): string {
  return new Date(value).toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

function DocumentRow({ document }: { document: DocumentSummary }) {
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const discard = useMutation({
    mutationFn: () => discardDocument(document.document_id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: DOCUMENTS_QUERY_KEY }),
  });
  return (
    <li className="border-line flex flex-wrap items-center gap-3 border-t py-3 first:border-t-0">
      <FileText size={17} aria-hidden className="text-muted shrink-0" />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-medium">{documentTitle(document)}</span>
        <span className="text-faint text-xs">
          {`${STATUS_LABELS[document.status]} · uploaded ${day(document.uploaded_at)}`}
        </span>
      </span>
      {confirming ? (
        <span className="flex items-center gap-2 text-xs">
          <span className="text-muted">Delete the file and its values?</span>
          <button
            type="button"
            disabled={discard.isPending}
            onClick={() => {
              discard.mutate();
            }}
            className="bg-danger rounded-lg px-3 py-1.5 font-medium text-white disabled:opacity-60"
          >
            {discard.isPending ? 'Deleting…' : 'Delete'}
          </button>
          <button
            type="button"
            onClick={() => {
              setConfirming(false);
            }}
            className="border-line rounded-lg border px-3 py-1.5"
          >
            Keep
          </button>
        </span>
      ) : (
        <button
          type="button"
          aria-label={`Delete ${documentTitle(document)}`}
          onClick={() => {
            setConfirming(true);
          }}
          className="text-muted hover:text-danger rounded-lg p-1.5"
        >
          <Trash2 size={15} aria-hidden />
        </button>
      )}
      {discard.isError && (
        <p className="text-danger w-full text-xs">{describeError(discard.error)}</p>
      )}
    </li>
  );
}

export function YourFilesSection() {
  const documents = useQuery({ queryKey: DOCUMENTS_QUERY_KEY, queryFn: listDocuments });
  const imports = useQuery({ queryKey: IMPORTS_QUERY_KEY, queryFn: listImports });
  const kept = (documents.data ?? []).filter((document) => document.status !== 'DISCARDED');
  const records = imports.data ?? [];
  return (
    <section
      aria-labelledby="files-heading"
      className="card-light bg-solid/90 border-line space-y-4 rounded-2xl border p-6"
    >
      <div>
        <h2 id="files-heading" className="font-display text-lg font-semibold tracking-tight">
          Your files
        </h2>
        <p className="text-muted mt-0.5 text-sm">
          Everything you have added to your chats. ID numbers are masked and files are stored
          encrypted.
        </p>
      </div>
      {(documents.isError || imports.isError) && (
        <p className="text-danger text-sm">{describeError(documents.error ?? imports.error)}</p>
      )}
      <div className="space-y-1">
        <h3 className="text-sm font-semibold">{`Documents (${String(kept.length)})`}</h3>
        {kept.length === 0 ? (
          <p className="text-faint text-sm">No documents yet.</p>
        ) : (
          <ul>
            {kept.map((document) => (
              <DocumentRow key={document.document_id} document={document} />
            ))}
          </ul>
        )}
      </div>
      <div className="space-y-1">
        <h3 className="text-sm font-semibold">{`Bank records (${String(records.length)})`}</h3>
        {records.length === 0 ? (
          <p className="text-faint text-sm">No bank records yet.</p>
        ) : (
          <ul>
            {records.map((found) => (
              <li
                key={found.import_id}
                className="border-line flex items-center gap-3 border-t py-3 first:border-t-0"
              >
                <ReceiptText size={17} aria-hidden className="text-muted shrink-0" />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium">
                    {found.source_filename}
                  </span>
                  <span className="text-faint text-xs">
                    {`${IMPORT_STATUS_TEXT[found.status]} · ${String(found.accepted_count)} rows`}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
