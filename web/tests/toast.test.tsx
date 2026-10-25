import { afterEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { Toasts } from '../src/components/Toasts'
import { BuildProgress } from '../src/components/BuildProgress'
import { ApiError, configureDataset, request } from '../src/api/client'
import { clearToasts } from '../src/toast'
import type { BuildJob } from '../src/api/types'
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
afterEach(() => { cleanup(); clearToasts(); configureDataset(null); vi.unstubAllGlobals(); vi.useRealTimers() })

it('a failed call pops up what failed and why, once; a 404 or an aborted call does not', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => url.startsWith('/api/search')
    ? json({ detail: 'Steam search is not responding right now.' }, 502) : json({ detail: 'Not Found' }, 404)))
  render(<Toasts />)
  await expect(request('/search?q=x')).rejects.toBeInstanceOf(ApiError)
  await expect(request('/search?q=x')).rejects.toBeInstanceOf(ApiError)
  expect(await screen.findAllByText('Store search failed')).toHaveLength(1)
  expect(screen.getByText('Steam search is not responding right now.')).toBeTruthy()
  await expect(request('/unwrapped')).rejects.toBeInstanceOf(ApiError)
  const controller = new AbortController(); controller.abort()
  await expect(request('/search?q=y', { signal: controller.signal })).rejects.toBeInstanceOf(ApiError)
  expect(document.querySelectorAll('.toast')).toHaveLength(1)
  fireEvent.click(screen.getByRole('button', { name: 'Dismiss' }))
  expect(screen.queryByText('Store search failed')).toBeNull()
})

it('an unreachable server says so, and popups hide themselves after 8 seconds', async () => {
  vi.useFakeTimers()
  vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch') }))
  render(<Toasts />)
  await act(async () => { await expect(request('/datasets')).rejects.toThrow('Cannot reach the Unspooled server') })
  expect(screen.getByText('Could not list datasets')).toBeTruthy()
  await act(async () => { await vi.advanceTimersByTimeAsync(8000) })
  expect(screen.queryByText('Could not list datasets')).toBeNull()
})

it('a running build that fails pops up its error', async () => {
  const running = { job_id: 'job1', slug: 'steam_30', request: { source: 'steam', app_id: '30', title: 'Thirty', days: 30, max_items: 10000, language: 'english', lang: 'en', country: 'us', rebuild: false, offline: false, rehearse_c8: true, chunk_days: 30 },
    state: 'running', stage: 'pull', stages_done: [], started_at: 1, elapsed_s: 5, gemini_answers: 0, call_cap: 400,
    raw: { cached_today: false, records: null }, summary: { records: null, themes: null, topics: null, verdicts: {} }, error: null, hint: null, log_tail: [] } as BuildJob
  const error = 'Could not fetch reviews: Steam is not responding or is refusing requests.'
  vi.stubGlobal('fetch', vi.fn(async () => json({ ...running, state: 'failed', error })))
  render(<><Toasts /><BuildProgress initial={running} label="Steam: Thirty" onResume={vi.fn()} busy={false} /></>)
  expect(await screen.findByText('Build failed: Thirty')).toBeTruthy()
  expect(screen.getAllByText(error)).toHaveLength(2)  // the popup and the panel
})
