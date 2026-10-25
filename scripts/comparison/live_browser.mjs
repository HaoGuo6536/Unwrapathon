// Separate extraction and human-confirmed gameplay discovery, then guarded offline replay.
import assert from 'node:assert/strict'
import { spawn, spawnSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import net from 'node:net'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { setTimeout as delay } from 'node:timers/promises'
import { parseArgs } from 'node:util'

const root = fileURLToPath(new URL('../../', import.meta.url))
const web = path.join(root, 'web')
const { values: args } = parseArgs({ options: { config: { type: 'string' }, phase: { type: 'string' },
  'evidence-dir': { type: 'string' }, authorization: { type: 'string' }, confirmation: { type: 'string' },
  'ui-port': { type: 'string', default: '5173' },
  check: { type: 'boolean', default: false }, execute: { type: 'boolean', default: false } } })
assert.match(args['ui-port'], /^\d+$/, '--ui-port must be an integer from 1 to 65535')
const uiPort = Number(args['ui-port'])
assert.ok(Number.isInteger(uiPort) && uiPort >= 1 && uiPort <= 65535, '--ui-port must be an integer from 1 to 65535')
const sha = (value) => createHash('sha256').update(value).digest('hex')
const canonical = (value) => Array.isArray(value) ? value.map(canonical) : value && typeof value === 'object'
  ? Object.fromEntries(Object.keys(value).sort().map((key) => [key, canonical(value[key])])) : value
const digest = (value) => sha(JSON.stringify(canonical(value)))
assert.ok(args.config && ['extract', 'discover'].includes(args.phase), '--config and --phase extract|discover required')
assert.ok(args.check !== args.execute, 'Choose --check (no calls) or explicit --execute')
const configPath = path.resolve(args.config)
const configHash = sha(await readFile(configPath))
const config = JSON.parse(await readFile(configPath, 'utf8'))
const python = path.join(root, '.venv/Scripts/python.exe')
const runtimeCheck = spawnSync(python, ['-c',
  "import runpy,sys; from pathlib import Path; runpy.run_path(sys.argv[1])['load_config'](Path(sys.argv[2]))",
  path.join(root, 'scripts/comparison/live_acceptance.py'), configPath], { cwd: root, encoding: 'utf8', windowsHide: true })
assert.equal(runtimeCheck.status, 0, `Current provider/model/version configuration required: ${runtimeCheck.stderr}`)
assert.equal(config.comparison_scope, 'mechanics-direct-examples-v3'); assert.equal(config.scope_kind, 'theme')
assert.equal(config.candidate_sources_seeded, false)
for (const value of [config.dataset, config.scope_id]) assert.match(value, /^[a-z0-9_]{1,64}$/)
const acceptance = path.resolve(root, config.acceptance_root)
const provenance = JSON.parse(await readFile(path.join(acceptance, 'provenance.json'), 'utf8'))
assert.equal(provenance.config_file_sha256, configHash)
const directory = path.join(acceptance, 'processed', config.dataset)
assert.equal(sha(await readFile(path.join(directory, 'run.json'))), provenance.run_sha256)
assert.equal(sha(await readFile(path.join(directory, 'records.jsonl'))), provenance.records_sha256)
const out = args['evidence-dir'] && path.resolve(args['evidence-dir'])
const inside = (value) => { const relative = path.relative(acceptance, value); return relative && !relative.startsWith('..') && !path.isAbsolute(relative) }
if (out) assert.ok(inside(out), 'New evidence directory must be inside this isolated root')
let confirmation, extraction
if (args.confirmation) {
  confirmation = JSON.parse(await readFile(args.confirmation, 'utf8'))
  assert.equal(args.phase, 'discover'); assert.equal(confirmation.reviewer_kind, 'human'); assert.equal(confirmation.confirmed, true)
  assert.ok(confirmation.reviewer?.trim() && Number.isFinite(Date.parse(confirmation.confirmed_at)))
  assert.equal(confirmation.config_file_sha256, configHash); assert.equal(confirmation.run_hash, provenance.run_sha256)
  assert.ok(typeof confirmation.refinement === 'string' && confirmation.refinement.length <= 1500)
  assert.ok(inside(path.resolve(confirmation.extraction_path)), 'Saved extraction must belong to this isolated root')
  const raw = await readFile(confirmation.extraction_path)
  assert.equal(sha(raw), confirmation.extraction_file_sha256)
  extraction = JSON.parse(raw)
  assert.equal(extraction.id, confirmation.profile_job_id); assert.equal(extraction.state, 'needs_selection')
  assert.equal(extraction.historical, false); assert.equal(extraction.stale, false)
  assert.equal(extraction.run_hash, provenance.run_sha256); assert.equal(extraction.dataset, config.dataset)
  assert.equal(extraction.scope_id, config.scope_id); assert.equal(extraction.scope_kind, config.scope_kind)
  const selected = extraction.profiles.find((profile) => profile.profile_id === confirmation.profile_id)
  assert.ok(selected, 'Human must identify an exact saved profile; no first-profile fallback')
  assert.equal(digest(selected), confirmation.profile_sha256)
  assert.equal(selected.scope_version, config.comparison_scope); assert.equal(selected.eligibility, 'mechanics_balance')
  assert.equal(selected.specificity, 'specific')
  assert.ok([selected.symptom, selected.mechanic, selected.observed_behavior].every((value) => value?.trim()))
  assert.ok(selected.detail_basis !== 'developer_context' || selected.developer_context?.trim())
}
if (args.authorization) {
  const approval = JSON.parse(await readFile(args.authorization, 'utf8'))
  assert.equal(approval.approved, true); assert.equal(approval.config_file_sha256, configHash)
  assert.ok(approval.approved_by?.trim() && approval.authorization_reference?.trim() && Number.isFinite(Date.parse(approval.approved_at)))
  assert.equal(sha(await readFile(approval.development_freeze_path)), approval.development_freeze_sha256)
}
assert.ok(args.phase !== 'discover' || confirmation, 'Discovery requires saved human --confirmation')
if (args.check) {
  console.log(JSON.stringify({ status: 'configuration_checked_only', phase: args.phase, config_file_sha256: configHash,
    human_confirmation_checked: !!confirmation, ui_port: uiPort, model_calls: 0, source_calls: 0, servers_started: 0 }))
  process.exit(0)
}
assert.ok(out && args.authorization, 'Execution requires a new --evidence-dir and --authorization binding the reviewed target/development freeze')
const reuseProfileId = confirmation?.profile_job_id
// An acceptance rerun must never overwrite or silently reuse a prior attempt.
await mkdir(out)
const { chromium } = await import(new URL('../../web/node_modules/playwright-core/index.mjs', import.meta.url))
const apiPort = 8001
const ui = `http://127.0.0.1:${uiPort}`
const address = `${ui}/?dataset=${encodeURIComponent(config.dataset)}#/themes/${encodeURIComponent(config.scope_id)}`
const serverArgs = ['scripts/comparison/live_acceptance.py', '--config', configPath, '--root', acceptance, '--serve', '--port', String(apiPort), '--ui-port', String(uiPort)]
const logs = {}, children = [], responses = [], pageErrors = [], packets = []
let browser, liveJob, offlineJob, api
function start(name, command, args, cwd, env = {}) {
  logs[name] = ''
  const child = spawn(command, args, { cwd, env: { ...process.env, ...env }, stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true })
  child.stdout.on('data', (chunk) => { logs[name] += chunk }); child.stderr.on('data', (chunk) => { logs[name] += chunk })
  child.on('error', (error) => { logs[name] += String(error) })
  children.push(child); return child
}
async function stop(child) {
  if (!child || child.exitCode !== null || child.signalCode !== null) return
  const stopped = new Promise((resolve) => child.once('exit', resolve)); child.kill(); await stopped
}
async function ready(url, child) {
  for (let count = 0; count < 200; count++) {
    if (child.exitCode !== null) throw new Error(`Owned server exited: ${url}`)
    try { if ((await fetch(url)).ok) return } catch { /* Wait for this owned server. */ }
    await delay(100)
  }
  throw new Error(`Server startup timeout: ${url}`)
}
async function assertFree(port) {
  await new Promise((resolve, reject) => {
    const server = net.createServer(); server.once('error', () => reject(new Error(`Port ${port} occupied; refusing to alter another service`)))
    server.listen(port, '127.0.0.1', () => server.close(resolve))
  })
}
async function terminal(seconds) {
  const end = Date.now() + seconds * 1000
  while (Date.now() < end) {
    const last = packets.at(-1)
    if (last?.state && last.state !== 'running') return last
    await delay(200)
  }
  throw new Error('Comparison exceeded bounded browser wait')
}
try {
  await assertFree(apiPort); await assertFree(uiPort)
  api = start('live-api', python, serverArgs, root)
  await ready(`http://127.0.0.1:${apiPort}/hub`, api)
  const vite = start('vite', process.execPath, ['node_modules/vite/bin/vite.js', '--port', String(uiPort)], web,
    { API_TARGET: `http://127.0.0.1:${apiPort}` })
  await ready(ui, vite)
  browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' })
  await context.route('**/*', (route) => new URL(route.request().url()).origin === ui ? route.continue() : route.abort())
  if (reuseProfileId) {
    // Restore only the prior genuine local profile; no candidates or model answers are injected.
    await context.addInitScript(({ id, key }) => {
      if (!sessionStorage.getItem(key)) sessionStorage.setItem(key, JSON.stringify({ id, profileJobId: id }))
    }, { id: reuseProfileId, key: `unwrapathon.comparison.v1:${config.dataset}:theme:${config.scope_id}` })
  }
  const page = await context.newPage()
  page.on('pageerror', (error) => pageErrors.push(error.message))
  page.on('response', async (response) => {
    const url = new URL(response.url())
    if (!url.pathname.startsWith('/api/comparisons')) return
    try {
      const data = await response.json()
      responses.push({ url: url.pathname, method: response.request().method(), status: response.status(), data })
      if (data.id) packets.push(data)
    } catch { /* Decode errors surface in the UI. */ }
  })
  await page.goto(address)
  const panel = page.locator('.comparison-panel')
  if (!reuseProfileId) await panel.getByRole('button', { name: 'Choose a gameplay issue', exact: true }).click()
  liveJob = await terminal(reuseProfileId ? 15 : 70)
  if (reuseProfileId) {
    assert.equal(liveJob.id, reuseProfileId)
    assert.equal(liveJob.state, 'needs_selection')
  }
  await writeFile(path.join(out, 'profile-job.json'), JSON.stringify(liveJob, null, 2))
  await page.screenshot({ path: path.join(out, 'live-profile.png'), fullPage: true })
  if (args.phase === 'extract') {
    assert.equal(liveJob.budgets.source_operations, 0, 'Extraction cannot collect candidate sources')
    assert.equal(liveJob.budgets.search_requests, 0, 'Extraction cannot perform web search')
    assert.equal(liveJob.budgets.search_tool_calls, 0, 'Extraction cannot perform search tool actions')
    assert.ok(liveJob.budgets.model_requests <= 2, 'Extraction request cap exceeded')
    await writeFile(path.join(out, 'human-confirmation-template.json'), JSON.stringify({ reviewer_kind: 'human', reviewer: null,
      confirmed: false, confirmed_at: null, config_file_sha256: configHash, run_hash: provenance.run_sha256,
      extraction_path: path.join(out, 'profile-job.json'), extraction_file_sha256: sha(await readFile(path.join(out, 'profile-job.json'))),
      profile_job_id: liveJob.id, profile_id: null, profile_sha256: null, refinement: '' }, null, 2))
    await writeFile(path.join(out, 'extraction-summary.json'), JSON.stringify({ status: 'human_profile_review_pending',
      state: liveJob.state, reason: liveJob.reason, profiles: liveJob.profiles,
      profile_hashes: Object.fromEntries(liveJob.profiles.map((profile) => [profile.profile_id, digest(profile)])),
      budgets: liveJob.budgets, config_file_sha256: configHash, discovery_started: false }, null, 2))
    console.log(JSON.stringify({ phase: 'extract', state: liveJob.state, reason: liveJob.reason, discovery_started: false }))
  } else {
    assert.equal(liveJob.historical, false); assert.equal(liveJob.stale, false)
    const actual = liveJob.profiles.find((profile) => profile.profile_id === confirmation.profile_id)
    assert.equal(digest(actual), confirmation.profile_sha256, 'Saved profile changed after human confirmation')
    await panel.locator(`input[type="radio"][value=${JSON.stringify(confirmation.profile_id)}]`).check()
    if (confirmation.refinement) await panel.getByRole('textbox').fill(confirmation.refinement)
    packets.length = 0
    await panel.getByRole('button', { name: 'Confirm gameplay issue and search', exact: true }).click()
    liveJob = await terminal(190)
  await writeFile(path.join(out, 'live-job.json'), JSON.stringify(liveJob, null, 2))
  const discoverySubmission = responses.findLast((response) => response.method === 'POST'
    && response.data.id === liveJob.id && response.data.profile_job_id)
  assert.ok(discoverySubmission, 'Live acceptance requires an actual discovery submission')
  assert.equal(discoverySubmission.status, 202)
  assert.equal(discoverySubmission.data.cached, false, 'A cached submission is not live discovery')
  assert.equal(discoverySubmission.data.state, 'running')
  assert.ok(liveJob.budgets.model_requests <= 3 && liveJob.budgets.source_operations <= 24, 'Discovery request/operation cap exceeded')
  assert.ok(liveJob.budgets.search_requests <= 1 && liveJob.budgets.search_tool_calls <= 3, 'Search request/tool-action cap exceeded')
  if (liveJob.result?.cases.length) {
    await panel.locator('.comparison-case').first().waitFor()
    await panel.locator('.comparison-sources > summary').first().click()
    assert.equal(await panel.locator('.verdict').count(), 0)
  }
  await page.screenshot({ path: path.join(out, 'live-result.png'), fullPage: true })
  console.log(JSON.stringify({ phase: 'live', state: liveJob.state, reason: liveJob.reason,
    cases: liveJob.result?.cases.length ?? 0, model: liveJob.result?.model ?? liveJob.model, budgets: liveJob.budgets }))
  await stop(api)
  api = start('offline-api', python, [...serverArgs, '--offline'], root)
  await ready(`http://127.0.0.1:${apiPort}/hub`, api)
  packets.length = 0
  await page.reload()
  offlineJob = await terminal(15)
  assert.equal(offlineJob.id, liveJob.id)
  assert.equal(offlineJob.state, liveJob.state)
  assert.deepEqual(offlineJob.result, liveJob.result)
  if (liveJob.result) assert.equal(offlineJob.cached, true)
  const guard = JSON.parse(await readFile(path.join(acceptance, 'offline_guard.json'), 'utf8'))
  assert.equal(guard.blocked_attempts, 0)
  assert.deepEqual(pageErrors, [])
  await writeFile(path.join(out, 'offline-job.json'), JSON.stringify(offlineJob, null, 2))
  await page.screenshot({ path: path.join(out, 'offline-replay.png'), fullPage: true })
  const accepted = liveJob.state === 'completed' && liveJob.result?.cases.some((item) => item.eligibility === 'mechanics_balance')
  const extractionBudgets = extraction?.budgets ?? {}
  const discoveryBudgets = liveJob.budgets ?? liveJob.result?.budgets ?? {}
  const totalBudgets = Object.fromEntries(['model_requests', 'input_tokens', 'output_tokens', 'elapsed_seconds', 'source_operations', 'search_requests', 'search_tool_calls']
    .map((key) => [key, (extractionBudgets[key] ?? 0) + (discoveryBudgets[key] ?? 0)]))
  const summary = { scope: 'real unseeded gameplay collection then guarded offline replay; not full quality acceptance',
    config_file_sha256: configHash, confirmation, extraction_budgets: extractionBudgets, discovery_budgets: discoveryBudgets, total_budgets: totalBudgets,
    reused_profile_job_id: reuseProfileId ?? null,
    C7_live_to_cached_case: accepted ? 'pass' : 'failed: no completed eligible live case',
    state: liveJob.state, reason: liveJob.reason, cases: liveJob.result?.cases.length ?? 0,
    model: liveJob.result?.model ?? liveJob.model, budgets: liveJob.budgets,
    source_manifest: liveJob.result?.source_manifest ?? {}, offline_guard: guard, page_errors: pageErrors }
  await writeFile(path.join(out, 'acceptance.json'), JSON.stringify(summary, null, 2))
  console.log(JSON.stringify({ phase: 'offline', exact_state_and_result_replay: true, blocked_attempts: guard.blocked_attempts,
    C7: summary.C7_live_to_cached_case }))
  }
} finally {
  // Persist evidence before cleanup so a process-stop issue cannot discard the run.
  for (const [name, log] of Object.entries(logs)) await writeFile(path.join(out, `${name}.log`), log)
  await writeFile(path.join(out, 'responses.json'), JSON.stringify(responses, null, 2))
  await browser?.close()
  for (const child of children.reverse()) await stop(child)
}
