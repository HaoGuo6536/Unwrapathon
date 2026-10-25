import { useEffect, useState } from 'react'
import { errorMessage, getRecord, isAbortError } from '../api/client'
import type { Citation, RecordDetail, ThemeLabel, VerificationResult } from '../api/types'
import { Icon } from './Icon'
import { humanDate } from '../presentation'

function safeSource(uri: string): string | undefined {
  try {
    const parsed = new URL(uri)
    return parsed.protocol === 'https:' || parsed.protocol === 'http:' ? uri : undefined
  } catch { return undefined }
}
// The verifier's failure code is always shown on a failed quote; unknown codes are never dropped.
// The full review starts collapsed under its quote unless `open` (the Unwrapped deck) says otherwise.
function Quote({ citation, mark, reason, open }: { citation: Citation; mark: string; reason?: string; open: boolean }) {
  const [record, setRecord] = useState<RecordDetail | null>(null)
  const [error, setError] = useState('')
  const [shown, setShown] = useState(open)
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    getRecord(citation.record_id, controller.signal).then((value) => { if (!controller.signal.aborted) { setRecord(value); setError('') } })
      .catch((err: unknown) => { if (!controller.signal.aborted && !isAbortError(err)) setError(errorMessage(err)) })
    return () => controller.abort()
  }, [citation.record_id, retry])
  const source = record && safeSource(record.source_uri)
  const sourceLink = source ? <a href={source} target="_blank" rel="noopener noreferrer">Source ↗</a> :
    <span className="quiet">{record ? 'Source link unavailable' : error ? 'Record unavailable' : 'Loading source…'}</span>
  return <li className={`quote ${reason ? 'quote-failed' : ''}`}>
    {mark && <span className="quote-mark"><Icon name={reason ? 'x-circle' : 'dot'} />{mark}</span>}
    <blockquote>{citation.quote}</blockquote>
    {reason && <p className="failure-reason"><code>{reason}</code></p>}
    {/* Open (the deck): the review always shows, with its source under it and no toggle. */}
    {!open && <div className="quote-actions">
      {sourceLink}
      <button type="button" className="btn-link" aria-expanded={shown} onClick={() => setShown(!shown)}>{shown ? 'Hide record' : 'Show record'}</button>
    </div>}
    {shown && <div className="record-panel" tabIndex={0} role="region" aria-label="Original review">
      {error ? <><p role="alert" className="error">{error}</p><button className="btn-sm" onClick={() => setRetry(retry + 1)}>Retry record</button></> :
        record ? <><p className="record-meta">{humanDate(record.timestamp_source)}</p>
          <p className="raw-text">{record.content_raw}</p></> : <p role="status">Loading record…</p>}
    </div>}
    {open && <div className="quote-actions">{sourceLink}</div>}
  </li>
}
export function QuoteList({ label, verification, recordsOpen = false }: { label: ThemeLabel | null; verification: VerificationResult | null; recordsOpen?: boolean }) {
  if (!label) return null
  const failures = verification?.failures ?? []
  const isFailed = (citation: Citation) => failures.some((failure) => failure.record_id === citation.record_id && failure.quote === citation.quote)
  // Match the entire pair, never record_id alone. Failed quotes are rendered below, not dropped.
  const remaining = label.citations.filter((citation) => !isFailed(citation))
  // Quotes that passed carry no mark; only quotes that failed or were never checked say so.
  const mark = verification?.verdict === 'VERIFIED' || verification?.verdict === 'PARTIAL' ? '' : 'not verified'
  return <section className="evidence" aria-label="Citation evidence">
    <ol className="quotes">
      {remaining.map((citation, i) => <Quote key={`citation-${i}`} citation={citation} mark={mark} open={recordsOpen} />)}
      {failures.map((failure, i) => <Quote key={`failure-${i}`} citation={failure} mark="failed" reason={failure.reason} open={recordsOpen} />)}
    </ol>
    {!label.citations.length && !failures.length && <p className="quiet">No citations supplied.</p>}
  </section>
}
