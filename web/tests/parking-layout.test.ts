import { describe, expect, it } from 'vitest'
import { parkingArrival, parkingDelay, parkingDuration, parkingLayout, parkingPose, parkingStream, parkingSlot } from '../src/visuals/parking-layout'

describe('procedural parking lot', () => {
  it('distinguishes a known empty lot from missing or invalid counts', () => {
    for (const value of [undefined, null, '', '1', -1, .5, NaN, Infinity, Number.MAX_SAFE_INTEGER + 1]) expect(parkingLayout(value)).toBeNull()
    const empty = parkingLayout(0)!
    expect(empty.count).toBe(0)
    expect(empty.bands).toBe(0)
    expect(parkingSlot(empty, 0)).toBeNull()
    expect(parkingDuration(0)).toBe(0)
    expect(parkingLayout(1)!.columns).toBe(1)
    expect(parkingLayout(1)!.height).toBeLessThan(100)
    expect(parkingDuration(1)).toBeLessThan(1000)
    expect(parkingDuration(43)).toBeGreaterThan(2400)
    expect(parkingDuration(43)).toBeLessThan(3000)
  })

  it.each([1, 2, 3, 17, 400, 401, 10000])('gives all %i votes distinct, nonoverlapping bays inside the lot', count => {
    const lot = parkingLayout(count)!
    expect(lot.count).toBe(count)
    const positions = new Set<string>()
    const rows = new Map<number, { left: number, right: number }[]>()
    for (let index = 0; index < count; index++) {
      const bay = parkingSlot(lot, index)!
      expect(Object.values(bay).every(Number.isFinite)).toBe(true)
      const left = bay.x - bay.width / 2, right = bay.x + bay.width / 2
      expect(left).toBeGreaterThanOrEqual(lot.padding + lot.access)
      expect(right).toBeLessThanOrEqual(lot.width - lot.padding)
      expect(bay.y - bay.height / 2).toBeGreaterThanOrEqual(lot.padding)
      expect(bay.y + bay.height / 2).toBeLessThanOrEqual(lot.height - lot.padding)
      expect(Math.abs(bay.y - bay.aisleY)).toBeGreaterThan(bay.height / 2)
      positions.add(`${bay.x},${bay.y}`)
      const row = rows.get(bay.y) ?? []
      row.push({ left, right })
      rows.set(bay.y, row)
    }
    expect(positions.size).toBe(count)
    for (const row of rows.values()) {
      row.sort((a, b) => a.left - b.left)
      for (let i = 1; i < row.length; i++) expect(row[i].left).toBeGreaterThanOrEqual(row[i - 1].right)
    }
    const rowCenters = [...rows.keys()].sort((a, b) => a - b)
    for (let i = 1; i < rowCenters.length; i++) expect(rowCenters[i] - rowCenters[i - 1]).toBeGreaterThanOrEqual(lot.slotDepth)
    expect(parkingSlot(lot, count)).toBeNull()
    expect(parkingSlot(lot, -1)).toBeNull()
    expect(parkingSlot(lot, .5)).toBeNull()
  })

  it('keeps maximum safe counts finite without constructing a car collection', () => {
    const lot = parkingLayout(Number.MAX_SAFE_INTEGER)!
    expect(Object.values(lot).every(Number.isFinite)).toBe(true)
    expect(parkingSlot(lot, lot.count - 1)).not.toBeNull()
    expect(Object.values(lot).some(Array.isArray)).toBe(false)
  })

  it('balances 43 cars across four rows without an orphan last car', () => {
    const lot = parkingLayout(43)!
    const rows = new Map<number, number>()
    for (let index = 0; index < lot.count; index++) {
      const { y } = parkingSlot(lot, index)!
      rows.set(y, (rows.get(y) ?? 0) + 1)
    }
    expect(rows.size).toBe(4)
    expect(Math.min(...rows.values())).toBeGreaterThanOrEqual(10)
    expect(lot.width / lot.height).toBeGreaterThan(1)
    expect(lot.width / lot.height).toBeLessThan(1.6)
  })

  it.each([1, 17, 401, 10000])('arrives smoothly at assigned bays within six seconds for %i cars', count => {
    const lot = parkingLayout(count)!
    const duration = parkingDuration(count)
    expect(duration).toBeLessThanOrEqual(6000)
    expect(parkingArrival(lot, 0)).toBeLessThanOrEqual(duration)
    for (const index of new Set([0, Math.floor(count / 2), count - 1])) {
      const bay = parkingSlot(lot, index)!
      const delay = parkingDelay(lot, index)
      const travel = parkingArrival(lot, index) - delay
      expect(parkingPose(lot, index, delay - 1)!.visible).toBe(false)
      const first = parkingPose(lot, index, delay)!
      const fromRight = first.x > lot.width
      if (!fromRight) expect(first.x).toBeLessThan(0)
      else expect(first.x).toBeGreaterThan(lot.width)
      expect(first.angle).toBe(fromRight ? -Math.PI / 2 : Math.PI / 2)
      let previous = first
      for (let step = 1; step <= 4000; step++) {
        const pose = parkingPose(lot, index, delay + step * travel / 4000)!
        expect([pose.x, pose.y, pose.angle].every(Number.isFinite)).toBe(true)
        expect((pose.x - previous.x) * (fromRight ? -1 : 1)).toBeGreaterThanOrEqual(-1e-8)
        expect(Math.hypot(pose.x - previous.x, pose.y - previous.y)).toBeLessThan((lot.width + lot.height) / 100)
        expect(Math.abs(pose.angle - previous.angle)).toBeLessThan(.5)
        previous = pose
      }
      expect(previous.x).toBeCloseTo(bay.x)
      expect(previous.y).toBeCloseTo(bay.y)
      expect(previous.angle).toBe(bay.direction < 0 ? 0 : fromRight ? -Math.PI : Math.PI)
      expect(previous.parked).toBe(true)
      expect(parkingPose(lot, index, duration + 1)!.parked).toBe(true)
    }
    expect(parkingPose(lot, count, 0)).toBeNull()
    expect(parkingPose(lot, 0, NaN)).toBeNull()
  })

  it.each([2, 3, 5, 7, 17, 42, 43, 44, 101, 401])('starts every entrance nearly together and avoids moving/parked collisions for %i cars', count => {
    const lot = parkingLayout(count)!
    for (let streamIndex = 0; streamIndex < 2 * Math.ceil(count / lot.columns); streamIndex++) {
      const row = parkingStream(lot, streamIndex)
      if (!row) continue
      const first = row.first
      const delay = parkingDelay(lot, first)
      expect(delay).toBeGreaterThanOrEqual(0)
      expect(delay).toBeLessThanOrEqual(100)
      expect(parkingDelay(parkingLayout(count)!, first)).toBe(delay)
      expect(parkingPose(lot, first, delay)!.visible).toBe(true)
      expect((parkingPose(lot, first, delay + 1)!.x - parkingPose(lot, first, delay)!.x) * (row.fromRight ? -1 : 1)).toBeGreaterThan(0)
      for (let index = first; index !== row.last; index += row.step) expect(parkingDelay(lot, index + row.step)).toBeGreaterThan(parkingDelay(lot, index))
    }
    const halfWidth = lot.slotWidth * .68 / 2
    const halfLength = Math.min(lot.slotDepth * .78, halfWidth * 2 * 100 / 60) / 2
    // Separating-axis test on the actual oriented car rectangles, including parked cars.
    const duration = parkingDuration(count)
    for (let index = 0; index < count; index++) expect(parkingArrival(lot, index)).toBeLessThanOrEqual(duration)
    for (let time = 0; time <= duration + 10; time += 5) {
      const cars = Array.from({ length: count }, (_, index) => {
        const p = parkingPose(lot, index, time)!
        const c = Math.cos(p.angle), s = Math.sin(p.angle)
        return { ...p, index, ux: c, uy: s, vx: -s, vy: c }
      }).filter(p => p.visible)
      for (let i = 0; i < cars.length; i++) for (let j = i + 1; j < cars.length; j++) {
        const a = cars[i], b = cars[j]
        const dx = b.x - a.x, dy = b.y - a.y
        if (Math.abs(dx) > 2 * (halfWidth + halfLength) || Math.abs(dy) > 2 * (halfWidth + halfLength)) continue
        const separated = [[a.ux, a.uy], [a.vx, a.vy], [b.ux, b.uy], [b.vx, b.vy]].some(([x, y]) => {
          const radiusA = halfWidth * Math.abs(a.ux * x + a.uy * y) + halfLength * Math.abs(a.vx * x + a.vy * y)
          const radiusB = halfWidth * Math.abs(b.ux * x + b.uy * y) + halfLength * Math.abs(b.vx * x + b.vy * y)
          return Math.abs(dx * x + dy * y) >= radiusA + radiusB - 1e-8
        })
        if (!separated) throw new Error(`Cars ${a.index} and ${b.index} overlap at ${time}ms for count ${count}`)
      }
    }
  })

  it('serves each row from both entrances with disjoint midpoint-outward queues', () => {
    const lot = parkingLayout(43)!
    const seen = new Set<number>()
    for (let rowIndex = 0; rowIndex < Math.ceil(lot.count / lot.columns); rowIndex++) {
      for (const side of [0, 1]) {
        const stream = parkingStream(lot, rowIndex * 2 + side)!
        expect(stream.row).toBe(rowIndex)
        expect(stream.fromRight).toBe(side === 1)
        expect(stream.step).toBe(side ? 1 : -1)
        const first = parkingSlot(lot, stream.first)!
        const last = parkingSlot(lot, stream.last)!
        expect((last.x - first.x) * stream.step).toBeGreaterThanOrEqual(0)
        for (let index = stream.first; ; index += stream.step) {
          expect(seen.has(index)).toBe(false)
          seen.add(index)
          if (index === stream.last) break
        }
      }
    }
    expect(seen.size).toBe(43)
    expect(parkingStream(lot, 8)).toBeNull()
    expect(parkingStream(lot, -1)).toBeNull()
    expect(parkingStream(lot, .5)).toBeNull()
    expect(parkingStream(parkingLayout(0)!, 0)).toBeNull()
    expect(parkingStream(parkingLayout(1)!, 1)).toBeNull()
    const rightBay = parkingSlot(lot, lot.columns)!
    expect(lot.width - rightBay.x - (lot.columns - .5) * lot.slotWidth).toBe(lot.padding + lot.access)
  })
})
