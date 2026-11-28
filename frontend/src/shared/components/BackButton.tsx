// The back button: a round, frosted button with a plain arrow, the same size
// (36 px) everywhere, so it lines up with the logo or title beside it. With a
// ``label`` it becomes a pill that says where it goes ("Back to overview").
// It returns to the previous page in this tab, or to ``fallback`` when there
// is none (opened from a bookmark or a link) or when ``to`` fixes the target.
import { ArrowLeft } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

export function BackButton({
  fallback = '/',
  to,
  label,
  className = '',
}: {
  fallback?: string;
  /** Always go here, rather than back through the tab's history. */
  to?: string;
  /** Visible text; without it the button is a round icon named "Back". */
  label?: string;
  className?: string;
}) {
  const navigate = useNavigate();
  const index = (window.history.state as { idx?: number } | null)?.idx;
  const hasHistory = typeof index === 'number' && index > 0;
  return (
    <button
      type="button"
      aria-label={label ?? 'Back'}
      title={label ?? 'Back'}
      onClick={() => {
        if (to !== undefined) void navigate(to);
        else if (hasHistory) void navigate(-1);
        else void navigate(fallback);
      }}
      className={`group border-line text-ink/80 hover:text-ink inline-flex h-9 shrink-0 items-center justify-center gap-1.5 rounded-full border bg-white/70 shadow-[0_1px_2px_rgb(16_24_40/0.06)] backdrop-blur transition-all duration-200 outline-none hover:bg-white hover:shadow-[0_2px_8px_rgb(16_24_40/0.10)] focus-visible:ring-4 focus-visible:ring-[#2f7de1]/20 active:scale-95 ${
        label === undefined ? 'w-9' : 'pr-3.5 pl-2.5 text-sm font-medium'
      } ${className}`}
    >
      <ArrowLeft
        size={18}
        strokeWidth={2}
        aria-hidden
        className="transition-transform duration-200 ease-out group-hover:-translate-x-0.5"
      />
      {label !== undefined && <span>{label}</span>}
    </button>
  );
}
