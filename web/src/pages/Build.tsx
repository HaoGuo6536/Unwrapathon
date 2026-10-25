import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, errorMessage } from '../api/client'
import { deleteDataset, forgetDataset, isActive, listBuilds, openDataset, resultSlug, searchStore, submitBuild } from '../api/hub'
import type { BuildJob, BuildRequest, Dataset, HubInfo, SearchResult } from '../api/types'
import { BuildProgress, DatasetRow } from '../components/BuildProgress'
import { datasetLabel } from '../components/DatasetPicker'
import { DateRangePicker } from '../components/DateRangePicker'
import { formatDay, requestRange, shiftDay, spanDays, todayUtc } from '../dates'
import { DotWord } from '../components/DotWord'
import { YarnHero } from '../components/YarnHero'
import { RebuildDialog } from '../components/RebuildDialog'
import { DeleteDialog } from '../components/DeleteDialog'
import { reducedMotion } from '../motion'

// The title's last word cycles through what the page can research.
const SUBJECTS = ['games', 'apps', 'players', 'feedback']
const jobLabel = (job: BuildJob) => `${job.request.source === 'steam' ? 'Steam' : 'Google Play'}: ${job.request.title || job.slug}`
// Fresher copies of a job replace older ones; jobs the hub did not list are kept.
const mergeJobs = (current: BuildJob[], fresh: BuildJob[]) => [...fresh, ...current.filter((job) => !fresh.some((row) => row.job_id === job.job_id))]
// The newest job for each dataset slug.
function latestJobs(jobs: BuildJob[]) {
  const latest = new Map<string, BuildJob>()
  for (const job of jobs) if (job.started_at > (latest.get(job.slug)?.started_at ?? -Infinity)) latest.set(job.slug, job)
  return latest
}
// What a row's Rebuild puts back into the form: the product, its date range and, when a build
// of it is known, that build's limit and locale.
interface Refill { source: 'steam' | 'gplay'; app_id: string; title: string; start?: string | null; end?: string | null; request?: BuildRequest }
// The locale Advanced options start with.
const LOCALE = { language: 'english', lang: 'en', country: 'us' }

export function Build({ info, datasets = [] }: { info: HubInfo; datasets?: Dataset[] }) {
  const [source, setSource] = useState<'steam' | 'gplay'>('steam')
  const [query, setQuery] = useState('')
  const [rows, setRows] = useState<SearchResult[] | null>(null)
  const [selected, setSelected] = useState<SearchResult | null>(null)
  const [options, setOptions] = useState(() => ({ start: shiftDay(todayUtc(), -29), end: todayUtc(), max_items: 10000, ...LOCALE,
    offline: info.offline, rehearse_c8: true, chunk_days: 0 }))
  const [advanced, setAdvanced] = useState(false)
  // The Days field's text while it is being edited; otherwise it shows the range's length.
  const [daysText, setDaysText] = useState<string | null>(null)
  const [searching, setSearching] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [jobs, setJobs] = useState<BuildJob[]>([])
  // Rows report each poll back, so the page knows the live state of every build. The hub runs
  // one build at a time: while one is active the page starts nothing else.
  const onUpdate = useCallback((job: BuildJob) => setJobs((current) => mergeJobs(current, [job])), [])
  const runningJob = jobs.find(isActive)
  const running = !!runningJob
  const [historyError, setHistoryError] = useState('')
  const [historyGeneration, setHistoryGeneration] = useState(0)
  // complete: search saw a valid run.json. The hub's 409 only means the folder exists.
  const [exists, setExists] = useState<{ request: BuildRequest; complete: boolean } | null>(null)
  const [rebuild, setRebuild] = useState<BuildRequest | null>(null)
  const pending = useRef<AbortController | null>(null)
  const top = useRef<HTMLDivElement>(null)
  const rebuildButton = useRef<HTMLButtonElement>(null)
  const [refilled, setRefilled] = useState(0)
  // The dataset whose Delete was pressed, while its dialog asks to confirm.
  const [deleting, setDeleting] = useState<Dataset | null>(null)
  const [deleteBusy, setDeleteBusy] = useState(false)
  const [deleteError, setDeleteError] = useState('')
  useEffect(() => () => pending.current?.abort(), [])
  useEffect(() => {
    const controller = new AbortController()
    listBuilds(controller.signal).then((list) => {
      if (!controller.signal.aborted) { setJobs((current) => mergeJobs(current, list)); setHistoryError('') }
    }).catch((err) => { if (!controller.signal.aborted) setHistoryError(errorMessage(err)) })
    return () => controller.abort()
  }, [historyGeneration])
  // After a row's Rebuild fills the form, focus lands on the form's Rebuild button.
  useEffect(() => { if (refilled) rebuildButton.current?.focus({ preventScroll: true }) }, [refilled])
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
    } catch (err) {
      // The hub's own sentence, without the "HTTP 403:" prefix (as for build errors below).
      if (!controller.signal.aborted) setError(err instanceof ApiError ? err.error || err.message : errorMessage(err))
    }
    finally { if (!controller.signal.aborted) setSearching(false) }
  }
  async function start(body: BuildRequest) {
    if (busy || running) return
    if (!Number.isSafeInteger(body.days) || body.days < 1 || !Number.isSafeInteger(body.max_items) || body.max_items < 1) {
      setError('Days and review limit must be positive whole numbers.')
      return
    }
    pending.current?.abort()
    const controller = new AbortController()
    pending.current = controller
    setBusy(true); setSearching(false); setError(''); setExists(null)
    try {
      const next = await submitBuild({ ...body, chunk_days: 0 }, controller.signal)
      if (!controller.signal.aborted) setJobs((current) => mergeJobs(current, [next]))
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
            const list = await listBuilds(controller.signal)
            if (!controller.signal.aborted) setJobs((current) => mergeJobs(current, list))
          } catch (listError) { if (!controller.signal.aborted) setHistoryError(errorMessage(listError)) }
        }
      } else setError(err instanceof ApiError ? err.error || err.message : errorMessage(err))
    } finally { if (!controller.signal.aborted) setBusy(false) }
  }
  // Rebuild from a row: scroll up, then fill the form with that product, ready to rebuild.
  function refill(target: Refill) {
    pending.current?.abort()
    const product: SearchResult = { source: target.source, app_id: target.app_id, title: target.title, exists: true, protected: false }
    setSource(target.source); setQuery(target.title); setRows([product]); setSelected(product)
    setExists(null); setError(''); setSearching(false); setDaysText(null)
    const end = target.end && target.end <= todayUtc() ? target.end : options.end
    const start = target.start && target.start <= end ? target.start : options.start
    const { max_items, language, lang, country } = target.request ?? options
    setOptions((current) => ({ ...current, max_items, language, lang, country, end, start }))
    // Advanced options hold the end date and locale; open them only when the refill needs
    // them to show what it put back: a range not ending today, or a locale other than the default.
    setAdvanced(end !== todayUtc() || (target.source === 'steam' ? language !== LOCALE.language
      : lang !== LOCALE.lang || country !== LOCALE.country))
    setRefilled((value) => value + 1)
    top.current?.scrollIntoView?.({ behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start' })
  }
  // A pasted ID comes back titled with the ID itself; null keeps the title a build already stored.
  const { start: startDay, end: endDay, ...settings } = options
  const body = selected ? { ...settings, days: spanDays(startDay, endDay), end_date: endDay, source: selected.source, app_id: selected.app_id,
    title: selected.title === selected.app_id ? null : selected.title, rebuild: false } : null
  const update = (key: string, value: string | number | boolean) => {
    setOptions((current) => ({ ...current, [key]: value }))
    setExists(null); setError('')
  }
  // Days counts back from the range's end, which stays where it is (today unless the
  // calendar under Advanced options moved it).
  function changeDays(text: string) {
    setDaysText(text)
    const days = Number(text)
    if (Number.isSafeInteger(days) && days >= 1) setOptions((current) => ({ ...current, start: shiftDay(current.end, 1 - days) }))
    setExists(null); setError('')
  }
  async function confirmDelete() {
    if (!deleting || deleteBusy) return
    setDeleteBusy(true); setDeleteError('')
    try {
      await deleteDataset(deleting.slug)
      // Reload: the picker, this list and any open dataset all come from the hub's list.
      forgetDataset(deleting.slug)
    } catch (err) {
      setDeleteError(err instanceof ApiError ? err.error || err.message : errorMessage(err))
      setDeleteBusy(false)
    }
  }
  const askDelete = (row: Dataset) => row.protected ? undefined : () => { setDeleteError(''); setDeleting(row) }
  const disabled = busy || searching
  const canRebuild = info.builds_enabled && !busy && !running
  // One row per dataset, as in the picker. A dataset whose newest build has not succeeded shows that build;
  // builds with no dataset yet (new, failed or cancelled) come first, newest on top.
  const latest = latestJobs(jobs)
  const known = new Set(datasets.map((row) => row.slug))
  const unlisted = [...latest.values()].filter((job) => !known.has(job.slug)).sort((a, b) => b.started_at - a.started_at)
  const fromJob = (job: BuildJob) => {
    const [start, end] = requestRange(job)
    refill({ source: job.request.source, app_id: job.request.app_id, title: job.request.title || job.request.app_id, start, end, request: job.request })
  }
  const progress = (job: BuildJob, label: string, onDelete?: () => void) => <BuildProgress key={job.job_id} initial={job} label={label}
    onResume={(request) => { if (info.builds_enabled) void start(request) }} busy={busy || !info.builds_enabled} onUpdate={onUpdate}
    onRebuild={info.builds_enabled ? fromJob : undefined} onDelete={onDelete} />
  function datasetRow(row: Dataset) {
    const sourceName = row.source_type === 'steam' ? 'steam' : 'gplay'
    // Only a dataset named for its one app can be rebuilt from here (custom and protected ones cannot).
    const app = row.app_id && !row.protected && resultSlug({ source: sourceName, app_id: row.app_id }) === row.slug ? row.app_id : null
    const job = latest.get(row.slug)
    return <DatasetRow label={datasetLabel(row)} slug={row.slug} start={row.start_date} end={row.end_date} rebuildDisabled={!canRebuild}
      onRebuild={app && info.builds_enabled ? () => refill({ source: sourceName, app_id: app, title: row.title, start: row.start_date, end: row.end_date, request: job?.request }) : undefined} onDelete={askDelete(row)} />
  }
  return <section className="page build-page">
    <div className="build-main" ref={top}>
    <h1 className="page-title build-title"><span aria-hidden="true">Research</span><DotWord words={SUBJECTS} /><span className="sr-only">Research a game or app</span></h1>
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
    {/* One field: the hub reads a store link or ID first and only falls back to a name search.
        An offline hub has no name search, so the field asks for a link or ID instead. */}
    <form className="build-search" onSubmit={(event) => { void search(event, query) }}>
      <label htmlFor="store-search">{info.search_enabled ? 'Search by name' : 'Store link or ID'}</label>
      <div className="ask-controls"><input id="store-search" value={query} minLength={2} maxLength={100} required aria-describedby="store-search-hint" disabled={disabled} onChange={(event) => setQuery(event.target.value)} />
        <button disabled={disabled} aria-busy={searching}>{searching ? 'Searching…' : 'Search'}</button></div>
      <p className="quiet build-hint" id="store-search-hint">{info.search_enabled ? 'Links/IDs are also accepted'
        : 'This hub is offline, so name search is off. Paste a store link or ID.'}</p>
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
          {/* Days gives way to the calendar while Advanced options are open. */}
          {!advanced && <label>Days<input type="number" min={1} step={1} required value={daysText ?? spanDays(startDay, endDay)}
            aria-describedby={endDay !== todayUtc() ? 'build-days-end' : undefined}
            onChange={(event) => changeDays(event.target.value)} onBlur={() => setDaysText(null)} /></label>}
          <label>Review limit<input type="number" min={1} step={1} required value={Number.isNaN(options.max_items) ? '' : options.max_items} onChange={(event) => update('max_items', event.target.valueAsNumber)} /></label>
        </div>
        {!advanced && endDay !== todayUtc() && <p className="quiet build-hint" id="build-days-end">
          The days end on {formatDay(endDay, { month: 'short', day: 'numeric', year: 'numeric' })}; change that under Advanced options.</p>}
        <details className="build-advanced" open={advanced} onToggle={(event) => { setAdvanced(event.currentTarget.open); setDaysText(null) }}>
          <summary>
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3.5l4.5 4.5L6 12.5" fill="none" stroke="currentColor" strokeWidth="2" /></svg>
            Advanced options
          </summary>
          <div className="build-fields">
            {advanced && <div className="build-field-wide"><label htmlFor="build-dates">Date range</label>
              <DateRangePicker id="build-dates" start={options.start} end={options.end} max={todayUtc()}
                onChange={(start, end) => setOptions((current) => ({ ...current, start, end }))} /></div>}
            {source === 'steam' ? <label>Language<input required minLength={2} maxLength={20} pattern="[a-z]{2,20}" value={options.language} onChange={(event) => update('language', event.target.value)} /></label> : <>
              <label>Language<input required pattern="[a-z]{2}(-[A-Z]{2})?" value={options.lang} onChange={(event) => update('lang', event.target.value)} /></label>
              <label>Region<input required pattern="[a-z]{2}" value={options.country} onChange={(event) => update('country', event.target.value)} /></label>
            </>}
          </div>
        </details>
        <p className="quiet build-hint">{source === 'steam'
          ? 'Use the reviews within the selected days; above your review limit, the same share of every day. Fewer may be available.'
          : 'Use the newest reviews within the selected days, up to your review limit. Fewer may be available.'}</p>
      </fieldset>
      {!info.builds_enabled && <p className="quiet">Builds are off on this hub.</p>}
      <div className="build-actions">
        <button className="btn-primary" disabled={!body || busy || running || selected?.protected || !info.builds_enabled}>{busy ? 'Starting…' : 'Build'}</button>
        {body && selected?.exists && !selected.protected && <button type="button" ref={rebuildButton} disabled={busy || running || !info.builds_enabled} onClick={() => setRebuild({ ...body, rebuild: true })}>Rebuild</button>}
      </div>
      {runningJob && <p className="build-note" role="status">{jobLabel(runningJob)} is still building. Wait for it to finish, or cancel it, before starting another.</p>}
    </form>
    {error && <p role="alert" className="error">{error}</p>}
    {exists && <div className="build-actions build-exists">{exists.complete && <button onClick={() => openDataset(resultSlug(exists.request))}>Open {exists.request.title || exists.request.app_id}</button>}<button disabled={busy || running || !info.builds_enabled} onClick={() => setRebuild({ ...exists.request, rebuild: true })}>Rebuild</button></div>}
    </div>
    {historyError && <p role="alert">{historyError} <button onClick={() => setHistoryGeneration((value) => value + 1)}>Retry recent builds</button></p>}
    {(unlisted.length > 0 || datasets.length > 0) && <ul className="build-list" aria-label="Datasets">
      {unlisted.map((job) => <li key={job.slug}>{progress(job, jobLabel(job))}</li>)}
      {datasets.map((row) => {
        const job = latest.get(row.slug)
        return <li key={row.slug}>{job ? progress(job, datasetLabel(row), askDelete(row)) : datasetRow(row)}</li>
      })}
    </ul>}
    </div>
    <YarnHero />
    <RebuildDialog request={rebuild} disabled={busy || running || !info.builds_enabled} onCancel={() => setRebuild(null)} onConfirm={() => {
      if (!rebuild || busy || running || !info.builds_enabled) return
      setRebuild(null)
      void start(rebuild)
    }} />
    <DeleteDialog label={deleting && datasetLabel(deleting)} busy={deleteBusy} error={deleteError}
      onCancel={() => setDeleting(null)} onConfirm={() => { void confirmDelete() }} />
  </section>
}
