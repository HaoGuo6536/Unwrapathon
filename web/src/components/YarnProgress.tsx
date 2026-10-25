import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { RefObject } from 'react'
import { YARN_BANDS, YARN_BOX, YARN_SHADE, YARN_TAIL } from '../visuals/yarn'

// The ball unwinds as it rolls, laying its strand along the line, but a ball of yarn only
// loses a little size per page: it ends the deck at this fraction of its starting radius.
const SHRINK = 0.32
// Checkpoint dots hang this far below the strand.
const DOT_DROP = 13
// The loose end lands on the line this many radii behind the contact point (YARN_TAIL ends
// at x = -1.5); the laid strand stops a hair short of that, under the tail, so the strand
// reads as one thread coming off the ball rather than a second line running beneath it.
const TAIL_REACH = 1.45
// The line is 2px; the tail is drawn in the ball's own units, so it is set per frame to match.
const LINE = 2

function layout(width: number, count: number) {
  const radius = width < 600 ? 13 : 18, ground = radius * 2 + 6
  const first = 24, last = Math.max(first + 1, width - 24), span = Math.max(1, count - 1)
  const at = (p: number) => first + (last - first) * p / span
  const end = count <= 1 ? first : last
  // The ball's contact point inside its own box, which the box scales around.
  const originX = -YARN_BOX.left * radius, originY = (1 - YARN_BOX.top) * radius
  return { radius, ground, height: ground + DOT_DROP + 18, first, span, at, end, length: end - first, originX, originY }
}

// `axis` is the track's scroll direction: the deck pages sideways ('x'), the Topics rail
// follows a track that pages downwards ('y') and is drawn turned on its side.
export function YarnProgress({ titles, index, track, onJump, axis = 'x' }: {
  titles: string[]; index: number; track: RefObject<HTMLDivElement | null>; onJump: (index: number) => void; axis?: 'x' | 'y'
}) {
  const host = useRef<HTMLDivElement>(null), ball = useRef<SVGSVGElement>(null), spin = useRef<SVGGElement>(null)
  const strand = useRef<HTMLSpanElement>(null), ahead = useRef<HTMLSpanElement>(null), tail = useRef<SVGPathElement>(null)
  const trackWidth = useRef(0)
  const clip = useId()
  const [width, setWidth] = useState(960)
  const shape = useMemo(() => layout(width, titles.length), [width, titles.length])
  // Per frame this only writes transforms, one attribute and one stroke width: no layout
  // reads, no geometry work. The laid strand and the line ahead are scaled bars and the ball
  // a moved box, so the browser composites them; only the small ball repaints for its turn.
  const draw = useCallback((p: number) => {
    const progress = titles.length <= 1 ? 1 : Math.max(0, Math.min(1, p / shape.span))
    const scale = 1 - SHRINK * progress, x = shape.first + shape.length * progress
    // Rolling without slipping: the turn is the distance travelled over the radius, which
    // shrinks linearly with progress, integrated.
    const turn = shape.length / shape.radius * Math.log(1 / scale) / SHRINK * 180 / Math.PI
    if (ball.current) ball.current.style.transform = `translate(${x - shape.originX}px, ${shape.ground - shape.originY}px) scale(${scale.toFixed(3)})`
    spin.current?.setAttribute('transform', `rotate(${(turn % 360).toFixed(1)})`)
    const size = shape.radius * scale, laid = Math.max(0, x - shape.first - TAIL_REACH * size)
    if (strand.current) strand.current.style.transform = `scaleX(${shape.length ? (laid / shape.length).toFixed(4) : 0})`
    // The bare line starts under the ball, so no grey shows between the tail and the ball.
    if (ahead.current) ahead.current.style.transform = `scaleX(${(1 - progress).toFixed(4)})`
    if (tail.current) {
      tail.current.style.strokeWidth = (LINE / size).toFixed(4)
      // At the first point there is no strand behind the ball yet, so the tail would hang off
      // the start of the line: it fades in over the first tail's length of travel.
      tail.current.style.opacity = Math.min(1, (x - shape.first) / (TAIL_REACH * size)).toFixed(3)
    }
  }, [shape, titles.length])
  useEffect(() => {
    const element = host.current
    if (!element || typeof ResizeObserver !== 'function') return
    const observer = new ResizeObserver(() => { if (element.clientWidth) setWidth(element.clientWidth) })
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  useEffect(() => {
    const element = track.current
    if (!element || typeof ResizeObserver !== 'function') return
    const observer = new ResizeObserver(() => { trackWidth.current = axis === 'y' ? element.clientHeight : element.clientWidth })
    observer.observe(element)
    return () => observer.disconnect()
  }, [track, axis])
  useLayoutEffect(() => {
    const element = track.current
    // Without a laid-out track (tests, first paint) the ball sits on the current page.
    const position = () => {
      const pageWidth = trackWidth.current || (axis === 'y' ? element?.clientHeight : element?.clientWidth)
      return element && pageWidth ? (axis === 'y' ? element.scrollTop : element.scrollLeft) / pageWidth : index
    }
    draw(position())
    if (!element) return
    let frame = 0
    const onScroll = () => { if (!frame) frame = requestAnimationFrame(() => { frame = 0; draw(position()) }) }
    element.addEventListener('scroll', onScroll, { passive: true })
    return () => { element.removeEventListener('scroll', onScroll); cancelAnimationFrame(frame) }
  }, [draw, index, track, axis])
  const box = YARN_BOX
  return <div className="yarn" ref={host} style={{ height: shape.height }}>
    {/* The strand, ball and turn are set by draw(), never by React, so a re-render
        mid-scroll cannot snap the ball back to a checkpoint. */}
    <span className="yarn-line yarn-ahead" ref={ahead} style={{ left: shape.first, width: shape.length, top: shape.ground - 1 }} />
    <span className="yarn-line yarn-strand" ref={strand} style={{ left: shape.first, width: shape.length, top: shape.ground - 1 }} />
    <svg className="yarn-ball" ref={ball} width={box.width * shape.radius} height={box.height * shape.radius}
      viewBox={`${box.left} ${box.top} ${box.width} ${box.height}`} style={{ transformOrigin: `${shape.originX}px ${shape.originY}px` }}
      aria-hidden="true" focusable="false">
      <clipPath id={clip}><circle r="1" /></clipPath>
      <path className="yarn-tail" ref={tail} d={YARN_TAIL} />
      <circle className="yarn-body" r="1" />
      <g clipPath={`url(#${clip})`}>
        <g ref={spin}>{YARN_BANDS.map((d, i) => <g key={i}><path className="yarn-cover" d={d} /><path className="yarn-wrap" d={d} /></g>)}</g>
        <path className="yarn-shade" d={YARN_SHADE} />
      </g>
    </svg>
    {titles.map((title, i) => <button key={title + i} type="button" className="yarn-stop" aria-label={title} title={title}
      aria-current={i === index ? 'step' : undefined} data-passed={i < index ? '' : undefined} onClick={() => onJump(i)}
      style={{ left: shape.at(i) - 22, top: shape.ground + DOT_DROP - 18 }} />)}
  </div>
}
