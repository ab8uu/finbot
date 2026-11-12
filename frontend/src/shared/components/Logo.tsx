// FinBot's logo: a speech bubble (a chatbot) holding a rising ledger line that
// ends in an arrow (finance that adds up), beside the wordmark. ``thinking``
// makes the mark breathe while FinBot works. The same mark is the favicon.
interface LogoProps {
  size?: number;
  withWordmark?: boolean;
  thinking?: boolean;
  className?: string;
}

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
        <linearGradient id="finbot-mark" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="var(--logo-from, #10b981)" />
          <stop offset="0.55" stopColor="var(--logo-via, #06b6d4)" />
          <stop offset="1" stopColor="var(--logo-to, #8b5cf6)" />
        </linearGradient>
      </defs>
      {/* The bubble, its tail at the lower left. */}
      <path
        d="M9 3h14a6 6 0 0 1 6 6v10a6 6 0 0 1-6 6H13.5l-5.6 4.2c-.7.5-1.6 0-1.6-.8V24.6A6 6 0 0 1 3 19V9a6 6 0 0 1 6-6Z"
        fill="url(#finbot-mark)"
      />
      {/* The ledger line rising to an arrow. */}
      <path
        d="M8.5 18.5 13 14l3 3 6.5-6.5"
        fill="none"
        stroke="#fff"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M18.5 10.5h4v4"
        fill="none"
        stroke="#fff"
        strokeWidth="2.4"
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
        <span className="font-brand text-ink text-[1.15em] leading-none font-semibold tracking-[-0.03em]">
          Fin<span className="text-accent">Bot</span>
        </span>
      )}
    </span>
  );
}
