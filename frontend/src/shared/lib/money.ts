// Rupee amounts as the API sends them: decimal strings, never floats.
const THOUSANDS = /\B(?=(\d{3})+(?!\d))/g;

/** ``261166.00`` as ``Rs 261,166.00``, by string, so no amount ever passes through a float. */
export function formatMoney(amount: string): string {
  const negative = amount.startsWith('-');
  const [whole = '0', fraction = '00'] = (negative ? amount.slice(1) : amount).split('.');
  const text = `${whole.replace(THOUSANDS, ',')}.${fraction.padEnd(2, '0').slice(0, 2)}`;
  return `Rs ${negative ? '-' : ''}${text}`;
}
