import type { UnwrappedCardData } from '../api/types'
import { fitGrid, mountTiles, scaleCounts } from './tiles'
import type { Tile, TileLayout } from './tiles'

// Tile choreographies for the Unwrapped cards whose number is a count of reviews or votes.
// Colours come from the card's CSS custom properties, so the palette lives in styles.css.
const CAP = 1400
const num = (value: unknown) => typeof value === 'number' && Number.isFinite(value) ? Math.max(0, value) : 0
// A deterministic jitter, so a card replays the same way every time.
const jitter = (i: number) => ((Math.imul(i + 1, 2654435761) >>> 0) % 1000) / 1000

// C1: every review rains into a column-major grid, swept left to right, already sorted:
// positive first, then neutral and unrated, then negative.
function sentiment(card: UnwrappedCardData, colors: Record<string, string>): TileLayout {
  const groups = scaleCounts([num(card.numbers.positive), num(card.numbers.neutral) + num(card.numbers.unrated), num(card.numbers.negative)], CAP)
  const palette = [colors.a, colors.base, colors.ink]
  const kinds = groups.flatMap((count, kind) => Array<number>(count).fill(kind))
  return (width, height) => {
    const grid = fitGrid(kinds.length, width, height)
    return { size: grid.size, tiles: kinds.map((kind, i): Tile => {
      const col = Math.floor(i / grid.rows), row = i % grid.rows
      const x = grid.left + col * grid.pitch, y = grid.top + row * grid.pitch
      return { x, y, color: palette[kind], from: [x, -grid.pitch - jitter(i) * height * 0.8], delay: col / grid.cols * 0.9 + jitter(i + 7) * 0.25 }
    }) }
  }
}

// C2 and C3: the whole polarity grows in as two blocks with a gap between them, then the
// block of reviews about the topic lights up, column by column.
function share(card: UnwrappedCardData, colors: Record<string, string>): TileLayout {
  const [members, rest] = scaleCounts([num(card.numbers.members), Math.max(0, num(card.numbers.all_polarity_reviews) - num(card.numbers.members))], CAP)
  return (width, height) => {
    // Pick the row count that gives the largest cells with both blocks and a two-cell gap.
    let best = { rows: 1, pitch: 0 }
    for (let rows = 1; rows <= Math.max(1, members + rest); rows++) {
      const cols = Math.ceil(members / rows) + Math.ceil(rest / rows) + 2
      const pitch = Math.min(width / cols, height / rows)
      if (pitch > best.pitch) best = { rows, pitch }
    }
    const { rows, pitch } = best
    const memberCols = Math.ceil(members / rows), cols = memberCols + Math.ceil(rest / rows) + 2
    const left = (width - cols * pitch) / 2, top = (height - rows * pitch) / 2
    const place = (i: number, offset: number): [number, number] => [left + (offset + Math.floor(i / rows)) * pitch, top + (i % rows) * pitch]
    return { size: pitch * 0.8, tiles: [
      ...Array.from({ length: members }, (_, i): Tile => {
        const [x, y] = place(i, 0)
        return { x, y, color: colors.base, delay: jitter(i) * 0.4, lit: colors.accent, litAt: 0.7 + Math.floor(i / rows) / Math.max(1, memberCols) * 0.6 }
      }),
      ...Array.from({ length: rest }, (_, i): Tile => {
        const [x, y] = place(i, memberCols + 2)
        return { x, y, color: colors.base, delay: jitter(i + members) * 0.4 }
      }),
    ] }
  }
}

// C5: each helpful vote drops onto one narrow tower, bottom row first.
function votes(card: UnwrappedCardData, colors: Record<string, string>): TileLayout {
  const [count] = scaleCounts([num(card.numbers.helpful_votes)], 400)
  return (width, height) => {
    const cols = Math.max(1, Math.round(Math.sqrt(count / 6)))
    const rows = Math.ceil(count / cols)
    const pitch = Math.min(width / cols, height / rows, 36)
    const left = (width - cols * pitch) / 2
    const step = Math.min(0.04, 1.5 / Math.max(1, count))
    return { size: pitch * 0.8, tiles: Array.from({ length: count }, (_, i): Tile => {
      const x = left + (i % cols) * pitch, y = height - (Math.floor(i / cols) + 1) * pitch
      return { x, y, color: colors.accent, from: [x, -pitch * 2], delay: i * step }
    }) }
  }
}

const layouts: Record<string, typeof sentiment> = { C1: sentiment, C2: share, C3: share, C5: votes }

export function mountCardTiles(host: HTMLElement, card: UnwrappedCardData, still: boolean): () => void {
  const style = getComputedStyle(host)
  const read = (name: string) => style.getPropertyValue(name).trim() || '#fff4ee'
  const colors = { a: read('--tile-a'), base: read('--tile-base'), accent: read('--tile-lit'), ink: read('--ink') }
  return mountTiles(host, layouts[card.card_id](card, colors), still)
}
