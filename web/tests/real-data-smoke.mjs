// Read-only integration: only scripts/serve.py --offline --no-ask-model and local Vite.
// Run from web/ with VERIFICATION_DIR and PROTOCOL_PATH set. No provider or pipeline.
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { createWriteStream } from 'node:fs'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import net from 'node:net'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { setTimeout as delay } from 'node:timers/promises'
import { chromium } from 'playwright-core'

const web = fileURLToPath(new URL('../', import.meta.url)), root = path.dirname(web)
const out = process.env.VERIFICATION_DIR
assert.ok(out && process.env.PROTOCOL_PATH, 'Set VERIFICATION_DIR and PROTOCOL_PATH')
await mkdir(out, { recursive: true })
const protocol = JSON.parse(await readFile(process.env.PROTOCOL_PATH, 'utf8'))
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'msedge', headless: true })
const results = []
function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer(); server.on('error', reject)
    server.listen(0, '127.0.0.1', () => { const port = server.address().port; server.close(() => resolve(port)) })
  })
}
async function pins(dataset) {
  const hashes = {}
  for (const name of ['run.json', 'unwrapped.json', 'fragments.json', 'review_meta.json', 'ransom_cache.json', 'ransom_rehearsals.jsonl']) {
    const bytes = await readFile(path.join(root, 'data', 'processed', dataset, name))
    hashes[name] = createHash('sha256').update(bytes).digest('hex')
  }
  return hashes
}
async function ready(port, child) {
  for (let i = 0; i < 600; i++) {
    if (child.exitCode !== null) throw new Error(`Server exited ${child.exitCode}`)
    try { await fetch(`http://127.0.0.1:${port}/`); return } catch { await delay(100) }
  }
  throw new Error(`Port ${port} did not become ready`)
}
async function listening(port) {
  return new Promise((resolve) => {
    const socket = net.connect(port, '127.0.0.1')
    socket.once('connect', () => { socket.destroy(); resolve(true) }); socket.once('error', () => resolve(false))
  })
}
try {
  for (const dataset of ['spotify_90d', 'steam_1145360']) {
    const before = await pins(dataset), children = [], streams = [], ports = []
    let context
    const start = (command, args, cwd, label, env) => {
      const stream = createWriteStream(path.join(out, `${dataset}-${label}.log`)); streams.push(stream)
      const child = spawn(command, args, { cwd, env, stdio: ['ignore', 'pipe', 'pipe'] })
      children.push(child); child.stdout.pipe(stream); child.stderr.pipe(stream)
      child.on('error', (error) => stream.write(String(error)))
      console.log(`Started owned ${label} PID ${child.pid}`); return child
    }
    try {
      const apiPort = await freePort(), uiPort = await freePort(); ports.push(apiPort, uiPort)
      const env = { ...process.env, PYTHONPATH: '', HF_HUB_OFFLINE: '1', TRANSFORMERS_OFFLINE: '1', PYTHONDONTWRITEBYTECODE: '1', API_TARGET: `http://127.0.0.1:${apiPort}` }
      const api = start(path.join(root, '.venv/Scripts/python.exe'), ['scripts/serve.py', '--dataset', dataset, '--offline', '--no-ask-model', '--port', String(apiPort)], root, 'api', env)
      await ready(apiPort, api)
      const vite = start(process.execPath, ['node_modules/vite/bin/vite.js', '--port', String(uiPort)], web, 'vite', env)
      await ready(uiPort, vite)
      const base = `http://127.0.0.1:${uiPort}`, errors = [], external = []
      context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce', hasTouch: true })
      await context.route('**/*', (route) => {
        const url = new URL(route.request().url())
        if (url.origin !== base) { external.push(url.origin); return route.abort() }
        return route.continue()
      })
      const page = await context.newPage(); page.on('pageerror', (error) => errors.push(error.message))
      await page.goto(base)
      await page.locator('[data-card-id="C1"]').waitFor()
      assert.equal(await page.locator('.dataset strong').textContent(), dataset)
      const recapResponse = await page.request.get(`${base}/api/unwrapped`)
      assert.equal(recapResponse.status(), 200)
      const recap = await recapResponse.json()
      await writeFile(path.join(out, `${dataset}-unwrapped-response.json`), JSON.stringify(recap, null, 2))
      const c8 = recap.cards.find((card) => card.card_id === 'C8')
      assert.equal(c8.note.verification.verdict, 'VERIFIED')
      // Asking lives only on the deck's last page.
      const askPage = page.getByRole('button', { name: 'Ask the reviews', exact: true })
      await askPage.click()
      await page.getByRole('radio', { name: 'Ransom note', exact: true }).check()
      async function ask(question, lucky = false) {
        if (await askPage.getAttribute('aria-current') !== 'step') await askPage.click()
        await page.getByLabel('Your question').fill(question)
        const response = page.waitForResponse((response) => response.url() === `${base}/api/ransom` && response.request().method() === 'POST')
        await page.getByRole('button', { name: lucky ? 'Lucky dip' : 'Ask', exact: true }).click()
        const resolved = await response; assert.equal(resolved.status(), 200)
        const answer = await resolved.json(); assert.equal(answer.source, lucky ? 'lucky_dip' : 'cache'); return answer
      }
      const offTopic = protocol.datasets[dataset].questions.find((question) => question.id === 'O01').question
      let answer, empty, luckyAnswer
      const shots = []
      for (const viewport of [{ width: 1440, height: 900 }, { width: 375, height: 812 }]) {
        await page.setViewportSize(viewport)
        for (const colorScheme of ['light', 'dark']) {
          await page.emulateMedia({ colorScheme })
          async function shot(name, locator) {
            await locator.scrollIntoViewIfNeeded()
            assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, `${dataset} ${viewport.width} ${colorScheme} ${name} overflow`)
            const filename = `${dataset}-${viewport.width}-${colorScheme}-${name}.png`
            await page.screenshot({ path: path.join(out, filename), fullPage: false })
            shots.push({ filename, ...viewport })
          }
          for (const position of [0, 3, 7]) {
            await page.getByRole('button', { name: new RegExp(`^Card ${position + 1}:`) }).click()
            const card = recap.cards[position], article = page.locator('.deck-slide').nth(position).locator('.unwrapped-card')
            if (card.withheld) {
              const text = await article.textContent()
              if (card.topic_label) assert.ok(!text.includes(card.topic_label))
              if (card.topic_id) assert.ok(!text.includes(card.topic_id))
              assert.equal(await article.locator('.deck-number, .quote, .ransom-tile, .related-link').count(), 0)
            }
            if (position === 3 && !card.withheld) {
              assert.equal(await article.locator('h2').textContent(), 'Sep 29')
              assert.deepEqual(await article.locator('.jar-value, .jar-name').allTextContents(), ['34%', 'Usual', '70%', 'Sep 29'])
            }
            // A verified note carries no stamp (2026-10-24).
            if (position === 7) assert.equal(await article.locator('.verdict').count(), 0)
            // Full-screen deck: the page itself never scrolls up and down.
            assert.equal(await page.evaluate(() => document.documentElement.scrollHeight <= innerHeight), true)
            await shot(`C${position + 1}`, article.locator('h2'))
          }
          answer = await ask('What do your users want to tell you?')
          const tile = page.locator('.ask-answer .ransom-tile').first()
          await tile.waitFor()
          await page.mouse.move(0, 0); await page.getByLabel('Your question').focus()
          assert.equal(await tile.locator('.fragment-provenance').isVisible(), false)
          await page.keyboard.press('Tab'); await tile.focus()
          assert.equal(await tile.locator('.fragment-provenance').isVisible(), true)
          const provenance = await tile.locator('.fragment-provenance').textContent()
          assert.ok(provenance.includes(new URL(answer.fragments[0].source_uri).hostname))
          assert.ok(!provenance.includes(answer.fragments[0].record_id))
          assert.ok(!provenance.includes(answer.fragments[0].theme_id))
          assert.ok(!provenance.includes('https://'))
          await shot('rehearsed-focus', tile.locator('.fragment-provenance'))
          assert.equal(await tile.locator('.fragment-provenance').evaluate((el) => {
            const bounds = el.getBoundingClientRect()
            return bounds.top >= 0 && bounds.bottom <= innerHeight
          }), true, 'Focused metadata must be inside the captured viewport')
          await page.keyboard.press('Enter')
          await page.getByRole('heading', { name: 'Original review' }).waitFor()
          await page.locator('.raw-text').waitFor()
          assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'Full original record must wrap on phones')
          assert.equal(await page.getByRole('link', { name: '← Back', exact: true }).getAttribute('href'), '#/unwrapped')
          await page.getByRole('link', { name: '← Back', exact: true }).click()
          assert.equal(await askPage.getAttribute('aria-current'), 'step')
          empty = await ask(offTopic)
          assert.equal(empty.error, 'NO_FRAGMENTS')
          await page.locator('.ask-answer .ransom-fallback').waitFor()
          assert.equal(await page.locator('.ask-answer .verdict, .ask-answer .verification-note, .ask-answer .note-disclaimer, .ask-answer .is-muted, .ask-answer .ransom-tile, .ask-answer .answer-meta').count(), 0)
          assert.equal(await page.locator('.ask-answer .related-link').count(), empty.topic_ids.length)
          await shot('NO_FRAGMENTS', page.locator('.ask-answer'))
          luckyAnswer = await ask('What do your users want to tell you?', true)
          await page.locator('.ask-answer .ransom-tile').first().waitFor()
          assert.ok(luckyAnswer.fragments.length > 0)
          await shot('lucky-dip', page.locator('.ask-answer .note-question'))
        }
      }
      empty = await ask(offTopic)
      await page.locator('.ask-answer .related-link').first().click()
      await page.getByRole('heading', { name: 'Topic evidence' }).waitFor()
      await page.locator('.topic-card').waitFor()
      // Topics has no question box; the deck keeps its Ask page and answer while away.
      await page.getByRole('link', { name: 'Topics', exact: true }).click()
      await page.getByRole('heading', { name: 'Topics', exact: true }).waitFor()
      assert.equal(await page.getByLabel('Your question').count(), 0)
      await page.getByRole('link', { name: 'Unwrapped', exact: true }).click()
      await ask('What do your users want to tell you?')
      await page.locator('.ask-answer .ransom-tile').first().click()
      await page.getByRole('heading', { name: 'Original review' }).waitFor()
      assert.equal(await page.getByRole('link', { name: '← Back', exact: true }).getAttribute('href'), '#/unwrapped')
      await page.getByRole('link', { name: '← Back', exact: true }).click()
      assert.equal(await page.locator('.ask-answer .ransom-tile').count(), answer.fragments.length)
      await page.getByRole('button', { name: /^Card 8:/ }).click()
      const note = page.locator('[data-card-id="C8"] .ransom-tile').first()
      await note.click()
      await page.getByRole('heading', { name: 'Original review' }).waitFor()
      await page.getByRole('link', { name: '← Back', exact: true }).click()
      await note.waitFor()
      assert.equal(await page.getByRole('button', { name: /^Card 8:/ }).getAttribute('aria-current'), 'step')
      assert.deepEqual(errors, []); assert.deepEqual(external, [])
      const after = await pins(dataset); assert.deepEqual(after, before)
      results.push({ dataset, apiPort, uiPort, cards: recap.cards.length, c8_fragments: c8.note.fragments.length, ransom_fragments: answer.fragments.length, lucky_fragments: luckyAnswer.fragments.length, off_topic_question: offTopic, no_fragments: empty.error, shots, errors, external, before, after })
      console.log(`PASS ${dataset}: ${shots.length} exact-viewport screenshots, C1/C4/C8, focused rehearsal, NO_FRAGMENTS, real offline lucky dip, return route, unchanged artifact hashes, zero outside hosts`)
    } finally {
      await context?.close()
      for (const child of children.reverse()) {
        if (child.exitCode === null) { const ended = new Promise((resolve) => child.once('exit', resolve)); child.kill(); await ended }
        console.log(`Stopped owned PID ${child.pid}`)
      }
      for (const stream of streams) stream.end()
      for (const port of ports) {
        for (let i = 0; i < 50 && await listening(port); i++) await delay(100)
        assert.equal(await listening(port), false, `Port ${port} still listening`)
      }
      console.log(`PASS ${dataset}: owned server cleanup and closed ports`)
    }
  }
} finally {
  await browser.close()
  await writeFile(path.join(out, 'real-data-results.json'), JSON.stringify(results, null, 2))
}
