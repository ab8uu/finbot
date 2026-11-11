// UC-08 step 3 and FR-REC-01: choose the documents and record sets to compare.
// Only confirmed documents and finished imports can be chosen (precondition 2).
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { SubmitButton } from '../../../shared/components/SubmitButton';
import { describeError, describeFieldProblem } from '../../../shared/lib/problemMessages';
import { ApiError } from '../../../shared/lib/http';
import { IMPORTS_QUERY_KEY, listImports } from '../api/importsApi';
import {
  DEFAULT_THRESHOLDS,
  listReconcilableDocuments,
  RECONCILABLE_DOCUMENTS_QUERY_KEY,
  requestRun,
  RUNS_QUERY_KEY,
} from '../api/reconciliationApi';
import { DOCUMENT_KIND_TEXT } from '../reconciliationWording';
import { ThresholdsFields } from './ThresholdsFields';

function toggled(chosen: readonly string[], id: string): string[] {
  return chosen.includes(id) ? chosen.filter((item) => item !== id) : [...chosen, id];
}

function requestProblem(error: unknown): string {
  const field = error instanceof ApiError ? error.fieldProblems[0] : undefined;
  return field !== undefined ? describeFieldProblem(field) : describeError(error);
}

export function RunRequestForm() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const documents = useQuery({
    queryKey: RECONCILABLE_DOCUMENTS_QUERY_KEY,
    queryFn: listReconcilableDocuments,
  });
  const imports = useQuery({ queryKey: IMPORTS_QUERY_KEY, queryFn: listImports });
  const [documentIds, setDocumentIds] = useState<string[]>([]);
  const [importIds, setImportIds] = useState<string[]>([]);
  const [thresholds, setThresholds] = useState(DEFAULT_THRESHOLDS);
  const run = useMutation({
    mutationFn: requestRun,
    onSuccess: async (created) => {
      await queryClient.invalidateQueries({ queryKey: RUNS_QUERY_KEY });
      await navigate(`/reconciliation/${created.run_id}`);
    },
  });
  const finished = (imports.data ?? []).filter((found) => found.status === 'IMPORTED');

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    run.mutate({ documentIds, importIds, thresholds });
  };

  if (documents.isPending || imports.isPending) {
    return <p role="status">Loading your documents and records…</p>;
  }
  if (documents.isError || imports.isError) {
    return <FormAlert tone="error">{describeError(documents.error ?? imports.error)}</FormAlert>;
  }
  if (documents.data.length === 0 || finished.length === 0) {
    return (
      <p>
        A reconciliation needs at least one confirmed document and one imported record set.{' '}
        {documents.data.length === 0 ? (
          <Link to="/documents" className="underline">
            Upload and confirm a document
          </Link>
        ) : (
          <Link to="/transactions" className="underline">
            Import a statement
          </Link>
        )}
        .
      </p>
    );
  }
  return (
    <form noValidate onSubmit={submit} className="space-y-4">
      <fieldset className="space-y-2">
        <legend className="font-semibold">Documents</legend>
        {documents.data.map((document) => (
          <label key={document.document_id} className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={documentIds.includes(document.document_id)}
              onChange={() => {
                setDocumentIds((chosen) => toggled(chosen, document.document_id));
              }}
            />
            {`${DOCUMENT_KIND_TEXT[document.document_type] ?? 'Document'}, tax year ${String(document.tax_year)}`}
          </label>
        ))}
      </fieldset>
      <fieldset className="space-y-2">
        <legend className="font-semibold">Record sets</legend>
        {finished.map((found) => (
          <label key={found.import_id} className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={importIds.includes(found.import_id)}
              onChange={() => {
                setImportIds((chosen) => toggled(chosen, found.import_id));
              }}
            />
            {`${found.source_filename} (${String(found.accepted_count)} records)`}
          </label>
        ))}
      </fieldset>
      <ThresholdsFields value={thresholds} onChange={setThresholds} />
      {run.isError && <FormAlert tone="error">{requestProblem(run.error)}</FormAlert>}
      <SubmitButton
        isPending={run.isPending}
        label="Run reconciliation"
        pendingLabel="Starting the run…"
      />
    </form>
  );
}
