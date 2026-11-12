// A round back arrow that opens into "Back" on hover, as many modern apps do.
// It returns to the previous page in this tab; opened from a bookmark or a
// link (no earlier page), it goes to ``fallback`` instead.
import { ArrowLeft } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

export function BackButton({
  fallback = '/',
  className = '',
}: {
  fallback?: string;
  className?: string;
}) {
  const navigate = useNavigate();
  const hasHistory =
    typeof window !== 'undefined' &&
    typeof (window.history.state as { idx?: number } | null)?.idx === 'number' &&
    (window.history.state as { idx: number }).idx > 0;
  return (
    <button
      type="button"
      aria-label="Back"
      onClick={() => {
        if (hasHistory) {
          void navigate(-1);
        } else {
          void navigate(fallback);
        }
      }}
      className={`group border-line bg-solid/80 text-ink hover:border-ink/25 inline-flex h-9 items-center gap-0 overflow-hidden rounded-full border pr-2.5 pl-2.5 text-sm font-medium shadow-[0_1px_2px_rgb(0_0_0/0.05)] backdrop-blur transition-all duration-300 hover:gap-1.5 hover:pr-3.5 hover:shadow-[0_6px_16px_-8px_rgb(22_38_61/0.35)] ${className}`}
    >
      <ArrowLeft
        size={16}
        aria-hidden
        className="transition-transform duration-300 group-hover:-translate-x-0.5"
      />
      <span className="max-w-0 opacity-0 transition-all duration-300 group-hover:max-w-12 group-hover:opacity-100 group-focus-visible:max-w-12 group-focus-visible:opacity-100">
        Back
      </span>
    </button>
  );
}
