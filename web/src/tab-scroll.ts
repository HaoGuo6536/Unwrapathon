import { useEffect } from 'react'

// Scrolling past the end of one dataset tab carries on into the next (user brief, 2026-10-25):
// down from Overview's bottom to Unwrapped's first page, down from Unwrapped's last page to
// Topics, and back up the same way. Only a fresh gesture that starts at an edge moves on (one
// that reaches the edge mid-scroll stops there), and the rest of that gesture is swallowed,
// so a trackpad's coast never runs on through the tab it arrives at.
export const TAB_ORDER = ['/overview', '/unwrapped', '/topics']
export type Entry = 'start' | 'end'
// A wheel gesture ends after this long without a wheel event.
export const GESTURE_GAP_MS = 250

let entry: { path: string; at: Entry; time: number } | null = null
let lastWheel = 0
function swallow(event: WheelEvent) {
  const now = performance.now()
  if (now - lastWheel > GESTURE_GAP_MS) { window.removeEventListener('wheel', swallow, true); return }
  lastWheel = now
  event.preventDefault()
  event.stopImmediatePropagation()
}

// Move to the tab before or after `from`; false when there is none that way.
export function continueTab(from: string, direction: number): boolean {
  const next = TAB_ORDER[TAB_ORDER.indexOf(from) + Math.sign(direction)]
  if (!TAB_ORDER.includes(from) || !next) return false
  entry = { path: next, at: direction > 0 ? 'start' : 'end', time: performance.now() }
  lastWheel = performance.now()
  window.removeEventListener('wheel', swallow, true)
  window.addEventListener('wheel', swallow, { capture: true, passive: false })
  window.location.hash = next
  return true
}

// Where a tab just reached by scrolling should open: its start going down, its end going up.
// Read once, within a few seconds (a tab may mount only after its data loads).
export function takeEntry(path: string): Entry | null {
  if (!entry || entry.path !== path || performance.now() - entry.time > 4000) return null
  const { at } = entry
  entry = null
  return at
}

// True when the wheel is the business of something other than the page: a box that scrolls
// on its own (even at its end, so reading to the last review never changes tab), the header
// and its dataset list, or a region marked data-tab-scroll="stay" (the Overview's reviews).
function ownedInside(target: EventTarget | null): boolean {
  for (let node = target instanceof Element ? target : null; node && node !== document.body; node = node.parentElement) {
    if (node.matches('.site-header, dialog, [data-tab-scroll="stay"]')) return true
    if (node.scrollHeight > node.clientHeight + 1 && /(auto|scroll)/.test(getComputedStyle(node).overflowY)) return true
  }
  return false
}

// For a tab that scrolls as an ordinary page: a gesture that starts at its top or bottom and
// pushes on past it moves to the neighbouring tab. Views that page themselves (the deck, the
// topic track) handle their own wheel and mark it handled; pass enabled = false while one shows.
export function usePageEdges(path: string, enabled = true) {
  useEffect(() => {
    if (!enabled) return
    let last = -Infinity, fromTop = false, fromBottom = false
    function onWheel(event: WheelEvent) {
      if (event.defaultPrevented || event.ctrlKey || Math.abs(event.deltaX) >= Math.abs(event.deltaY)) return
      if (ownedInside(event.target)) return
      const now = performance.now(), root = document.documentElement
      const atTop = window.scrollY <= 1, atBottom = window.scrollY + window.innerHeight >= root.scrollHeight - 2
      if (now - last > GESTURE_GAP_MS) { fromTop = atTop; fromBottom = atBottom }
      last = now
      const down = event.deltaY > 0
      if (!(down ? fromBottom && atBottom : fromTop && atTop)) return
      if (continueTab(path, down ? 1 : -1)) event.preventDefault()
    }
    window.addEventListener('wheel', onWheel, { passive: false })
    return () => window.removeEventListener('wheel', onWheel)
  }, [path, enabled])
}
