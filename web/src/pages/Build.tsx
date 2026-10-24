import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, errorMessage } from '../api/client'
import { isActive, listBuilds, openDataset, resultSlug, searchStore, submitBuild } from '../api/hub'
import type { BuildJob, BuildRequest, HubInfo, SearchResult } from '../api/types'
import { BuildProgress } from '../components/BuildProgress'

export function Build({ info }: { info: HubInfo }) {
  const [source, setSource] = useState<'steam' | 'gplay'>('steam')
  const [query, setQuery] = useState('')
  const [paste, setPaste] = useState('')
  const [rows, setRows] = useState<SearchResult[] | null>(null)
  const [selected, setSelected] = useState<SearchResult | null>(null)
  const [options, setOptions] = useState({ days: 90, max_items: 10000, language: 'english', lang: 'en', country: 'us', offline: info.offline, rehearse_c8: true, chunk_days: 30 })
  const [searching, setSearching] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [job, setJob] = useState<BuildJob | null>(null)
  const [historyError, setHistoryError] = useState('')
  const [historyGeneration, setHistoryGeneration] = useState(0)
  // complete: search saw a valid run.json. The hub's 409 only means the folder exists.
  const [exists, setExists] = useState<{ request: BuildRequest; complete: boolean } | null>(null)
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])
  useEffect(() => {
    const controller = new AbortController()
    listBuilds(controller.signal).then((jobs) => {
      if (!controller.signal.aborted) { setJob((current) => current ?? jobs.find(isActive) ?? jobs[0] ?? null); setHistoryError('') }
    }).catch((err) => { if (!controller.signal.aborted) setHistoryError(errorMessage(err)) })
    return () => controller.abort()
  }, [historyGeneration])
  function changeSource(next: 'steam' | 'gplay') {
    pending.current?.abort()
    setSource(next); setRows(null); setSelected(null); setExists(null); setError(''); setSearching(false)
  }
  async function search(event: FormEvent, value: string) {
    event.preventDefault()
    pending.current?.abort()
    const controller = new AbortController()
    pending.current = controller
    setSearching(true); setRows(null); setSelected(null); setExists(null); setError('')
    try {
      const results = await searchStore(source, value, options.lang, options.country, controller.signal)
      if (!controller.signal.aborted) { setRows(results); setSelected(results[0] ?? null) }
    } catch (err) { if (!controller.signal.aborted) setError(errorMessage(err)) }
    finally { if (!controller.signal.aborted) setSearching(false) }
  }
  async function start(body: BuildRequest) {
    if (busy) return
    pending.current?.abort()
    const controller = new AbortController()
    pending.current = controller
    setBusy(true); setSearching(false); setError(''); setExists(null)
    try {
      const next = await submitBuild(body, controller.signal)
      if (!controller.signal.aborted) setJob(next)
    } catch (err) {
      if (controller.signal.aborted) return
      if (err instanceof ApiError && err.status === 409) {
        if (typeof err.body === 'object' && err.body && 'exists' in err.body && err.body.exists === true) {
          const complete = !!selected?.exists
          setExists({ request: body, complete })
          setError(complete ? 'This dataset is already built. Open it or rebuild with these options.'
            : 'An earlier build of this product did not finish. Rebuild to continue from its cached answers.')
        } else {
          setError(err.error || 'Another build is running.')
          try {
            const jobs = await listBuilds(controller.signal)
            if (!controller.signal.aborted) setJob(jobs.find(isActive) ?? jobs[0] ?? null)
          } catch (listError) { if (!controller.signal.aborted) setHistoryError(errorMessage(listError)) }
        }
      } else setError(err instanceof ApiError ? err.error || err.message : errorMessage(err))
    } finally { if (!controller.signal.aborted) setBusy(false) }
  }
  // A pasted ID comes back titled with the ID itself; null keeps the title a build already stored.
  const body = selected ? { ...options, source: selected.source, app_id: selected.app_id,
    title: selected.title === selected.app_id ? null : selected.title, rebuild: false } : null
  const update = (key: string, value: string | number | boolean) => setOptions((current) => ({ ...current, [key]: value }))
  return <section className="build-page">
    <div className="page-heading"><p className="eyebrow">Your next dataset</p><h1>Add a game or app</h1><p className="muted">Find a product, choose the review window, then watch its build. Nothing starts until you press Build.</p></div>
    <div className="source-tabs" role="tablist" aria-label="Source" onKeyDown={(event) => {
      if (busy || !['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return
      event.preventDefault()
      const next = event.key === 'Home' ? 'steam' : event.key === 'End' ? 'gplay' : source === 'steam' ? 'gplay' : 'steam'
      changeSource(next)
      document.getElementById(`source-${next}`)?.focus()
    }}>
      {(['steam', 'gplay'] as const).map((value) => <button key={value} type="button" role="tab" id={`source-${value}`} aria-selected={source === value} aria-controls="source-panel" tabIndex={source === value ? 0 : -1} disabled={busy} onClick={() => changeSource(value)}>{value === 'steam' ? 'Steam' : 'Google Play'}</button>)}
    </div>
    <div role="tabpanel" id="source-panel" aria-labelledby={`source-${source}`}>
    <form onSubmit={(event) => { void search(event, query) }}>
      <label htmlFor="store-search">Search by name</label>
      <div className="ask-controls"><input id="store-search" value={query} minLength={2} maxLength={100} required disabled={!info.search_enabled || busy || searching} onChange={(event) => setQuery(event.target.value)} />
        <button disabled={!info.search_enabled || busy || searching}>Search</button></div>
      {!info.search_enabled && <p className="muted">Name search is disabled. Paste a store link or ID below; it is parsed without a network call.</p>}
    </form>
    <form onSubmit={(event) => { void search(event, paste) }}>
      <label htmlFor="store-paste">Store link or ID</label>
      <div className="ask-controls"><input id="store-paste" value={paste} required minLength={2} maxLength={100} disabled={busy || searching} onChange={(event) => setPaste(event.target.value)} />
        <button disabled={busy || searching}>Look up ID</button></div>
    </form>
    {searching && <p role="status">Searching…</p>}
    {rows && (rows.length ? <fieldset className="search-results"><legend>Choose a product</legend>{rows.map((row) => <div className="search-result" key={row.app_id}>
      <label><input type="radio" name="product" checked={selected?.app_id === row.app_id} onChange={() => { setSelected(row); setExists(null) }} />
        <span><strong>{row.title}</strong>{row.developer && <span className="muted"> · {row.developer}</span>}<span className="result-id">ID: {row.app_id}</span></span></label>
      {row.exists && <><span className="tag">already built</span><button onClick={() => openDataset(resultSlug(row))}>Open {row.title}</button></>}
      {row.protected && <span className="tag">protected</span>}
    </div>)}</fieldset> : <p>No products found. Try a store link or ID.</p>)}
    <form onSubmit={(event) => { event.preventDefault(); if (body) void start(body) }}>
      <fieldset className="build-options" disabled={busy}><legend>Build options</legend>
        <label>Days<input type="number" min={1} max={365} required value={Number.isNaN(options.days) ? '' : options.days} onChange={(event) => update('days', event.target.valueAsNumber)} /></label>
        <label>Review limit<input type="number" min={100} max={50000} required value={Number.isNaN(options.max_items) ? '' : options.max_items} onChange={(event) => update('max_items', event.target.valueAsNumber)} /></label>
        {source === 'steam' ? <label>Steam language<input required minLength={2} maxLength={20} pattern="[a-z]{2,20}" value={options.language} onChange={(event) => update('language', event.target.value)} /></label> : <>
          <label>Language<input required pattern="[a-z]{2}(-[A-Z]{2})?" value={options.lang} onChange={(event) => update('lang', event.target.value)} /></label>
          <label>Country<input required pattern="[a-z]{2}" value={options.country} onChange={(event) => update('country', event.target.value)} /></label>
        </>}
        <label className="check-option"><input type="checkbox" checked={options.chunk_days > 0} onChange={(event) => update('chunk_days', event.target.checked ? 30 : 0)} /> Start with the newest 30 days (adds 30 more while there are fewer than 5 topics)</label>
        <label className="check-option"><input type="checkbox" checked={options.offline} disabled={info.offline} onChange={(event) => update('offline', event.target.checked)} /> Use cached data only (no model calls)</label>
        <label className="check-option"><input type="checkbox" checked={options.rehearse_c8} onChange={(event) => update('rehearse_c8', event.target.checked)} /> Rehearse the note card (1–2 model calls)</label>
      </fieldset>
      {info.offline && <p className="muted">Offline hub: builds use cached data only; note-card rehearsal is skipped.</p>}
      <p>Usually 80–350 model answers; stops at {info.call_cap}</p>
      {!info.builds_enabled && <p>Builds are disabled on this hub.</p>}
      {selected?.protected && <p>Protected dataset: it cannot be rebuilt.</p>}
      <button className="btn-primary" disabled={!body || busy || selected?.protected || !info.builds_enabled}>{busy ? 'Starting…' : 'Build'}</button>
      {body && selected?.exists && !selected.protected && <button type="button" disabled={busy || !info.builds_enabled} onClick={() => { if (window.confirm('Rebuild this dataset? This reuses cached answers and may spend more model calls.')) void start({ ...body, rebuild: true }) }}>Rebuild</button>}
    </form>
    {error && <p role="alert" className="error">{error}</p>}
    {exists && <div className="build-actions">{exists.complete && <button onClick={() => openDataset(resultSlug(exists.request))}>Open {exists.request.title || exists.request.app_id}</button>}<button disabled={busy || !info.builds_enabled} onClick={() => { void start({ ...exists.request, rebuild: true }) }}>Rebuild</button></div>}
    </div>
    {historyError && <p role="alert">{historyError} <button onClick={() => setHistoryGeneration((value) => value + 1)}>Retry recent builds</button></p>}
    {job && <BuildProgress key={job.job_id} initial={job} onResume={(request) => { if (info.builds_enabled) void start(request) }} busy={busy || !info.builds_enabled} />}
  </section>
}
