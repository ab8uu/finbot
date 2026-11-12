// The outcome of an action: an error read out immediately, or a confirmation
// announced politely. Either can be dismissed with its close button; a new or
// different message shows again.
import { CheckCircle2, TriangleAlert, X } from 'lucide-react';
import { useState } from 'react';

interface FormAlertProps {
  tone: 'error' | 'success';
  children: string;
}

export function FormAlert({ tone, children }: FormAlertProps) {
  // The message that was dismissed: a different one shows again.
  const [dismissed, setDismissed] = useState<string | null>(null);

  if (dismissed === children) {
    return null;
  }
  const error = tone === 'error';
  return (
    <div
      role={error ? 'alert' : 'status'}
      className={`animate-rise flex items-start gap-2.5 rounded-xl border px-3.5 py-3 text-sm ${
        error ? 'border-danger/25 bg-danger-soft text-danger' : 'border-ok/25 bg-ok-soft text-ok'
      }`}
    >
      {error ? (
        <TriangleAlert size={17} aria-hidden className="mt-0.5 shrink-0" />
      ) : (
        <CheckCircle2 size={17} aria-hidden className="mt-0.5 shrink-0" />
      )}
      <p className="flex-1">{children}</p>
      <button
        type="button"
        aria-label="Dismiss"
        onClick={() => {
          setDismissed(children);
        }}
        className="-m-1 shrink-0 rounded-md p-1 opacity-70 transition-opacity hover:opacity-100"
      >
        <X size={15} aria-hidden />
      </button>
    </div>
  );
}
