export type Segment = { value: number; tone: 'accent' | 'ok' | 'neutral' | 'danger' }

// Decorative bar: the numbers it draws are always stated in the text beside it, so it is
// hidden from assistive tech. Segments keep a 2px surface gap; "danger" is hatched as well
// as red so a pass/fail split never rests on hue alone. Green ("ok") is for VERIFIED only;
// PARTIAL passes are "neutral". A <span>, so it is valid inside <summary>.
export function Meter({ segments, max, tone = 'neutral' }: { segments: Segment[]; max: number; tone?: 'neutral' | 'accent' }) {
  return <span className="meter" data-tone={tone} aria-hidden="true">
    {max > 0 && segments.filter((segment) => segment.value > 0).map((segment, i) =>
      <span key={i} className={`meter-fill meter-${segment.tone}`} style={{ flexBasis: `${Math.min(100, 100 * segment.value / max)}%` }} />)}
  </span>
}
