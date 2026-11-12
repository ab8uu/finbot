// The signed-in frame, after the Claude and Gemini web apps: a sidebar with a
// new-chat button and the conversation history, which collapses to an icon
// rail (or a drawer on a phone); the chat in the middle; and the side panel
// any feature can open beside it. Everything is done from the one chat box,
// so there are no tabs per task.
import { useMutation } from '@tanstack/react-query';
import { LogOut, Menu, Moon, PanelLeftClose, Plus, Sun } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { Link, Outlet, useNavigate } from 'react-router-dom';

import { ConversationList } from '../features/tax/chat/ConversationList';
import { Aurora } from '../shared/components/Aurora';
import { FinBotMark } from '../shared/components/FinBotMark';
import { useTheme } from '../shared/hooks/useTheme';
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
  const { account } = useSession();
  const navigate = useNavigate();
  const { theme, toggle } = useTheme();
  const [expanded, setExpanded] = useState(true);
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
          <FinBotMark size={26} />
          <span className="font-display text-lg font-semibold tracking-tight">FinBot</span>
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
      <div className="scroll-thin min-h-0 flex-1 overflow-y-auto pb-3">
        <ConversationList onNavigate={close} />
      </div>
      <div className="border-line flex items-center gap-2 border-t px-3 py-3">
        <Link
          to="/profile"
          onClick={close}
          className="hover:bg-raised flex min-w-0 flex-1 items-center gap-2 rounded-lg p-1.5 transition-colors"
        >
          <span
            aria-hidden
            className="bg-accent-soft text-accent flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold"
          >
            {initials}
          </span>
          <span className="truncate text-sm">{account?.full_name}</span>
        </Link>
        <RailButton label={theme === 'dark' ? 'Light mode' : 'Dark mode'} onClick={toggle}>
          {theme === 'dark' ? <Sun size={17} aria-hidden /> : <Moon size={17} aria-hidden />}
        </RailButton>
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
          className={`glass border-line relative z-10 hidden shrink-0 border-r [background:var(--color-sidebar)] transition-[width] duration-300 lg:block ${
            expanded ? 'w-72' : 'w-14'
          }`}
        >
          {expanded ? (
            sidebar
          ) : (
            <div className="flex flex-col items-center gap-2 py-3">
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
          )}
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
            <FinBotMark size={22} />
            <span className="font-display font-semibold tracking-tight">FinBot</span>
          </header>
          <div className="flex min-h-0 flex-1">
            <div className="scroll-thin min-w-0 flex-1 overflow-y-auto">
              {children ?? <Outlet />}
            </div>
            <SidePanel />
          </div>
        </div>
      </div>
    </SidePanelProvider>
  );
}
