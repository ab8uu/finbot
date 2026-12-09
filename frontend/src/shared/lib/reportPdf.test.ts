import { describe, expect, it } from 'vitest';

import { buildReport, safeFilename } from './reportPdf';

describe('report PDF', () => {
  it('lays out the title, sections and tables, and pages long reports', async () => {
    const rows = Array.from({ length: 80 }, (_, index) => [String(index + 1), 'Missing credit']);
    const pdf = await buildReport({
      title: 'Reconciliation report',
      subtitle: 'Run of 9 Dec 2026',
      filename: 'report',
      sections: [
        { heading: 'Summary', paragraphs: ['Five to review.'], facts: [['Documents', '3']] },
        { heading: 'Discrepancies', table: { head: ['#', 'Type'], rows } },
      ],
    });

    expect(pdf.getNumberOfPages()).toBeGreaterThan(1);
    expect(pdf.output()).toContain('Reconciliation report');
  });

  it('makes a safe file name', () => {
    expect(safeFilename('Salary certificate, tax year 2026')).toBe(
      'salary-certificate-tax-year-2026',
    );
  });
});
