import { useEffect, useState } from 'react'
import { errorMessage, getRecord, isAbortError } from '../api/client'
import type { Citation, RecordDetail, ThemeLabel, VerificationResult } from '../api/types'
import { Icon } from './Icon'
import { humanDate } from '../presentation'

// Plain-language glosses for the verifier's failure codes (SPEC-001 S8). The code itself
// is always shown; unknown codes are shown without a gloss, never dropped.
const glosses: Record<string, string> = {
  QUOTE_NOT_VERBATIM: 'Not a verbatim substring of the cited record',
  ID_NOT_IN_THEME: 'The cited record is not a member of this theme',
  ID_UNKNOWN: 'No record has this ID',
  QUOTE_TOO_SHORT: 'Shorter than the minimum quote length',
  OUTSIDE_MEMBER_SPAN: 'Outside the span of the record that belongs to this theme',
  FRAGMENT_TOO_SHORT: 'fewer than 3 words',
  NOT_WORD_ALIGNED: 'cut in the middle of a word',
}
function safeSource(uri: string): string | undefined {
  try {
    const parsed = new URL(uri)
    return parsed.protocol === 'https:' || parsed.protocol === 'http:' ? uri : undefined
  } catch { return undefined }
}
function Quote({ citation, mark, reason }: { citation: Citation; mark: string; reason?: string }) {
  const [record, setRecord] = useState<RecordDetail | null>(null)
  const [error, setError] = useState('')
  const [shown, setShown] = useState(false)
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    getRecord(citation.record_id, controller.signal).then((value) => { if (!controller.signal.aborted) { setRecord(value); setError('') } })
      .catch((err: unknown) => { if (!controller.signal.aborted && !isAbortError(err)) setError(errorMessage(err)) })
    return () => controller.abort()
  }, [citation.record_id, retry])
  const source = record && safeSource(record.source_uri)
  return <li className={`quote ${reason ? 'quote-failed' : ''}`}>
    <span className="quote-mark">{reason ? <Icon name="x-circle" /> : mark === '✓ verified' ? null : <Icon name="dot" />}{mark}</span>
    <blockquote>{citation.quote}</blockquote>
    {reason && <p className="failure-reason"><code>{reason}</code>{glosses[reason] && <span>{glosses[reason]}</span>}</p>}
    <div className="quote-actions">
      {source ? <a href={source} target="_blank" rel="noopener noreferrer">Source ↗</a> :
        <span className="muted">{record ? 'Source link unavailable' : error ? 'Record unavailable' : 'Loading source…'}</span>}
      <button type="button" className="btn-sm" aria-expanded={shown} onClick={() => setShown(!shown)}>{shown ? 'Hide record' : 'Show record'}</button>
    </div>
    {shown && <div className="record-panel">
      <p className="record-id">Record: <code>{citation.record_id}</code></p>
      {error ? <><p role="alert" className="error">{error}</p><button className="btn-sm" onClick={() => setRetry(retry + 1)}>Retry record</button></> :
        record ? <><p className="record-meta"><span className="chip">{record.source_type}</span><span>{humanDate(record.timestamp_source)}</span></p>
          <p className="raw-text">{record.content_raw}</p></> : <p role="status">Loading record…</p>}
    </div>}
  </li>
}
export function QuoteList({ label, verification, explanation }: { label: ThemeLabel | null; verification: VerificationResult | null; explanation?: string }) {
  if (!label) return null
  const failures = verification?.failures ?? []
  const isFailed = (citation: Citation) => failures.some((failure) => failure.record_id === citation.record_id && failure.quote === citation.quote)
  // Match the entire pair, never record_id alone. Failed quotes are rendered below, not dropped.
  const remaining = label.citations.filter((citation) => !isFailed(citation))
  const mark = verification?.verdict === 'VERIFIED' ? '✓ verified' : verification?.verdict === 'PARTIAL' ? 'passed' : 'not verified'
  return <section className="evidence" aria-label="Citation evidence">
    <h3>Evidence · {label.citations.length} quotes{explanation ? ` · ${explanation}` : ''}</h3>
    <ol className="quotes">
      {remaining.map((citation, i) => <Quote key={`citation-${i}`} citation={citation} mark={mark} />)}
      {failures.map((failure, i) => <Quote key={`failure-${i}`} citation={failure} mark="failed" reason={failure.reason} />)}
    </ol>
    {!label.citations.length && !failures.length && <p className="muted">No citations supplied.</p>}
  </section>
}
