// The frame shared by the sign-in, registration and link pages: the form on
// the left, and on wide screens a panel showing what FinBot does - a verified
// answer, as the chat would show it. Split layouts like this are what modern
// product sign-ins use; the panel never carries anything the form needs.
import { BadgeCheck, FileSearch, GitCompareArrows, ShieldCheck } from 'lucide-react';
import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';

import { Aurora } from '../../../shared/components/Aurora';
import { BackButton } from '../../../shared/components/BackButton';
import { Logo, LogoMark } from '../../../shared/components/Logo';

interface AuthPageProps {
  title: string;
  subtitle?: string;
  children: ReactNode;
}

const POINTS = [
  { icon: ShieldCheck, text: 'Every claim checked against the Income Tax Ordinance' },
  { icon: FileSearch, text: 'Certificates, invoices and statements read for you' },
  { icon: GitCompareArrows, text: 'Discrepancies with your bank found and explained' },
] as const;

function ShowcasePanel() {
  return (
    <aside
      aria-hidden
      className="relative hidden overflow-hidden rounded-[1.75rem] bg-[linear-gradient(150deg,#2f5f9e_0%,#1d3f73_45%,#16263d_100%)] p-10 text-white lg:flex lg:flex-col"
    >
      <div className="pointer-events-none absolute -top-24 -right-24 h-80 w-80 rounded-full bg-[#7fb2ff]/35 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-32 -left-16 h-96 w-96 rounded-full bg-[#a9d3fb]/25 blur-3xl" />
      <p className="ui-mono relative text-xs tracking-wider text-white/60 uppercase">
        Tax answers you can trust
      </p>
      <p className="relative mt-3 text-3xl leading-tight">
        <span className="font-display font-semibold tracking-[-0.03em]">Ask anything.</span>{' '}
        <span className="ui-serif text-white/70">Get the law, not a guess.</span>
      </p>

      <div className="relative mt-10 space-y-3">
        <div className="ml-auto max-w-[80%] rounded-2xl rounded-br-md bg-white/10 px-4 py-3 text-sm backdrop-blur">
          Who deducts tax on my salary, and at what rate for 2026?
        </div>
        <div className="flex max-w-[92%] gap-3">
          <LogoMark size={28} />
          <div className="rounded-2xl rounded-tl-md bg-white px-4 py-3 text-sm text-[#0a0a0a] shadow-xl">
            <p>
              Your employer withholds it each month under <strong>section 149</strong>, at the
              average rate on your estimated annual salary for TY2026.
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <span className="border-ok/25 bg-ok-soft text-ok inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold">
                <BadgeCheck size={12} /> Verified answer
              </span>
              <span className="ui-mono text-xs text-[#1d3f73]">ITO 2001 · s.149</span>
            </div>
          </div>
        </div>
      </div>

      <ul className="relative mt-auto space-y-3 pt-10">
        {POINTS.map(({ icon: Icon, text }) => (
          <li key={text} className="flex items-center gap-3 text-sm text-white/80">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/10">
              <Icon size={16} />
            </span>
            {text}
          </li>
        ))}
      </ul>
    </aside>
  );
}

export function AuthPage({ title, subtitle, children }: AuthPageProps) {
  return (
    <div className="relative grid min-h-dvh gap-6 p-4 lg:grid-cols-[1fr_1.05fr] lg:p-5">
      <Aurora />
      <main className="relative flex flex-col px-2 py-4 sm:px-8">
        <div className="flex items-center gap-3 self-start">
          <BackButton />
          <Link to="/" aria-label="FinBot home">
            <Logo size={30} className="text-lg" />
          </Link>
        </div>
        <div className="animate-rise mx-auto my-auto w-full max-w-sm py-12">
          <h1 className="font-display text-3xl font-semibold tracking-[-0.03em]">{title}</h1>
          {subtitle !== undefined && <p className="ui-serif text-muted mt-1 text-lg">{subtitle}</p>}
          <div className="mt-8 space-y-6">{children}</div>
        </div>
        <p className="ui-mono text-faint text-center text-xs">
          Decision support, not legal advice · Synthetic demo data only
        </p>
      </main>
      <ShowcasePanel />
    </div>
  );
}
