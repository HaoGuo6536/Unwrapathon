import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, errorMessage } from '../api/client'
import { isActive, listBuilds, openDataset, resultSlug, searchStore, submitBuild } from '../api/hub'
import type { BuildJob, BuildRequest, HubInfo, SearchResult } from '../api/types'
import { BuildProgress } from '../components/BuildProgress'

export function Build({ info }: { info: HubInfo }) {
  const [source, setSource] = useState<'steam' | 'gplay'>('steam')
  const [query, setQuery] = useState('')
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
          setError(complete ? 'Already built.' : 'An earlier build did not finish.')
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
  const disabled = busy || searching
  return <section className="page build-page">
    <h1 className="page-title">Add a game or app</h1>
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
    {/* One field: the hub reads a store link or ID first and only falls back to a name search. */}
    <form className="build-search" onSubmit={(event) => { void search(event, query) }}>
      <label htmlFor="store-search">Search by name</label>
      <div className="ask-controls"><input id="store-search" value={query} minLength={2} maxLength={100} required aria-describedby="store-search-hint" disabled={disabled} onChange={(event) => setQuery(event.target.value)} />
        <button disabled={disabled} aria-busy={searching}>{searching ? 'Searching…' : 'Search'}</button></div>
      <p className="quiet build-hint" id="store-search-hint">Links/IDs are also accepted</p>
    </form>
    {rows && (rows.length ? <fieldset className="search-results"><legend className="sr-only">Choose a product</legend>{rows.map((row) => <div className="search-result" key={row.app_id}>
      <label><input type="radio" name="product" checked={selected?.app_id === row.app_id} onChange={() => { setSelected(row); setExists(null) }} />
        <span><strong>{row.title}</strong>{row.developer && <span className="result-meta">{row.developer}</span>}</span></label>
      {row.protected && <span className="tag">Protected</span>}
      {row.exists && <button type="button" aria-label={`Open ${row.title}`} onClick={() => openDataset(resultSlug(row))}>Open</button>}
    </div>)}</fieldset> : <p className="build-empty">No matches. Try a store link or ID.</p>)}
    <form onSubmit={(event) => { event.preventDefault(); if (body) void start(body) }}>
      <fieldset className="build-options" disabled={busy}><legend className="sr-only">Build options</legend>
        <div className="build-fields">
          <label>Days<input type="number" min={1} max={365} required value={Number.isNaN(options.days) ? '' : options.days} onChange={(event) => update('days', event.target.valueAsNumber)} /></label>
          <label>Review limit<input type="number" min={100} max={50000} required value={Number.isNaN(options.max_items) ? '' : options.max_items} onChange={(event) => update('max_items', event.target.valueAsNumber)} /></label>
          {source === 'steam' ? <label>Language<input required minLength={2} maxLength={20} pattern="[a-z]{2,20}" value={options.language} onChange={(event) => update('language', event.target.value)} /></label> : <>
            <label>Language<input required pattern="[a-z]{2}(-[A-Z]{2})?" value={options.lang} onChange={(event) => update('lang', event.target.value)} /></label>
            <label>Country<input required pattern="[a-z]{2}" value={options.country} onChange={(event) => update('country', event.target.value)} /></label>
          </>}
        </div>
        <div className="build-checks">
          <label><input type="checkbox" checked={options.chunk_days > 0} onChange={(event) => update('chunk_days', event.target.checked ? 30 : 0)} /> Newest 30 days first</label>
          <label><input type="checkbox" checked={options.offline} disabled={info.offline} onChange={(event) => update('offline', event.target.checked)} /> Cached data only</label>
          <label><input type="checkbox" checked={options.rehearse_c8} onChange={(event) => update('rehearse_c8', event.target.checked)} /> Rehearse note card</label>
        </div>
      </fieldset>
      {!info.builds_enabled && <p className="quiet">Builds are off on this hub.</p>}
      <div className="build-actions">
        <button className="btn-primary" disabled={!body || busy || selected?.protected || !info.builds_enabled}>{busy ? 'Starting…' : 'Build'}</button>
        {body && selected?.exists && !selected.protected && <button type="button" disabled={busy || !info.builds_enabled} onClick={() => { if (window.confirm('Rebuild this dataset? This reuses cached answers and may spend more model calls.')) void start({ ...body, rebuild: true }) }}>Rebuild</button>}
      </div>
    </form>
    {error && <p role="alert" className="error">{error}</p>}
    {exists && <div className="build-actions build-exists">{exists.complete && <button onClick={() => openDataset(resultSlug(exists.request))}>Open {exists.request.title || exists.request.app_id}</button>}<button disabled={busy || !info.builds_enabled} onClick={() => { void start({ ...exists.request, rebuild: true }) }}>Rebuild</button></div>}
    </div>
    {historyError && <p role="alert">{historyError} <button onClick={() => setHistoryGeneration((value) => value + 1)}>Retry recent builds</button></p>}
    {job && <BuildProgress key={job.job_id} initial={job} onResume={(request) => { if (info.builds_enabled) void start(request) }} busy={busy || !info.builds_enabled} />}
  </section>
}
