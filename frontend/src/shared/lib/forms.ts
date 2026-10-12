// Form plumbing shared by every page: submitting through React Hook Form, and
// putting a failed submission's field-level reasons onto the form's own fields,
// so a server-side rule (password policy, a taken email) shows where it applies.
import type { FormEvent } from 'react';
import type { FieldValues, Path, UseFormSetError } from 'react-hook-form';

import { ApiError } from './http';
import { describeFieldProblem } from './problemMessages';

/** Mark each refused field that the form knows about; other problems are ignored. */
export function applyFieldProblems<T extends FieldValues>(
  error: unknown,
  fields: readonly Path<T>[],
  setError: UseFormSetError<T>,
): void {
  if (!(error instanceof ApiError)) {
    return;
  }
  for (const problem of error.fieldProblems) {
    const field = fields.find((name) => name === problem.field);
    if (field !== undefined) {
      setError(field, { type: 'server', message: describeFieldProblem(problem) });
    }
  }
}

/** True when any field currently shows an error, so a summary would only repeat it. */
export function hasFieldErrors(errors: object): boolean {
  return Object.keys(errors).length > 0;
}

/**
 * Adapt ``handleSubmit(onValid)`` for a ``<form onSubmit>``. React ignores the
 * promise it returns; validation and submission errors are handled inside it.
 */
export function onSubmitOf(
  handler: (event?: FormEvent<HTMLFormElement>) => Promise<void>,
): (event: FormEvent<HTMLFormElement>) => void {
  return (event) => {
    void handler(event);
  };
}
