import { useEffect, useRef, useState } from 'react'
import { errorMessage, isAbortError } from '../api/client'
import { cancelBuild, getBuild, isActive, openDataset } from '../api/hub'
import type { BuildJob, BuildRequest } from '../api/types'
import { notifyError } from '../toast'
import { rangeText, requestRange } from '../dates'

// Pipeline stages in order, each with the line shown under the bar while it runs.
const stages = [
  ['pull', 'Fetching reviews'], ['ingest', 'Preparing records'], ['embed', 'Embedding text'], ['themes', 'Finding themes'],
  ['temporal', 'Tracking changes'], ['label', 'Labelling themes'], ['purity', 'Checking membership'], ['group', 'Grouping topics'],
  ['report', 'Writing report'], ['unwrapped', 'Building recap'], ['rehearse', 'Rehearsing note card'],
]
const stateNames = { queued: 'Queued', running: 'Running', succeeded: 'Build complete', failed: 'Build failed',
  quota_stopped: 'Quota stop', capped: 'Answer cap reached', cancelled: 'Build cancelled', interrupted: 'Build interrupted' }
const FAILED_STATES = new Set<BuildJob['state']>(['failed', 'quota_stopped', 'capped', 'interrupted'])

// A built dataset: its name and date range, a Rebuild that refills the form above, a Delete that
// asks first, and a chevron that opens it.
export function DatasetRow({ label, slug, start, end, onRebuild, rebuildDisabled, onDelete }: {
  label: string; slug: string; start?: string | null; end?: string | null; onRebuild?: () => void; rebuildDisabled?: boolean
  onDelete?: () => void
}) {
  return <div className="build-row build-row-done">
    <div className="build-row-text">
      <span className="build-row-title">{label}</span>
      {start && end && <span className="build-row-dates">{rangeText(start, end)}</span>}
    </div>
    {onRebuild && <button type="button" className="btn-sm build-row-rebuild" aria-label={`Rebuild ${label}`} disabled={rebuildDisabled} onClick={onRebuild}>Rebuild</button>}
    {onDelete && <button type="button" className="btn-sm build-row-delete" aria-label={`Delete ${label}`} onClick={onDelete}>Delete</button>}
    <button type="button" className="build-row-open" aria-label={`Open ${label}`} onClick={() => openDataset(slug)}>
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M9 5l7 7-7 7" /></svg>
    </button>
  </div>
}

export function BuildProgress({ initial, label, onResume, busy, onUpdate, onRebuild, onDelete }: {
  initial: BuildJob; label: string; onResume: (request: BuildRequest) => void; busy: boolean; onUpdate?: (job: BuildJob) => void
  onRebuild?: (job: BuildJob) => void; onDelete?: () => void
}) {
  const [job, setJob] = useState(initial)
  // The page needs the live state: it never starts a second build while this one runs.
  useEffect(() => { onUpdate?.(job) }, [job, onUpdate])
  const [error, setError] = useState('')
  const [generation, setGeneration] = useState(0)
  const [cancelling, setCancelling] = useState(false)
  const polling = useRef<{ controller: AbortController; timer?: ReturnType<typeof setTimeout> } | null>(null)
  const watched = useRef(initial)
  useEffect(() => {
    const controller = new AbortController()
    const session: NonNullable<typeof polling.current> = { controller }
    polling.current = session
    async function poll() {
      try {
        const next = await getBuild(initial.job_id, controller.signal)
        if (controller.signal.aborted) return
        // A build seen running that then stops short gets a popup, not only a line in the panel.
        if (isActive(watched.current) && FAILED_STATES.has(next.state)) {
          notifyError(`${stateNames[next.state]}: ${next.request.title || next.slug}`,
            next.error || next.hint || 'See the build log for details.')
        }
        watched.current = next
        setJob(next)
        setError('')
        if (isActive(next)) session.timer = setTimeout(poll, 2000)
      } catch (err) { if (!controller.signal.aborted && !isAbortError(err)) setError(errorMessage(err)) }
    }
    void poll()
    return () => { controller.abort(); clearTimeout(session.timer) }
  }, [initial.job_id, generation])
  useEffect(() => {
    const controller = new AbortController()
    if (cancelling) cancelBuild(job.job_id, controller.signal).then((next) => {
      if (!controller.signal.aborted) {
        if (!isActive(next)) { polling.current?.controller.abort(); clearTimeout(polling.current?.timer) }
        setJob(next); setCancelling(false)
      }
    }).catch((err) => { if (!controller.signal.aborted) { setError(errorMessage(err)); setCancelling(false) } })
    return () => controller.abort()
  }, [cancelling, job.job_id])
  const active = isActive(job)
  if (job.state === 'succeeded') {
    const [start, end] = requestRange(job)
    return <div className="build-progress build-progress-done">
      <DatasetRow label={label} slug={job.slug} start={start} end={end} rebuildDisabled={busy} onRebuild={onRebuild && (() => onRebuild(job))} onDelete={onDelete} />
      {job.summary.source_exhausted && <p className="build-note">
        All {job.summary.selected_reviews?.toLocaleString('en-US')} available reviews in the selected {job.request.days} days were used. The source returned no more reviews in that window.
      </p>}
    </div>
  }
  // One bar: the share of this build's stages that are done. Rehearsal counts only when requested.
  const planned = stages.filter(([key]) => key !== 'rehearse' || (!job.request.offline && job.request.rehearse_c8))
  const done = planned.filter(([key]) => job.stages_done.includes(key)).length
  const percent = Math.round(100 * done / planned.length)
  const step = job.state === 'queued' ? 'Queued…' : active ? `${stages.find(([key]) => key === job.stage)?.[1] ?? job.stage}…` : stateNames[job.state]
  return <div className="build-progress">
    <div className="build-row">
      <span className="build-row-title">{label}</span>
      <div className="build-bar" role="progressbar" aria-label={`${label} build progress`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent} aria-valuetext={step}
        data-state={job.state}><span style={{ transform: `scaleX(${percent / 100})` }} /></div>
    </div>
    <p className="build-step" aria-live="polite" aria-atomic="true">{step}</p>
    {/* Counts only matter while the build runs. */}
    {active && <div className="build-stats">
      {job.raw.records !== null && <p>Processing {job.raw.records.toLocaleString('en-US')} records…</p>}
      {active && job.stage === 'pull' && job.raw.fetched_reviews != null && <p>
        Collected {job.raw.fetched_reviews.toLocaleString('en-US')} reviews · {job.raw.fetched_pages?.toLocaleString('en-US')} pages
      </p>}
      <p>{Math.floor(job.elapsed_s)} s elapsed</p>
      <p>Classification progress {job.gemini_answers} / {job.call_cap}</p>
    </div>}
    {job.error && <p className="error">{job.error}</p>}
    {job.hint && <p className="build-note">{job.hint}</p>}
    {active && job.raw.cached_today && !job.hint?.includes("today's pull") && <p className="build-note">Reusing today's pull.</p>}
    <div className="build-actions">
      {active ? <button disabled={cancelling} onClick={() => setCancelling(true)}>{cancelling ? 'Cancelling…' : 'Cancel'}</button> :
        <button disabled={busy} onClick={() => onResume({ ...job.request, rebuild: true })}>Resume</button>}
      {/* A dataset whose rebuild stopped short is still built; it can still be deleted. */}
      {!active && onDelete && <button type="button" className="build-row-delete" aria-label={`Delete ${label}`} onClick={onDelete}>Delete</button>}
    </div>
    {error && <p role="alert" className="error">{error} <button onClick={() => setGeneration((value) => value + 1)}>Retry progress</button></p>}
  </div>
}
