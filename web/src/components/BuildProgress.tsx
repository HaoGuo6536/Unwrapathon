import { useEffect, useRef, useState } from 'react'
import { errorMessage, isAbortError } from '../api/client'
import { cancelBuild, getBuild, isActive, openDataset } from '../api/hub'
import type { BuildJob, BuildRequest } from '../api/types'
import { notifyError } from '../toast'

// Pipeline stages in order, each with the line shown under the bar while it runs.
const stages = [
  ['pull', 'Fetching reviews'], ['ingest', 'Preparing records'], ['embed', 'Embedding text'], ['themes', 'Finding themes'],
  ['temporal', 'Tracking changes'], ['label', 'Labelling themes'], ['purity', 'Checking membership'], ['group', 'Grouping topics'],
  ['report', 'Writing report'], ['unwrapped', 'Building recap'], ['rehearse', 'Rehearsing note card'],
]
const stateNames = { queued: 'Queued', running: 'Running', succeeded: 'Build complete', failed: 'Build failed',
  quota_stopped: 'Quota stop', capped: 'Answer cap reached', cancelled: 'Build cancelled', interrupted: 'Build interrupted' }
const FAILED_STATES = new Set<BuildJob['state']>(['failed', 'quota_stopped', 'capped', 'interrupted'])

export function BuildProgress({ initial, onResume, busy, onUpdate }: {
  initial: BuildJob; onResume: (request: BuildRequest) => void; busy: boolean; onUpdate?: (job: BuildJob) => void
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
  const title = job.request.title || job.slug
  // One bar: the share of this build's stages that are done. Rehearsal counts only when requested.
  const planned = stages.filter(([key]) => key !== 'rehearse' || (!job.request.offline && job.request.rehearse_c8))
  const done = job.state === 'succeeded' ? planned.length : planned.filter(([key]) => job.stages_done.includes(key)).length
  const percent = Math.round(100 * done / planned.length)
  const step = job.state === 'queued' ? 'Queued…' : active ? `${stages.find(([key]) => key === job.stage)?.[1] ?? job.stage}…` : stateNames[job.state]
  const records = job.state === 'succeeded' ? `Processed ${(job.summary.records ?? job.raw.records ?? 0).toLocaleString('en-US')} records`
    : active && job.raw.records !== null ? `Processing ${job.raw.records.toLocaleString('en-US')} records…` : null
  return <section className="build-progress" aria-labelledby="build-progress-heading">
    <h2 id="build-progress-heading">{title}</h2>
    <div className="build-bar" role="progressbar" aria-label="Build progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent} aria-valuetext={step}
      data-state={job.state}><span style={{ transform: `scaleX(${percent / 100})` }} /></div>
    <p className="build-step" aria-live="polite" aria-atomic="true">{step}</p>
    <div className="build-stats">
      {records && <p>{records}</p>}
      <p>{Math.floor(job.elapsed_s)} s elapsed</p>
      <p>Classification progress {job.gemini_answers} / {job.call_cap}</p>
    </div>
    {job.error && <p className="error">{job.error}</p>}
    {job.hint && <p className="build-note">{job.hint}</p>}
    {job.raw.cached_today && !job.hint?.includes("today's pull") && <p className="build-note">Reusing today's pull.</p>}
    <div className="build-actions">
      {job.state === 'succeeded' && <>
        <button className="btn-primary" onClick={() => openDataset(job.slug)}>Open {title}</button>
        {job.summary.pulled_days != null && job.summary.pulled_days < 365 && <button disabled={busy}
          onClick={() => onResume({ ...job.request, rebuild: true, chunk_days: 0,
            days: Math.min(365, (job.summary.pulled_days ?? 0) + 30) })}>
          Add 30 days</button>}
      </>}
      {active ? <button disabled={cancelling} onClick={() => setCancelling(true)}>{cancelling ? 'Cancelling…' : 'Cancel'}</button> :
        job.state !== 'succeeded' && <button disabled={busy} onClick={() => onResume({ ...job.request, rebuild: true })}>Resume</button>}
    </div>
    {error && <p role="alert" className="error">{error} <button onClick={() => setGeneration((value) => value + 1)}>Retry progress</button></p>}
    <details className="build-log"><summary>Log</summary><pre>{job.log_tail?.slice(-20).join('\n') || 'No log lines yet.'}</pre></details>
  </section>
}
