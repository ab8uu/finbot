// The page's backdrop: warm paper with two soft, still pools of colour (after the
// Redo and Optikka references) and a faint dot grid. Nothing moves, so it costs
// nothing to scroll over. Purely decorative, so hidden from assistive technology.
export function Aurora() {
  return (
    <div aria-hidden className="aurora">
      <span className="aurora-field" />
      <span className="aurora-field" />
    </div>
  );
}
