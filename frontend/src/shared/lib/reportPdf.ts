export interface ReportTable {
  head: string[];
  rows: string[][];
  numericColumns?: number[];
}

export interface ReportSection {
  heading: string;
  paragraphs?: string[];
  facts?: [string, string][];
  table?: ReportTable;
}

export interface Report {
  title: string;
  subtitle: string;
  filename: string;
  sections: ReportSection[];
}

const INK: [number, number, number] = [17, 24, 39];
const MUTED: [number, number, number] = [100, 108, 120];
const BRAND: [number, number, number] = [23, 37, 84];
const MARGIN = 18;
const DISCLAIMER =
  'FinBot gives decision support, not legal or tax advice. Check important decisions with a qualified tax professional.';

export function safeFilename(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
}

export async function downloadReport(report: Report): Promise<void> {
  (await buildReport(report)).save(`${report.filename}.pdf`);
}

export async function buildReport(report: Report) {
  const [{ jsPDF }, { autoTable }] = await Promise.all([
    import('jspdf'),
    import('jspdf-autotable'),
  ]);
  const pdf = new jsPDF({ unit: 'mm', format: 'a4' });
  const width = pdf.internal.pageSize.getWidth();
  const height = pdf.internal.pageSize.getHeight();
  const usable = width - MARGIN * 2;
  const generated = new Date().toLocaleString(undefined, {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });

  pdf.setFillColor(...BRAND);
  pdf.rect(0, 0, width, 24, 'F');
  pdf.setTextColor(255, 255, 255);
  pdf.setFont('helvetica', 'bold');
  pdf.setFontSize(16);
  pdf.text('FinBot', MARGIN, 15);
  pdf.setFont('helvetica', 'normal');
  pdf.setFontSize(9);
  pdf.text('Pakistan tax decision support', width - MARGIN, 15, { align: 'right' });

  let y = 38;
  pdf.setTextColor(...INK);
  pdf.setFont('helvetica', 'bold');
  pdf.setFontSize(18);
  pdf.text(report.title, MARGIN, y);
  y += 7;
  pdf.setFont('helvetica', 'normal');
  pdf.setFontSize(10);
  pdf.setTextColor(...MUTED);
  pdf.text(`${report.subtitle}  ·  Generated ${generated}`, MARGIN, y);
  y += 4;
  pdf.setDrawColor(210, 214, 220);
  pdf.line(MARGIN, y, width - MARGIN, y);
  y += 8;

  const room = (needed: number) => {
    if (y + needed > height - 22) {
      pdf.addPage();
      y = 20;
    }
  };

  for (const section of report.sections) {
    room(14);
    pdf.setTextColor(...BRAND);
    pdf.setFont('helvetica', 'bold');
    pdf.setFontSize(12);
    pdf.text(section.heading, MARGIN, y);
    y += 6;
    pdf.setTextColor(...INK);
    pdf.setFont('helvetica', 'normal');
    pdf.setFontSize(10);
    for (const paragraph of section.paragraphs ?? []) {
      const lines = pdf.splitTextToSize(paragraph, usable) as string[];
      room(lines.length * 5);
      pdf.text(lines, MARGIN, y);
      y += lines.length * 5 + 2;
    }
    if (section.facts !== undefined && section.facts.length > 0) {
      autoTable(pdf, {
        startY: y,
        margin: { left: MARGIN, right: MARGIN },
        body: section.facts,
        theme: 'plain',
        styles: { fontSize: 10, cellPadding: 1.6, textColor: INK },
        columnStyles: { 0: { textColor: MUTED, cellWidth: 60 } },
      });
      y = (pdf as unknown as { lastAutoTable: { finalY: number } }).lastAutoTable.finalY + 6;
    }
    if (section.table !== undefined && section.table.rows.length > 0) {
      const numeric = Object.fromEntries(
        (section.table.numericColumns ?? []).map((column) => [
          column,
          { halign: 'right' as const },
        ]),
      );
      autoTable(pdf, {
        startY: y,
        margin: { left: MARGIN, right: MARGIN },
        head: [section.table.head],
        body: section.table.rows,
        theme: 'striped',
        headStyles: { fillColor: BRAND, textColor: 255, fontStyle: 'bold' },
        styles: { fontSize: 9, cellPadding: 2, textColor: INK },
        columnStyles: numeric,
      });
      y = (pdf as unknown as { lastAutoTable: { finalY: number } }).lastAutoTable.finalY + 8;
    }
    y += 2;
  }

  const pages = pdf.getNumberOfPages();
  for (let page = 1; page <= pages; page += 1) {
    pdf.setPage(page);
    pdf.setDrawColor(210, 214, 220);
    pdf.line(MARGIN, height - 16, width - MARGIN, height - 16);
    pdf.setFontSize(8);
    pdf.setTextColor(...MUTED);
    pdf.text(DISCLAIMER, MARGIN, height - 11, { maxWidth: usable - 25 });
    pdf.text(`Page ${String(page)} of ${String(pages)}`, width - MARGIN, height - 11, {
      align: 'right',
    });
  }
  return pdf;
}
