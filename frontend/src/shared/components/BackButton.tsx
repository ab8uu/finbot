// The back button: a plain arrow in a quiet 32 px square (its background shows only on
// hover), the same height as the logo beside it so the two share a centre line.
// With a ``label`` it becomes a small outlined pill that says where it goes.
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
      className={`group text-ink/70 hover:text-ink inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg transition-colors duration-200 outline-none hover:bg-black/[0.05] focus-visible:ring-4 focus-visible:ring-[#2f7de1]/20 active:bg-black/[0.08] ${
        label === undefined
          ? 'size-8'
          : 'border-line h-8 border bg-white/70 pr-3 pl-2 text-sm font-medium backdrop-blur hover:bg-white'
      } ${className}`}
    >
      <ArrowLeft
        size={label === undefined ? 20 : 16}
        strokeWidth={2}
        aria-hidden
        className="transition-transform duration-200 ease-out group-hover:-translate-x-0.5"
      />
      {label !== undefined && <span>{label}</span>}
    </button>
  );
}
