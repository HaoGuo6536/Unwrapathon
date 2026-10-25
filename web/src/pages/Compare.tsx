import { useEffect, useRef, useState } from 'react'
import { ApiError, errorMessage } from '../api/client'
import { cancelComparison, GAME_INSPIRED_PROPOSAL_VERSION, GAMEPLAY_PROFILE_EXTRACTOR_VERSION, GAMEPLAY_SCOPE_VERSION, getComparison, getComparisonContext, submitComparison } from '../api/comparison'
import type { ComparisonJob, ProblemProfile } from '../api/comparison'
import type { HubMode } from '../api/hub'
import type { Theme } from '../api/types'
import { ComparisonPanel } from '../components/ComparisonPanel'
import { LoadState } from '../components/LoadState'

type Entry = { job?: ComparisonJob; proposalJob?: ComparisonJob; proposalPending?: boolean; error?: string }
const submissions = new Map<string, Promise<ComparisonJob>>()
const skipReasons: Record<string, string> = {
  no_supported_problem: 'No supported gameplay complaint was identified.',
  technical_defect: 'Technical fault, outside gameplay-design comparison.',
  insufficient_detail: 'The feedback needs more detail.',
  eligibility_unclear: 'The gameplay issue is unclear.',
}
const terminal = (job: ComparisonJob) => job.state !== 'running'
class SnapshotChanged extends Error {}
function describeFailure(failure: unknown) {
  if (failure instanceof ApiError && failure.body && typeof failure.body === 'object' && 'detail' in failure.body) {
    const detail = failure.body.detail
    if (detail && typeof detail === 'object' && 'message' in detail && typeof detail.message === 'string') return detail.message
  }
  return errorMessage(failure)
}
const issue = (job: ComparisonJob) => !job.stale && job.selection?.mode === 'automatic'
  ? job.profiles.find((profile) => profile.profile_id === job.selection?.profile_id
    && profile.scope_version === GAMEPLAY_SCOPE_VERSION && profile.extractor_version === GAMEPLAY_PROFILE_EXTRACTOR_VERSION
    && profile.eligibility === 'mechanics_balance' && profile.specificity === 'specific') : undefined
const checkedCases = (job: ComparisonJob) => job.historical === false && job.result?.cases.some((item) =>
  item.attribution === 'passed' && item.semantic_support === 'supported' && item.eligibility === 'mechanics_balance'
  && item.mechanic_fit === 'central_mechanic' && item.hypothesis.trim())
const hasProposal = (job: ComparisonJob, profile: ProblemProfile) => job.proposal?.profile_id === profile.profile_id
  && job.proposal.proposal_version === GAME_INSPIRED_PROPOSAL_VERSION
  && job.proposal.evidence_status === 'unverified_game_inspiration' && job.proposal.outcome_status === 'unknown'
const storageKey = (dataset: string, id: string) => `unwrapathon.automatic-comparison.v1:${dataset}:${id}`

async function automaticJob(dataset: string, id: string, runHash: string, signal: AbortSignal) {
  const context = await getComparisonContext(dataset, 'theme', id, signal)
  signal.throwIfAborted()
  if (!context.available || !context.run_hash || context.scope_version !== GAMEPLAY_SCOPE_VERSION) {
    throw new Error(context.reason || 'This theme is unavailable for the current comparison version.')
  }
  if (context.run_hash !== runHash) throw new SnapshotChanged('The dataset changed during screening. No later themes were submitted.')
  const key = storageKey(dataset, id)
  let saved: { id: string; runHash: string } | null = null
  try { saved = JSON.parse(sessionStorage.getItem(key) ?? 'null') } catch { /* Server cache still protects unavailable browser storage. */ }
  if (saved?.id && saved.runHash === context.run_hash) return getComparison(saved.id, signal)
  const binding = `${key}:${context.run_hash}`
  let pending = submissions.get(binding)
  if (!pending) {
    // Only the finite active queue calls this. Keep the response even after navigation
    // so its ID can be saved and an already-started worker can be cancelled.
    pending = submitComparison({ dataset, scope_kind: 'theme', scope_id: id, expected_run_hash: context.run_hash, auto_compare: true })
    submissions.set(binding, pending)
    const created = pending
    void created.catch(() => { if (submissions.get(binding) === created) submissions.delete(binding) })
  }
  const job = await pending
  try { sessionStorage.setItem(key, JSON.stringify({ id: job.id, runHash: context.run_hash })) } catch { /* Optional client cache. */ }
  return job
}
async function proposalJob(dataset: string, id: string, runHash: string, original: ComparisonJob, profile: ProblemProfile, signal: AbortSignal) {
  signal.throwIfAborted()
  const profileHash = original.selection!.profile_sha256
  const key = `${storageKey(dataset, id)}:proposal:${profileHash}:${GAME_INSPIRED_PROPOSAL_VERSION}:${original.id}`
  let saved: { id: string; runHash: string } | null = null
  try { saved = JSON.parse(sessionStorage.getItem(key) ?? 'null') } catch { /* Server cache remains authoritative. */ }
  if (saved?.id && saved.runHash === runHash) return getComparison(saved.id, signal)
  let pending = submissions.get(key)
  if (!pending) {
    pending = submitComparison({ dataset, scope_kind: 'theme', scope_id: id, expected_run_hash: runHash,
      proposal_only: true, profile_job_id: original.id, profile_id: profile.profile_id })
    submissions.set(key, pending)
    const created = pending
    void created.catch(() => { if (submissions.get(key) === created) submissions.delete(key) })
  }
  const job = await pending
  try { sessionStorage.setItem(key, JSON.stringify({ id: job.id, runHash })) } catch { /* Optional browser cache. */ }
  return job
}
function pause(signal: AbortSignal) {
  return new Promise<void>((resolve) => {
    const done = () => { clearTimeout(timer); signal.removeEventListener('abort', done); resolve() }
    const timer = setTimeout(done, 1000)
    signal.addEventListener('abort', done, { once: true })
    if (signal.aborted) done()
  })
}

export function Compare({ mode, themes, loading, error, retry }: {
  mode: HubMode; themes: Theme[]; loading: boolean; error: string; retry: () => void
}) {
  const game = mode.datasets.find((row) => row.slug === mode.selected && row.source_type === 'steam')
  const dataset = game?.slug
  const topThemes = themes.filter((theme) => theme.parent_theme_id === null)
  const ids = JSON.stringify(topThemes.map((theme) => theme.theme_id))
  const [entries, setEntries] = useState<Record<string, Entry>>({})
  const [owner, setOwner] = useState<{ dataset: string; themes: Theme[]; runHash: string | null } | null>(null)
  const [progress, setProgress] = useState({ running: false, stopped: false, finished: false, index: 0, error: '' })
  const [version, setVersion] = useState(0)
  const stop = useRef<(() => void) | null>(null)
  useEffect(() => {
    if (!dataset || loading || error) return
    const scopes: string[] = JSON.parse(ids)
    const controller = new AbortController()
    let disposed = false, active: { id: string; job: ComparisonJob } | null = null, currentId = ''
    const cancelled = new Set<string>()
    const cancelActive = () => {
      if (!active || active.job.state !== 'running' || cancelled.has(active.job.id)) return
      const current = active
      cancelled.add(current.job.id)
      void cancelComparison(current.job.id).then((job) => {
        if (!disposed) setEntries((old) => ({ ...old, [current.id]: { ...old[current.id],
          ...(current.job.kind === 'proposal' ? { proposalJob: job, proposalPending: false } : { job }) } }))
      }).catch(() => { /* The saved job ID remains available for a later passive read. */ })
    }
    stop.current = () => {
      controller.abort(); cancelActive()
      if (!disposed) setProgress((old) => ({ ...old, running: false, stopped: true }))
    }
    // StrictMode cleans up its first effect before this timer can submit anything.
    const timer = setTimeout(() => { void (async () => {
      setOwner({ dataset, themes, runHash: null }); setEntries({})
      setProgress({ running: true, stopped: false, finished: false, index: 0, error: '' })
      try {
        if (!scopes.length) { setProgress((old) => ({ ...old, running: false, finished: true })); return }
        currentId = scopes[0]
        const first = await getComparisonContext(dataset, 'theme', scopes[0], controller.signal)
        controller.signal.throwIfAborted()
        if (!first.available || !first.run_hash || first.scope_version !== GAMEPLAY_SCOPE_VERSION) {
          throw new Error(first.reason || 'This dataset is unavailable for comparison.')
        }
        const runHash = first.run_hash
        setOwner({ dataset, themes, runHash })
        for (const [index, id] of scopes.entries()) {
          controller.signal.throwIfAborted()
          currentId = id
          setProgress((old) => ({ ...old, index }))
          let job = await automaticJob(dataset, id, runHash, controller.signal)
          active = { id, job }
          if (controller.signal.aborted) { cancelActive(); return }
          if (job.dataset !== dataset || job.scope_id !== id || job.scope_kind !== 'theme' || job.run_hash !== runHash || job.stale) {
            throw new SnapshotChanged('Saved comparison no longer matches this dataset snapshot. Screening stopped.')
          }
          setEntries((old) => ({ ...old, [id]: { job } }))
          while (!terminal(job)) {
            await pause(controller.signal)
            controller.signal.throwIfAborted()
            job = await getComparison(job.id, controller.signal)
            controller.signal.throwIfAborted()
            active = { id, job }
            if (job.run_hash !== runHash || job.stale) throw new SnapshotChanged('The dataset changed during comparison. Screening stopped.')
            setEntries((old) => ({ ...old, [id]: { job } }))
          }
          active = null
          const profile = issue(job)
          if (profile && !checkedCases(job) && !hasProposal(job, profile)) {
            setEntries((old) => ({ ...old, [id]: { ...old[id], proposalPending: true } }))
            let draft = await proposalJob(dataset, id, runHash, job, profile, controller.signal)
            active = { id, job: draft }
            if (controller.signal.aborted) { cancelActive(); return }
            const validateDraft = () => {
              if (draft.dataset !== dataset || draft.scope_id !== id || draft.scope_kind !== 'theme'
                || draft.run_hash !== runHash || draft.stale || draft.profile_job_id !== job.id
                || draft.proposal && draft.proposal.profile_id !== profile.profile_id) {
                throw new SnapshotChanged('The proposal no longer matches its original issue. Screening stopped.')
              }
            }
            validateDraft()
            setEntries((old) => ({ ...old, [id]: { ...old[id], proposalJob: draft, proposalPending: false } }))
            while (!terminal(draft)) {
              await pause(controller.signal); controller.signal.throwIfAborted()
              draft = await getComparison(draft.id, controller.signal)
              controller.signal.throwIfAborted(); active = { id, job: draft }; validateDraft()
              setEntries((old) => ({ ...old, [id]: { ...old[id], proposalJob: draft } }))
            }
            active = null
          }
        }
        if (!disposed) setProgress((old) => ({ ...old, running: false, finished: true }))
      } catch (failure) {
        if (!controller.signal.aborted && !disposed) {
          const message = describeFailure(failure)
          if (failure instanceof SnapshotChanged) setOwner((old) => old ? { ...old, runHash: null } : old)
          if (currentId) setEntries((old) => ({ ...old, [currentId]: { ...old[currentId], proposalPending: false, error: message } }))
          cancelActive()
          setProgress((old) => ({ ...old, running: false, stopped: true, error: message }))
        }
        if (controller.signal.aborted && !disposed && currentId) {
          setEntries((old) => ({ ...old, [currentId]: { ...old[currentId], proposalPending: false } }))
        }
      }
    })() }, 0)
    return () => {
      disposed = true; clearTimeout(timer); controller.abort(); cancelActive(); stop.current = null
    }
  }, [dataset, ids, themes, loading, error, version])
  const owned = owner?.dataset === dataset && owner?.themes === themes
  const visibleEntries = owned ? entries : {}
  const visibleProgress = owned ? progress : { running: false, stopped: false, finished: false, index: 0, error: '' }
  const completed = topThemes.filter((theme) => visibleEntries[theme.theme_id]?.job && terminal(visibleEntries[theme.theme_id].job!)).length
  const skipped = topThemes.filter((theme) => {
    const job = visibleEntries[theme.theme_id]?.job
    return job?.state === 'completed' && !issue(job) && !!skipReasons[job.reason ?? '']
  })
  const failed = topThemes.filter((theme) => {
    const entry = visibleEntries[theme.theme_id], job = entry?.job
    return !!entry?.error || !!entry?.proposalJob && ['failed', 'cancelled', 'interrupted'].includes(entry.proposalJob.state)
      || !!job && (['failed', 'cancelled', 'interrupted'].includes(job.state) || job.stale
      || job.historical && !issue(job)
      || job.state === 'completed' && !issue(job) && !skipReasons[job.reason ?? ''])
  })
  const cards = topThemes.filter((theme) => {
    const job = visibleEntries[theme.theme_id]?.job
    return job && job.run_hash === owner?.runHash && issue(job)
  })
  return <section className="page" aria-labelledby="compare-heading">
    <h1 className="page-title" id="compare-heading">Compare</h1>
    <p className="page-lede">Gameplay issues and game-inspired ideas to test.</p>
    {!mode.info ? <p className="notice">Comparisons require hub mode.</p>
      : !game ? <p className="notice">Choose a Steam game using Dataset above to see its gameplay comparisons.</p> : <>
        <LoadState loading={loading} error={error} retry={retry} />
        {!loading && !error && <>
          <div className="compare-progress" aria-live="polite">
            {visibleProgress.running && <p role="status">Screening and comparing theme {Math.min(visibleProgress.index + 1, topThemes.length)} of {topThemes.length}…</p>}
            <p>{completed} of {topThemes.length} themes screened · {cards.length} clear issues · {skipped.length} skipped · {failed.length} failed or stopped.</p>
            {visibleProgress.running && <button onClick={() => stop.current?.()}>Stop comparisons</button>}
            {visibleProgress.stopped && <><p className="notice">Screening stopped. Remaining themes have not been submitted. Failed or cancelled jobs will not retry automatically.</p>
              <button onClick={() => setVersion((old) => old + 1)}>Continue remaining themes</button></>}
            {visibleProgress.error && <p role="alert" className="error">{visibleProgress.error}</p>}
          </div>
          {!topThemes.length && <p className="notice">This run has no themes to compare.</p>}
          {visibleProgress.finished && !cards.length && !failed.length && topThemes.length > 0 && <p>No supported clear gameplay issues were identified in these themes.</p>}
          {skipped.length > 0 && <details><summary>Skipped themes · {skipped.length}</summary>{skipped.map((theme) => <p key={theme.theme_id}>{theme.label?.label || theme.theme_id}: {skipReasons[visibleEntries[theme.theme_id].job!.reason!]}</p>)}</details>}
          {failed.length > 0 && <details><summary>Failed or stopped themes · {failed.length}</summary>{failed.map((theme) => {
            const entry = visibleEntries[theme.theme_id]
            const proposalFailure = entry.proposalJob && ['failed', 'cancelled', 'interrupted'].includes(entry.proposalJob.state)
              ? entry.proposalJob.error || `Proposal ${entry.proposalJob.state}` : null
            return <p key={theme.theme_id}><a href={`#/themes/${encodeURIComponent(theme.theme_id)}`}>{theme.label?.label || theme.theme_id}</a>: {entry.error || proposalFailure || entry.job?.error || (entry.job?.stale ? 'Evidence changed.' : entry.job?.historical ? 'Saved comparison uses an earlier version.' : entry.job?.state)}</p>
          })}</details>}
          {cards.map((theme) => <article className="compare-feed-item" key={theme.theme_id}>
            <h2 className="section-title">{theme.label?.label || theme.theme_id}</h2>
            <ComparisonPanel dataset={dataset!} scopeKind="theme" scopeId={theme.theme_id} managedJob={visibleEntries[theme.theme_id].job!}
              managedProposalJob={visibleEntries[theme.theme_id].proposalJob}
              managedProposalPending={visibleEntries[theme.theme_id].proposalPending}
              onManagedProposalUpdate={(proposalJob) => setEntries((old) => ({ ...old, [theme.theme_id]: { ...old[theme.theme_id], proposalJob } }))}
              onManagedUpdate={(job) => setEntries((old) => ({ ...old, [theme.theme_id]: { ...old[theme.theme_id], job } }))} />
            <a href={`#/themes/${encodeURIComponent(theme.theme_id)}`}>Adjust issue or open reviews →</a>
          </article>)}
        </>}
      </>}
  </section>
}
