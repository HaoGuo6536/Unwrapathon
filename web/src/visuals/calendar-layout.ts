export const HOURS_PER_DAY = 12
export const MONTHS = [
  { name: 'January', days: 31 }, { name: 'February', days: 29 },
  { name: 'March', days: 31 }, { name: 'April', days: 30 },
  { name: 'May', days: 31 }, { name: 'June', days: 30 },
  { name: 'July', days: 31 }, { name: 'August', days: 31 },
  { name: 'September', days: 30 }, { name: 'October', days: 31 },
  { name: 'November', days: 30 }, { name: 'December', days: 31 },
] as const
const HOURS_PER_CYCLE = 366 * HOURS_PER_DAY

export interface CalendarLayout {
  hours: number
  completeDays: number
  remainderHours: number
  count: number
  side: number
}

export interface CalendarPage {
  /** One-based page ordinal, continuing after December. */
  month: number
  name: string
  days: number
  completeDays: number
  /** Fraction of the next day; zero means no partial mark. */
  partialDay: number
}

export interface CalendarSlot { x: number; y: number; size: number }

export function calendarLayout(hours: unknown): CalendarLayout | null {
  if (typeof hours !== 'number' || !Number.isFinite(hours) || hours <= 0) return null
  const remainderHours = hours % HOURS_PER_DAY
  let cycleHours = hours % HOURS_PER_CYCLE
  let count = Math.round((hours - cycleHours) / HOURS_PER_CYCLE) * MONTHS.length
  for (const month of MONTHS) {
    if (cycleHours <= 0) break
    count++
    cycleHours -= month.days * HOURS_PER_DAY
  }
  count = Math.max(1, count)
  return {
    hours,
    // Subtract first: division can round a value just below a day up to an integer.
    completeDays: Math.round((hours - remainderHours) / HOURS_PER_DAY),
    remainderHours,
    count,
    side: Math.ceil(Math.sqrt(count)),
  }
}

function validIndex(layout: CalendarLayout, index: number): boolean {
  return Number.isSafeInteger(index) && index >= 0 && index < layout.count
}

/** Read one page without allocating a collection proportional to the input. */
export function calendarPage(layout: CalendarLayout, index: number): CalendarPage | null {
  if (!validIndex(layout, index)) return null
  const monthIndex = index % MONTHS.length
  const month = MONTHS[monthIndex]
  let startHours = Math.floor(index / MONTHS.length) * HOURS_PER_CYCLE
  for (let i = 0; i < monthIndex; i++) startHours += MONTHS[i].days * HOURS_PER_DAY
  const hours = Math.min(month.days * HOURS_PER_DAY, Math.max(0, layout.hours - startHours))
  const remainderHours = hours % HOURS_PER_DAY
  const completeDays = Math.round((hours - remainderHours) / HOURS_PER_DAY)
  return {
    month: index + 1,
    name: month.name,
    days: month.days,
    completeDays,
    partialDay: remainderHours / HOURS_PER_DAY,
  }
}

/** Row-major square tiles inside the centered 456px square of a 600×500 stage. */
export function calendarSlot(layout: CalendarLayout, index: number): CalendarSlot | null {
  if (!validIndex(layout, index)) return null
  // A gap is 6% of a tile, so all grid sizes retain the same proportions.
  const size = 456 / (layout.side + (layout.side - 1) * .06)
  const stride = size * 1.06
  return { x: 72 + (index % layout.side) * stride, y: 22 + Math.floor(index / layout.side) * stride, size }
}
