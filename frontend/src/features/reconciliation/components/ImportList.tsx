import { Link } from 'react-router-dom';

import type { TransactionImport } from '../api/importsApi';
import { IMPORT_STATUS_TEXT } from '../reconciliationWording';

const DATE = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' });

/** The user's imports, newest first, each linking to its mapping or result. */
export function ImportList({ imports }: { imports: readonly TransactionImport[] }) {
  if (imports.length === 0) {
    return <p>You have not imported any records yet.</p>;
  }
  return (
    <table className="w-full text-left">
      <thead>
        <tr className="border-b">
          <th className="py-2">File</th>
          <th className="py-2">Uploaded</th>
          <th className="py-2">Status</th>
          <th className="py-2">Rows imported</th>
        </tr>
      </thead>
      <tbody>
        {imports.map((found) => (
          <tr key={found.import_id} className="border-b">
            <td className="py-2">
              <Link to={`/transactions/${found.import_id}`} className="underline">
                {found.source_filename}
              </Link>
            </td>
            <td className="py-2">{DATE.format(new Date(found.uploaded_at))}</td>
            <td className="py-2">{IMPORT_STATUS_TEXT[found.status]}</td>
            <td className="py-2">
              {found.status === 'IMPORTED'
                ? `${String(found.accepted_count)} of ${String(found.total_rows)}`
                : '-'}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
