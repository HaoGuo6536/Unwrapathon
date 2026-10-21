import { useCallback } from 'react'
import { getTheme } from '../api/client'
import type { RunMeta } from '../api/types'
import { useResource } from '../hooks/useResource'
import { InsightCard } from '../components/InsightCard'
import { LoadState } from '../components/LoadState'

export function ThemeDetail({ id, meta }: { id: string; meta: RunMeta | null }) {
  const load = useCallback((signal: AbortSignal) => getTheme(id, signal), [id])
  const result = useResource(load)
  return <section aria-label="Theme detail">
    <div className="page-heading"><a href="#/topics">← All topics</a><h1>Theme detail</h1></div>
    <LoadState {...result} />
    {result.data && <>
      {result.data.parent_theme_id && <p><a href={`#/themes/${encodeURIComponent(result.data.parent_theme_id)}`}>↑ Parent theme</a></p>}
      <InsightCard insight={result.data} meta={meta} detail />
      <h2 className="section-title">Child themes · {result.data.children.length}</h2>
      {!result.data.children.length && <p className="empty-state">No child themes.</p>}
      <div className="card-list">{result.data.children.map((theme) => <InsightCard key={theme.theme_id} insight={theme} meta={meta} />)}</div>
    </>}
  </section>
}
