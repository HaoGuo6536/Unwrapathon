import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, ask, errorMessage, isAbortError } from '../api/client'
import type { AskAnswer, RunMeta } from '../api/types'
import { InsightCard } from './InsightCard'
import { shortLabel } from '../presentation'
import { useEvidenceLabels } from './EvidenceLabels'

// Questions a click asks straight away; any dataset can answer them from its own reviews.
const EXAMPLE_QUESTIONS = ['What changed this week?', 'What do people complain about most?',
  'What do people love about it?', 'Are there bugs or crashes?', 'How do people feel about the price?']

export function AskBox({ meta }: { meta: RunMeta | null }) {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState<AskAnswer | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const labels = useEvidenceLabels()
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])
  async function submit(event: FormEvent | null, text = question) {
    event?.preventDefault()
    if (busy) return
    setError('')
    if (!text.trim() || text.length > 500) { setError('Enter a question between 1 and 500 characters.'); return }
    setBusy(true)
    setAnswer(null)
    const controller = new AbortController()
    pending.current = controller
    try {
      const result = await ask(text.trim(), controller.signal)
      if (!controller.signal.aborted) setAnswer(result)
    }
    catch (err) {
      if (controller.signal.aborted || isAbortError(err)) return
      if (err instanceof ApiError && err.status === 503) setError(err.error || 'live questions need the network; try a rehearsed question')
      else if (err instanceof ApiError && err.status === 422) setError(`Question validation failed: ${err.error || 'enter a question between 1 and 500 characters.'}`)
      else setError(errorMessage(err))
    } finally { if (!controller.signal.aborted) setBusy(false) }
  }
  return <section className="ask-box" aria-labelledby="ask-heading">
    <h2 id="ask-heading">Ask the reviews</h2>
    <form onSubmit={submit}>
      <p className="ask-examples-label" id="ask-examples-label">Try asking</p>
      <ul className="ask-examples" aria-labelledby="ask-examples-label">
        {EXAMPLE_QUESTIONS.map((text) => <li key={text}><button type="button" disabled={busy} onClick={() => { setQuestion(text); void submit(null, text) }}>{text}</button></li>)}
      </ul>
      <label htmlFor="question">Your question</label>
      <div className="ask-controls"><input id="question" value={question} maxLength={500} required disabled={busy}
        onChange={(event) => setQuestion(event.target.value)} placeholder="What changed this week?" />
        <button type="submit" className="btn-primary" disabled={busy}>{busy ? 'Checking evidence…' : 'Ask'}</button></div>
    </form>
    {busy && <p role="status">Waiting for the answer…</p>}
    {error && <p role="alert" className="error">{error}</p>}
    <div className="ask-answer" aria-live="polite">{answer && <>
      <p className="answer-meta">{answer.question}</p>
      {answer.window && <p className="quiet">Window: {String(answer.window.label ?? 'filtered')}</p>}
      {answer.error && answer.label && <p className="error">{answer.error}</p>}
      <InsightCard insight={answer} meta={meta} />
      {!!answer.theme_ids.length && <p className="related">Related themes: {answer.theme_ids.map((id) => <a className="related-link" key={id} title={labels[id] ?? id} href={`#/themes/${encodeURIComponent(id)}`}>{shortLabel(labels[id] ?? id)}</a>)}</p>}
    </>}</div>
  </section>
}
