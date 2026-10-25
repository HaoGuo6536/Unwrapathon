export interface CalendarFrame {
  completed: number
  month: number
  fill: number
  tear: number
  travel: number
}

function pageCount(count: number): number {
  return Number.isFinite(count) && count >= 1 ? Math.floor(count) : 1
}

// Playback rate: 2 runs the calendar twice as fast as its original timing (user brief,
// 2026-10-24). Raise it to speed the card up further.
const SPEED = 2

function timings(count: number) {
  const markMs = Math.min(1000, 3200 / count) / SPEED
  const transitionMs = count > 1 ? Math.min(600, 1800 / (count - 1)) / SPEED : 0
  return { markMs, transitionMs, total: count * markMs + (count - 1) * transitionMs }
}

export function calendarDuration(count: number): number {
  return timings(pageCount(count)).total
}

/** Constant-memory timeline: mark a page, tear it away, then mark the next page. */
export function calendarFrame(count: number, time: number): CalendarFrame {
  count = pageCount(count)
  const { markMs, transitionMs, total } = timings(count)
  if (time !== Infinity && (!Number.isFinite(time) || time < 0)) time = 0
  if (time === Infinity || time >= total) {
    return { completed: count - 1, month: count - 1, fill: 1, tear: 0, travel: 0 }
  }
  const cycleMs = markMs + transitionMs
  const month = Math.min(count - 1, Math.floor(time / cycleMs))
  const elapsed = time - month * cycleMs
  const fill = Math.min(1, Math.max(0, elapsed / markMs))
  const tear = month < count - 1 && elapsed > markMs
    ? Math.min(1, (elapsed - markMs) / transitionMs) : 0
  return { completed: month, month, fill, tear, travel: Math.min(1, Math.max(0, (tear - .22) / .7)) }
}
