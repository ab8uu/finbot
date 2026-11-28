// UC-09 steps 2-3 and E1.3: one finding with the document and the records
// side by side, so the user can judge rather than trust. A finding without an
// explanation still shows its raw comparison, labelled as unexplained.
import { useQuery } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { findingQueryKey, getFinding, type FindingDetail } from '../api/reconciliationApi';
import { FindingDecision } from '../components/FindingDecision';
import {
  COMPARISON_FIELD_TEXT,
  DOCUMENT_KIND_TEXT,
  FINDING_TYPE_TEXT,
  formatDay,
  formatMoney,
  formatPeriod,
  formatScore,
  METHOD_TEXT,
  PARTY_TEXT,
  RESOLUTION_TEXT,
  SEVERITY_TEXT,
} from '../reconciliationWording';
import { Loading } from '../../../shared/components/Loading';

const MONEY_FIELDS = new Set([
  'amount',
  'gross_amount',
  'tax_deducted',
  'total_excl_tax',
  'total_amount',
  'total_gross_salary',
  'total_tax_deducted',
  'total_net_paid',
]);

function shown(field: string, value: string | null): string {
  if (value === null) {
    return 'Not found';
  }
  if (MONEY_FIELDS.has(field)) {
    return formatMoney(value);
  }
  return field === 'period' ? formatPeriod(value) : value;
}

function SideBySide({ detail }: { detail: FindingDetail }) {
  const { finding, records, certificate } = detail;
  return (
    <section aria-labelledby="evidence-heading" className="space-y-4">
      <h2 id="evidence-heading" className="text-xl font-semibold">
        Document and records side by side
      </h2>
      {certificate !== null && (
        <p>{`${DOCUMENT_KIND_TEXT[certificate.document_type] ?? 'Document'}, tax year ${String(certificate.tax_year)}. ${PARTY_TEXT[certificate.document_type] ?? 'Party'}: ${certificate.party ?? 'not read'}`}</p>
      )}
      <table className="w-full text-left">
        <thead>
          <tr className="border-b">
            <th className="py-2">Field</th>
            <th className="py-2">Document says</th>
            <th className="py-2">Records say</th>
          </tr>
        </thead>
        <tbody>
          {finding.comparison.map((row) => (
            <tr key={row.field} className={`border-b ${row.differs ? 'bg-warn-soft' : ''}`}>
              <td className="py-2">{COMPARISON_FIELD_TEXT[row.field] ?? row.field}</td>
              <td className="py-2">{shown(row.field, row.document_value)}</td>
              <td className="py-2">{shown(row.field, row.record_value)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {records.length > 0 && (
        <table className="w-full text-left text-sm" aria-label="Records compared">
          <thead>
            <tr className="border-b">
              <th className="py-2">Row</th>
              <th className="py-2">Date</th>
              <th className="py-2">Amount</th>
              <th className="py-2">Description</th>
              <th className="py-2">Counterparty</th>
              <th className="py-2">Reference</th>
            </tr>
          </thead>
          <tbody>
            {records.map((record) => (
              <tr key={record.record_id} className="border-b">
                <td className="py-2">{record.row_number}</td>
                <td className="py-2">{formatDay(record.record_date)}</td>
                <td className="py-2">{formatMoney(record.amount)}</td>
                <td className="py-2">{record.description}</td>
                <td className="py-2">{record.counterparty ?? '-'}</td>
                <td className="py-2">{record.reference ?? '-'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {detail.missing_record_ids.length > 0 && (
        <p className="text-sm">Some records of this finding are no longer available.</p>
      )}
      {finding.match_method !== null && finding.match_score !== null && (
        <p className="text-sm">
          {`Paired by ${METHOD_TEXT[finding.match_method].toLowerCase()}, score ${formatScore(finding.match_score)} (matched at ${formatScore(detail.thresholds.match_threshold)}).`}
        </p>
      )}
    </section>
  );
}

function Finding({ detail }: { detail: FindingDetail }) {
  const { finding } = detail;
  return (
    <div className="space-y-6">
      <p className="flex flex-wrap gap-x-4">
        <span>{`Severity: ${SEVERITY_TEXT[finding.severity]}`}</span>
        <span>{`Confidence: ${formatScore(finding.confidence)}`}</span>
        <span>{`Status: ${RESOLUTION_TEXT[finding.resolution_status]}`}</span>
      </p>
      {finding.explained && finding.explanation !== null ? (
        <p>{finding.explanation}</p>
      ) : (
        <FormAlert tone="error">
          Unexplained: the supporting evidence for an explanation is not available, so only the raw
          comparison is shown.
        </FormAlert>
      )}
      <SideBySide detail={detail} />
      {finding.resolution_status === 'OPEN' ? (
        <FindingDecision detail={detail} />
      ) : (
        <FormAlert tone="success">
          {`Decision recorded: ${RESOLUTION_TEXT[finding.resolution_status]}${finding.resolution_reason !== null ? ` - ${finding.resolution_reason}` : ''}.`}
        </FormAlert>
      )}
    </div>
  );
}

export function FindingPage() {
  const { findingId = '' } = useParams();
  const detail = useQuery({
    queryKey: findingQueryKey(findingId),
    queryFn: () => getFinding(findingId),
  });

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-8">
      {detail.isSuccess && (
        <Link to={`/reconciliation/${detail.data.finding.run_id}`} className="underline">
          Back to the report
        </Link>
      )}
      <h1 className="text-2xl font-bold">
        {detail.isSuccess
          ? `${FINDING_TYPE_TEXT[detail.data.finding.finding_type]}${detail.data.finding.period !== null ? ` - ${formatPeriod(detail.data.finding.period)}` : ''}`
          : 'Finding'}
      </h1>
      {detail.isPending && <Loading>Loading the finding…</Loading>}
      {detail.isError && <FormAlert tone="error">{describeError(detail.error)}</FormAlert>}
      {detail.isSuccess && <Finding detail={detail.data} />}
    </main>
  );
}
