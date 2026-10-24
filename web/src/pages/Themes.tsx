import { ApiError, getTopics } from '../api/client'
import type { RunMeta, Theme } from '../api/types'
import { useResource } from '../hooks/useResource'
import { Icon } from '../components/Icon'
import { InsightCard } from '../components/InsightCard'
import { TopicList } from '../components/TopicList'
import { LoadState } from '../components/LoadState'

const loadTopics = (signal: AbortSignal) => getTopics(signal).catch((error: unknown) => {
  if (error instanceof ApiError && error.status === 404) return null
  throw error
})
export function Themes({ themes, meta, deckMissing = false }: { themes: Theme[]; meta: RunMeta | null; deckMissing?: boolean }) {
  const result = useResource(loadTopics)
  const fallback = !result.loading && !result.error && result.data === null
  const topics = result.data?.topics
  return <section className="page" aria-labelledby="themes-heading">
    <h1 className="page-title" id="themes-heading">Topics</h1>
    {deckMissing && <p className="notice"><Icon name="info" />No Unwrapped recap for this dataset, so here are its topics.</p>}
    <LoadState {...result} />
    {fallback && <><p className="notice"><Icon name="info" />No topics for this dataset, so here are its themes.</p>
      <div className="card-list">{themes.map((theme) => <InsightCard key={theme.theme_id} insight={theme} meta={meta} />)}</div>
      {!themes.length && <p className="empty-state">No themes in this run.</p>}</>}
    {topics && <TopicList topics={topics} themes={themes} meta={result.data?.meta ?? meta} />}
  </section>
}
