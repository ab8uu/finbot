// UC-06 steps 5-6 for one field: check a value with the server's own rules,
// then keep it as a correction. Nothing is saved until the record is confirmed.
import { useMutation } from '@tanstack/react-query';
import { useId, useState } from 'react';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { checkField, type DocumentField } from '../api/documentsApi';
import { describeIssue, fieldLabel } from '../documentWording';
import { editableText } from '../fieldDisplay';

interface FieldEditorProps {
  documentId: string;
  field: DocumentField;
  pending: string | undefined;
  onCorrect: (fieldName: string, value: string | undefined) => void;
}

export function FieldEditor({ documentId, field, pending, onCorrect }: FieldEditorProps) {
  const inputId = useId();
  const [value, setValue] = useState(pending ?? editableText(field));
  const check = useMutation({
    mutationFn: (text: string) => checkField(documentId, field.name, text),
  });
  const accepted = check.isSuccess && check.data.canonical !== null;
  const isIdentifier = field.protection === 'IDENTIFIER';

  return (
    <section aria-labelledby={`${inputId}-heading`} className="space-y-3 rounded border p-4">
      <h3 id={`${inputId}-heading`} className="font-semibold">
        {fieldLabel(field.name)}
      </h3>
      {field.issues.map((issue) => (
        <p
          key={issue.code}
          className={issue.severity === 'ERROR' ? 'text-red-800' : 'text-amber-900'}
        >
          {describeIssue(issue.code)}
        </p>
      ))}
      {isIdentifier && (
        <p className="text-sm text-gray-600">
          For your privacy FinBot keeps only the last four characters of this number. To correct it,
          type the full number.
        </p>
      )}
      <div className="space-y-1">
        <label htmlFor={inputId} className="block font-medium">
          Correct value
        </label>
        <input
          id={inputId}
          value={value}
          onChange={(event) => {
            setValue(event.target.value);
            check.reset();
          }}
          className="w-full rounded border border-gray-400 px-3 py-2"
        />
      </div>
      {check.isSuccess &&
        (accepted ? (
          <FormAlert tone="success">{`Accepted as ${check.data.canonical ?? ''}.`}</FormAlert>
        ) : (
          <p role="alert" className="rounded bg-red-50 p-3 text-red-800">
            {check.data.issues.map((issue) => describeIssue(issue.code)).join(' ')}
          </p>
        ))}
      {check.isError && <FormAlert tone="error">{describeError(check.error)}</FormAlert>}
      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          disabled={value.trim() === '' || check.isPending}
          onClick={() => {
            check.mutate(value);
          }}
          className="rounded border px-3 py-1 disabled:opacity-60"
        >
          {check.isPending ? 'Checking…' : 'Check value'}
        </button>
        <button
          type="button"
          disabled={!accepted}
          onClick={() => {
            onCorrect(field.name, value);
          }}
          className="rounded bg-blue-700 px-3 py-1 text-white disabled:opacity-60"
        >
          Use this value
        </button>
        {pending !== undefined && (
          <button
            type="button"
            onClick={() => {
              onCorrect(field.name, undefined);
              setValue(editableText(field));
              check.reset();
            }}
            className="rounded border px-3 py-1"
          >
            Undo correction
          </button>
        )}
      </div>
    </section>
  );
}
