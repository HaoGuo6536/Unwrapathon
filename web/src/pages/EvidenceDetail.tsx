import { useCallback } from 'react'
import { getTopic } from '../api/client'
import type { RunMeta, Theme } from '../api/types'
import { useResource } from '../hooks/useResource'
import { LoadState } from '../components/LoadState'
import { TopicCard } from '../components/TopicCard'

export function TopicDetail({ id, themes, meta }: { id: string; themes: Theme[]; meta: RunMeta | null }) {
  const load = useCallback((signal: AbortSignal) => getTopic(id, signal), [id])
  const result = useResource(load)
  return <section className="page"><nav className="back-links"><a className="back-link" href="#/topics">← Topics</a></nav>
    <h1 className="page-title">Topic evidence</h1><LoadState {...result} />
    {result.data && <TopicCard topic={result.data} themes={themes} meta={meta} />}</section>
}
