import { expect, it } from 'vitest'
import { layoutReviews, rotatedReviewSize } from '../src/visuals/review-layout'
import type { ReviewSize } from '../src/visuals/review-layout'

it('includes the rotated corners in each strip’s measured bounds', () => {
  const bounds = rotatedReviewSize({ width: 400, height: 100, angle: -2 })
  expect(bounds.width).toBeGreaterThan(400)
  expect(bounds.height).toBeGreaterThan(100)
  expect(bounds).toEqual(rotatedReviewSize({ width: 400, height: 100, angle: 2 }))
})

it('settles eight varied strips in reading order inside three top-anchored rows', () => {
  const sizes: ReviewSize[] = [320, 350, 420, 310, 260, 360, 400, 280].map((width, index) => ({ width, height: index === 2 ? 104 : 82, angle: index % 5 - 2 }))
  const pages = layoutReviews(sizes, 1200, 370)
  expect(pages).toHaveLength(1)
  expect(pages[0].items.map((item) => item.index)).toEqual([0, 1, 2, 3, 4, 5, 6, 7])
  // Rows hang from the top of the field, each strip from its row's top edge.
  expect(new Set(pages[0].items.map((item) => Math.round(item.y))).size).toBe(3)
  expect(Math.min(...pages[0].items.map((item) => item.y))).toBe(12)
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

it('paginates a narrow field without losing or reordering strips', () => {
  const sizes = Array.from({ length: 8 }, (_, index) => ({ width: 280, height: 100 + index * 2, angle: index % 3 - 1 }))
  const pages = layoutReviews(sizes, 330, 300)
  expect(pages).toHaveLength(4)
  expect(pages.flatMap((page) => page.items.map((item) => item.index))).toEqual([0, 1, 2, 3, 4, 5, 6, 7])
  expect(pages.every((page) => page.usedHeight <= 276)).toBe(true)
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
