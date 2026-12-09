import { useMutation, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, Check, MessageCircleQuestion, Pencil } from 'lucide-react';
import { useState } from 'react';

import {
  checkField,
  confirmDocument,
  DOCUMENTS_QUERY_KEY,
  documentQueryKey,
  importStatementRecords,
  type DocumentDetail,
  type DocumentField,
} from '../../features/documents/api/documentsApi';
import {
  describeIssue,
  fieldLabel,
  monthlyParts,
  periodLabel,
} from '../../features/documents/documentWording';
import { currentValue, displayValue, editableText } from '../../features/documents/fieldDisplay';
import { IMPORTS_QUERY_KEY } from '../../features/reconciliation/api/importsApi';
import { ApiError } from '../../shared/lib/http';
import { describeError } from '../../shared/lib/problemMessages';

const MONTHLY_COLUMNS = ['gross_salary', 'tax_deducted', 'net_paid'] as const;
const COLUMN_TEXT: Record<(typeof MONTHLY_COLUMNS)[number], string> = {
  gross_salary: 'Gross salary',
  tax_deducted: 'Tax deducted',
  net_paid: 'Net paid',
};

type Corrections = Record<string, string>;

function shownValue(field: DocumentField, corrections: Corrections): string {
  return corrections[field.name] ?? displayValue(field.name, currentValue(field)) ?? 'Not found';
}

function ValueEditor({
  documentId,
  field,
  onDone,
}: {
  documentId: string;
  field: DocumentField;
  onDone: (value: string | undefined) => void;
}) {
  const [value, setValue] = useState(editableText(field));
  const check = useMutation({
    mutationFn: (text: string) => checkField(documentId, field.name, text),
    onSuccess: (result) => {
      if (result.canonical !== null) {
        onDone(value.trim());
      }
    },
  });
  const rejected = check.isSuccess && check.data.canonical === null;
  return (
    <form
      className="space-y-1.5"
      onSubmit={(event) => {
        event.preventDefault();
        check.mutate(value);
      }}
    >
      {field.protection === 'IDENTIFIER' && (
        <p className="text-muted text-xs">
          Only the last four characters are kept. Type the full number.
        </p>
      )}
      <div className="flex gap-2">
        <input
          aria-label={`New value for ${fieldLabel(field.name)}`}
          value={value}
          autoFocus
          onChange={(event) => {
            setValue(event.target.value);
            check.reset();
          }}
          className="border-line bg-solid min-w-0 flex-1 rounded-lg border px-2.5 py-1.5"
        />
        <button
          type="submit"
          disabled={value.trim() === '' || check.isPending}
          className="bg-ink text-solid rounded-lg px-3 py-1.5 text-xs font-medium disabled:opacity-50"
        >
          {check.isPending ? 'Checking…' : 'Save'}
        </button>
        <button
          type="button"
          onClick={() => {
            onDone(undefined);
          }}
          className="border-line rounded-lg border px-3 py-1.5 text-xs"
        >
          Cancel
        </button>
      </div>
      {rejected && (
        <p role="alert" className="text-danger text-xs">
          {check.data.issues.map((issue) => describeIssue(issue.code)).join(' ')}
        </p>
      )}
      {check.isError && <p className="text-danger text-xs">{describeError(check.error)}</p>}
    </form>
  );
}

function FieldRow({
  documentId,
  field,
  label,
  corrections,
  checked,
  editable,
  editing,
  onEdit,
  onCorrect,
}: {
  documentId: string;
  field: DocumentField;
  label: string;
  corrections: Corrections;
  checked: ReadonlySet<string>;
  editable: boolean;
  editing: boolean;
  onEdit: (name: string | null) => void;
  onCorrect: (name: string, value: string) => void;
}) {
  const corrected = corrections[field.name] !== undefined;
  const needsLook = field.flagged && !corrected && !checked.has(field.name);
  return (
    <li className={`rounded-lg px-2.5 py-1.5 ${needsLook ? 'bg-warn-soft' : ''}`}>
      <div className="flex items-center gap-3">
        <span className="text-muted w-40 shrink-0 text-xs">{label}</span>
        <span className="min-w-0 flex-1 font-medium break-words">
          {shownValue(field, corrections)}
          {corrected && <span className="text-ok ml-2 text-xs">corrected</span>}
        </span>
        {needsLook && (
          <span className="text-warn inline-flex items-center gap-1 text-xs font-medium">
            <AlertTriangle size={12} aria-hidden /> Check
          </span>
        )}
        <span className="text-faint w-10 text-right text-xs tabular-nums">
          {`${String(Math.round(field.confidence * 100))}%`}
        </span>
        {editable && !editing && (
          <button
            type="button"
            aria-label={`Edit ${label}`}
            onClick={() => {
              onEdit(field.name);
            }}
            className="text-muted hover:text-ink rounded p-1"
          >
            <Pencil size={13} aria-hidden />
          </button>
        )}
      </div>
      {editing && (
        <div className="mt-2">
          <ValueEditor
            documentId={documentId}
            field={field}
            onDone={(value) => {
              if (value !== undefined) {
                onCorrect(field.name, value);
              }
              onEdit(null);
            }}
          />
        </div>
      )}
    </li>
  );
}

function confirmationProblem(error: unknown): string {
  if (error instanceof ApiError && error.code === 'document.fields_invalid') {
    return 'Some values are still missing or invalid. Fix the ones marked Check, then confirm again.';
  }
  if (error instanceof ApiError && error.fieldProblems.length > 0) {
    return error.fieldProblems
      .map((problem) => `${fieldLabel(problem.field)}: ${describeIssue(problem.reason)}`)
      .join(' ');
  }
  return describeError(error);
}

function StatementImport({ documentId }: { documentId: string }) {
  const queryClient = useQueryClient();
  const importRows = useMutation({
    mutationFn: () => importStatementRecords(documentId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: IMPORTS_QUERY_KEY });
    },
  });
  if (importRows.isSuccess) {
    return (
      <p className="text-ok inline-flex items-center gap-1.5">
        <Check size={14} aria-hidden /> Transactions imported. Ask FinBot to compare your documents
        with your bank records.
      </p>
    );
  }
  return (
    <div className="space-y-1.5">
      <button
        type="button"
        disabled={importRows.isPending}
        onClick={() => {
          importRows.mutate();
        }}
        className="bg-ink text-solid rounded-lg px-3 py-1.5 text-xs font-medium disabled:opacity-50"
      >
        {importRows.isPending ? 'Importing…' : 'Use these transactions for reconciliation'}
      </button>
      {importRows.isError && (
        <p className="text-danger text-xs">{describeError(importRows.error)}</p>
      )}
    </div>
  );
}

function Questions({
  fields,
  corrections,
  checked,
  onYes,
  onFix,
}: {
  fields: readonly DocumentField[];
  corrections: Corrections;
  checked: ReadonlySet<string>;
  onYes: (name: string) => void;
  onFix: (name: string) => void;
}) {
  const open = fields.filter(
    (field) => field.flagged && corrections[field.name] === undefined && !checked.has(field.name),
  );
  if (open.length === 0) {
    return null;
  }
  return (
    <div className="border-accent/30 bg-accent-soft/40 space-y-2 rounded-xl border px-3 py-2.5">
      <p className="flex items-center gap-1.5 font-medium">
        <MessageCircleQuestion size={15} aria-hidden className="text-accent" />
        {`I could not read ${open.length === 1 ? 'one value' : `${String(open.length)} values`} clearly. Can you check?`}
      </p>
      <ul className="space-y-2">
        {open.map((field) => (
          <li key={field.name} className="flex flex-wrap items-center gap-2">
            <span className="min-w-0 flex-1">
              {`I read the ${fieldLabel(field.name).toLowerCase()} as `}
              <strong>{shownValue(field, corrections)}</strong>
              {'. Is that right?'}
            </span>
            <button
              type="button"
              onClick={() => {
                onYes(field.name);
              }}
              className="border-line bg-solid hover:bg-raised rounded-lg border px-3 py-1 text-xs font-medium"
            >
              Yes
            </button>
            <button
              type="button"
              onClick={() => {
                onFix(field.name);
              }}
              className="border-line bg-solid hover:bg-raised rounded-lg border px-3 py-1 text-xs font-medium"
            >
              No, fix it
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function DocumentDetails({ document }: { document: DocumentDetail }) {
  const queryClient = useQueryClient();
  const [corrections, setCorrections] = useState<Corrections>({});
  const [editing, setEditing] = useState<string | null>(null);
  const [showMonths, setShowMonths] = useState(false);
  const [checked, setChecked] = useState<ReadonlySet<string>>(new Set());
  const reviewing = document.status === 'NEEDS_REVIEW';
  const editable = reviewing || document.status === 'EXTRACTED';
  const confirm = useMutation({
    mutationFn: () => confirmDocument(document.document_id, corrections),
    onSuccess: async () => {
      setCorrections({});
      await queryClient.invalidateQueries({ queryKey: DOCUMENTS_QUERY_KEY });
      await queryClient.invalidateQueries({ queryKey: documentQueryKey(document.document_id) });
    },
  });
  const details = document.fields.filter((field) => monthlyParts(field.name) === null);
  const byName = new Map(document.fields.map((field) => [field.name, field]));
  const periods = [
    ...new Set(document.fields.flatMap((field) => monthlyParts(field.name)?.period ?? [])),
  ].sort();
  const changed = Object.keys(corrections).length;
  const row = (field: DocumentField, label: string) => (
    <FieldRow
      key={field.name}
      documentId={document.document_id}
      field={field}
      label={label}
      corrections={corrections}
      checked={checked}
      editable={editable}
      editing={editing === field.name}
      onEdit={setEditing}
      onCorrect={(name, value) => {
        setCorrections((current) => ({ ...current, [name]: value }));
      }}
    />
  );

  return (
    <>
      {reviewing && (
        <Questions
          fields={document.fields}
          corrections={corrections}
          checked={checked}
          onYes={(name) => {
            setChecked((current) => new Set([...current, name]));
          }}
          onFix={(name) => {
            setEditing(name);
            const monthly = monthlyParts(name) !== null;
            if (monthly) {
              setShowMonths(true);
            }
          }}
        />
      )}
      <ul className="space-y-0.5">{details.map((field) => row(field, fieldLabel(field.name)))}</ul>
      {periods.length > 0 && (
        <details
          className="group"
          open={showMonths}
          onToggle={(event) => {
            setShowMonths(event.currentTarget.open);
          }}
        >
          <summary className="text-muted hover:text-ink cursor-pointer text-xs font-medium">
            {`Monthly figures (${String(periods.length)} months)`}
          </summary>
          <div className="mt-2 space-y-2">
            {periods.map((period) => (
              <div key={period}>
                <p className="text-muted px-2.5 text-xs font-semibold">{periodLabel(period)}</p>
                <ul className="space-y-0.5">
                  {MONTHLY_COLUMNS.flatMap((column) => {
                    const field = byName.get(`monthly.${period}.${column}`);
                    return field === undefined ? [] : [row(field, COLUMN_TEXT[column])];
                  })}
                </ul>
              </div>
            ))}
          </div>
        </details>
      )}
      {(reviewing || changed > 0) && (
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={confirm.isPending}
            onClick={() => {
              confirm.mutate();
            }}
            className="bg-ink text-solid rounded-lg px-4 py-2 text-sm font-medium disabled:opacity-50"
          >
            {confirm.isPending
              ? 'Confirming…'
              : changed === 0
                ? 'The values are right - confirm'
                : `Confirm with ${String(changed)} correction${changed === 1 ? '' : 's'}`}
          </button>
          {reviewing && (
            <span className="text-muted text-xs">Tap the pencil next to a value to fix it.</span>
          )}
        </div>
      )}
      {confirm.isError && (
        <p role="alert" className="text-danger text-xs">
          {confirmationProblem(confirm.error)}
        </p>
      )}
      {document.status === 'EXTRACTED' && document.document_type === 'BANK_STATEMENT' && (
        <StatementImport documentId={document.document_id} />
      )}
    </>
  );
}
