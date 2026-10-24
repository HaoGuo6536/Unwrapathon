import { useCallback, useEffect, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import type { RunMeta, UnwrappedData } from '../api/types'
import { AskBox } from './AskBox'
import { UnwrappedCard } from './UnwrappedCard'
import { YarnProgress } from './YarnProgress'
import { reducedMotion } from '../motion'
import { cardTitle, windowText } from '../presentation'

export const ASK_PAGE = 'Ask the reviews'
// True while an element between the wheel's target and the deck can still scroll that way,
// so a long answer on the Ask page scrolls itself before the deck turns the page.
function scrollsInside(target: EventTarget | null, stop: Element, delta: number): boolean {
  for (let node = target instanceof Element ? target : null; node && node !== stop; node = node.parentElement) {
    if (node.scrollHeight <= node.clientHeight + 1 || !/(auto|scroll)/.test(getComputedStyle(node).overflowY)) continue
    if (delta < 0 ? node.scrollTop > 0 : node.scrollTop + node.clientHeight < node.scrollHeight - 1) return true
  }
  return false
}

// One full-screen page per card, then the Ask page, side by side on a track that scrolls
// sideways. A wheel or trackpad gesture turns one page; arrow keys, swipes and the yarn
// checkpoints move too. Nothing scrolls up and down here.
export function UnwrappedDeck({ data, meta }: { data: UnwrappedData; meta: RunMeta | null }) {
  const track = useRef<HTMLDivElement>(null), deck = useRef<HTMLElement>(null)
  const pages = data.cards.length + 1
  const [index, setIndex] = useState(0)
  const [seen, setSeen] = useState(() => new Set([0]))
  const current = useRef(0)
  // A page's shapes play the first time it becomes the current page.
  const select = useCallback((next: number) => {
    current.current = next
    setIndex(next)
    setSeen((previous) => previous.has(next) ? previous : new Set(previous).add(next))
  }, [])
  const go = useCallback((target: number) => {
    const next = Math.max(0, Math.min(pages - 1, target)), element = track.current
    select(next)
    element?.scrollTo?.({ left: next * element.clientWidth, behavior: reducedMotion() ? 'auto' : 'smooth' })
  }, [pages, select])
  function onScroll() {
    const element = track.current
    if (!element?.clientWidth) return
    const next = Math.round(element.scrollLeft / element.clientWidth)
    if (next !== current.current) select(next)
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
      go(current.current + Math.sign(event.deltaY))
    }
    element.addEventListener('wheel', onWheel, { passive: false })
    return () => element.removeEventListener('wheel', onWheel)
  }, [go])
  useEffect(() => {
    const element = track.current
    if (!element || typeof ResizeObserver !== 'function') return
    const observer = new ResizeObserver(() => { element.scrollLeft = current.current * element.clientWidth })
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  function onKeyDown(event: KeyboardEvent) {
    const target = event.target as HTMLElement
    if (target.closest('input, textarea, select, [contenteditable="true"]')) return
    const step = { ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1 }[event.key]
    if (step || event.key === 'Home' || event.key === 'End') {
      event.preventDefault()
      go(event.key === 'Home' ? 0 : event.key === 'End' ? pages - 1 : current.current + step!)
    }
  }
  if (!data.cards.length) return <p className="empty-state">No Unwrapped cards available.</p>
  const titles = [...data.cards.map((card, i) => `Card ${i + 1}: ${cardTitle(card, data.window)}`), ASK_PAGE]
  const slide = (i: number) => ({
    className: 'deck-slide', role: 'group', 'aria-roledescription': 'page', 'aria-label': `${i + 1} of ${pages}`,
    'data-seen': seen.has(i) ? '' : undefined, inert: i !== index,
  })
  return <section className="unwrapped-deck" aria-label="Unwrapped story deck" tabIndex={0} onKeyDown={onKeyDown} ref={deck}>
    <div className="deck-progress">
      <p className="deck-window">{windowText(data.window)}</p>
      <YarnProgress titles={titles} index={index} track={track} onJump={go} />
      <p className="sr-only" role="status">{titles[index].replace(/^Card \d+: /, `Card ${index + 1} of ${pages}: `)}</p>
    </div>
    <div className="deck-track" ref={track} onScroll={onScroll}>
      {data.cards.map((card, i) => <div key={card.card_id} {...slide(i)}><UnwrappedCard card={card} window={data.window} /></div>)}
      <div {...slide(pages - 1)} data-page="ask"><AskBox meta={meta} /></div>
    </div>
  </section>
}
