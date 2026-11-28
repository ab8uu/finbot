// UC-06 step 2: every field with its value and confidence, flagged ones marked.
// Details are listed; the monthly figures form a table, as on the certificate.
import type { DocumentField } from '../api/documentsApi';
import { fieldLabel, monthlyParts, periodLabel } from '../documentWording';
import { currentValue, displayValue } from '../fieldDisplay';

const MONTHLY_COLUMNS = ['gross_salary', 'tax_deducted', 'net_paid'] as const;

interface FieldListProps {
  fields: readonly DocumentField[];
  corrections: Readonly<Record<string, string>>;
  selected: string | null;
  onSelect: (fieldName: string) => void;
}

export function FieldList({ fields, corrections, selected, onSelect }: FieldListProps) {
  const details = fields.filter((field) => monthlyParts(field.name) === null);
  const byName = new Map(fields.map((field) => [field.name, field]));
  const periods = [
    ...new Set(fields.flatMap((field) => monthlyParts(field.name)?.period ?? [])),
  ].sort();

  const cell = (field: DocumentField, label: string) => (
    <FieldButton
      field={field}
      label={label}
      pending={corrections[field.name]}
      isSelected={selected === field.name}
      onSelect={onSelect}
    />
  );

  return (
    <div className="space-y-6">
      <section aria-labelledby="details-heading">
        <h3 id="details-heading" className="mb-2 font-semibold">
          Details
        </h3>
        <ul className="space-y-1">
          {details.map((field) => (
            <li key={field.name}>{cell(field, fieldLabel(field.name))}</li>
          ))}
        </ul>
      </section>
      {periods.length > 0 && (
        <section aria-labelledby="monthly-heading">
          <h3 id="monthly-heading" className="mb-2 font-semibold">
            Monthly figures
          </h3>
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <th>Month</th>
                <th>Gross salary</th>
                <th>Tax deducted</th>
                <th>Net paid</th>
              </tr>
            </thead>
            <tbody>
              {periods.map((period) => (
                <tr key={period}>
                  <th scope="row" className="font-normal">
                    {periodLabel(period)}
                  </th>
                  {MONTHLY_COLUMNS.map((column) => {
                    const field = byName.get(`monthly.${period}.${column}`);
                    return (
                      <td key={column}>
                        {field === undefined ? '—' : cell(field, fieldLabel(field.name))}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </div>
  );
}

interface FieldButtonProps {
  field: DocumentField;
  label: string;
  pending: string | undefined;
  isSelected: boolean;
  onSelect: (fieldName: string) => void;
}

function FieldButton({ field, label, pending, isSelected, onSelect }: FieldButtonProps) {
  const shown = displayValue(field.name, currentValue(field)) ?? 'Not found';
  const needsLook = field.flagged && pending === undefined;
  return (
    <button
      type="button"
      aria-pressed={isSelected}
      aria-label={`${label}: ${pending ?? shown}${needsLook ? ', needs checking' : ''}`}
      onClick={() => {
        onSelect(field.name);
      }}
      className={`flex w-full items-center justify-between gap-3 rounded px-2 py-1 text-left ${
        isSelected ? 'bg-accent-soft ring-2 ring-blue-600' : 'hover:bg-raised'
      } ${needsLook ? 'text-warn' : ''}`}
    >
      <span>
        <span className="sr-only md:not-sr-only md:mr-2 md:text-muted">{label}</span>
        <span className="font-medium">{pending ?? shown}</span>
        {pending !== undefined && (
          <span className="ml-2 text-sm text-accent-strong">(corrected)</span>
        )}
      </span>
      <span className="text-sm">
        {needsLook && <span className="mr-2 font-semibold">⚠ Check</span>}
        {`${String(Math.round(field.confidence * 100))}%`}
      </span>
    </button>
  );
}
