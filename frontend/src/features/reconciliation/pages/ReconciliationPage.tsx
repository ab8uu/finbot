// UC-08: start a reconciliation and see past runs.
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { listRuns, RUNS_QUERY_KEY, type Run } from '../api/reconciliationApi';
import { RunRequestForm } from '../components/RunRequestForm';
import { RUN_STATUS_TEXT } from '../reconciliationWording';
import { Loading } from '../../../shared/components/Loading';

const DATE = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' });

function RunList({ runs }: { runs: readonly Run[] }) {
  if (runs.length === 0) {
    return <p>You have not run a reconciliation yet.</p>;
  }
  return (
    <table className="w-full text-left">
      <thead>
        <tr className="border-b">
          <th className="py-2">Requested</th>
          <th className="py-2">Status</th>
          <th className="py-2">Findings</th>
        </tr>
      </thead>
      <tbody>
        {runs.map((run) => (
          <tr key={run.run_id} className="border-b">
            <td className="py-2">
              <Link to={`/reconciliation/${run.run_id}`} className="underline">
                {DATE.format(new Date(run.requested_at))}
              </Link>
            </td>
            <td className="py-2">{RUN_STATUS_TEXT[run.status]}</td>
            <td className="py-2">{run.status === 'COMPLETED' ? String(run.finding_count) : '-'}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function ReconciliationPage() {
  const runs = useQuery({ queryKey: RUNS_QUERY_KEY, queryFn: listRuns });

  return (
    <main className="mx-auto max-w-4xl space-y-8 p-8">
      <h1 className="text-2xl font-bold">Reconciliation</h1>
      <section aria-labelledby="new-run-heading" className="space-y-4 rounded border p-4">
        <h2 id="new-run-heading" className="text-xl font-semibold">
          Compare a certificate with your records
        </h2>
        <RunRequestForm />
      </section>
      <section aria-labelledby="runs-heading" className="space-y-3">
        <h2 id="runs-heading" className="text-xl font-semibold">
          Past runs
        </h2>
        {runs.isPending && <Loading>Loading your runs…</Loading>}
        {runs.isError && <FormAlert tone="error">{describeError(runs.error)}</FormAlert>}
        {runs.isSuccess && <RunList runs={runs.data} />}
      </section>
    </main>
  );
}
