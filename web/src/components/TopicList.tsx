import type { RunMeta, Theme, Topic } from '../api/types'
import { TopicCard } from './TopicCard'

export function TopicList({ topics, themes, meta }: { topics: Topic[]; themes: Theme[]; meta: RunMeta | null }) {
  return <>
    <div className="card-list">{topics.map((topic) => <TopicCard key={topic.topic_id} topic={topic} themes={themes} meta={meta} />)}</div>
    {!topics.length && <p className="empty-state">No topics in this run.</p>}
  </>
}
