import { describe, expect, it } from 'vitest';

import { ApiError } from './http';
import { readLinkToken } from './linkToken';
import { describeError, describeFieldProblem } from './problemMessages';

describe('describeError', () => {
  it('reads the same for every sign-in failure (UC-02 E1.3)', () => {
    expect(describeError(new ApiError(401, 'auth.invalid_credentials', 'id'))).toBe(
      'The email or password is incorrect.',
    );
  });

  it('gives a support reference for unexpected failures', () => {
    expect(describeError(new ApiError(500, 'internal.error', 'trace-9'))).toContain('trace-9');
  });

  it('copes with failures that are not API errors', () => {
    expect(describeError(new Error('boom'))).toBe('Something went wrong. Please try again.');
  });
});

describe('describeFieldProblem', () => {
  it('explains a password policy reason', () => {
    expect(describeFieldProblem({ field: 'password', reason: 'too_common' })).toMatch(/common/);
  });

  it('falls back for an unknown reason', () => {
    expect(describeFieldProblem({ field: 'x', reason: 'new_rule' })).toBe(
      'This value was not accepted.',
    );
  });
});

describe('readLinkToken', () => {
  it('reads the token from the URL fragment', () => {
    expect(readLinkToken('#token=abc-123')).toBe('abc-123');
  });

  it.each(['', '#', '#token=', '#other=1'])('returns null for %j', (hash) => {
    expect(readLinkToken(hash)).toBeNull();
  });
});
