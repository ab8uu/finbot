// The HTTP client every feature uses. It attaches the in-memory access token
// and, when the server says that token has expired, renews the session once
// and replays the request, so features never handle token expiry themselves.
import type { InternalAxiosRequestConfig } from 'axios';

import { refreshSession } from '../session/sessionApi';
import { sessionStore } from '../session/sessionStore';
import type { components } from './apiTypes';
import { createHttpClient, hasProblemCode } from './http';

export { ApiError, toApiError, type FieldProblem } from './http';

const INVALID_TOKEN_CODE = 'auth.invalid_token';

interface ReplayableConfig extends InternalAxiosRequestConfig {
  replayedAfterRefresh?: boolean;
}

export const apiClient = createHttpClient();

apiClient.interceptors.request.use((config) => {
  const { accessToken } = sessionStore.getSnapshot();
  if (accessToken !== null) {
    config.headers.set('Authorization', `Bearer ${accessToken}`);
  }
  return config;
});

apiClient.interceptors.response.use(undefined, async (error: unknown) => {
  const config = (error as { config?: ReplayableConfig }).config;
  const canRenew =
    hasProblemCode(error, INVALID_TOKEN_CODE) &&
    config !== undefined &&
    config.replayedAfterRefresh !== true &&
    sessionStore.getSnapshot().accessToken !== null;
  if (!canRenew) {
    throw error;
  }
  config.replayedAfterRefresh = true;
  if (!(await refreshSession())) {
    throw error;
  }
  return apiClient.request(config);
});

export type LivenessResponse = components['schemas']['LivenessResponse'];
export type ReadinessResponse = components['schemas']['ReadinessResponse'];
