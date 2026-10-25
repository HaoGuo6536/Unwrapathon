// Verify the actual preview form and API validation without starting a paid build.
import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'

const base = process.env.UI_BASE_URL || 'http://127.0.0.1:5184'
const browser = await chromium.launch({ channel: 'msedge', headless: true })
try {
  const page = await browser.newPage()
  await page.route('**/api/search?**', route => route.fulfill({ json: [
    { source: 'steam', app_id: '381210', title: 'Dead by Daylight', exists: true, protected: false },
  ] }))
  await page.goto(`${base}/#/build`)
  await page.getByLabel('Search by name').fill('381210')
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await page.getByText('Dead by Daylight', { exact: true }).first().waitFor()
  await page.getByLabel('Days', { exact: true }).fill('730')
  await page.getByLabel('Review limit', { exact: true }).fill('100000')
  assert.equal(await page.getByLabel('Days', { exact: true }).getAttribute('max'), null)
  assert.equal(await page.getByLabel('Review limit', { exact: true }).getAttribute('max'), null)
  const response = page.waitForResponse(r => r.url().endsWith('/api/builds') && r.request().method() === 'POST')
  await page.getByRole('button', { name: 'Build', exact: true }).click()
  const result = await response
  // Existing dataset + rebuild:false must stop before any job is created.
  assert.equal(result.status(), 409)
  const payload = result.request().postDataJSON()
  assert.equal(payload.days, 730)
  assert.equal(payload.max_items, 100000)
  assert.equal(payload.chunk_days, 0)
  assert.equal(payload.rebuild, false)
  assert.equal((await result.json()).exists, true)
  console.log('Preview form → API: 730 days / 100000 reviews accepted; existing dataset preserved.')
} finally {
  await browser.close()
}
