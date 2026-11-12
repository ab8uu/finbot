// FinBot's landing page: what it does, how, and why it can be trusted, after the
// "Modern clean SaaS" reference - a sky, a grotesk beside a serif, black
// monospaced buttons and a framed product preview. Every figure shown is the
// demo's synthetic data (SRS NFR-04).
import {
  ArrowRight,
  BookCheck,
  Calculator,
  FileSearch,
  GitCompareArrows,
  Languages,
  Lock,
  MessageCircleQuestion,
  ScanEye,
  ShieldCheck,
  Sparkles,
  UserCheck,
} from 'lucide-react';
import { Link } from 'react-router-dom';

import { Aurora } from '../shared/components/Aurora';
import { Logo } from '../shared/components/Logo';
import { SystemStatus } from '../shared/components/SystemStatus';

const NAV = [
  { href: '#features', label: 'Features' },
  { href: '#how', label: 'How it works' },
  { href: '#security', label: 'Security' },
] as const;

const FEATURES = [
  {
    icon: MessageCircleQuestion,
    title: 'Ask in your own words',
    body: 'English, Urdu or Roman Urdu. Every answer cites the Income Tax Ordinance, and every claim is checked against it before you see it.',
    tag: '3 languages',
  },
  {
    icon: FileSearch,
    title: 'Documents, read for you',
    body: 'Salary and withholding certificates, invoices and bank statements - scanned or PDF. Values are read, checked and flagged for your review.',
    tag: 'OCR + review',
  },
  {
    icon: GitCompareArrows,
    title: 'Reconcile with your bank',
    body: 'Missing salary, wrong amounts, duplicates and tax that was never withheld - found across every source, with the evidence side by side.',
    tag: 'F1 0.91',
  },
  {
    icon: Calculator,
    title: 'Tax, calculated exactly',
    body: 'Figures come from FinBot’s tested rules for each tax year - never from a language model - with every step shown.',
    tag: 'TY2026 · TY2027',
  },
] as const;

const STEPS = [
  {
    title: 'Ask or add',
    body: 'Type a question, or add a certificate, invoice or bank export with +.',
  },
  {
    title: 'FinBot checks',
    body: 'It finds the law in force for your tax year, reads your documents and verifies every claim.',
  },
  {
    title: 'You decide',
    body: 'Clear answers with sources, flagged values to confirm, and findings to resolve or escalate.',
  },
] as const;

const PROMISES = [
  {
    icon: ScanEye,
    title: 'Private by design',
    body: 'CNICs, NTNs and IBANs are masked before any model sees your text.',
  },
  {
    icon: Lock,
    title: 'Encrypted at rest',
    body: 'Every document and record is sealed under its own key.',
  },
  {
    icon: UserCheck,
    title: 'Your consent first',
    body: 'Nothing is read without it; withdraw it and your data goes.',
  },
  {
    icon: ShieldCheck,
    title: 'Verified or escalated',
    body: 'If a claim cannot be checked against the law, FinBot says so.',
  },
] as const;

function PrimaryButton({ to, children }: { to: string; children: string }) {
  return (
    <Link
      to={to}
      className="ui-mono inline-flex items-center gap-2 bg-[#0a0a0a] px-5 py-3 text-sm text-white transition-transform hover:-translate-y-0.5 dark:bg-white dark:text-[#0a0a0a]"
    >
      <span aria-hidden>▪</span>
      {children}
    </Link>
  );
}

function ProductPreview() {
  return (
    <div className="animate-rise border-ink/80 bg-solid/90 shadow-float mx-auto mt-16 max-w-5xl rounded-[1.75rem] border-[1.5px] p-6 backdrop-blur [animation-delay:240ms] sm:p-8">
      <p className="font-display text-2xl font-semibold tracking-tight">Good morning, Areeb</p>
      <p className="ui-serif text-muted text-xl sm:text-2xl">
        Your tax picture for 2026 is ready to review.
      </p>
      <div className="mt-6 grid gap-3 md:grid-cols-3">
        <div className="card-light bg-solid border-line flex gap-3 rounded-xl border p-4">
          <div className="flex flex-1 flex-col justify-between">
            <p className="ui-mono text-muted text-xs">Tax deducted · TY2026</p>
            <p className="font-display mt-8 text-3xl font-semibold">
              466,000 <span className="ui-mono text-faint text-xs">Rs</span>
            </p>
          </div>
          <div className="w-24 rounded-md bg-[var(--color-highlight)]" />
        </div>
        <div className="card-light bg-solid border-line rounded-xl border p-4">
          <div className="flex items-start justify-between">
            <p className="ui-mono text-muted text-xs">Claims verified</p>
            <Sparkles size={18} aria-hidden className="text-ink" />
          </div>
          <p className="font-display mt-8 text-3xl font-semibold">
            95 <span className="ui-mono text-faint text-xs">%</span>
            <span className="ui-mono float-right mt-3 text-xs text-[var(--color-link)]">↑ 7.1</span>
          </p>
        </div>
        <div className="card-light bg-solid border-line flex flex-col justify-between rounded-xl border p-4">
          <span className="ui-tag self-start">Review</span>
          <p className="font-display mt-6 text-lg leading-snug font-medium">
            3 discrepancies between your certificate and bank
          </p>
        </div>
      </div>
      <div className="border-line bg-raised mt-4 flex items-center gap-3 rounded-2xl border px-4 py-3">
        <MessageCircleQuestion size={18} aria-hidden className="text-muted" />
        <span className="text-muted flex-1 text-sm" lang="ur" dir="rtl">
          میری تنخواہ پر ٹیکس کون کاٹتا ہے؟
        </span>
        <span className="ui-mono text-faint hidden text-xs sm:inline">Urdu · TY2026</span>
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0a0a0a] text-white">
          <ArrowRight size={15} aria-hidden />
        </span>
      </div>
    </div>
  );
}

export function LandingPage() {
  return (
    <div className="relative min-h-dvh overflow-x-hidden">
      <Aurora />
      <header className="relative z-10">
        <nav aria-label="Main" className="mx-auto flex max-w-6xl items-center gap-8 px-6 py-5">
          <Link to="/" aria-label="FinBot home">
            <Logo size={30} className="text-xl" />
          </Link>
          <span className="flex-1" />
          <ul className="hidden items-center gap-7 md:flex">
            {NAV.map((item) => (
              <li key={item.href}>
                <a
                  href={item.href}
                  className="text-ink/80 hover:text-ink font-medium transition-colors"
                >
                  {item.label}
                </a>
              </li>
            ))}
          </ul>
          <Link to="/login" className="text-ink/80 hover:text-ink font-medium">
            Sign in
          </Link>
          <Link
            to="/register"
            className="group text-ink inline-flex items-center gap-1 font-medium"
          >
            Get started
            <ArrowRight
              size={16}
              aria-hidden
              className="transition-transform group-hover:translate-x-0.5"
            />
          </Link>
        </nav>
      </header>

      <main className="relative z-10">
        <section className="mx-auto max-w-6xl px-6 pt-16 pb-10 text-center sm:pt-24">
          <p className="animate-rise ui-mono border-line bg-solid/70 mx-auto inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs backdrop-blur">
            <BookCheck size={13} aria-hidden /> Income Tax Ordinance 2001 · TY2026 & TY2027
          </p>
          <h1 className="animate-rise mt-6 [animation-delay:80ms]">
            <span className="ui-serif block text-5xl leading-[1.02] tracking-[-0.02em] sm:text-7xl">
              Tax answers you can trust,
            </span>
            <span className="font-display block text-5xl leading-[1.02] font-semibold tracking-[-0.05em] sm:text-7xl">
              checked against the law
            </span>
          </h1>
          <p className="animate-rise ui-serif text-ink/80 mx-auto mt-6 max-w-2xl text-lg sm:text-xl [animation-delay:160ms]">
            Ask in English, Urdu or Roman Urdu. FinBot reads your certificates, reconciles your bank
            records and cites the law for every claim - with clarity and confidence.
          </p>
          <div className="animate-rise mt-9 flex flex-wrap justify-center gap-4 [animation-delay:200ms]">
            <PrimaryButton to="/register">Start for free</PrimaryButton>
            <PrimaryButton to="/login">Open FinBot</PrimaryButton>
          </div>
          <ProductPreview />
        </section>

        <section aria-label="What FinBot is built on" className="mx-auto max-w-6xl px-6 py-8">
          <ul className="ui-mono text-muted flex flex-wrap items-center justify-center gap-x-10 gap-y-3 text-xs">
            {[
              'FBR · Income Tax Ordinance 2001',
              'Finance Acts 2025 & 2026',
              'English · اردو · Roman Urdu',
              'Every claim verified',
              'Synthetic demo data only',
            ].map((item) => (
              <li key={item} className="flex items-center gap-2">
                <span aria-hidden className="h-1 w-1 rounded-full bg-[var(--color-link)]" />
                {item}
              </li>
            ))}
          </ul>
        </section>

        <section id="features" className="mx-auto max-w-6xl scroll-mt-10 px-6 py-20">
          <p className="ui-mono text-muted text-xs tracking-wider uppercase">Features</p>
          <h2 className="mt-3 max-w-2xl">
            <span className="font-display block text-4xl font-semibold tracking-[-0.04em]">
              Everything you need to file with confidence,
            </span>
            <span className="ui-serif text-muted block text-4xl">in one conversation.</span>
          </h2>
          <ul className="mt-12 grid gap-4 sm:grid-cols-2">
            {FEATURES.map(({ icon: Icon, title, body, tag }) => (
              <li
                key={title}
                className="group card-light glass border-line hover:shadow-float rounded-2xl border p-6 transition-all duration-300 hover:-translate-y-1"
              >
                <div className="flex items-start justify-between">
                  <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#0a0a0a] text-white transition-transform duration-300 group-hover:rotate-[-6deg] dark:bg-white dark:text-[#0a0a0a]">
                    <Icon size={20} aria-hidden />
                  </span>
                  <span className="ui-tag">{tag}</span>
                </div>
                <h3 className="font-display mt-6 text-xl font-semibold tracking-tight">{title}</h3>
                <p className="text-muted mt-2 leading-relaxed">{body}</p>
              </li>
            ))}
          </ul>
        </section>

        <section id="how" className="mx-auto max-w-6xl scroll-mt-10 px-6 py-20">
          <p className="ui-mono text-muted text-xs tracking-wider uppercase">How it works</p>
          <h2 className="font-display mt-3 text-4xl font-semibold tracking-[-0.04em]">
            Three steps. <span className="ui-serif text-muted font-normal">No guesswork.</span>
          </h2>
          <ol className="mt-12 grid gap-6 md:grid-cols-3">
            {STEPS.map((step, index) => (
              <li key={step.title} className="border-ink/80 border-t-[1.5px] pt-5">
                <p className="ui-mono text-sm text-[var(--color-link)]">{`0${String(index + 1)}`}</p>
                <h3 className="font-display mt-3 text-2xl font-semibold tracking-tight">
                  {step.title}
                </h3>
                <p className="text-muted mt-2 leading-relaxed">{step.body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="security" className="mx-auto max-w-6xl scroll-mt-10 px-6 py-20">
          <div className="rounded-[1.75rem] bg-[#0a0a0a] p-8 text-white sm:p-12">
            <p className="ui-mono text-xs tracking-wider text-white/60 uppercase">
              Security & trust
            </p>
            <h2 className="mt-3">
              <span className="font-display block text-4xl font-semibold tracking-[-0.04em]">
                Your finances stay yours.
              </span>
              <span className="ui-serif block text-4xl text-white/70">
                Decision support, never a black box.
              </span>
            </h2>
            <ul className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {PROMISES.map(({ icon: Icon, title, body }) => (
                <li key={title}>
                  <Icon size={22} aria-hidden className="text-[var(--color-highlight)]" />
                  <h3 className="font-display mt-4 font-semibold">{title}</h3>
                  <p className="mt-1 text-sm leading-relaxed text-white/70">{body}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-6 py-20 text-center">
          <Languages size={28} aria-hidden className="text-muted mx-auto" />
          <h2 className="mt-4">
            <span className="ui-serif block text-4xl sm:text-5xl">Ready when you are,</span>
            <span className="font-display block text-4xl font-semibold tracking-[-0.04em] sm:text-5xl">
              in the language you think in.
            </span>
          </h2>
          <div className="mt-8 flex justify-center">
            <PrimaryButton to="/register">Create your free account</PrimaryButton>
          </div>
        </section>
      </main>

      <footer className="border-line relative z-10 border-t">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-6 py-10 sm:flex-row sm:items-start">
          <div className="flex-1 space-y-3">
            <Logo size={26} />
            <p className="text-muted max-w-sm text-sm">
              FinBot gives decision support, not legal or tax advice. Check important decisions with
              a qualified tax professional.
            </p>
          </div>
          <div className="text-muted space-y-2 text-sm">
            <p className="ui-mono text-faint text-xs uppercase">Status</p>
            <SystemStatus />
          </div>
        </div>
        <p className="ui-mono text-faint border-line border-t py-4 text-center text-xs">
          FAST-NUCES · FYP P-26-S-01 · © 2026 FinBot
        </p>
      </footer>
    </div>
  );
}
