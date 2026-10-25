import { useCallback, useEffect, useRef, useState } from 'react'
import { configureDataset, getThemes } from '../api/client'
import { detectHub } from '../api/hub'
import type { HubMode } from '../api/hub'
import { DatasetPicker } from '../components/DatasetPicker'
import { Build } from './Build'
import { Compare } from './Compare'
import { useResource } from '../hooks/useResource'
import { BrandMark } from '../components/BrandMark'
import { LoadState } from '../components/LoadState'
import { Themes } from './Themes'
import { Overview } from './Overview'
import { ThemeDetail } from './ThemeDetail'
import { Unwrapped } from './Unwrapped'
import { RecordView, TopicDetail } from './EvidenceDetail'
import { EvidenceLabels } from '../components/EvidenceLabels'

// Home is the Build page on a hub and the deck in single mode, which cannot build.
function readRoute(home = '/unwrapped') {
  const hash = window.location.hash.slice(1) || home
  if (hash === '/emerging') return { path: '/overview' }
  if (hash === '/overview' || hash === '/unwrapped' || hash === '/topics' || hash === '/build' || hash === '/compare') return { path: hash }
  for (const kind of ['topics', 'records']) {
    if (hash.startsWith(`/${kind}/`)) {
      try { return { path: `/${kind}/detail`, id: decodeURIComponent(hash.slice(kind.length + 2)) } } catch { /* Show not found. */ }
    }
  }
  if (hash.startsWith('/themes/')) {
    try { return { path: '/theme', id: decodeURIComponent(hash.slice('/themes/'.length)) } } catch { /* Show not found. */ }
  }
  return { path: '/not-found' }
}
const brand = (home = '/unwrapped') => <a href={`#${home}`} className="brand"><BrandMark /><span>Unspooled</span></a>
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
  const [recordBack, setRecordBack] = useState('#/topics')
  const positions = useRef<Record<string, number>>({})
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
  const comparisonDataset = mode.datasets.find((row) => row.slug === mode.selected)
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
      positions.current[previousHash.current] = window.scrollY
      if (next.startsWith('#/records/') && !previousHash.current.startsWith('#/records/')) setRecordBack(previousHash.current)
      previousHash.current = next
      if (next === '#/unwrapped') setDeckVisited(true)
      setRoute(readRoute(home))
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => window.scrollTo(0, positions.current[next] ?? 0))
    }
    window.addEventListener('hashchange', navigate)
    return () => { window.removeEventListener('hashchange', navigate); cancelAnimationFrame(frame) }
  }, [home])
  const tab = (path: string, name: string) => <a href={`#${path}`} aria-current={route.path === path ? 'page' : undefined}>{name}</a>
  // Keep the current dataset visible on dataset tabs, including the comparison feed.
  const datasetTab = route.path === '/overview' || route.path === '/unwrapped' || route.path === '/topics' || route.path === '/compare'
  return <EvidenceLabels themes={result.data?.themes ?? []} enabled={canRead}><div className={`app-shell${route.path === '/overview' ? ' app-shell-overview' : ''}`}>
    <a className="skip-link" href="#main" onClick={(event) => {
      event.preventDefault()
      document.getElementById('main')?.focus()
    }}>Skip to content</a>
    <header className="site-header">
      {brand(home)}
      <nav className="site-nav" aria-label="Main navigation">
        {mode.info && tab('/build', 'Add a game or app')}{tab('/overview', 'Overview')}{tab('/unwrapped', 'Unwrapped')}{tab('/topics', 'Topics')}{tab('/compare', 'Compare')}</nav>
      {datasetTab && (mode.info ? <DatasetPicker datasets={mode.datasets} selected={mode.selected} /> :
        <p className="dataset">Dataset <strong>{meta ? dataset || 'dataset unknown' : 'loading…'}</strong></p>)}
    </header>
    <main id="main" tabIndex={-1}>
      {/* With no dataset in the link, the hub picks the last one used or the top of the list,
          so nothing is selected only for an unknown link or an empty hub. */}
      {mode.info && !canRead && route.path !== '/build' && <p className="notice">{mode.unknown !== null ? `Unknown dataset: ${mode.unknown}. Choose a dataset above.`
        : <>No datasets available. <a href="#/build">Add a game or app</a> to get started.</>}</p>}
      {route.path === '/compare' ? <Compare key={mode.selected} mode={mode} themes={result.data?.themes ?? []} loading={result.loading} error={result.error} retry={result.retry} />
        : route.path === '/build' ? (mode.info ? <Build info={mode.info} datasets={mode.datasets} /> :
        <section className="page"><h1 className="page-title">Add a game or app</h1><p className="page-lede">Start scripts/hub.py to build games and apps from the React UI.</p></section>) : <>
      {route.path === '/overview' && canRead && <Overview dataset={mode.datasets.find((row) => row.slug === mode.selected)} />}
      {canRead && route.path !== '/overview' && <LoadState {...result} />}
      {result.data && <>
        {deckVisited && <div className="deck-host" hidden={route.path !== '/unwrapped'}><Unwrapped onUnavailable={onUnavailable} meta={meta} /></div>}
        {route.path === '/topics' && <Themes themes={result.data.themes} meta={meta} deckMissing={deckMissing} />}
        {route.path === '/theme' && route.id && <ThemeDetail key={route.id} id={route.id} meta={meta} comparisonDataset={comparisonDataset} />}
        {route.path === '/topics/detail' && route.id && <TopicDetail key={route.id} id={route.id} themes={result.data.themes} meta={meta} comparisonDataset={comparisonDataset} />}
        {route.path === '/records/detail' && route.id && <RecordView key={route.id} id={route.id} backHref={recordBack} />}
        {route.path === '/not-found' && <section className="page"><h1 className="page-title">Page not found</h1><p className="page-lede">That address does not match a topic, theme or tab.</p><a className="back-link" href="#/topics">← Return to topics</a></section>}
      </>}
      </>}
    </main>
  </div></EvidenceLabels>
}
