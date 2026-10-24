import { useEffect, useRef, useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import type { UnwrappedCardData, UnwrappedData } from '../api/types'
import { canAnimate } from '../motion'
import { cardTitle } from '../presentation'
import { ClockPainter } from '../visuals/clocks'
import { DiscPainter } from '../visuals/disc'
import { Painter } from '../visuals/paint'
import { drawingFor, H, playUnit, W } from '../visuals/shapes'
import type { Drawing } from '../visuals/shapes'

// Each Unwrapped card acts out its own number with its own shape: a disc of dots, a pyramid
// of triangles, a heart of hexagons, two jars, a stack of balls, a spiral of clocks. The
// drawings are decorative and hidden from assistive tech; the legend or jar labels carry the
// numbers. Shapes play once their page has arrived (`play`); reduced motion and test DOMs
// get the final picture straight away.
const num = (value: unknown) => typeof value === 'number' && Number.isFinite(value) ? Math.max(0, value) : null
const pct = (value: number) => `${Math.round(value * 100)}%`
const delay = (ms: number) => ({ '--d': `${Math.round(ms)}ms` }) as CSSProperties
export interface LegendItem { tone: 'a' | 'ink' | 'lit' | 'base' | 'none'; text: string }
type Tone = 'a' | 'ink' | 'lit' | 'base'

function Stage({ children, className }: { children: ReactNode; className: string }) {
  return <svg className={`card-visual ${className}`} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet" aria-hidden="true" focusable="false">{children}</svg>
}

// Dense shapes go on one canvas each (see visuals/paint.ts for how frames stay cheap); C1's
// dots (visuals/disc.ts) and C6's clocks (visuals/clocks.ts) have their own painters for
// their entrances.
function ShapeCanvas({ drawing, motion, play, active }: { drawing: Drawing; motion: boolean; play: boolean; active: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null), painter = useRef<Painter | ClockPainter | DiscPainter | null>(null)
  useEffect(() => {
    const canvas = ref.current
    if (!canvas) return
    const instance = drawing.kind === 'day-clocks' ? new ClockPainter(canvas, drawing, motion)
      : drawing.kind === 'dot-disc' ? new DiscPainter(canvas, drawing, motion)
      : new Painter(canvas, drawing, motion, drawing.beat ? () => canvas.classList.add('is-beating') : undefined)
    painter.current = instance
    return () => { instance.dispose(); painter.current = null }
  }, [drawing, motion])
  useEffect(() => {
    if (!active) painter.current?.settle()
    else if (play) painter.current?.play()
  }, [play, active, drawing, motion])
  return <canvas ref={ref} className={`card-canvas ${drawing.kind}`} aria-hidden="true" />
}

// C4 and C7: two jars filled to the two shares, labelled underneath.
function Jars({ jars }: { jars: { name: string; value: number; tone: Tone }[] }) {
  const jarW = 168, jarH = 300, base = 380, neck = 34, shoulder = 26
  return <Stage className="jars">{jars.map((jar, i) => {
    const x = W / 2 + (i ? 40 : -40 - jarW), inner = jarH - neck - shoulder - 6
    const outline = `M${x + 34} ${base - jarH} h${jarW - 68} v${neck} l${34} ${shoulder} V${base} H${x} V${base - jarH + neck + shoulder} l34 ${-shoulder} Z`
    const level = Math.max(0.004, Math.min(1, jar.value)) * inner
    return <g key={jar.name} className="jar" style={delay(i * 700)}>
      <rect className={`jar-fill tone-${jar.tone}`} x={x + 6} y={base - 6 - level} width={jarW - 12} height={level} />
      <path className="jar-glass" d={outline} />
      <rect className="jar-lid" x={x + 26} y={base - jarH - 18} width={jarW - 52} height="14" />
      <text className="jar-value" x={x + jarW / 2} y={base + 54}>{pct(jar.value)}</text>
      <text className="jar-name" x={x + jarW / 2} y={base + 86}>{jar.name}</text>
    </g>
  })}</Stage>
}

function jarsFor(card: UnwrappedCardData, window: UnwrappedData['window']) {
  const n = card.numbers
  if (card.card_id === 'C4') {
    const period = num(n.negative_share), usual = num(n.window_negative_share)
    if (period === null || usual === null) return null
    return [{ name: 'Usual', value: usual, tone: 'base' as const }, { name: cardTitle(card, window), value: period, tone: 'lit' as const }]
  }
  const first = num(n.first_share), last = num(n.last_share), days = num(n.third_days)
  if (first === null || last === null) return null
  const span = days ? `${days} days` : 'third'
  return [{ name: `First ${span}`, value: first, tone: 'base' as const }, { name: `Last ${span}`, value: last, tone: 'lit' as const }]
}

export function CardVisual({ card, window, legend = [], play = true, active = true }: {
  card: UnwrappedCardData; window: UnwrappedData['window']; legend?: LegendItem[]; play?: boolean; active?: boolean
}) {
  const [motion] = useState(canAnimate)
  const id = card.card_id
  const jars = id === 'C4' || id === 'C7' ? jarsFor(card, window) : null
  const drawing = jars ? null : drawingFor(card)
  const visual = jars ? <Jars jars={jars} /> : drawing ? <ShapeCanvas drawing={drawing} motion={motion} play={play} active={active} /> : null
  const hours = num(card.numbers.playtime_hours)
  const items = id === 'C6' && hours ? [{ tone: 'none', text: `One clock is ${playUnit(hours) === 24 ? 'a day' : 'a week'} of play` } as const] : legend
  if (!visual) return null
  return <figure className={`visual-stage${motion ? ' is-playing' : ''}`}>
    <div className="visual-box">{visual}</div>
    {!!items.length && <figcaption className="visual-legend">{items.map((item) => <span key={item.text} data-tone={item.tone}>{item.text}</span>)}</figcaption>}
  </figure>
}

// C6's backdrop: three large wireframe clocks behind the whole card, cropped by its edges and
// faint enough to sit under the text. Their hands sweep round once when the card arrives.
const BACKDROP = [{ x: 40, y: 880, r: 340 }, { x: 1480, y: 110, r: 230 }, { x: 1380, y: 800, r: 96 }]
function dial(x: number, y: number, r: number) {
  return Array.from({ length: 60 }, (_, k) => {
    const a = k * Math.PI / 30, inner = r * (k % 5 ? 0.9 : 0.8), sin = Math.sin(a), cos = Math.cos(a)
    return `M${(x + sin * inner).toFixed(1)} ${(y - cos * inner).toFixed(1)}L${(x + sin * r * 0.95).toFixed(1)} ${(y - cos * r * 0.95).toFixed(1)}`
  }).join('')
}
const DIALS = BACKDROP.map(({ x, y, r }) => dial(x, y, r))
export function ClockBackdrop({ play }: { play: boolean }) {
  return <svg className={`clock-backdrop${play ? ' is-playing' : ''}`} viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    {BACKDROP.map(({ x, y, r }, i) => <g key={i} style={{ '--o': `${x}px ${y}px`, '--d': `${i * 160}ms` } as CSSProperties}>
      <circle cx={x} cy={y} r={r} />
      <circle cx={x} cy={y} r={r * 0.97} />
      <path d={DIALS[i]} />
      <line className="clock-hour" x1={x} y1={y} x2={x - r * 0.4} y2={y - r * 0.23} />
      <line className="clock-minute" x1={x} y1={y} x2={x + r * 0.37} y2={y - r * 0.64} />
      <circle cx={x} cy={y} r={r * 0.035} />
    </g>)}
  </svg>
}
