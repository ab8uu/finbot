// HTTP primitives shared by every API module: the axios factory and the
// conversion of any failure into an ApiError carrying the backend's stable
// RFC 7807 code. Kept free of session logic so the session module can use it
// without an import cycle.
import axios, { AxiosError, type AxiosInstance } from 'axios';

export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '/api/v1';
export const CORRELATION_ID_HEADER = 'x-correlation-id';
const REQUEST_TIMEOUT_MS = 15_000;
const NETWORK_ERROR_CODE = 'network.unreachable';

/** One refused field and the stable reason code the server gave for it. */
export interface FieldProblem {
  field: string;
  reason: string;
  /** For an unreadable record file: where reading stopped (1-based), when known. */
  row?: number | null;
  column?: number | null;
}

/** RFC 7807 body returned by every backend error (see backend api/errors.py). */
export interface ApiProblem {
  type: string;
  title: string;
  status: number;
  code: string;
  correlation_id?: string;
  errors?: {
    location: string[];
    message: string;
    type: string;
    row?: number | null;
    column?: number | null;
  }[];
}

/** A failed call, carrying the stable error code the UI should branch on. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly correlationId: string | undefined;
  readonly fieldProblems: readonly FieldProblem[];

  constructor(
    status: number,
    code: string,
    correlationId: string | undefined,
    fieldProblems: readonly FieldProblem[] = [],
  ) {
    super(`API request failed: ${code} (${String(status)})`);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.correlationId = correlationId;
    this.fieldProblems = fieldProblems;
  }
}

function isApiProblem(value: unknown): value is ApiProblem {
  return typeof value === 'object' && value !== null && 'code' in value && 'status' in value;
}

function fieldProblemsOf(problem: ApiProblem): FieldProblem[] {
  return (problem.errors ?? []).flatMap(({ location, type, row, column }) => {
    const field = location.at(-1);
    return field === undefined
      ? []
      : [{ field, reason: type, row: row ?? null, column: column ?? null }];
  });
}

/** Convert any axios failure into an ApiError, preferring the server's problem body. */
export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) {
    return error;
  }
  if (error instanceof AxiosError && error.response) {
    const body: unknown = error.response.data;
    const headerId = error.response.headers[CORRELATION_ID_HEADER] as string | undefined;
    if (isApiProblem(body)) {
      return new ApiError(
        body.status,
        body.code,
        body.correlation_id ?? headerId,
        fieldProblemsOf(body),
      );
    }
    return new ApiError(error.response.status, 'http.error', headerId);
  }
  return new ApiError(0, NETWORK_ERROR_CODE, undefined);
}

/** True when the server answered with this problem code. */
export function hasProblemCode(error: unknown, code: string): boolean {
  return (
    error instanceof AxiosError &&
    isApiProblem(error.response?.data) &&
    error.response.data.code === code
  );
}

/**
 * An axios instance for the FinBot API. ``withCredentials`` lets the httpOnly
 * refresh cookie travel even when the API is served from another origin.
 */
export function createHttpClient(baseURL: string = API_BASE_URL): AxiosInstance {
  return axios.create({ baseURL, timeout: REQUEST_TIMEOUT_MS, withCredentials: true });
}
