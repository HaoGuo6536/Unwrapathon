import { useCallback } from 'react'
import { getTheme } from '../api/client'
import { looseText, shiftingText } from '../api/drift'
import type { RunMeta } from '../api/types'
import { useResource } from '../hooks/useResource'
import { InsightCard } from '../components/InsightCard'
import { LoadState } from '../components/LoadState'
import { RecordSourceLink } from '../components/RecordSourceLink'

export function ThemeDetail({ id, meta }: { id: string; meta: RunMeta | null }) {
  const load = useCallback((signal: AbortSignal) => getTheme(id, signal), [id])
  const result = useResource(load)
  return <section className="page" aria-label="Theme detail">
    <nav className="back-links"><a className="back-link" href="#/topics">← All topics</a>
      {result.data?.parent_theme_id && <a className="back-link" href={`#/themes/${encodeURIComponent(result.data.parent_theme_id)}`}>↑ Parent theme</a>}</nav>
    <h1 className="page-title">Theme</h1>
    <LoadState {...result} />
    {result.data && <>
      <InsightCard insight={result.data} meta={meta} detail />
      {result.data.drift?.shifting && (!!result.data.drift.quotes?.length || typeof result.data.drift.day_blocks === 'number') && <section className="drift" aria-label="Why Shifting">
        <h2 className="section-title">Why Shifting</h2>
        <p className="drift-note">{shiftingText(result.data.drift, meta)}. Synthetic-calibrated threshold; exploratory signal, not verified semantic change.</p>
        {looseText(result.data.drift) && <p className="drift-note">{looseText(result.data.drift)}</p>}
        {(result.data.drift.quotes ?? []).map((item) => <figure className="drift-quote" key={item.block_id}>
          <blockquote className="raw-text">{item.quote}</blockquote>
          <figcaption><RecordSourceLink id={item.record_id}>Open the review</RecordSourceLink></figcaption>
        </figure>)}
      </section>}
      <h2 className="section-title">Child themes · {result.data.children.length}</h2>
      {!result.data.children.length && <p className="empty-state">No child themes.</p>}
      <div className="card-list">{result.data.children.map((theme) => <InsightCard key={theme.theme_id} insight={theme} meta={meta} />)}</div>
    </>}
  </section>
}
