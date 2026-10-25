import { useCallback, useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { configureDataset, getThemes } from '../api/client'
import { detectHub } from '../api/hub'
import type { HubMode } from '../api/hub'
import type { Dataset, RunMeta } from '../api/types'
import { rangeText, spanDays, toDay } from '../dates'
import { reducedMotion } from '../motion'
import { DatasetPicker } from '../components/DatasetPicker'
import { Build } from './Build'
import { useResource } from '../hooks/useResource'
import { BrandMark } from '../components/BrandMark'
import { LoadState } from '../components/LoadState'
import { Themes } from './Themes'
import { Overview } from './Overview'
import { ThemeDetail } from './ThemeDetail'
import { Unwrapped } from './Unwrapped'
import { TopicDetail } from './EvidenceDetail'
import { EvidenceLabels } from '../components/EvidenceLabels'

// Home is the Build page on a hub and the deck in single mode, which cannot build.
function readRoute(home = '/unwrapped', hash = window.location.hash.slice(1) || home): { path: string; id?: string; focus?: string; from?: string } {
  if (hash === '/emerging') return { path: '/overview' }
  // The Topics page opened at one topic (a Highlights card's Topic link), with a way back.
  if (hash.startsWith('/topics?')) {
    const query = new URLSearchParams(hash.slice('/topics?'.length))
    return { path: '/topics', focus: query.get('topic') ?? undefined, from: query.get('from') ?? undefined }
  }
  if (hash === '/overview' || hash === '/unwrapped' || hash === '/topics' || hash === '/build') return { path: hash }
  if (hash.startsWith('/topics/')) {
    try { return { path: '/topics/detail', id: decodeURIComponent(hash.slice('/topics/'.length)) } } catch { /* Show not found. */ }
  }
  if (hash.startsWith('/themes/')) {
    try { return { path: '/theme', id: decodeURIComponent(hash.slice('/themes/'.length)) } } catch { /* Show not found. */ }
  }
  return { path: '/not-found' }
}
const brand = (home = '/unwrapped') => <a href={`#${home}`} className="brand"><BrandMark /><span>Unspooled</span></a>
// The top-bar tabs in order: moving to a later one slides the page in from the right, an
// earlier one from the left, like the deck's pages (user brief, 2026-10-25).
const TABS = ['/build', '/overview', '/unwrapped', '/topics']

// The reviews' date range, shown in one place on the three dataset tabs. It comes from the
// run's daily buckets, which cover the same reviews as the Overview and the deck; a hub's
// dataset row stands in until the run has loaded.
function DatasetWindow({ meta, row }: { meta: RunMeta | null; row?: Dataset }) {
  const origin = meta?.bucket_origin, seconds = meta?.bucket_seconds, latest = meta?.latest_bucket
  const span = origin != null && seconds && latest != null ? [toDay(origin * 1000), toDay((origin + latest * seconds) * 1000)]
    : row?.start_date && row.end_date ? [row.start_date, row.end_date] : null
  if (!span) return null
  const days = spanDays(span[0], span[1])
  return <p className="dataset-window">{rangeText(span[0], span[1])}
    <span className="dataset-window-days">{days.toLocaleString('en-US')} {days === 1 ? 'day' : 'days'}</span></p>
}
export default function Shell() {
  const mode = useResource(detectHub)
  useEffect(() => () => configureDataset(null), [])
  if (mode.data) return <DatasetShell mode={mode.data} />
  // Keep the page frame while the mode is unknown; a hub error never falls back to single mode.
  return <div className="app-shell">
    <header className="site-header">{brand()}</header>
    <main id="main" tabIndex={-1}><LoadState {...mode} /></main>
  </div>
}
function DatasetShell({ mode }: { mode: HubMode }) {
  const home = mode.info ? '/build' : '/unwrapped'
  const [route, setRoute] = useState(() => readRoute(home))
  const [deckVisited, setDeckVisited] = useState(route.path === '/unwrapped')
  const positions = useRef<Record<string, number>>({})
  const header = useRef<HTMLElement>(null)
  const previousHash = useRef(window.location.hash || `#${home}`)
  const [deckMissing, setDeckMissing] = useState(false)
  const onUnavailable = useCallback(() => {
    setDeckMissing(true)
    window.location.hash = '/topics'
    setRoute({ path: '/topics' })
  }, [])
  const canRead = !mode.info || !!mode.selected
  const load = useCallback((signal: AbortSignal) => canRead ? getThemes(signal) : Promise.resolve(null), [canRead])
  const result = useResource(load)
  const meta = result.data?.meta ?? null
  const dataset = meta?.dataset
  // The deck is a full-screen, sideways-scrolling view: the page itself never scrolls there.
  const deckView = route.path === '/unwrapped' && canRead && !!result.data
  useEffect(() => {
    document.documentElement.classList.toggle('deck-view', deckView)
    return () => document.documentElement.classList.remove('deck-view')
  }, [deckView])
  useEffect(() => {
    let frame = 0
    const navigate = () => {
      const next = window.location.hash || `#${home}`
      const from = TABS.indexOf(readRoute(home, previousHash.current.slice(1) || home).path), to = TABS.indexOf(readRoute(home).path)
      positions.current[previousHash.current] = window.scrollY
      previousHash.current = next
      const show = () => {
        if (next === '#/unwrapped') setDeckVisited(true)
        setRoute(readRoute(home))
      }
      // Between two tabs the page slides sideways; the header stays (see .view-transition).
      if (from >= 0 && to >= 0 && from !== to && typeof document.startViewTransition === 'function' && !reducedMotion()) {
        document.documentElement.dataset.slide = to > from ? 'forward' : 'back'
        document.startViewTransition(() => flushSync(show))
      } else show()
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => window.scrollTo(0, positions.current[next] ?? 0))
    }
    window.addEventListener('hashchange', navigate)
    return () => { window.removeEventListener('hashchange', navigate); cancelAnimationFrame(frame) }
  }, [home])
  // The Research page's yarn hero stays put under the header, whatever height it wraps to.
  useEffect(() => {
    const element = header.current
    if (!element || typeof ResizeObserver !== 'function') return
    const observer = new ResizeObserver(() => document.documentElement.style.setProperty('--header-h', `${element.offsetHeight}px`))
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  const tab = (path: string, name: string) => <a href={`#${path}`} aria-current={route.path === path ? 'page' : undefined}>{name}</a>
  // The date range belongs to the three dataset tabs; the picker to those and to Research.
  const datasetTab = route.path === '/overview' || route.path === '/unwrapped' || route.path === '/topics'
  const pickerTab = datasetTab || route.path === '/build'
  const selectedRow = mode.datasets.find((row) => row.slug === mode.selected)
  return <EvidenceLabels themes={result.data?.themes ?? []} enabled={canRead}><div className={`app-shell${route.path === '/overview' ? ' app-shell-overview' : ''}`}>
    <a className="skip-link" href="#main" onClick={(event) => {
      event.preventDefault()
      document.getElementById('main')?.focus()
    }}>Skip to content</a>
    <header className="site-header" ref={header}>
      {brand(home)}
      <nav className="site-nav" aria-label="Main navigation">
        {mode.info && tab('/build', 'Research')}{tab('/overview', 'Overview')}{tab('/unwrapped', 'Highlights')}{tab('/topics', 'Topics')}</nav>
      {pickerTab && (mode.info ? <DatasetPicker datasets={mode.datasets} selected={mode.selected} /> :
        datasetTab && <p className="dataset">Dataset <strong>{meta ? dataset || 'dataset unknown' : 'loading…'}</strong></p>)}
    </header>
    {datasetTab && canRead && <DatasetWindow meta={meta} row={selectedRow} />}
    <main id="main" tabIndex={-1}>
      {/* With no dataset in the link, the hub picks the last one used or the top of the list,
          so nothing is selected only for an unknown link or an empty hub. */}
      {mode.info && !canRead && route.path !== '/build' && <p className="notice">{mode.unknown !== null ? `Unknown dataset: ${mode.unknown}. Choose a dataset above.`
        : <>No datasets available. <a href="#/build">Research a game or app</a> to get started.</>}</p>}
      {route.path === '/build' ? (mode.info ? <Build info={mode.info} datasets={mode.datasets} /> :
        <section className="page"><h1 className="page-title">Research</h1><p className="page-lede">Start scripts/hub.py to build games and apps from the React UI.</p></section>) : <>
      {route.path === '/overview' && canRead && <Overview dataset={selectedRow} />}
      {canRead && route.path !== '/overview' && <LoadState {...result} />}
      {result.data && <>
        {deckVisited && <div className="deck-host" hidden={route.path !== '/unwrapped'}><Unwrapped onUnavailable={onUnavailable} meta={meta} /></div>}
        {route.path === '/topics' && <Themes themes={result.data.themes} meta={meta} deckMissing={deckMissing}
          focus={route.focus} backToHighlights={route.from === 'highlights'} />}
        {route.path === '/theme' && route.id && <ThemeDetail key={route.id} id={route.id} meta={meta} />}
        {route.path === '/topics/detail' && route.id && <TopicDetail key={route.id} id={route.id} themes={result.data.themes} meta={meta} />}
        {route.path === '/not-found' && <section className="page"><h1 className="page-title">Page not found</h1><p className="page-lede">That address does not match a topic, theme or tab.</p><a className="back-link" href="#/topics">← Return to topics</a></section>}
      </>}
      </>}
    </main>
  </div></EvidenceLabels>
}
