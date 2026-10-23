import { useCallback } from 'react'
import { getRecord, getTopic } from '../api/client'
import type { RunMeta, Theme } from '../api/types'
import { useResource } from '../hooks/useResource'
import { LoadState } from '../components/LoadState'
import { TopicCard } from '../components/TopicCard'
import { humanDate } from '../presentation'

export function TopicDetail({ id, themes, meta }: { id: string; themes: Theme[]; meta: RunMeta | null }) {
  const load = useCallback((signal: AbortSignal) => getTopic(id, signal), [id])
  const result = useResource(load)
  return <section><a className="back-link" href="#/topics">← Topics</a><h1>Topic evidence</h1><LoadState {...result} />
    {result.data && <TopicCard topic={result.data} themes={themes} meta={meta} />}</section>
}
export function RecordView({ id, backHref = '#/topics' }: { id: string; backHref?: string }) {
  const load = useCallback((signal: AbortSignal) => getRecord(id, signal), [id])
  const result = useResource(load)
  return <section><a className="back-link" href={backHref}>← Back</a><h1>Original review</h1><LoadState {...result} />
    {result.data && <div className="record-panel"><p>Record: {result.data.record_id}</p><p>{result.data.source_type} · {humanDate(result.data.timestamp_source)}</p>
      <p className="raw-text">{result.data.content_raw}</p><p>Source: {result.data.source_uri}</p></div>}</section>
}
