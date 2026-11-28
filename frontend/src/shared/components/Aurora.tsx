// The living background: soft colour fields drifting behind a dot grid, a slow
// sheen sweeping across them and small lights rising like bubbles. Purely
// decorative, so hidden from assistive technology; it holds still for anyone
// who asks for reduced motion.
const PARTICLES = [
  { left: '8%', size: 5, duration: 19, delay: 0, colour: 'var(--color-glow-1)' },
  { left: '19%', size: 3, duration: 26, delay: 6, colour: 'var(--color-glow-2)' },
  { left: '31%', size: 6, duration: 22, delay: 11, colour: 'var(--color-glow-3)' },
  { left: '44%', size: 4, duration: 30, delay: 3, colour: 'var(--color-glow-2)' },
  { left: '57%', size: 5, duration: 24, delay: 14, colour: 'var(--color-glow-4)' },
  { left: '68%', size: 3, duration: 28, delay: 8, colour: 'var(--color-glow-1)' },
  { left: '79%', size: 6, duration: 21, delay: 17, colour: 'var(--color-glow-5)' },
  { left: '90%', size: 4, duration: 27, delay: 4, colour: 'var(--color-glow-3)' },
] as const;

export function Aurora() {
  return (
    <div aria-hidden className="aurora">
      <span className="aurora-field" />
      <span className="aurora-field" />
      <span className="aurora-field" />
      <span className="aurora-field" />
      <span className="aurora-field" />
      <span className="aurora-sheen" />
      {PARTICLES.map((particle) => (
        <span
          key={particle.left}
          className="aurora-particle"
          style={{
            left: particle.left,
            width: particle.size,
            height: particle.size,
            background: particle.colour,
            boxShadow: `0 0 12px 2px ${particle.colour}`,
            animationDuration: `${String(particle.duration)}s`,
            animationDelay: `${String(particle.delay)}s`,
          }}
        />
      ))}
    </div>
  );
}
