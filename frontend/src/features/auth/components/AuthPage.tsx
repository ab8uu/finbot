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
      className="border-line/70 relative hidden overflow-hidden rounded-[1.75rem] border bg-solid/60 p-10 shadow-[0_24px_60px_-30px_rgb(22_38_61/0.35)] backdrop-blur-xl lg:flex lg:flex-col"
    >
      <div className="pointer-events-none absolute -top-24 -right-24 h-80 w-80 rounded-full bg-[rgb(255_186_130/0.45)] blur-3xl dark:bg-[rgb(70_112_175/0.35)]" />
      <div className="pointer-events-none absolute -bottom-32 -left-16 h-96 w-96 rounded-full bg-[rgb(140_182_240/0.4)] blur-3xl dark:bg-[rgb(60_90_150/0.3)]" />
      <p className="ui-mono text-muted relative text-xs tracking-wider uppercase">
        Tax answers you can trust
      </p>
      <p className="relative mt-3 text-3xl leading-tight">
        <span className="font-display font-semibold tracking-[-0.03em]">Ask anything.</span>{' '}
        <span className="ui-serif text-muted">Get the law, not a guess.</span>
      </p>

      <div className="relative mt-10 space-y-3">
        <div className="ml-auto max-w-[80%] rounded-2xl rounded-br-md bg-accent-soft px-4 py-3 text-sm">
          Who deducts tax on my salary, and at what rate for 2026?
        </div>
        <div className="flex max-w-[92%] gap-3">
          <LogoMark size={28} />
          <div className="border-line rounded-2xl rounded-tl-md border bg-solid px-4 py-3 text-sm shadow-[0_10px_30px_-18px_rgb(22_38_61/0.4)]">
            <p>
              Your employer withholds it each month under <strong>section 149</strong>, at the
              average rate on your estimated annual salary for TY2026.
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <span className="border-ok/25 bg-ok-soft text-ok inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold">
                <BadgeCheck size={12} /> Verified answer
              </span>
              <span className="ui-mono text-link text-xs">ITO 2001 · s.149</span>
            </div>
          </div>
        </div>
      </div>

      <ul className="relative mt-auto space-y-3 pt-10">
        {POINTS.map(({ icon: Icon, text }) => (
          <li key={text} className="text-ink/80 flex items-center gap-3 text-sm">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0a0a0a] text-white">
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
        <div className="flex items-center gap-2.5 self-start">
          <BackButton />
          <span aria-hidden className="bg-line h-5 w-px" />
          <Link to="/" aria-label="FinBot home" className="flex items-center">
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
