import type { RunMeta, Theme, Topic } from '../api/types'
import { TopicCard } from './TopicCard'

export function TopicList({ topics, themes, meta }: { topics: Topic[]; themes: Theme[]; meta: RunMeta | null }) {
  // Topics beyond the cap stay available, collapsed, never hidden (PLAN-020 D2).
  const shown = topics.filter((topic) => !topic.set_aside)
  const others = topics.filter((topic) => topic.set_aside)
  return <>
    <div className="card-list">{shown.map((topic) => <TopicCard key={topic.topic_id} topic={topic} themes={themes} meta={meta} />)}</div>
    {!topics.length && <p className="empty-state">No topics in this run.</p>}
    {!!others.length && <details className="other-topics"><summary>Other topics ({others.length})</summary>
      <p className="muted">Smaller or unverified topics beyond the top {shown.length}.</p>
      <div className="card-list">{others.map((topic) => <TopicCard key={topic.topic_id} topic={topic} themes={themes} meta={meta} />)}</div>
    </details>}
  </>
}
