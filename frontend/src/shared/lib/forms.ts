import type { FormEvent } from 'react';
import type { FieldValues, Path, UseFormSetError } from 'react-hook-form';

import { ApiError } from './http';
import { describeFieldProblem } from './problemMessages';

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

export function hasFieldErrors(errors: object): boolean {
  return Object.keys(errors).length > 0;
}

export function onSubmitOf(
  handler: (event?: FormEvent<HTMLFormElement>) => Promise<void>,
): (event: FormEvent<HTMLFormElement>) => void {
  return (event) => {
    void handler(event);
  };
}
