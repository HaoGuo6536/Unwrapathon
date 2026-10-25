// H6: real committed hub + fake subprocess builds only. No response interception.
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { createWriteStream } from 'node:fs'
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import net from 'node:net'
import path from 'node:path'
import { tmpdir } from 'node:os'
import { fileURLToPath } from 'node:url'
import { setTimeout as delay } from 'node:timers/promises'
import { chromium } from 'playwright-core'

const web = fileURLToPath(new URL('../', import.meta.url))
const root = path.dirname(web)
const out = process.env.VERIFICATION_DIR || path.join(web, 'dist/verification/hub')
await mkdir(out, { recursive: true })
function free(port) {
  return new Promise((resolve) => {
    const server = net.createServer()
    server.on('error', () => resolve(false))
    server.listen(port, '127.0.0.1', () => { const chosen = server.address().port; server.close(() => resolve(chosen)) })
  })
}
assert.ok(await free(5173), '5173 is occupied; refusing to stop another process or change the hub Origin list')
const scratch = await mkdtemp(path.join(process.env.TMPDIR || tmpdir(), 'unwrap-hub-smoke-'))
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'msedge', headless: true })
const screenshots = []
const checks = []
let screenshotCount = 0
async function capture(page, name) {
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, `${name}: horizontal overflow`)
  const filename = path.join(out, `${name}.png`)
  await page.screenshot({ path: filename, fullPage: true })
  screenshots.push(filename); screenshotCount++
}
async function stop(child) {
  if (child.exitCode !== null) return
  // Every member of these trees was created by this runner (including fake builds).
  const exited = new Promise((resolve) => child.once('exit', resolve))
  if (process.platform === 'win32') {
    await new Promise((resolve, reject) => {
      const killer = spawn('taskkill', ['/T', '/F', '/PID', String(child.pid)], { stdio: 'ignore' })
      killer.on('error', reject); killer.on('exit', resolve)
    })
  } else child.kill('SIGTERM')
  await exited
  console.log(`Stopped owned PID ${child.pid}`)
}
async function listening(port) {
  return new Promise((resolve) => {
    const socket = net.connect(port, '127.0.0.1')
    socket.once('connect', () => { socket.destroy(); resolve(true) })
    socket.once('error', () => resolve(false))
  })
}
async function ready(url, child) {
  for (let i = 0; i < 300; i++) {
    if (child.exitCode !== null) throw new Error(`Owned server ${child.pid} exited; see ${out}`)
    try { const response = await fetch(url); if (response.ok) return } catch { /* Wait only for our process. */ }
    await delay(100)
  }
  throw new Error(`Server not ready: ${url}`)
}
try {
  for (const mode of ['success', 'fail']) {
    assert.ok(await free(5173), '5173 became occupied; cannot run hub smoke')
    const apiPort = await free(0)
    const env = { ...process.env, PYTHONPATH: '', HF_HUB_OFFLINE: '1', TRANSFORMERS_OFFLINE: '1', PYTHON_DOTENV_DISABLED: '1',
      API_TARGET: `http://127.0.0.1:${apiPort}`, TMP: scratch, TEMP: scratch, TMPDIR: scratch }
    const children = [], logs = []
    function start(command, args, cwd, name) {
      const log = createWriteStream(path.join(out, `${mode}-${name}.log`)); logs.push(log)
      const child = spawn(command, args, { cwd, env, stdio: ['ignore', 'pipe', 'pipe'] })
      children.push(child); child.stdout.pipe(log); child.stderr.pipe(log)
      child.on('error', (error) => log.write(String(error)))
      console.log(`Started ${mode} ${name} PID ${child.pid}; API ${apiPort}; UI 5173`)
      return child
    }
    try {
      const api = start(path.join(root, '.venv/Scripts/python.exe'), ['tests/fixtures/hub_fixture_server.py', '--port', String(apiPort), '--mode', mode], root, 'api')
      await ready(`${env.API_TARGET}/hub`, api)
      const vite = start(process.execPath, ['node_modules/vite/bin/vite.js', '--port', '5173'], web, 'vite')
      const base = 'http://127.0.0.1:5173'
      await ready(base, vite)
      for (const width of [1440, 375]) {
        const context = await browser.newContext({ viewport: { width, height: width === 375 ? 812 : 900 }, reducedMotion: 'reduce' })
        await context.route('**/*', (route) => new URL(route.request().url()).origin === base ? route.continue() : route.abort())
        const page = await context.newPage()
        const errors = []
        page.on('pageerror', (error) => errors.push(error.message))
        const tag = `${mode}-${width}`
        await page.goto(`${base}/?dataset=steam_10#/topics`)
        const picker = page.getByRole('combobox', { name: 'Dataset' })
        await picker.waitFor()
        await page.getByText('2 member themes · open cards', { exact: true }).waitFor()
        await page.keyboard.press('Tab')
        await picker.focus()
        assert.notEqual(await picker.evaluate((element) => getComputedStyle(element).outlineStyle), 'none')
        await capture(page, `${tag}-picker`)
        await picker.selectOption('gplay_com_fixture_app')
        await page.waitForURL((url) => url.searchParams.get('dataset') === 'gplay_com_fixture_app')
        await page.getByText('2 member themes · open cards', { exact: true }).waitFor()
        assert.equal(await picker.inputValue(), 'gplay_com_fixture_app')
        await capture(page, `${tag}-switched`)
        await page.getByRole('link', { name: 'Add a game or app' }).click()
        await page.getByRole('heading', { name: 'Research a game or app' }).waitFor()
        // Offline hubs keep the one search field: it still reads links and IDs.
        assert.equal(await page.getByLabel('Search by name').isDisabled(), false)
        const steam = page.getByRole('tab', { name: 'Steam', exact: true })
        await steam.focus()
        await page.keyboard.press('ArrowRight')
        assert.equal(await page.getByRole('tab', { name: 'Google Play' }).getAttribute('aria-selected'), 'true')
        await page.keyboard.press('Home')
        assert.equal(await steam.getAttribute('aria-selected'), 'true')
        assert.equal(await steam.evaluate((element) => getComputedStyle(element).transitionDuration), '0s')
        assert.notEqual(await steam.evaluate((element) => getComputedStyle(element).outlineStyle), 'none')
        await capture(page, `${tag}-build-page`)
        const appId = String(width === 375 ? 902 : 901)
        await page.getByLabel('Search by name').fill(appId)
        await page.getByRole('button', { name: 'Search', exact: true }).click()
        await page.locator('.search-result strong', { hasText: appId }).waitFor()
        await capture(page, `${tag}-parsed`)
        const accepted = page.waitForResponse((response) => response.url().endsWith('/api/builds') && response.request().method() === 'POST')
        await page.getByRole('button', { name: 'Build', exact: true }).click()
        const response = await accepted
        assert.equal(response.status(), 202)
        const job = await response.json()
        // A pasted ID has no store title; the hub names the dataset after its slug.
        assert.equal(job.request.title, null)
        assert.equal(job.request.offline, true)
        await writeFile(path.join(out, `${tag}-accepted.json`), JSON.stringify(job, null, 2))
        await page.getByRole('heading', { name: `steam_${appId}`, exact: true }).waitFor()
        await capture(page, `${tag}-progress`)
        // Navigation must not cancel a build; returning rediscovers it through GET /builds.
        await page.getByRole('link', { name: 'Topics', exact: true }).click()
        await page.getByRole('link', { name: 'Add a game or app' }).click()
        await page.getByText(mode === 'success' ? 'Build complete' : 'Build failed', { exact: true }).waitFor()
        const finalResponse = await page.request.get(`${base}/api/builds/${job.job_id}`)
        const finalJob = await finalResponse.json()
        assert.equal(finalJob.state, mode === 'success' ? 'succeeded' : 'failed')
        assert.equal(finalJob.gemini_answers, 0)
        await writeFile(path.join(out, `${tag}-terminal.json`), JSON.stringify(finalJob, null, 2))
        await capture(page, `${tag}-terminal`)
        if (mode === 'success') {
          await page.getByRole('button', { name: `Open steam_${appId}`, exact: true }).click()
          await page.waitForURL((url) => url.searchParams.get('dataset') === `steam_${appId}`)
          await page.getByText('2 member themes · open cards', { exact: true }).waitFor()
          assert.equal(await picker.inputValue(), `steam_${appId}`)
          assert.equal(await page.getByText('unwrapped unavailable: showing Topics', { exact: true }).count(), 1)
          await capture(page, `${tag}-opened`)
        } else {
          await page.getByText('FAILED pipeline: fixture failure', { exact: true }).waitFor()
          await page.getByText('small pulls can give no themes because of the cluster floor', { exact: true }).waitFor()
          assert.equal(await page.getByRole('button', { name: 'Resume', exact: true }).count(), 1)
          await capture(page, `${tag}-hint`)
        }
        assert.deepEqual(errors, [])
        checks.push(`${tag}: switch, paste, fake ${mode}, return-to-job, ${mode === 'success' ? 'open' : 'hint'}, no overflow, no uncaught errors`)
        console.log(`PASS ${checks.at(-1)}`)
        await context.close()
      }
    } finally {
      for (const child of children.reverse()) await stop(child)
      for (const log of logs) log.end()
      for (const port of [apiPort, 5173]) {
        for (let i = 0; i < 50 && await listening(port); i++) await delay(100)
        assert.equal(await listening(port), false, `${port}: owned server did not stop`)
      }
      console.log(`PASS ${mode} cleanup: owned trees stopped and both ports closed`)
    }
  }
} finally {
  await browser.close()
  await rm(scratch, { recursive: true, force: true })
  await writeFile(path.join(out, 'hub-summary.json'), JSON.stringify({ checks, screenshotCount, screenshots }, null, 2))
}
console.log(`PASS hub smoke: ${checks.length} viewport/scenario checks; ${screenshotCount} screenshots; ${out}`)
