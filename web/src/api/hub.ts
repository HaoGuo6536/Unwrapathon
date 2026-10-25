import { ApiError, configureDataset, request } from './client'
import type { BuildJob, BuildRequest, Dataset, HubInfo, SearchResult } from './types'

export interface HubMode { info: HubInfo | null; datasets: Dataset[]; selected: string | null; unknown: string | null }
const LAST_DATASET = 'unwrapathon.dataset'
export function rememberDataset(slug: string) {
  try { localStorage.setItem(LAST_DATASET, slug) } catch { /* Storage may be blocked. The URL still works. */ }
}
export function datasetUrl(slug: string, hash = '#/overview'): string {
  const url = new URL(window.location.href)
  url.searchParams.set('dataset', slug)
  url.hash = hash
  return url.href
}
export function openDataset(slug: string) {
  rememberDataset(slug)
  // Full navigation, not a hash transition: discard answers, deck position and record caches.
  window.location.assign(datasetUrl(slug))
}
export async function detectHub(signal: AbortSignal): Promise<HubMode> {
  configureDataset(null)
  let info: HubInfo
  try { info = await request<HubInfo>('/hub', { signal }) }
  catch (error) {
    if (error instanceof ApiError && error.status === 404) return { info: null, datasets: [], selected: null, unknown: null }
    throw error
  }
  const datasets = await request<Dataset[]>('/datasets', { signal })
  signal.throwIfAborted()
  const query = new URLSearchParams(window.location.search)
  let saved: string | null = null
  try { saved = localStorage.getItem(LAST_DATASET) } catch { /* Use the hub default instead. */ }
  // A dataset in the link wins, then the last one used here, then the top of the list.
  const selected = query.has('dataset') ? query.get('dataset')! :
    datasets.some((row) => row.slug === saved) ? saved : datasets[0]?.slug ?? null
  const known = datasets.some((row) => row.slug === selected)
  if (known && selected) { configureDataset(selected); rememberDataset(selected) }
  return { info, datasets, selected: known ? selected : null, unknown: query.has('dataset') && !known ? selected : null }
}
export const listBuilds = (signal?: AbortSignal) => request<BuildJob[]>('/builds', { signal })
export const getBuild = (id: string, signal?: AbortSignal) => request<BuildJob>(`/builds/${encodeURIComponent(id)}`, { signal })
export const submitBuild = (body: BuildRequest, signal?: AbortSignal) => request<BuildJob>('/builds', {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal,
})
export const cancelBuild = (id: string, signal?: AbortSignal) => request<BuildJob>(`/builds/${encodeURIComponent(id)}`, {
  method: 'DELETE', headers: { 'Content-Type': 'application/json' }, body: '{}', signal,
})
export const deleteDataset = (slug: string, signal?: AbortSignal) => request<{ slug: string; deleted: boolean }>(`/datasets/${encodeURIComponent(slug)}`, {
  method: 'DELETE', headers: { 'Content-Type': 'application/json' }, body: '{}', signal,
})
// After a delete: reload the Research page, dropping the deleted dataset from the link and memory.
export function forgetDataset(slug: string) {
  const url = new URL(window.location.href)
  if (url.searchParams.get('dataset') === slug) url.searchParams.delete('dataset')
  try { if (localStorage.getItem(LAST_DATASET) === slug) localStorage.removeItem(LAST_DATASET) } catch { /* Storage may be blocked. */ }
  url.hash = '#/build'
  window.location.assign(url.href)
  // Only the hash changed: assign does not reload, so reload to refetch the dataset list.
  if (url.href.split('#')[0] === window.location.href.split('#')[0]) window.location.reload()
}
export const searchStore =(source: 'steam' | 'gplay', q: string, lang: string, country: string, signal?: AbortSignal) =>
  request<SearchResult[]>(`/search?${new URLSearchParams({ source, q, lang, country })}`, { signal })
export const resultSlug = (row: Pick<SearchResult, 'source' | 'app_id'>) => row.source === 'steam' ? `steam_${row.app_id}` : `gplay_${row.app_id.toLowerCase().replaceAll('.', '_')}`
export const isActive = (job: BuildJob) => job.state === 'queued' || job.state === 'running'
