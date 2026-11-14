// The back arrow: just an arrow, no box. On hover its shaft stretches and the
// head leads it left, as if already moving; on press it springs. It returns
// to the previous page in this tab, or to ``fallback`` when there is none
// (opened from a bookmark or a link).
import { useNavigate } from 'react-router-dom';

export function BackButton({
  fallback = '/',
  className = '',
}: {
  fallback?: string;
  className?: string;
}) {
  const navigate = useNavigate();
  const index = (window.history.state as { idx?: number } | null)?.idx;
  const hasHistory = typeof index === 'number' && index > 0;
  return (
    <button
      type="button"
      aria-label="Back"
      title="Back"
      onClick={() => {
        if (hasHistory) {
          void navigate(-1);
        } else {
          void navigate(fallback);
        }
      }}
      className={`group text-ink/70 hover:text-ink focus-visible:ring-ink/20 relative inline-flex h-10 w-12 items-center justify-center rounded-full bg-transparent transition-colors duration-300 outline-none focus-visible:ring-2 active:scale-90 ${className}`}
    >
      <svg
        aria-hidden
        viewBox="0 0 32 20"
        width="30"
        height="20"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="overflow-visible transition-transform duration-300 ease-out group-hover:-translate-x-1"
      >
        {/* The shaft grows from the right as the head moves left. */}
        <path
          d="M6 10h20"
          className="origin-right scale-x-75 [transform-box:fill-box] transition-transform duration-300 ease-out group-hover:scale-x-110"
        />
        <path d="M12 3 5 10l7 7" />
      </svg>
      <span className="pointer-events-none absolute inset-0 scale-50 rounded-full bg-[#2f7de1]/10 opacity-0 transition-all duration-300 group-hover:scale-100 group-hover:opacity-100" />
    </button>
  );
}
