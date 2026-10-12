// Health endpoints. Readiness answers 503 with a full body when a store is down,
// so a 503 here is a result to display, not an error to throw.
import { apiClient, toApiError, type ReadinessResponse } from './apiClient';

const SERVICE_UNAVAILABLE = 503;

export async function fetchReadiness(): Promise<ReadinessResponse> {
  try {
    const response = await apiClient.get<ReadinessResponse>('/health/ready', {
      validateStatus: (status) => status < 300 || status === SERVICE_UNAVAILABLE,
    });
    return response.data;
  } catch (error: unknown) {
    throw toApiError(error);
  }
}
