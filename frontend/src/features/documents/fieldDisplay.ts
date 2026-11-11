// How a field's value is shown: amounts grouped in rupees, identifiers only by
// their last four characters (the full number is not stored anywhere).
import type { DocumentField } from './api/documentsApi';
import { itemParts, monthlyParts } from './documentWording';

type Shown = DocumentField['original'];

const RUPEES = new Intl.NumberFormat('en-PK', {
  minimumFractionDigits: 0,
  maximumFractionDigits: 2,
});

const AMOUNT_FIELDS = new Set([
  'gross_amount',
  'tax_deducted',
  'opening_balance',
  'closing_balance',
]);

function isAmount(fieldName: string): boolean {
  if (fieldName.startsWith('total_') || AMOUNT_FIELDS.has(fieldName)) {
    return true;
  }
  const item = itemParts(fieldName);
  return (
    monthlyParts(fieldName) !== null ||
    (item !== null && !['description', 'quantity', 'date'].includes(item.column))
  );
}

/** The value now in force: the user's correction if any, else what was read. */
export function currentValue(field: DocumentField): Shown {
  return field.corrected ?? field.original;
}

/** Display text for a stored value; null when nothing was found. */
export function displayValue(fieldName: string, value: Shown): string | null {
  if (value === null) {
    return null;
  }
  if (value.last_four !== null) {
    return `•••• ${value.last_four}`;
  }
  if (value.text === null) {
    return null;
  }
  return isAmount(fieldName) ? `Rs ${RUPEES.format(Number(value.text))}` : value.text;
}

/** What to prefill when editing: identifiers start empty, as their digits are not known. */
export function editableText(field: DocumentField): string {
  const value = currentValue(field);
  return value?.text ?? '';
}
