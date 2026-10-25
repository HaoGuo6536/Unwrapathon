import { expect, it } from 'vitest'
import { layoutReviews, rotatedReviewSize } from '../src/visuals/review-layout'
import type { ReviewSize } from '../src/visuals/review-layout'

it('includes the rotated corners in each strip’s measured bounds', () => {
  const bounds = rotatedReviewSize({ width: 400, height: 100, angle: -2 })
  expect(bounds.width).toBeGreaterThan(400)
  expect(bounds.height).toBeGreaterThan(100)
  expect(bounds).toEqual(rotatedReviewSize({ width: 400, height: 100, angle: 2 }))
})

it('settles eight varied strips in reading order inside three separated rows', () => {
  const sizes: ReviewSize[] = [320, 350, 420, 310, 260, 360, 400, 280].map((width, index) => ({ width, height: index === 2 ? 104 : 82, angle: index % 5 - 2 }))
  const pages = layoutReviews(sizes, 1200, 370)
  expect(pages).toHaveLength(1)
  expect(pages[0].items.map((item) => item.index)).toEqual([0, 1, 2, 3, 4, 5, 6, 7])
  expect(new Set(pages[0].items.map((item) => Math.round(item.y + item.boundsHeight))).size).toBeGreaterThan(3)
  for (const item of pages[0].items) {
    expect(item.x).toBeGreaterThanOrEqual(12)
    expect(item.y).toBeGreaterThanOrEqual(12)
    expect(item.x + item.boundsWidth).toBeLessThanOrEqual(1188)
    expect(item.y + item.boundsHeight).toBeLessThanOrEqual(358)
    for (const other of pages[0].items) {
      if (item.index >= other.index) continue
      const separated = item.x + item.boundsWidth <= other.x || other.x + other.boundsWidth <= item.x
        || item.y + item.boundsHeight <= other.y || other.y + other.boundsHeight <= item.y
      expect(separated).toBe(true)
    }
  }
})

it('spreads rows through a roomy field without changing packed height or adding pages', () => {
  const sizes: ReviewSize[] = Array.from({ length: 6 }, (_, index) => ({ width: 280, height: 90, angle: index % 5 - 2 }))
  const compact = layoutReviews(sizes, 1000, 260)
  const roomy = layoutReviews(sizes, 1000, 640)
  expect(compact).toHaveLength(1)
  expect(roomy).toHaveLength(1)
  expect(roomy[0].usedHeight).toBeCloseTo(compact[0].usedHeight)
  expect(roomy[0].items.map(item => item.index)).toEqual([0, 1, 2, 3, 4, 5])
  expect(roomy[0].items.map(item => item.angle)).toEqual(sizes.map(item => item.angle))

  const firstRow = roomy[0].items.slice(0, 3)
  const secondRow = roomy[0].items.slice(3)
  const top = Math.min(...firstRow.map(item => item.y))
  const firstBottom = Math.max(...firstRow.map(item => item.y + item.boundsHeight))
  const secondTop = Math.min(...secondRow.map(item => item.y))
  // The first row uses the upper field instead of leaving all spare room above it.
  expect(top).toBeLessThan(160)
  expect(top).toBeGreaterThanOrEqual(12)
  expect(secondTop - firstBottom).toBeGreaterThan(32)
  for (const item of roomy[0].items) {
    expect(item.x).toBeGreaterThanOrEqual(12)
    expect(item.x + item.boundsWidth).toBeLessThanOrEqual(988)
    expect(item.y + item.boundsHeight).toBeLessThanOrEqual(628)
    for (const other of roomy[0].items) {
      if (item.index >= other.index) continue
      expect(item.x + item.boundsWidth <= other.x || other.x + other.boundsWidth <= item.x
        || item.y + item.boundsHeight <= other.y || other.y + other.boundsHeight <= item.y).toBe(true)
    }
  }
})

it('centers a single-note band rather than leaving it at the bottom of a roomy page', () => {
  const sizes: ReviewSize[] = [{ width: 280, height: 90, angle: -2 }]
  const pages = layoutReviews(sizes, 1000, 640)
  expect(pages).toHaveLength(1)
  const top = Math.min(...pages[0].items.map(item => item.y))
  const bottom = Math.max(...pages[0].items.map(item => item.y + item.boundsHeight))
  expect(top).toBeCloseTo(640 - bottom)
  expect(top).toBeLessThan(320)
  expect(pages[0].usedHeight).toBeCloseTo(Math.max(...sizes.map(size => rotatedReviewSize(size).height)))
})

it('gives eight varied notes distinct heights inside loose reading bands without changing pages or scores', () => {
  const sizes: ReviewSize[] = [
    { width: 300, height: 110, angle: 1 }, { width: 630, height: 180, angle: -1 },
    { width: 360, height: 140, angle: 0 }, { width: 440, height: 140, angle: 2 },
    { width: 300, height: 140, angle: 1 }, { width: 340, height: 150, angle: -2 },
    { width: 470, height: 140, angle: 0 }, { width: 420, height: 140, angle: 2 },
  ]
  const compact = layoutReviews(sizes, 2048, 460)
  const pages = layoutReviews(sizes, 2048, 820)
  expect(pages).toHaveLength(1)
  expect(compact).toHaveLength(1)
  expect(pages[0].usedHeight).toBeCloseTo(compact[0].usedHeight)
  expect(layoutReviews(structuredClone(sizes), 2048, 820)).toEqual(pages)
  expect(pages[0].items.map(item => item.index)).toEqual([0, 1, 2, 3, 4, 5, 6, 7])
  expect(pages[0].items.map(item => item.angle)).toEqual(sizes.map(item => item.angle))
  expect(pages[0].items.map(item => item.x)).toEqual(compact[0].items.map(item => item.x))
  const rows = [pages[0].items.slice(0, 4), pages[0].items.slice(4)]
  for (const row of rows) {
    expect(Math.max(...row.map(item => item.y)) - Math.min(...row.map(item => item.y))).toBeGreaterThan(40)
    expect(Math.max(...row.map(item => item.y + item.boundsHeight)) - Math.min(...row.map(item => item.y + item.boundsHeight))).toBeGreaterThan(40)
    expect(new Set(row.map(item => Math.round(item.y))).size).toBeGreaterThan(2)
    for (let index = 1; index < row.length; index++) {
      expect(row[index].x - row[index - 1].x - row[index - 1].boundsWidth).toBeGreaterThanOrEqual(16)
    }
  }
  expect(Math.min(...rows[1].map(item => item.y)) - Math.max(...rows[0].map(item => item.y + item.boundsHeight))).toBeGreaterThanOrEqual(16)
  for (const item of pages[0].items) {
    expect(item.x).toBeGreaterThanOrEqual(12)
    expect(item.y).toBeGreaterThanOrEqual(12)
    expect(item.x + item.boundsWidth).toBeLessThanOrEqual(2036)
    expect(item.y + item.boundsHeight).toBeLessThanOrEqual(808)
  }
})

it('falls back to aligned heights when equal notes have no vertical room to scatter', () => {
  const sizes: ReviewSize[] = Array.from({ length: 4 }, () => ({ width: 250, height: 80, angle: 0 }))
  const pages = layoutReviews(sizes, 600, 200)
  expect(pages).toHaveLength(1)
  expect(pages[0].usedHeight).toBe(176)
  expect(pages[0].items.map(item => item.y)).toEqual([12, 12, 108, 108])
  expect(pages[0].items.map(item => item.index)).toEqual([0, 1, 2, 3])
})

it('scatters roomy rows horizontally in a stable order without overlaps or changed packing', () => {
  const sizes: ReviewSize[] = Array.from({ length: 6 }, () => ({ width: 250, height: 80, angle: 0 }))
  const pages = layoutReviews(sizes, 1000, 640)
  expect(layoutReviews(structuredClone(sizes), 1000, 640)).toEqual(pages)
  expect(pages).toHaveLength(1)
  expect(pages[0].usedHeight).toBe(176)
  expect(pages[0].items.map(item => item.index)).toEqual([0, 1, 2, 3, 4, 5])
  const rows = [pages[0].items.slice(0, 3), pages[0].items.slice(3)]
  const gapSizes: number[] = []
  for (const row of rows) {
    expect(row[0].x).toBeGreaterThanOrEqual(12)
    expect(row.at(-1)!.x + row.at(-1)!.boundsWidth).toBeLessThanOrEqual(988)
    for (let index = 1; index < row.length; index++) {
      const distance = row[index].x - row[index - 1].x - row[index - 1].boundsWidth
      expect(distance).toBeGreaterThanOrEqual(16)
      gapSizes.push(Math.round(distance * 100))
    }
  }
  expect(new Set(gapSizes).size).toBeGreaterThan(1)
  expect(rows[0][0].x).not.toBeCloseTo(rows[1][0].x)
  for (const item of pages[0].items) {
    expect(item.y).toBeGreaterThanOrEqual(12)
    expect(item.y + item.boundsHeight).toBeLessThanOrEqual(628)
    for (const other of pages[0].items) {
      if (item.index >= other.index) continue
      expect(item.x + item.boundsWidth <= other.x || other.x + other.boundsWidth <= item.x
        || item.y + item.boundsHeight <= other.y || other.y + other.boundsHeight <= item.y).toBe(true)
    }
  }
})

it('uses the inset without horizontal jitter when a narrow row has no spare width', () => {
  const sizes: ReviewSize[] = Array.from({ length: 3 }, () => ({ width: 280, height: 100, angle: 0 }))
  const pages = layoutReviews(sizes, 304, 300)
  expect(pages).toHaveLength(2)
  expect(pages.map(page => page.usedHeight)).toEqual([216, 100])
  expect(pages.flatMap(page => page.items.map(item => item.index))).toEqual([0, 1, 2])
  for (const item of pages.flatMap(page => page.items)) {
    expect(item.x).toBe(12)
    expect(item.x + item.boundsWidth).toBe(292)
    expect(item.y).toBeGreaterThanOrEqual(12)
    expect(item.y + item.boundsHeight).toBeLessThanOrEqual(288)
  }
})

it('paginates a narrow field without losing or reordering strips', () => {
  const sizes = Array.from({ length: 8 }, (_, index) => ({ width: 280, height: 100 + index * 2, angle: index % 3 - 1 }))
  const pages = layoutReviews(sizes, 330, 300)
  expect(pages).toHaveLength(4)
  expect(pages.flatMap((page) => page.items.map((item) => item.index))).toEqual([0, 1, 2, 3, 4, 5, 6, 7])
  expect(pages.every((page) => page.usedHeight <= 276)).toBe(true)
  for (const page of pages) {
    const top = Math.min(...page.items.map(item => item.y))
    const bottom = Math.max(...page.items.map(item => item.y + item.boundsHeight))
    expect(top).toBeCloseTo(300 - bottom)
  }
  for (const page of pages) for (const item of page.items) {
    expect(item.x).toBeGreaterThanOrEqual(12)
    expect(item.y).toBeGreaterThanOrEqual(12)
    expect(item.x + item.boundsWidth).toBeLessThanOrEqual(318)
    expect(item.y + item.boundsHeight).toBeLessThanOrEqual(288)
  }
})

it('returns no layout for an unmeasured field', () => {
  expect(layoutReviews([{ width: 200, height: 100, angle: 0 }], 0, 0)).toEqual([])
})
