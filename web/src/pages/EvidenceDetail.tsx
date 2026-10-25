import { useCallback } from 'react'
import { getRecord, getTopic } from '../api/client'
import type { Dataset, RunMeta, Theme } from '../api/types'
import { useResource } from '../hooks/useResource'
import { LoadState } from '../components/LoadState'
import { TopicCard } from '../components/TopicCard'
import { humanDate } from '../presentation'
import { ComparisonPanel } from '../components/ComparisonPanel'

export function TopicDetail({ id, themes, meta, comparisonDataset }: { id: string; themes: Theme[]; meta: RunMeta | null; comparisonDataset?: Dataset }) {
  const load = useCallback((signal: AbortSignal) => getTopic(id, signal), [id])
  const result = useResource(load)
  return <section className="page"><nav className="back-links"><a className="back-link" href="#/topics">← Topics</a></nav>
    <h1 className="page-title">Topic evidence</h1><LoadState {...result} />
    {result.data && <><TopicCard topic={result.data} themes={themes} meta={meta} />
      {(comparisonDataset?.source_type === 'steam' || (!comparisonDataset && meta?.dataset?.startsWith('steam_'))) &&
        <ComparisonPanel key={`${comparisonDataset?.slug}:${id}`} dataset={comparisonDataset?.slug ?? null} scopeKind="topic" scopeId={id} />}</>}</section>
}
const webSource = (uri: string) => { try { return ['http:', 'https:'].includes(new URL(uri).protocol) } catch { return false } }
export function RecordView({ id, backHref = '#/topics' }: { id: string; backHref?: string }) {
  const load = useCallback((signal: AbortSignal) => getRecord(id, signal), [id])
  const result = useResource(load)
  return <section className="page"><nav className="back-links"><a className="back-link" href={backHref}>← Back</a></nav>
    <h1 className="page-title">Original review</h1><LoadState {...result} />
    {result.data && <article className="record-sheet">
      <p className="record-meta">{humanDate(result.data.timestamp_source)}</p>
      <p className="raw-text">{result.data.content_raw}</p>
      {webSource(result.data.source_uri) && <a href={result.data.source_uri} target="_blank" rel="noopener noreferrer">Read it at the source ↗</a>}
    </article>}</section>
}
