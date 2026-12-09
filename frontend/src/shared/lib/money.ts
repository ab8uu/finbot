const THOUSANDS = /\B(?=(\d{3})+(?!\d))/g;

export function formatMoney(amount: string): string {
  const negative = amount.startsWith('-');
  const [whole = '0', fraction = '00'] = (negative ? amount.slice(1) : amount).split('.');
  const text = `${whole.replace(THOUSANDS, ',')}.${fraction.padEnd(2, '0').slice(0, 2)}`;
  return `Rs ${negative ? '-' : ''}${text}`;
}
