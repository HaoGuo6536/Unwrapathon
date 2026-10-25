// Rendering/interaction acceptance only: HTTP responses are explicit local fixtures.
// This does not exercise live search, a model, retrieval, or the Python comparison worker.
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import net from 'node:net'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { setTimeout as delay } from 'node:timers/promises'
import { chromium } from 'playwright-core'

const web = fileURLToPath(new URL('../', import.meta.url))
const out = process.env.VERIFICATION_DIR || path.join(web, 'dist/verification/comparison')
await mkdir(out, { recursive: true })
const run = JSON.parse(await readFile(new URL('../../tests/fixtures/run_fixture.json', import.meta.url), 'utf8'))
const topic = run.topics.find((value) => value.theme_ids.length === 2)
const compareTheme = run.themes.find((value) => value.parent_theme_id === null)
const feedThemes = [...run.themes, { ...compareTheme, theme_id: 'feed-failure', label: { ...compareTheme.label, label: 'Failed screening fixture' } }]
const recordId = topic.label.citations[0].record_id
const profile = {
  profile_id: 'problem-one', symptom: 'New players lose repeatedly against experienced opponents', mechanic: 'Skill-based matchmaking', context: 'First competitive matches',
  observed_behavior: 'New players stop queueing after repeated uneven matches.', eligibility: 'mechanics_balance', eligibility_reason: 'A matchmaking rule affects player choices and perceived fairness.',
  scope_version: 'mechanics-direct-examples-v3', extractor_version: 'member-spans-direct-mechanics-v4', detail_basis: 'review', developer_context: '',
  unknowns: ['Actual skill distribution unknown'], citations: [{ record_id: recordId, quote: run.records[recordId].content_raw }],
  support_count: 1, single_report: true, specificity: 'specific',
  sample_coverage: { eligible_records: 4, sampled_records: 3, omitted_records: 1, truncated_records: 0 },
}
// The comparison content below is invented rendering data, not a claim about the fixture review or a real game.
const text = 'New players face much more experienced opponents. Tightened skill bands while allowing longer queues. <script>unsafe()</script>'
const document = { source_id: 'developer-note', app_id: 20, url: 'https://store.steampowered.com/news/app/20/view/123',
  publisher: 'developer', publisher_basis: 'Rendering-only developer identity fixture', title: 'Matchmaking update fixture',
  published_at: null, fetched_at: 1, release_at: null, version: null, branch: null, raw_hash: 'raw', text_hash: 'text', text,
  extractor_version: 'fixture', truncated: false }
const citation = (role, quote) => ({ source_id: document.source_id, app_id: 20, text_hash: 'text', role, start: text.indexOf(quote), end: text.indexOf(quote) + quote.length, quote })
const item = { case_id: 'case-one', app_id: 20, game_name: 'Fixture Other Game', problem: 'New players face experienced opponents.',
  example_type: 'documented_change', evidence_basis: 'reported_problem', mechanic_fit: 'central_mechanic', design_goal: null, approach: null,
  change: 'Tightened skill bands while allowing longer queues.', rationale: null, before_value: null, after_value: null,
  eligibility: 'mechanics_balance', eligibility_reason: 'The intervention changes matchmaking incentives.',
  mechanism_mapping: 'Narrower skill bands may reduce uneven matchups in both systems.', design_tradeoff: 'Fairer matches may require longer queues.',
  relevance: 'Both experiences concern matchmaking fairness for new players.', material_mismatches: ['Different queue population'],
  citations: [citation('candidate_problem', 'New players face much more experienced opponents.'), citation('intervention', 'Tightened skill bands while allowing longer queues. <script>unsafe()</script>')],
  attribution: 'passed', semantic_support: 'supported', outcome_status: 'unknown', outcome_statement: null,
  limitations: ['No subsequent outcome statement'], hypothesis: 'Narrower skill bands may improve new-player retention here.',
  experiment: 'Trial narrower bands in a limited queue.', measurement: 'Compare retention and queue wait time.' }
const approachText = 'We want evenly matched competitive games. Ranked queues group similarly skilled players.'
const approachDocument = { ...document, source_id: 'approach-note', app_id: 30, url: 'https://store.steampowered.com/news/app/30/view/456',
  title: 'Ranked rules fixture', text_hash: 'approach-text', text: approachText }
const approachCitation = (role, quote) => ({ source_id: approachDocument.source_id, app_id: 30, text_hash: approachDocument.text_hash,
  role, quote, start: approachText.indexOf(quote), end: approachText.indexOf(quote) + quote.length })
const approachItem = { ...item, case_id: 'case-goal-approach', app_id: 30, game_name: 'Fixture Goal Game',
  example_type: 'documented_approach', evidence_basis: 'design_goal', problem: null, change: null,
  design_goal: 'Evenly matched competitive games.', approach: 'Ranked queues group similarly skilled players.',
  citations: [approachCitation('design_goal', 'We want evenly matched competitive games.'), approachCitation('approach', 'Ranked queues group similarly skilled players.')],
  limitations: ['No earlier problem, design change or later outcome is documented'] }
const standingDocument = { ...approachDocument, source_id: 'standing-note', text_hash: 'standing-text', title: 'Standing rules fixture', text: 'Ranked queues group similarly skilled players.' }
const standingItem = { ...approachItem, case_id: 'case-standing', evidence_basis: 'documented_approach', design_goal: null,
  citations: [{ source_id: standingDocument.source_id, text_hash: standingDocument.text_hash, app_id: 30, role: 'approach', start: 0, end: standingDocument.text.length, quote: standingDocument.text }] }
const result = { problem: profile, refinement: 'Consider low-population queues at off-peak times.', cases: [item, approachItem], documents: [document, approachDocument],
  diagnostics: ['One source was unavailable'], limitations: ['Source coverage is incomplete'],
  coverage: { queries: [{ call_id: 'search-visible', queries: ['matchmaking skill bands', 'new player queue constraints'], results: 2 },
      { call_id: 'search-unreported-query', queries: null, results: 0 }],
    search_provider: 'openai_web_search', provider_internal_counts_known: false,
    candidate_games: 2, document_targets: 3, fetched_documents: 2, omitted_sections: 0 },
  budgets: { source_operations: 3, model_requests: 3, search_requests: 1, search_tool_calls: 3,
    input_tokens: 100, output_tokens: 50, elapsed_seconds: 2 },
  model: 'recorded-fixture', prompt_version: 'fixture', extractor_version: 'fixture', status: 'partial', input_fingerprint: 'fixture', source_manifest: {} }
const legacyProfile = { ...profile }
const inspiredProposal = { proposal_id: 'fixture-proposal-v2', profile_id: profile.profile_id, proposal_version: 'game-inspired-proposal-v2',
  game_name: 'Fixture Inspiration Game', inspiration: 'An optional assistance approach from a different game, recalled by the model.',
  mechanic_relation: 'broader', proposed_change: 'Offer an optional practice queue before competitive matches.',
  rationale: 'A low-pressure practice option may help players learn before high-stakes matches.', tradeoffs: ['May split the queue population'],
  experiment: 'Trial an opt-in practice queue.', measurement: 'Compare early retention and queue wait time.',
  evidence_status: 'unverified_game_inspiration', outcome_status: 'unknown' }
for (const key of ['observed_behavior', 'eligibility', 'eligibility_reason', 'scope_version', 'detail_basis', 'developer_context']) delete legacyProfile[key]
const legacyCase = { ...item }
for (const key of ['mechanism_mapping', 'design_tradeoff', 'eligibility', 'eligibility_reason', 'example_type', 'evidence_basis', 'design_goal', 'approach', 'mechanic_fit']) delete legacyCase[key]
const historicalApproach = { ...approachItem }
delete historicalApproach.mechanic_fit
const legacyCoverage = { ...result.coverage, queries: [{ query: 'Historical fixture query', results: 2,
  engine_failures: ['Historical fixture engine failure'] }] }
delete legacyCoverage.search_provider
delete legacyCoverage.provider_internal_counts_known
const legacyBudgets = { source_operations: 3, model_requests: 1, input_tokens: 100, output_tokens: 50, elapsed_seconds: 2 }
const port = await new Promise((resolve, reject) => {
  const server = net.createServer(); server.once('error', reject)
  server.listen(0, '127.0.0.1', () => { const value = server.address().port; server.close(() => resolve(value)) })
})
const base = `http://127.0.0.1:${port}`
const vite = spawn(process.execPath, ['node_modules/vite/bin/vite.js', '--port', String(port)], { cwd: web, stdio: ['ignore', 'pipe', 'pipe'] })
let log = '', browser
vite.stdout.on('data', (value) => { log += value }); vite.stderr.on('data', (value) => { log += value })
const checks = [], requests = [], errors = []
try {
  let ready = false
  for (let attempt = 0; attempt < 200; attempt++) {
    if (vite.exitCode !== null) throw new Error(`Owned Vite stopped: ${log}`)
    try { if ((await fetch(base)).ok) { ready = true; break } } catch { /* Our server is starting. */ }
    await delay(100)
  }
  assert.ok(ready, 'Owned Vite was not ready')
  browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' })
  let current = null, nextId = 0, mode = 'partial', stale = false, runHash = 'a'.repeat(64), refinedJobId = null
  let scopeKind = 'topic', scopeId = topic.topic_id
  let feed = false, feedMode = 'normal'
  const autoRequests = []
  const proposalRequests = [], originalSnapshots = new Map()
  const jobs = new Map()
  const fresh = (state, extra = {}) => ({ id: `job-${++nextId}`, dataset: 'steam_10', scope_kind: scopeKind, scope_id: scopeId,
    run_hash: runHash, state, stage: 'assessment', reason: null, error: null, profiles: [profile], result: null, stale: false,
    historical: false, cached: false, created_at: 1, updated_at: 1, ...extra })
  await context.route('**/*', async (route) => {
    const url = new URL(route.request().url())
    if (url.origin !== base) return route.abort()
    if (!url.pathname.startsWith('/api/')) return route.continue()
    const json = (body, status = 200) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
    const endpoint = url.pathname.slice(4)
    requests.push({ method: route.request().method(), endpoint })
    if (endpoint === '/hub') return json({ builds_enabled: false, search_enabled: false, offline: true, call_cap: 0, default_dataset: 'steam_10' })
    if (endpoint === '/datasets') return json([{ slug: 'steam_10', title: 'Fixture Steam Game', source_type: 'steam', records: 4, topics: 1 }, { slug: 'gplay_fixture', title: 'Fixture App', source_type: 'app_store', records: 4, topics: 1 }])
    if (endpoint.endsWith('/overview')) return json({ dataset: 'gplay_fixture',
      product: { title: 'Fixture App', source_type: 'app_store', source_uri: null },
      window: { start: null, end: null, days: 0 }, total_reviews: 4, matched_reviews: 0,
      sentiment: { positive: 0, neutral: 0, negative: 0, unrated: 4 }, activity: [], keywords: [],
      capabilities: { ratings: false, helpful_votes: false }, coverage: 'all_retained', coverage_note: null,
      excluded_records: 0, reviews: [], offset: 0, limit: 6 })
    if (endpoint.endsWith('/themes')) return json({ meta: { ...run.meta, dataset: url.searchParams.get('dataset') || 'steam_10' }, themes: feed ? feedThemes : run.themes })
    if (endpoint.endsWith(`/topics/${topic.topic_id}`)) return json(topic)
    if (endpoint.endsWith('/topics')) return json({ meta: run.meta, topics: [topic] })
    if (endpoint.includes('/records/')) return json({ record_id: recordId, ...run.records[recordId] })
    if (endpoint === '/comparisons/context') {
      if (feedMode === 'generation' && url.searchParams.get('scope_id') === 'partial') runHash = 'd'.repeat(64)
      return json({ available: true, run_hash: runHash, source_type: 'steam', reason: null, scope_version: 'mechanics-direct-examples-v3' })
    }
    if (endpoint === '/comparisons' && route.request().method() === 'POST') {
      const body = route.request().postDataJSON()
      assert.equal(body.dataset, 'steam_10')
      if (body.proposal_only) {
        assert.deepEqual(Object.keys(body).sort(), ['dataset', 'expected_run_hash', 'profile_id', 'profile_job_id', 'proposal_only', 'scope_id', 'scope_kind'])
        const original = jobs.get(body.profile_job_id)
        assert.ok(original && original.state !== 'running'); assert.equal(body.profile_id, profile.profile_id)
        assert.equal(body.expected_run_hash, original.run_hash)
        proposalRequests.push(body); originalSnapshots.set(original.id, JSON.stringify(original))
        scopeKind = 'theme'; scopeId = body.scope_id
        current = fresh('running', { kind: 'proposal', stage: 'proposing_solution', mode: 'proposal',
          profile_job_id: original.id, proposal: null, budgets: { ...result.budgets, model_requests: 1, search_requests: 0, search_tool_calls: 0, source_operations: 0 } })
        jobs.set(current.id, current); return json(current)
      }
      if (body.auto_compare) {
        assert.deepEqual(Object.keys(body).sort(), ['auto_compare', 'dataset', 'expected_run_hash', 'scope_id', 'scope_kind'])
        assert.equal(body.scope_kind, 'theme'); assert.equal(body.expected_run_hash, runHash)
        assert.ok(![...jobs.values()].some((job) => job.kind === 'automatic' && job.state === 'running'), 'Automatic themes must run sequentially')
        autoRequests.push(body)
        if (feedMode === 'busy') return json({ detail: { reason: 'busy', message: 'Fixture worker is busy' } }, 409)
        scopeKind = 'theme'; scopeId = body.scope_id
        const eligible = body.scope_id === 'verified' || feedMode === 'last-stale' && body.scope_id === 'feed-failure'
        current = fresh(eligible ? feedMode === 'failed-proposal' ? 'failed' : 'running' : body.scope_id === 'feed-failure' ? 'failed' : 'completed', {
          kind: 'automatic', selection_mode: 'automatic', profile_stage_completed: true,
          stage: eligible ? 'searching' : 'completed', result: null,
          profiles: eligible ? [profile] : [], mode: feedMode === 'stop' ? 'running' : 'automatic', feedCase: feedMode,
          reason: eligible ? feedMode === 'failed-proposal' ? 'search_failed' : null : body.scope_id === 'partial' ? 'insufficient_detail' : body.scope_id === 'rejected' ? 'technical_defect' : 'provider_failure',
          error: eligible && feedMode === 'failed-proposal' ? 'Fixture search failed' : body.scope_id === 'feed-failure' ? 'Fixture provider failed' : null,
          ...(eligible ? { selection: { mode: 'automatic', profile_id: profile.profile_id, profile_sha256: 'fixture', policy: 'support_count_desc_profile_id_asc-v1', human_confirmed: false } } : {}),
          ...(eligible ? { proposal: feedMode === 'legacy-backfill' ? { ...inspiredProposal, proposal_version: 'game-inspired-proposal-v1', proposed_change: 'Historical draft must not mask the current proposal.' } : inspiredProposal,
            historical: feedMode === 'legacy-backfill' } : {}),
          stage_budgets: { extraction: { model_requests: 1 }, discovery: eligible ? { model_requests: 1 } : {} },
          budgets: { ...result.budgets, model_requests: eligible ? 2 : 1 },
        })
        jobs.set(current.id, current); return json(current)
      }
      assert.ok(body.scope_kind === 'topic' && body.scope_id === topic.topic_id || body.scope_kind === 'theme' && body.scope_id === compareTheme.theme_id)
      scopeKind = body.scope_kind; scopeId = body.scope_id
      assert.equal(body.expected_run_hash, runHash)
      if (body.confirmed) {
        assert.ok(body.profile_job_id); assert.equal(body.profile_id, profile.profile_id)
        if (body.refine_profile) {
          assert.equal(mode, 'unclear'); assert.ok(body.refinement)
          current = fresh('needs_selection', { profiles: [{ ...profile, detail_basis: 'developer_context', developer_context: body.refinement }] })
          refinedJobId = current.id
          jobs.set(current.id, current); mode = 'refined'; return json(current)
        }
        assert.ok(!['technical', 'unclear', 'historical'].includes(mode), 'Blocked profiles must never start discovery')
        if (mode === 'refined') assert.equal(body.profile_job_id, refinedJobId, 'Discovery must confirm the newly rechecked profile job')
        assert.equal(body.refinement, result.refinement)
        if (mode === 'integrity_failure' && !body.refresh) return json({ detail: 'Cached comparison source integrity check failed; refresh explicitly' }, 409)
        if (mode === 'integrity_failure') { assert.equal(body.refresh, true); mode = 'partial' }
        if (mode === 'no_match') assert.equal(body.refresh, true)
        current = fresh('running', { mode })
      } else {
        if (mode === 'offline_miss') return json({ detail: { reason: 'offline_cache_miss', message: 'No exact cached comparison for this input' } }, 409)
        current = mode === 'empty_profiles' ? fresh('needs_selection', { profiles: [], reason: 'insufficient_detail' })
          : mode === 'technical' ? fresh('needs_selection', { profiles: [{ ...profile, eligibility: 'technical_defect', eligibility_reason: 'A crash is a technical defect.', symptom: 'The game crashes on launch' }], reason: 'technical_defect' })
          : mode === 'unclear' ? fresh('needs_selection', { profiles: [{ ...profile, eligibility: 'unclear', specificity: 'insufficient_detail', eligibility_reason: 'The gameplay system is not established.' }], reason: 'eligibility_unclear' })
          : mode === 'historical' ? fresh('completed', { historical: true, profiles: [legacyProfile], result: { ...result, problem: legacyProfile,
            cases: [legacyCase, historicalApproach], coverage: legacyCoverage, budgets: legacyBudgets } }) : fresh('needs_selection')
      }
      jobs.set(current.id, current)
      return json(current)
    }
    if (endpoint.startsWith('/comparisons/')) {
      const id = endpoint.slice('/comparisons/'.length)
      let job = jobs.get(id)
      if (!job) return json({ error: 'Unknown fixture job' }, 404)
      if (route.request().method() === 'DELETE') { job = { ...job, state: 'cancelled', result: null }; jobs.set(id, job); current = job }
      else if (job.state === 'running' && job.kind === 'proposal') {
        job = { ...job, state: 'completed', proposal: inspiredProposal, result: null }; jobs.set(id, job)
        assert.equal(JSON.stringify(jobs.get(job.profile_job_id)), originalSnapshots.get(job.profile_job_id), 'Backfill must not alter the original comparison')
      }
      else if (job.state === 'running' && job.mode !== 'running') {
        const noMatch = job.mode === 'no_match'
        job = { ...job, state: 'completed', result: { ...result, status: noMatch ? 'no_match' : 'partial',
          cases: noMatch || ['no-proposal', 'legacy-backfill'].includes(job.feedCase) ? [] : job.mode === 'abstract_case' ? [{ ...item, mechanic_fit: 'abstract_only' }]
            : job.mode === 'standing_approach' ? [standingItem] : result.cases,
          documents: job.mode === 'standing_approach' ? [standingDocument] : result.documents }, reason: noMatch ? 'no_match' : 'partial' }
        jobs.set(id, job); current = job
      }
      return json({ ...job, cached: job.state === 'completed', stale: stale || feedMode === 'last-stale'
        && job.kind === 'automatic' && job.scope_id === 'feed-failure' && job.state === 'completed' })
    }
    return json({ detail: 'Not Found' }, 404)
  })
  const page = await context.newPage()
  page.on('pageerror', (error) => errors.push(error.message))
  await page.goto(`${base}/?dataset=steam_10#/topics/${topic.topic_id}`)
  const panel = page.locator('.comparison-panel')
  await panel.getByRole('button', { name: 'Choose a gameplay issue' }).click()
  await panel.getByRole('radio').waitFor()
  assert.equal(await panel.getByRole('button', { name: 'Confirm gameplay issue and search', exact: true }).isDisabled(), true)
  assert.equal(requests.filter((request) => request.endpoint === '/comparisons' && request.method === 'POST').length, 1)
  await panel.getByRole('radio').check()
  await panel.getByRole('textbox').fill(result.refinement)
  await panel.getByRole('button', { name: 'Confirm gameplay issue and search', exact: true }).click()
  await panel.getByText('Outcome unknown.', { exact: true }).first().waitFor()
  await panel.getByText('Search coverage and limitations', { exact: true }).click()
  await panel.getByText('matchmaking skill bands; new player queue constraints: 2 leads', { exact: true }).waitFor()
  await panel.getByText('Tool search (query text unavailable): 0 leads', { exact: true }).waitFor()
  await panel.getByText('1 search model requests · 3 search tool actions.', { exact: true }).waitFor()
  await panel.getByText('The provider does not expose its internal HTTP or query counts.', { exact: true }).waitFor()
  assert.equal(await panel.getByText('Model judgment · supported similarity', { exact: true }).count(), 2)
  assert.equal(await panel.getByText('Application hypothesis', { exact: true }).count(), 2)
  assert.equal(await panel.getByText('Design tradeoff · model interpretation', { exact: true }).count(), 2)
  assert.equal(await panel.getByText('Developer rationale unknown.', { exact: true }).count(), 2)
  const changeCard = panel.getByRole('article', { name: 'Comparable design example: Fixture Other Game', exact: true })
  const approachCard = panel.getByRole('article', { name: 'Comparable design example: Fixture Goal Game', exact: true })
  assert.equal(await changeCard.getByRole('heading', { name: 'Reported problem', exact: true }).count(), 1)
  assert.equal(await changeCard.getByRole('heading', { name: 'Documented change', exact: true }).count(), 1)
  assert.equal(await approachCard.getByRole('heading', { name: 'Developer-stated design goal', exact: true }).count(), 1)
  assert.equal(await approachCard.getByRole('heading', { name: 'Documented design approach', exact: true }).count(), 1)
  assert.equal(await approachCard.getByRole('heading', { name: 'Documented change', exact: true }).count(), 0)
  assert.equal(await approachCard.getByRole('heading', { name: 'Reported problem', exact: true }).count(), 0)
  assert.equal(await panel.getByText('Reported behavior: New players stop queueing after repeated uneven matches.', { exact: true }).count(), 2)
  assert.equal(await panel.locator('.verdict').count(), 0)
  await changeCard.getByText('Source quotations · 2', { exact: true }).click()
  await panel.getByText('Tightened skill bands while allowing longer queues. <script>unsafe()</script>', { exact: true }).waitFor()
  assert.equal(await panel.locator('script').count(), 0)
  const source = panel.getByRole('link', { name: 'Read developer source ↗' }).first()
  assert.equal(await source.getAttribute('rel'), 'noopener noreferrer')
  assert.equal(await source.getAttribute('target'), '_blank')
  await panel.screenshot({ path: path.join(out, 'desktop-partial-evidence.png') })
  checks.push('Explicit selection precedes discovery; documented changes and goal-based standing approaches have distinct supported fact labels, unknown outcomes and model interpretations; standing rules are never framed as a change.')
  await panel.getByText('Local review evidence', { exact: true }).last().click()
  await panel.getByRole('link', { name: `Open review · ${recordId}` }).last().click()
  await page.getByRole('heading', { name: 'Original review' }).waitFor()
  await page.getByRole('link', { name: '← Back', exact: true }).click()
  await panel.getByText('Cached result · replayed from saved evidence.', { exact: true }).waitFor()
  mode = 'no_match'
  await panel.getByText('Refine or refresh this comparison', { exact: true }).click()
  await panel.getByRole('button', { name: 'Confirm and refresh search', exact: true }).click()
  await panel.getByText('No comparable gameplay design example met the evidence requirements.', { exact: true }).waitFor()
  assert.equal(await panel.locator('.comparison-case').count(), 0)
  checks.push('Returning from a record restores cached evidence; explicit refresh supports honest no-match.')
  mode = 'running'
  await panel.getByText('Refine or refresh this comparison', { exact: true }).click()
  await panel.getByRole('button', { name: 'Confirm and refresh search', exact: true }).click()
  await panel.getByRole('button', { name: 'Cancel comparison', exact: true }).click()
  await panel.getByText('Comparison cancelled.', { exact: true }).waitFor()
  checks.push('Running work exposes cancellation and cannot retain result cards after cancellation.')
  stale = true
  await page.reload()
  await panel.getByText(/Stale comparison:/).waitFor()
  assert.equal(await panel.getByRole('radio').count(), 0)
  mode = 'offline_miss'; stale = false; runHash = 'b'.repeat(64)
  await panel.getByRole('button', { name: 'Extract gameplay issues again' }).click()
  await panel.getByText(/No completed comparison is cached/).waitFor()
  checks.push('Stale evidence requires new extraction; offline cache miss is explicit.')
  mode = 'empty_profiles'
  await panel.getByRole('button', { name: 'Extract gameplay issues again' }).click()
  await panel.getByText(/No grounded problem profile was found/).waitFor()
  assert.equal(await panel.getByRole('radio').count(), 0)
  mode = 'integrity_failure'
  await panel.getByRole('button', { name: 'Extract gameplay issues again' }).click()
  await panel.getByRole('radio').check()
  await panel.getByRole('textbox').fill(result.refinement)
  await panel.getByRole('button', { name: 'Confirm gameplay issue and search', exact: true }).click()
  await panel.getByRole('alert').filter({ hasText: 'integrity' }).waitFor()
  await panel.getByRole('button', { name: 'Confirm and refresh search', exact: true }).click()
  await panel.getByText('Outcome unknown.', { exact: true }).first().waitFor()
  checks.push('Empty extraction offers another scope; corrupt cached-source error exposes explicit confirmed refresh without automatic discovery.')
  await page.setViewportSize({ width: 375, height: 812 })
  await changeCard.getByText('Source quotations · 2', { exact: true }).click()
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, '375px overflow')
  await page.keyboard.press('Tab')
  await panel.getByRole('link', { name: 'Read developer source ↗' }).first().focus()
  assert.notEqual(await source.evaluate((element) => getComputedStyle(element).outlineStyle), 'none')
  await panel.screenshot({ path: path.join(out, 'mobile-evidence.png') })
  checks.push('375px layout keeps source text readable and keyboard controls reachable without horizontal overflow.')
  mode = 'technical'
  await panel.getByRole('button', { name: 'Extract gameplay issues again' }).click()
  await panel.getByText('The game crashes on launch', { exact: true }).waitFor()
  assert.equal(await panel.getByRole('radio').isDisabled(), true)
  assert.equal(await panel.getByRole('textbox').isDisabled(), true)
  assert.equal(await panel.getByRole('button', { name: 'Confirm gameplay issue and search', exact: true }).isDisabled(), true)
  assert.equal(await panel.getByRole('button', { name: 'Refine and recheck', exact: true }).count(), 0)
  checks.push('A specific technical defect stays visible with search and refinement disabled; specificity alone cannot make it eligible.')
  mode = 'unclear'
  await panel.getByRole('button', { name: 'Extract gameplay issues again' }).click()
  await panel.getByRole('radio').check()
  await panel.getByRole('textbox').fill('New players report unfair matches in the competitive queue; consider skill-band rules.')
  assert.equal(await panel.getByRole('button', { name: 'Confirm gameplay issue and search', exact: true }).isDisabled(), true)
  const beforeRecheck = requests.filter((request) => request.endpoint === '/comparisons' && request.method === 'POST').length
  await panel.getByRole('button', { name: 'Refine and recheck', exact: true }).click()
  await panel.getByText(/The system, behavior and context below include developer-supplied detail/).waitFor()
  assert.equal(requests.filter((request) => request.endpoint === '/comparisons' && request.method === 'POST').length, beforeRecheck + 1)
  assert.equal(await panel.getByRole('radio').isChecked(), false)
  assert.equal(await panel.getByRole('button', { name: 'Confirm gameplay issue and search', exact: true }).isDisabled(), true)
  assert.equal(await panel.locator('.comparison-case').count(), 0)
  await panel.getByRole('radio').check()
  await panel.getByRole('textbox').fill(result.refinement)
  await panel.getByRole('button', { name: 'Confirm gameplay issue and search', exact: true }).click()
  await panel.getByText('Outcome unknown.', { exact: true }).first().waitFor()
  checks.push('Unclear gameplay detail never gains search eligibility from text length; explicit bounded recheck labels developer context and requires a new profile confirmation.')
  mode = 'standing_approach'
  await panel.getByText('Refine or refresh this comparison', { exact: true }).click()
  await panel.getByRole('button', { name: 'Confirm and refresh search', exact: true }).click()
  await panel.getByText('Documented approach (problem/goal not stated)', { exact: true }).waitFor()
  assert.equal(await panel.getByRole('heading', { name: 'Reported problem', exact: true }).count(), 0)
  assert.equal(await panel.getByRole('heading', { name: 'Developer-stated design goal', exact: true }).count(), 0)
  assert.equal(await panel.getByRole('heading', { name: 'Documented change', exact: true }).count(), 0)
  await panel.getByText('Source quotations · 1', { exact: true }).click()
  assert.equal(await panel.locator('.comparison-case').count(), 1)
  checks.push('A standing approach with one source quotation labels the unstated problem/goal explicitly and invents no problem, goal or change.')
  mode = 'abstract_case'
  await panel.getByText('Refine or refresh this comparison', { exact: true }).click()
  await panel.getByRole('button', { name: 'Confirm and refresh search', exact: true }).click()
  await panel.getByText('No comparable gameplay design example met the evidence requirements.', { exact: true }).waitFor()
  assert.equal(await panel.locator('.comparison-case').count(), 0)
  checks.push('Current-scope abstract analogies are withheld; only a central-mechanic fit can produce a current comparison card.')
  mode = 'historical'
  await panel.getByRole('button', { name: 'Extract gameplay issues again' }).click()
  await panel.getByText(/Historical comparison · earlier comparison version/).waitFor()
  assert.equal(await panel.getByRole('radio').count(), 0)
  assert.equal(await panel.getByRole('button', { name: 'Confirm gameplay issue and search', exact: true }).count(), 0)
  assert.equal(await panel.locator('.comparison-case').count(), 2)
  assert.equal(await panel.getByRole('heading', { name: 'Recorded design approach', exact: true }).count(), 1)
  assert.equal(await panel.getByRole('heading', { name: 'Recorded developer-stated design goal', exact: true }).count(), 1)
  assert.equal(await panel.getByText('Not recorded in this historical result.', { exact: true }).count(), 1)
  if (await panel.locator('.comparison-coverage').getAttribute('open') === null) {
    await panel.getByText('Search coverage and limitations', { exact: true }).click()
  }
  await panel.getByText(/Historical fixture query: 2 leads.*Historical fixture engine failure/).waitFor()
  await panel.screenshot({ path: path.join(out, 'mobile-historical-read-only.png') })
  checks.push('Historical results retain source facts and cards but cannot confirm an old profile for current-scope discovery.')
  // Main keeps the dataset picker on tab pages, rather than detail pages.
  await page.getByRole('link', { name: 'Topics', exact: true }).click()
  const beforeSwitch = requests.filter((request) => request.endpoint.startsWith('/comparisons')).length
  await page.getByRole('combobox', { name: 'Dataset' }).selectOption('gplay_fixture')
  await page.waitForURL((url) => url.searchParams.get('dataset') === 'gplay_fixture' && url.hash === '#/overview')
  await page.getByRole('heading', { name: 'Fixture App', exact: true }).waitFor()
  assert.ok(requests.some((request) => request.endpoint === '/d/gplay_fixture/overview'))
  await page.getByRole('link', { name: 'Add a game or app', exact: true }).waitFor()
  assert.equal(await page.locator('.comparison-panel').count(), 0)
  assert.equal(requests.filter((request) => request.endpoint.startsWith('/comparisons')).length, beforeSwitch)
  assert.equal(requests.some((request) => /\/d\/[^/]+\/comparisons/.test(request.endpoint)), false)
  assert.deepEqual(errors, [])
  checks.push('Dataset switching opens main Overview and removes comparison state; Build navigation remains and comparison endpoints stay at hub scope.')
  const postCount = () => requests.filter((request) => request.method === 'POST').length
  const beforeCompare = postCount()
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.getByRole('link', { name: 'Compare', exact: true }).click()
  await page.getByRole('heading', { name: 'Compare', exact: true }).waitFor()
  await page.getByText('Choose a Steam game using Dataset above to see its gameplay comparisons.', { exact: true }).waitFor()
  assert.equal(postCount(), beforeCompare)
  feed = true
  await page.getByRole('combobox', { name: 'Dataset', exact: true }).selectOption('steam_10')
  await page.waitForURL((url) => url.searchParams.get('dataset') === 'steam_10' && url.hash === '#/compare')
  await page.getByText('4 of 4 themes screened · 1 clear issues · 2 skipped · 1 failed or stopped.', { exact: true }).waitFor()
  assert.deepEqual(autoRequests.map((body) => body.scope_id), ['verified', 'partial', 'rejected', 'feed-failure'])
  assert.equal(await page.locator('.compare-feed-item').count(), 1)
  assert.equal(await page.getByRole('radio').count(), 0)
  assert.equal(await page.getByRole('combobox').count(), 1, 'Only the header dataset selector remains')
  await page.locator('.comparison-issue').waitFor()
  const proposedFix = page.locator('.compact-fix').first()
  assert.equal(await proposedFix.getByRole('heading', { name: item.hypothesis, exact: true }).isVisible(), true)
  assert.equal(await proposedFix.getByText(`Try: ${item.experiment}`, { exact: true }).isVisible(), true)
  assert.equal(await page.locator('.comparison-technical[open]').count(), 0)
  assert.equal(await page.locator('.compact-support[open]').count(), 0)
  assert.equal(await page.locator('.comparison-evidence').count(), 1, 'Local issue evidence is not duplicated')
  assert.equal(await page.getByText(/Workflow total:/).isVisible(), false)
  assert.equal(await page.getByText('Source not checked', { exact: true }).count(), 0, 'Checked direct cases take priority over unverified inspiration')
  await page.screenshot({ path: path.join(out, 'fixture-proposed-fix-viewport.png'), fullPage: false })
  await page.screenshot({ path: path.join(out, 'desktop-automatic-feed.png'), fullPage: true })
  const afterFirstFeed = autoRequests.length
  await page.getByRole('link', { name: 'Topics', exact: true }).click()
  await page.getByRole('heading', { name: 'Topics', exact: true }).waitFor()
  await page.getByRole('link', { name: 'Compare', exact: true }).click()
  await page.getByText('4 of 4 themes screened · 1 clear issues · 2 skipped · 1 failed or stopped.', { exact: true }).waitFor()
  assert.equal(autoRequests.length, afterFirstFeed, 'Back navigation restores terminal jobs without repeat POSTs')
  checks.push('Automatic feed processes each top-level theme once under StrictMode, shows only a clear issue, preserves skip/failure counts, and reuses cached terminal jobs without a selection step.')
  await page.setViewportSize({ width: 375, height: 812 })
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), true)
  // Main's mobile navigation scrolls horizontally to retain all five tabs.
  await page.getByRole('link', { name: 'Compare', exact: true }).scrollIntoViewIfNeeded()
  const compareTab = await page.getByRole('link', { name: 'Compare', exact: true }).boundingBox()
  assert.ok(compareTab && compareTab.x >= 0 && compareTab.x + compareTab.width <= 375)
  await page.screenshot({ path: path.join(out, 'mobile-automatic-feed.png'), fullPage: true })
  checks.push('Automatic issue cards and progress remain readable at 375px; Compare is fully reachable in main’s horizontally scrolling navigation.')
  await page.getByRole('link', { name: 'Topics', exact: true }).click()
  runHash = '7'.repeat(64); feedMode = 'no-proposal'
  await page.getByRole('link', { name: 'Compare', exact: true }).click()
  await page.getByText('4 of 4 themes screened · 1 clear issues · 2 skipped · 1 failed or stopped.', { exact: true }).waitFor()
  await page.getByRole('heading', { name: inspiredProposal.proposed_change, exact: true }).waitFor()
  await page.getByText('Game-inspired proposal · Broader inspiration', { exact: true }).waitFor()
  await page.getByText('Source not checked', { exact: true }).waitFor()
  assert.equal(await page.locator('.game-inspired-fix').count(), 1)
  assert.equal(await page.locator('.verdict').count(), 0)
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.locator('.game-inspired-fix').scrollIntoViewIfNeeded()
  await page.screenshot({ path: path.join(out, 'fixture-game-inspired-proposal-viewport.png'), fullPage: false })
  checks.push('Checked direct cases lead when available; otherwise a broader game-inspired proposal is prominent and explicitly source-unchecked, with no verified badge.')
  await page.getByRole('link', { name: 'Topics', exact: true }).click()
  runHash = '8'.repeat(64); feedMode = 'legacy-backfill'
  const beforeBackfill = proposalRequests.length
  await page.getByRole('link', { name: 'Compare', exact: true }).click()
  await page.getByText('4 of 4 themes screened · 1 clear issues · 2 skipped · 1 failed or stopped.', { exact: true }).waitFor()
  await page.getByRole('heading', { name: inspiredProposal.proposed_change, exact: true }).waitFor()
  assert.equal(proposalRequests.length, beforeBackfill + 1)
  assert.equal(await page.getByText('Historical draft must not mask the current proposal.', { exact: true }).count(), 0)
  await page.getByRole('link', { name: 'Topics', exact: true }).click()
  await page.getByRole('link', { name: 'Compare', exact: true }).click()
  await page.getByText('4 of 4 themes screened · 1 clear issues · 2 skipped · 1 failed or stopped.', { exact: true }).waitFor()
  assert.equal(proposalRequests.length, beforeBackfill + 1, 'A saved proposal child is reused without another paid request')
  checks.push('Legacy v1 drafts receive a separate cached v2 proposal bound to the original issue; parent evidence is unchanged and never relabelled as checked.')
  await page.getByRole('link', { name: 'Topics', exact: true }).click()
  runHash = '9'.repeat(64); feedMode = 'failed-proposal'
  const beforeFailedProposal = proposalRequests.length
  await page.getByRole('link', { name: 'Compare', exact: true }).click()
  await page.getByText('4 of 4 themes screened · 1 clear issues · 2 skipped · 2 failed or stopped.', { exact: true }).waitFor()
  await page.getByRole('heading', { name: inspiredProposal.proposed_change, exact: true }).waitFor()
  assert.equal(proposalRequests.length, beforeFailedProposal)
  await page.getByText('Source not checked', { exact: true }).waitFor()
  checks.push('A persisted game-inspired proposal remains visible after search failure without replacing the original failure or retrying search.')
  await page.getByRole('link', { name: 'Topics', exact: true }).click()
  runHash = 'f'.repeat(64); feedMode = 'stop'
  const beforeStop = autoRequests.length
  await page.getByRole('link', { name: 'Compare', exact: true }).click()
  await page.locator('.comparison-issue').waitFor()
  await page.getByRole('button', { name: 'Stop comparisons', exact: true }).click()
  await page.getByText(/Screening stopped. Remaining themes/).waitFor()
  await delay(1200)
  assert.equal(autoRequests.length, beforeStop + 1, 'Stop must prevent later theme submissions')
  assert.equal(current.state, 'cancelled')
  checks.push('Global Stop cancels the active comparison and prevents later submissions without treating incomplete screening as no issues.')
  await page.getByRole('link', { name: 'Topics', exact: true }).click()
  runHash = 'c'.repeat(64); feedMode = 'generation'
  const beforeChanged = autoRequests.length
  await page.getByRole('link', { name: 'Compare', exact: true }).click()
  await page.getByRole('alert').filter({ hasText: 'dataset changed during screening' }).waitFor()
  assert.equal(autoRequests.length, beforeChanged + 1, 'A changed run must stop the finite snapshot before another POST')
  assert.equal(await page.locator('.compare-feed-item').count(), 0, 'Older snapshot cards must be withheld after a generation mismatch')
  checks.push('The queue pins one run hash and withholds its cards when the dataset changes; no mixed-generation theme request is submitted.')
  await page.getByRole('link', { name: 'Topics', exact: true }).click()
  runHash = '6'.repeat(64); feedMode = 'last-stale'
  const beforeLastStale = autoRequests.length
  await page.getByRole('link', { name: 'Compare', exact: true }).click()
  await page.getByRole('alert').filter({ hasText: 'dataset changed during comparison' }).waitFor()
  assert.equal(autoRequests.length, beforeLastStale + 4)
  assert.equal(await page.locator('.compare-feed-item').count(), 0, 'A terminal stale response on the last theme must withhold prior cards too')
  checks.push('Every polled response is snapshot-checked before display, including a terminal stale response on the last theme.')
  await page.getByRole('link', { name: 'Topics', exact: true }).click()
  runHash = 'e'.repeat(64); feedMode = 'busy'
  const beforeBusy = autoRequests.length
  await page.getByRole('link', { name: 'Compare', exact: true }).click()
  await page.getByRole('alert').filter({ hasText: 'Fixture worker is busy' }).waitFor()
  await delay(100)
  assert.equal(autoRequests.length, beforeBusy + 1, 'Rejected requests never retry automatically')
  feedMode = 'normal'
  await page.getByRole('button', { name: 'Continue remaining themes', exact: true }).click()
  await page.getByText('4 of 4 themes screened · 1 clear issues · 2 skipped · 1 failed or stopped.', { exact: true }).waitFor()
  assert.equal(autoRequests.length, beforeBusy + 5, 'Explicit Continue may recover a rejected POST, without retrying accepted terminal jobs')
  checks.push('Rejected in-flight promises are released for explicit recovery only; failed/cancelled accepted jobs are not automatically refreshed.')
  assert.deepEqual(errors, [])
  await writeFile(path.join(out, 'acceptance.json'), JSON.stringify({ scope: 'rendering-only HTTP fixtures; no live/backend acceptance', checks, requests, errors }, null, 2))
  console.log(checks.map((check) => `PASS ${check}`).join('\n'))
} finally {
  await browser?.close()
  if (vite.exitCode === null) {
    const ended = new Promise((resolve) => vite.once('exit', resolve)); vite.kill(); await ended
  }
  await writeFile(path.join(out, 'vite.log'), log)
  const listening = await new Promise((resolve) => {
    const socket = net.connect(port, '127.0.0.1'); socket.once('connect', () => { socket.destroy(); resolve(true) }); socket.once('error', () => resolve(false))
  })
  assert.equal(listening, false, 'Owned Vite port must close')
}
