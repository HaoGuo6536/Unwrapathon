import type { RunMeta, TemporalState } from './types'

// Card headline is the observed share, not the gated memory s: at low volume the gate
// freezes (a ≈ 1), so s stays near its first bucket (owner decision 2026-10-22).
export const RECENT_BUCKETS = 7
const FROZEN = /^FALLBACK: temporal gate: memory frozen in ([\d.]+%) of theme-buckets/

export function percent(value: number): string {
  if (!Number.isFinite(value)) return 'n/a'
  if (value > 0 && value < 0.0005) return '<0.1%'
  return `${(value * 100).toFixed(1)}%`
}

export interface RecentShare { share: number; reviews: number | null; buckets: number }

// Mean of the last RECENT_BUCKETS daily shares x = n / N; N = 0 days count as x = 0.
export function recentShare(state: TemporalState): RecentShare | null {
  const x = state.x
  if (!x?.length) return null
  const start = Math.max(0, x.length - RECENT_BUCKETS)
  const recent = x.slice(start).filter(Number.isFinite)
  if (!recent.length) return null
  const reviews = state.n ? state.n.slice(start).reduce((sum, count) => sum + (Number.isFinite(count) ? count : 0), 0) : null
  return { share: recent.reduce((sum, value) => sum + value, 0) / recent.length, reviews, buckets: x.length - start }
}

// The percentage from the run's frozen-memory FALLBACK, or null when the gate was not frozen.
export function frozenGate(meta: RunMeta | null): string | null {
  for (const message of meta?.fallbacks ?? []) {
    const match = FROZEN.exec(message)
    if (match) return match[1]
  }
  return null
}

export function bucketUnit(seconds: number | null | undefined): string {
  return seconds === 86400 ? 'day' : 'bucket'
}

export function bucketDates(origin: number | null | undefined, seconds: number | null | undefined, buckets: number): [string, string] | undefined {
  if (origin == null || !seconds || buckets < 1 || !Number.isFinite(origin)) return undefined
  const date = (bucket: number) => new Date((origin + bucket * seconds) * 1000)
    .toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })
  return [date(0), date(buckets - 1)]
}
