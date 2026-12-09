import { useQuery } from '@tanstack/react-query';

import { fetchReadiness } from '../lib/healthApi';

export const READINESS_QUERY_KEY = ['health', 'readiness'] as const;
const READINESS_REFRESH_MS = 30_000;

export function useReadiness() {
  return useQuery({
    queryKey: READINESS_QUERY_KEY,
    queryFn: fetchReadiness,
    refetchInterval: READINESS_REFRESH_MS,
    retry: false,
  });
}
