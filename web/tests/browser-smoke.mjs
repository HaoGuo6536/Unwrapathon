import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
import { chromium } from 'playwright-core'

const base = process.env.UI_BASE_URL || 'http://127.0.0.1:5173'
const out = process.env.VERIFICATION_DIR ? new URL(`file:///${process.env.VERIFICATION_DIR.replaceAll('\\', '/').replace(/\/$/, '')}/`) : new URL('../dist/verification/', import.meta.url)
await mkdir(out, { recursive: true })
// Use an installed browser only: this test never downloads a browser or calls a CDN.
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'msedge', headless: true })
try {
  const context = await browser.newContext()
  await context.route('**/*', (route) => {
    const url = new URL(route.request().url())
    return url.origin === new URL(base).origin ? route.continue() : route.abort()
  })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  await page.goto(base)
  await page.locator('.dataset strong').filter({ hasText: 'fixture' }).waitFor()
  assert.equal(await page.locator('.dataset strong').textContent(), 'fixture')
  await page.getByText('2 member themes · open cards', { exact: true }).waitFor()
  assert.equal(await page.getByText('No Unwrapped recap for this dataset, so here are its topics.', { exact: true }).count(), 1)
  assert.equal(new URL(page.url()).hash, '#/topics')
  console.log('PASS real fixture /unwrapped 404 opens Topics with an inline notice')
  const cards = page.locator('.topic-card > article')
  // Cards follow the served ranking (each topic's own state.rank_score since PLAN-012 change 6).
  const served = await (await page.request.get(`${base}/api/topics`)).json()
  assert.deepEqual(await cards.locator('h2').allTextContents(), served.topics.map((topic) => topic.label.label))
  // The fixture's REJECTED singleton rises in its last two buckets, so S6.3 ranks it first.
  assert.deepEqual(served.topics[0].theme_ids, ['rejected'])
  const multi = cards.filter({ has: page.getByRole('heading', { name: 'Downloads stop on screen lock' }) })
  const single = cards.filter({ has: page.getByRole('heading', { name: 'Rejected downloads' }) })
  assert.equal(await page.getByText('No topics for this dataset, so here are its themes.', { exact: true }).count(), 0)
  // The member count is said once, on the disclosure that opens the members.
  const summary = (name) => page.locator('.topic-card').filter({ has: page.getByRole('heading', { name }) }).locator('.member-disclosure > summary').textContent()
  assert.equal(await summary('Downloads stop on screen lock'), '2 member themes · open cards')
  assert.equal(await summary('Rejected downloads'), '1 member theme · open cards')
  // Verified carries no stamp or check marks; only exceptions are flagged.
  assert.equal(await multi.locator('.quote').count(), 3)
  assert.equal(await multi.locator('.verdict, .quote-mark').count(), 0)
  assert.equal(await single.getAttribute('class'), 'insight-card is-muted')
  assert.equal(await single.getByText('QUOTE_NOT_VERBATIM', { exact: true }).count(), 3)
  // Served topics now carry a group TemporalState, so the share chart replaces the counts line.
  assert.equal(await cards.getByRole('img', { name: /^Share of reviews per day over/ }).count(), 2)
  assert.equal(await cards.getByText('Records per bucket (all member themes)', { exact: true }).count(), 0)
  assert.equal(await multi.locator('polyline').count(), 1)
  assert.equal(await page.locator('.topic-members').count(), 0)
  await page.getByText('2 member themes · open cards', { exact: true }).click()
  const members = page.locator('.topic-members article')
  await members.nth(1).waitFor()
  assert.deepEqual(await members.locator('h2').allTextContents(), ['Partial downloads', 'Verified downloads'])
  assert.equal(await members.nth(0).locator('.verdict-partial').count(), 1)
  assert.equal(await members.nth(0).getByText('passed', { exact: true }).count(), 0)
  assert.equal(await members.nth(0).getByText('QUOTE_NOT_VERBATIM', { exact: true }).count(), 2)
  assert.equal(await members.nth(1).locator('.quote').count(), 3)
  assert.equal(await members.nth(1).locator('.verdict, .quote-mark').count(), 0)
  await page.getByRole('link', { name: 'Source ↗' }).first().waitFor()
  const source = page.getByRole('link', { name: 'Source ↗' }).first()
  assert.equal(await source.getAttribute('target'), '_blank')
  assert.equal(await source.getAttribute('rel'), 'noopener noreferrer')
  assert.equal(await page.getByRole('button', { name: 'Show record' }).first().getAttribute('aria-expanded'), 'false')
  await page.getByRole('button', { name: 'Show record' }).first().click()
  await page.locator('.raw-text').first().waitFor()
  assert.match(await page.locator('.raw-text').first().textContent(), /downloads stop playing/)
  console.log('PASS real fixture: ranked topics, member counts, combined sparklines, lazy member disclosure, VERIFIED/PARTIAL/REJECTED, source attributes and raw record')

  // Secondary detail is removed, not hidden: no trust breakdown, confidence or model metadata.
  assert.equal(await page.locator('.trust, .confidence, .computation, .fallback-list, footer').count(), 0)
  assert.equal(await page.getByText('heuristic trust (hand-set weights)').count(), 0)
  console.log('PASS cards carry no trust breakdown, confidence or computation')

  for (const width of [360, 768, 1440]) {
    for (const colorScheme of ['light', 'dark']) {
      await page.setViewportSize({ width, height: 1000 })
      await page.emulateMedia({ colorScheme })
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true, `${width}px ${colorScheme}: horizontal overflow`)
      // One committed world: the navy shell does not follow the system colour scheme.
      assert.equal(await page.evaluate(() => getComputedStyle(document.body).backgroundColor), 'rgb(29, 30, 48)')
      await page.screenshot({ path: fileURLToPath(new URL(`topics-${width}-${colorScheme}.png`, out)), fullPage: true })
      console.log(`PASS layout ${width}px ${colorScheme}: no horizontal overflow, navy shell`)
    }
  }
  await page.setViewportSize({ width: 360, height: 900 })
  await page.route('**/api/topics', (route) => route.fulfill({ status: 404, contentType: 'application/json', body: '{"detail":"Not Found"}' }))
  await page.reload()
  await page.getByText('No topics for this dataset, so here are its themes.', { exact: true }).waitFor()
  assert.deepEqual(await page.locator('article h2').allTextContents(), ['Partial downloads', 'Verified downloads', 'Rejected downloads'])
  console.log('PASS explicit /topics 404: ranked themes fallback and inline notice')
  await page.getByRole('link', { name: 'Open theme · 1 child →' }).click()
  await page.getByText('No label attempt recorded.').waitFor()
  assert.equal(await page.locator('[data-verdict="UNLABELLED"].is-muted').count(), 1)
  await page.getByRole('link', { name: 'Open theme →' }).click()
  await page.getByRole('link', { name: '↑ Parent theme' }).waitFor()
  console.log('PASS detail: child drill-down and greyed UNLABELLED state')
  await page.getByRole('link', { name: 'Overview', exact: true }).click()
  await page.getByRole('region', { name: 'Overview', exact: true }).waitFor({ state: 'attached' })
  await page.getByRole('heading', { name: 'Review activity', exact: true }).waitFor({ state: 'visible' })
  // Asking lives only on the deck's last page, so Overview and Topics have no question box.
  assert.equal(await page.getByLabel('Your question').isVisible(), false)
  console.log('PASS Overview review activity, with no question box outside the deck')

  // Explicit UI-contract mocks over REAL fixture citations. The fixture intentionally
  // has no recap/cache; real-dataset smoke separately covers actual 200 responses.
  const fixtureThemes = await (await page.request.get(`${base}/api/themes`)).json()
  const verified = fixtureThemes.themes.find((theme) => theme.theme_id === 'verified')
  const fragments = await Promise.all(verified.label.citations.map(async (citation) => {
    const record = await (await page.request.get(`${base}/api/records/${citation.record_id}`)).json()
    return { ...citation, theme_id: 'verified', date: new Date(record.timestamp_source * 1000).toISOString().slice(0, 10), source_uri: record.source_uri }
  }))
  const note = { question: 'Fixture question', theme_ids: ['verified'], topic_ids: [], window: null, fragments, verification: verified.verification, source: 'cache', error: null, pool_ids: fragments.map((item) => item.record_id) }
  const recap = { schema_version: 1, dataset: 'fixture', window: { start: '1970-01-01', end: '1970-01-02', days: 2 }, inputs_sha256: {}, fallbacks: [],
    cards: ['C1', 'C4', 'C8'].map((id) => ({ card_id: id, title: `${id} fixture recap`, rule: 'fixture_ui_contract', parameters: {}, scope_record_ids: [], numbers: { reviews: 3 }, topic_id: null, topic_label: 'Hidden candidate', quotes: verified.label.citations, quote_topic_ids: {}, verification: verified.verification, withheld: id === 'C4' ? 'Excess below floor' : null, ...(id === 'C8' ? { note } : {}) })) }
  await page.route('**/api/unwrapped', (route) => route.fulfill({ json: recap }))
  await page.getByRole('link', { name: 'Unwrapped', exact: true }).click()
  await page.locator('[data-card-id="C1"]').waitFor()
  await page.emulateMedia({ reducedMotion: 'reduce' })
  // A full-screen deck: the page never scrolls up and down, and there are no Back/Next buttons.
  assert.equal(await page.evaluate(() => document.documentElement.classList.contains('deck-view') && document.documentElement.scrollHeight <= innerHeight), true)
  assert.equal(await page.getByRole('button', { name: /^(Back|Next)$/ }).count(), 0)
  await page.locator('.unwrapped-deck').focus()
  await page.keyboard.press('ArrowRight')
  assert.equal(await page.locator('[data-card-id="C4"]').count(), 0)
  assert.equal(await page.locator('.yarn-stop').count(), 3)
  await page.getByRole('button', { name: /^Card 2:/ }).click()
  await page.locator('.unwrapped-card .ransom-tile').first().waitFor()
  assert.equal(await page.locator('.unwrapped-card .ransom-tile').first().evaluate((el) => getComputedStyle(el).animationName), 'none')
  assert.equal(await page.getByText("Every fragment is a real review. The order is the bot's.", { exact: true }).count(), 1)
  // The last page only asks questions; first the real fixture's 503s, then mocked answers.
  await page.getByRole('button', { name: 'Ask the reviews', exact: true }).click()
  await page.getByLabel('Your question').fill('What changed this week?')
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  await page.getByRole('alert').filter({ hasText: 'live questions need the network; try a rehearsed question' }).waitFor()
  console.log('PASS Ask page and real POST /ask 503 message')
  await page.getByRole('radio', { name: 'Ransom note', exact: true }).click()
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  await page.getByRole('alert').filter({ hasText: 'try a rehearsed question' }).waitFor()
  assert.equal(await page.locator('.ask-answer .ransom-tile').count(), 0)
  console.log('PASS real fixture POST /ransom 503 is plain text, never tiles')
  await page.route('**/api/ransom', (route) => route.fulfill({ json: note }))
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 1000 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight), true)
    await page.screenshot({ path: path.join(fileURLToPath(out), `unwrapped-${width}.png`) })
  }
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  await page.locator('.ask-answer .ransom-tile').first().waitFor()
  await page.keyboard.press('Tab')
  await page.locator('.ask-answer .ransom-tile').first().focus()
  assert.equal(await page.locator('.ask-answer .ransom-tile').first().locator('.fragment-provenance').isVisible(), true)
  assert.doesNotMatch(await page.locator('.ask-answer .ransom-tile').first().textContent(), /Record:|https?:/)
  await page.locator('.ask-answer .ransom-tile').first().click()
  await page.getByRole('heading', { name: 'Original review' }).waitFor()
  // Back on the deck, the Ask page is where it was.
  await page.goBack()
  await page.getByRole('button', { name: 'Ask the reviews', exact: true }).waitFor()
  assert.equal(await page.getByRole('button', { name: 'Ask the reviews', exact: true }).getAttribute('aria-current'), 'step')
  console.log('PASS mocked UI contract: Unwrapped deck, omitted C4, C8 note, reduced motion, 3 viewport widths, Ask page, ransom mode and record route')
  const failed = { ...fragments[1], reason: 'NOT_WORD_ALIGNED' }
  note.verification = { verdict: 'PARTIAL', checked: 3, passed: 2, explanation: '2/3 passed', failures: [failed] }
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  await page.locator('.ask-answer .ransom-failures').getByText('NOT_WORD_ALIGNED', { exact: true }).waitFor()
  assert.equal(await page.locator('.ask-answer .ransom-tile').count(), 2)
  assert.equal(await page.locator('.ask-answer .ransom-tile').filter({ hasText: failed.quote }).count(), 0)
  assert.equal(await page.locator('.ask-answer .ransom-tile').filter({ hasText: '✓' }).count(), 0)
  note.error = 'NO_FRAGMENTS'
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  await page.locator('.ask-answer').getByText("The reviews don't have the words for that.", { exact: true }).waitFor()
  assert.equal(await page.locator('.ask-answer .ransom-tile').count(), 0)
  assert.equal(await page.locator('.ask-answer').getByText("Every fragment is a real review. The order is the bot's.", { exact: true }).count(), 0)
  assert.equal(await page.locator('.ask-answer .verdict, .ask-answer .verification-note, .ask-answer .is-muted').count(), 0)
  console.log('PASS mocked R4 attacks: failed candidates never tiled/checked; NO_FRAGMENTS is a plain abstention')
  assert.deepEqual(errors, [])
  console.log('PASS browser console: no uncaught page errors; no external requests allowed')
  await context.close()
} finally {
  await browser.close()
}
