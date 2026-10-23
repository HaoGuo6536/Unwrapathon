// Local-only fixture/proxy/browser checks. Starts and stops only two owned server PIDs.
// From web/: node tests/smoke.mjs (requires npm install, npm run build, installed Edge).
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { createWriteStream } from 'node:fs'
import { mkdir, readFile } from 'node:fs/promises'
import net from 'node:net'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

const web = fileURLToPath(new URL('../', import.meta.url))
const root = path.dirname(web)
const out = process.env.VERIFICATION_DIR || path.join(web, 'dist', 'verification')
await mkdir(out, { recursive: true })
function available(port) {
  return new Promise((resolve) => {
    const server = net.createServer()
    server.on('error', () => resolve(false))
    server.listen(port, '127.0.0.1', () => { const chosen = server.address().port; server.close(() => resolve(chosen)) })
  })
}
const apiPort = await available(8000) || await available(0)
const uiPort = await available(5173) || await available(0)
console.log(`Ports: API ${apiPort}, Vite ${uiPort}`)
const temp = path.join(web, 'node_modules', '.cache', 'smoke-temp')
await mkdir(temp, { recursive: true })
const env = { ...process.env, PYTHONDONTWRITEBYTECODE: '1', PYTHONPATH: '',
  HF_HUB_OFFLINE: '1',
  TRANSFORMERS_OFFLINE: '1',
  API_TARGET: `http://127.0.0.1:${apiPort}`, UI_BASE_URL: `http://127.0.0.1:${uiPort}`,
  TMP: temp, TEMP: temp, TMPDIR: temp }
const children = []
const streams = []
function start(command, args, cwd, logName) {
  const log = createWriteStream(path.join(out, `${logName}.log`))
  streams.push(log)
  const child = spawn(command, args, { cwd, env, stdio: ['ignore', 'pipe', 'pipe'] })
  child.stdout.pipe(log)
  child.stderr.pipe(log)
  child.on('error', (error) => log.write(String(error)))
  children.push(child)
  console.log(`Started ${logName} PID ${child.pid}`)
  return child
}
async function ready(port, child) {
  for (let i = 0; i < 300; i++) {
    if (child.exitCode !== null) throw new Error(`Server PID ${child.pid} exited; see ${out}`)
    try { await fetch(`http://127.0.0.1:${port}/`); return } catch { await delay(100) }
  }
  throw new Error(`Server PID ${child.pid} did not become ready`)
}
async function run(command, args) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { cwd: web, env, stdio: ['ignore', 'pipe', 'pipe'] })
    let stdout = '', stderr = ''
    child.stdout.on('data', (chunk) => { stdout += chunk })
    child.stderr.on('data', (chunk) => { stderr += chunk })
    child.on('error', reject)
    child.on('close', (code) => code === 0 ? resolve(stdout) : reject(new Error(`${command} exited ${code}\n${stdout}\n${stderr}`)))
  })
}
try {
  // Construct the fixture API directly: no dotenv loading, model loads or data/ access.
  const api = start(path.join(root, '.venv', 'Scripts', 'python.exe'), ['-c',
    'from pathlib import Path; import sys, uvicorn; from unwrapathon.report.api import create_app; uvicorn.run(create_app(Path("tests/fixtures/run_fixture.json")), host="127.0.0.1", port=int(sys.argv[1]))',
    String(apiPort)], root, 'api')
  await ready(apiPort, api)
  const vite = start(process.execPath, ['node_modules/vite/bin/vite.js', '--port', String(uiPort)], web, 'vite')
  await ready(uiPort, vite)
  const fixture = JSON.parse(await readFile(path.join(root, 'tests', 'fixtures', 'run_fixture.json'), 'utf8'))
  const id = fixture.themes[0].theme_id
  for (const [name, route, expected] of [['themes', '/themes', 200], ['theme-detail', `/themes/${id}`, 200], ['emerging', '/emerging', 200], ['topics', '/topics', 200], ['topic-detail', `/topics/${fixture.topics[1].topic_id}`, 200], ['ask', '/ask', 503]]) {
    const file = path.join(out, `${name}.json`)
    const args = ['--silent', '--show-error', '--max-time', '10', '--output', file, '--write-out', '%{http_code}']
    if (name === 'ask') args.push('-X', 'POST', '-H', 'Content-Type: application/json', '--data', JSON.stringify({ question: 'What changed this week?' }))
    args.push(`http://127.0.0.1:${uiPort}/api${route}`)
    const status = Number(await run('curl.exe', args))
    const body = JSON.parse(await readFile(file, 'utf8'))
    assert.equal(status, expected, JSON.stringify(body))
    if (['themes', 'emerging', 'topics'].includes(name)) assert.equal(body.meta.dataset, fixture.dataset)
    if (name === 'topics') {
      // /topics ranks by each topic's own state.rank_score (PLAN-012 change 6), ties by id.
      const score = (topic) => topic.state?.rank_score ?? 0
      const ranked = [...fixture.topics].sort((a, b) => score(b) - score(a) || (a.topic_id < b.topic_id ? -1 : 1))
      assert.deepEqual(body.topics.map((topic) => topic.topic_id), ranked.map((topic) => topic.topic_id))
      for (const topic of body.topics) assert.deepEqual(topic, fixture.topics.find((value) => value.topic_id === topic.topic_id))
    }
    if (name === 'topic-detail') assert.deepEqual(body, fixture.topics[1])
    const summary = body.topics ? `topics=${body.topics.map((topic) => topic.topic_id).join(',')}` : body.topic_id ? `topic_id=${body.topic_id}; members=${body.theme_ids.join(',')}` : body.themes ? `themes=${body.themes.map((theme) => theme.theme_id).join(',')}` : body.theme_id ? `theme_id=${body.theme_id}; children=${body.children.map((theme) => theme.theme_id).join(',')}` : JSON.stringify(body)
    console.log(`curl ${name === 'ask' ? 'POST' : 'GET'} /api${route}: HTTP ${status}; ${summary}`)
  }
  try { console.log(await run(process.execPath, process.env.npm_execpath ? [process.env.npm_execpath, 'run', 'test:browser'] : ['tests/browser-smoke.mjs'])) }
  catch (error) { console.error(String(error)); throw error }
  console.log(`Evidence: ${out}`)
} finally {
  for (const child of children.reverse()) {
    if (child.exitCode === null) {
      const stopped = new Promise((resolve) => child.once('exit', resolve))
      child.kill() // Exact Popen-equivalent owned PID; never kill by name or a broad tree.
      await stopped
    }
    console.log(`Stopped owned PID ${child.pid}`)
  }
  for (const stream of streams) stream.end()
  // Windows may retain TIME_WAIT sockets after the listener exits; test connectivity, not rebinding.
  for (const port of [apiPort, uiPort]) {
    let listening = true
    for (let i = 0; i < 50 && listening; i++) {
      listening = await new Promise((resolve) => {
        const socket = net.connect(port, '127.0.0.1')
        socket.once('connect', () => { socket.destroy(); resolve(true) })
        socket.once('error', () => resolve(false))
      })
      if (listening) await delay(100)
    }
    assert.equal(listening, false, `port ${port} still has a listener`)
  }
  console.log('PASS cleanup: both server PIDs stopped and ports released')
}
