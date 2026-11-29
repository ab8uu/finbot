// FinBot's landing page, written for anyone who pays tax in Pakistan - not
// only people who know the jargon. It says who FinBot is for, what it does and
// why it can be trusted. Look after the 2026 references: numbered sections
// (Redo), a row of plain facts and a "New" pill (Polyq), large step numbers
// (BusyBox). Figures in the preview are the demo's synthetic data (SRS NFR-04).
import {
  ArrowRight,
  BadgeCheck,
  Briefcase,
  Calculator,
  ChevronDown,
  EyeOff,
  FileSearch,
  GitCompareArrows,
  Laptop,
  Lock,
  MessageCircleQuestion,
  ShieldCheck,
  UserCheck,
  Wallet,
} from 'lucide-react';
import { useEffect, useState, type ReactNode, type CSSProperties } from 'react';
import { Link } from 'react-router-dom';

import { Aurora } from '../shared/components/Aurora';
import { Logo, LogoMark } from '../shared/components/Logo';

const NAV = [
  { href: '#who', label: 'Who it’s for' },
  { href: '#features', label: 'Features' },
  { href: '#how', label: 'How it works' },
  { href: '#faq', label: 'FAQ' },
] as const;

const AUDIENCES = [
  {
    icon: Wallet,
    title: 'Salaried employees',
    body: 'Check that your employer deducted the right tax, and understand what your salary slip and certificate mean.',
    example: '“Was too much tax cut from my salary this year?”',
  },
  {
    icon: Laptop,
    title: 'Freelancers & small businesses',
    body: 'Match your invoices with what reached your bank, and see which payments had tax withheld.',
    example: '“Do I pay tax on payments from foreign clients?”',
  },
  {
    icon: Briefcase,
    title: 'Tax professionals',
    body: 'Answer client questions faster, with the exact section of the law cited and every claim checked.',
    example: '“Which section covers withholding on rent?”',
  },
] as const;

const FEATURES = [
  {
    icon: MessageCircleQuestion,
    title: 'Ask in your own words',
    body: 'Type your question in English, Urdu or Roman Urdu - no tax terms needed. You get a clear answer that shows which law it comes from.',
    tag: 'Urdu too',
  },
  {
    icon: FileSearch,
    title: 'Upload a document, we read it',
    body: 'Salary certificates, tax deduction certificates, invoices and bank statements - photos, scans or PDFs. You confirm anything we are unsure of.',
    tag: 'Photos & PDFs',
  },
  {
    icon: GitCompareArrows,
    title: 'Spot mistakes automatically',
    body: 'FinBot compares your documents with your bank records and points out missing salary, wrong amounts, duplicates and tax that was never deducted.',
    tag: 'Finds mismatches',
  },
  {
    icon: Calculator,
    title: 'Work out your tax',
    body: 'Enter your income and see the tax you owe, calculated with the official rates for that year - with every step of the working shown.',
    tag: 'Shows the working',
  },
] as const;

const STEPS = [
  {
    title: 'Ask or upload',
    body: 'Type a question, or add a certificate, invoice or bank statement.',
  },
  {
    title: 'FinBot checks it',
    body: 'It looks up the law for your tax year, reads your documents and double-checks every claim.',
  },
  {
    title: 'You get a clear answer',
    body: 'Plain-language answers with their sources, and a list of anything that needs your attention.',
  },
] as const;

// Plain facts about the product, never usage numbers (SRS NFR-04).
const FACTS = [
  { figure: 'Rs 0', caption: 'Free to use' },
  { figure: '5', caption: 'Tax years, 2023–27' },
  { figure: '3', caption: 'Languages incl. اردو' },
  { figure: '4', caption: 'Document types read' },
] as const;

const PROMISES = [
  {
    icon: EyeOff,
    title: 'Your ID numbers stay hidden',
    body: 'Your CNIC, NTN and bank account numbers are masked before any AI sees your text.',
  },
  {
    icon: Lock,
    title: 'Everything is encrypted',
    body: 'Each document you upload is locked with its own key.',
  },
  {
    icon: UserCheck,
    title: 'You stay in control',
    body: 'Nothing is read without your permission. Withdraw it and your data is removed.',
  },
  {
    icon: ShieldCheck,
    title: 'Honest when unsure',
    body: 'If an answer cannot be checked against the law, FinBot tells you instead of guessing.',
  },
] as const;

const FAQ = [
  {
    q: 'Do I need to know anything about tax to use FinBot?',
    a: 'No. Ask the way you would ask a friend, in English, Urdu or Roman Urdu. FinBot explains its answers in plain language and shows where in the law they come from.',
  },
  {
    q: 'Is FinBot free?',
    a: 'Yes. Creating an account and asking questions is free.',
  },
  {
    q: 'Does FinBot replace a tax advisor?',
    a: 'No. FinBot helps you understand your situation and spot problems early. For important decisions, check with a qualified tax professional - FinBot will tell you when that is a good idea.',
  },
  {
    q: 'Which tax years does it cover?',
    a: 'FinBot follows the Income Tax Ordinance 2001 as amended by each year’s Finance Act, for the last five tax years: 2023 to 2027.',
  },
  {
    q: 'Is my financial information safe?',
    a: 'Your documents are encrypted, your ID and account numbers are hidden from the AI, and nothing is read without your consent. You can withdraw consent at any time from your profile.',
  },
] as const;

/** The section in view, so the header can mark it; and whether the page has scrolled. */
function useScrollState(ids: readonly string[]): { active: string | null; scrolled: boolean } {
  const [active, setActive] = useState<string | null>(null);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 8);
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    if (typeof IntersectionObserver === 'undefined') {
      return () => {
        window.removeEventListener('scroll', onScroll);
      };
    }
    // A section counts as current while it crosses a band near the top of the window.
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) setActive(entry.target.id);
        }
      },
      { rootMargin: '-30% 0px -60% 0px' },
    );
    const hero = document.getElementById('top');
    if (hero !== null) observer.observe(hero);
    for (const id of ids) {
      const section = document.getElementById(id);
      if (section !== null) observer.observe(section);
    }
    return () => {
      window.removeEventListener('scroll', onScroll);
      observer.disconnect();
    };
  }, [ids]);

  return { active: active === 'top' ? null : active, scrolled };
}

const SECTION_IDS = NAV.map((item) => item.href.slice(1));

function CtaLink({
  to,
  variant = 'solid',
  children,
}: {
  to: string;
  variant?: 'solid' | 'outline';
  children: ReactNode;
}) {
  const look =
    variant === 'solid'
      ? 'bg-ink text-paper hover:shadow-[0_10px_24px_-10px_rgb(0_0_0/0.6)]'
      : 'border-line bg-solid/80 text-ink border hover:border-ink/30';
  return (
    <Link
      to={to}
      className={`group inline-flex items-center gap-2 rounded-xl px-5 py-3 font-medium transition-all hover:-translate-y-0.5 ${look}`}
    >
      {children}
    </Link>
  );
}

/** Each revealed item waits a little longer than the one before it. */
function stagger(index: number): CSSProperties {
  return { '--reveal-delay': `${String(Math.min(index, 6) * 90)}ms` } as CSSProperties;
}

/**
 * Items marked ``data-reveal`` rise and fade in the first time they scroll into
 * view. Only opacity and transform change, so the browser animates them on the
 * GPU; each item is watched until it shows, then let go. Without an observer
 * (old browsers, tests) or with reduced motion, everything simply shows.
 */
function useReveal() {
  useEffect(() => {
    const items = [...document.querySelectorAll<HTMLElement>('[data-reveal]')];
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (typeof IntersectionObserver === 'undefined' || reduce) return;
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          entry.target.classList.add('is-shown');
          observer.unobserve(entry.target);
        }
      },
      { rootMargin: '0px 0px -8% 0px', threshold: 0.12 },
    );
    for (const item of items) {
      item.classList.add('reveal');
      observer.observe(item);
    }
    return () => {
      observer.disconnect();
    };
  }, []);
}

function SectionHeading({
  num,
  eyebrow,
  title,
  rest,
}: {
  num: string;
  eyebrow: string;
  title: string;
  rest: string;
}) {
  return (
    <div data-reveal className="mx-auto max-w-2xl text-center">
      <p className="label-num justify-center">
        <b>{num}</b>
        {eyebrow}
      </p>
      <h2 className="mt-3 text-3xl sm:text-4xl">
        <span className="font-display font-semibold tracking-[-0.04em]">{title}</span>{' '}
        <span className="ui-serif text-muted">{rest}</span>
      </h2>
    </div>
  );
}

function ProductPreview() {
  return (
    <div className="animate-rise border-line bg-solid/90 shadow-float mx-auto mt-16 max-w-4xl rounded-[1.75rem] border p-3 text-left [animation-delay:240ms]">
      <div className="border-line flex items-center gap-1.5 border-b px-3 pb-3">
        <span className="h-2.5 w-2.5 rounded-full bg-[#ff5f57]" />
        <span className="h-2.5 w-2.5 rounded-full bg-[#febc2e]" />
        <span className="h-2.5 w-2.5 rounded-full bg-[#28c840]" />
        <span className="ui-mono text-faint ml-3 text-sm">finbot · chat</span>
      </div>
      <div className="space-y-4 p-4 sm:p-6">
        <div className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-[var(--color-raised)] px-4 py-3">
          I earn Rs 150,000 a month. Did my employer cut the right amount of tax?
        </div>
        <div className="flex gap-3">
          <LogoMark size={30} />
          <div className="min-w-0 flex-1 space-y-3">
            <p className="leading-relaxed">
              Yes - almost. For tax year 2026, tax on Rs 1,800,000 a year comes to{' '}
              <strong>Rs 72,000</strong>. Your certificate shows <strong>Rs 78,000</strong>{' '}
              deducted, so you may be due a <strong>Rs 6,000 refund</strong> when you file.
            </p>
            <div className="grid gap-2 sm:grid-cols-3">
              {[
                ['Tax you owe', 'Rs 72,000'],
                ['Tax deducted', 'Rs 78,000'],
                ['Possible refund', 'Rs 6,000'],
              ].map(([label, value]) => (
                <div key={label} className="border-line bg-solid rounded-xl border px-3 py-2.5">
                  <p className="text-muted text-sm">{label}</p>
                  <p className="font-display text-xl font-semibold">{value}</p>
                </div>
              ))}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="border-ok/25 bg-ok-soft text-ok inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-semibold">
                <BadgeCheck size={12} aria-hidden /> Checked against the law
              </span>
              <span className="text-muted text-sm">
                Source: Income Tax Ordinance 2001, First Schedule
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export function LandingPage() {
  const { active, scrolled } = useScrollState(SECTION_IDS);
  useReveal();

  return (
    <div className="relative min-h-dvh overflow-x-clip">
      <Aurora />
      <header
        // Transparent over the page; once scrolled, a nearly opaque wash keeps the links
        // legible (a blur here was recomputed on every scroll step).
        className={`sticky top-0 z-30 transition-colors duration-300 ${
          scrolled ? 'border-line border-b bg-[rgb(238_244_250/0.985)]' : 'bg-transparent'
        }`}
      >
        <nav
          aria-label="Main"
          className={`flex w-full items-center gap-8 px-6 transition-[padding] duration-300 lg:px-12 ${scrolled ? 'py-3' : 'py-5'}`}
        >
          <Link to="/" aria-label="FinBot home">
            <Logo size={42} className="text-[1.75rem]" />
          </Link>
          <ul className="hidden flex-1 items-center justify-center gap-1 md:flex">
            {NAV.map((item) => {
              const current = active === item.href.slice(1);
              return (
                <li key={item.href}>
                  <a
                    href={item.href}
                    aria-current={current ? 'location' : undefined}
                    className={`relative rounded-lg px-3 py-1.5 text-base font-medium transition-colors ${
                      current ? 'bg-ink/[0.06] text-ink' : 'text-ink/65 hover:text-ink'
                    }`}
                  >
                    {item.label}
                    <span
                      aria-hidden
                      className={`absolute inset-x-3 -bottom-px h-0.5 origin-center rounded-full bg-[var(--color-link)] transition-transform duration-300 ${
                        current ? 'scale-x-100' : 'scale-x-0'
                      }`}
                    />
                  </a>
                </li>
              );
            })}
          </ul>
          <span className="flex-1 md:hidden" />
          <Link to="/login" className="text-ink/80 hover:text-ink text-base font-medium">
            Sign in
          </Link>
          <Link
            to="/register"
            className="rounded-xl bg-[#0a0a0a] px-4 py-2 text-base font-medium text-white transition-transform hover:-translate-y-px"
          >
            Get started
          </Link>
        </nav>
      </header>

      <main className="relative z-10">
        <section id="top" className="mx-auto max-w-6xl px-6 pt-14 pb-10 text-center sm:pt-20">
          <div className="animate-rise flex flex-col items-center gap-4">
            {/* The name, in the headline's own pairing: the display sans, then the serif,
                framed by an orbit with a travelling light and lines that draw outwards. */}
            <div className="hero-frame relative flex items-center justify-center">
              <svg
                aria-hidden
                viewBox="0 0 800 260"
                className="pointer-events-none absolute top-1/2 left-1/2 h-[150%] w-[min(130%,56rem)] -translate-x-1/2 -translate-y-1/2 overflow-visible"
              >
                <defs>
                  <radialGradient id="hero-glow" cx="50%" cy="55%" r="50%">
                    <stop offset="0" stopColor="#7fb2ff" stopOpacity="0.35" />
                    <stop offset="1" stopColor="#7fb2ff" stopOpacity="0" />
                  </radialGradient>
                  <linearGradient id="hero-orbit" x1="0" x2="1">
                    <stop offset="0" stopColor="#1f66c4" stopOpacity="0" />
                    <stop offset="0.5" stopColor="#1f66c4" stopOpacity="0.35" />
                    <stop offset="1" stopColor="#1f66c4" stopOpacity="0" />
                  </linearGradient>
                </defs>
                <ellipse cx="400" cy="140" rx="330" ry="110" fill="url(#hero-glow)" />
                <g className="hero-orbit-spin">
                  {/* An ellipse drawn as a path, so the light can travel along it. */}
                  <path
                    id="hero-orbit-path"
                    d="M40 135a360 92 0 1 0 720 0a360 92 0 1 0 -720 0"
                    fill="none"
                    stroke="url(#hero-orbit)"
                    strokeWidth="1.2"
                  />
                  <circle r="3.5" fill="#1f66c4" className="hero-orbit-dot">
                    <animateMotion dur="12s" repeatCount="indefinite">
                      <mpath href="#hero-orbit-path" />
                    </animateMotion>
                  </circle>
                </g>
                <ellipse
                  cx="400"
                  cy="135"
                  rx="300"
                  ry="70"
                  fill="none"
                  stroke="#112a4b"
                  strokeOpacity="0.1"
                  strokeDasharray="2 7"
                  className="hero-orbit-dash"
                />
              </svg>
              <span aria-hidden className="hero-line hero-line-left" />
              <p
                className="hero-name relative text-7xl leading-none sm:text-[8.5rem]"
                aria-label="FinBot"
              >
                <span className="font-display font-semibold tracking-[-0.055em]">Fin</span>
                <span className="ui-serif tracking-[-0.03em] italic">Bot</span>
              </p>
              <span aria-hidden className="hero-line hero-line-right" />
            </div>
            <p className="hero-tagline mt-3 sm:mt-6">
              <span aria-hidden className="hero-tagline-rule" />
              Your AI tax assistant for Pakistan
              <span aria-hidden className="hero-tagline-rule" />
            </p>
          </div>
          <p className="animate-rise border-line bg-solid mx-auto mt-10 inline-flex items-center gap-2 rounded-md border py-1 pr-3 pl-1 text-sm [animation-delay:60ms] sm:mt-12">
            <span className="tag-new">New</span>
            Covers tax years 2023 to 2027
          </p>
          <h1 className="animate-rise mt-6 [animation-delay:80ms]">
            <span className="font-display block text-5xl leading-[1.02] font-semibold tracking-[-0.05em] sm:text-7xl">
              Understand your taxes,
            </span>
            <span className="ui-serif block text-5xl leading-[1.08] tracking-[-0.02em] sm:text-7xl">
              in plain language.
            </span>
          </h1>
          <p className="animate-rise text-ink/75 mx-auto mt-6 max-w-2xl text-xl [animation-delay:160ms] sm:text-2xl">
            Ask any income tax question in English or Urdu, upload your salary certificate or bank
            statement, and FinBot explains what it means - checked against the official law.
          </p>
          <div className="animate-rise mt-9 flex flex-wrap justify-center gap-3 [animation-delay:200ms]">
            <CtaLink to="/register">
              Get started - it’s free
              <ArrowRight
                size={16}
                aria-hidden
                className="transition-transform group-hover:translate-x-0.5"
              />
            </CtaLink>
            <a
              href="#how"
              className="border-line bg-solid/80 text-ink hover:border-ink/30 inline-flex items-center gap-2 rounded-xl border px-5 py-3 font-medium transition-all hover:-translate-y-0.5"
            >
              See how it works
            </a>
          </div>
          <dl className="animate-rise border-line mx-auto mt-12 grid max-w-3xl grid-cols-2 border-y [animation-delay:220ms] sm:grid-cols-4">
            {FACTS.map(({ figure, caption }, index) => (
              <div
                key={caption}
                className={`border-line px-4 py-5 text-left ${index > 0 ? 'sm:border-l' : ''} ${index % 2 === 1 ? 'border-l' : ''}`}
              >
                <dd className="stat-figure text-4xl">{figure}</dd>
                <dt className="stat-caption mt-2">{caption}</dt>
              </div>
            ))}
          </dl>
          <ProductPreview />
        </section>

        <section id="who" className="mx-auto max-w-6xl scroll-mt-20 px-6 py-20">
          <SectionHeading
            num="01"
            eyebrow="Who it’s for"
            title="Made for everyone"
            rest="who pays tax."
          />
          <ul className="mt-12 grid gap-4 md:grid-cols-3">
            {AUDIENCES.map(({ icon: Icon, title, body, example }, index) => (
              <li
                key={title}
                data-reveal
                style={stagger(index)}
                className="card-light glass border-line flex flex-col rounded-2xl border p-6"
              >
                <span className="bg-accent-soft text-ink flex h-11 w-11 items-center justify-center rounded-xl">
                  <Icon size={20} aria-hidden />
                </span>
                <h3 className="font-display mt-5 text-2xl font-semibold tracking-tight">{title}</h3>
                <p className="text-muted mt-2 flex-1 leading-relaxed">{body}</p>
                <p className="ui-serif border-line mt-5 border-t pt-4 text-xl">{example}</p>
              </li>
            ))}
          </ul>
        </section>

        <section id="features" className="mx-auto max-w-6xl scroll-mt-20 px-6 py-20">
          <SectionHeading
            num="02"
            eyebrow="Features"
            title="Everything in one conversation,"
            rest="no forms to learn."
          />
          <ul className="mt-12 grid gap-4 sm:grid-cols-2">
            {FEATURES.map(({ icon: Icon, title, body, tag }, index) => (
              <li
                key={title}
                data-reveal
                style={stagger(index)}
                className="group card-light glass border-line hover:shadow-float rounded-2xl border p-7 transition-all duration-300 hover:-translate-y-1"
              >
                <div className="flex items-start justify-between">
                  <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#0a0a0a] text-white transition-transform duration-300 group-hover:rotate-[-6deg]">
                    <Icon size={20} aria-hidden />
                  </span>
                  <span className="ui-tag">{tag}</span>
                </div>
                <h3 className="font-display mt-6 text-2xl font-semibold tracking-tight">{title}</h3>
                <p className="text-muted mt-2 leading-relaxed">{body}</p>
              </li>
            ))}
          </ul>
        </section>

        <section id="how" className="mx-auto max-w-6xl scroll-mt-20 px-6 py-20">
          <SectionHeading
            num="03"
            eyebrow="How it works"
            title="Three simple steps."
            rest="No guesswork."
          />
          <ol className="border-line mt-14 grid border-t md:grid-cols-3">
            {STEPS.map((step, index) => (
              <li
                key={step.title}
                data-reveal
                style={stagger(index)}
                className={`border-line relative px-2 pt-8 pb-4 md:px-8 ${index > 0 ? 'md:border-l' : ''}`}
              >
                <span
                  aria-hidden
                  className="absolute -top-px left-2 h-0.5 w-10 bg-[var(--color-accent)] md:left-8"
                />
                <span className="stat-figure text-muted block text-6xl">
                  {String(index + 1).padStart(2, '0')}
                </span>
                <h3 className="font-display mt-6 text-2xl font-semibold tracking-tight">
                  {step.title}
                </h3>
                <p className="text-muted mt-2 leading-relaxed">{step.body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="security" className="mx-auto max-w-6xl scroll-mt-20 px-6 py-20">
          <div
            data-reveal
            className="card-light glass border-line relative overflow-hidden rounded-[1.75rem] border p-8 sm:p-12"
          >
            <p className="label-num relative">
              <b>04</b>
              Privacy & security
            </p>
            <h2 className="relative mt-3 text-3xl sm:text-4xl">
              <span className="font-display font-semibold tracking-[-0.04em]">
                Your finances stay yours.
              </span>{' '}
              <span className="ui-serif text-muted">Always.</span>
            </h2>
            <ul className="relative mt-10 grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
              {PROMISES.map(({ icon: Icon, title, body }, index) => (
                <li key={title} data-reveal style={stagger(index + 2)}>
                  <span className="bg-accent-soft text-ink flex h-10 w-10 items-center justify-center rounded-xl">
                    <Icon size={19} aria-hidden />
                  </span>
                  <h3 className="font-display mt-4 font-semibold">{title}</h3>
                  <p className="text-muted mt-1 text-base leading-relaxed">{body}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section id="faq" className="mx-auto max-w-3xl scroll-mt-20 px-6 py-20">
          <SectionHeading num="05" eyebrow="FAQ" title="Questions," rest="answered." />
          <div className="mt-10 space-y-3">
            {FAQ.map(({ q, a }, index) => (
              <details
                key={q}
                data-reveal
                style={stagger(index)}
                className="group border-line bg-solid/80 rounded-2xl border px-5 py-4 open:shadow-sm"
              >
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-medium [&::-webkit-details-marker]:hidden">
                  {q}
                  <ChevronDown
                    size={18}
                    aria-hidden
                    className="text-muted shrink-0 transition-transform group-open:rotate-180"
                  />
                </summary>
                <p className="text-muted mt-3 leading-relaxed">{a}</p>
              </details>
            ))}
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-6 pt-10 pb-24">
          <div
            data-reveal
            className="card-light glass border-line rounded-[1.75rem] border px-6 py-14 text-center"
          >
            <h2 className="text-3xl sm:text-5xl">
              <span className="font-display block font-semibold tracking-[-0.04em]">
                Your tax questions, answered.
              </span>
              <span className="ui-serif text-muted block">Start in under a minute.</span>
            </h2>
            <div className="mt-8 flex flex-wrap justify-center gap-3">
              <CtaLink to="/register">
                Create your free account
                <ArrowRight
                  size={16}
                  aria-hidden
                  className="transition-transform group-hover:translate-x-0.5"
                />
              </CtaLink>
              <CtaLink to="/login" variant="outline">
                I already have an account
              </CtaLink>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-line bg-solid/60 relative z-10 border-t">
        <div className="mx-auto grid max-w-6xl gap-10 px-6 py-12 sm:grid-cols-[2fr_1fr_1fr]">
          <div className="space-y-3">
            <Logo size={26} />
            <p className="text-muted max-w-sm text-base leading-relaxed">
              Clear, law-checked answers to your income tax questions. FinBot gives guidance, not
              legal or tax advice.
            </p>
          </div>
          <div>
            <p className="text-base font-semibold">Product</p>
            <ul className="text-muted mt-3 space-y-2 text-base">
              {NAV.map((item) => (
                <li key={item.href}>
                  <a href={item.href} className="hover:text-ink">
                    {item.label}
                  </a>
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="text-base font-semibold">Account</p>
            <ul className="text-muted mt-3 space-y-2 text-base">
              <li>
                <Link to="/register" className="hover:text-ink">
                  Create account
                </Link>
              </li>
              <li>
                <Link to="/login" className="hover:text-ink">
                  Sign in
                </Link>
              </li>
              <li>
                <Link to="/forgot-password" className="hover:text-ink">
                  Reset password
                </Link>
              </li>
            </ul>
          </div>
        </div>
        <div className="border-line text-faint mx-auto flex max-w-6xl flex-wrap justify-between gap-2 border-t px-6 py-5 text-sm">
          <p>© 2026 FinBot. All rights reserved.</p>
          <nav aria-label="Legal" className="flex gap-5">
            <Link to="/privacy" className="hover:text-ink">
              Privacy
            </Link>
            <Link to="/terms" className="hover:text-ink">
              Terms
            </Link>
            <Link to="/status" className="hover:text-ink">
              System status
            </Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
