import { useEffect } from 'react'
import { ApiError, getTopics } from '../api/client'
import type { RunMeta, Theme } from '../api/types'
import { useResource } from '../hooks/useResource'
import { InsightCard } from '../components/InsightCard'
import { TopicCard } from '../components/TopicCard'
import { LoadState } from '../components/LoadState'

const loadTopics = (signal: AbortSignal) => getTopics(signal).catch((error: unknown) => {
  if (error instanceof ApiError && error.status === 404) return null
  throw error
})
export function Themes({ themes, meta, onFallback }: { themes: Theme[]; meta: RunMeta | null; onFallback: (value: boolean) => void }) {
  const result = useResource(loadTopics)
  const fallback = !result.loading && !result.error && result.data === null
  useEffect(() => { if (!result.loading && !result.error) onFallback(fallback) }, [fallback, result.loading, result.error, onFallback])
  const topics = result.data?.topics
  return <section aria-labelledby="themes-heading">
    <div className="page-heading"><p className="eyebrow">The conversation, organised</p><h1 id="themes-heading">Topics</h1>
      <p className="muted">Open a topic to explore its themes and original evidence. Failures stay visible.</p></div>
    <LoadState {...result} />
    {fallback && <><p className="notice">Topics unavailable: showing themes in softmax readout order.</p>
      <div className="card-list">{themes.map((theme) => <InsightCard key={theme.theme_id} insight={theme} meta={meta} />)}</div>
      {!themes.length && <p className="empty-state">No themes in this run.</p>}</>}
    {topics && <div className="card-list">{topics.map((topic) => <TopicCard key={topic.topic_id} topic={topic} themes={themes} meta={result.data?.meta ?? meta} />)}</div>}
    {topics?.length === 0 && <p className="empty-state">No topics in this run.</p>}
  </section>
}
