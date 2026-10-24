import type { UnwrappedCardData } from '../api/types'

// The shapes each Unwrapped card counts in, as plain data: a disc of dots, a pyramid of
// triangles, a heart of hexagons, a stack of balls, a spiral of clocks. paint.ts (clocks.ts for
// the clocks) draws them on
// one canvas per card, so a card costs one bitmap instead of hundreds of animated SVG nodes.
// Geometry is in a fixed 600 × 500 box and is computed once per card object.
export const W = 600, H = 500
const TAU = Math.PI * 2
export type Tone = 'a' | 'ink' | 'lit' | 'base'
export type Shape = 'circle' | 'hex' | 'up' | 'down'
// `size` is the circle's radius, the hexagon's corner radius or the triangle's side.
// `part` is the share of a day a clock shows, set only on a last, partial day.
export interface Mark { x: number; y: number; size: number; shape: Shape; tone: Tone; delay: number; part?: number }
export interface Drawing {
  kind: string
  // Sorted by delay. Every mark takes `duration` ms, popping in (or dropping, for balls).
  marks: Mark[]
  motion: 'pop' | 'drop'
  duration: number
  // Paint order; a later tone may cover an earlier one (the heart's fill covers its cells).
  tones: Tone[]
  // C6: the strand through the days, as x, y pairs, drawn in over `strandDuration` ms.
  // (The clocks' painter times its own entrance and ignores the delays and durations.)
  strand?: number[]
  strandDuration?: number
  // C3: the heart beats once it is full.
  beat?: boolean
}

const num = (value: unknown) => typeof value === 'number' && Number.isFinite(value) ? Math.max(0, value) : null

// Scale group counts down to at most `cap` shapes, keeping their proportions (largest remainder).
export function scaleCounts(counts: number[], cap: number): number[] {
  const total = counts.reduce((sum, value) => sum + value, 0)
  if (total <= cap) return counts.map(Math.round)
  const exact = counts.map((value) => value * cap / total)
  const floors = exact.map(Math.floor)
  let left = cap - floors.reduce((sum, value) => sum + value, 0)
  exact.map((value, i) => [value - floors[i], i]).sort((a, b) => b[0] - a[0]).forEach(([, i]) => { if (left-- > 0) floors[i]++ })
  return floors
}
const toneRun = (counts: number[], names: Tone[]) => counts.flatMap((count, i) => Array<Tone>(count).fill(names[i]))
const sorted = (marks: Mark[]) => marks.sort((a, b) => a.delay - b.delay)

// C1: every review is a dot in a sunflower disc; sorted by angle, the dots form a pie of
// positive, neutral or unrated, and negative, grown from the centre outwards.
function dotDisc(card: UnwrappedCardData): Drawing | null {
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
  toneRun(counts, ['a', 'base', 'ink']).forEach((tone, position) => { kind[order[position].i] = tone })
  return { kind: 'dot-disc', motion: 'pop', duration: 460, tones: ['a', 'base', 'ink'],
    marks: points.map((point) => ({ x: point.x, y: point.y, size: dot, shape: 'circle', tone: kind[point.i], delay: point.i / total * 1100 })) }
}

// C2: the polarity's reviews are laid like bricks into a pyramid of triangles, one at a time,
// bottom row first and left to right. The count rounds to the nearest complete pyramid
// (rows² triangles), so the top is never missing; the lit share is kept. The topic's reviews
// are laid first, so they are the lit foundation.
function pyramid(card: UnwrappedCardData): Drawing | null {
  const all = num(card.numbers.all_polarity_reviews), members = num(card.numbers.members)
  if (all === null || members === null || !all) return null
  const rows = Math.max(1, Math.round(Math.sqrt(Math.min(all, 625)))), total = rows * rows
  const share = Math.min(1, members / all), lit = share > 0 ? Math.max(1, Math.round(share * total)) : 0
  const side = Math.min(W / rows, (H - 8) / (rows * 0.866)), height = side * 0.866
  const top = (H - rows * height) / 2, marks: Mark[] = []
  // About 1.7 s to lay the whole pyramid, however many bricks it has.
  const step = Math.min(60, 1700 / total)
  for (let fromBottom = 0; fromBottom < rows; fromBottom++) {
    const t = rows - 1 - fromBottom, slots = 2 * t + 1, x0 = W / 2 - (t + 1) * side / 2, rowBase = top + (t + 1) * height
    for (let j = 0; j < slots; j++) {
      const up = j % 2 === 0, placed = marks.length
      marks.push({ x: x0 + j * side / 2 + side / 2, y: rowBase - height * (up ? 1 / 3 : 2 / 3), size: side * 0.84, shape: up ? 'up' : 'down',
        tone: placed < lit ? 'lit' : 'base', delay: placed * step })
    }
  }
  return { kind: 'pyramid', motion: 'pop', duration: 420, tones: ['lit', 'base'], marks }
}

// C3: a heart of hexagons. Its cells rise from the tip in a wave, then the share of positive
// reviews that mention the feature fills it from the bottom like a gauge, and it beats once.
// (x² + y² − 1)³ − x²y³ ≤ 0 is the heart, with y up; it spans x ±1.14 and y −1 to 1.24.
const inHeart = (x: number, y: number) => (x * x + y * y - 1) ** 3 - x * x * y ** 3 <= 0
function hexHeart(card: UnwrappedCardData): Drawing | null {
  const all = num(card.numbers.all_polarity_reviews), members = num(card.numbers.members)
  if (all === null || members === null || !all) return null
  const share = Math.min(1, members / all), k = Math.min((W - 24) / 2.28, (H - 16) / 2.24)
  const tipY = H / 2 + 1.12 * k // the bottom tip, with the heart centred in the box
  const cells = (radius: number) => {
    const found: { x: number; y: number; row: number }[] = [], dx = Math.sqrt(3) * radius
    for (let row = 0; ; row++) {
      const y = tipY - radius * 0.8 - row * 1.5 * radius, hy = (tipY - y) / k - 1
      if (hy > 1.3) break
      const shift = row % 2 ? dx / 2 : 0
      for (let i = -Math.ceil(1.2 * k / dx) - 1; i <= Math.ceil(1.2 * k / dx) + 1; i++) {
        const x = W / 2 + shift + i * dx
        if (inHeart((x - W / 2) / k, hy)) found.push({ x, y, row })
      }
    }
    return found
  }
  // About 380 cells: fine enough for a share in tenths of a percent to show, coarse enough to read as cells.
  let radius = 12.5, grid = cells(radius)
  radius *= Math.sqrt(grid.length / 380)
  grid = cells(radius)
  const rows = Math.max(...grid.map((cell) => cell.row)) + 1
  // The fill rises row by row; a partly filled row fills from its middle outwards.
  const fillOrder = [...grid].sort((a, b) => a.row - b.row || Math.abs(a.x - W / 2) - Math.abs(b.x - W / 2) || a.x - b.x)
  const lit = share > 0 ? Math.max(1, Math.round(share * grid.length)) : 0
  const size = radius * 0.9, settle = rows * 34 + 460 + 120
  const marks: Mark[] = grid.map((cell) => ({ x: cell.x, y: cell.y, size, shape: 'hex', tone: 'base',
    delay: cell.row * 34 + Math.abs(cell.x - W / 2) * 0.35 }))
  fillOrder.slice(0, lit).forEach((cell) => marks.push({ x: cell.x, y: cell.y, size, shape: 'hex', tone: 'lit',
    delay: settle + cell.row * 70 + Math.abs(cell.x - W / 2) * 0.5 }))
  return { kind: 'hex-heart', motion: 'pop', duration: 460, tones: ['base', 'lit'], marks: sorted(marks), beat: true }
}

// C5: each helpful vote is a ball dropped onto a stack, bottom row first.
function ballStack(card: UnwrappedCardData): Drawing | null {
  const votes = num(card.numbers.helpful_votes)
  if (!votes) return null
  const [count] = scaleCounts([votes], 400)
  let rows = 1
  while (rows * (rows + 1) / 2 < count) rows++
  const d = Math.min(W / rows, H / (1 + (rows - 1) * 0.866)), height = d * (1 + (rows - 1) * 0.866)
  const marks: Mark[] = [], step = Math.min(14, 1600 / count)
  for (let row = 0; marks.length < count; row++) {
    // A short top row keeps to the row's pockets, so its balls sit between the ones below.
    const slots = rows - row, take = Math.min(slots, count - marks.length), left = W / 2 - slots * d / 2 + Math.floor((slots - take) / 2) * d
    for (let j = 0; j < take; j++) marks.push({ x: left + (j + 0.5) * d, y: (H + height) / 2 - d / 2 - row * d * 0.866,
      size: d * 0.45, shape: 'circle', tone: 'lit', delay: marks.length * step })
  }
  return { kind: 'ball-stack', motion: 'drop', duration: 620, tones: ['lit'], marks }
}

// C6: playtime unspools as a spiral of clocks, one per day (or week) of play. A last,
// partial day is a clock face filled to that share of a turn.
export const playUnit = (hours: number) => hours <= 24 * 400 ? 24 : 168
function dayClocks(card: UnwrappedCardData): Drawing | null {
  const hours = num(card.numbers.playtime_hours)
  if (!hours) return null
  const unit = playUnit(hours), exact = Math.min(400, hours / unit), count = Math.ceil(exact)
  // Turns sit 1.5 clock-spacings apart, so the strand threading the clocks reads as a spiral.
  const radius = 232, pitch = radius * Math.sqrt(Math.PI / (1.5 * Math.max(count, 12))), gap = 1.5 * pitch / TAU
  const marks: Mark[] = [], strand: number[] = []
  for (let angle = 0, r = pitch * 0.8; marks.length < count; ) {
    const last = marks.length === count - 1, x = W / 2 + r * Math.cos(angle - Math.PI / 2), y = H / 2 + r * Math.sin(angle - Math.PI / 2)
    const part = last && exact < count ? exact - (count - 1) : undefined
    marks.push({ x, y, size: pitch * 0.44, shape: 'circle', tone: 'ink', delay: 0, ...(part === undefined ? {} : { part }) })
    strand.push(x, y)
    const advance = pitch / Math.hypot(r, gap)
    angle += advance; r += gap * advance
  }
  return { kind: 'day-clocks', motion: 'pop', duration: 0, tones: ['ink'], marks, strand }
}

const builders: Record<string, (card: UnwrappedCardData) => Drawing | null> = { C1: dotDisc, C2: pyramid, C3: hexHeart, C5: ballStack, C6: dayClocks }
const cache = new WeakMap<UnwrappedCardData, Drawing | null>()
// Cached per card object: a re-render or remount of the same deck reuses its geometry.
export function drawingFor(card: UnwrappedCardData): Drawing | null {
  if (!cache.has(card)) cache.set(card, builders[card.card_id]?.(card) ?? null)
  return cache.get(card)!
}
