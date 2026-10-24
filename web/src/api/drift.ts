import type { RunMeta, Theme } from './types'

// Each theme is read out at its own latest scored bucket, so name that bucket's date.
export function shiftingText(drift: Theme['drift'], meta: RunMeta | null): string {
  const origin = meta?.bucket_origin, seconds = meta?.bucket_seconds
  if (typeof drift?.bucket !== 'number' || origin == null || !seconds) return 'Shifting'
  return `Shifting · as of ${new Date((origin + drift.bucket * seconds) * 1000).toISOString().slice(0, 10)}`
}

// Quotes come only from a theme's tighter three quarters; say what that set aside.
export function looseText(drift: Theme['drift']): string | null {
  const day = drift?.day_blocks, loose = drift?.loose_blocks
  if (typeof day !== 'number' || typeof loose !== 'number') return null
  if (!drift?.quotes?.length) {
    return day > 0 && loose === day
      ? `All ${day} passages from that day are among this theme's least typical quarter, so none is quoted. This may be new content attaching to the theme, or loose membership.`
      : 'No passage from that day could be quoted.'
  }
  if (!loose) return null
  const setAside = `${loose} of ${day} passages from that day are among this theme's least typical quarter and are not quoted.`
  return 2 * loose >= day
    ? `${setAside} Most of that day is loosely attached, so these quotes may not be what moved the flag.`
    : setAside
}
