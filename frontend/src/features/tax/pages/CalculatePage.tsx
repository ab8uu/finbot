// UC-11 steps 1-6, A1.5, A2.10 and E2.6: choose the tax year, confirm the inputs -
// pre-filled from a confirmed salary certificate where there is one - and request
// the calculation. A refused input is shown next to its field. The URL can carry
// earlier inputs, so "change the inputs" on a result starts from them.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { SubmitButton } from '../../../shared/components/SubmitButton';
import { TextField } from '../../../shared/components/TextField';
import { ApiError, type FieldProblem } from '../../../shared/lib/http';
import { describeError, describeFieldProblem } from '../../../shared/lib/problemMessages';
import {
  CALCULATIONS_QUERY_KEY,
  calculationTypesQueryKey,
  listCalculationTypes,
  requestCalculation,
  type CalculationType,
} from '../api/taxApi';
import { FIELD_REASON_TEXT } from '../taxWording';
import { Loading } from '../../../shared/components/Loading';

interface Initial {
  taxableIncome: string;
  salaried: boolean;
  deducted: string;
}

function fieldText(problems: readonly FieldProblem[], field: string): string | undefined {
  const problem = problems.find((found) => found.field === field);
  return problem === undefined
    ? undefined
    : (FIELD_REASON_TEXT[problem.reason] ?? describeFieldProblem(problem));
}

function InputsForm({
  kind,
  taxYear,
  initial,
}: {
  kind: CalculationType;
  taxYear: number;
  initial: Initial;
}) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [taxableIncome, setTaxableIncome] = useState(initial.taxableIncome);
  const [salaried, setSalaried] = useState(initial.salaried);
  const [deducted, setDeducted] = useState(initial.deducted);
  const calculate = useMutation({
    mutationFn: requestCalculation,
    onSuccess: async (created) => {
      await queryClient.invalidateQueries({ queryKey: CALCULATIONS_QUERY_KEY });
      await navigate(`/calculations/${created.calculation_id}`);
    },
  });
  const problems = calculate.error instanceof ApiError ? calculate.error.fieldProblems : [];
  const label = (name: string) => kind.inputs.find((input) => input.name === name)?.label ?? name;

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    calculate.mutate({
      taxYear,
      taxableIncome,
      salaryExceeds75Percent: salaried,
      taxAlreadyDeducted: deducted,
    });
  };

  return (
    <form noValidate onSubmit={submit} className="space-y-4">
      {kind.prefill_document_id !== null && (
        <FormAlert tone="success">
          Pre-filled from your confirmed salary certificate for this tax year. Check each value
          before calculating.
        </FormAlert>
      )}
      <TextField
        label={label('taxable_income')}
        inputMode="decimal"
        value={taxableIncome}
        onChange={(event) => {
          setTaxableIncome(event.target.value);
        }}
        error={fieldText(problems, 'taxable_income')}
        hint="Gross salary less any exempt allowances, for the whole tax year."
      />
      <fieldset className="space-y-1">
        <legend className="font-medium">{label('salary_exceeds_75_percent')}</legend>
        <label className="mr-4">
          <input
            type="radio"
            name="salaried"
            checked={salaried}
            onChange={() => {
              setSalaried(true);
            }}
          />{' '}
          Yes
        </label>
        <label>
          <input
            type="radio"
            name="salaried"
            checked={!salaried}
            onChange={() => {
              setSalaried(false);
            }}
          />{' '}
          No
        </label>
      </fieldset>
      <TextField
        label={`${label('tax_already_deducted')} (optional)`}
        inputMode="decimal"
        value={deducted}
        onChange={(event) => {
          setDeducted(event.target.value);
        }}
        error={fieldText(problems, 'tax_already_deducted')}
      />
      {calculate.isError && problems.length === 0 && (
        <FormAlert tone="error">{describeError(calculate.error)}</FormAlert>
      )}
      <SubmitButton isPending={calculate.isPending} label="Calculate" pendingLabel="Sending…" />
    </form>
  );
}

function ForYear({ taxYear, search }: { taxYear: number; search: URLSearchParams }) {
  const types = useQuery({
    queryKey: calculationTypesQueryKey(taxYear),
    queryFn: () => listCalculationTypes(taxYear),
  });
  if (types.isPending) {
    return <Loading>Loading the inputs…</Loading>;
  }
  if (types.isError) {
    return <FormAlert tone="error">{describeError(types.error)}</FormAlert>;
  }
  const kind = types.data[0];
  if (kind === undefined) {
    return <FormAlert tone="error">No calculation is available.</FormAlert>;
  }
  const prefill = (name: string) => kind.inputs.find((input) => input.name === name)?.prefill ?? '';
  const initial: Initial = {
    taxableIncome: search.get('taxable_income') ?? prefill('taxable_income'),
    salaried: search.get('salaried') !== 'no',
    deducted: search.get('deducted') ?? prefill('tax_already_deducted'),
  };
  return (
    <InputsForm
      key={`${String(taxYear)}:${kind.prefill_document_id ?? ''}`}
      kind={kind}
      taxYear={taxYear}
      initial={initial}
    />
  );
}

export function CalculatePage() {
  const [search, setSearch] = useSearchParams();
  const offered = useQuery({
    queryKey: calculationTypesQueryKey(null),
    queryFn: () => listCalculationTypes(null),
  });
  const years = offered.data?.[0]?.tax_years ?? [];
  const asked = Number(search.get('tax_year'));
  const taxYear = years.includes(asked) ? asked : years.at(-1);

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-8">
      <h1 className="text-2xl font-bold">Calculate income tax on salary</h1>
      <p className="text-gray-700">
        FinBot calculates the figure with a tested rule for each tax year - never with a language
        model - and shows every step. It covers salaried individuals only: those whose salary is
        more than 75% of their taxable income.
      </p>
      {offered.isPending && <Loading>Loading…</Loading>}
      {offered.isError && <FormAlert tone="error">{describeError(offered.error)}</FormAlert>}
      {taxYear !== undefined && (
        <>
          <div className="space-y-1">
            <label htmlFor="calculation-tax-year" className="block font-medium">
              Tax year
            </label>
            <select
              id="calculation-tax-year"
              value={String(taxYear)}
              onChange={(event) => {
                setSearch({ tax_year: event.target.value });
              }}
              className="rounded border border-gray-400 px-3 py-2"
            >
              {[...years].reverse().map((year) => (
                <option key={year} value={String(year)}>
                  {`Tax year ${String(year)} (July ${String(year - 1)} – June ${String(year)})`}
                </option>
              ))}
            </select>
          </div>
          <ForYear taxYear={taxYear} search={search} />
        </>
      )}
    </main>
  );
}
