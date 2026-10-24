import { useCallback, useState } from 'react'
import { getTheme } from '../api/client'
import type { RunMeta, Theme, Topic } from '../api/types'
import { useResource } from '../hooks/useResource'
import { Icon } from './Icon'
import { InsightCard } from './InsightCard'
import { LoadState } from './LoadState'

function Members({ topic, themes, meta }: { topic: Topic; themes: Theme[]; meta: RunMeta | null }) {
  const load = useCallback((signal: AbortSignal) => Promise.all(topic.theme_ids.map((id) => {
    const summary = themes.find((theme) => theme.theme_id === id)
    return summary ? Promise.resolve(summary) : getTheme(id, signal)
  })), [topic.theme_ids, themes])
  const result = useResource(load)
  return <div className="topic-members">
    <p className="sr-only">Member themes · server order</p>
    <LoadState {...result} />
    {result.data && result.data.map((theme) => <InsightCard key={theme.theme_id} insight={theme} meta={meta} />)}
  </div>
}
export function TopicCard({ topic, themes, meta }: { topic: Topic; themes: Theme[]; meta: RunMeta | null }) {
  const [opened, setOpened] = useState(false)
  return <section className="topic-card">
    <InsightCard insight={topic} meta={meta} kind="Topic" />
    <details className="member-disclosure" onToggle={(event) => { if (event.currentTarget.open) setOpened(true) }}>
      <summary><Icon name="chevron" />{topic.theme_ids.length} member {topic.theme_ids.length === 1 ? 'theme' : 'themes'} · open cards</summary>
      {opened && <Members topic={topic} themes={themes} meta={meta} />}
    </details>
  </section>
}
