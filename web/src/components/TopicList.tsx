import { useCallback, useEffect, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import type { RunMeta, Theme, Topic } from '../api/types'
import { reducedMotion } from '../motion'
import { continueTab } from '../tab-scroll'
import { TopicCard } from './TopicCard'
import { YarnProgress } from './YarnProgress'

// True while an element between the wheel's target and the track can still scroll that way,
// so a long topic scrolls itself before the track turns to the next one.
// A few pixels of rounding overflow never count, or they would swallow every wheel step. The
// walk stops at the track (the pages themselves, which only ever move by a whole topic) or,
// for a gesture over the rail, at the deck.
function scrollsInside(target: EventTarget | null, stops: (Element | null)[], delta: number): boolean {
  for (let node = target instanceof Element ? target : null; node && !stops.includes(node); node = node.parentElement) {
    if (node.scrollHeight <= node.clientHeight + 8 || !/(auto|scroll)/.test(getComputedStyle(node).overflowY)) continue
    if (delta < 0 ? node.scrollTop > 2 : node.scrollTop + node.clientHeight < node.scrollHeight - 2) return true
  }
  return false
}
// The shortest gap between two moves: a fast wheel spin still turns a few topics a second.
const MOVE_MS = 280

// The Topics page pages downwards, one topic per screen, like the Unwrapped deck turned on its
// side: a wheel or trackpad gesture moves one topic, and a ball of yarn on the left unrolls
// down a line with one stop per topic. Topics beyond the cap stay available, collapsed, on
// a last page, never hidden (PLAN-020 D2).
export function TopicList({ topics, themes, meta, focus }: { topics: Topic[]; themes: Theme[]; meta: RunMeta | null; focus?: string }) {
  const shown = topics.filter((topic) => !topic.set_aside)
  const others = topics.filter((topic) => topic.set_aside)
  const titles = [...shown.map((topic, i) => `Topic ${i + 1}: ${topic.label?.label ?? topic.topic_id}`), ...(others.length ? [`Other topics (${others.length})`] : [])]
  const pages = titles.length
  const track = useRef<HTMLDivElement>(null), rail = useRef<HTMLDivElement>(null), deck = useRef<HTMLDivElement>(null)
  // Opened at one topic (a Highlights card's Topic link), the deck starts on its page: found by
  // its own ID or a theme it holds; one set aside by the cap is on the last page, under Other
  // topics. The Topics page remounts the list when the focus changes.
  const matches = (topic: Topic) => focus !== undefined && (topic.topic_id === focus || topic.theme_ids.includes(focus))
  const start = Math.max(0, shown.findIndex(matches) >= 0 ? shown.findIndex(matches) : others.some(matches) ? pages - 1 : 0)
  const [index, setIndex] = useState(start)
  const [railLength, setRailLength] = useState(0)
  const current = useRef(start)
  // The topic a move is heading for: until the track lands there, its scroll position (half
  // way between two topics) must not pull `current` back, or the next wheel step would aim
  // at the topic already on its way. A fallback clears it if the scroll never lands exactly.
  const heading = useRef<number | null>(null), fallback = useRef(0)
  const go = useCallback((target: number) => {
    const next = Math.max(0, Math.min(pages - 1, target)), element = track.current
    current.current = next
    setIndex(next)
    heading.current = next
    window.clearTimeout(fallback.current)
    fallback.current = window.setTimeout(() => { heading.current = null }, 900)
    element?.scrollTo?.({ top: next * element.clientHeight, behavior: reducedMotion() ? 'auto' : 'smooth' })
  }, [pages])
  useEffect(() => () => window.clearTimeout(fallback.current), [])
  // Opened at one topic, the track starts on its page (see `start` above) once it is laid out.
  useEffect(() => {
    if (!start) return
    const frame = requestAnimationFrame(() => {
      if (track.current) track.current.scrollTop = start * track.current.clientHeight
    })
    return () => cancelAnimationFrame(frame)
  }, [start])
  // The page fills the window while the track pages; the window itself never scrolls here.
  useEffect(() => {
    if (!pages) return
    document.documentElement.classList.add('topics-view')
    return () => document.documentElement.classList.remove('topics-view')
  }, [pages])
  useEffect(() => {
    // The whole area listens, so a gesture over the rail pages too.
    const element = deck.current
    if (!element) return
    let lastEvent = 0, lastSize = 0, lastMove = -Infinity, lastInside = -Infinity
    // A notched mouse wheel moves one topic per click, as soon as the last move has landed.
    // A trackpad swipe moves one topic and its inertial tail (steady or shrinking steps with
    // no pause) is ignored; a fresh push (a pause, or a step suddenly larger) moves again.
    // A long topic (open member themes) scrolls inside first, then the wheel moves on.
    function onWheel(event: WheelEvent) {
      if (event.ctrlKey || Math.abs(event.deltaX) >= Math.abs(event.deltaY)) return
      // The review-summaries popup scrolls itself; the pages behind it stay put.
      if (event.target instanceof Element && event.target.closest('dialog')) return
      const now = performance.now()
      const delta = event.deltaMode === 1 ? event.deltaY * 16 : event.deltaMode === 2 ? event.deltaY * element!.clientHeight : event.deltaY
      const size = Math.abs(delta)
      const notched = event.deltaMode !== 0 || (size >= 50 && Number.isInteger(delta))
      const fresh = now - lastEvent > 160 || size > lastSize * 1.4 + 2
      lastEvent = now
      lastSize = size
      if (scrollsInside(event.target, [track.current, element], delta)) { lastInside = now; return }
      event.preventDefault()
      if (size < 1 || now - lastMove < MOVE_MS || now - lastInside < 150) return
      if (!notched && !fresh) return
      lastMove = now
      // Up from the first topic the scroll carries on into Unwrapped (tab-scroll.ts).
      if (current.current === 0 && delta < 0) continueTab('/topics', -1)
      else go(current.current + Math.sign(delta))
    }
    element.addEventListener('wheel', onWheel, { passive: false })
    return () => element.removeEventListener('wheel', onWheel)
  }, [go])
  useEffect(() => {
    const element = rail.current
    if (!element || typeof ResizeObserver !== 'function') return
    const observer = new ResizeObserver(() => setRailLength(element.clientHeight))
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  function onScroll() {
    const element = track.current
    if (!element?.clientHeight) return
    const exact = element.scrollTop / element.clientHeight
    if (heading.current !== null) {
      if (Math.abs(exact - heading.current) > .01) return
      heading.current = null
      window.clearTimeout(fallback.current)
    }
    const next = Math.max(0, Math.min(pages - 1, Math.round(exact)))
    if (next !== current.current) { current.current = next; setIndex(next) }
  }
  function onKeyDown(event: KeyboardEvent) {
    const target = event.target as HTMLElement
    if (target.closest('input, textarea, select, [contenteditable="true"], dialog')) return
    const step = { ArrowDown: 1, PageDown: 1, ArrowUp: -1, PageUp: -1 }[event.key]
    if (step || event.key === 'Home' || event.key === 'End') {
      event.preventDefault()
      go(event.key === 'Home' ? 0 : event.key === 'End' ? pages - 1 : current.current + step!)
    }
  }
  if (!topics.length) return <p className="empty-state">No topics in this run.</p>
  return <div className="topics-deck" ref={deck}>
    <div className="topics-rail" ref={rail}>
      {/* The deck's horizontal yarn, turned a quarter so it unrolls downwards. */}
      <div className="topics-rail-turn" style={{ width: railLength || undefined }}>
        <YarnProgress titles={titles} index={index} track={track} onJump={go} axis="y" />
      </div>
    </div>
    <p className="sr-only" role="status">{titles[index]?.replace(/^Topic \d+: /, `Topic ${index + 1} of ${pages}: `)}</p>
    <div className="topics-track" ref={track} tabIndex={0} aria-label="Topics, one per page" onScroll={onScroll} onKeyDown={onKeyDown}>
      {shown.map((topic) => <div key={topic.topic_id} className="topic-slide">
        <TopicCard topic={topic} themes={themes} meta={meta} paged />
      </div>)}
      {!!others.length && <div className="topic-slide topic-slide-others">
        <details className="other-topics" open><summary>Other topics ({others.length})</summary>
          <p className="muted">Smaller or unverified topics beyond the top {shown.length}.</p>
          <div className="card-list">{others.map((topic) => <TopicCard key={topic.topic_id} topic={topic} themes={themes} meta={meta} paged />)}</div>
        </details>
      </div>}
    </div>
  </div>
}
