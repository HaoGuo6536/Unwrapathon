import { useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import type { UnwrappedCardData, UnwrappedData } from '../api/types'
import { canAnimate } from '../motion'
import { cardTitle } from '../presentation'

// Each Unwrapped card acts out its own number with its own shape: a disc of dots, a pyramid
// of triangles, a honeycomb, two jars, a stack of balls, a spiral of days. The drawings are
// decorative and hidden from assistive tech; the legend or jar labels carry the numbers.
// Shapes start hidden only inside an unseen deck slide, so tests and reduced motion see the
// final picture (styles.css owns that rule and the per-shape --d delays).
const W = 600, H = 500
const TAU = Math.PI * 2
const num = (value: unknown) => typeof value === 'number' && Number.isFinite(value) ? Math.max(0, value) : null
const pct = (value: number) => `${Math.round(value * 100)}%`
const delay = (ms: number) => ({ '--d': `${Math.round(ms)}ms` }) as CSSProperties
export interface LegendItem { tone: 'a' | 'ink' | 'lit' | 'base' | 'none'; text: string }
type Tone = 'a' | 'ink' | 'lit' | 'base'

// Scale group counts down to at most `cap` shapes, keeping their proportions (largest remainder).
function scaleCounts(counts: number[], cap: number): number[] {
  const total = counts.reduce((sum, value) => sum + value, 0)
  if (total <= cap) return counts.map(Math.round)
  const exact = counts.map((value) => value * cap / total)
  const floors = exact.map(Math.floor)
  let left = cap - floors.reduce((sum, value) => sum + value, 0)
  exact.map((value, i) => [value - floors[i], i]).sort((a, b) => b[0] - a[0]).forEach(([, i]) => { if (left-- > 0) floors[i]++ })
  return floors
}
const tones = (counts: number[], names: Tone[]) => counts.flatMap((count, i) => Array<Tone>(count).fill(names[i]))

function Stage({ children, className }: { children: ReactNode; className: string }) {
  return <svg className={`card-visual ${className}`} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet" aria-hidden="true" focusable="false">{children}</svg>
}

// C1: every review is a dot in a sunflower disc; sorted by angle, the dots form a pie of
// positive, neutral or unrated, and negative, grown from the centre outwards.
function DotDisc({ card }: { card: UnwrappedCardData }) {
  const n = card.numbers
  const counts = scaleCounts([num(n.positive) ?? 0, (num(n.neutral) ?? 0) + (num(n.unrated) ?? 0), num(n.negative) ?? 0], 1400)
  const total = counts.reduce((sum, value) => sum + value, 0)
  if (!total) return null
  const radius = 236, dot = radius * Math.sqrt(Math.PI / total) * 0.43
  const points = Array.from({ length: total }, (_, i) => {
    const r = radius * Math.sqrt((i + 0.5) / total), angle = i * 2.399963
    return { i, x: W / 2 + r * Math.sin(angle), y: H / 2 - r * Math.cos(angle), turn: (angle % TAU) / TAU }
  })
  const order = [...points].sort((a, b) => a.turn - b.turn)
  const kind = new Array<Tone>(total)
  tones(counts, ['a', 'base', 'ink']).forEach((tone, position) => { kind[order[position].i] = tone })
  return <Stage className="dot-disc">{points.map((point) =>
    <circle key={point.i} className={`shape tone-${kind[point.i]}`} style={delay(point.i / total * 1100)} cx={point.x.toFixed(1)} cy={point.y.toFixed(1)} r={dot.toFixed(2)} />)}</Stage>
}

// C2: the polarity's reviews stack into a pyramid of triangles from the bottom row up; the
// topic's reviews are the lit foundation.
function TrianglePyramid({ card }: { card: UnwrappedCardData }) {
  const all = num(card.numbers.all_polarity_reviews), members = num(card.numbers.members)
  if (all === null || members === null || !all) return null
  const [lit, rest] = scaleCounts([Math.min(members, all), Math.max(0, all - members)], 625)
  const total = lit + rest, rows = Math.ceil(Math.sqrt(total))
  const side = Math.min(W / rows, (H - 8) / (rows * 0.866)), height = side * 0.866
  const top = (H - rows * height) / 2, shapes: { key: number; points: string; tone: Tone; d: number }[] = []
  let placed = 0
  for (let fromBottom = 0; placed < total; fromBottom++) {
    const t = rows - 1 - fromBottom, slots = 2 * t + 1, take = Math.min(slots, total - placed)
    const start = Math.floor((slots - take) / 2), left = W / 2 - (t + 1) * side / 2, base = top + (t + 1) * height
    for (let j = start; j < start + take; j++, placed++) {
      const x = left + j * side / 2, up = j % 2 === 0
      const corners = up ? [[x, base], [x + side, base], [x + side / 2, base - height]] : [[x, base - height], [x + side, base - height], [x + side / 2, base]]
      const cx = x + side / 2, cy = base - height * (up ? 1 / 3 : 2 / 3)
      shapes.push({ key: placed, tone: placed < lit ? 'lit' : 'base', d: fromBottom * 70 + (placed < lit ? 0 : 160),
        points: corners.map(([px, py]) => `${(cx + (px - cx) * 0.84).toFixed(1)},${(cy + (py - cy) * 0.84).toFixed(1)}`).join(' ') })
    }
  }
  return <Stage className="pyramid">{shapes.map((shape) => <polygon key={shape.key} className={`shape tone-${shape.tone}`} style={delay(shape.d)} points={shape.points} />)}</Stage>
}

// C3: a honeycomb grown ring by ring; the topic's reviews are the lit core of the hive.
const HEX_DIRS = [[1, 0], [1, -1], [0, -1], [-1, 0], [-1, 1], [0, 1]]
function Honeycomb({ card }: { card: UnwrappedCardData }) {
  const all = num(card.numbers.all_polarity_reviews), members = num(card.numbers.members)
  if (all === null || members === null || !all) return null
  const [lit, rest] = scaleCounts([Math.min(members, all), Math.max(0, all - members)], 900)
  const total = lit + rest, cells: [number, number, number][] = [[0, 0, 0]]
  for (let ring = 1; cells.length < total; ring++) {
    let q = HEX_DIRS[4][0] * ring, r = HEX_DIRS[4][1] * ring
    for (const [dq, dr] of HEX_DIRS) for (let step = 0; step < ring && cells.length < total; step++) { cells.push([q, r, ring]); q += dq; r += dr }
  }
  const rings = cells[cells.length - 1][2]
  const size = Math.min(W / ((2 * rings + 1) * Math.sqrt(3)), H / ((2 * rings + 1) * 1.5 + 0.5))
  // Absolute corners, not a transform attribute: the pop animation's CSS transform would replace it.
  const outline = (cx: number, cy: number) => Array.from({ length: 6 }, (_, i) => {
    const angle = Math.PI / 6 + i * Math.PI / 3
    return `${(cx + Math.cos(angle) * size * 0.9).toFixed(1)},${(cy + Math.sin(angle) * size * 0.9).toFixed(1)}`
  }).join(' ')
  return <Stage className="honeycomb">{cells.map(([q, r, ring], i) =>
    <polygon key={i} className={`shape tone-${i < lit ? 'lit' : 'base'}`} style={delay(ring * 60)}
      points={outline(W / 2 + size * Math.sqrt(3) * (q + r / 2), H / 2 + size * 1.5 * r)} />)}</Stage>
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

// C5: each helpful vote is a ball dropped onto a stack, bottom row first.
function BallStack({ card }: { card: UnwrappedCardData }) {
  const votes = num(card.numbers.helpful_votes)
  if (!votes) return null
  const [count] = scaleCounts([votes], 400)
  let rows = 1
  while (rows * (rows + 1) / 2 < count) rows++
  const d = Math.min(W / rows, H / (1 + (rows - 1) * 0.866)), height = d * (1 + (rows - 1) * 0.866)
  const balls: { x: number; y: number; i: number }[] = []
  for (let row = 0; balls.length < count; row++) {
    // A short top row keeps to the row's pockets, so its balls sit between the ones below.
    const slots = rows - row, take = Math.min(slots, count - balls.length), left = W / 2 - slots * d / 2 + Math.floor((slots - take) / 2) * d
    for (let j = 0; j < take; j++) balls.push({ i: balls.length, x: left + (j + 0.5) * d, y: (H + height) / 2 - d / 2 - row * d * 0.866 })
  }
  const step = Math.min(14, 1600 / count)
  return <Stage className="ball-stack">{balls.map((ball) =>
    <circle key={ball.i} className="shape drop tone-lit" style={delay(ball.i * step)} cx={ball.x.toFixed(1)} cy={ball.y.toFixed(1)} r={(d * 0.45).toFixed(2)} />)}</Stage>
}

// C6: playtime unspools as a spiral of dots, one per day (or week) of play.
const playUnit = (hours: number) => hours <= 24 * 400 ? 24 : 168
function DaySpiral({ card }: { card: UnwrappedCardData }) {
  const hours = num(card.numbers.playtime_hours)
  if (!hours) return null
  const unit = playUnit(hours), exact = Math.min(400, hours / unit), count = Math.ceil(exact)
  // Turns sit 1.5 dot-spacings apart, so the strand threading the dots reads as a spiral.
  const radius = 232, pitch = radius * Math.sqrt(Math.PI / (1.5 * Math.max(count, 12))), gap = 1.5 * pitch / TAU
  const dots: { x: number; y: number; r: number }[] = []
  for (let angle = 0, r = pitch * 0.8; dots.length < count; ) {
    const last = dots.length === count - 1
    dots.push({ x: W / 2 + r * Math.cos(angle - Math.PI / 2), y: H / 2 + r * Math.sin(angle - Math.PI / 2), r: pitch * 0.38 * (last ? Math.max(0.35, Math.sqrt(exact - (count - 1))) : 1) })
    const step = pitch / Math.hypot(r, gap)
    angle += step; r += gap * step
  }
  const strand = dots.map((dot, i) => `${i ? 'L' : 'M'}${dot.x.toFixed(1)} ${dot.y.toFixed(1)}`).join('')
  return <Stage className="day-spiral"><path className="spiral-strand" d={strand} pathLength={1} />{dots.map((dot, i) =>
    <circle key={i} className="shape tone-ink" style={delay(i * Math.min(16, 1400 / count))} cx={dot.x.toFixed(1)} cy={dot.y.toFixed(1)} r={dot.r.toFixed(2)} />)}</Stage>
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

export function CardVisual({ card, window, legend = [] }: { card: UnwrappedCardData; window: UnwrappedData['window']; legend?: LegendItem[] }) {
  const [motion] = useState(canAnimate)
  const id = card.card_id
  const jars = id === 'C4' || id === 'C7' ? jarsFor(card, window) : null
  const visual = id === 'C1' ? <DotDisc card={card} /> : id === 'C2' ? <TrianglePyramid card={card} /> : id === 'C3' ? <Honeycomb card={card} />
    : jars ? <Jars jars={jars} /> : id === 'C5' ? <BallStack card={card} /> : id === 'C6' ? <DaySpiral card={card} /> : null
  const hours = num(card.numbers.playtime_hours)
  const items = id === 'C6' && hours ? [{ tone: 'none', text: `One dot is ${playUnit(hours) === 24 ? 'a day' : 'a week'} of play` } as const] : legend
  if (!visual) return null
  return <figure className={`visual-stage${motion ? ' is-playing' : ''}`}>
    <div className="visual-box">{visual}</div>
    {!!items.length && <figcaption className="visual-legend">{items.map((item) => <span key={item.text} data-tone={item.tone}>{item.text}</span>)}</figcaption>}
  </figure>
}
