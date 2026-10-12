// Shows whether the backend and each store it depends on are reachable.
// Covers all four states the definition of done requires: loading, empty,
// error and success.
import { useReadiness } from '../hooks/useReadiness';

export function SystemStatus() {
  const { data, isPending, isError, error } = useReadiness();

  if (isPending) {
    return <p role="status">Checking FinBot services…</p>;
  }
  if (isError) {
    return (
      <p role="alert" className="text-red-700">
        FinBot API is unreachable ({error.message}).
      </p>
    );
  }
  if (data.dependencies.length === 0) {
    return <p role="status">FinBot API is online. No backing services are configured.</p>;
  }

  const isReady = data.status === 'ready';
  return (
    <section aria-label="Service status" className="space-y-3">
      <p role="status" className={isReady ? 'text-green-700' : 'text-amber-700'}>
        {isReady ? 'All FinBot services are ready.' : 'Some FinBot services are unavailable.'}
      </p>
      <ul className="space-y-1">
        {data.dependencies.map((dependency) => (
          <li key={dependency.name} className="flex gap-3">
            <span className="w-24 font-medium">{dependency.name}</span>
            <span>
              {dependency.status === 'up' ? 'up' : `down (${dependency.detail ?? 'unknown'})`}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
