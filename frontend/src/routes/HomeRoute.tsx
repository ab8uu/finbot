// Landing page: proves the frontend, the API and the stores are wired
// together. Feature pages hang off the layout in router.tsx.
import { SystemStatus } from '../shared/components/SystemStatus';

export function HomeRoute() {
  return (
    <main className="mx-auto max-w-2xl p-8">
      <h1 className="mb-2 text-3xl font-bold">FinBot</h1>
      <p className="mb-6 text-gray-600">
        Tax compliance and financial discrepancy intelligence for Pakistan.
      </p>
      <SystemStatus />
    </main>
  );
}
