import { useEffect, useRef, useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import type { UnwrappedCardData, UnwrappedData } from '../api/types'
import { canAnimate } from '../motion'
import { cardTitle, shareLabels } from '../presentation'
import { CalendarVisual } from './CalendarVisual'
import { ParkingVisual } from './ParkingVisual'
import { DiscPainter } from '../visuals/disc'
import { Painter } from '../visuals/paint'
import { drawingFor, H, W } from '../visuals/shapes'
import type { Drawing } from '../visuals/shapes'

// Each Unwrapped card acts out its own number with its own shape: a disc of dots, a pyramid
// of triangles, a heart of hexagons, two jars, a parking lot, a grid of calendars. The
// drawings are decorative and hidden from assistive tech; the legend or jar labels carry the
// numbers. Shapes play once their page has arrived (`play`); reduced motion and test DOMs
// get the final picture straight away.
const num = (value: unknown) => typeof value === 'number' && Number.isFinite(value) ? Math.max(0, value) : null
const delay = (ms: number) => ({ '--d': `${Math.round(ms)}ms` }) as CSSProperties
export interface LegendItem { tone: 'a' | 'ink' | 'lit' | 'base' | 'none'; text: string }
type Tone = 'a' | 'ink' | 'lit' | 'base'

function Stage({ children, className }: { children: ReactNode; className: string }) {
  return <svg className={`card-visual ${className}`} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet" aria-hidden="true" focusable="false">{children}</svg>
}

// Dense shapes go on one canvas each (see visuals/paint.ts for how frames stay cheap); C1's
// dots (visuals/disc.ts) have their own painter for their entrance.
function ShapeCanvas({ drawing, motion, play, active }: { drawing: Drawing; motion: boolean; play: boolean; active: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null), painter = useRef<Painter | DiscPainter | null>(null)
  useEffect(() => {
    const canvas = ref.current
    if (!canvas) return
    const instance = drawing.kind === 'dot-disc' ? new DiscPainter(canvas, drawing, motion)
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

// C4 and C7: two jars labelled underneath with the two shares. The right-hand jar is always
// full and the left one is filled relative to it (user brief, 2026-10-25), so 5% against 7%
// reads as a jar about 70% full beside a full one; the labels keep the real shares.
function Jars({ jars }: { jars: { name: string; value: number; tone: Tone }[] }) {
  const jarW = 168, jarH = 300, base = 380, neck = 34, shoulder = 26
  const reference = jars[jars.length - 1]?.value ?? 0
  const fill = (value: number, i: number) => i === jars.length - 1 ? 1 : reference > 0 ? Math.min(1, value / reference) : value > 0 ? 1 : 0
  const labels = shareLabels(jars.map((jar) => jar.value))
  return <Stage className="jars">{jars.map((jar, i) => {
    const x = W / 2 + (i ? 40 : -40 - jarW), inner = jarH - neck - shoulder - 6
    const outline = `M${x + 34} ${base - jarH} h${jarW - 68} v${neck} l${34} ${shoulder} V${base} H${x} V${base - jarH + neck + shoulder} l34 ${-shoulder} Z`
    const level = Math.max(0.004, fill(jar.value, i)) * inner
    return <g key={jar.name} className="jar" style={delay(i * 700)}>
      <rect className={`jar-fill tone-${jar.tone}`} x={x + 6} y={base - 6 - level} width={jarW - 12} height={level} />
      <path className="jar-glass" d={outline} />
      <rect className="jar-lid" x={x + 26} y={base - jarH - 18} width={jarW - 52} height="14" />
      <text className="jar-value" x={x + jarW / 2} y={base + 54}>{labels[i]}</text>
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
  if (id === 'C5') return <ParkingVisual votes={card.numbers.helpful_votes} play={play} active={active} />
  if (id === 'C6') return <CalendarVisual hours={card.numbers.playtime_hours} play={play} active={active} />
  const jars = id === 'C4' || id === 'C7' ? jarsFor(card, window) : null
  const drawing = jars ? null : drawingFor(card)
  const visual = jars ? <Jars jars={jars} /> : drawing ? <ShapeCanvas drawing={drawing} motion={motion} play={play} active={active} /> : null
  const items = legend
  if (!visual) return null
  return <figure className={`visual-stage${motion ? ' is-playing' : ''}`}>
    <div className="visual-box">{visual}</div>
    {!!items.length && <figcaption className="visual-legend">{items.map((item) => <span key={item.text} data-tone={item.tone}>{item.text}</span>)}</figcaption>}
  </figure>
}
