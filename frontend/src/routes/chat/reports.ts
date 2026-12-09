import type { DocumentDetail } from '../../features/documents/api/documentsApi';
import {
  documentTitle,
  fieldLabel,
  monthlyParts,
  periodLabel,
  STATUS_LABELS,
} from '../../features/documents/documentWording';
import { currentValue, displayValue } from '../../features/documents/fieldDisplay';
import type { RunReport } from '../../features/reconciliation/api/reconciliationApi';
import {
  FINDING_TYPE_TEXT,
  formatDay,
  formatMoney,
  formatPeriod,
  formatScore,
  METHOD_TEXT,
  RESOLUTION_TEXT,
  SEVERITY_TEXT,
} from '../../features/reconciliation/reconciliationWording';
import { downloadReport, safeFilename } from '../../shared/lib/reportPdf';

const MONTHLY_COLUMNS = ['gross_salary', 'tax_deducted', 'net_paid'] as const;

export function downloadReconciliationReport(report: RunReport): Promise<void> {
  const { run, findings, paired } = report;
  const bySeverity = new Map<string, number>();
  for (const finding of findings) {
    const label = SEVERITY_TEXT[finding.severity];
    bySeverity.set(label, (bySeverity.get(label) ?? 0) + 1);
  }
  const day = formatDay((run.completed_at ?? run.requested_at).slice(0, 10));
  return downloadReport({
    title: 'Reconciliation report',
    subtitle: `Run of ${day}`,
    filename: `finbot-reconciliation-${day.replace(/\s+/g, '-').toLowerCase()}`,
    sections: [
      {
        heading: 'Summary',
        paragraphs: [
          findings.length === 0
            ? `Every one of ${String(run.record_count)} bank records matched the documents. Nothing needs review.`
            : `${String(run.matched_count)} of ${String(run.entry_count)} expected entries were matched to a bank record. FinBot found ${String(findings.length)} potential discrepanc${findings.length === 1 ? 'y' : 'ies'} to review.`,
        ],
        facts: [
          ['Documents compared', String(run.document_ids.length)],
          ['Bank record sets', String(run.import_ids.length)],
          ['Bank records read', String(run.record_count)],
          ['Entries matched', `${String(run.matched_count)} of ${String(run.entry_count)}`],
          [
            'Discrepancies',
            findings.length === 0
              ? 'None'
              : [...bySeverity.entries()]
                  .map(([label, count]) => `${label}: ${String(count)}`)
                  .join(', '),
          ],
        ],
      },
      {
        heading: 'Potential discrepancies',
        paragraphs: findings.length === 0 ? ['None found.'] : [],
        table: {
          head: ['#', 'Type', 'Period', 'Severity', 'Status', 'Explanation'],
          rows: findings.map((finding, index) => [
            String(index + 1),
            FINDING_TYPE_TEXT[finding.finding_type],
            finding.period === null ? '-' : formatPeriod(finding.period),
            SEVERITY_TEXT[finding.severity],
            RESOLUTION_TEXT[finding.resolution_status] +
              (finding.resolution_reason === null ? '' : `: ${finding.resolution_reason}`),
            finding.explanation ?? 'No explanation available; see the raw comparison in FinBot.',
          ]),
        },
      },
      {
        heading: 'Matched months',
        paragraphs: paired.length === 0 ? ['No month was matched.'] : [],
        table: {
          head: ['Month', 'Bank record', 'Amount', 'How it was matched'],
          numericColumns: [2],
          rows: paired.map((month) => [
            formatPeriod(month.period),
            month.record === null
              ? 'Record no longer available'
              : `${formatDay(month.record.record_date)}, ${month.record.description}`,
            month.record === null ? '-' : formatMoney(month.record.amount),
            `${METHOD_TEXT[month.match_method]}, score ${formatScore(month.score)}`,
          ]),
        },
      },
    ],
  });
}

export function downloadDocumentReport(document: DocumentDetail): Promise<void> {
  const shown = (name: string) => {
    const field = document.fields.find((candidate) => candidate.name === name);
    return field === undefined
      ? '-'
      : (displayValue(field.name, currentValue(field)) ?? 'Not found');
  };
  const details = document.fields.filter((field) => monthlyParts(field.name) === null);
  const periods = [
    ...new Set(document.fields.flatMap((field) => monthlyParts(field.name)?.period ?? [])),
  ].sort();
  const title = documentTitle(document);
  return downloadReport({
    title,
    subtitle: `Status: ${STATUS_LABELS[document.status]}`,
    filename: `finbot-${safeFilename(title)}`,
    sections: [
      {
        heading: 'Values read from the document',
        paragraphs: [
          'Identity numbers are masked: only their last four characters are shown. Confidence is how sure FinBot is of each reading.',
        ],
        table: {
          head: ['Field', 'Value', 'Confidence'],
          numericColumns: [2],
          rows: details.map((field) => [
            fieldLabel(field.name),
            shown(field.name),
            `${String(Math.round(field.confidence * 100))}%`,
          ]),
        },
      },
      ...(periods.length === 0
        ? []
        : [
            {
              heading: 'Monthly figures',
              table: {
                head: ['Month', 'Gross salary', 'Tax deducted', 'Net paid'],
                numericColumns: [1, 2, 3],
                rows: periods.map((period) => [
                  periodLabel(period),
                  ...MONTHLY_COLUMNS.map((column) => shown(`monthly.${period}.${column}`)),
                ]),
              },
            },
          ]),
    ],
  });
}
