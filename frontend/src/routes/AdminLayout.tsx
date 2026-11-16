// The admin dashboard's own frame, apart from the chat: a dark navigation rail
// with the dashboard's sections, a plain light work area built for reading
// numbers and tables, and a header with the section's name, the admin, and a
// way back to FinBot. Only Platform Admins reach it (RequireAdmin).
import {
  Activity,
  BookOpen,
  CircleDollarSign,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  ShieldAlert,
  Users,
  X,
} from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { NavLink, Outlet, useMatches, useNavigate } from 'react-router-dom';

import { LogoMark } from '../shared/components/Logo';
import { logOut } from '../shared/session/sessionApi';
import { useSession } from '../shared/session/useSession';

const SECTIONS: readonly { to: string; label: string; icon: ReactNode }[] = [
  { to: '/admin', label: 'Overview', icon: <LayoutDashboard size={18} aria-hidden /> },
  { to: '/admin/users', label: 'Users', icon: <Users size={18} aria-hidden /> },
  { to: '/admin/escalations', label: 'Escalations', icon: <ShieldAlert size={18} aria-hidden /> },
  { to: '/admin/activity', label: 'Activity log', icon: <Activity size={18} aria-hidden /> },
  { to: '/admin/law', label: 'Law & rules', icon: <BookOpen size={18} aria-hidden /> },
  { to: '/admin/spend', label: 'Model spend', icon: <CircleDollarSign size={18} aria-hidden /> },
];

function Rail({ onNavigate }: { onNavigate: () => void }) {
  const navigate = useNavigate();
  return (
    <div className="flex h-full flex-col bg-[#101b2d] text-white">
      <div className="flex items-center gap-2.5 px-5 py-5">
        <LogoMark size={30} />
        <div className="leading-tight">
          <p className="font-brand text-lg font-bold tracking-[-0.03em]">finbot</p>
          <p className="text-[11px] tracking-wider text-white/55 uppercase">Admin</p>
        </div>
      </div>
      <nav aria-label="Admin sections" className="flex-1 space-y-1 px-3">
        {SECTIONS.map((section) => (
          <NavLink
            key={section.to}
            to={section.to}
            end
            onClick={onNavigate}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-white text-[#101b2d]'
                  : 'text-white/75 hover:bg-white/10 hover:text-white'
              }`
            }
          >
            {section.icon}
            {section.label}
          </NavLink>
        ))}
      </nav>
      <div className="space-y-1 border-t border-white/10 px-3 py-4">
        <NavLink
          to="/"
          className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium text-white/75 transition-colors hover:bg-white/10 hover:text-white"
        >
          <MessageSquare size={18} aria-hidden /> Back to FinBot
        </NavLink>
        <button
          type="button"
          onClick={() => {
            void logOut().then(() => navigate('/login'));
          }}
          className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium text-white/75 transition-colors hover:bg-white/10 hover:text-white"
        >
          <LogOut size={18} aria-hidden /> Sign out
        </button>
      </div>
    </div>
  );
}

export function AdminLayout() {
  const { account } = useSession();
  const [open, setOpen] = useState(false);
  const title = [...useMatches()]
    .reverse()
    .map((match) => (match.handle as { title?: string } | undefined)?.title)
    .find((value) => value !== undefined);
  const initials = (account?.full_name ?? 'A')
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');
  return (
    <div className="flex min-h-dvh bg-[#f4f6f9] text-[#101828]">
      <aside className="sticky top-0 hidden h-dvh w-60 shrink-0 lg:block">
        <Rail onNavigate={() => undefined} />
      </aside>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            aria-label="Close menu"
            onClick={() => {
              setOpen(false);
            }}
            className="absolute inset-0 bg-black/40"
          />
          <div className="relative h-full w-64">
            <Rail
              onNavigate={() => {
                setOpen(false);
              }}
            />
          </div>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex items-center gap-3 border-b border-[#e3e8ef] bg-white/95 px-4 py-3 backdrop-blur sm:px-8">
          <button
            type="button"
            aria-label={open ? 'Close menu' : 'Open menu'}
            onClick={() => {
              setOpen((value) => !value);
            }}
            className="rounded-lg p-1.5 text-[#475467] hover:bg-[#f2f4f7] lg:hidden"
          >
            {open ? <X size={20} aria-hidden /> : <Menu size={20} aria-hidden />}
          </button>
          <div className="min-w-0 flex-1">
            <p className="text-xs font-medium tracking-wider text-[#667085] uppercase">
              Admin dashboard
            </p>
            <h1 className="font-display truncate text-xl font-semibold tracking-tight">
              {title ?? 'Overview'}
            </h1>
          </div>
          <div className="flex items-center gap-2.5">
            <span className="hidden text-right text-sm sm:block">
              <span className="block font-medium">{account?.full_name}</span>
              <span className="block text-xs text-[#667085]">{account?.email}</span>
            </span>
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#101b2d] text-sm font-semibold text-white">
              {initials}
            </span>
          </div>
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
