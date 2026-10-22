import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, ask, errorMessage, isAbortError } from '../api/client'
import type { AskAnswer, RunMeta } from '../api/types'
import { InsightCard } from './InsightCard'

export function AskBox({ meta }: { meta: RunMeta | null }) {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState<AskAnswer | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    setError('')
    if (!question.trim() || question.length > 500) { setError('Enter a question between 1 and 500 characters.'); return }
    setBusy(true)
    setAnswer(null)
    const controller = new AbortController()
    pending.current = controller
    try {
      const result = await ask(question.trim(), controller.signal)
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
    <p className="eyebrow">Question box</p>
    <h2 id="ask-heading">Ask the evidence</h2>
    <p className="muted">Answers draw only on records behind passing citations, and their quotes go through the same verifier. Rehearsed questions work offline.</p>
    <form onSubmit={submit}>
      <label htmlFor="question">Your question</label>
      <div className="ask-controls"><input id="question" value={question} maxLength={500} required disabled={busy}
        onChange={(event) => setQuestion(event.target.value)} placeholder="What changed this week?" />
        <button type="submit" className="btn-primary" disabled={busy}>{busy ? 'Checking evidence…' : 'Ask'}</button></div>
    </form>
    {busy && <p role="status">Waiting for the answer…</p>}
    {error && <p role="alert" className="error">{error}</p>}
    <div className="ask-answer" aria-live="polite">{answer && <>
      <p className="answer-meta"><span className="chip">Source: <strong>{answer.source}</strong></span><span>{answer.question}</span></p>
      {answer.window && <p className="muted">Window: {String(answer.window.label ?? 'filtered')}</p>}
      {answer.error && answer.label && <p className="error">{answer.error}</p>}
      <InsightCard insight={answer} meta={meta} />
      {!!answer.theme_ids.length && <p className="related">Related themes: {answer.theme_ids.map((id) => <a className="related-link" key={id} href={`#/themes/${encodeURIComponent(id)}`}>{id}</a>)}</p>}
    </>}</div>
  </section>
}
