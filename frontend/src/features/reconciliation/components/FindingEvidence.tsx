import type { FindingDetail } from '../api/reconciliationApi';
import {
  COMPARISON_FIELD_TEXT,
  DOCUMENT_KIND_TEXT,
  formatDay,
  formatMoney,
  formatPeriod,
  formatScore,
  METHOD_TEXT,
  PARTY_TEXT,
} from '../reconciliationWording';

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

export function FindingEvidence({ detail }: { detail: FindingDetail }) {
  const { finding, records, certificate } = detail;
  return (
    <section aria-labelledby="evidence-heading" className="space-y-2 overflow-x-auto">
      <h4 id="evidence-heading" className="text-xs font-semibold">
        Document and records side by side
      </h4>
      {certificate !== null && (
        <p>{`${DOCUMENT_KIND_TEXT[certificate.document_type] ?? 'Document'}, tax year ${String(certificate.tax_year)}. ${PARTY_TEXT[certificate.document_type] ?? 'Party'}: ${certificate.party ?? 'not read'}`}</p>
      )}
      <table className="w-full text-left text-xs">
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
        <table className="w-full text-left text-xs" aria-label="Records compared">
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
