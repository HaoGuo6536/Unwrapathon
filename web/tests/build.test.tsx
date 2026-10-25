import { afterAll, afterEach, beforeAll, beforeEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { Build } from '../src/pages/Build'
import { BuildProgress } from '../src/components/BuildProgress'
import * as hub from '../src/api/hub'
import { configureDataset } from '../src/api/client'
import type { BuildJob, BuildRequest } from '../src/api/types'
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const info = { builds_enabled: true, search_enabled: true, offline: false, call_cap: 321, default_dataset: 'steam_10' }
const today = new Date().toISOString().slice(0, 10)
const daysBefore = (days: number) => new Date(Date.now() - days * 86400000).toISOString().slice(0, 10)
const body: BuildRequest = { source: 'steam', app_id: '30', title: 'Thirty', days: 30, max_items: 10000, language: 'english', lang: 'en', country: 'us', rebuild: false, offline: false, rehearse_c8: true, chunk_days: 0, end_date: today }
const makeJob = (patch: Partial<BuildJob> = {}): BuildJob => ({ job_id: 'job1', slug: 'steam_30', request: body, state: 'running', stage: 'embed', stages_done: ['pull', 'ingest'], started_at: 1, elapsed_s: 5, gemini_answers: 7, call_cap: 321, raw: { cached_today: false, records: 12 }, summary: { records: 12, themes: 3, topics: 2, verdicts: { VERIFIED: 1, PARTIAL: 1, REJECTED: 1 } }, error: null, hint: null, log_tail: Array.from({ length: 30 }, (_, i) => `line ${i}`), ...patch })
const fetchMock = vi.fn<typeof fetch>()
let postStatus: number
let postBody: unknown
let current: BuildJob
let results: unknown[]
// jsdom has no modal-dialog methods; browser checks exercise native focus and Escape behavior.
const dialogMethods = ['showModal', 'close'] as const
const originalDialogMethods = dialogMethods.map((name) => Object.getOwnPropertyDescriptor(HTMLDialogElement.prototype, name))
beforeAll(() => {
  Object.defineProperties(HTMLDialogElement.prototype, {
    showModal: { configurable: true, value(this: HTMLDialogElement) { this.setAttribute('open', '') } },
    close: { configurable: true, value(this: HTMLDialogElement) { this.removeAttribute('open') } },
  })
})
afterAll(() => dialogMethods.forEach((name, index) => {
  const original = originalDialogMethods[index]
  if (original) Object.defineProperty(HTMLDialogElement.prototype, name, original)
  else Reflect.deleteProperty(HTMLDialogElement.prototype, name)
}))
beforeEach(() => {
  configureDataset(null); postStatus = 202; current = makeJob(); postBody = current
  results = [{ source: 'steam', app_id: '30', title: 'Thirty', exists: false, protected: false }]
  vi.stubGlobal('fetch', fetchMock)
  fetchMock.mockImplementation(async (url, init) => {
    if (String(url).startsWith('/api/search?')) return json(results)
    if (url === '/api/builds' && init?.method === 'POST') return json(postBody, postStatus)
    if (url === '/api/builds') return json([])
    if (init?.method === 'DELETE') { current = makeJob({ state: 'cancelled', hint: 'build cancelled; answers so far are cached' }); return json(current) }
    return json(current)
  })
})
afterEach(() => { cleanup(); configureDataset(null); vi.restoreAllMocks(); vi.unstubAllGlobals(); vi.useRealTimers(); fetchMock.mockReset() })
// The one store field (labelled "Search by name", or "Store link or ID" on an offline hub).
async function choose() {
  fireEvent.change(document.getElementById('store-search')!, { target: { value: '30' } })
  fireEvent.click(screen.getByRole('button', { name: 'Search' }))
  await screen.findByText('Thirty', { selector: 'strong' })
}
// The calendar lives under Advanced options and replaces the Days field while they are open.
async function openAdvanced() {
  fireEvent.click(document.querySelector('details.build-advanced > summary')!)
  return screen.findByRole('button', { name: 'Date range' })
}
it('search only on submit, then build JSON includes chosen title, bounds and defaults', async () => {
  render(<Build info={info} />)
  expect(screen.queryByLabelText('Store link or ID')).toBeNull()
  expect(screen.getByText('Links/IDs are also accepted')).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Search by name'), { target: { value: 'Thirty' } })
  expect(fetchMock.mock.calls.some(([url]) => String(url).includes('/search'))).toBe(false)
  fireEvent.submit(screen.getByLabelText('Search by name').closest('form')!)
  await screen.findByText('Thirty', { selector: 'strong' })
  // The window is a Days field, the last 30 days by default; the calendar waits under Advanced options.
  expect(screen.getByLabelText('Days')).toHaveProperty('value', '30')
  expect(screen.queryByRole('button', { name: 'Date range' })).toBeNull()
  expect(screen.getByLabelText('Review limit').getAttribute('type')).toBe('number')
  expect(screen.getByLabelText('Review limit').getAttribute('min')).toBe('1')
  expect(screen.getByLabelText('Review limit').getAttribute('max')).toBeNull()
  // Secondary text is gone: no answer estimate, no offline explainer.
  expect(screen.queryByText(/model answers/)).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Build' }))
  await screen.findByText('Embedding text…')
  const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')!
  expect(post[0]).toBe('/api/builds'); expect(JSON.parse(String(post[1]?.body))).toEqual(body)
  expect(post[1]?.headers).toEqual({ 'Content-Type': 'application/json' })
  current = makeJob({ state: 'succeeded' })
  // A remount represents returning to the latest job; the timer itself is covered below.
  cleanup(); render(<BuildProgress initial={current} label="Steam: Thirty" onResume={vi.fn()} busy={false} />)
  const open = vi.spyOn(hub, 'openDataset').mockImplementation(() => {})
  fireEvent.click(await screen.findByRole('button', { name: 'Open Steam: Thirty' }))
  expect(open).toHaveBeenCalledWith('steam_30')
  expect(screen.queryByText(/VERIFIED/)).toBeNull()
})
it('Google Play results show developer, an Open button when built, and protected status', async () => {
  results = [{ source: 'gplay', app_id: 'com.example.app', title: 'Example', developer: 'Example Dev', exists: true, protected: true }]
  render(<Build info={info} />)
  fireEvent.click(screen.getByRole('tab', { name: 'Google Play' }))
  fireEvent.change(screen.getByLabelText('Language'), { target: { value: 'fr' } })
  fireEvent.change(screen.getByLabelText('Region'), { target: { value: 'ca' } })
  fireEvent.change(screen.getByLabelText('Search by name'), { target: { value: 'com.example.app' } })
  fireEvent.click(screen.getByRole('button', { name: 'Search' }))
  await screen.findByText('Example', { selector: 'strong' })
  expect(screen.getByText(/Example Dev/)).toBeTruthy()
  expect(screen.queryByText(/ID:/)).toBeNull()
  expect(screen.getByText('Protected')).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Open Example' })).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Build' })).toHaveProperty('disabled', true)
  expect(fetchMock.mock.calls.some(([url]) => String(url).includes('lang=fr&country=ca'))).toBe(true)
})
it('offline mode keeps the one search field for links and IDs, parsed through /search, and forces cached builds', async () => {
  render(<Build info={{ ...info, search_enabled: false, offline: true }} />)
  // No name search offline: the field asks for a link or ID and says why.
  expect(screen.getByLabelText('Store link or ID')).toHaveProperty('disabled', false)
  expect(screen.queryByLabelText('Search by name')).toBeNull()
  expect(screen.getByText('This hub is offline, so name search is off. Paste a store link or ID.')).toBeTruthy()
  await choose()
  fireEvent.click(screen.getByRole('button', { name: 'Build' }))
  await screen.findByText('Embedding text…')
  const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')!
  expect(JSON.parse(String(post[1]?.body)).offline).toBe(true)
  expect(fetchMock.mock.calls.some(([url]) => String(url).startsWith('/api/search?source=steam&q=30'))).toBe(true)
})
it('an offline name search shows the hub sentence without the HTTP status', async () => {
  fetchMock.mockImplementation(async (url) => String(url).startsWith('/api/search?')
    ? json({ detail: 'Offline hub disables name search; paste a store link or ID' }, 403) : json([]))
  render(<Build info={{ ...info, search_enabled: false, offline: true }} />)
  fireEvent.change(screen.getByLabelText('Store link or ID'), { target: { value: 'hollow knight' } })
  fireEvent.click(screen.getByRole('button', { name: 'Search' }))
  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toContain('Offline hub disables name search; paste a store link or ID')
  expect(alert.textContent).not.toContain('HTTP 403')
})
it.each([403, 422])('HTTP %s errors are plain text and do not create progress', async (status) => {
  postStatus = status; postBody = status === 403 ? { detail: 'Protected dataset; never rebuilt by this command' } : { detail: [{ msg: 'days must be at most 365' }] }
  render(<Build info={info} />); await choose()
  fireEvent.click(screen.getByRole('button', { name: 'Build' }))
  expect((await screen.findByRole('alert')).textContent).toContain(status === 403 ? 'Protected dataset' : 'days must be at most 365')
  expect(document.querySelector('.build-progress')).toBeNull()
})
it('rebuilding waits for confirmation and preserves the selected product and options', async () => {
  results = [{ source: 'steam', app_id: '30', title: 'Thirty', exists: true, protected: false }]
  const nativeConfirm = vi.spyOn(window, 'confirm')
  render(<Build info={info} />); await choose()
  fireEvent.click(await openAdvanced())
  fireEvent.click(screen.getByRole('button', { name: 'Last 90 days' }))
  fireEvent.change(screen.getByLabelText('Review limit'), { target: { value: '5000' } })
  fireEvent.click(screen.getByRole('button', { name: 'Rebuild' }))
  const dialog = screen.getByRole('dialog', { name: 'Rebuild this dataset?' })
  expect(within(dialog).getByText('Thirty')).toBeTruthy()
  expect(within(dialog).getByText(/additional model calls/)).toBeTruthy()
  expect(nativeConfirm).not.toHaveBeenCalled()
  expect(document.documentElement.style.overflow).toBe('hidden')
  expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
  fireEvent.click(within(dialog).getByRole('button', { name: 'Rebuild dataset' }))
  await screen.findByText('Embedding text…')
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(document.documentElement.style.overflow).toBe('')
  const posts = fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST')
  expect(posts).toHaveLength(1)
  expect(JSON.parse(String(posts[0][1]?.body))).toEqual({ ...body, days: 90, max_items: 5000, rebuild: true })
})
it.each(['Cancel', 'Escape', 'backdrop'])('%s dismisses the rebuild confirmation without starting a build', async (action) => {
  results = [{ source: 'steam', app_id: '30', title: 'Thirty', exists: true, protected: false }]
  render(<Build info={info} />); await choose()
  fireEvent.click(screen.getByRole('button', { name: 'Rebuild' }))
  const dialog = screen.getByRole('dialog', { name: 'Rebuild this dataset?' })
  if (action === 'Cancel') fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }))
  else if (action === 'Escape') fireEvent(dialog, new Event('cancel', { cancelable: true }))
  else fireEvent.click(dialog)
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
  expect(document.documentElement.style.overflow).toBe('')
})
it('409 exists offers Open and Rebuild; confirming Rebuild posts the same request with rebuild true', async () => {
  results = [{ source: 'steam', app_id: '30', title: 'Thirty', exists: true, protected: false }]
  postStatus = 409; postBody = { exists: true, slug: 'steam_30' }
  render(<Build info={info} />); await choose()
  fireEvent.click(screen.getByRole('button', { name: 'Build' }))
  await screen.findByText('Already built.')
  const actions = within(document.querySelector<HTMLElement>('.build-exists')!)
  expect(actions.getByRole('button', { name: 'Open Thirty' })).toBeTruthy()
  postStatus = 202; postBody = current
  fireEvent.click(actions.getByRole('button', { name: 'Rebuild' }))
  fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Rebuild dataset' }))
  await screen.findByText('Embedding text…')
  expect(JSON.parse(String(fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST').at(-1)![1]?.body))).toEqual({ ...body, rebuild: true })
})
it('409 for an unfinished earlier build offers Rebuild but no Open', async () => {
  postStatus = 409; postBody = { exists: true, slug: 'steam_30' }
  render(<Build info={info} />); await choose()
  fireEvent.click(screen.getByRole('button', { name: 'Build' }))
  await screen.findByText('An earlier build did not finish.')
  const actions = within(document.querySelector<HTMLElement>('.build-exists')!)
  expect(actions.queryByRole('button', { name: /^Open/ })).toBeNull()
  postStatus = 202; postBody = current
  fireEvent.click(actions.getByRole('button', { name: 'Rebuild' }))
  fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Rebuild dataset' }))
  await screen.findByText('Embedding text…')
  expect(JSON.parse(String(fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST').at(-1)![1]?.body))).toEqual({ ...body, rebuild: true })
})
it('a pasted ID titled with itself sends a null title, keeping any stored title', async () => {
  results = [{ source: 'steam', app_id: '30', title: '30', exists: false, protected: false }]
  render(<Build info={info} />)
  fireEvent.change(screen.getByLabelText('Search by name'), { target: { value: '30' } })
  fireEvent.click(screen.getByRole('button', { name: 'Search' }))
  await screen.findByText('30', { selector: 'strong' })
  fireEvent.click(screen.getByRole('button', { name: 'Build' }))
  await screen.findByText('Embedding text…')
  const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')!
  expect(JSON.parse(String(post[1]?.body))).toEqual({ ...body, title: null })
})
it('starting a build during a search clears the searching state', async () => {
  const capped = makeJob({ state: 'capped', hint: 'resume to continue; answers so far are cached' })
  const original = fetchMock.getMockImplementation()!
  fetchMock.mockImplementation(async (url, init) => {
    if (String(url).startsWith('/api/search?')) return new Promise<Response>((_, reject) => init?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError'))))
    if (url === '/api/builds' && init?.method !== 'POST') return json([capped])
    return original(url, init)
  })
  current = capped
  render(<Build info={info} />)
  await screen.findByText('resume to continue; answers so far are cached')
  fireEvent.change(screen.getByLabelText('Search by name'), { target: { value: '30' } })
  fireEvent.click(screen.getByRole('button', { name: 'Search' }))
  await screen.findByText('Searching…')
  current = makeJob({ job_id: 'job2' }); postBody = current
  fireEvent.click(screen.getByRole('button', { name: 'Resume' }))
  await screen.findByText('Embedding text…')
  expect(screen.queryByText('Searching…')).toBeNull()
  expect(screen.getByLabelText('Search by name')).toHaveProperty('disabled', false)
})
it('409 busy shows the running job from /builds', async () => {
  postStatus = 409; postBody = { detail: 'Another build is running' }
  render(<Build info={info} />); await choose()
  const original = fetchMock.getMockImplementation()!
  fetchMock.mockImplementation(async (url, init) => url === '/api/builds' && init?.method !== 'POST' ? json([current]) : original(url, init))
  fireEvent.click(screen.getByRole('button', { name: 'Build' }))
  await screen.findByText('Another build is running')
  expect(await screen.findByText('Embedding text…')).toBeTruthy()
})
it.each(['failed', 'quota_stopped', 'capped', 'cancelled', 'interrupted'] as const)('%s shows its exact plain hint and Resume preserves request', async (state) => {
  current = makeJob({ state, hint: `hint for ${state}`, error: state === 'failed' ? 'FAILED pipeline: fixture failure' : null })
  const resume = vi.fn()
  render(<BuildProgress initial={current} label="Steam: Thirty" onResume={resume} busy={false} />)
  expect(screen.getByText(`hint for ${state}`)).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Resume' }))
  expect(resume).toHaveBeenCalledWith({ ...body, rebuild: true })
  expect(document.querySelector('[aria-live="polite"]')).toBeTruthy()
  // Counts belong to a running build only.
  expect(screen.queryByText(/elapsed|Classification progress|Processing/)).toBeNull()
})
it('a finished build shows its date range and an open chevron without extension controls, counts, log or bar', () => {
  const done = makeJob({ state: 'succeeded', summary: { ...makeJob().summary, pulled_days: 30 } })
  const open = vi.spyOn(hub, 'openDataset').mockImplementation(() => {})
  render(<BuildProgress initial={done} label="Steam: Thirty" onResume={vi.fn()} busy={false} />)
  expect(screen.queryByRole('button', { name: 'Add 30 days' })).toBeNull()
  expect(screen.queryByText(/records|elapsed|Classification progress|Build complete|Log/)).toBeNull()
  expect(screen.queryByRole('progressbar')).toBeNull()
  expect(document.querySelector('.build-row-dates')?.textContent).toMatch(/ – /)
  fireEvent.click(screen.getByRole('button', { name: 'Open Steam: Thirty' }))
  expect(open).toHaveBeenCalledWith('steam_30')
})
it('a dataset row’s Rebuild fills the form with its product and dates, then rebuilds after confirmation', async () => {
  const datasets = [{ slug: 'steam_10', title: 'Ten', source_type: 'steam' as const, records: 10, topics: 2, window: 30, created_at: 1, protected: false, loaded: false,
    has_unwrapped: true, app_id: '10', start_date: daysBefore(20), end_date: daysBefore(5) },
    { slug: 'custom', title: 'Custom', source_type: 'steam' as const, records: 10, topics: 2, window: 30, created_at: 1, protected: false, loaded: false, has_unwrapped: true, app_id: '10' }]
  render(<Build info={info} datasets={datasets} />)
  // A custom-named dataset cannot be rebuilt from here: the hub would build steam_10 instead.
  expect(screen.queryByRole('button', { name: 'Rebuild Steam: Custom' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Rebuild Steam: Ten' }))
  expect(screen.getByLabelText('Search by name')).toHaveProperty('value', 'Ten')
  expect(screen.getByRole('radio', { name: 'Ten' })).toHaveProperty('checked', true)
  // Its range ended five days ago, which only the calendar shows, so Advanced options open.
  expect(document.querySelector('details.build-advanced')).toHaveProperty('open', true)
  expect(screen.getByRole('button', { name: 'Date range' }).textContent).toContain('16 days')
  expect(screen.queryByLabelText('Days')).toBeNull()
  fireEvent.click(document.querySelector<HTMLButtonElement>('.build-actions button:not(.btn-primary)')!)
  fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Rebuild dataset' }))
  await screen.findByText('Embedding text…')
  expect(JSON.parse(String(fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')![1]?.body))).toEqual(
    { ...body, app_id: '10', title: 'Ten', days: 16, end_date: daysBefore(5), rebuild: true })
})
it('a dataset row’s Delete asks first, sends JSON DELETE, then reloads without it; protected rows have none', async () => {
  const datasets = [{ slug: 'steam_10', title: 'Ten', source_type: 'steam' as const, records: 10, topics: 2, window: 30, created_at: 1, protected: false, loaded: false,
    has_unwrapped: true, app_id: '10' },
    { slug: 'spotify_90d', title: 'Spotify', source_type: 'app_store' as const, records: 10, topics: 2, window: 90, created_at: 1, protected: true, loaded: false, has_unwrapped: true }]
  const forget = vi.spyOn(hub, 'forgetDataset').mockImplementation(() => {})
  let deleteStatus = 409
  fetchMock.mockImplementation(async (url, init) => url === '/api/datasets/steam_10' && init?.method === 'DELETE'
    ? json(deleteStatus === 200 ? { slug: 'steam_10', deleted: true } : { detail: 'Dataset files are in use; try again' }, deleteStatus)
    : url === '/api/builds' ? json([]) : json(current))
  render(<Build info={info} datasets={datasets} />)
  expect(screen.queryByRole('button', { name: 'Delete Google Play: Spotify' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Delete Steam: Ten' }))
  const dialog = screen.getByRole('dialog', { name: 'Delete this dataset?' })
  expect(within(dialog).getByText('Steam: Ten')).toBeTruthy()
  expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'DELETE')).toBe(false)
  // A refused delete keeps the dialog open with the hub's sentence.
  fireEvent.click(within(dialog).getByRole('button', { name: 'Delete dataset' }))
  expect((await within(dialog).findByRole('alert')).textContent).toBe('Dataset files are in use; try again')
  expect(forget).not.toHaveBeenCalled()
  deleteStatus = 200
  fireEvent.click(within(dialog).getByRole('button', { name: 'Delete dataset' }))
  await waitFor(() => expect(forget).toHaveBeenCalledWith('steam_10'))
  expect(fetchMock).toHaveBeenCalledWith('/api/datasets/steam_10', expect.objectContaining({ method: 'DELETE', headers: { 'Content-Type': 'application/json' }, body: '{}' }))
})
it('a Rebuild whose range ends today with the default locale keeps Advanced options closed', () => {
  const datasets = [{ slug: 'steam_10', title: 'Ten', source_type: 'steam' as const, records: 10, topics: 2, window: 30, created_at: 1, protected: false, loaded: false,
    has_unwrapped: true, app_id: '10', start_date: daysBefore(44), end_date: today }]
  render(<Build info={info} datasets={datasets} />)
  fireEvent.click(screen.getByRole('button', { name: 'Rebuild Steam: Ten' }))
  expect(document.querySelector('details.build-advanced')).toHaveProperty('open', false)
  expect(screen.getByLabelText('Days')).toHaveProperty('value', '45')
  expect(document.getElementById('build-days-end')).toBeNull()
})
it('Days counts back from the range end and gives way to the calendar under Advanced options', async () => {
  render(<Build info={info} />); await choose()
  fireEvent.change(screen.getByLabelText('Days'), { target: { value: '90' } })
  const range = await openAdvanced()
  expect(range.textContent).toContain('90 days')
  expect(screen.queryByLabelText('Days')).toBeNull()
  // A calendar range ending earlier stays when Advanced options close; Days says where it ends.
  fireEvent.click(range)
  fireEvent.click(screen.getByRole('button', { name: 'Previous month' }))
  const first = new Date(Date.now()); first.setUTCDate(1); first.setUTCMonth(first.getUTCMonth() - 1)
  const label = (day: number) => new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth(), day)).toLocaleDateString('en-US', { timeZone: 'UTC', weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })
  fireEvent.click(screen.getByRole('button', { name: label(1) }))
  fireEvent.click(screen.getByRole('button', { name: label(10) }))
  fireEvent.click(document.querySelector('details.build-advanced > summary')!)
  await waitFor(() => expect(screen.getByLabelText('Days')).toHaveProperty('value', '10'))
  expect(document.getElementById('build-days-end')?.textContent).toContain('The days end on')
  fireEvent.change(screen.getByLabelText('Days'), { target: { value: '5' } })
  fireEvent.click(screen.getByRole('button', { name: 'Build' }))
  await screen.findByText('Embedding text…')
  const end = new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth(), 10)).toISOString().slice(0, 10)
  expect(JSON.parse(String(fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')![1]?.body))).toEqual({ ...body, days: 5, end_date: end })
})
it('the date range takes a start and an end day from the calendar, in either order', async () => {
  render(<Build info={info} />); await choose()
  fireEvent.click(await openAdvanced())
  fireEvent.click(screen.getByRole('button', { name: 'Previous month' }))
  const first = new Date(Date.now()); first.setUTCDate(1); first.setUTCMonth(first.getUTCMonth() - 1)
  const label = (day: number) => new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth(), day)).toLocaleDateString('en-US', { timeZone: 'UTC', weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })
  fireEvent.click(screen.getByRole('button', { name: label(10) }))
  expect(screen.getByText(/pick the end day/)).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: label(1) }))
  expect(screen.queryByRole('button', { name: 'Previous month' })).toBeNull()
  expect(screen.getByRole('button', { name: 'Date range' }).textContent).toContain('10 days')
  fireEvent.click(screen.getByRole('button', { name: 'Build' }))
  await screen.findByText('Embedding text…')
  const end = new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth(), 10)).toISOString().slice(0, 10)
  expect(JSON.parse(String(fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')![1]?.body))).toEqual({ ...body, days: 10, end_date: end })
})
it('Cancel sends JSON DELETE and renders the cancelled hint', async () => {
  render(<BuildProgress initial={current} label="Steam: Thirty" onResume={vi.fn()} busy={false} />)
  fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
  await screen.findByText('Build cancelled')
  expect(screen.getByText('build cancelled; answers so far are cached')).toBeTruthy()
  expect(fetchMock).toHaveBeenCalledWith('/api/builds/job1', expect.objectContaining({ method: 'DELETE', headers: { 'Content-Type': 'application/json' }, body: '{}' }))
})
it('polls every 2 seconds, marks stages, shows counts while running, and stops at terminal state', async () => {
  vi.useFakeTimers()
  render(<BuildProgress initial={current} label="Steam: Thirty" onResume={vi.fn()} busy={false} />)
  await act(async () => {})
  expect(fetchMock).toHaveBeenCalledTimes(1)
  // One bar: 2 of the 11 requested stages done, the running step and counts written under it.
  const bar = screen.getByRole('progressbar', { name: 'Steam: Thirty build progress' })
  expect(bar.getAttribute('aria-valuenow')).toBe('18')
  expect(bar.getAttribute('aria-valuetext')).toBe('Embedding text…')
  expect(screen.getByText('Processing 12 records…')).toBeTruthy()
  expect(screen.getByText('5 s elapsed')).toBeTruthy()
  expect(screen.getByText('Classification progress 7 / 321')).toBeTruthy()
  expect(document.querySelector('pre, details')).toBeNull()
  await act(async () => { await vi.advanceTimersByTimeAsync(1999) }); expect(fetchMock).toHaveBeenCalledTimes(1)
  current = makeJob({ state: 'succeeded' })
  await act(async () => { await vi.advanceTimersByTimeAsync(1) }); expect(fetchMock).toHaveBeenCalledTimes(2)
  await act(async () => { await vi.advanceTimersByTimeAsync(10000) }); expect(fetchMock).toHaveBeenCalledTimes(2)
  // Done: the row turns into the dataset's bar and the counts go away.
  expect(screen.getByRole('button', { name: 'Open Steam: Thirty' })).toBeTruthy()
  expect(screen.queryByText(/elapsed/)).toBeNull()
})
it('lists every dataset as a bar, shows a dataset’s unfinished build in its row, and puts unlisted builds first', async () => {
  const datasets = [{ slug: 'steam_10', title: 'Ten', source_type: 'steam' as const, records: 10, topics: 2, window: 30, created_at: 1, protected: false, loaded: false, has_unwrapped: true },
    { slug: 'steam_30', title: 'Thirty', source_type: 'steam' as const, records: 12, topics: 2, window: 30, created_at: 1, protected: false, loaded: false, has_unwrapped: true }]
  const jobs = [makeJob({ job_id: 'done10', slug: 'steam_10', state: 'succeeded' }), current,
    makeJob({ job_id: 'new', slug: 'gplay_x', state: 'cancelled', started_at: 2, request: { ...body, source: 'gplay', app_id: 'x', title: 'Ex' } })]
  fetchMock.mockImplementation(async (url) => url === '/api/builds' ? json(jobs) : json(jobs.find((job) => url === `/api/builds/${job.job_id}`)))
  const open = vi.spyOn(hub, 'openDataset').mockImplementation(() => {})
  render(<Build info={info} datasets={datasets} />)
  await screen.findByText('Embedding text…')
  const rows = within(screen.getByRole('list', { name: 'Datasets' })).getAllByRole('listitem')
  expect(rows.map((row) => row.querySelector('.build-row-title')?.textContent)).toEqual(['Google Play: Ex', 'Steam: Ten', 'Steam: Thirty'])
  expect(within(rows[0]).getByText('Build cancelled')).toBeTruthy()
  expect(within(rows[2]).getByRole('progressbar', { name: 'Steam: Thirty build progress' })).toBeTruthy()
  fireEvent.click(within(rows[1]).getByRole('button', { name: 'Open Steam: Ten' }))
  expect(open).toHaveBeenCalledWith('steam_10')
})
it('returning to Build shows active rather than latest terminal job, then latest if none active', async () => {
  const original = fetchMock.getMockImplementation()!
  fetchMock.mockImplementation(async (url, init) => url === '/api/builds' ? json([makeJob({ job_id: 'old', state: 'failed', started_at: 0 }), current]) : original(url, init))
  render(<Build info={info} />)
  await screen.findByText('Embedding text…')
  await waitFor(() => expect(fetchMock.mock.calls.some(([url]) => url === '/api/builds/job1')).toBe(true))
  cleanup(); current = makeJob({ state: 'capped', hint: 'resume to continue; answers so far are cached' })
  render(<Build info={info} />)
  expect(await screen.findByText('resume to continue; answers so far are cached')).toBeTruthy()
})
it('search errors show the hub message and no selected product', async () => {
  const original = fetchMock.getMockImplementation()!
  fetchMock.mockImplementation(async (url, init) => String(url).startsWith('/api/search') ? json({ detail: 'search unavailable; paste a store link or ID' }, 502) : original(url, init))
  render(<Build info={info} />)
  fireEvent.change(screen.getByLabelText('Search by name'), { target: { value: '30' } })
  fireEvent.click(screen.getByRole('button', { name: 'Search' }))
  expect((await screen.findByRole('alert')).textContent).toContain('search unavailable; paste a store link or ID')
  expect(screen.getByRole('button', { name: 'Build' })).toHaveProperty('disabled', true)
})
it('poll failure is visible with a retry, and unmount aborts pending requests', async () => {
  fetchMock.mockResolvedValue(json({ detail: 'progress unavailable' }, 503))
  const view = render(<BuildProgress initial={current} label="Steam: Thirty" onResume={vi.fn()} busy={false} />)
  await screen.findByRole('alert')
  fetchMock.mockResolvedValue(json(current))
  fireEvent.click(screen.getByRole('button', { name: 'Retry progress' }))
  await waitFor(() => expect(screen.queryByRole('alert')).toBeNull())
  const signal = fetchMock.mock.calls.at(-1)![1]?.signal
  view.unmount(); expect(signal?.aborted).toBe(true)
})

it('Google Play build preserves chosen title, explicit window and locale, with default cache options', async () => {
  results = [{ source: 'gplay', app_id: 'com.example.app', title: 'Example', exists: false, protected: false }]
  render(<Build info={info} />)
  fireEvent.click(screen.getByRole('tab', { name: 'Google Play' }))
  fireEvent.change(screen.getByLabelText('Review limit'), { target: { value: '500' } })
  fireEvent.change(screen.getByLabelText('Language'), { target: { value: 'fr' } })
  fireEvent.change(screen.getByLabelText('Region'), { target: { value: 'ca' } })
  // The cache, rehearsal and 30-day-chunk switches are gone; the request keeps their defaults.
  expect(screen.queryByRole('checkbox')).toBeNull()
  fireEvent.change(screen.getByLabelText('Search by name'), { target: { value: 'com.example.app' } })
  fireEvent.click(screen.getByRole('button', { name: 'Search' }))
  await screen.findByText('Example', { selector: 'strong' })
  fireEvent.click(screen.getByRole('button', { name: 'Build' }))
  await screen.findByText('Embedding text…')
  const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')!
  expect(JSON.parse(String(post[1]?.body))).toEqual({ ...body, source: 'gplay', app_id: 'com.example.app', title: 'Example', days: 30, max_items: 500, lang: 'fr', country: 'ca' })
})
it('source tabs support arrow, Home and End keyboard navigation', () => {
  render(<Build info={info} />)
  const steam = screen.getByRole('tab', { name: 'Steam' })
  steam.focus(); fireEvent.keyDown(steam, { key: 'ArrowRight' })
  expect(screen.getByRole('tab', { name: 'Google Play' }).getAttribute('aria-selected')).toBe('true')
  expect(document.activeElement).toBe(screen.getByRole('tab', { name: 'Google Play' }))
  fireEvent.keyDown(document.activeElement!, { key: 'Home' })
  expect(document.activeElement).toBe(steam)
  fireEvent.keyDown(steam, { key: 'End' })
  expect(document.activeElement).toBe(screen.getByRole('tab', { name: 'Google Play' }))
})
it('Cancel stops the polling timer and aborts any older progress request', async () => {
  vi.useFakeTimers()
  render(<BuildProgress initial={current} label="Steam: Thirty" onResume={vi.fn()} busy={false} />)
  await act(async () => {})
  const signal = fetchMock.mock.calls[0][1]?.signal
  fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
  await act(async () => {})
  expect(screen.getByText('Build cancelled')).toBeTruthy()
  expect(signal?.aborted).toBe(true)
  const count = fetchMock.mock.calls.length
  await act(async () => { await vi.advanceTimersByTimeAsync(10000) })
  expect(fetchMock).toHaveBeenCalledTimes(count)
})

it('submits values above the old caps without a hidden short window', async () => {
  render(<Build info={info} />)
  fireEvent.change(screen.getByLabelText('Search by name'), { target: { value: 'Thirty' } })
  fireEvent.click(screen.getByRole('button', { name: 'Search' }))
  await screen.findByText('Thirty', { selector: 'strong' })
  // Two years back: the calendar has no 365-day cap any more.
  fireEvent.click(await openAdvanced())
  for (let i = 0; i < 24; i++) fireEvent.click(screen.getByRole('button', { name: 'Previous month' }))
  const start = new Date(Date.now()); start.setUTCDate(1); start.setUTCMonth(start.getUTCMonth() - 24)
  const startDay = start.toISOString().slice(0, 10)
  fireEvent.click(screen.getByRole('button', { name: start.toLocaleDateString('en-US', { timeZone: 'UTC', weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' }) }))
  for (let i = 0; i < 24; i++) fireEvent.click(screen.getByRole('button', { name: 'Next month' }))
  fireEvent.click(screen.getByRole('button', { name: new Date(`${today}T00:00:00Z`).toLocaleDateString('en-US', { timeZone: 'UTC', weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' }) }))
  fireEvent.change(screen.getByLabelText('Review limit'), { target: { value: '100000' } })
  fireEvent.click(screen.getByRole('button', { name: 'Build' }))
  await screen.findByText('Embedding text…')
  const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')!
  const days = Math.round((Date.parse(`${today}T00:00:00Z`) - Date.parse(`${startDay}T00:00:00Z`)) / 86400000) + 1
  expect(days).toBeGreaterThan(700)
  expect(JSON.parse(String(post[1]?.body))).toEqual({ ...body, days, max_items: 100000, chunk_days: 0 })
})
it('reports source exhaustion beyond 365 days without an extension button', async () => {
  current = makeJob({ state: 'succeeded', request: { ...body, days: 730 }, summary: {
    records: 8, themes: 2, topics: 1, verdicts: {}, pulled_days: 730,
    selected_reviews: 10, source_exhausted: true,
  } })
  render(<BuildProgress initial={current} label="Steam: Thirty" onResume={vi.fn()} busy={false} />)
  expect(screen.getByText(/All 10 available reviews in the selected 730 days were used/)).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Add 30 days' })).toBeNull()
})

it('shows fetching counters before the raw cache has been published', async () => {
  current = makeJob({ stage: 'pull', raw: { cached_today: true, records: null, fetched_reviews: 12500, fetched_pages: 130 } })
  render(<BuildProgress initial={current} label="Steam: Thirty" onResume={vi.fn()} busy={false} />)
  expect(screen.getByText('Collected 12,500 reviews · 130 pages')).toBeTruthy()
  expect(screen.getByText('Fetching reviews…')).toBeTruthy()
  expect(screen.queryByText(/Processing .* records/)).toBeNull()
})
it('while a Google Play build runs, a second build cannot start and its row stays running', async () => {
  const original = fetchMock.getMockImplementation()!
  current = makeJob({ slug: 'gplay_com_example_app', request: { ...body, source: 'gplay', app_id: 'com.example.app', title: 'Example app' } })
  fetchMock.mockImplementation(async (url, init) => url === '/api/builds' && init?.method !== 'POST' ? json([current]) : original(url, init))
  render(<Build info={info} />)
  await screen.findByText('Embedding text…')
  await choose()
  const build = screen.getByRole('button', { name: 'Build' })
  expect(build).toHaveProperty('disabled', true)
  expect(screen.getByText('Google Play: Example app is still building. Wait for it to finish, or cancel it, before starting another.')).toBeTruthy()
  fireEvent.submit(build.closest('form')!)
  expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
  expect(screen.getByRole('progressbar', { name: 'Google Play: Example app build progress' })).toBeTruthy()
})
