import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { readFileSync } from 'node:fs'
import Shell from '../src/pages/Shell'
import { configureDataset, getRecord, request } from '../src/api/client'
import * as hub from '../src/api/hub'
import { DatasetPicker } from '../src/components/DatasetPicker'
import type { Dataset } from '../src/api/types'

const run = JSON.parse(readFileSync('../tests/fixtures/run_fixture.json', 'utf8'))
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const info = { builds_enabled: true, search_enabled: true, offline: false, call_cap: 321, default_dataset: 'steam_20' }
const datasets: Dataset[] = ['steam_10', 'steam_20'].map((slug) => ({ slug, title: slug === 'steam_10' ? 'Ten' : 'Twenty', source_type: 'steam', records: 1000, topics: 2, window: 90, created_at: 1, protected: false, loaded: false, has_unwrapped: false }))
const fetchMock = vi.fn<typeof fetch>()
beforeEach(() => {
  configureDataset(null); localStorage.clear(); history.replaceState(null, '', '/#/topics')
  vi.stubGlobal('fetch', fetchMock); vi.stubGlobal('scrollTo', vi.fn())
  fetchMock.mockImplementation(async (url) => {
    const path = String(url)
    if (path === '/api/hub') return json(info)
    if (path === '/api/datasets') return json(datasets)
    if (path.endsWith('/themes')) return json({ meta: { ...run.meta, dataset: 'served dataset' }, themes: [] })
    return json({ detail: 'Not Found' }, 404)
  })
})
afterEach(() => { cleanup(); configureDataset(null); vi.restoreAllMocks(); vi.unstubAllGlobals(); fetchMock.mockReset(); history.replaceState(null, '', '/') })
it('H2 single mode: no picker, Add link or dataset prefix; /hub is called first', async () => {
  fetchMock.mockImplementation(async (url) => String(url) === '/api/themes' ? json({ meta: { ...run.meta, dataset: 'single' }, themes: [] }) : json({}, 404))
  render(<Shell />)
  await screen.findByText('single')
  expect(screen.queryByRole('combobox')).toBeNull()
  expect(screen.queryByRole('link', { name: 'Research' })).toBeNull()
  expect(fetchMock.mock.calls[0][0]).toBe('/api/hub')
  expect(fetchMock.mock.calls.some(([url]) => String(url).includes('/d/'))).toBe(false)
})
it('a hub error other than 404 keeps the page frame and never falls back to single mode', async () => {
  fetchMock.mockImplementation(async (url) => String(url) === '/api/hub' ? json({ detail: 'Bad Gateway' }, 502) : json({ meta: run.meta, themes: [] }))
  render(<Shell />)
  expect((await screen.findByRole('alert')).textContent).toBeTruthy()
  expect(screen.getByRole('banner').textContent).toContain('Unspooled')
  expect(fetchMock.mock.calls.every(([url]) => url === '/api/hub')).toBe(true)
})
it('with no link or last-used dataset, the top of the list is selected, whatever the hub default', async () => {
  const original = fetchMock.getMockImplementation()!
  fetchMock.mockImplementation(async (url, init) => String(url) === '/api/hub' ? json({ ...info, default_dataset: 'steam_99' }) : original(url, init))
  render(<Shell />)
  expect(await screen.findByRole('combobox', { name: 'Dataset' })).toHaveProperty('value', 'steam_10')
  await waitFor(() => expect(fetchMock.mock.calls.some(([url]) => url === '/api/d/steam_10/themes')).toBe(true))
  expect(screen.queryByText(/Choose a dataset/)).toBeNull()
})
it('single mode build URL points to scripts/hub.py instead of a build form', async () => {
  history.replaceState(null, '', '/#/build'); fetchMock.mockResolvedValue(json({}, 404))
  render(<Shell />)
  expect(await screen.findByText(/Start scripts\/hub.py/)).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Build' })).toBeNull()
})
it('hub query selection prefixes dataset requests, never hub endpoints', async () => {
  history.replaceState(null, '', '/?dataset=steam_10#/topics')
  render(<Shell />)
  await screen.findByRole('combobox', { name: 'Dataset' })
  await waitFor(() => expect(fetchMock.mock.calls.some(([url]) => url === '/api/d/steam_10/themes')).toBe(true))
  expect(screen.getByRole('combobox')).toHaveProperty('value', 'steam_10')
  for (const path of ['/hub', '/datasets', '/builds', '/builds/abc', '/search?source=steam&q=10']) {
    await request(path).catch(() => {})
    expect(fetchMock.mock.calls.at(-1)![0]).toBe('/api' + path)
  }
  for (const path of ['/themes/x', '/topics', '/emerging?all=true', '/records/x', '/unwrapped', '/ask', '/ransom']) {
    await request(path).catch(() => {})
    expect(fetchMock.mock.calls.at(-1)![0]).toBe('/api/d/steam_10' + path)
  }
})
it.each(['steam_20', 'missing'])('last-used %s is used only if still listed, otherwise the top of the list', async (saved) => {
  localStorage.setItem('unwrapathon.dataset', saved)
  const mode = await hub.detectHub(new AbortController().signal)
  expect(mode.selected).toBe(saved === 'steam_20' ? saved : 'steam_10')
})
it('blocked localStorage reads and writes do not break hub mode or switching URL', async () => {
  vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('blocked') })
  vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('blocked') })
  expect((await hub.detectHub(new AbortController().signal)).selected).toBe('steam_10')
  expect(() => hub.rememberDataset('steam_10')).not.toThrow()
})
it('unknown query shows plain message and picker, without fetching bare dataset endpoints', async () => {
  history.replaceState(null, '', '/?dataset=unknown#/topics')
  render(<Shell />)
  expect(await screen.findByText('Unknown dataset: unknown. Choose a dataset above.')).toBeTruthy()
  expect(screen.getByRole('combobox')).toBeTruthy()
  expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(['/api/hub', '/api/datasets'])
})
it('empty hub can reach the Add page without any dataset reads', async () => {
  fetchMock.mockImplementation(async (url) => String(url) === '/api/hub' ? json({ ...info, default_dataset: null }) : json([]))
  render(<Shell />)
  const notice = await screen.findByText(/No datasets available/)
  fireEvent.click(within(notice).getByRole('link', { name: 'Research a game or app' }))
  await screen.findByRole('heading', { name: 'Research a game or app' })
  expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith('/themes'))).toBe(false)
})
it('every tab always shows, the picker on every tab and the date range on the dataset tabs', async () => {
  const tabs = () => within(screen.getByRole('navigation', { name: 'Main navigation' })).getAllByRole('link').map((link) => link.textContent)
  history.replaceState(null, '', '/?dataset=unknown#/topics')
  const view = render(<Shell />)
  await screen.findByText('Unknown dataset: unknown. Choose a dataset above.')
  expect(tabs()).toEqual(['Research', 'Overview', 'Highlights', 'Topics'])
  expect(screen.getByRole('combobox', { name: 'Dataset' })).toBeTruthy()
  // Home is the Research page: no hash lands there, and the brand links back to it.
  view.unmount(); history.replaceState(null, '', '/')
  render(<Shell />)
  await screen.findByRole('heading', { name: 'Research a game or app' })
  expect(screen.getByRole('link', { name: 'Unspooled' }).getAttribute('href')).toBe('#/build')
  expect(tabs()).toEqual(['Research', 'Overview', 'Highlights', 'Topics'])
  expect(screen.getByRole('link', { name: 'Research' }).getAttribute('aria-current')).toBe('page')
  expect(screen.getByRole('combobox', { name: 'Dataset' })).toHaveProperty('value', 'steam_10')
  expect(document.querySelector('.dataset-window')).toBeNull()
  window.location.hash = '/topics'
  // The run's daily buckets give the date range, in one place on each dataset tab.
  await waitFor(() => expect(document.querySelector('.dataset-window')?.textContent).toMatch(/\d+ days?$/))
})
it('picker labels title, source and count, and switching opens the dataset Overview with full navigation', () => {
  const open = vi.spyOn(hub, 'openDataset').mockImplementation(() => {})
  render(<DatasetPicker datasets={datasets} selected="steam_20" />)
  const picker = screen.getByRole('combobox', { name: 'Dataset' })
  expect(picker.getAttribute('aria-expanded')).toBe('false')
  fireEvent.click(picker)
  expect(screen.getByRole('option', { name: 'Steam: Twenty' }).getAttribute('aria-selected')).toBe('true')
  fireEvent.click(screen.getByRole('option', { name: 'Steam: Ten' }))
  expect(open).toHaveBeenCalledWith('steam_10')
  expect(picker.getAttribute('aria-expanded')).toBe('false')
  // Keyboard: arrows move the active option, Enter chooses it, Escape closes without choosing.
  open.mockClear()
  fireEvent.keyDown(picker, { key: 'ArrowDown' })
  expect(screen.getByRole('listbox')).toBeTruthy()
  fireEvent.keyDown(picker, { key: 'Escape' })
  expect(screen.queryByRole('listbox')).toBeNull()
  expect(open).not.toHaveBeenCalled()
  fireEvent.keyDown(picker, { key: 'Enter' })
  fireEvent.keyDown(picker, { key: 'Home' })
  fireEvent.keyDown(picker, { key: 'Enter' })
  expect(open).toHaveBeenCalledWith('steam_10')
  const url = new URL(hub.datasetUrl('steam_10'))
  expect(url.search).toBe('?dataset=steam_10'); expect(url.hash).toBe('#/overview')
})
it('dataset cache boundary cannot reuse records across dataset configurations', async () => {
  fetchMock.mockImplementation(async (url) => json({ record_id: 'shared', content_raw: String(url) }))
  configureDataset('steam_10'); const first = await getRecord('shared')
  configureDataset('steam_20'); const second = await getRecord('shared')
  expect(first.content_raw).toBe('/api/d/steam_10/records/shared')
  expect(second.content_raw).toBe('/api/d/steam_20/records/shared')
})
it('non-404 hub errors remain errors, not silent single-mode fallback', async () => {
  fetchMock.mockResolvedValue(json({ detail: 'Hub unavailable' }, 503))
  render(<Shell />)
  expect((await screen.findByRole('alert')).textContent).toContain('Hub unavailable')
  expect(fetchMock).toHaveBeenCalledTimes(1)
})
