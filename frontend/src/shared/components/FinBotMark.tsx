// FinBot's mark: a gradient tile with a rising ledger line. ``thinking`` makes
// it breathe and its gradient flow while an answer is being worked on.
export function FinBotMark({ size = 28, thinking = false }: { size?: number; thinking?: boolean }) {
  return (
    <span
      aria-hidden
      className={`brand-gradient inline-flex shrink-0 items-center justify-center rounded-[32%] text-white shadow-[0_4px_14px_-4px_rgb(14_159_126/0.6)] ${
        thinking ? 'animate-breathe [animation:var(--animate-breathe),var(--animate-gradient)]' : ''
      }`}
      style={{ width: size, height: size }}
    >
      <svg viewBox="0 0 24 24" width={size * 0.6} height={size * 0.6} fill="none">
        <path
          d="M4.5 16.5 9.5 11.5l3 3L19.5 7.5"
          stroke="currentColor"
          strokeWidth="2.4"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M15 7.5h4.5V12"
          stroke="currentColor"
          strokeWidth="2.4"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </span>
  );
}
