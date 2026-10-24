import { useEffect, useRef, useState } from 'react'
import { errorMessage, isAbortError } from '../api/client'
import { cancelBuild, getBuild, isActive, openDataset } from '../api/hub'
import type { BuildJob, BuildRequest } from '../api/types'

const stages = [
  ['pull', 'Fetch reviews'], ['ingest', 'Prepare records'], ['embed', 'Embed text'], ['themes', 'Find themes'],
  ['temporal', 'Track changes'], ['label', 'Label themes'], ['purity', 'Check membership'], ['group', 'Group topics'],
  ['report', 'Write report'], ['unwrapped', 'Build recap'], ['rehearse', 'Rehearse note card'],
]
const stateNames = { queued: 'Queued', running: 'Running', succeeded: 'Build complete', failed: 'Build failed',
  quota_stopped: 'Quota stop', capped: 'Answer cap reached', cancelled: 'Build cancelled', interrupted: 'Build interrupted' }

export function BuildProgress({ initial, onResume, busy }: { initial: BuildJob; onResume: (request: BuildRequest) => void; busy: boolean }) {
  const [job, setJob] = useState(initial)
  const [error, setError] = useState('')
  const [generation, setGeneration] = useState(0)
  const [cancelling, setCancelling] = useState(false)
  const polling = useRef<{ controller: AbortController; timer?: ReturnType<typeof setTimeout> } | null>(null)
  useEffect(() => {
    const controller = new AbortController()
    const session: NonNullable<typeof polling.current> = { controller }
    polling.current = session
    async function poll() {
      try {
        const next = await getBuild(initial.job_id, controller.signal)
        if (controller.signal.aborted) return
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
  return <section className="insight-card build-progress" aria-labelledby="build-progress-heading">
    <h2 id="build-progress-heading">{title}</h2>
    <p aria-live="polite" aria-atomic="true">{stateNames[job.state]}{active ? ` · ${stages.find(([key]) => key === job.stage)?.[1] ?? job.stage}` : ''}</p>
    <p>{Math.floor(job.elapsed_s)} s elapsed · Model answers: {job.gemini_answers} / {job.call_cap}</p>
    {job.raw.records !== null && <p>Raw records: {job.raw.records.toLocaleString('en-US')}</p>}
    <ol className="build-stages">{stages.map(([key, name]) => {
      const done = job.stages_done.includes(key)
      const current = active && job.stage === key
      return <li key={key} aria-current={current ? 'step' : undefined} data-state={done ? 'done' : current ? 'current' : 'pending'}>
        <span>{done ? 'Done' : current ? 'Current' : 'Pending'}</span> {name}
        {key === 'rehearse' && (job.request.offline || !job.request.rehearse_c8) && ' (not requested for this build)'}
      </li>
    })}</ol>
    {job.error && <p className="error">{job.error}</p>}
    {job.hint && <p>{job.hint}</p>}
    {job.raw.cached_today && !job.hint?.includes("today's pull") && <p>This rebuild reuses today's pull; its window and limit stay as first pulled.</p>}
    {job.state === 'succeeded' && <>
      <p>{job.summary.records} records · {job.summary.themes} themes · {job.summary.topics} topics</p>
      <ul>{Object.entries(job.summary.verdicts).map(([verdict, count]) => <li key={verdict}>{verdict}: {count}</li>)}</ul>
      <button className="btn-primary" onClick={() => openDataset(job.slug)}>Open {title}</button>
      {job.summary.pulled_days != null && job.summary.pulled_days < 365 && <button disabled={busy}
        onClick={() => onResume({ ...job.request, rebuild: true, chunk_days: 0,
          days: Math.min(365, (job.summary.pulled_days ?? 0) + 30) })}>
        Add 30 more days (now {job.summary.pulled_days})</button>}
    </>}
    {active ? <button disabled={cancelling} onClick={() => setCancelling(true)}>{cancelling ? 'Cancelling…' : 'Cancel'}</button> :
      job.state !== 'succeeded' && <button disabled={busy} onClick={() => onResume({ ...job.request, rebuild: true })}>Resume</button>}
    {error && <p role="alert" className="error">{error} <button onClick={() => setGeneration((value) => value + 1)}>Retry progress</button></p>}
    <details className="computation"><summary>Last 20 log lines</summary><pre>{job.log_tail?.slice(-20).join('\n') || 'No log lines yet.'}</pre></details>
  </section>
}
