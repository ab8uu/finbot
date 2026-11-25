// UC-07 after the upload: confirm the columns, then follow the import.
import { useQuery } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { getImport, getPreview, importQueryKey, previewQueryKey } from '../api/importsApi';
import { ImportOutcome } from '../components/ImportOutcome';
import { MappingForm } from '../components/MappingForm';
import { POLL_INTERVAL_MS } from './ImportsPage';
import { Loading } from '../../../shared/components/Loading';

export function ImportPage() {
  const { importId = '' } = useParams();
  const found = useQuery({
    queryKey: importQueryKey(importId),
    queryFn: () => getImport(importId),
    refetchInterval: (query) =>
      query.state.data?.status === 'IMPORTING' ? POLL_INTERVAL_MS : false,
  });
  const awaitingMapping = found.data?.status === 'AWAITING_MAPPING';
  const preview = useQuery({
    queryKey: previewQueryKey(importId),
    queryFn: () => getPreview(importId),
    enabled: awaitingMapping,
  });

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-8">
      <Link to="/transactions" className="underline">
        Back to your records
      </Link>
      <h1 className="text-2xl font-bold">{found.data?.source_filename ?? 'Import'}</h1>
      {found.isPending && <Loading>Loading the import…</Loading>}
      {found.isError && <FormAlert tone="error">{describeError(found.error)}</FormAlert>}
      {awaitingMapping && preview.isPending && <Loading>Reading the first rows…</Loading>}
      {awaitingMapping && preview.isError && (
        <FormAlert tone="error">{describeError(preview.error)}</FormAlert>
      )}
      {awaitingMapping && preview.isSuccess && (
        <MappingForm importId={importId} preview={preview.data} />
      )}
      {found.isSuccess && !awaitingMapping && <ImportOutcome found={found.data} />}
      {found.data?.status === 'IMPORTED' && (
        <Link to="/reconciliation" className="inline-block underline">
          Reconcile these records with a certificate
        </Link>
      )}
    </main>
  );
}
