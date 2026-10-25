import type { RansomAnswer } from '../api/types'
import type { CSSProperties } from 'react'
import { useMemo } from 'react'
import { evidenceHref, fragmentStyle, humanDate, NOTE_DISCLAIMER, NO_FRAGMENTS_TEXT, shortLabel, webSource } from '../presentation'
import { useEvidenceLabels } from './EvidenceLabels'
import { VerdictBadge } from './VerdictBadge'
import { ReviewDropBox } from './ReviewDropBox'

export function RansomNote({ answer, showBadge = true, showTopics = true, presentation = 'note', play = true, active = true }: {
  answer: RansomAnswer; showBadge?: boolean; showTopics?: boolean; presentation?: 'note' | 'box'; play?: boolean; active?: boolean
}) {
  const labels = useEvidenceLabels()
  const { verification } = answer
  const empty = answer.error === 'NO_FRAGMENTS'
  const rejected = verification.verdict === 'REJECTED'
  const fragments = useMemo(() => rejected || answer.error ? [] : answer.fragments.filter((item) => !verification.failures.some(
    (failure) => failure.record_id === item.record_id && failure.quote === item.quote)), [answer.fragments, answer.error, rejected, verification.failures])
  // Each tile already links to its own review, so the deck's C8 card leaves the topic list out.
  const topics = showTopics && !!answer.topic_ids.length && <p className="related">{empty ? 'Nearest topics:' : 'Related topics:'} {answer.topic_ids.map((id) => <a className="related-link" key={id} title={labels[id] ?? id} href={evidenceHref(id, answer.theme_ids)}>{shortLabel(labels[id] ?? id)}</a>)}</p>
  if (empty) return <section className={`ransom-note${presentation === 'box' ? ' ransom-note-box is-empty' : ''}`} aria-label="Ransom answer">{presentation !== 'box' && <p className="note-question">{answer.question}</p>}<p className="ransom-fallback">{NO_FRAGMENTS_TEXT}</p>{topics}</section>
  if (presentation === 'box') return <section className={`ransom-note ransom-note-box${rejected ? ' is-muted' : ''}`} data-verdict={verification.verdict} aria-label="Ransom note">
    {(showBadge || answer.window || answer.error || topics) && <div className="note-intro">
      {showBadge && <p className="answer-meta"><VerdictBadge verdict={verification.verdict} /></p>}
      {answer.window && <p className="quiet">Window: {String(answer.window.label ?? 'filtered')}</p>}
      {answer.error && <p className="ransom-fallback">{answer.error}</p>}
      {topics}
    </div>}
    <ReviewDropBox fragments={fragments} failures={verification.failures} play={play} active={active} />
  </section>
  return <section className={`ransom-note ${rejected ? 'is-muted' : ''}`} data-verdict={verification.verdict} aria-label="Ransom note">
    <p className="note-question">{answer.question}</p>
    {showBadge && <p className="answer-meta"><VerdictBadge verdict={verification.verdict} /></p>}
    <p className="note-disclaimer">{NOTE_DISCLAIMER}</p>
    {answer.window && <p className="quiet">Window: {String(answer.window.label ?? 'filtered')}</p>}
    {answer.error && <p className="ransom-fallback">{answer.error}</p>}
    <ol className="ransom-fragments" aria-label="Review fragments in assembled order">
      {fragments.map((fragment, index) => <li key={`${index}:${fragment.record_id}`}>
        {/* A tile opens its review on the store itself. */}
        <a className="ransom-tile" style={{ ...fragmentStyle(fragment.quote), '--i': index } as CSSProperties} href={webSource(fragment.source_uri)}
          target="_blank" rel="noopener noreferrer">
          <span className="tile-quote">{fragment.quote}</span>
          <span className="sr-only"> · {humanDate(fragment.date)} · Topic: {labels[fragment.theme_id] ?? fragment.theme_id}</span>
          <span className="fragment-provenance" aria-hidden="true">{humanDate(fragment.date)} · Topic: {labels[fragment.theme_id] ?? fragment.theme_id}<br />
            {(() => { try { return new URL(fragment.source_uri).hostname } catch { return 'Source unavailable' } })()}</span>
        </a>
      </li>)}
    </ol>
    {!!verification.failures.length && <section className="ransom-failures" aria-label="Failed fragments">
      <h3>Failed fragments — not included in the note</h3>
      <ol>{verification.failures.map((failure, index) => <li key={index}><p>{failure.quote}</p>
        <p className="failure-reason">failed · <code>{failure.reason}</code></p></li>)}</ol>
    </section>}
    {topics}
  </section>
}
