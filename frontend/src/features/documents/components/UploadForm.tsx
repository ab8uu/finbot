// UC-04 steps 1-3 and FR-DOC-01: choose the kind of document, the tax year and the file. The type and size are
// checked here for quick feedback; the server checks them again, properly.
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useId, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { SubmitButton } from '../../../shared/components/SubmitButton';
import { ApiError } from '../../../shared/lib/http';
import { describeError } from '../../../shared/lib/problemMessages';
import { DOCUMENTS_QUERY_KEY, uploadDocument, type DocumentType } from '../api/documentsApi';
import { DOCUMENT_TYPE_LABELS } from '../documentWording';

const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
const ACCEPTED_TYPES = ['application/pdf', 'image/jpeg', 'image/png'];
const TAX_YEAR_START_MONTH = 6; // July, zero-based
const YEARS_OFFERED = 4;

/** The tax year that has most recently ended: certificates are issued after year end. */
export function latestCompletedTaxYear(today: Date): number {
  const currentTaxYear =
    today.getMonth() >= TAX_YEAR_START_MONTH ? today.getFullYear() + 1 : today.getFullYear();
  return currentTaxYear - 1;
}

function fileProblem(file: File | null): string | null {
  if (file === null) {
    return 'Choose the document to upload.';
  }
  if (!ACCEPTED_TYPES.includes(file.type)) {
    return 'Upload a PDF, JPEG or PNG file.';
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return 'The file is larger than 10 MB.';
  }
  return null;
}

export function UploadForm() {
  const fileInputId = useId();
  const yearSelectId = useId();
  const typeSelectId = useId();
  const queryClient = useQueryClient();
  const latest = latestCompletedTaxYear(new Date());
  const [taxYear, setTaxYear] = useState(latest);
  const [documentType, setDocumentType] = useState<DocumentType>('SALARY_CERTIFICATE');
  const [file, setFile] = useState<File | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const upload = useMutation({
    mutationFn: uploadDocument,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: DOCUMENTS_QUERY_KEY }),
  });
  const needsConsent = upload.error instanceof ApiError && upload.error.code === 'consent.required';

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const found = fileProblem(file);
    setProblem(found);
    if (found === null && file !== null) {
      upload.mutate({ file, documentType, taxYear });
    }
  };

  return (
    <section aria-labelledby="upload-heading" className="space-y-4 rounded border p-4">
      <h2 id="upload-heading" className="text-xl font-semibold">
        Upload a document
      </h2>
      <form noValidate onSubmit={submit} className="space-y-4">
        <div className="space-y-1">
          <label htmlFor={typeSelectId} className="block font-medium">
            Document type
          </label>
          <select
            id={typeSelectId}
            value={documentType}
            onChange={(event) => {
              setDocumentType(event.target.value as DocumentType);
            }}
            className="rounded border border-line px-3 py-2"
          >
            {Object.entries(DOCUMENT_TYPE_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1">
          <label htmlFor={yearSelectId} className="block font-medium">
            Tax year
          </label>
          <select
            id={yearSelectId}
            value={taxYear}
            onChange={(event) => {
              setTaxYear(Number(event.target.value));
            }}
            className="rounded border border-line px-3 py-2"
          >
            {Array.from({ length: YEARS_OFFERED }, (_, index) => latest + 1 - index).map((year) => (
              <option key={year} value={year}>
                {`Tax year ${String(year)} (July ${String(year - 1)} – June ${String(year)})`}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1">
          <label htmlFor={fileInputId} className="block font-medium">
            Document file
          </label>
          <input
            id={fileInputId}
            type="file"
            accept=".pdf,.jpg,.jpeg,.png"
            onChange={(event) => {
              setFile(event.target.files?.item(0) ?? null);
              setProblem(null);
            }}
          />
          <p className="text-sm text-muted">PDF, JPEG or PNG, up to 10 MB.</p>
        </div>
        {problem !== null && <FormAlert tone="error">{problem}</FormAlert>}
        {upload.isSuccess && (
          <FormAlert tone="success">
            Uploaded. FinBot is reading it now - this usually takes under a minute.
          </FormAlert>
        )}
        {upload.isError &&
          (needsConsent ? (
            <p role="alert" className="rounded bg-danger-soft p-3 text-danger">
              FinBot needs your consent before it can read documents.{' '}
              <Link to="/profile?tab=privacy" className="underline">
                Give consent in your profile
              </Link>
              .
            </p>
          ) : (
            <FormAlert tone="error">{describeError(upload.error)}</FormAlert>
          ))}
        <SubmitButton isPending={upload.isPending} label="Upload" pendingLabel="Uploading…" />
      </form>
    </section>
  );
}
