// UC-04: upload a certificate and follow it through processing.
import { useQuery } from '@tanstack/react-query';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { DOCUMENTS_QUERY_KEY, listDocuments, PROCESSING_STATUSES } from '../api/documentsApi';
import { DocumentList } from '../components/DocumentList';
import { UploadForm } from '../components/UploadForm';
import { Loading } from '../../../shared/components/Loading';

export const POLL_INTERVAL_MS = 2000;

export function DocumentsPage() {
  const documents = useQuery({
    queryKey: DOCUMENTS_QUERY_KEY,
    queryFn: listDocuments,
    // Keep polling while the worker is still reading something.
    refetchInterval: (query) =>
      query.state.data?.some((d) => PROCESSING_STATUSES.includes(d.status))
        ? POLL_INTERVAL_MS
        : false,
  });

  return (
    <main className="mx-auto max-w-4xl space-y-8 p-8">
      <h1 className="text-2xl font-bold">Your documents</h1>
      <UploadForm />
      <section aria-labelledby="list-heading" className="space-y-3">
        <h2 id="list-heading" className="text-xl font-semibold">
          Uploaded documents
        </h2>
        {documents.isPending && <Loading>Loading your documents…</Loading>}
        {documents.isError && <FormAlert tone="error">{describeError(documents.error)}</FormAlert>}
        {documents.isSuccess && <DocumentList documents={documents.data} />}
      </section>
    </main>
  );
}
