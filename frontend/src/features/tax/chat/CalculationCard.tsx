import { useQuery } from '@tanstack/react-query';
import { BadgeCheck, Calculator } from 'lucide-react';

import { ChatCard } from '../../../shared/components/ChatCard';
import { formatMoney } from '../../../shared/lib/money';
import { downloadReport } from '../../../shared/lib/reportPdf';
import { describeError } from '../../../shared/lib/problemMessages';
import { calculationQueryKey, getCalculation, WORKING_STATUSES } from '../api/taxApi';
import { CASE_REASON_TEXT, FAILURE_TEXT, WORKING_TEXT } from '../taxWording';
import { POLL_INTERVAL_MS } from './polling';

export function CalculationCard({ calculationId }: { calculationId: string }) {
  const calculation = useQuery({
    queryKey: calculationQueryKey(calculationId),
    queryFn: () => getCalculation(calculationId),
    refetchInterval: (query) =>
      query.state.data !== undefined && WORKING_STATUSES.includes(query.state.data.status)
        ? POLL_INTERVAL_MS
        : false,
  });
  const icon = <Calculator size={17} aria-hidden />;
  const kind = 'Tax calculation';

  if (calculation.isPending) {
    return <ChatCard icon={icon} kind={kind} title="Loading…" status="Loading" tone="working" />;
  }
  if (calculation.isError) {
    return (
      <ChatCard icon={icon} kind={kind} title="Unavailable" status="Unavailable" tone="failed">
        <p>{describeError(calculation.error)}</p>
      </ChatCard>
    );
  }
  const data = calculation.data;
  const income = data.inputs.taxable_income;
  const title = `Tax year ${String(data.tax_year)}${income === undefined ? '' : ` · income ${formatMoney(income)}`}`;

  if (data.status === 'FAILED') {
    return (
      <ChatCard icon={icon} kind={kind} title={title} status="Failed" tone="failed">
        <p>{FAILURE_TEXT[data.failure_reason ?? ''] ?? FAILURE_TEXT.processing_failed}</p>
      </ChatCard>
    );
  }
  if (WORKING_STATUSES.includes(data.status) || data.outcome === null) {
    return (
      <ChatCard
        icon={icon}
        kind={kind}
        title={title}
        status={WORKING_TEXT[data.status]}
        tone="working"
      />
    );
  }
  if (data.outcome === 'DECLINED') {
    const reason = data.case_summary?.reason;
    return (
      <ChatCard icon={icon} kind={kind} title={title} status="Not calculated" tone="attention">
        <p>
          {typeof reason === 'string'
            ? (CASE_REASON_TEXT[reason] ?? reason)
            : 'FinBot’s rules do not cover this case.'}
        </p>
      </ChatCard>
    );
  }

  const refund = data.balance?.startsWith('-') ?? false;
  return (
    <ChatCard
      icon={icon}
      kind={kind}
      title={title}
      status="Calculated"
      tone="done"
      download={() =>
        downloadReport({
          title: 'Income tax calculation',
          subtitle: `Tax year ${String(data.tax_year)}`,
          filename: `finbot-tax-calculation-${String(data.tax_year)}`,
          sections: [
            {
              heading: 'Result',
              facts: [
                ['Tax year', String(data.tax_year)],
                ...(income === undefined
                  ? []
                  : [['Taxable income', formatMoney(income)] as [string, string]]),
                ...(data.result === null
                  ? []
                  : [['Income tax', formatMoney(data.result)] as [string, string]]),
                ...(data.balance === null
                  ? []
                  : [
                      [
                        refund ? 'Refundable' : 'Still payable',
                        formatMoney(refund ? data.balance.slice(1) : data.balance),
                      ] as [string, string],
                    ]),
              ],
            },
            {
              heading: 'How it was calculated',
              table: {
                head: ['Step', 'Amount'],
                numericColumns: [1],
                rows: data.steps.map((step) => [step.description, formatMoney(step.amount)]),
              },
            },
            ...(data.explanation === null
              ? []
              : [
                  {
                    heading: 'Explanation, checked against the law',
                    paragraphs: [data.explanation],
                  },
                ]),
          ],
        })
      }
    >
      <div className="grid gap-2 sm:grid-cols-2">
        {data.result !== null && (
          <div className="border-line rounded-xl border px-3 py-2">
            <p className="text-muted text-xs">Income tax</p>
            <p className="font-display text-lg font-semibold">{formatMoney(data.result)}</p>
          </div>
        )}
        {data.balance !== null && (
          <div className="border-line rounded-xl border px-3 py-2">
            <p className="text-muted text-xs">{refund ? 'Refundable' : 'Still payable'}</p>
            <p className="font-display text-lg font-semibold">
              {formatMoney(refund ? data.balance.slice(1) : data.balance)}
            </p>
          </div>
        )}
      </div>
      <details className="group">
        <summary className="text-muted hover:text-ink cursor-pointer text-xs font-medium">
          How it was calculated
        </summary>
        <table className="mt-2 w-full text-left text-sm">
          <tbody>
            {data.steps.map((step, index) => (
              <tr key={`${String(index)}:${step.description}`} className="border-line border-t">
                <td className="py-1.5 pr-3">{step.description}</td>
                <td className="py-1.5 text-right tabular-nums">{formatMoney(step.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
      {data.explanation !== null && (
        <p className="text-muted flex items-start gap-1.5 text-xs">
          <BadgeCheck size={14} aria-hidden className="text-ok mt-px shrink-0" />
          {data.explanation}
        </p>
      )}
    </ChatCard>
  );
}
