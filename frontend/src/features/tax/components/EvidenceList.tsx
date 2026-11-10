// The provisions an answer cites, or the law FinBot found when it could not answer.
// Each one opens at its official source (UC-12 post-condition 2).
import type { Evidence } from '../api/taxApi';

interface EvidenceListProps {
  evidence: readonly Evidence[];
  label: string;
}

export function EvidenceList({ evidence, label }: EvidenceListProps) {
  return (
    <ol aria-label={label} className="space-y-2">
      {evidence.map((item) => (
        <li key={item.evidence_id} className="rounded border p-3">
          <p className="font-medium">
            <a href={item.source_url} target="_blank" rel="noreferrer" className="underline">
              {`${item.source_title}, ${item.section_ref}`}
            </a>
          </p>
          <p className="text-sm text-gray-600">{`In force from ${item.effective_date}`}</p>
          <p className="mt-1 text-sm">{item.snippet}</p>
        </li>
      ))}
    </ol>
  );
}

export function Disclaimer({ text }: { text: string }) {
  return <p className="text-sm text-gray-600">{text}</p>;
}
