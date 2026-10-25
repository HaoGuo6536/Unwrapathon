import { useCallback, useEffect, useId, useRef, useState } from 'react'
import { getTheme } from '../api/client'
import { topicTone } from '../api/share'
import type { RunMeta, Theme, Topic } from '../api/types'
import { useResource } from '../hooks/useResource'
import { Icon } from './Icon'
import { InsightCard } from './InsightCard'
import { TopicCharts } from './TopicCharts'
import { LoadState } from './LoadState'
import { QuoteList } from './QuoteList'

const share = (value: number, total: number) => `${Math.round(value / total * 100)}%`
// One line under the review count, in the topic's tone colour: the share of rated reviews
// behind a red or green topic, or both shares for a mixed (grey) one. Screen readers also
// hear which way a red or green share points, since the colour alone carries it on screen.
function ToneNote({ counts }: { counts: NonNullable<Topic['sentiment']> }) {
  const { tone, share: majority, rated } = topicTone(counts)
  return <p className={`topic-tone tone-${tone}`}>{!rated ? 'No star ratings'
    : tone === 'mixed' ? `${share(counts.positive, rated)} positive, ${share(counts.negative, rated)} negative`
      : <>{Math.round(majority * 100)}% of rated reviews<span className="sr-only"> are {tone === 'bad' ? 'negative' : 'positive'}</span></>}</p>
}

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
// The topic's quotes in a modal popup over its page. Escape, the close button or a click on
// the backdrop closes it; quotes (and their records) load only while it is open.
function ReviewSummaries({ topic, onClose }: { topic: Topic; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null), heading = useId()
  useEffect(() => {
    const element = dialog.current
    // Test DOMs without showModal still get an open dialog.
    if (element && !element.open) { if (typeof element.showModal === 'function') element.showModal(); else element.setAttribute('open', '') }
  }, [])
  return <dialog ref={dialog} className="summaries-dialog" aria-labelledby={heading} onClose={onClose}
    onCancel={(event) => { event.preventDefault(); onClose() }}
    onClick={(event) => { if (event.target === event.currentTarget) onClose() }}>
    <div className="summaries-head">
      <div><p className="summaries-kicker">Review summaries</p><h2 id={heading}>{topic.label?.label ?? topic.topic_id}</h2></div>
      <button type="button" className="btn-sm" onClick={onClose} autoFocus>Close</button>
    </div>
    <div className="topic-quotes"><QuoteList label={topic.label} verification={topic.verification} /></div>
  </dialog>
}

// A topic of one theme offers no member disclosure, since that theme is the topic itself.
// With daily counts it carries chart panels. `paged` (the Topics page, one topic per screen)
// keeps the quotes and member cards off the page; "Show review summaries" opens the quotes
// in a popup. The member cards stay on the topic's own evidence page.
export function TopicCard({ topic, themes, meta, paged = false }: { topic: Topic; themes: Theme[]; meta: RunMeta | null; paged?: boolean }) {
  const [opened, setOpened] = useState(false)
  const [summaries, setSummaries] = useState(false)
  // Closing the popup hands focus back to the button that opened it, once the modal is gone
  // (while it is open the rest of the page is inert and cannot take focus).
  const opener = useRef<HTMLButtonElement>(null), wasOpen = useRef(false)
  const closeSummaries = useCallback(() => setSummaries(false), [])
  useEffect(() => {
    if (wasOpen.current && !summaries) opener.current?.focus()
    wasOpen.current = summaries
  }, [summaries])
  const daily = !!topic.state?.n?.length
  const citations = (topic.label?.citations.length ?? 0) + (topic.verification?.failures.length ?? 0)
  const control = paged ? <>
    {topic.sentiment && <ToneNote counts={topic.sentiment} />}
    {citations > 0 && <button ref={opener} type="button" className="summaries-open" aria-haspopup="dialog" aria-expanded={summaries} onClick={() => setSummaries(true)}>
      <Icon name="quote" size={20} />Show review summaries
    </button>}
  </> : undefined
  return <section className="topic-card">
    <InsightCard insight={topic} meta={meta} kind="Topic" quotes={!paged} charts={daily ? <TopicCharts topic={topic} /> : undefined} control={control} />
    {summaries && <ReviewSummaries topic={topic} onClose={closeSummaries} />}
    {!paged && topic.theme_ids.length > 1 && <details className="member-disclosure" onToggle={(event) => { if (event.currentTarget.open) setOpened(true) }}>
      <summary><Icon name="chevron" />{topic.theme_ids.length} member themes · open cards</summary>
      {opened && <Members topic={topic} themes={themes} meta={meta} />}
    </details>}
  </section>
}
