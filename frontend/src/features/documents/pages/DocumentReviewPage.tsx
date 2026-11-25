// UC-06 Review Extracted Fields. While the worker reads the document the page
// polls; once processed, the user selects fields, sees each beside its region
// of the page, corrects what is wrong and confirms the record in one step.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { ApiError } from '../../../shared/lib/http';
import { describeError } from '../../../shared/lib/problemMessages';
import {
  confirmDocument,
  discardDocument,
  DOCUMENTS_QUERY_KEY,
  documentQueryKey,
  getDocument,
  importStatementRecords,
  PROCESSING_STATUSES,
  type DocumentDetail,
} from '../api/documentsApi';
import { FieldEditor } from '../components/FieldEditor';
import { FieldList } from '../components/FieldList';
import { SourcePreview } from '../components/SourcePreview';
import { StatusBadge } from '../components/StatusBadge';
import { describeIssue, documentTitle, fieldLabel, REJECTION_MESSAGES } from '../documentWording';
import { POLL_INTERVAL_MS } from './DocumentsPage';
import { Loading } from '../../../shared/components/Loading';

export function DocumentReviewPage() {
  const { documentId = '' } = useParams();
  const detail = useQuery({
    queryKey: documentQueryKey(documentId),
    queryFn: () => getDocument(documentId),
    refetchInterval: (query) =>
      query.state.data !== undefined && PROCESSING_STATUSES.includes(query.state.data.status)
        ? POLL_INTERVAL_MS
        : false,
  });

  return (
    <main className="mx-auto max-w-6xl space-y-6 p-8">
      <Link to="/documents" className="underline">
        ← All documents
      </Link>
      {detail.isPending && <Loading>Loading the document…</Loading>}
      {detail.isError && <FormAlert tone="error">{describeError(detail.error)}</FormAlert>}
      {detail.isSuccess && <DocumentBody document={detail.data} />}
    </main>
  );
}

function DocumentBody({ document }: { document: DocumentDetail }) {
  const flaggedCount = document.fields.filter((field) => field.flagged).length;
  return (
    <>
      <header className="space-y-2">
        <h1 className="text-2xl font-bold">{documentTitle(document)}</h1>
        <StatusBadge status={document.status} />
      </header>
      {PROCESSING_STATUSES.includes(document.status) && (
        <p role="status">FinBot is reading this document. This page updates by itself.</p>
      )}
      {document.status === 'REJECTED' && document.rejection_reason !== null && (
        <FormAlert tone="error">{REJECTION_MESSAGES[document.rejection_reason]}</FormAlert>
      )}
      {document.status === 'NEEDS_REVIEW' && (
        <p>
          {flaggedCount === 0
            ? 'Check the values below and confirm the record.'
            : `${String(flaggedCount)} value${flaggedCount === 1 ? '' : 's'} need your attention. Select one to see where it was read.`}
        </p>
      )}
      {document.status === 'EXTRACTED' &&
        (document.document_type === 'BANK_STATEMENT' ? (
          <ImportStatementButton documentId={document.document_id} />
        ) : (
          <p role="status">This record is confirmed and ready for reconciliation.</p>
        ))}
      {(document.status === 'NEEDS_REVIEW' || document.status === 'EXTRACTED') && (
        <Review document={document} />
      )}
      <DiscardButton documentId={document.document_id} />
    </>
  );
}

function Review({ document }: { document: DocumentDetail }) {
  const queryClient = useQueryClient();
  const [corrections, setCorrections] = useState<Record<string, string>>({});
  const [chosen, setChosen] = useState<string | null>(null);
  const selectedName = chosen ?? document.fields.find((field) => field.flagged)?.name ?? null;
  const selected = document.fields.find((field) => field.name === selectedName);
  const confirm = useMutation({
    mutationFn: () => confirmDocument(document.document_id, corrections),
    onSuccess: async () => {
      setCorrections({});
      await queryClient.invalidateQueries({ queryKey: DOCUMENTS_QUERY_KEY });
    },
  });
  const correctionCount = Object.keys(corrections).length;

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-2">
        <FieldList
          fields={document.fields}
          corrections={corrections}
          selected={selectedName}
          onSelect={setChosen}
        />
        <div className="space-y-4">
          {selected !== undefined && (
            <>
              <SourcePreview documentId={document.document_id} field={selected} />
              <FieldEditor
                key={selected.name}
                documentId={document.document_id}
                field={selected}
                pending={corrections[selected.name]}
                onCorrect={(name, value) => {
                  setCorrections((current) => {
                    const others = Object.fromEntries(
                      Object.entries(current).filter(([key]) => key !== name),
                    );
                    return value === undefined ? others : { ...others, [name]: value };
                  });
                }}
              />
            </>
          )}
        </div>
      </div>
      {confirm.isError && <FormAlert tone="error">{confirmationProblem(confirm.error)}</FormAlert>}
      {confirm.isSuccess && <FormAlert tone="success">The record has been confirmed.</FormAlert>}
      <button
        type="button"
        disabled={confirm.isPending}
        onClick={() => {
          confirm.mutate();
        }}
        className="rounded bg-blue-700 px-4 py-2 font-medium text-white disabled:opacity-60"
      >
        {confirm.isPending
          ? 'Confirming…'
          : correctionCount === 0
            ? 'Confirm the record'
            : `Confirm the record with ${String(correctionCount)} correction${correctionCount === 1 ? '' : 's'}`}
      </button>
    </div>
  );
}

function confirmationProblem(error: unknown): string {
  if (error instanceof ApiError && error.code === 'document.fields_invalid') {
    return 'Some values are still missing or invalid. Correct the fields marked in red, then confirm again.';
  }
  if (error instanceof ApiError && error.fieldProblems.length > 0) {
    return error.fieldProblems
      .map((problem) => `${fieldLabel(problem.field)}: ${describeIssue(problem.reason)}`)
      .join(' ');
  }
  return describeError(error);
}

function ImportStatementButton({ documentId }: { documentId: string }) {
  const navigate = useNavigate();
  const importRows = useMutation({
    mutationFn: () => importStatementRecords(documentId),
    onSuccess: async ({ importId }) => {
      await navigate(`/transactions/${importId}`);
    },
  });
  return (
    <div className="space-y-2">
      <p role="status">
        This statement is confirmed. Import its transactions to reconcile them like a bank export.
      </p>
      {importRows.isError && <FormAlert tone="error">{describeError(importRows.error)}</FormAlert>}
      <button
        type="button"
        disabled={importRows.isPending}
        onClick={() => {
          importRows.mutate();
        }}
        className="rounded bg-blue-700 px-4 py-2 text-white disabled:opacity-60"
      >
        Import these transactions
      </button>
    </div>
  );
}

function DiscardButton({ documentId }: { documentId: string }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const discard = useMutation({
    mutationFn: () => discardDocument(documentId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: DOCUMENTS_QUERY_KEY });
      void navigate('/documents', { replace: true });
    },
  });

  if (!confirming) {
    return (
      <button
        type="button"
        onClick={() => {
          setConfirming(true);
        }}
        className="rounded border border-red-700 px-4 py-2 text-red-800"
      >
        Discard document…
      </button>
    );
  }
  return (
    <div role="alertdialog" aria-label="Discard document?" className="space-y-3 rounded border p-4">
      <p>
        Discarding deletes the file and every value read from it. A record that the document existed
        stays in the audit log. This cannot be undone.
      </p>
      {discard.isError && <FormAlert tone="error">{describeError(discard.error)}</FormAlert>}
      <div className="flex gap-3">
        <button
          type="button"
          disabled={discard.isPending}
          onClick={() => {
            discard.mutate();
          }}
          className="rounded bg-red-700 px-4 py-2 text-white disabled:opacity-60"
        >
          {discard.isPending ? 'Discarding…' : 'Discard'}
        </button>
        <button
          type="button"
          onClick={() => {
            setConfirming(false);
          }}
          className="rounded border px-4 py-2"
        >
          Keep it
        </button>
      </div>
    </div>
  );
}
