// UC-08 steps 10-11, A1.8, A2.11 and E2.6: follow a run until its report is
// ready, then review it. Polling the run is the in-app notification.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { ApiError } from '../../../shared/lib/http';
import { describeError, describeFieldProblem } from '../../../shared/lib/problemMessages';
import {
  getReport,
  rerun,
  runQueryKey,
  RUNS_QUERY_KEY,
  WORKING_RUN_STATUSES,
  type RunReport,
  type Thresholds,
} from '../api/reconciliationApi';
import { FindingList, PairedMonths } from '../components/ReportSections';
import { ThresholdsFields } from '../components/ThresholdsFields';
import { RUN_FAILURE_TEXT, RUN_STATUS_TEXT } from '../reconciliationWording';
import { POLL_INTERVAL_MS } from './ImportsPage';
import { Loading } from '../../../shared/components/Loading';

function Rerun({ report }: { report: RunReport }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [thresholds, setThresholds] = useState<Thresholds>(report.run.thresholds);
  const again = useMutation({
    mutationFn: () => rerun(report.run.run_id, thresholds),
    onSuccess: async (created) => {
      await queryClient.invalidateQueries({ queryKey: RUNS_QUERY_KEY });
      await navigate(`/reconciliation/${created.run_id}`);
    },
  });
  const field = again.error instanceof ApiError ? again.error.fieldProblems[0] : undefined;
  return (
    <section aria-labelledby="rerun-heading" className="space-y-3">
      <h2 id="rerun-heading" className="text-xl font-semibold">
        Run again with other thresholds
      </h2>
      <p className="text-sm text-gray-600">This report stays as it is; the new run is separate.</p>
      <ThresholdsFields value={thresholds} onChange={setThresholds} />
      {again.isError && (
        <FormAlert tone="error">
          {field !== undefined ? describeFieldProblem(field) : describeError(again.error)}
        </FormAlert>
      )}
      <button
        type="button"
        className="rounded border px-3 py-2"
        disabled={again.isPending}
        onClick={() => {
          again.mutate();
        }}
      >
        Run again
      </button>
    </section>
  );
}

function Report({ report }: { report: RunReport }) {
  const { run } = report;
  if (run.status === 'FAILED') {
    return (
      <FormAlert tone="error">
        {RUN_FAILURE_TEXT[run.failure_reason ?? ''] ?? RUN_STATUS_TEXT.FAILED}
      </FormAlert>
    );
  }
  if (run.status !== 'COMPLETED') {
    return <p role="status">{`${RUN_STATUS_TEXT[run.status]}…`}</p>;
  }
  return (
    <div className="space-y-6">
      <p>
        {`${String(run.matched_count)} of ${String(run.entry_count)} expected entries were paired with a record, across ${String(run.record_count)} records.`}
        {run.aligned_count > 0 &&
          ` ${String(run.aligned_count)} ${run.aligned_count === 1 ? 'record appears' : 'records appear'} in more than one record set and ${run.aligned_count === 1 ? 'was' : 'were'} compared once.`}
      </p>
      {run.semantic_available === false && (
        <FormAlert tone="error">
          Semantic matching was unavailable for this run, so it used exact and fuzzy matching only.
        </FormAlert>
      )}
      {report.all_matched ? (
        <FormAlert tone="success">
          Every record matched: there is nothing to review in this run.
        </FormAlert>
      ) : (
        <section aria-labelledby="findings-heading" className="space-y-3">
          <h2 id="findings-heading" className="text-xl font-semibold">
            {`Potential discrepancies to review (${String(report.findings.length)})`}
          </h2>
          <FindingList findings={report.findings} />
        </section>
      )}
      <section aria-labelledby="paired-heading" className="space-y-3">
        <h2 id="paired-heading" className="text-xl font-semibold">
          Matched months
        </h2>
        <PairedMonths paired={report.paired} />
      </section>
      <Rerun report={report} />
    </div>
  );
}

export function RunReportPage() {
  const { runId = '' } = useParams();
  const report = useQuery({
    queryKey: runQueryKey(runId),
    queryFn: () => getReport(runId),
    refetchInterval: (query) => {
      const status = query.state.data?.run.status;
      return status !== undefined && WORKING_RUN_STATUSES.includes(status)
        ? POLL_INTERVAL_MS
        : false;
    },
  });

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-8">
      <Link to="/reconciliation" className="underline">
        Back to reconciliation
      </Link>
      <h1 className="text-2xl font-bold">Reconciliation report</h1>
      {report.isPending && <Loading>Loading the report…</Loading>}
      {report.isError && <FormAlert tone="error">{describeError(report.error)}</FormAlert>}
      {report.isSuccess && <Report report={report.data} />}
    </main>
  );
}
