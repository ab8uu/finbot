// UC-07 step 1: choose a CSV, XLSX or JSON file. The size and type are checked here
// for quick feedback; the server checks them again, properly, and reads the
// whole file before anything is stored (E1.1).
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useId, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { SubmitButton } from '../../../shared/components/SubmitButton';
import { ApiError } from '../../../shared/lib/http';
import { describeError } from '../../../shared/lib/problemMessages';
import { IMPORTS_QUERY_KEY, uploadRecords } from '../api/importsApi';
import { FILE_REASON_TEXT } from '../reconciliationWording';

const MAX_IMPORT_BYTES = 20 * 1024 * 1024;
const ACCEPTED_EXTENSIONS = ['.csv', '.xlsx', '.json'];

function fileProblem(file: File | null): string | null {
  if (file === null) {
    return 'Choose the statement or ledger to import.';
  }
  if (!ACCEPTED_EXTENSIONS.some((extension) => file.name.toLowerCase().endsWith(extension))) {
    return 'Import a CSV, XLSX or JSON file.';
  }
  if (file.size > MAX_IMPORT_BYTES) {
    return 'The file is larger than 20 MB.';
  }
  return null;
}

/** E1.1: why the file could not be read, and where, without echoing any cell. */
export function describeUploadError(error: unknown): string {
  if (error instanceof ApiError && error.code === 'transactions.unreadable_file') {
    const problem = error.fieldProblems[0];
    const reason = problem !== undefined ? FILE_REASON_TEXT[problem.reason] : undefined;
    const where = [
      problem?.row != null ? `row ${String(problem.row)}` : null,
      problem?.column != null ? `column ${String(problem.column)}` : null,
    ].filter((part) => part !== null);
    const position = where.length > 0 ? ` (${where.join(', ')})` : '';
    return `The file cannot be read${reason !== undefined ? `: ${reason}` : ''}${position}. Nothing was imported.`;
  }
  return describeError(error);
}

export function ImportUploadForm() {
  const fileInputId = useId();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const upload = useMutation({
    mutationFn: uploadRecords,
    onSuccess: async (preview) => {
      await queryClient.invalidateQueries({ queryKey: IMPORTS_QUERY_KEY });
      await navigate(`/transactions/${preview.transaction_import.import_id}`);
    },
  });
  const needsConsent = upload.error instanceof ApiError && upload.error.code === 'consent.required';

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const found = fileProblem(file);
    setProblem(found);
    if (found === null && file !== null) {
      upload.mutate(file);
    }
  };

  return (
    <section aria-labelledby="import-heading" className="space-y-4 rounded border p-4">
      <h2 id="import-heading" className="text-xl font-semibold">
        Import a statement or ledger
      </h2>
      <form noValidate onSubmit={submit} className="space-y-4">
        <div className="space-y-1">
          <label htmlFor={fileInputId} className="block font-medium">
            Record file
          </label>
          <input
            id={fileInputId}
            type="file"
            accept=".csv,.xlsx,.json"
            onChange={(event) => {
              setFile(event.target.files?.item(0) ?? null);
              setProblem(null);
            }}
          />
          <p className="text-sm text-muted">
            CSV, XLSX or JSON, up to 20 MB and 50,000 rows. You will check the columns before
            anything is imported.
          </p>
        </div>
        {problem !== null && <FormAlert tone="error">{problem}</FormAlert>}
        {upload.isError &&
          (needsConsent ? (
            <p role="alert" className="rounded bg-danger-soft p-3 text-danger">
              FinBot needs your consent before it can import records.{' '}
              <Link to="/profile?tab=privacy" className="underline">
                Give consent in your profile
              </Link>
              .
            </p>
          ) : (
            <FormAlert tone="error">{describeUploadError(upload.error)}</FormAlert>
          ))}
        <SubmitButton
          isPending={upload.isPending}
          label="Upload"
          pendingLabel="Reading the file…"
        />
      </form>
    </section>
  );
}
