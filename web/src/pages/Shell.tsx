import { useCallback, useEffect, useRef, useState } from 'react'
import { getThemes } from '../api/client'
import { useResource } from '../hooks/useResource'
import { AskBox } from '../components/AskBox'
import { Icon } from '../components/Icon'
import { LoadState } from '../components/LoadState'
import { Themes } from './Themes'
import { Emerging } from './Emerging'
import { ThemeDetail } from './ThemeDetail'
import { Unwrapped } from './Unwrapped'
import { RecordView, TopicDetail } from './EvidenceDetail'
import { EvidenceLabels } from '../components/EvidenceLabels'

function readRoute() {
  const hash = window.location.hash.slice(1) || '/unwrapped'
  if (hash === '/unwrapped' || hash === '/topics' || hash === '/emerging') return { path: hash }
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
export default function Shell() {
  const [route, setRoute] = useState(readRoute)
  const [deckVisited, setDeckVisited] = useState(route.path === '/unwrapped')
  const [recordBack, setRecordBack] = useState('#/topics')
  const positions = useRef<Record<string, number>>({})
  const previousHash = useRef(window.location.hash || '#/unwrapped')
  const [topicsFallback, setTopicsFallback] = useState(false)
  const [deckFallbacks, setDeckFallbacks] = useState<string[]>([])
  const onUnavailable = useCallback(() => {
    setDeckFallbacks(['unwrapped unavailable: showing Topics'])
    window.location.hash = '/topics'
    setRoute({ path: '/topics' })
  }, [])
  const onFallback = useCallback((value: boolean) => setTopicsFallback(value), [])
  const result = useResource(getThemes)
  const meta = result.data?.meta ?? null
  const dataset = meta?.dataset
  const alpha = meta?.policy?.alpha
  useEffect(() => {
    let frame = 0
    const navigate = () => {
      const next = window.location.hash || '#/unwrapped'
      positions.current[previousHash.current] = window.scrollY
      if (next.startsWith('#/records/') && !previousHash.current.startsWith('#/records/')) setRecordBack(previousHash.current)
      previousHash.current = next
      if (next === '#/unwrapped') setDeckVisited(true)
      setRoute(readRoute())
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => window.scrollTo(0, positions.current[next] ?? 0))
    }
    window.addEventListener('hashchange', navigate)
    return () => { window.removeEventListener('hashchange', navigate); cancelAnimationFrame(frame) }
  }, [])
  const fallbacks = [...new Set([...(meta?.fallbacks ?? []), ...deckFallbacks,
    ...(topicsFallback ? ['topics unavailable: showing themes'] : []),
    ...(meta && !dataset ? ['dataset unknown: API metadata does not include dataset'] : [])])]
  return <EvidenceLabels themes={result.data?.themes ?? []}><div className="app-shell">
    <a className="skip-link" href="#main" onClick={(event) => {
      event.preventDefault()
      document.getElementById('main')?.focus()
    }}>Skip to content</a>
    <header className="site-header">
      <a href="#/unwrapped" className="brand"><span className="brand-mark"><Icon name="quote" size={18} /></span><span>Unwrapathon <span className="brand-sub">Attributable themes</span></span></a>
      <p className="dataset">Dataset: <strong>{meta ? dataset || 'dataset unknown' : 'loading…'}</strong></p>
    </header>
    <nav className="site-nav" aria-label="Main navigation">
      <a href="#/unwrapped" aria-current={route.path === '/unwrapped' ? 'page' : undefined}>Unwrapped</a>
      <a href="#/topics" aria-current={route.path === '/topics' ? 'page' : undefined}>Topics</a>
      <a href="#/emerging" aria-current={route.path === '/emerging' ? 'page' : undefined}>Emerging</a>
    </nav>
    <main id="main" tabIndex={-1}>
      <LoadState {...result} />
      {result.data && <>
        {deckVisited && <div hidden={route.path !== '/unwrapped'}><Unwrapped onFallbacks={setDeckFallbacks} onUnavailable={onUnavailable} /></div>}
        {route.path === '/topics' && <Themes themes={result.data.themes} meta={meta} onFallback={onFallback} />}
        {route.path === '/emerging' && <Emerging meta={meta} />}
        {route.path === '/theme' && route.id && <ThemeDetail key={route.id} id={route.id} meta={meta} />}
        {route.path === '/topics/detail' && route.id && <TopicDetail key={route.id} id={route.id} themes={result.data.themes} meta={meta} />}
        {route.path === '/records/detail' && route.id && <RecordView key={route.id} id={route.id} backHref={recordBack} />}
        {route.path === '/not-found' && <section className="page-heading"><h1>Page not found</h1><p className="muted">That address does not match a topic, theme or tab.</p><a className="back-link" href="#/topics">← Return to topics</a></section>}
      </>}
      <AskBox meta={meta} />
    </main>
    <footer>
      <p><strong>UI: React</strong> · Mechanical citation checks, not model claims.</p>
      <p>Embedding model: {meta?.embedding_model ?? 'unavailable'} · Label models: {meta?.label_models_served?.join(', ') || 'unavailable'} · {meta?.gate_source === 'ema_baseline' ? `Smoothing: EMA${typeof alpha === 'number' ? ` (α ${alpha})` : ''}` : `Gate: ${meta?.gate_source ?? 'unavailable'}`}</p>
      <p>Fallbacks:</p>
      {fallbacks.length ? <ul className="fallback-list">{fallbacks.map((item) => <li key={item}>{item}</li>)}</ul> : <p>{meta ? 'None' : 'Metadata unavailable'}</p>}
    </footer>
  </div></EvidenceLabels>
}
