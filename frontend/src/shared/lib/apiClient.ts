// The single HTTP entry point for the frontend. Every feature calls the API
// through this module, so the base URL, the correlation id and the RFC 7807
// error shape are handled in one place rather than in every component.
import axios, { AxiosError, type AxiosInstance } from 'axios';

import type { components } from './apiTypes';

export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '/api/v1';
export const CORRELATION_ID_HEADER = 'x-correlation-id';
const REQUEST_TIMEOUT_MS = 15_000;

/** RFC 7807 body returned by every backend error (see backend api/errors.py). */
export interface ApiProblem {
  type: string;
  title: string;
  status: number;
  code: string;
  correlation_id?: string;
  errors?: { location: string[]; message: string; type: string }[];
}

/** A failed call, carrying the stable error code the UI should branch on. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly correlationId: string | undefined;

  constructor(status: number, code: string, correlationId: string | undefined) {
    super(`API request failed: ${code} (${String(status)})`);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.correlationId = correlationId;
  }
}

const NETWORK_ERROR_CODE = 'network.unreachable';

function isApiProblem(value: unknown): value is ApiProblem {
  return typeof value === 'object' && value !== null && 'code' in value && 'status' in value;
}

/** Convert any axios failure into an ApiError, preferring the server's problem body. */
export function toApiError(error: unknown): ApiError {
  if (error instanceof AxiosError && error.response) {
    const body: unknown = error.response.data;
    const headerId = error.response.headers[CORRELATION_ID_HEADER] as string | undefined;
    if (isApiProblem(body)) {
      return new ApiError(body.status, body.code, body.correlation_id ?? headerId);
    }
    return new ApiError(error.response.status, 'http.error', headerId);
  }
  return new ApiError(0, NETWORK_ERROR_CODE, undefined);
}

export function createApiClient(baseURL: string = API_BASE_URL): AxiosInstance {
  return axios.create({ baseURL, timeout: REQUEST_TIMEOUT_MS });
}

export const apiClient = createApiClient();

export type LivenessResponse = components['schemas']['LivenessResponse'];
export type ReadinessResponse = components['schemas']['ReadinessResponse'];
