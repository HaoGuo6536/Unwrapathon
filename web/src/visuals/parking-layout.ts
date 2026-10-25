export interface ParkingLayout {
  count: number
  columns: number
  bands: number
  width: number
  height: number
  slotWidth: number
  slotDepth: number
  aisle: number
  padding: number
  access: number
}
export interface ParkingSlot {
  x: number
  y: number
  width: number
  height: number
  aisleY: number
  direction: -1 | 1
}
export interface ParkingPose {
  x: number
  y: number
  angle: number
  visible: boolean
  parked: boolean
}
export interface ParkingStream {
  first: number
  last: number
  step: 1 | -1
  fromRight: boolean
  row: number
}

/** Constant-size description: every vote has an addressable bay, without a car array. */
export function parkingLayout(votes: unknown): ParkingLayout | null {
  if (typeof votes !== 'number' || !Number.isSafeInteger(votes) || votes < 0) return null
  const slotWidth = 14, slotDepth = 26, aisle = 34, padding = 10, access = 32
  const bandHeight = 2 * slotDepth + aisle
  const targetAspect = 1.35
  const idealBands = Math.sqrt(votes * slotWidth / (2 * bandHeight * targetAspect))
  let columns = 0, bands = 0, bestScore = Infinity
  // A fixed candidate neighborhood balances the shape and avoids almost-empty last rows.
  for (let offset = -2; votes > 0 && offset <= 2; offset++) {
    const candidateBands = Math.max(1, Math.round(idealBands) + offset)
    const candidateColumns = Math.ceil(votes / (2 * candidateBands))
    const actualBands = Math.ceil(votes / (2 * candidateColumns))
    const remaining = votes - (actualBands - 1) * 2 * candidateColumns
    const candidateWidth = 2 * padding + access + candidateColumns * slotWidth
    const candidateHeight = 2 * padding + actualBands * bandHeight - (remaining <= candidateColumns ? slotDepth : 0)
    const waste = (2 * candidateColumns * actualBands - votes) / votes
    const score = Math.abs(Math.log(candidateWidth / candidateHeight / targetAspect)) + waste
    if (score < bestScore) {
      bestScore = score
      columns = candidateColumns
      bands = actualBands
    }
  }
  const lastCount = bands ? votes - (bands - 1) * 2 * columns : 0
  const lastDepth = lastCount > columns ? 2 * slotDepth + aisle : slotDepth + aisle
  return {
    count: votes, columns, bands, slotWidth, slotDepth, aisle, padding, access,
    width: 2 * padding + 2 * access + columns * slotWidth,
    height: 2 * padding + (bands ? (bands - 1) * (2 * slotDepth + aisle) + lastDepth : 0),
  }
}

/** Two independent entrance queues per row; absent queues return null. */
export function parkingStream(layout: ParkingLayout, streamIndex: number): ParkingStream | null {
  if (!Number.isSafeInteger(streamIndex) || streamIndex < 0 || !layout.columns) return null
  const row = Math.floor(streamIndex / 2)
  const start = row * layout.columns
  if (start >= layout.count) return null
  const count = Math.min(layout.columns, layout.count - start)
  const midpoint = start + Math.ceil(count / 2)
  const fromRight = streamIndex % 2 === 1
  if (fromRight && midpoint === start + count) return null
  return fromRight
    ? { first: midpoint, last: start + count - 1, step: 1, fromRight, row }
    : { first: midpoint - 1, last: start, step: -1, fromRight, row }
}

function entryFromRight(layout: ParkingLayout, index: number): boolean {
  const start = Math.floor(index / layout.columns) * layout.columns
  const count = Math.min(layout.columns, layout.count - start)
  return index - start >= Math.ceil(count / 2)
}

export function parkingSlot(layout: ParkingLayout, index: number): ParkingSlot | null {
  if (!Number.isSafeInteger(index) || index < 0 || index >= layout.count) return null
  const band = Math.floor(index / (2 * layout.columns))
  const withinBand = index % (2 * layout.columns)
  const direction = withinBand < layout.columns ? -1 : 1
  const aisleY = layout.padding + band * (2 * layout.slotDepth + layout.aisle) + layout.slotDepth + layout.aisle / 2
  return {
    x: layout.padding + layout.access + (withinBand % layout.columns + .5) * layout.slotWidth,
    y: aisleY + direction * (layout.aisle + layout.slotDepth) / 2,
    width: layout.slotWidth, height: layout.slotDepth, aisleY, direction,
  }
}

export function parkingDuration(count: number): number {
  const layout = parkingLayout(count)
  if (!layout || !layout.count) return 0
  const { headway, speed } = parkingSchedule(layout)
  const radius = layout.aisle / 4
  const nearestPath = layout.padding + layout.access + layout.slotWidth / 2 + layout.slotDepth - radius + radius * Math.PI / 2 + layout.slotDepth / 2
  return (nearestPath + Math.max(0, layout.columns - 1) * headway) / speed + 100
}

function durationForColumns(columns: number): number {
  return Math.min(6000, 1200 + 500 * Math.max(0, columns - 1))
}

/** Shared physical spacing and speed; time compression never changes car separation. */
export function parkingSchedule(layout: ParkingLayout) {
  const width = layout.slotWidth * .68
  const length = Math.min(layout.slotDepth * .78, width * 100 / 60)
  const radius = layout.aisle / 4
  const previousHeadway = length + 2 * width + radius * Math.PI / 2 + layout.slotDepth / 2 + 4
  const headway = 34
  const nearestPath = layout.padding + layout.access + layout.slotWidth / 2 + layout.slotDepth - radius + radius * Math.PI / 2 + layout.slotDepth / 2
  const previousDistance = nearestPath + Math.max(0, layout.columns - 1) * previousHeadway
  return { headway, speed: previousDistance / durationForColumns(layout.columns) * 1.4 }
}

function timingNoise(count: number, seed: number): number {
  let value = Math.imul((count % 2147483647) ^ seed, 0x45d9f3b)
  value = Math.imul(value ^ (value >>> 16), 0x45d9f3b)
  return ((value ^ (value >>> 16)) >>> 0) / 0xffffffff
}

export function parkingDelay(layout: ParkingLayout, index: number): number {
  const row = Math.floor(index / layout.columns)
  const stream = parkingStream(layout, row * 2 + Number(entryFromRight(layout, index)))
  if (!stream || !parkingSlot(layout, index)) return NaN
  const rank = (index - stream.first) * stream.step
  const { headway, speed } = parkingSchedule(layout)
  const rowOffset = timingNoise(layout.count, row * 2 + Number(stream.fromRight) + 7919) * 80
  // Bound jitter in distance too, so even very dense streams keep their physical gap.
  const jitter = timingNoise(layout.count, index + 104729) * Math.min(20, 2 / speed)
  return rowOffset + rank * headway / speed + jitter
}

export function parkingArrival(layout: ParkingLayout, index: number): number {
  const slot = parkingSlot(layout, index)
  if (!slot) return NaN
  const radius = layout.aisle / 4
  const distance = (entryFromRight(layout, index) ? layout.width - slot.x : slot.x) + layout.slotDepth - radius + radius * Math.PI / 2 + layout.slotDepth / 2
  return parkingDelay(layout, index) + distance / parkingSchedule(layout).speed
}

/** Independent entrance streams park midpoint-outward at a common speed. */
export function parkingPose(layout: ParkingLayout, index: number, elapsed: number): ParkingPose | null {
  const slot = parkingSlot(layout, index)
  if (!slot || !Number.isFinite(elapsed)) return null
  const fromRight = entryFromRight(layout, index)
  const finalAngle = slot.direction < 0 ? 0 : fromRight ? -Math.PI : Math.PI
  const local = elapsed - parkingDelay(layout, index)
  if (elapsed >= parkingArrival(layout, index) - 1e-8) return { x: slot.x, y: slot.y, angle: finalAngle, visible: true, parked: true }
  const startX = -layout.slotDepth
  const targetX = fromRight ? layout.width - slot.x : slot.x
  const projectX = (x: number) => fromRight ? layout.width - x : x
  const approachAngle = fromRight ? -Math.PI / 2 : Math.PI / 2
  const laneY = slot.aisleY + slot.direction * layout.aisle / 4
  if (local < 0) return { x: projectX(startX), y: laneY, angle: approachAngle, visible: false, parked: false }
  const radius = layout.aisle / 4
  const horizontal = targetX - radius - startX
  const turnLength = radius * Math.PI / 2
  const distance = local * parkingSchedule(layout).speed
  if (distance <= horizontal) return { x: projectX(startX + distance), y: laneY, angle: approachAngle, visible: true, parked: false }
  if (distance < horizontal + turnLength) {
    const theta = (distance - horizontal) / radius
    return {
      x: projectX(targetX - radius + radius * Math.sin(theta)),
      y: laneY + slot.direction * radius * (1 - Math.cos(theta)),
      angle: approachAngle + slot.direction * (fromRight ? -1 : 1) * theta, visible: true, parked: false,
    }
  }
  return { x: slot.x, y: laneY + slot.direction * (radius + distance - horizontal - turnLength), angle: finalAngle, visible: true, parked: false }
}
