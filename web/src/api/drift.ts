import type { RunMeta, Theme } from './types'

// Each theme is read out at its own latest scored bucket, so name that bucket's date.
export function shiftingText(drift: Theme['drift'], meta: RunMeta | null): string {
  const origin = meta?.bucket_origin, seconds = meta?.bucket_seconds
  if (typeof drift?.bucket !== 'number' || origin == null || !seconds) return 'Shifting'
  return `Shifting · as of ${new Date((origin + drift.bucket * seconds) * 1000).toISOString().slice(0, 10)}`
}
