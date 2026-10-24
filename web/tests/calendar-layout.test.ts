import { expect, it } from 'vitest'
import { calendarLayout, calendarPage, calendarSlot, MONTHS, HOURS_PER_DAY } from '../src/visuals/calendar-layout'

it('uses twelve-hour days and the repeating leap-year month lengths', () => {
  expect(HOURS_PER_DAY).toBe(12)
  expect(MONTHS.map(month => month.days)).toEqual([31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
  expect(MONTHS.map(month => month.name)).toEqual(['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'])
  expect(calendarLayout(12)).toEqual({ hours: 12, completeDays: 1, remainderHours: 0, count: 1, side: 1 })
})

it.each([[372, 1, 'January', 31], [720, 2, 'February', 29], [1092, 3, 'March', 31], [1452, 4, 'April', 30], [4392, 12, 'December', 31]] as const)('ends %ih exactly on page %i without an empty next page', (hours, count, name, days) => {
  const layout = calendarLayout(hours)!
  expect(layout.count).toBe(count)
  expect(calendarPage(layout, count - 1)).toEqual({ month: count, name, days, completeDays: days, partialDay: 0 })
  const next = calendarLayout(hours + 1e-9)!
  expect(next.count).toBe(count + 1)
  expect(calendarPage(next, count)!.completeDays).toBe(0)
  expect(calendarPage(next, count)!.partialDay).toBeGreaterThan(0)
})

it('shows 120 days as April 29, since January through March contain 91 days', () => {
  expect(calendarPage(calendarLayout(1440)!, 3)).toEqual({ month: 4, name: 'April', days: 30, completeDays: 29, partialDay: 0 })
})

it('repeats January after December with no invented year', () => {
  const layout = calendarLayout(4392 + 6)!
  expect(layout.count).toBe(13)
  expect(calendarPage(layout, 12)).toEqual({ month: 13, name: 'January', days: 31, completeDays: 0, partialDay: .5 })
  expect(calendarLayout(4392 * 2)!.count).toBe(24)
})

it('preserves fractions instead of promoting them to complete circles', () => {
  for (const hours of [.25, 11.999, 12.25, 371.999, 372 + 1e-9, 378, 4392 + .25]) {
    const layout = calendarLayout(hours)!
    const pages = Array.from({ length: layout.count }, (_, i) => calendarPage(layout, i)!)
    expect(pages.reduce((sum, page) => sum + page.completeDays, 0)).toBe(Math.floor(hours / 12))
    expect(pages.reduce((sum, page) => sum + page.completeDays + page.partialDay, 0)).toBeCloseTo(hours / 12, 10)
    expect(pages.at(-1)!.partialDay).toBeGreaterThan(0)
    expect(pages.at(-1)!.partialDay).toBeLessThan(1)
  }
  const layout = calendarLayout(372 - 2 ** -44)!
  expect(layout.completeDays).toBe(30)
  expect(calendarPage(layout, 0)!.completeDays).toBe(30)
  expect(calendarPage(layout, 0)!.partialDay).toBeLessThan(1)
})

it.each([[1452, 4, 2], [1452 + .001, 5, 3], [3288, 9, 3], [3288 + .001, 10, 4]])('fits %ih into %i pages with grid side %i', (hours, count, side) => {
  const layout = calendarLayout(hours)!
  expect(layout.count).toBe(count)
  expect(layout.side).toBe(side)
})

it.each([undefined, null, '', '12', true, {}, [], 0, -0, -12, NaN, Infinity, -Infinity])('rejects invalid hours %s', (hours) => {
  expect(calendarLayout(hours)).toBeNull()
})

it('handles huge positive finite values without allocating page arrays', () => {
  expect(calendarLayout(Number.MIN_VALUE)!.count).toBe(1)
  const huge = calendarLayout(Number.MAX_VALUE)!
  expect(Number.isFinite(huge.count)).toBe(true)
  expect(Object.keys(huge)).toHaveLength(5)
  expect(calendarPage(huge, 0)).toEqual({ month: 1, name: 'January', days: 31, completeDays: 31, partialDay: 0 })
  expect(calendarSlot(huge, 0)!.size).toBeGreaterThan(0)
  const millionCycles = calendarLayout(4392 * 1_000_000 + 378)!
  expect(millionCycles.count).toBe(12_000_002)
  expect(calendarPage(millionCycles, 12_000_001)).toEqual({ month: 12_000_002, name: 'February', days: 29, completeDays: 0, partialDay: .5 })
})

it('places pages left to right then top to bottom, with proportional gaps', () => {
  const layout = calendarLayout(1452 + 1)!
  const first = calendarSlot(layout, 0)!
  const second = calendarSlot(layout, 1)!
  const nextRow = calendarSlot(layout, 3)!
  expect(first.x).toBe(72)
  expect(first.y).toBe(22)
  expect(second.y).toBe(first.y)
  expect(second.x - first.x - first.size).toBeCloseTo(first.size * .06)
  expect(nextRow.x).toBe(first.x)
  expect(nextRow.y - first.y).toBeCloseTo(second.x - first.x)
})

it('keeps every tile inside the centered square', () => {
  for (const hours of [12, 378, 1452, 1453, 3288, 3289, 43920]) {
    const layout = calendarLayout(hours)!
    for (let index = 0; index < layout.count; index++) {
      const slot = calendarSlot(layout, index)!
      expect(slot.x).toBeGreaterThanOrEqual(72)
      expect(slot.y).toBeGreaterThanOrEqual(22)
      expect(slot.x + slot.size).toBeLessThanOrEqual(528 + 1e-10)
      expect(slot.y + slot.size).toBeLessThanOrEqual(478 + 1e-10)
    }
  }
})

it.each([-1, .5, 2, NaN, Infinity, Number.MAX_SAFE_INTEGER + 1])('returns null for invalid page and slot index %s', (index) => {
  const layout = calendarLayout(720)!
  expect(calendarPage(layout, index)).toBeNull()
  expect(calendarSlot(layout, index)).toBeNull()
})
