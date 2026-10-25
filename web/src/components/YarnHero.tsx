import { useId } from 'react'
import { YARN_BANDS, YARN_SHADE } from '../visuals/yarn'

// The Build page's hero: the deck's ball of yarn unravelling on its own. Its thread pays out in
// loose loops while the ball turns and shrinks around the point the thread leaves it, then
// winds back in. Pure CSS animation of two transforms and one dash offset (no blur, no script);
// the resting state is the thread fully laid, which is what reduced motion shows. The spin group
// carries an unpainted unit circle so its fill box, and so its rotation centre, is the ball's.
const BALL = { x: 410, y: 200, r: 145 }
// The thread leaves the ball at its lower left and falls away in loops to the bottom left.
const THREAD = 'M307 303C282 340 300 380 268 420C228 470 150 455 160 402C170 352 246 360 250 420'
  + 'C254 488 160 520 150 586C140 650 236 668 240 618C244 572 170 566 130 628C96 680 44 712 -20 724'

export function YarnHero() {
  const clip = useId()
  const { x, y, r } = BALL
  return <div className="yarn-hero" aria-hidden="true">
    <svg viewBox="0 0 600 760" preserveAspectRatio="xMidYMid meet" focusable="false">
      <path className="yarn-hero-thread" d={THREAD} pathLength={1} />
      <g className="yarn-hero-ball">
        <svg x={x - r} y={y - r} width={r * 2} height={r * 2} viewBox="-1 -1 2 2" overflow="visible">
          <clipPath id={clip}><circle r="1" /></clipPath>
          <circle className="yarn-body" r="1" />
          <g clipPath={`url(#${clip})`}>
            <g className="yarn-hero-spin"><circle r="1" fill="none" />{YARN_BANDS.map((d, i) => <g key={i}><path className="yarn-cover" d={d} /><path className="yarn-wrap" d={d} /></g>)}</g>
            <path className="yarn-shade" d={YARN_SHADE} />
          </g>
        </svg>
      </g>
    </svg>
  </div>
}
