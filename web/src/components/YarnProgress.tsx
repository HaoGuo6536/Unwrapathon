import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { RefObject } from 'react'

// The deck's progress bar: a ball of yarn rolls right as the deck scrolls, unwinding a strand
// behind it and shrinking a little as it goes. Every page is a checkpoint. Ahead of the ball
// a checkpoint is a dashed outline; once the ball rolls past, it leaves an afterimage of how
// the ball looked there. The picture depends only on the deck's scroll position, so
// scrolling back rewinds it, and nothing redraws unless that position changes.
const TURNS = 2.6
const SPIRAL = Array.from({ length: 91 }, (_, i) => {
  const t = i / 90, angle = t * TURNS * Math.PI * 2, r = 0.16 + 0.72 * t
  return `${i ? 'L' : 'M'}${(r * Math.cos(angle)).toFixed(3)} ${(r * Math.sin(angle)).toFixed(3)}`
}).join('')

function layout(width: number, count: number) {
  const radius = width < 600 ? 15 : 22, ground = radius * 2 + 8
  const first = radius + 4, last = Math.max(first + 1, width - radius - 6), span = Math.max(1, count - 1)
  const at = (p: number) => first + (last - first) * p / span
  const size = (p: number) => radius * (1 - 0.38 * p / span)
  // Roll without slipping (roughly): the turn grows with the distance travelled.
  const pose = (p: number) => `translate(${at(p).toFixed(1)} ${(ground - size(p)).toFixed(1)}) rotate(${((at(p) - first) / radius * 66).toFixed(1)}) scale(${size(p).toFixed(2)})`
  return { radius, ground, height: ground + 6, last, at, size, pose }
}

export function YarnProgress({ titles, index, track, onJump }: {
  titles: string[]; index: number; track: RefObject<HTMLDivElement | null>; onJump: (index: number) => void
}) {
  const host = useRef<HTMLDivElement>(null)
  const ball = useRef<SVGGElement>(null), strand = useRef<SVGLineElement>(null), ahead = useRef<SVGLineElement>(null)
  const ghosts = useRef<(SVGGElement | null)[]>([])
  const [width, setWidth] = useState(960)
  const shape = useMemo(() => layout(width, titles.length), [width, titles.length])
  const draw = useCallback((p: number) => {
    const x = shape.at(p).toFixed(1)
    ball.current?.setAttribute('transform', shape.pose(p))
    strand.current?.setAttribute('x2', x)
    ahead.current?.setAttribute('x1', x)
    ghosts.current.forEach((ghost, i) => ghost?.setAttribute('data-state', p > i + 0.04 ? 'passed' : p < i - 0.04 ? 'ahead' : 'here'))
  }, [shape])
  useEffect(() => {
    const element = host.current
    if (!element || typeof ResizeObserver !== 'function') return
    const observer = new ResizeObserver(() => { if (element.clientWidth) setWidth(element.clientWidth) })
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  useLayoutEffect(() => {
    const element = track.current
    // Without a laid-out track (tests, first paint) the ball sits on the current page.
    const position = () => element && element.clientWidth ? element.scrollLeft / element.clientWidth : index
    draw(position())
    if (!element) return
    let frame = 0
    const onScroll = () => { if (!frame) frame = requestAnimationFrame(() => { frame = 0; draw(position()) }) }
    element.addEventListener('scroll', onScroll, { passive: true })
    return () => { element.removeEventListener('scroll', onScroll); cancelAnimationFrame(frame) }
  }, [draw, index, track])
  return <div className="yarn" ref={host} style={{ height: shape.height }}>
    {/* The ball, the strand ends and each checkpoint's state are set by draw(), never by
        React, so a re-render mid-scroll cannot snap the ball back to a checkpoint. */}
    <svg className="yarn-svg" width="100%" height={shape.height} aria-hidden="true" focusable="false">
      <line className="yarn-ahead" x2={shape.last} y1={shape.ground} y2={shape.ground} ref={ahead} />
      {titles.map((title, i) => <g key={title + i} className="yarn-ghost" transform={shape.pose(i)}
        ref={(element) => { ghosts.current[i] = element }}><circle r="1" /><path d={SPIRAL} /></g>)}
      <line className="yarn-strand" x1="0" y1={shape.ground} y2={shape.ground} ref={strand} />
      <g className="yarn-ball" ref={ball}><circle r="1" /><path d={SPIRAL} /></g>
    </svg>
    {titles.map((title, i) => <button key={title + i} type="button" className="yarn-stop" aria-label={title} title={title}
      aria-current={i === index ? 'step' : undefined} onClick={() => onJump(i)}
      style={{ left: shape.at(i) - 22, top: shape.ground - shape.size(i) - 22 }} />)}
  </div>
}
