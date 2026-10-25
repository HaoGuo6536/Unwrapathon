import { useId } from 'react'
import { YARN_BANDS, YARN_BOX, YARN_SHADE, YARN_TAIL } from '../visuals/yarn'

// The Unspooled mark: the deck's ball of yarn at rest, its loose end trailing off to the left.
// Decorative, since it always sits beside the wordmark.
export function BrandMark({ size = 30 }: { size?: number }) {
  const clip = useId(), box = YARN_BOX
  return <svg className="brand-mark" viewBox={`${box.left} ${box.top} ${box.width} ${box.height}`}
    width={size * box.width / box.height} height={size} aria-hidden="true" focusable="false">
    <clipPath id={clip}><circle r="1" /></clipPath>
    <path className="yarn-tail" d={YARN_TAIL} />
    <circle className="yarn-body" r="1" />
    <g clipPath={`url(#${clip})`}>
      {YARN_BANDS.map((d, i) => <g key={i}><path className="yarn-cover" d={d} /><path className="yarn-wrap" d={d} /></g>)}
      <path className="yarn-shade" d={YARN_SHADE} />
    </g>
  </svg>
}
