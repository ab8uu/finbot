// UC-07: import a record file and see every import's state.
import { useQuery } from '@tanstack/react-query';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { IMPORTS_QUERY_KEY, listImports, WORKING_STATUSES } from '../api/importsApi';
import { ImportList } from '../components/ImportList';
import { ImportUploadForm } from '../components/ImportUploadForm';
import { Loading } from '../../../shared/components/Loading';

export const POLL_INTERVAL_MS = 2000;

export function ImportsPage() {
  const imports = useQuery({
    queryKey: IMPORTS_QUERY_KEY,
    queryFn: listImports,
    refetchInterval: (query) =>
      query.state.data?.some((found) => WORKING_STATUSES.includes(found.status))
        ? POLL_INTERVAL_MS
        : false,
  });

  return (
    <main className="mx-auto max-w-4xl space-y-8 p-8">
      <h1 className="text-2xl font-bold">Your transaction records</h1>
      <ImportUploadForm />
      <section aria-labelledby="imports-heading" className="space-y-3">
        <h2 id="imports-heading" className="text-xl font-semibold">
          Imported files
        </h2>
        {imports.isPending && <Loading>Loading your imports…</Loading>}
        {imports.isError && <FormAlert tone="error">{describeError(imports.error)}</FormAlert>}
        {imports.isSuccess && <ImportList imports={imports.data} />}
      </section>
    </main>
  );
}
