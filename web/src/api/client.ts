import { notifyError } from '../toast'
import type { AskAnswer, OverviewData, OverviewFilters, RansomAnswer, RecordDetail, ThemeDetail, ThemeListResponse, Topic, TopicListResponse, UnwrappedData } from './types'

function bodyMessage(body: unknown): string | undefined {
  if (!body || typeof body !== 'object') return typeof body === 'string' ? body : undefined
  const data = body as Record<string, unknown>
  if (typeof data.error === 'string') return data.error
  if (typeof data.detail === 'string') return data.detail
  if (Array.isArray(data.detail)) return data.detail.map((item: { msg?: string }) => item.msg || 'Invalid input').join('; ')
}

export class ApiError extends Error {
  readonly status: number
  readonly body: unknown
  readonly error: string | undefined
  constructor(status: number, body: unknown) {
    const message = bodyMessage(body)
    super(`HTTP ${status}${message ? `: ${message}` : ''}`)
    this.name = 'ApiError'
    this.status = status
    this.body = body
    this.error = message
  }
}

let selectedDataset: string | null = null
export function configureDataset(slug: string | null) {
  if (slug !== selectedDataset) records.clear()
  selectedDataset = slug
}
// What the user was doing when a call failed, for the error popup's title.
function action(path: string, method = 'GET') {
  const name = path.split(/[/?]/)[1]
  if (name === 'builds') return method === 'POST' ? 'Could not start the build' : method === 'DELETE' ? 'Could not cancel the build' : 'Could not load build progress'
  return ({ search: 'Store search failed', hub: 'Could not reach the hub', datasets: 'Could not list datasets',
    ask: 'Could not answer the question', ransom: 'Could not build the note card', records: 'Could not load the review',
    overview: 'Could not load the overview', unwrapped: 'Could not load Unwrapped' } as Record<string, string>)[name]
    ?? 'Could not load topics'
}
function statusMessage(status: number) {
  return status >= 502 && status <= 504 ? 'The server or the store is not responding. Try again in a minute.'
    : status >= 500 ? 'The server hit an error. Try again, or check the hub window for details.'
    : `The request was refused (HTTP ${status}).`
}
// Pages already explain a missing resource (404), and a 409 for an existing dataset offers Open and Rebuild.
const expected = (status: number, body: unknown) => status === 404
  || (status === 409 && !!body && typeof body === 'object' && 'exists' in body)

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  // Comparisons own cross-game sources and jobs at hub scope, never /d/<dataset>/.
  const hubEndpoint = /^\/comparisons(?:[/?]|$)/.test(path)
  const datasetEndpoint = !hubEndpoint && /^\/(themes|topics|emerging|records|unwrapped|overview|ask|ransom)(?:[/?]|$)/.test(path)
  const prefix = selectedDataset && datasetEndpoint ? `/d/${encodeURIComponent(selectedDataset)}` : ''
  let response: Response
  try {
    response = await fetch(`/api${prefix}${path}`, init)
  } catch (error) {
    if (isAbortError(error)) throw error
    const message = 'Cannot reach the Unspooled server. Check that the hub is still running.'
    notifyError(action(path, init?.method), message)
    throw new Error(message)
  }
  const text = await response.text()
  let body: unknown = text
  try { body = text ? JSON.parse(text) : null } catch { /* Preserve non-JSON errors, too. */ }
  if (!response.ok) {
    if (!expected(response.status, body) && !init?.signal?.aborted) {
      notifyError(action(path, init?.method), bodyMessage(body) || statusMessage(response.status))
    }
    throw new ApiError(response.status, body)
  }
  if (!text || typeof body === 'string') throw new Error('API returned an invalid JSON response')
  return body as T
}
export const getThemes = (signal?: AbortSignal) => request<ThemeListResponse>('/themes', { signal })
export const getTheme = (id: string, signal?: AbortSignal) => request<ThemeDetail>(`/themes/${encodeURIComponent(id)}`, { signal })
export const getEmerging = (all = false, signal?: AbortSignal) => request<ThemeListResponse>(`/emerging${all ? '?all=true' : ''}`, { signal })
export const getTopics = (signal?: AbortSignal) => request<TopicListResponse>('/topics', { signal })
export const getTopic = (id: string, signal?: AbortSignal) => request<Topic>(`/topics/${encodeURIComponent(id)}`, { signal })
export const getUnwrapped = (signal?: AbortSignal) => request<UnwrappedData>('/unwrapped', { signal })
export const getOverview = (filters: OverviewFilters, signal?: AbortSignal) => request<OverviewData>(`/overview?${new URLSearchParams(
  Object.entries(filters).map(([key, value]) => [key, String(value)]),
)}`, { signal })
export const ransom = (question: string, mode: 'live' | 'lucky_dip', signal?: AbortSignal) => request<RansomAnswer>('/ransom', {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question, mode }), signal,
})
export const ask = (question: string, signal?: AbortSignal) => request<AskAnswer>('/ask', {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question }), signal,
})
// Share completed records from the immutable run, not in-flight requests: aborting
// one quote must not cancel another quote's lookup or cache a rejected promise.
const records = new Map<string, RecordDetail>()
export async function getRecord(id: string, signal?: AbortSignal): Promise<RecordDetail> {
  signal?.throwIfAborted()
  const cached = records.get(id)
  if (cached) return cached
  const record = await request<RecordDetail>(`/records/${encodeURIComponent(id)}`, { signal })
  signal?.throwIfAborted()
  records.set(id, record)
  return record
}
export const errorMessage = (error: unknown) => error instanceof Error ? error.message : 'Request failed'
export const isAbortError = (error: unknown) => typeof error === 'object' && error !== null && 'name' in error && error.name === 'AbortError'
