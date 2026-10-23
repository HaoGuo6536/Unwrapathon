import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

const base = process.env.UI_BASE_URL || 'http://127.0.0.1:5173'
const out = new URL('../dist/verification/', import.meta.url)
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
  const cards = page.locator('.topic-card > article')
  // Cards follow the served ranking (each topic's own state.rank_score since PLAN-012 change 6).
  const served = await (await page.request.get(`${base}/api/topics`)).json()
  assert.deepEqual(await cards.locator('h2').allTextContents(), served.topics.map((topic) => topic.label.label))
  // The fixture's REJECTED singleton rises in its last two buckets, so S6.3 ranks it first.
  assert.deepEqual(served.topics[0].theme_ids, ['rejected'])
  const multi = cards.filter({ has: page.getByRole('heading', { name: 'Downloads stop on screen lock' }) })
  const single = cards.filter({ has: page.getByRole('heading', { name: 'Rejected downloads' }) })
  assert.equal(await page.getByText('topics unavailable: showing themes', { exact: true }).count(), 0)
  assert.equal(await multi.locator('.card-heading').getByText('2 member themes', { exact: true }).count(), 1)
  assert.equal(await single.locator('.card-heading').getByText('1 member theme', { exact: true }).count(), 1)
  assert.equal(await multi.getByText('✓ verified', { exact: true }).count(), 3)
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
  assert.equal(await members.nth(0).getByText('✓ verified', { exact: true }).count(), 0)
  assert.equal(await members.nth(0).getByText('passed', { exact: true }).count(), 1)
  assert.equal(await members.nth(0).getByText('QUOTE_NOT_VERBATIM', { exact: true }).count(), 2)
  assert.equal(await members.nth(1).getByText('✓ verified', { exact: true }).count(), 3)
  await page.getByRole('link', { name: 'Source ↗' }).first().waitFor()
  const source = page.getByRole('link', { name: 'Source ↗' }).first()
  assert.equal(await source.getAttribute('target'), '_blank')
  assert.equal(await source.getAttribute('rel'), 'noopener noreferrer')
  await page.getByRole('button', { name: 'Show record' }).first().click()
  await page.locator('.raw-text').waitFor()
  assert.match(await page.locator('.raw-text').textContent(), /downloads stop playing/)
  console.log('PASS real fixture: ranked topics, member counts, combined sparklines, lazy member disclosure, VERIFIED/PARTIAL/REJECTED, source attributes and raw record')

  const trust = cards.nth(0).locator('.trust')
  const summary = trust.locator('summary')
  await summary.focus()
  assert.equal(await trust.locator('.trust-panel').isVisible(), true, 'Focus must reveal trust formulas')
  assert.equal(await trust.locator('dt').count(), 6)
  await summary.evaluate((element) => element.blur())
  await summary.hover()
  assert.equal(await trust.locator('.trust-panel').isVisible(), true, 'Hover must reveal trust formulas')
  await page.mouse.move(0, 0)
  console.log('PASS keyboard focus and pointer hover reveal all six trust dimensions')

  for (const width of [360, 768, 1440]) {
    for (const colorScheme of ['light', 'dark']) {
      await page.setViewportSize({ width, height: 1000 })
      await page.emulateMedia({ colorScheme })
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true, `${width}px ${colorScheme}: horizontal overflow`)
      const bg = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--bg').trim())
      assert.equal(bg, colorScheme === 'dark' ? '#10191f' : '#f5f6f8')
      await page.screenshot({ path: fileURLToPath(new URL(`topics-${width}-${colorScheme}.png`, out)), fullPage: true })
      console.log(`PASS layout ${width}px ${colorScheme}: no horizontal overflow, color scheme applied`)
    }
  }
  await page.setViewportSize({ width: 360, height: 900 })
  await page.route('**/api/topics', (route) => route.fulfill({ status: 404, contentType: 'application/json', body: '{"detail":"Not Found"}' }))
  await page.reload()
  await page.getByText('topics unavailable: showing themes', { exact: true }).waitFor()
  assert.deepEqual(await page.locator('article h2').allTextContents(), ['Partial downloads', 'Verified downloads', 'Rejected downloads'])
  console.log('PASS explicit /topics 404: ranked themes fallback and footer signal')
  await page.getByRole('link', { name: 'Open theme · 1 child →' }).click()
  await page.getByText('No label attempt recorded.').waitFor()
  assert.equal(await page.locator('[data-verdict="UNLABELLED"].is-muted').count(), 1)
  await page.getByRole('link', { name: 'Open theme →' }).click()
  await page.getByRole('link', { name: '↑ Parent theme' }).waitFor()
  console.log('PASS detail: child drill-down and greyed UNLABELLED state')
  await page.getByRole('link', { name: 'Emerging', exact: true }).click()
  await page.getByText('Emerging · 3.0× baseline').waitFor()
  assert.equal(await page.locator('article').count(), 1)
  await page.getByLabel('Your question').fill('What changed this week?')
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  await page.getByRole('alert').filter({ hasText: 'live questions need the network; try a rehearsed question' }).waitFor()
  console.log('PASS Emerging and real POST /ask 503 message')
  assert.deepEqual(errors, [])
  console.log('PASS browser console: no uncaught page errors; no external requests allowed')
  await context.close()
} finally {
  await browser.close()
}
