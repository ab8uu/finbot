// FinBot's mark: a rounded tile with a stylised ledger line. ``thinking`` makes
// it breathe while an answer is being worked on.
export function FinBotMark({ size = 28, thinking = false }: { size?: number; thinking?: boolean }) {
  return (
    <span
      aria-hidden
      className={`bg-accent inline-flex shrink-0 items-center justify-center rounded-[30%] text-white ${
        thinking ? 'animate-breathe' : ''
      }`}
      style={{ width: size, height: size }}
    >
      <svg viewBox="0 0 24 24" width={size * 0.6} height={size * 0.6} fill="none">
        <path
          d="M5 16.5 9.5 12l3 3L19 8.5"
          stroke="currentColor"
          strokeWidth="2.4"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx="19" cy="8.5" r="1.6" fill="currentColor" />
      </svg>
    </span>
  );
}
