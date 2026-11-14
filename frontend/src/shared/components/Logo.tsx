// FinBot's logo, after the project's own mark: a document guarded by a shield
// with a tick (records read and verified) beside bars rising to an arrow
// (finances that add up), on a navy tile so it holds up at favicon size. The
// wordmark is a lowercase "finbot". ``thinking`` makes the mark breathe while
// FinBot works. public/favicon.svg is the same mark.
interface LogoProps {
  size?: number;
  withWordmark?: boolean;
  thinking?: boolean;
  className?: string;
}

const ACCENT = '#7fb2ff';

export function LogoMark({ size = 28, thinking = false }: { size?: number; thinking?: boolean }) {
  return (
    <svg
      aria-hidden
      viewBox="0 0 32 32"
      width={size}
      height={size}
      className={`logo-mark shrink-0 ${thinking ? 'animate-breathe' : ''}`}
    >
      <defs>
        <linearGradient id="finbot-tile" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#24497f" />
          <stop offset="1" stopColor="#0f1d33" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="8" fill="url(#finbot-tile)" />
      {/* The document, its corner folded. */}
      <path
        d="M7 6h8.5l4.5 4.5V25a1.5 1.5 0 0 1-1.5 1.5H7A1.5 1.5 0 0 1 5.5 25V7.5A1.5 1.5 0 0 1 7 6Z"
        fill="#fff"
      />
      <path d="M15.5 6v4.5H20" fill="#c7d5ea" />
      <path d="M8.3 10h4.6M8.3 12.6h3" stroke="#9fb3d1" strokeWidth="1.3" strokeLinecap="round" />
      {/* The shield and its tick: verified. */}
      <path
        d="M12.75 14.6 16.4 16v2.7c0 2.4-1.5 4-3.65 4.8-2.15-.8-3.65-2.4-3.65-4.8V16Z"
        fill="#16263d"
      />
      <path
        d="m11.2 18.9 1.1 1.1 2.2-2.3"
        fill="none"
        stroke="#fff"
        strokeWidth="1.3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* Bars rising to an arrow: growth. */}
      <rect x="21.5" y="20" width="2.6" height="6.5" rx="1" fill={ACCENT} />
      <rect x="25.2" y="16" width="2.6" height="10.5" rx="1" fill={ACCENT} />
      <path
        d="m21.3 15.2 6-5.6M24.2 9.3h3.3v3.3"
        fill="none"
        stroke={ACCENT}
        strokeWidth="1.7"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function Logo({
  size = 28,
  withWordmark = true,
  thinking = false,
  className = '',
}: LogoProps) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <LogoMark size={size} thinking={thinking} />
      {withWordmark && (
        <span className="font-brand text-[1.2em] leading-none font-bold tracking-[-0.04em] text-[#16263d]">
          finbot
        </span>
      )}
    </span>
  );
}
