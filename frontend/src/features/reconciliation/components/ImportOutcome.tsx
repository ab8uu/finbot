// UC-07 steps 5-7, E4.6 and A2.7: progress while the rows are stored, then how
// many were imported and rejected, with the rejected rows and a download of
// exactly those rows to correct and import again.
import { useMutation } from '@tanstack/react-query';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { downloadRejectedRows, type TransactionImport } from '../api/importsApi';
import { IMPORT_STATUS_TEXT, RECORD_FIELD_TEXT, ROW_REASON_TEXT } from '../reconciliationWording';

const ROWS_SHOWN = 20;

function saveFile(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

function Progress({ found }: { found: TransactionImport }) {
  const percent =
    found.total_rows === 0 ? 0 : Math.round((found.processed_rows / found.total_rows) * 100);
  return (
    <div className="space-y-2">
      <p role="status">
        {`Importing: ${String(found.processed_rows)} of ${String(found.total_rows)} rows checked`}
        {found.batch_count > 1
          ? `, in batches of 5,000 (${String(found.batch_count)} batches).`
          : '.'}
      </p>
      <progress max={100} value={percent} className="w-full" aria-label="Import progress" />
    </div>
  );
}

function RejectedRows({ found }: { found: TransactionImport }) {
  const download = useMutation({
    mutationFn: () => downloadRejectedRows(found.import_id),
    onSuccess: (blob) => {
      saveFile(blob, `rejected-rows-${found.source_filename}`);
    },
  });
  if (found.rejected_rows.length === 0) {
    return <p>Every row was imported.</p>;
  }
  return (
    <section aria-labelledby="rejected-heading" className="space-y-2">
      <h2 id="rejected-heading" className="text-xl font-semibold">
        Rows not imported
      </h2>
      <ul className="list-disc space-y-1 pl-6">
        {found.rejected_rows.slice(0, ROWS_SHOWN).map((row) => (
          <li key={row.row_number}>
            {`Row ${String(row.row_number)}: ${row.field !== null ? `${RECORD_FIELD_TEXT[row.field]} - ` : ''}${ROW_REASON_TEXT[row.reason] ?? row.reason}`}
          </li>
        ))}
      </ul>
      {found.rejected_rows.length > ROWS_SHOWN && (
        <p>{`…and ${String(found.rejected_rows.length - ROWS_SHOWN)} more.`}</p>
      )}
      {found.has_rejected_rows_file && (
        <button
          type="button"
          className="rounded border px-3 py-2"
          disabled={download.isPending}
          onClick={() => {
            download.mutate();
          }}
        >
          Download the rejected rows to correct them
        </button>
      )}
      {download.isError && <FormAlert tone="error">{describeError(download.error)}</FormAlert>}
    </section>
  );
}

export function ImportOutcome({ found }: { found: TransactionImport }) {
  switch (found.status) {
    case 'IMPORTING':
      return <Progress found={found} />;
    case 'IMPORTED':
      return (
        <div className="space-y-4">
          <FormAlert tone="success">
            {`Imported ${String(found.accepted_count)} rows; ${String(found.rejected_count)} could not be imported.`}
          </FormAlert>
          <RejectedRows found={found} />
        </div>
      );
    default:
      return <FormAlert tone="error">{`${IMPORT_STATUS_TEXT[found.status]}.`}</FormAlert>;
  }
}
