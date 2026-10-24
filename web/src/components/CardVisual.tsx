import { useEffect, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import type { UnwrappedCardData } from '../api/types'
import { canAnimate, reducedMotion, webglAvailable } from '../motion'

// Each Unwrapped card acts out its own number. The drawings are decorative and hidden from
// assistive tech; the legend under them is text, so it labels the runs for everyone.
const TILE_CARDS = new Set(['C1', 'C2', 'C3', 'C5'])
const num = (value: unknown) => typeof value === 'number' && Number.isFinite(value) ? value : null
const pct = (value: number) => `${Math.round(value * 100)}%`
const order = (i: number) => ({ '--i': i }) as CSSProperties
export interface LegendItem { tone: 'a' | 'ink' | 'lit' | 'base' | 'none'; text: string }

function TileVisual({ card }: { card: UnwrappedCardData }) {
  const host = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const element = host.current
    if (!element) return
    let dispose: (() => void) | undefined, cancelled = false
    import('../three/cardLayouts').then(({ mountCardTiles }) => {
      if (!cancelled) dispose = mountCardTiles(element, card, reducedMotion())
    }).catch(() => { /* The card's text carries the numbers. */ })
    return () => { cancelled = true; dispose?.() }
  }, [card])
  return <div className="card-visual tile-visual" aria-hidden="true" ref={host} />
}

// C4: the usual negative share rises, then the bad period slams past it and the card shakes.
function SlamVisual({ card }: { card: UnwrappedCardData }) {
  const period = num(card.numbers.negative_share), usual = num(card.numbers.window_negative_share)
  if (period === null || usual === null) return null
  const kind = String(card.numbers.period_kind ?? card.parameters.period_kind ?? 'day')
  const top = Math.max(period, usual, 0.01), height = (value: number) => Math.max(2, 128 * value / top)
  const columns = [{ name: 'Usual', value: usual, x: 34 }, { name: `That ${kind}`, value: period, x: 136 }]
  return <svg className="card-visual slam" viewBox="0 0 240 200" aria-hidden="true" focusable="false">
    <line x1="16" x2="224" y1="164" y2="164" className="slam-base" />
    {columns.map((column, i) => <g key={column.name} className={`slam-col${i ? ' is-period' : ''}`} style={order(i)}>
      <rect x={column.x} y={164 - height(column.value)} width="70" height={height(column.value)} />
      <text x={column.x + 35} y={156 - height(column.value)} className="slam-value">{pct(column.value)}</text>
      <text x={column.x + 35} y="188" className="slam-label">{column.name}</text>
    </g>)}
  </svg>
}

// C6: playtime as a calendar of filled squares, one per day (or week, for very long goodbyes).
function PlaytimeVisual({ card }: { card: UnwrappedCardData }) {
  const hours = num(card.numbers.playtime_hours)
  if (hours === null || hours <= 0) return null
  const unit = hours <= 24 * 35 ? 24 : 168
  const blocks = Math.min(84, Math.ceil(hours / unit))
  const last = hours / unit - (blocks - 1)
  const cols = unit === 24 ? 7 : Math.max(4, Math.ceil(Math.sqrt(blocks))), rows = Math.ceil(blocks / cols)
  const step = Math.min(45, 1400 / blocks)
  return <svg className="card-visual playtime" viewBox={`0 0 ${cols * 16} ${rows * 16}`} aria-hidden="true" focusable="false">
    {Array.from({ length: blocks }, (_, i) => <rect key={i} className="play-block" style={{ '--d': `${Math.round(i * step)}ms` } as CSSProperties}
      x={(i % cols) * 16} y={Math.floor(i / cols) * 16} width={i === blocks - 1 ? 13 * Math.min(1, last) : 13} height="13" />)}
  </svg>
}
const playUnit = (card: UnwrappedCardData) => (num(card.numbers.playtime_hours) ?? 0) <= 24 * 35 ? 'a day' : 'a week'

// C7: the topic's share of reviews, first third against last third, drawn as one rising stroke.
function RiserVisual({ card }: { card: UnwrappedCardData }) {
  const first = num(card.numbers.first_share), last = num(card.numbers.last_share)
  if (first === null || last === null) return null
  const top = Math.max(first, last, 0.01) * 1.15, y = (value: number) => 160 - 130 * value / top
  return <svg className="card-visual riser" viewBox="0 0 240 200" aria-hidden="true" focusable="false">
    <line x1="16" x2="224" y1="160" y2="160" className="slam-base" />
    <path d={`M40 ${y(first)} L200 ${y(last)}`} pathLength={1} className="riser-line" />
    {[[40, first, 'First third'], [200, last, 'Last third']].map(([x, value, name], i) => <g key={String(name)} className="riser-point" style={order(i)}>
      <rect x={Number(x) - 7} y={y(Number(value)) - 7} width="14" height="14" />
      <text x={Number(x)} y={y(Number(value)) - 16} className="slam-value">{pct(Number(value))}</text>
      <text x={Number(x)} y="186" className="slam-label">{String(name)}</text>
    </g>)}
  </svg>
}

export function CardVisual({ card, legend = [] }: { card: UnwrappedCardData; legend?: LegendItem[] }) {
  const [webgl] = useState(webglAvailable)
  const [motion] = useState(canAnimate)
  const visual = TILE_CARDS.has(card.card_id) ? (webgl ? <TileVisual card={card} /> : null)
    : card.card_id === 'C4' ? <SlamVisual card={card} />
      : card.card_id === 'C6' ? <PlaytimeVisual card={card} />
        : card.card_id === 'C7' ? <RiserVisual card={card} /> : null
  const items = card.card_id === 'C6' && visual ? [{ tone: 'none', text: `One square is ${playUnit(card)} of play` } as const] : legend
  if (!visual && !items.length) return null
  return <figure className={`visual-stage${motion ? ' is-playing' : ''}`}>
    {visual}
    {!!items.length && <figcaption className="visual-legend">{items.map((item) => <span key={item.text} data-tone={item.tone}>{item.text}</span>)}</figcaption>}
  </figure>
}
