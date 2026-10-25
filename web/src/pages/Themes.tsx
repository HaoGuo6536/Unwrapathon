import { ApiError, getTopics } from '../api/client'
import type { RunMeta, Theme } from '../api/types'
import { useResource } from '../hooks/useResource'
import { Icon } from '../components/Icon'
import { InsightCard } from '../components/InsightCard'
import { TopicList } from '../components/TopicList'
import { LoadState } from '../components/LoadState'
import { usePageEdges } from '../tab-scroll'

const loadTopics = (signal: AbortSignal) => getTopics(signal).catch((error: unknown) => {
  if (error instanceof ApiError && error.status === 404) return null
  throw error
})
// `focus` opens the deck at that topic; backToHighlights adds the way back to the card that
// linked here (the deck keeps its page while hidden, so it reopens on that card).
export function Themes({ themes, meta, deckMissing = false, focus, backToHighlights = false }: {
  themes: Theme[]; meta: RunMeta | null; deckMissing?: boolean; focus?: string; backToHighlights?: boolean
}) {
  const result = useResource(loadTopics)
  const fallback = !result.loading && !result.error && result.data === null
  const topics = result.data?.topics
  // The topic track pages itself (and hands off at its top); a plain page of themes scrolls
  // as a page, so its top edge carries back up into Unwrapped.
  usePageEdges('/topics', !topics?.length)
  return <section className="page" aria-labelledby="themes-heading">
    {backToHighlights && <nav className="back-links"><a className="back-link" href="#/unwrapped">← Back to Highlights</a></nav>}
    <h1 className="page-title" id="themes-heading">Topics</h1>
    {deckMissing && <p className="notice"><Icon name="info" />No Highlights for this dataset, so here are its topics.</p>}
    <LoadState {...result} />
    {fallback && <><p className="notice"><Icon name="info" />No topics for this dataset, so here are its themes.</p>
      <div className="card-list">{themes.map((theme) => <InsightCard key={theme.theme_id} insight={theme} meta={meta} />)}</div>
      {!themes.length && <p className="empty-state">No themes in this run.</p>}</>}
    {topics && <TopicList key={focus ?? ''} topics={topics} themes={themes} meta={result.data?.meta ?? meta} focus={focus} />}
  </section>
}
