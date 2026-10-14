// The parts of a run's report: the findings to review, most severe first
// (UC-09 step 1), and which record paid each certified month (UC-08 Result).
import { Link } from 'react-router-dom';

import type { Finding, PairedMonth } from '../api/reconciliationApi';
import {
  FINDING_TYPE_TEXT,
  formatDay,
  formatMoney,
  formatPeriod,
  formatScore,
  METHOD_TEXT,
  RESOLUTION_TEXT,
  SEVERITY_TEXT,
} from '../reconciliationWording';

export function FindingList({ findings }: { findings: readonly Finding[] }) {
  return (
    <ul className="space-y-3">
      {findings.map((finding) => (
        <li key={finding.finding_id} className="space-y-1 rounded border p-3">
          <p className="flex flex-wrap items-baseline gap-x-3">
            <Link to={`/findings/${finding.finding_id}`} className="font-semibold underline">
              {FINDING_TYPE_TEXT[finding.finding_type]}
              {finding.period !== null ? ` - ${formatPeriod(finding.period)}` : ''}
            </Link>
            <span>{`Severity: ${SEVERITY_TEXT[finding.severity]}`}</span>
            <span>{`Confidence: ${formatScore(finding.confidence)}`}</span>
            <span>{RESOLUTION_TEXT[finding.resolution_status]}</span>
          </p>
          <p className="text-sm">
            {finding.explanation ?? 'Unexplained: open it to see the raw comparison.'}
          </p>
        </li>
      ))}
    </ul>
  );
}

export function PairedMonths({ paired }: { paired: readonly PairedMonth[] }) {
  if (paired.length === 0) {
    return <p>No month was paired with a record.</p>;
  }
  return (
    <table className="w-full text-left text-sm">
      <thead>
        <tr className="border-b">
          <th className="py-2">Month</th>
          <th className="py-2">Record</th>
          <th className="py-2">Amount</th>
          <th className="py-2">How it was matched</th>
        </tr>
      </thead>
      <tbody>
        {paired.map((month) => (
          <tr key={`${month.document_id}:${month.period}`} className="border-b">
            <td className="py-2">{formatPeriod(month.period)}</td>
            <td className="py-2">
              {month.record !== null
                ? `${formatDay(month.record.record_date)} - ${month.record.description}`
                : 'Record no longer available'}
            </td>
            <td className="py-2">
              {month.record !== null ? formatMoney(month.record.amount) : '-'}
            </td>
            <td className="py-2">
              {`${METHOD_TEXT[month.match_method]}, score ${formatScore(month.score)}${month.match_class === 'PROBABLE' ? ' (probable)' : ''}`}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
