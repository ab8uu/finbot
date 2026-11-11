import { describe, expect, it } from 'vitest';

import { displayValue } from './fieldDisplay';
import { documentTitle, fieldLabel } from './documentWording';

const text = (value: string) => ({ text: value, last_four: null });

describe('field wording for every document kind', () => {
  it('names invoice items by row and column', () => {
    expect(fieldLabel('items.03.unit_price')).toBe('Item 3, rate');
    expect(fieldLabel('withholding_agent_ntn')).toBe('Withholding agent NTN');
  });

  it('shows item prices and certificate amounts in rupees, but not quantities', () => {
    expect(displayValue('items.01.amount', text('3000.00'))).toBe('Rs 3,000');
    expect(displayValue('gross_amount', text('500000.00'))).toBe('Rs 500,000');
    expect(displayValue('items.01.quantity', text('2'))).toBe('2');
  });

  it('titles a document by its kind', () => {
    expect(documentTitle({ document_type: 'INVOICE', tax_year: 2026 })).toBe(
      'Invoice, tax year 2026',
    );
  });
});
