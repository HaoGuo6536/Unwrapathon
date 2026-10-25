import type { TemporalState } from './types'

// Card headline is the observed share; the line is the smoothed share (EMA).
export const RECENT_BUCKETS = 7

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

// Trailing mean over the last `window` buckets (fewer at the start), for a smoothed count line.
export function rollingMean(values: number[], window = RECENT_BUCKETS): number[] {
  return values.map((_, i) => {
    const slice = values.slice(Math.max(0, i - window + 1), i + 1).filter(Number.isFinite)
    return slice.length ? slice.reduce((sum, value) => sum + value, 0) / slice.length : NaN
  })
}

export function bucketUnit(seconds: number | null | undefined): string {
  return seconds === 86400 ? 'day' : 'bucket'
}

export function bucketDates(origin: number | null | undefined, seconds: number | null | undefined, buckets: number): [string, string] | undefined {
  const date = bucketLabel(origin, seconds)
  if (!date || buckets < 1) return undefined
  return [date(0), date(buckets - 1)]
}
// One bucket's start date, for a chart's hover readout.
export function bucketLabel(origin: number | null | undefined, seconds: number | null | undefined): ((bucket: number) => string) | undefined {
  if (origin == null || !seconds || !Number.isFinite(origin)) return undefined
  return (bucket) => new Date((origin + bucket * seconds) * 1000)
    .toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })
}

// A round axis top for counts: three equal steps of 1, 2 or 5 times a power of ten.
export function chartCeiling(max: number) {
  if (max <= 3) return 3
  const step = 10 ** Math.floor(Math.log10(max / 3))
  const unit = [1, 2, 5, 10].find(value => value * step * 3 >= max) ?? 10
  return unit * step * 3
}

export type Tone = 'bad' | 'good' | 'mixed'
export interface TopicTone { tone: Tone; share: number; rated: number }
// A topic is bad or good when at least 60% of its rated reviews are negative or positive (the
// pipeline's own majority cut, themes/polarity.py); anything else, or no ratings, is mixed.
export function topicTone(counts: Partial<Record<'positive' | 'neutral' | 'negative' | 'unrated', number>> | undefined): TopicTone {
  const positive = counts?.positive ?? 0, negative = counts?.negative ?? 0
  const rated = positive + negative + (counts?.neutral ?? 0)
  if (!rated) return { tone: 'mixed', share: 0, rated }
  if (negative / rated >= .6) return { tone: 'bad', share: negative / rated, rated }
  if (positive / rated >= .6) return { tone: 'good', share: positive / rated, rated }
  return { tone: 'mixed', share: Math.max(positive, negative) / rated, rated }
}
