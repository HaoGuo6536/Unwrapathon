import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, ask, errorMessage, isAbortError, ransom } from '../api/client'
import type { AskAnswer, RansomAnswer, RunMeta } from '../api/types'
import { InsightCard } from './InsightCard'
import { RansomNote } from './RansomNote'
import { answerSource } from '../presentation'

export function AskBox({ meta }: { meta: RunMeta | null }) {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState<AskAnswer | null>(null)
  const [note, setNote] = useState<RansomAnswer | null>(null)
  const [mode, setMode] = useState('normal')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])
  async function submit(event: FormEvent, lucky = false) {
    event.preventDefault()
    if (busy) return
    setError('')
    if (!question.trim() || question.length > 500) { setError('Enter a question between 1 and 500 characters.'); return }
    setBusy(true)
    setAnswer(null)
    setNote(null)
    const controller = new AbortController()
    pending.current = controller
    try {
      if (lucky || mode === 'ransom') {
        const result = await ransom(question.trim(), lucky ? 'lucky_dip' : 'live', controller.signal)
        if (!controller.signal.aborted) setNote(result)
      } else {
        const result = await ask(question.trim(), controller.signal)
        if (!controller.signal.aborted) setAnswer(result)
      }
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
    <p className="muted">Normal answers draw on passing citations. Ransom notes use verified themes' member spans; attribution does not verify the stitched meaning. Rehearsed questions work offline.</p>
    <form onSubmit={submit}>
      <fieldset className="answer-mode" disabled={busy}><legend>Answer style</legend>
        <label><input type="radio" name="answer-mode" checked={mode === 'normal'} onChange={() => setMode('normal')} /> Answer normally</label>
        <label><input type="radio" name="answer-mode" checked={mode === 'ransom'} onChange={() => setMode('ransom')} /> Ransom note</label>
      </fieldset>
      <label htmlFor="question">Your question</label>
      <div className="ask-controls"><input id="question" value={question} maxLength={500} required disabled={busy}
        onChange={(event) => setQuestion(event.target.value)} placeholder="What changed this week?" />
        <button type="submit" className="btn-primary" disabled={busy}>{busy ? 'Checking evidence…' : 'Ask'}</button></div>
      <button type="button" className="lucky-dip" disabled={busy} onClick={(event) => { void submit(event, true) }}>Lucky dip · assembled without a model</button>
    </form>
    {busy && <p role="status">Waiting for the answer…</p>}
    {error && <p role="alert" className="error">{error}</p>}
    <div className="ask-answer" aria-live="polite">{note && <RansomNote answer={note} />}{answer && <>
      <p className="answer-meta"><span className="chip"><strong>{answerSource(answer.source)}</strong></span><span>{answer.question}</span></p>
      {answer.window && <p className="muted">Window: {String(answer.window.label ?? 'filtered')}</p>}
      {answer.error && answer.label && <p className="error">{answer.error}</p>}
      <InsightCard insight={answer} meta={meta} />
      {!!answer.theme_ids.length && <p className="related">Related themes: {answer.theme_ids.map((id) => <a className="related-link" key={id} href={`#/themes/${encodeURIComponent(id)}`}>{id}</a>)}</p>}
    </>}</div>
  </section>
}
