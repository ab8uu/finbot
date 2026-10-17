// A2.11: the thresholds a run decides with. They are stored with the run, so
// changing them and running again never alters an earlier report.
import { useId, useState } from 'react';

import type { Thresholds } from '../api/reconciliationApi';

const FIELDS: { key: keyof Thresholds; label: string; hint: string }[] = [
  {
    key: 'match_threshold',
    label: 'Matched at or above',
    hint: 'A pair scoring at least this counts as matched.',
  },
  {
    key: 'probable_threshold',
    label: 'Probable at or above',
    hint: 'Below the matched threshold but at least this: a probable match.',
  },
  {
    key: 'amount_tolerance',
    label: 'Amount tolerance',
    hint: 'How far an amount may differ, as a fraction, and still count as close.',
  },
];

export function ThresholdsFields({
  value,
  onChange,
}: {
  value: Thresholds;
  onChange: (next: Thresholds) => void;
}) {
  const baseId = useId();
  // The text as typed, so a half-typed "0." is not rewritten to "0" mid-entry.
  const [drafts, setDrafts] = useState<Record<keyof Thresholds, string>>({
    match_threshold: String(value.match_threshold),
    probable_threshold: String(value.probable_threshold),
    amount_tolerance: String(value.amount_tolerance),
  });
  return (
    <details className="rounded border p-4">
      <summary className="cursor-pointer font-medium">Adjust matching thresholds</summary>
      <div className="mt-3 space-y-3">
        {FIELDS.map(({ key, label, hint }) => (
          <div key={key} className="space-y-1">
            <label htmlFor={`${baseId}-${key}`} className="block font-medium">
              {label}
            </label>
            <input
              id={`${baseId}-${key}`}
              type="number"
              min={0.01}
              max={1}
              step={0.01}
              value={drafts[key]}
              onChange={(event) => {
                const text = event.target.value;
                setDrafts((current) => ({ ...current, [key]: text }));
                const parsed = Number(text);
                if (text.trim() !== '' && Number.isFinite(parsed)) {
                  onChange({ ...value, [key]: parsed });
                }
              }}
              className="w-32 rounded border border-gray-400 px-3 py-2"
            />
            <p className="text-sm text-gray-600">{hint}</p>
          </div>
        ))}
      </div>
    </details>
  );
}
