// "/status": whether FinBot's services are up, as most products publish.
import { Link } from 'react-router-dom';

import { Aurora } from '../shared/components/Aurora';
import { BackButton } from '../shared/components/BackButton';
import { Logo } from '../shared/components/Logo';
import { SystemStatus } from '../shared/components/SystemStatus';

export function StatusPage() {
  return (
    <div className="relative min-h-dvh">
      <Aurora />
      <main className="relative mx-auto max-w-xl px-6 py-10">
        <div className="flex items-center gap-2.5">
          <BackButton />
          <span aria-hidden className="bg-line h-5 w-px" />
          <Link to="/" aria-label="FinBot home" className="flex items-center">
            <Logo size={28} className="text-lg" />
          </Link>
        </div>
        <h1 className="font-display mt-12 text-3xl font-semibold tracking-[-0.03em]">
          System status
        </h1>
        <div className="card-light bg-solid/90 border-line mt-6 rounded-2xl border p-6">
          <SystemStatus />
        </div>
      </main>
    </div>
  );
}
