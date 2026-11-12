// "/": the chat for a signed-in user; for a visitor, what FinBot is and a way in.
import { ArrowRight, Languages, Scale, ShieldCheck } from 'lucide-react';
import { Link } from 'react-router-dom';

import { Aurora } from '../shared/components/Aurora';
import { FinBotMark } from '../shared/components/FinBotMark';
import { SystemStatus } from '../shared/components/SystemStatus';
import { useSession } from '../shared/session/useSession';
import { ChatRoute } from './ChatRoute';
import { ChatShell } from './ChatShell';

const POINTS = [
  { icon: ShieldCheck, text: 'Every answer is checked against the law before you see it.' },
  { icon: Languages, text: 'Ask in English, Urdu or Roman Urdu.' },
  { icon: Scale, text: 'Reads your certificates and reconciles them with your bank records.' },
] as const;

export function HomeRoute() {
  const { account } = useSession();
  if (account !== null) {
    return (
      <ChatShell>
        <ChatRoute />
      </ChatShell>
    );
  }
  return (
    <main className="relative mx-auto max-w-3xl px-6 py-16">
      <Aurora />
      <div className="animate-rise relative space-y-6">
        <FinBotMark size={44} />
        <h1 className="font-display text-6xl font-bold tracking-tight">
          <span className="brand-gradient brand-text">FinBot</span>
        </h1>
        <p className="text-muted max-w-xl text-xl">
          Tax compliance and financial discrepancy intelligence for Pakistan.
        </p>
        <div className="flex flex-wrap gap-3">
          <Link
            to="/register"
            className="brand-gradient inline-flex items-center gap-2 rounded-full px-5 py-2.5 font-medium text-white shadow-[0_6px_20px_-6px_rgb(14_159_126/0.7)] transition-transform hover:scale-105"
          >
            Get started <ArrowRight size={16} aria-hidden />
          </Link>
          <Link
            to="/login"
            className="glass border-line rounded-full border px-5 py-2.5 font-medium transition-transform hover:scale-105"
          >
            I have an account
          </Link>
        </div>
      </div>
      <ul className="relative mt-14 grid gap-4 sm:grid-cols-3">
        {POINTS.map(({ icon: Icon, text }, index) => (
          <li
            key={text}
            style={{ animationDelay: `${String(120 + 80 * index)}ms` }}
            className="animate-rise glass border-line rounded-2xl border p-5"
          >
            <Icon size={20} aria-hidden className="text-accent mb-3" />
            <p className="text-sm">{text}</p>
          </li>
        ))}
      </ul>
      <div className="relative mt-12">
        <SystemStatus />
      </div>
    </main>
  );
}
