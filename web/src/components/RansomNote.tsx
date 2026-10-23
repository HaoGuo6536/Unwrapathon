import type { RansomAnswer } from '../api/types'
import { answerSource, evidenceHref, fragmentFailure, fragmentStyle, humanDate, NOTE_DISCLAIMER, NO_FRAGMENTS_TEXT, shortLabel } from '../presentation'
import { useEvidenceLabels } from './EvidenceLabels'
import { VerdictBadge } from './VerdictBadge'

export function RansomNote({ answer, showBadge = true }: { answer: RansomAnswer; showBadge?: boolean }) {
  const labels = useEvidenceLabels()
  const { verification } = answer
  const empty = answer.error === 'NO_FRAGMENTS'
  const topics = !!answer.topic_ids.length && <p className="related">{empty ? 'Nearest topics:' : 'Related topics:'} {answer.topic_ids.map((id) => <a className="related-link" key={id} title={labels[id] ?? id} href={evidenceHref(id, answer.theme_ids)}>{shortLabel(labels[id] ?? id)}</a>)}</p>
  if (empty) return <section className="ransom-note" aria-label="Ransom answer"><p className="note-question">{answer.question}</p><p className="ransom-fallback">{NO_FRAGMENTS_TEXT}</p>{topics}</section>
  const rejected = verification.verdict === 'REJECTED'
  const fragments = rejected || answer.error ? [] : answer.fragments.filter((item) => !verification.failures.some(
    (failure) => failure.record_id === item.record_id && failure.quote === item.quote))
  const mark = verification.verdict === 'VERIFIED' ? '✓ verified' : 'passed'
  return <section className={`ransom-note ${rejected ? 'is-muted' : ''}`} data-verdict={verification.verdict} aria-label="Ransom note">
    <p className="note-question">{answer.question}</p>
    <p className="answer-meta">{showBadge && <VerdictBadge verdict={verification.verdict} />}<span>{answerSource(answer.source)}</span></p>
    <p className="note-disclaimer">{NOTE_DISCLAIMER}</p>
    {answer.window && <p className="muted">Window: {String(answer.window.label ?? 'filtered')}</p>}
    {answer.error && <p className="ransom-fallback">{answer.error}</p>}
    <p className="verification-note">{verification.passed}/{verification.checked} fragments passed</p>
    <ol className="ransom-fragments" aria-label="Review fragments in assembled order">
      {fragments.map((fragment, index) => <li key={`${index}:${fragment.record_id}`}>
        <a className="ransom-tile" style={fragmentStyle(fragment.quote)} href={`#/records/${encodeURIComponent(fragment.record_id)}`}>
          <span className="tile-quote">{fragment.quote}</span>
          <span className="sr-only"> · {humanDate(fragment.date)} · Topic: {labels[fragment.theme_id] ?? fragment.theme_id}</span>
          <span className="fragment-provenance" aria-hidden="true">{mark} · {humanDate(fragment.date)} · Topic: {labels[fragment.theme_id] ?? fragment.theme_id}<br />
            {(() => { try { return new URL(fragment.source_uri).hostname } catch { return 'Source unavailable' } })()}</span>
        </a>
      </li>)}
    </ol>
    {!!verification.failures.length && <section className="ransom-failures" aria-label="Failed fragments">
      <h3>Failed fragments — not included in the note</h3>
      <ol>{verification.failures.map((failure, index) => <li key={index}><p>{failure.quote}</p>
        <p>Record: {failure.record_id} · failed · <span title={failure.reason}>{fragmentFailure(failure.reason)}</span> <small>{failure.reason}</small></p></li>)}</ol>
    </section>}
    {topics}
  </section>
}
