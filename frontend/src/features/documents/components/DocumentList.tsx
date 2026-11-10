import { Link } from 'react-router-dom';

import type { DocumentSummary } from '../api/documentsApi';
import { documentTitle } from '../documentWording';
import { StatusBadge } from './StatusBadge';

const DATE = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' });

/** The user's documents, newest first, each linking to its review page. */
export function DocumentList({ documents }: { documents: readonly DocumentSummary[] }) {
  if (documents.length === 0) {
    return <p>You have not uploaded any documents yet.</p>;
  }
  return (
    <table className="w-full text-left">
      <thead>
        <tr className="border-b">
          <th className="py-2">Document</th>
          <th className="py-2">Uploaded</th>
          <th className="py-2">Status</th>
        </tr>
      </thead>
      <tbody>
        {documents.map((document) => (
          <tr key={document.document_id} className="border-b">
            <td className="py-2">
              <Link to={`/documents/${document.document_id}`} className="underline">
                {documentTitle(document)}
              </Link>
            </td>
            <td className="py-2">{DATE.format(new Date(document.uploaded_at))}</td>
            <td className="py-2">
              <StatusBadge status={document.status} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
