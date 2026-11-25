// UC-11 step 10, A2.10 and E1.3: follow a calculation until it completes, then show
// the result, every step, the rule version and the provisions it applies. The
// explanation appears only when verification supported it.
import { useQuery } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { formatMoney } from '../../../shared/lib/money';
import { describeError } from '../../../shared/lib/problemMessages';
import {
  calculationQueryKey,
  getCalculation,
  WORKING_STATUSES,
  type Calculation,
} from '../api/taxApi';
import { Disclaimer, EvidenceList } from '../components/EvidenceList';
import {
  CALCULATION_OUTCOME_TEXT,
  CASE_REASON_TEXT,
  ESCALATION_TEXT,
  FAILURE_TEXT,
  UNEXPLAINED_TEXT,
  WORKING_TEXT,
} from '../taxWording';
import { POLL_INTERVAL_MS } from './AskPage';
import { Loading } from '../../../shared/components/Loading';

function changeInputsLink(calculation: Calculation): string {
  const params = new URLSearchParams({ tax_year: String(calculation.tax_year) });
  const { inputs } = calculation;
  if (inputs.taxable_income !== undefined) params.set('taxable_income', inputs.taxable_income);
  if (inputs.salary_exceeds_75_percent !== undefined)
    params.set('salaried', inputs.salary_exceeds_75_percent);
  if (inputs.tax_already_deducted !== undefined)
    params.set('deducted', inputs.tax_already_deducted);
  return `/calculate?${params.toString()}`;
}

function Result({ calculation }: { calculation: Calculation }) {
  if (calculation.status === 'FAILED') {
    return (
      <FormAlert tone="error">
        {FAILURE_TEXT[calculation.failure_reason ?? ''] ?? FAILURE_TEXT.processing_failed ?? ''}
      </FormAlert>
    );
  }
  if (WORKING_STATUSES.includes(calculation.status) || calculation.outcome === null) {
    return <p role="status">{`${WORKING_TEXT[calculation.status]}…`}</p>;
  }
  const reason = calculation.case_summary?.reason;
  if (calculation.outcome === 'DECLINED') {
    return (
      <div className="space-y-3">
        <h2 className="text-lg font-semibold">{CALCULATION_OUTCOME_TEXT.DECLINED}</h2>
        {typeof reason === 'string' && <p>{CASE_REASON_TEXT[reason] ?? reason}</p>}
        <p className="text-sm">{ESCALATION_TEXT}</p>
      </div>
    );
  }
  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold">{CALCULATION_OUTCOME_TEXT[calculation.outcome]}</h2>
      {calculation.result !== null && (
        <p className="text-xl">{`Income tax for tax year ${String(calculation.tax_year)}: ${formatMoney(calculation.result)}`}</p>
      )}
      {calculation.balance !== null && (
        <p>
          {calculation.balance.startsWith('-')
            ? `Refundable after tax already deducted: ${formatMoney(calculation.balance.slice(1))}`
            : `Still payable after tax already deducted: ${formatMoney(calculation.balance)}`}
        </p>
      )}
      <table className="w-full text-left">
        <caption className="text-left font-semibold">How it was calculated</caption>
        <thead>
          <tr>
            <th scope="col">Step</th>
            <th scope="col" className="text-right">
              Amount
            </th>
          </tr>
        </thead>
        <tbody>
          {calculation.steps.map((step, index) => (
            <tr key={`${String(index)}:${step.description}`} className="border-t">
              <td>{step.description}</td>
              <td className="text-right">{formatMoney(step.amount)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-sm text-gray-600">
        {`Rule ${calculation.rule_id}, version ${calculation.rule_version ?? '-'}, applying the law as it stood on ${calculation.effective_date ?? '-'}.`}
      </p>
      {calculation.explanation !== null ? (
        <section aria-labelledby="explanation-heading" className="space-y-2">
          <h3 id="explanation-heading" className="font-semibold">
            Why
          </h3>
          <p className="whitespace-pre-line">{calculation.explanation}</p>
        </section>
      ) : (
        <p className="text-sm">{UNEXPLAINED_TEXT}</p>
      )}
      <h3 className="font-semibold">Provisions applied</h3>
      <EvidenceList evidence={calculation.citations} label="Provisions applied" />
    </div>
  );
}

export function CalculationPage() {
  const { calculationId = '' } = useParams();
  const calculation = useQuery({
    queryKey: calculationQueryKey(calculationId),
    queryFn: () => getCalculation(calculationId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status !== undefined && WORKING_STATUSES.includes(status) ? POLL_INTERVAL_MS : false;
    },
  });

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-8">
      <Link to="/calculate" className="underline">
        New calculation
      </Link>
      <h1 className="text-2xl font-bold">Tax calculation</h1>
      {calculation.isPending && <Loading>Loading the calculation…</Loading>}
      {calculation.isError && (
        <FormAlert tone="error">{describeError(calculation.error)}</FormAlert>
      )}
      {calculation.isSuccess && (
        <>
          <Result calculation={calculation.data} />
          {calculation.data.status === 'COMPLETED' && (
            <p>
              <Link to={changeInputsLink(calculation.data)} className="underline">
                Change the inputs and calculate again
              </Link>
            </p>
          )}
          <Disclaimer text={calculation.data.disclaimer} />
        </>
      )}
    </main>
  );
}
