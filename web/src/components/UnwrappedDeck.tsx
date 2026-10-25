import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import type { RunMeta, UnwrappedData } from '../api/types'
import { AskBox } from './AskBox'
import { UnwrappedCard } from './UnwrappedCard'
import { YarnProgress } from './YarnProgress'
import { reducedMotion } from '../motion'
import { cardTitle } from '../presentation'
import { continueTab, takeEntry } from '../tab-scroll'

export const ASK_PAGE = 'Ask the reviews'
// True while an element between the wheel's target and the deck can still scroll that way,
// so a long answer on the Ask page scrolls itself before the deck turns the page.
function scrollsInside(target: EventTarget | null, stop: Element, delta: number): boolean {
  for (let node = target instanceof Element ? target : null; node && node !== stop; node = node.parentElement) {
    if (node.scrollHeight <= node.clientHeight + 1 || !/(auto|scroll)/.test(getComputedStyle(node).overflowY)) continue
    // A review owns its scroll gesture even at either edge; reaching its last line must
    // not unexpectedly turn the card. CSS contains native wheel/touch overscroll too.
    if (node.closest('.evidence, .ransom-note')) return true
    if (delta < 0 ? node.scrollTop > 0 : node.scrollTop + node.clientHeight < node.scrollHeight - 1) return true
  }
  return false
}

// One full-screen page per card, then the Ask page, side by side on a track that scrolls
// sideways. A wheel or trackpad gesture turns one page; arrow keys, swipes and the yarn
// checkpoints move too. Nothing scrolls up and down here; past either end the wheel carries
// on into Overview or Topics (tab-scroll.ts).
export function UnwrappedDeck({ data, meta }: { data: UnwrappedData; meta: RunMeta | null }) {
  const track = useRef<HTMLDivElement>(null), deck = useRef<HTMLElement>(null)
  // Withheld means the artifact has no publishable insight. Omit the entire slide and
  // its progress stop, retaining all non-withheld verdicts (including failures).
  const cards = useMemo(() => data.cards.filter((card) => !card.withheld), [data.cards])
  const titles = useMemo(() => [...cards.map((card, i) => `Card ${i + 1}: ${cardTitle(card, data.window)}`), ASK_PAGE], [cards, data.window])
  const pages = cards.length + 1
  const [index, setIndex] = useState(0)
  const [seen, setSeen] = useState(() => new Set([0]))
  // The page scrolling in: it plays while still only partly on screen, before it becomes `index`.
  const [entering, setEntering] = useState<number | null>(null)
  const current = useRef(0), width = useRef(0)
  // The page a jump is heading for, and a fallback in case its scroll never lands exactly.
  const heading = useRef<number | null>(null), fallback = useRef(0)
  const select = useCallback((next: number) => {
    current.current = next
    setIndex(next)
  }, [])
  // A page's shapes play the first time it arrives, which is as it scrolls in: the entrance
  // runs alongside the sideways scroll instead of waiting for it to settle.
  const arrive = useCallback((page: number) => {
    heading.current = null
    window.clearTimeout(fallback.current)
    setEntering(page)
    setSeen((previous) => previous.has(page) ? previous : new Set(previous).add(page))
  }, [])
  const go = useCallback((target: number) => {
    const next = Math.max(0, Math.min(pages - 1, target)), element = track.current
    select(next)
    const pageWidth = width.current || element?.clientWidth || 0
    const moving = !!element && !!pageWidth && Math.abs(element.scrollLeft - next * pageWidth) > 1
    element?.scrollTo?.({ left: next * pageWidth, behavior: reducedMotion() ? 'auto' : 'smooth' })
    if (!moving) return arrive(next)
    heading.current = next
    window.clearTimeout(fallback.current)
    fallback.current = window.setTimeout(() => arrive(next), 900)
  }, [pages, select, arrive])
  useEffect(() => () => window.clearTimeout(fallback.current), [])
  function onScroll() {
    const element = track.current, pageWidth = width.current || element?.clientWidth
    if (!element || !pageWidth) return
    // A resize can emit scroll before ResizeObserver restores the current page. Never
    // divide a new scroll offset by the old width (which can select a nonexistent page).
    if (width.current && element.clientWidth !== width.current) return
    const exact = element.scrollLeft / pageWidth, next = Math.max(0, Math.min(pages - 1, Math.round(exact)))
    const from = current.current
    if (next !== from) select(next)
    // A page arrives once a quarter of it shows. Pages passed on the way to a jump's target
    // do not count as arrived.
    for (const page of new Set([Math.floor(exact), Math.ceil(exact), next])) {
      if (page < 0 || page >= pages || Math.abs(exact - page) >= 0.75) continue
      if ((page !== from || Math.abs(exact - page) < 0.005) && (heading.current === null || heading.current === page)) arrive(page)
    }
  }
  useEffect(() => {
    const element = deck.current
    if (!element) return
    let last = 0, armed = true
    // One page per gesture: the wheel re-arms after a short pause, so a trackpad's long
    // inertial stream still turns a single page.
    function onWheel(event: WheelEvent) {
      if (event.ctrlKey || Math.abs(event.deltaX) >= Math.abs(event.deltaY)) return
      if (scrollsInside(event.target, element!, event.deltaY)) return
      event.preventDefault()
      const now = performance.now()
      if (now - last > 240) armed = true
      last = now
      if (!armed || Math.abs(event.deltaY) < 2) return
      armed = false
      // Past the first or last page the scroll carries on into the tab before or after.
      const target = current.current + Math.sign(event.deltaY)
      if (target < 0 || target >= pages) continueTab('/unwrapped', event.deltaY)
      else go(target)
    }
    element.addEventListener('wheel', onWheel, { passive: false })
    return () => element.removeEventListener('wheel', onWheel)
  }, [go, pages])
  // Reached by scrolling out of Overview the deck opens on its first page; up out of Topics,
  // on its last. The deck stays mounted while hidden, so this runs on every arrival, a frame
  // after the hash change has shown it again.
  useEffect(() => {
    function enter() {
      const at = window.location.hash === '#/unwrapped' ? takeEntry('/unwrapped') : null
      if (!at) return
      const page = at === 'start' ? 0 : pages - 1
      requestAnimationFrame(() => {
        select(page)
        arrive(page)
        if (track.current) track.current.scrollLeft = page * track.current.clientWidth
      })
    }
    enter()
    window.addEventListener('hashchange', enter)
    return () => window.removeEventListener('hashchange', enter)
  }, [pages, select, arrive])
  useEffect(() => {
    const element = track.current
    if (!element || typeof ResizeObserver !== 'function') return
    const observer = new ResizeObserver(() => {
      width.current = element.clientWidth
      element.scrollLeft = current.current * element.clientWidth
    })
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  function onKeyDown(event: KeyboardEvent) {
    const target = event.target as HTMLElement
    if (target.closest('input, textarea, select, [contenteditable="true"]')) return
    if (target.closest('.evidence, .ransom-note') && ['PageDown', 'PageUp', 'Home', 'End'].includes(event.key)) return
    const step = { ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1 }[event.key]
    if (step || event.key === 'Home' || event.key === 'End') {
      event.preventDefault()
      go(event.key === 'Home' ? 0 : event.key === 'End' ? pages - 1 : current.current + step!)
    }
  }
  // Even a dataset with no eligible recap cards keeps its useful Ask page.
  const slide = (i: number) => ({
    className: 'deck-slide', role: 'group', 'aria-roledescription': 'page', 'aria-label': `${i + 1} of ${pages}`,
    'data-seen': seen.has(i) ? '' : undefined, inert: i !== index,
  })
  return <section className="unwrapped-deck" aria-label="Unwrapped story deck" tabIndex={0} onKeyDown={onKeyDown} ref={deck}>
    {/* The date range is the shell's, above every dataset tab (DatasetWindow in Shell.tsx). */}
    <div className="deck-progress">
      <YarnProgress titles={titles} index={index} track={track} onJump={go} />
      <p className="sr-only" role="status">{titles[index].replace(/^Card \d+: /, `Card ${index + 1} of ${pages}: `)}</p>
    </div>
    <div className="deck-track" ref={track} onScroll={onScroll}>
      {/* Visuals alternate sides from page to page. */}
      {cards.map((card, i) => <div key={card.card_id} {...slide(i)}>
        <UnwrappedCard card={card} window={data.window} flip={i % 2 === 1} play={seen.has(i)} active={i === index || i === entering} />
      </div>)}
      <div {...slide(pages - 1)} data-page="ask"><AskBox meta={meta} /></div>
    </div>
  </section>
}
