import { useEffect, useId, useRef, useState } from 'react'
import { ApiError, errorMessage } from '../api/client'
import { cancelComparison, GAME_INSPIRED_PROPOSAL_VERSION, GAMEPLAY_SCOPE_VERSION, getComparison, getComparisonContext, submitComparison } from '../api/comparison'
import type { ComparisonDocument, ComparisonJob, ComparisonResult, ComparisonScope, InterventionCase, ProblemProfile } from '../api/comparison'
import { humanDate } from '../presentation'

const reasons: Record<string, string> = {
  insufficient_detail: 'The reviews do not yet describe a specific gameplay issue. Choose another grounded issue before searching.',
  technical_defect: 'This describes a technical fault. Gameplay comparisons need a rule, incentive, progression, or balancing issue.',
  eligibility_unclear: 'The gameplay system or reported behavior is unclear. More grounded detail is needed before comparison.',
  historical_scope: 'This saved job belongs to an earlier comparison version. Extract a gameplay issue to start a current comparison.',
  no_match: 'No comparable gameplay design example met the evidence requirements.',
  partial: 'Partial search: some sources or operations were unavailable. Fewer results may be shown.',
  offline_cache_miss: 'No completed comparison is cached for this input. Live search is unavailable offline.',
  search_unavailable: 'Web search is unavailable. Check the provider configuration or try again later.',
  search_rate_limited: 'Web search is rate limited. This request will not retry automatically.',
  search_no_sources: 'Web search returned no admissible source URLs. This does not establish that no comparable examples exist.',
  search_failed: 'Search failed; this does not mean there are no comparable responses.',
  extraction_unavailable: 'Source extraction is unavailable. Check the local Crawl4AI browser setup.',
  provider_failure: 'The model could not complete this request.',
  provider_refusal: 'The model declined or could not complete this request.',
  busy: 'Another comparison is running. Wait for it to finish before starting a new request.',
  budget_exhausted: 'The request reached its time or operation limit; coverage is incomplete.',
  dataset_changed: 'The dataset changed. Extract the problem again from the current reviews.',
}
const stages: Record<string, string> = {
  extracting: 'Reading member review evidence', profiles: 'Reading member review evidence',
  extracting_problem: 'Reading member review evidence', selecting_problem: 'Identifying a clear gameplay issue', proposing_solution: 'Drafting a game-inspired proposal', searching: 'Searching for design examples', assessing: 'Assessing comparability',
  search: 'Searching for design examples', discovery: 'Searching for design examples',
  fetch: 'Retrieving source notes', assessment: 'Assessing comparability', verify: 'Checking source quotations',
}
const safeSource = (value: string) => {
  try { const url = new URL(value); return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password }
  catch { return false }
}
const storageKey = (dataset: string, kind: ComparisonScope, id: string) => `unwrapathon.comparison.v1:${dataset}:${kind}:${id}`
function comparisonError(error: unknown) {
  if (error instanceof ApiError && error.body && typeof error.body === 'object' && 'detail' in error.body) {
    const detail = error.body.detail
    if (detail && typeof detail === 'object') {
      if ('reason' in detail && typeof detail.reason === 'string' && reasons[detail.reason]) return reasons[detail.reason]
      if ('message' in detail && typeof detail.message === 'string') return detail.message
    }
  }
  return errorMessage(error)
}

function ProfileEvidence({ profile }: { profile: ProblemProfile }) {
  return <div className="comparison-evidence">
    <p>{profile.support_count} cited supporting {profile.support_count === 1 ? 'review' : 'reviews'}{profile.single_report ? ' · Single-report support' : ''}</p>
    <p className="quiet">Sampled {profile.sample_coverage.sampled_records} of {profile.sample_coverage.eligible_records} countable reviews
      {profile.sample_coverage.omitted_records > 0 ? ` · ${profile.sample_coverage.omitted_records} omitted` : ''}
      {profile.sample_coverage.truncated_records > 0 ? ` · ${profile.sample_coverage.truncated_records} shortened` : ''}.</p>
    <details><summary>Local review evidence</summary>{profile.citations.map((citation, index) => <figure key={`${citation.record_id}:${index}`}>
      <blockquote className="raw-text">{citation.quote}</blockquote>
      <figcaption><a href={`#/records/${encodeURIComponent(citation.record_id)}`}>Open review · {citation.record_id}</a></figcaption>
    </figure>)}</details>
    {profile.unknowns.length > 0 && <p>Unknown: {profile.unknowns.join('; ')}</p>}
  </div>
}

function ComparisonCase({ item, documents, historical, omitProposal = false }: { item: InterventionCase; documents: ComparisonDocument[]; historical: boolean; omitProposal?: boolean }) {
  return <article className="comparison-case" aria-label={`Comparable design example: ${item.game_name}`}>
    <h3>{item.game_name}</h3>
    <p className="comparison-kicker">Source facts · attribution checked</p>
    {historical ? <>
      <p className="comparison-kicker">Historical example · prior scope</p>
      {item.problem && <><h4>Reported problem in this historical case</h4><p>{item.problem}</p></>}
      {item.change && <><h4>Recorded change in this historical case</h4><p>{item.change}</p></>}
      {item.design_goal && <><h4>Recorded developer-stated design goal</h4><p>{item.design_goal}</p></>}
      {item.approach && <><h4>Recorded design approach</h4><p>{item.approach}</p></>}
    </> : <>
      {item.evidence_basis === 'reported_problem' && item.problem && <><h4>Reported problem</h4><p>{item.problem}</p></>}
      {item.evidence_basis === 'design_goal' && item.design_goal && <><h4>Developer-stated design goal</h4><p>{item.design_goal}</p></>}
      {item.evidence_basis === 'documented_approach' && <p>Documented approach (problem/goal not stated)</p>}
      {item.example_type === 'documented_change' && item.change && <><h4>Documented change</h4><p>{item.change}</p></>}
      {item.approach && <><h4>Documented design approach</h4><p>{item.approach}</p></>}
    </>}
    {item.rationale && item.citations.some((citation) => citation.role === 'rationale')
      ? <p>Developer-stated rationale: {item.rationale}</p>
      : historical && item.rationale ? <p>Historical rationale, without a separate rationale citation: {item.rationale}</p>
        : <p className="quiet">Developer rationale unknown.</p>}
    {(historical || item.example_type === 'documented_change') && (item.before_value !== null || item.after_value !== null) && <p>Stated values: {item.before_value ?? 'before unknown'} → {item.after_value ?? 'after unknown'}</p>}
    <h4>What happened afterward</h4>
    {item.outcome_status === 'developer_reported' && item.outcome_statement
      ? <><p>Developer-reported outcome: {item.outcome_statement}</p><p className="quiet">An attributed developer statement; no independent outcome measurement.</p></>
      : <><p>Outcome unknown.</p><p className="quiet">Documented rules, design goals and changes do not establish successful resolution.</p></>}
    <h4>Why comparable</h4><p className="comparison-kicker">Model judgment · supported similarity</p><p>{item.relevance}</p>
    <p><strong>Rule and behavior mapping:</strong> {item.mechanism_mapping ?? 'Not recorded in this historical result.'}</p>
    <p className="comparison-kicker">Design tradeoff · model interpretation</p>
    <p>{item.design_tradeoff ?? 'Not recorded in this historical result.'}</p>
    {item.material_mismatches.length > 0 && <p>Material differences: {item.material_mismatches.join('; ')}</p>}
    {!omitProposal && <div className="comparison-hypothesis"><h4>What to test here</h4><p className="comparison-kicker">Application hypothesis</p>
      <p>{item.hypothesis}</p><p>Experiment: {item.experiment}</p><p>Measure: {item.measurement}</p></div>}
    {item.limitations.length > 0 && <p>Limitations: {item.limitations.join('; ')}</p>}
    <details className="comparison-sources"><summary>Source quotations · {item.citations.length}</summary>
      {item.citations.map((citation, index) => {
        const doc = documents.find((value) => value.source_id === citation.source_id && value.text_hash === citation.text_hash && value.app_id === citation.app_id)
        if (!doc) return <p key={index}>Source snapshot unavailable; quotation withheld.</p>
        return <figure key={`${citation.source_id}:${index}`}>
          <figcaption><strong>{citation.role === 'candidate_problem' ? 'Reported problem' : citation.role === 'intervention' ? 'Documented change' : citation.role === 'design_goal' ? 'Developer-stated design goal' : citation.role === 'approach' ? 'Documented design approach' : citation.role === 'rationale' ? 'Developer-stated rationale' : 'Developer-reported outcome'}</strong> · {doc.title}</figcaption>
          <blockquote className="raw-text">{citation.quote}</blockquote>
          <p className="quiet">{doc.publisher === 'developer' ? 'Developer source' : 'Publisher unknown'} · {doc.published_at === null ? 'Publication date unknown' : humanDate(doc.published_at)}
            {' · '}{doc.release_at === null ? 'Release date unknown' : `Release ${humanDate(doc.release_at)}`}
            {' · '}Version {doc.version ?? 'unknown'} · Branch {doc.branch ?? 'unknown'}</p>
          {doc.publisher_basis && <p className="quiet">Source identity: {doc.publisher_basis}</p>}
          {doc.truncated && <p>Only part of this document was available for assessment.</p>}
          {safeSource(doc.url) && <a href={doc.url} target="_blank" rel="noopener noreferrer">Read developer source ↗</a>}
        </figure>
      })}
    </details>
  </article>
}

function supportedCases(result: ComparisonResult, historical = false) {
  return result.cases.filter((item) => item.attribution === 'passed' && item.semantic_support === 'supported'
    && (historical || item.eligibility === 'mechanics_balance' && item.mechanic_fit === 'central_mechanic')).slice(0, 3)
}

function CompactComparison({ job, proposalJob, proposalPending = false, busy, cancel }: {
  job: ComparisonJob; proposalJob?: ComparisonJob; proposalPending?: boolean; busy: boolean; cancel: () => void
}) {
  const profile = job.profiles.find((value) => value.profile_id === job.selection?.profile_id)
  const result = job.result
  const cases = result && job.historical === false ? supportedCases(result).filter((item) => item.hypothesis.trim()) : []
  const proposal = [job.proposal, proposalJob?.proposal].find((candidate) => candidate?.profile_id === profile?.profile_id
    && candidate?.proposal_version === GAME_INSPIRED_PROPOSAL_VERSION
    && candidate.evidence_status === 'unverified_game_inspiration' && candidate.outcome_status === 'unknown')
  const drafting = proposalPending || proposalJob?.state === 'running'
  const running = job.state === 'running' || drafting
  return <section className="comparison-panel comparison-compact" aria-label="Gameplay issue and proposed fixes">
    {profile && <p className="comparison-issue"><strong>Issue:</strong> {profile.symptom}</p>}
    {running && <><p role="status">{drafting ? 'Drafting a game-inspired proposal' : stages[job.stage] ?? 'Looking for a supported approach'}…</p>
      {(job.state === 'running' || proposalJob?.state === 'running') && <button disabled={busy} onClick={cancel}>{busy ? 'Cancelling…' : 'Cancel comparison'}</button>}</>}
    {cases.map((item) => {
      const source = result!.documents.find((doc) => item.citations.some((citation) => citation.source_id === doc.source_id
        && citation.text_hash === doc.text_hash && citation.app_id === doc.app_id))
      return <article className="comparison-case compact-fix" key={item.case_id} aria-label={`Proposed fix inspired by ${item.game_name}`}>
        <p className="comparison-kicker">Proposed fix · hypothesis</p>
        <h3>{item.hypothesis}</h3>
        <p><strong>Try:</strong> {item.experiment}</p>
        <p><strong>Measure:</strong> {item.measurement}</p>
        <p className="compact-source">Inspired by <strong>{item.game_name}</strong>{source && safeSource(source.url)
          ? <> · <a href={source.url} target="_blank" rel="noreferrer noopener">Developer source ↗</a></> : ' · Source snapshot unavailable'}</p>
        <details className="compact-support"><summary>Why this may apply · supporting evidence</summary>
          <ComparisonCase item={item} documents={result!.documents} historical={false} omitProposal />
        </details>
      </article>
    })}
    {!cases.length && proposal && <article className="comparison-case compact-fix game-inspired-fix" aria-label={`Game-inspired proposal from ${proposal.game_name}`}>
      <p className="comparison-kicker">Game-inspired proposal{proposal.mechanic_relation === 'broader' ? ' · Broader inspiration' : ''}</p>
      <h3>{proposal.proposed_change}</h3>
      <p><strong>Try:</strong> {proposal.experiment}</p><p><strong>Measure:</strong> {proposal.measurement}</p>
      <p className="compact-source">Inspired by <strong>{proposal.game_name}</strong> · <strong>Source not checked</strong></p>
      <details className="compact-support"><summary>Game inspiration and tradeoffs</summary>
        <p>Model-generated game inspiration: {proposal.inspiration}</p><p>Why try this: {proposal.rationale}</p>
        {proposal.tradeoffs.length > 0 && <p>Tradeoffs: {proposal.tradeoffs.join('; ')}</p>}
        <p>Outcome unknown. This game inspiration has not been checked against a developer source.</p>
      </details>
    </article>}
    {(cases.length > 0 || proposal) && <p className="quiet">Proposals are local ideas to test, not proven fixes.{cases.length > 0 && result?.status === 'partial' ? ' Search coverage was incomplete.' : ''}</p>}
    {!running && !cases.length && !proposal && <div className="comparison-no-fix"><h3>Game-inspired proposal unavailable</h3>
      <p>A proposal could not be generated for this issue yet.</p>
    </div>}
    <details className="comparison-technical"><summary>Review evidence and search details</summary>
      {profile && <>
        {profile.mechanic && <p>Gameplay system: {profile.mechanic}</p>}
        {profile.observed_behavior && <p>Reported behavior: {profile.observed_behavior}</p>}
        {profile.context && <p>Context: {profile.context}</p>}
        <p>{profile.eligibility_reason}</p><ProfileEvidence profile={profile} />
      </>}
      <p>State: {job.state}{job.reason ? ` · ${job.reason}` : ''}{job.cached ? ' · cached' : ''}.</p>
      {job.error && <p>{job.error}</p>}
      {proposalJob && <p>Separate proposal job: {proposalJob.state}{proposalJob.error ? ` · ${proposalJob.error}` : ''}. Original comparison evidence is unchanged.</p>}
      {job.selection && <p>Issue selected automatically from cited evidence; no human confirmation was recorded. Policy: {job.selection.policy}.</p>}
      {result && <>
        {result.limitations.length > 0 && <p>Coverage limitations: {result.limitations.join('; ')}</p>}
        {result.diagnostics.map((item, index) => <p key={index}>{item}</p>)}
        <p>{result.coverage.fetched_documents} of {result.coverage.document_targets} source targets fetched · {result.coverage.omitted_sections} sections omitted.</p>
        {result.coverage.queries.map((query, index) => <p key={index}>{query.queries?.join('; ') || query.query || 'Tool search (query text unavailable)'}: {query.results} leads</p>)}
        <p>Assessment model: {result.model}. Source attribution does not establish successful outcomes.</p>
      </>}
      <p>Workflow total: {job.budgets?.model_requests ?? 0} model requests · {job.budgets?.search_requests ?? 0} search requests · {job.budgets?.source_operations ?? 0} source operations.</p>
      <p>{job.budgets?.input_tokens ?? 0} input / {job.budgets?.output_tokens ?? 0} output tokens · {Math.round(job.budgets?.elapsed_seconds ?? 0)} s.</p>
      {proposalJob?.budgets && <p>Proposal generation: {proposalJob.budgets.model_requests ?? 0} model requests · {proposalJob.budgets.input_tokens ?? 0} input / {proposalJob.budgets.output_tokens ?? 0} output tokens.</p>}
    </details>
  </section>
}

function ComparisonCards({ result, historical, automatic = false }: { result: ComparisonResult; historical: boolean; automatic?: boolean }) {
  const cases = supportedCases(result, historical)
  return <div className="comparison-results">
    <p><strong>{historical ? 'Historical confirmed problem:' : automatic ? 'Detected player experience:' : 'Confirmed player experience:'}</strong> {result.problem.symptom}</p>
    {!historical && <>
      {result.problem.detail_basis === 'developer_context' && <p className="notice">Gameplay detail includes developer-supplied context, separate from the review evidence.</p>}
      <p>Gameplay system: {result.problem.mechanic}</p><p>Reported behavior: {result.problem.observed_behavior}</p>
      <p>Context: {result.problem.context}</p>
      {result.problem.developer_context && <p>Developer-supplied context: {result.problem.developer_context}</p>}
    </>}
    <ProfileEvidence profile={result.problem} />
    {result.refinement && <p><strong>Developer-supplied context:</strong> {result.refinement}. This is not review evidence.</p>}
    {result.status === 'partial' && <p className="notice">{reasons.partial}</p>}
    {(result.status === 'no_match' || !cases.length) && <p className="notice">{reasons.no_match}</p>}
    {cases.slice(0, 3).map((item) => <ComparisonCase key={item.case_id} item={item} documents={result.documents} historical={historical} />)}
    {result.limitations.length > 0 && <p>Coverage limitations: {result.limitations.join('; ')}</p>}
    <details className="comparison-coverage"><summary>Search coverage and limitations</summary>
      <p>{result.coverage.candidate_games} candidate games · {result.coverage.fetched_documents} of {result.coverage.document_targets} source targets fetched
        {' · '}{result.coverage.omitted_sections} source sections omitted.</p>
      {result.coverage.queries.map((query, index) => <p key={index}>{query.queries?.join('; ') || query.query || 'Tool search (query text unavailable)'}: {query.results} leads
        {query.engine_failures?.length ? ` · engine failures: ${query.engine_failures.join('; ')}` : ''}</p>)}
      {result.diagnostics.map((item, index) => <p key={index}>{item}</p>)}
      <p>{result.budgets.source_operations} source operations · {result.budgets.model_requests} model requests
        {' · '}{Math.round(result.budgets.elapsed_seconds)} s · {result.budgets.input_tokens} input / {result.budgets.output_tokens} output tokens.</p>
      {result.budgets.search_requests !== undefined && <p>{result.budgets.search_requests} search model requests · {result.budgets.search_tool_calls ?? 0} search tool actions.</p>}
      {result.coverage.provider_internal_counts_known === false && <p>The provider does not expose its internal HTTP or query counts.</p>}
      <p>Model judgment by {result.model}. Source attribution does not verify meaning or causation.</p>
    </details>
  </div>
}

export function ComparisonPanel({ dataset, scopeKind, scopeId, managedJob, managedProposalJob, managedProposalPending, onManagedUpdate, onManagedProposalUpdate }: {
  dataset: string | null; scopeKind: ComparisonScope; scopeId: string
  managedJob?: ComparisonJob; onManagedUpdate?: (job: ComparisonJob) => void
  managedProposalJob?: ComparisonJob; managedProposalPending?: boolean; onManagedProposalUpdate?: (job: ComparisonJob) => void
}) {
  const heading = useId()
  const [localJob, setJob] = useState<ComparisonJob | null>(null)
  const job = managedJob ?? localJob
  const [profileId, setProfileId] = useState('')
  const [refinement, setRefinement] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [pollVersion, setPollVersion] = useState(0)
  const historical = !!job && job.historical !== false
  const pending = useRef<AbortController | null>(null)
  const profileJob = useRef<string | null>(null)
  const key = dataset && !managedJob ? storageKey(dataset, scopeKind, scopeId) : null
  const remember = (next: ComparisonJob) => {
    if (next.dataset !== dataset || next.scope_kind !== scopeKind || next.scope_id !== scopeId) throw new Error('Comparison belongs to a different dataset or scope.')
    if (next.state === 'needs_selection' && !profileJob.current) profileJob.current = next.id
    if (key) { try { sessionStorage.setItem(key, JSON.stringify({ id: next.id, profileJobId: profileJob.current })) } catch { /* Returning still works within this view. */ } }
    if (managedJob) onManagedUpdate?.(next)
    else setJob(next)
  }
  useEffect(() => {
    if (!key) return
    const controller = new AbortController()
    let saved: { id: string; profileJobId?: string | null } | null = null
    try { saved = JSON.parse(sessionStorage.getItem(key) ?? 'null') } catch { /* Ignore malformed or unavailable storage. */ }
    if (saved?.id) {
      profileJob.current = saved.profileJobId ?? null
      getComparison(saved.id, controller.signal).then((next) => {
        if (controller.signal.aborted) return
        if (next.dataset !== dataset || next.scope_kind !== scopeKind || next.scope_id !== scopeId) return
        profileJob.current ??= next.profile_job_id ?? null
        if (next.state === 'needs_selection' && !profileJob.current) profileJob.current = next.id
        setJob(next)
        if (next.result) { setProfileId(next.result.problem.profile_id); setRefinement(next.result.refinement) }
      }).catch((err) => { if (!controller.signal.aborted) setError(errorMessage(err)) })
    }
    return () => controller.abort()
  }, [key, dataset, scopeKind, scopeId])
  useEffect(() => () => pending.current?.abort(), [])
  const running = job?.state === 'running'
  const jobId = job?.id
  useEffect(() => {
    if (managedJob || !running || !jobId) return
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined
    async function poll() {
      try {
        const next = await getComparison(jobId!, controller.signal)
        if (controller.signal.aborted) return
        if (next.dataset !== dataset || next.scope_kind !== scopeKind || next.scope_id !== scopeId) throw new Error('Comparison scope changed.')
        if (next.state === 'needs_selection' && !profileJob.current) profileJob.current = next.id
        if (key) { try { sessionStorage.setItem(key, JSON.stringify({ id: next.id, profileJobId: profileJob.current })) } catch { /* Optional persistence. */ } }
        setJob(next); setError('')
        if (next.state === 'running') timer = setTimeout(poll, 1500)
      } catch (err) { if (!controller.signal.aborted) setError(errorMessage(err)) }
    }
    timer = setTimeout(poll, 500)
    return () => { controller.abort(); clearTimeout(timer) }
  }, [jobId, running, pollVersion, dataset, scopeKind, scopeId, key, managedJob])

  async function start(discovery: boolean, refresh = false, refineProfile = false) {
    if (managedJob || !dataset || busy || running) return
    if (discovery && !(refineProfile ? canRecheck && refinement.trim().length > 0 : canSearch)) {
      setError('Choose an eligible gameplay issue or refine unclear gameplay feedback before continuing.'); return
    }
    const controller = new AbortController()
    pending.current?.abort(); pending.current = controller
    setBusy(true); setError('')
    try {
      const context = await getComparisonContext(dataset, scopeKind, scopeId, controller.signal)
      if (controller.signal.aborted) return
      if (!context.available || !context.run_hash) throw new Error(context.reason || 'Comparisons are unavailable for this dataset.')
      if (context.scope_version !== GAMEPLAY_SCOPE_VERSION) throw new Error('This hub does not support the current gameplay comparison scope.')
      if (discovery && job?.run_hash !== context.run_hash) throw new Error(reasons.dataset_changed)
      const next = await submitComparison({ dataset, scope_kind: scopeKind, scope_id: scopeId, expected_run_hash: context.run_hash,
        ...(discovery ? { profile_job_id: profileJob.current ?? job!.id, profile_id: profileId, confirmed: true, refinement: refinement.trim(), refresh,
          ...(refineProfile ? { refine_profile: true } : {}) } : { refresh }),
      }, controller.signal)
      if (controller.signal.aborted) return
      if (!discovery || refineProfile) { profileJob.current = next.id; setProfileId(''); setRefinement('') }
      remember(next)
    } catch (err) { if (!controller.signal.aborted) setError(comparisonError(err)) }
    finally { if (!controller.signal.aborted) setBusy(false) }
  }
  async function cancel() {
    if (!job || busy) return
    const controller = new AbortController()
    pending.current?.abort(); pending.current = controller
    setBusy(true); setError('')
    const target = managedProposalJob?.state === 'running' ? managedProposalJob : job
    try { const next = await cancelComparison(target.id, controller.signal); if (!controller.signal.aborted) {
      if (target === managedProposalJob) onManagedProposalUpdate?.(next)
      else remember(next)
    } }
    catch (err) { if (!controller.signal.aborted) setError(errorMessage(err)) }
    finally { if (!controller.signal.aborted) setBusy(false) }
  }
  const profiles = job?.profiles.length ? job.profiles : job?.result ? [job.result.problem] : []
  const selected = profiles.find((profile) => profile.profile_id === profileId)
  const eligible = (profile: ProblemProfile) => profile.scope_version === GAMEPLAY_SCOPE_VERSION
    && profile.eligibility === 'mechanics_balance' && profile.specificity === 'specific'
  const canSearch = !!selected && eligible(selected) && !historical && !job?.stale
  const canRecheck = !!selected && selected.scope_version === GAMEPLAY_SCOPE_VERSION && selected.eligibility !== 'technical_defect'
    && !eligible(selected) && !historical && !job?.stale
  if (managedJob) return <CompactComparison job={managedJob} proposalJob={managedProposalJob} proposalPending={managedProposalPending} busy={busy} cancel={() => { void cancel() }} />
  return <section className="comparison-panel" aria-labelledby={heading}>
    <h2 className="section-title" id={heading}>Compare gameplay approaches</h2>
    <p>Explore documented rules, rewards, progression and balancing approaches from other Steam games. Sources may describe a design goal or an existing approach without reporting an earlier problem or a change.</p>
    {!dataset ? <p className="notice">Comparisons are available in hub mode. Start scripts/hub.py to use this feature.</p> : <>
      {!managedJob && !job && <button className="btn-primary" disabled={busy} onClick={() => { void start(false) }}>{busy ? 'Reading evidence…' : 'Choose a gameplay issue'}</button>}
      <div aria-live="polite" aria-atomic="true">
        {running && <p role="status">{stages[job.stage] ?? `Working: ${job.stage}`}… You can cancel this request.</p>}
        {job?.cached && <p>{job.result ? 'Cached result' : 'Cached problem profiles'} · replayed from saved evidence.</p>}
        {historical && <p className="notice">Historical comparison · earlier comparison version. Its evidence is preserved for review; extract a gameplay issue for a current comparison.</p>}
        {job?.stale && <p className="notice">Stale comparison: this dataset has changed since these reviews were selected. Extract a new problem before searching again.</p>}
        {job?.reason && job.reason !== job.result?.status && !['cancelled', 'interrupted'].includes(job.reason) &&
          <p>{job.reason === 'insufficient_detail' && !profiles.length
            ? 'No grounded problem profile was found in this scope. Choose another topic or theme with a specific reported problem.'
            : reasons[job.reason] ?? job.reason}</p>}
        {job?.state === 'cancelled' && <p>Comparison cancelled.</p>}
        {job?.state === 'interrupted' && <p>Comparison interrupted. Start again when ready.</p>}
        {job?.state === 'failed' && <p className="error">Comparison failed. {job.error}</p>}
      </div>
      {running && <button disabled={busy} onClick={() => { void cancel() }}>{busy ? 'Cancelling…' : 'Cancel comparison'}</button>}
      {!managedJob && job && !running && !job.stale && !historical && profiles.length > 0 && <details open={job.state === 'needs_selection'} className="comparison-selection">
        <summary>{job.state === 'needs_selection' ? 'Confirm a gameplay issue to compare' : 'Refine or refresh this comparison'}</summary>
        <form onSubmit={(event) => { event.preventDefault(); if (canSearch) void start(true) }}>
          <fieldset disabled={busy}><legend>Choose one gameplay issue</legend>
            {profiles.map((profile) => <div className="comparison-profile" key={profile.profile_id}>
              <label><input type="radio" name={`${heading}-profile`} value={profile.profile_id} disabled={profile.eligibility === 'technical_defect' || profile.scope_version !== GAMEPLAY_SCOPE_VERSION} checked={profileId === profile.profile_id} onChange={() => { setProfileId(profile.profile_id); setRefinement('') }} />
                <strong>{profile.symptom}</strong></label>
              <p>Player experience: {profile.symptom}</p>
              {profile.detail_basis === 'developer_context' && <p className="notice">The system, behavior and context below include developer-supplied detail; they are not established by the review quotes.</p>}
              {profile.mechanic && <p>Gameplay system: {profile.mechanic}</p>}
              {profile.observed_behavior && <p>Reported behavior: {profile.observed_behavior}</p>}
              {profile.context && <p>Context: {profile.context}</p>}
              {profile.developer_context && <p>Developer-supplied context: {profile.developer_context}</p>}
              {profile.eligibility === 'technical_defect' && <p>{reasons.technical_defect}</p>}
              {(profile.eligibility === 'unclear' || !profile.eligibility) && <p>{reasons.eligibility_unclear}</p>}
              {profile.eligibility_reason && <p className="quiet">Scope assessment: {profile.eligibility_reason}</p>}
              {profile.specificity === 'insufficient_detail' && <p>{reasons.insufficient_detail}</p>}
              <ProfileEvidence profile={profile} />
            </div>)}
            <label className="comparison-refinement">Your design context (optional)
              <textarea maxLength={1500} disabled={!canSearch && !canRecheck} value={refinement} onChange={(event) => setRefinement(event.target.value)} placeholder="Describe the gameplay system, player behavior and relevant context." /></label>
            <p className="quiet">Your refinement is context, not additional review evidence. Unclear gameplay feedback must be rechecked and confirmed again before search.</p>
            {canRecheck && <button type="button" disabled={!refinement.trim()} onClick={() => { void start(true, false, true) }}>Refine and recheck</button>}
            <div className="comparison-actions"><button className="btn-primary" disabled={!canSearch}>{busy ? 'Starting…' : 'Confirm gameplay issue and search'}</button>
              {(job.result || error.toLowerCase().includes('integrity')) && <button type="button" disabled={!canSearch} onClick={() => { void start(true, true) }}>Confirm and refresh search</button>}</div>
          </fieldset>
        </form>
      </details>}
      {job?.result && <ComparisonCards result={job.result} historical={historical} automatic={!!managedJob} />}
      {job && historical && !job.result && profiles.map((profile) => <div className="comparison-profile" key={profile.profile_id}>
        <p>Historical player report: {profile.symptom}</p><ProfileEvidence profile={profile} /></div>)}
      {!managedJob && job && !running && <button disabled={busy} onClick={() => { void start(false, job.stale || historical) }}>{busy ? 'Reading evidence…' : 'Extract gameplay issues again'}</button>}
      {error && <p role="alert" className="error">{error}{running && <button onClick={() => { setError(''); setPollVersion((value) => value + 1) }}>Retry progress</button>}</p>}
    </>}
  </section>
}
