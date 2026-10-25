import { useEffect, useMemo, useRef, useState } from 'react'
import { canAnimate } from '../motion'
import { parkingLayout } from '../visuals/parking-layout'
import { ParkingPainter } from '../visuals/parking'

export function ParkingVisual({ votes, play, active }: { votes: unknown; play: boolean; active: boolean }) {
  const layout = useMemo(() => parkingLayout(votes), [votes])
  const [motion] = useState(canAnimate)
  const canvas = useRef<HTMLCanvasElement>(null), painter = useRef<ParkingPainter | null>(null)
  useEffect(() => {
    if (!canvas.current || !layout) return
    const instance = new ParkingPainter(canvas.current, layout, motion)
    painter.current = instance
    return () => { instance.dispose(); painter.current = null }
  }, [layout, motion])
  useEffect(() => {
    if (!active) painter.current?.settle()
    else if (play) painter.current?.play()
  }, [play, active, layout, motion])
  if (!layout) return null
  return <figure className="visual-stage parking-stage">
    <div className="visual-box"><canvas ref={canvas} className="card-canvas parking-lot" data-car-count={layout.count} aria-hidden="true" /></div>
    <span className="sr-only">{layout.count.toLocaleString('en-US')} {layout.count === 1 ? 'car' : 'cars'}, one for each helpful vote on this review.</span>
    <figcaption className="visual-legend">
      <svg className="parking-legend-car" viewBox="0 0 28 20" aria-hidden="true" focusable="false">
        <path d="M4 9 7 3h13l4 6 2 2v5H2v-5Z" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
        <path d="M5 9h18M13 3v6" fill="none" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="7" cy="16" r="2.5" fill="var(--ground)" stroke="currentColor" strokeWidth="1.8" />
        <circle cx="21" cy="16" r="2.5" fill="var(--ground)" stroke="currentColor" strokeWidth="1.8" />
      </svg>
      <span data-tone="none">people who found this helpful</span>
    </figcaption>
  </figure>
}
