import { AxiosError, AxiosHeaders, type AxiosResponse } from 'axios';
import { describe, expect, it } from 'vitest';

import { ApiError, toApiError } from './apiClient';

function axiosErrorWith(status: number, data: unknown, headers: Record<string, string> = {}) {
  const response = {
    status,
    data,
    headers,
    statusText: '',
    config: { headers: new AxiosHeaders() },
  } as AxiosResponse;
  return new AxiosError('failed', 'ERR_BAD_RESPONSE', undefined, undefined, response);
}

describe('toApiError', () => {
  it('uses the stable code from a problem+json body', () => {
    const error = axiosErrorWith(503, {
      status: 503,
      code: 'service.unavailable',
      correlation_id: 'trace-1',
    });

    expect(toApiError(error).code).toBe('service.unavailable');
  });

  it('keeps the correlation id from the problem body', () => {
    const error = axiosErrorWith(500, {
      status: 500,
      code: 'internal.error',
      correlation_id: 'trace-2',
    });

    expect(toApiError(error).correlationId).toBe('trace-2');
  });

  it('falls back to the response header when the body is not a problem', () => {
    const error = axiosErrorWith(502, '<html>bad gateway</html>', {
      'x-correlation-id': 'trace-3',
    });

    const apiError = toApiError(error);

    expect([apiError.code, apiError.correlationId]).toEqual(['http.error', 'trace-3']);
  });

  it('reports a network failure when there is no response at all', () => {
    expect(toApiError(new Error('offline')).code).toBe('network.unreachable');
  });

  it('produces an ApiError instance', () => {
    expect(toApiError(new Error('offline'))).toBeInstanceOf(ApiError);
  });
});
