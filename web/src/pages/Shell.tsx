import { useCallback, useEffect, useState } from 'react'
import { getThemes } from '../api/client'
import { useResource } from '../hooks/useResource'
import { AskBox } from '../components/AskBox'
import { Icon } from '../components/Icon'
import { LoadState } from '../components/LoadState'
import { Themes } from './Themes'
import { Emerging } from './Emerging'
import { ThemeDetail } from './ThemeDetail'

function readRoute() {
  const hash = window.location.hash.slice(1) || '/topics'
  if (hash === '/topics' || hash === '/emerging') return { path: hash }
  if (hash.startsWith('/themes/')) {
    try { return { path: '/theme', id: decodeURIComponent(hash.slice('/themes/'.length)) } } catch { /* Show not found. */ }
  }
  return { path: '/not-found' }
}
export default function Shell() {
  const [route, setRoute] = useState(readRoute)
  const [topicsFallback, setTopicsFallback] = useState(false)
  const onFallback = useCallback((value: boolean) => setTopicsFallback(value), [])
  const result = useResource(getThemes)
  const meta = result.data?.meta ?? null
  const dataset = meta?.dataset
  const alpha = meta?.policy?.alpha
  useEffect(() => {
    const navigate = () => { setRoute(readRoute()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', navigate)
    return () => window.removeEventListener('hashchange', navigate)
  }, [])
  const fallbacks = [...new Set([...(meta?.fallbacks ?? []),
    ...(topicsFallback ? ['topics unavailable: showing themes'] : []),
    ...(meta && !dataset ? ['dataset unknown: API metadata does not include dataset'] : [])])]
  return <div className="app-shell">
    <a className="skip-link" href="#main" onClick={(event) => {
      event.preventDefault()
      document.getElementById('main')?.focus()
    }}>Skip to content</a>
    <header className="site-header">
      <a href="#/topics" className="brand"><span className="brand-mark"><Icon name="quote" size={18} /></span><span>Unwrapathon <span className="brand-sub">Attributable themes</span></span></a>
      <p className="dataset">Dataset: <strong>{meta ? dataset || 'dataset unknown' : 'loading…'}</strong></p>
    </header>
    <nav className="site-nav" aria-label="Main navigation">
      <a href="#/topics" aria-current={route.path === '/topics' ? 'page' : undefined}>Topics</a>
      <a href="#/emerging" aria-current={route.path === '/emerging' ? 'page' : undefined}>Emerging</a>
    </nav>
    <main id="main" tabIndex={-1}>
      <LoadState {...result} />
      {result.data && <>
        {route.path === '/topics' && <Themes themes={result.data.themes} meta={meta} onFallback={onFallback} />}
        {route.path === '/emerging' && <Emerging meta={meta} />}
        {route.path === '/theme' && route.id && <ThemeDetail key={route.id} id={route.id} meta={meta} />}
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
  </div>
}
