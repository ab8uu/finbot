// The signed-in frame, after the Claude and Gemini web apps: a sidebar with a
// new-chat button and the conversation history, which collapses to an icon
// rail (or a drawer on a phone); the chat in the middle; and the side panel
// any feature can open beside it. Everything is done from the one chat box,
// so there are no tabs per task.
import { useMutation } from '@tanstack/react-query';
import {
  BookCheck,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  PanelLeftClose,
  Plus,
  Sun,
} from 'lucide-react';
import { useEffect, useState, type ReactNode } from 'react';
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom';

import { ConversationList } from '../features/tax/chat/ConversationList';
import { Aurora } from '../shared/components/Aurora';
import { BackButton } from '../shared/components/BackButton';
import { Logo } from '../shared/components/Logo';
import { DARK_MODE_ENABLED, useTheme } from '../shared/hooks/useTheme';
import { SidePanel, SidePanelProvider } from '../shared/panel/SidePanel';
import { logOut } from '../shared/session/sessionApi';
import { useSession } from '../shared/session/useSession';

function RailButton({
  label,
  onClick,
  children,
}: {
  label: string;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={onClick}
      className="text-muted hover:bg-raised hover:text-ink rounded-lg p-2 transition-colors"
    >
      {children}
    </button>
  );
}

export function ChatShell({ children }: { children?: ReactNode }) {
  // Pages other than a chat get a back arrow; the chat has its history in the sidebar.
  const { pathname } = useLocation();
  const inChat = children !== undefined || pathname.startsWith('/c/');
  const { account } = useSession();
  const navigate = useNavigate();
  const { theme, toggle } = useTheme();
  const [expanded, setExpanded] = useState(true);

  // Ctrl/Cmd+B collapses or expands the sidebar, as in many editors and chat apps.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'b') {
        event.preventDefault();
        setExpanded((value) => !value);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('keydown', onKey);
    };
  }, []);
  const [drawer, setDrawer] = useState(false);
  const signOut = useMutation({
    mutationFn: logOut,
    onSettled: () => {
      void navigate('/login', { replace: true });
    },
  });
  const close = () => {
    setDrawer(false);
  };
  const initials = (account?.full_name ?? '?')
    .split(' ')
    .map((part) => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const sidebar = (
    <div className="flex h-full w-72 flex-col">
      <div className="flex items-center gap-2 px-3 pt-3 pb-2">
        <Link to="/" onClick={close} className="flex items-center gap-2 px-1">
          <Logo size={28} className="text-lg" />
        </Link>
        <span className="flex-1" />
        <span className="hidden lg:inline">
          <RailButton
            label="Collapse sidebar"
            onClick={() => {
              setExpanded(false);
            }}
          >
            <PanelLeftClose size={18} aria-hidden />
          </RailButton>
        </span>
      </div>
      <div className="px-3 pb-3">
        <Link
          to="/"
          onClick={close}
          className="group glass border-line hover:shadow-float flex items-center gap-2 rounded-xl border px-3 py-2 text-sm font-medium transition-all hover:-translate-y-px"
        >
          <span className="brand-gradient flex h-5 w-5 items-center justify-center rounded-md text-white transition-transform group-hover:rotate-90">
            <Plus size={13} aria-hidden />
          </span>
          New chat
        </Link>
      </div>
      <p className="ui-mono text-faint px-4 pb-1.5 text-[11px] tracking-wider uppercase">Chats</p>
      <div className="scroll-thin min-h-0 flex-1 overflow-y-auto pb-3">
        <ConversationList onNavigate={close} />
      </div>
      <div className="space-y-2 px-3 pb-3">
        {account?.role === 'PLATFORM_ADMIN' && (
          <Link
            to="/admin"
            onClick={close}
            className="group bg-solid/80 border-line hover:shadow-float flex items-center gap-2 rounded-xl border px-3 py-2 text-sm font-medium transition-all hover:-translate-y-px"
          >
            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[#16263d] text-white">
              <LayoutDashboard size={13} aria-hidden />
            </span>
            Admin dashboard
          </Link>
        )}
        <div className="sidebar-card border-line rounded-xl border p-3">
          <p className="flex items-center gap-2">
            <span className="ui-tag">
              <BookCheck size={12} aria-hidden />
              Law up to date
            </span>
          </p>
          <p className="ui-mono text-muted mt-2 text-[11px] leading-relaxed">
            Income Tax Ordinance 2001
            <br />
            TY2023 – TY2027 · checked every answer
          </p>
        </div>
      </div>
      <div className="border-line relative flex items-center gap-2 border-t px-3 py-3">
        <Link
          to="/profile"
          onClick={close}
          className="hover:bg-raised flex min-w-0 flex-1 items-center gap-2 rounded-lg p-1.5 transition-colors"
        >
          <span
            aria-hidden
            className="brand-gradient avatar-ring flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold text-white"
          >
            {initials}
          </span>
          <span className="truncate text-sm">{account?.full_name}</span>
        </Link>
        {DARK_MODE_ENABLED && (
          <RailButton label={theme === 'dark' ? 'Light mode' : 'Dark mode'} onClick={toggle}>
            {theme === 'dark' ? <Sun size={17} aria-hidden /> : <Moon size={17} aria-hidden />}
          </RailButton>
        )}
        <button
          type="button"
          title="Sign out"
          disabled={signOut.isPending}
          onClick={() => {
            signOut.mutate();
          }}
          className="text-muted hover:bg-raised hover:text-ink flex items-center gap-1 rounded-lg p-2 text-sm transition-colors"
        >
          <LogOut size={17} aria-hidden />
          <span className="sr-only">Sign out</span>
        </button>
      </div>
    </div>
  );

  return (
    <SidePanelProvider>
      <div className="bg-paper text-ink relative flex h-dvh overflow-hidden">
        <Aurora />
        {/* Desktop: the full sidebar, or a rail of icons when collapsed. */}
        <aside
          className={`sidebar-panel border-line relative z-10 hidden shrink-0 overflow-hidden border-r transition-[width] duration-300 ease-[cubic-bezier(0.2,0.8,0.2,1)] lg:block ${
            expanded ? 'w-72' : 'w-14'
          }`}
        >
          {/* Both stay mounted and cross-fade while the width glides. */}
          <div
            ref={(element) => {
              if (element !== null) {
                element.inert = !expanded;
              }
            }}
            className={`absolute inset-y-0 left-0 transition-all duration-300 ease-[cubic-bezier(0.2,0.8,0.2,1)] ${
              expanded
                ? 'translate-x-0 opacity-100'
                : 'pointer-events-none -translate-x-4 opacity-0'
            }`}
          >
            {sidebar}
          </div>
          <div
            ref={(element) => {
              if (element !== null) {
                element.inert = expanded;
              }
            }}
            className={`absolute inset-y-0 left-0 flex w-14 flex-col items-center gap-2 py-3 transition-all duration-300 ${
              expanded ? 'pointer-events-none opacity-0' : 'opacity-100 delay-100'
            }`}
          >
            <RailButton
              label="Expand sidebar"
              onClick={() => {
                setExpanded(true);
              }}
            >
              <Menu size={18} aria-hidden />
            </RailButton>
            <RailButton
              label="New chat"
              onClick={() => {
                void navigate('/');
              }}
            >
              <Plus size={18} aria-hidden />
            </RailButton>
          </div>
        </aside>
        {/* Phone: a drawer over the page. */}
        {drawer && (
          <div className="fixed inset-0 z-50 lg:hidden">
            <button
              type="button"
              aria-label="Close menu"
              onClick={close}
              className="animate-fade absolute inset-0 bg-black/30"
            />
            <aside className="glass bg-solid animate-slide-in relative h-full w-72 shadow-xl">
              {sidebar}
            </aside>
          </div>
        )}
        <div className="relative z-10 flex min-w-0 flex-1 flex-col">
          <header className="flex items-center gap-2 px-3 py-2 lg:hidden">
            <RailButton
              label="Open menu"
              onClick={() => {
                setDrawer(true);
              }}
            >
              <Menu size={20} aria-hidden />
            </RailButton>
            <Logo size={24} />
          </header>
          <div className="flex min-h-0 flex-1">
            <div className="scroll-thin min-w-0 flex-1 overflow-y-auto">
              {!inChat && (
                <div className="px-4 pt-4 sm:px-8">
                  <BackButton />
                </div>
              )}
              {children ?? <Outlet />}
            </div>
            <SidePanel />
          </div>
        </div>
      </div>
    </SidePanelProvider>
  );
}
