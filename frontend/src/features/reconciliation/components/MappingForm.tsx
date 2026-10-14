// UC-07 steps 2-4 and E2.4: the first rows beside the proposed mapping. The
// user confirms or adjusts it; it cannot be confirmed while a required field
// is unmapped or a column is used twice, and nothing is imported before then.
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useId, useState, type FormEvent } from 'react';

import { FormAlert } from '../../../shared/components/FormAlert';
import { SubmitButton } from '../../../shared/components/SubmitButton';
import { describeError } from '../../../shared/lib/problemMessages';
import {
  confirmMapping,
  IMPORTS_QUERY_KEY,
  type ColumnMapping,
  type DateFormat,
  type ImportPreview,
  type RecordField,
} from '../api/importsApi';
import {
  DATE_FORMATS,
  OPTIONAL_FIELDS,
  RECORD_FIELD_TEXT,
  REQUIRED_FIELDS,
} from '../reconciliationWording';

const NOT_IN_FILE = '';

/** What stops this mapping being confirmed, or null when it is complete. */
export function mappingProblem(columns: Partial<Record<RecordField, string>>): string | null {
  const missing = REQUIRED_FIELDS.filter((field) => !columns[field]);
  if (missing.length > 0) {
    return `Choose a column for: ${missing.map((field) => RECORD_FIELD_TEXT[field]).join(', ')}.`;
  }
  const chosen = Object.values(columns).filter((header) => header);
  return new Set(chosen).size === chosen.length
    ? null
    : 'Each column can be used for one field only.';
}

export function MappingForm({ importId, preview }: { importId: string; preview: ImportPreview }) {
  const queryClient = useQueryClient();
  const formatId = useId();
  const headers = preview.transaction_import.headers;
  const [columns, setColumns] = useState<Partial<Record<RecordField, string>>>(
    preview.proposal.columns as Partial<Record<RecordField, string>>,
  );
  const [dateFormat, setDateFormat] = useState<DateFormat>(preview.proposal.date_format);
  const [attempted, setAttempted] = useState(false);
  const confirm = useMutation({
    mutationFn: (mapping: ColumnMapping) => confirmMapping(importId, mapping),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: IMPORTS_QUERY_KEY }),
  });
  const problem = mappingProblem(columns);

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setAttempted(true);
    if (problem === null) {
      const chosen = Object.fromEntries(Object.entries(columns).filter(([, header]) => header));
      confirm.mutate({ columns: chosen, date_format: dateFormat });
    }
  };

  const fieldSelect = (field: RecordField, required: boolean) => (
    <div key={field} className="flex items-center justify-between gap-4">
      <label htmlFor={`${formatId}-${field}`} className="font-medium">
        {`${RECORD_FIELD_TEXT[field]} ${required ? '(required)' : '(optional)'}`}
      </label>
      <select
        id={`${formatId}-${field}`}
        value={columns[field] ?? NOT_IN_FILE}
        onChange={(event) => {
          setColumns((current) => ({ ...current, [field]: event.target.value }));
        }}
        className="rounded border border-gray-400 px-3 py-2"
      >
        <option value={NOT_IN_FILE}>Not in this file</option>
        {headers.map((header) => (
          <option key={header} value={header}>
            {header}
          </option>
        ))}
      </select>
    </div>
  );

  return (
    <form noValidate onSubmit={submit} className="space-y-6">
      {preview.proposal_source === 'PREVIOUS_IMPORT' && (
        <FormAlert tone="success">
          These columns come from your previous import with the same layout. Check them and confirm.
        </FormAlert>
      )}
      <section aria-labelledby="preview-heading" className="space-y-2 overflow-x-auto">
        <h2 id="preview-heading" className="text-xl font-semibold">
          {`First rows of ${preview.transaction_import.source_filename}`}
        </h2>
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b">
              {headers.map((header) => (
                <th key={header} className="py-1 pr-4">
                  {header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {preview.rows.map((row, index) => (
              <tr key={index} className="border-b">
                {row.map((cell, column) => (
                  <td key={column} className="py-1 pr-4">
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <p className="text-sm text-gray-600">
          {`${String(preview.transaction_import.total_rows)} rows in the file.`}
        </p>
      </section>
      <fieldset className="space-y-3 rounded border p-4">
        <legend className="px-1 font-semibold">Which column holds each field?</legend>
        {REQUIRED_FIELDS.map((field) => fieldSelect(field, true))}
        {OPTIONAL_FIELDS.map((field) => fieldSelect(field, false))}
        <div className="flex items-center justify-between gap-4">
          <label htmlFor={formatId} className="font-medium">
            How dates are written
          </label>
          <select
            id={formatId}
            value={dateFormat}
            onChange={(event) => {
              setDateFormat(event.target.value as DateFormat);
            }}
            className="rounded border border-gray-400 px-3 py-2"
          >
            {DATE_FORMATS.map((format) => (
              <option key={format} value={format}>
                {format}
              </option>
            ))}
          </select>
        </div>
      </fieldset>
      {attempted && problem !== null && <FormAlert tone="error">{problem}</FormAlert>}
      {confirm.isError && <FormAlert tone="error">{describeError(confirm.error)}</FormAlert>}
      <SubmitButton
        isPending={confirm.isPending}
        label="Confirm columns and import"
        pendingLabel="Starting the import…"
      />
    </form>
  );
}
