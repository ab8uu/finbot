interface LogoProps {
  size?: number;
  withWordmark?: boolean;
  thinking?: boolean;
  className?: string;
}

export const BRAND_NAVY = '#112a4b';
const MONOGRAM_WIDTH = 1584;
const MONOGRAM_HEIGHT = 773;
const MONOGRAM = [
  'M0 0H713A59 58 0 0 1 772 58V242L289 325L656 416A58 58 0 0 1 656 532H337L289 773H0Z',
  'M811 0H1101L1130 271L1293 638L1207 271H1293A291 253 0 0 1 1584 524V715A58 58 0 0 1 1526 773H811Z',
].join('');

export function Monogram({
  height = 24,
  color = 'var(--color-brand)',
}: {
  height?: number;
  color?: string;
}) {
  return (
    <svg
      aria-hidden
      viewBox={`0 0 ${String(MONOGRAM_WIDTH)} ${String(MONOGRAM_HEIGHT)}`}
      height={height}
      width={(height * MONOGRAM_WIDTH) / MONOGRAM_HEIGHT}
      className="shrink-0"
    >
      <path d={MONOGRAM} style={{ fill: color }} />
    </svg>
  );
}

export function LogoMark({ size = 28, thinking = false }: { size?: number; thinking?: boolean }) {
  return (
    <svg
      aria-hidden
      viewBox="0 0 64 64"
      width={size}
      height={size}
      className={`logo-mark shrink-0 ${thinking ? 'animate-breathe' : ''}`}
    >
      <rect width="64" height="64" rx="15" fill={BRAND_NAVY} />
      <svg
        x="10"
        y={32 - (44 * MONOGRAM_HEIGHT) / MONOGRAM_WIDTH / 2}
        width="44"
        height={(44 * MONOGRAM_HEIGHT) / MONOGRAM_WIDTH}
        viewBox={`0 0 ${String(MONOGRAM_WIDTH)} ${String(MONOGRAM_HEIGHT)}`}
      >
        <path d={MONOGRAM} fill="#fff" />
      </svg>
    </svg>
  );
}

export function Logo({
  size = 28,
  withWordmark = false,
  thinking = false,
  className = '',
}: LogoProps) {
  return (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      {thinking ? <LogoMark size={size} thinking /> : <Monogram height={Math.round(size * 0.78)} />}
      {withWordmark && (
        <span className="font-brand text-[1.2em] leading-none font-bold tracking-[-0.04em] text-[var(--color-brand)]">
          finbot
        </span>
      )}
    </span>
  );
}
