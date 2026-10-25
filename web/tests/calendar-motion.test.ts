import { expect, it } from 'vitest'
import { calendarDuration, calendarFrame } from '../src/visuals/calendar-motion'

const initial = { completed: 0, month: 0, fill: 0, tear: 0, travel: 0 }

it('fills the first month before tearing or moving the base', () => {
  expect(calendarFrame(4, 0)).toEqual(initial)
  expect(calendarFrame(4, 200)).toEqual({ ...initial, fill: .5 })
  expect(calendarFrame(4, 400)).toEqual({ ...initial, fill: 1 })
  const tearing = calendarFrame(4, 460)
  expect(tearing.fill).toBe(1)
  expect(tearing.tear).toBeCloseTo(.2)
  expect(tearing.travel).toBe(0)
  expect(tearing.completed).toBe(0)
})

it('moves only after the tear starts and arrives before filling the next sheet', () => {
  const moving = calendarFrame(4, 550)
  expect(moving.tear).toBeCloseTo(.5)
  expect(moving.travel).toBeCloseTo(.4)
  expect(moving.month).toBe(0)
  expect(moving.fill).toBe(1)
  const arrived = calendarFrame(4, 685)
  expect(arrived.travel).toBe(1)
  expect(arrived.month).toBe(0)
  expect(calendarFrame(4, 700)).toEqual({ completed: 1, month: 1, fill: 0, tear: 0, travel: 0 })
  expect(calendarFrame(4, 900).fill).toBe(.5)
})

it('never tears the final sheet, even when it is completely filled', () => {
  expect(calendarDuration(4)).toBe(2500)
  expect(calendarFrame(4, 2300)).toEqual({ completed: 3, month: 3, fill: .5, tear: 0, travel: 0 })
  for (const time of [2500, 3000, Infinity]) {
    expect(calendarFrame(4, time)).toEqual({ completed: 3, month: 3, fill: 1, tear: 0, travel: 0 })
  }
})

it('fills a single month without any transition', () => {
  expect(calendarDuration(1)).toBe(500)
  expect(calendarFrame(1, 250)).toEqual({ ...initial, fill: .5 })
  expect(calendarFrame(1, 500)).toEqual({ ...initial, fill: 1 })
})

it.each([NaN, -Infinity, -1])('treats invalid or negative time %s as the start', (time) => {
  expect(calendarFrame(4, time)).toEqual(initial)
})

it.each([NaN, Infinity, -Infinity, 0, -4, .5])('sanitizes invalid count %s to one sheet', (count) => {
  expect(calendarDuration(count)).toBe(500)
  expect(calendarFrame(count, 250)).toEqual({ ...initial, fill: .5 })
})

it('uses whole month counts', () => {
  expect(calendarDuration(4.9)).toBe(calendarDuration(4))
  expect(calendarFrame(4.9, Infinity).month).toBe(3)
})

it('keeps the duration bounded and frame values in range for huge counts', () => {
  for (const count of [2, 4, 100, 1_000_000, Number.MAX_VALUE]) {
    const duration = calendarDuration(count)
    expect(duration).toBeGreaterThan(0)
    expect(duration).toBeLessThanOrEqual(2500 + 1e-10)
    for (const time of [0, duration * .1, duration * .5, duration * .99, duration, Infinity]) {
      const frame = calendarFrame(count, time)
      expect(frame.month).toBeGreaterThanOrEqual(0)
      expect(frame.month).toBeLessThanOrEqual(count - 1)
      expect(frame.completed).toBe(frame.month)
      for (const value of [frame.fill, frame.tear, frame.travel]) {
        expect(value).toBeGreaterThanOrEqual(0)
        expect(value).toBeLessThanOrEqual(1)
      }
    }
  }
})
