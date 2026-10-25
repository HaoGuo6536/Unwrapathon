import type { BuildJob } from './api/types'

// UTC calendar days as ISO strings (YYYY-MM-DD): the hub's end_date and the pipeline's date
// filter count days the same way.
const DAY = 86400000
export const toDay = (ms: number) => new Date(ms).toISOString().slice(0, 10)
export const dayMs = (day: string) => Date.parse(`${day}T00:00:00Z`)
export const todayUtc = () => toDay(Date.now())
export const shiftDay = (day: string, days: number) => toDay(dayMs(day) + days * DAY)
export const spanDays = (start: string, end: string) => Math.round((dayMs(end) - dayMs(start)) / DAY) + 1
export const formatDay = (day: string, options: Intl.DateTimeFormatOptions) => new Date(dayMs(day)).toLocaleDateString('en-US', { timeZone: 'UTC', ...options })
export function rangeText(start: string, end: string) {
  const sameYear = start.slice(0, 4) === end.slice(0, 4)
  return `${formatDay(start, { month: 'short', day: 'numeric', ...(sameYear ? {} : { year: 'numeric' }) })} – ${formatDay(end, { month: 'short', day: 'numeric', year: 'numeric' })}`
}
// The days a build asked for: its end date (or the day it started) and the days counted back from it.
export function requestRange(job: BuildJob): [string, string] {
  const end = job.request.end_date ?? toDay(job.started_at * 1000)
  return [shiftDay(end, 1 - job.request.days), end]
}
