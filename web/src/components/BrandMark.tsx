import { MARK_VIEWBOX, markPath } from '../brand/markShape'

const d = markPath()
// Flat version of the 3D mark; decorative, since it always sits beside the wordmark.
export function BrandMark({ size = 28 }: { size?: number }) {
  return <svg className="brand-mark" viewBox={MARK_VIEWBOX} width={size * 1.19} height={size} aria-hidden="true" focusable="false">
    <path d={d} fill="currentColor" />
  </svg>
}
