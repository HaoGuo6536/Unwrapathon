import { useCallback, useState } from 'react'
import type { ReactNode } from 'react'
import { getSplits } from '../api/client'
import type { SplitComparison, SplitReview } from '../api/types'
import { useResource } from '../hooks/useResource'
import { LoadState } from '../components/LoadState'

// PLAN-023: compare today's length splitting with rule-based topic splitting, by eye.
const VIEWS = [['sample', '100-review sample'], ['topic', 'Every rule cut'], ['different', 'Any difference'], ['all', 'All reviews']] as const
type View = typeof VIEWS[number][0]
type Judgement = 'right' | 'wrong'
const STORE = 'unwrapathon.splitJudgements'
const percent = (part: number, whole: number) => whole ? `${Math.round(part / whole * 1000) / 10}%` : '—'

function readJudgements(): Record<string, Judgement> {
  try { return JSON.parse(localStorage.getItem(STORE) || '{}') as Record<string, Judgement> } catch { return {} }
}

export function Marked({ review }: { review: SplitReview }) {
  // Python offsets count code points; Array.from keeps emoji from shifting the markers.
  const chars = Array.from(review.text)
  const topics = new Map(review.topic_cuts.map((cut) => [cut.offset, cut.cue]))
  const length = new Set(review.length_cuts)
  const rules = new Set(review.rule_cuts)
  const offsets = [...new Set([...length, ...rules, ...topics.keys()])].sort((a, b) => a - b)
  const parts: ReactNode[] = []
  let start = 0
  for (const offset of offsets) {
    parts.push(chars.slice(start, offset).join(''))
    const cue = topics.get(offset)
    parts.push(cue !== undefined
      ? <mark key={offset} className="cut cut-topic" title={length.has(offset) ? 'Topic cut (length also cuts here)' : 'Topic cut'}>✂ {cue}</mark>
      : length.has(offset) && rules.has(offset)
        ? <span key={offset} className="cut cut-both" title="Both splitters cut here (size packing)">│</span>
        : <span key={offset} className={`cut ${length.has(offset) ? 'cut-length' : 'cut-rules'}`}
          title={length.has(offset) ? 'Only the length splitter cuts here' : 'Only the rule splitter cuts here (size packing)'}>
          │ {length.has(offset) ? 'length' : 'rules'}</span>)
    start = offset
  }
  parts.push(chars.slice(start).join(''))
  return <p className="split-text">{parts}</p>
}

function Summary({ data, judgements }: { data: SplitComparison; judgements: Record<string, Judgement> }) {
  const s = data.summary
  const sample = data.view === 'sample' ? data.reviews : []
  const judged = sample.filter((r) => judgements[r.record_id])
  const wrong = judged.filter((r) => judgements[r.record_id] === 'wrong').length
  return <dl className="split-summary">
    <div><dt>Built with</dt><dd>{data.dataset_segmenter === 'rules' ? 'Rule split' : 'Length split'}</dd></div>
    <div><dt>Reviews with a rule cut</dt><dd>{s.reviews_with_topic_cuts.toLocaleString('en-US')} of {s.reviews.toLocaleString('en-US')} ({percent(s.reviews_with_topic_cuts, s.reviews)})</dd></div>
    <div><dt>Rule cuts by cue</dt><dd>{Object.entries(s.cuts_by_cue).map(([cue, n]) => `${cue} ${n}`).join(' · ') || 'none'}</dd></div>
    <div><dt>Blocks</dt><dd>{s.blocks_length.toLocaleString('en-US')} length → {s.blocks_rules.toLocaleString('en-US')} rules</dd></div>
    {data.view === 'sample' && <div><dt>Your check</dt><dd>{judged.length} of {sample.length} judged · {wrong} wrong ({percent(wrong, judged.length)}; bar under 5%)</dd></div>}
  </dl>
}

export function Splits() {
  const [view, setView] = useState<View>('sample')
  const [judgements, setJudgements] = useState(readJudgements)
  const load = useCallback((signal: AbortSignal) => getSplits(view, signal), [view])
  const result = useResource(load)
  const judge = (id: string, value: Judgement) => setJudgements((current) => {
    const next = { ...current }
    if (next[id] === value) delete next[id]
    else next[id] = value
    try { localStorage.setItem(STORE, JSON.stringify(next)) } catch { /* Judgements still count for this visit. */ }
    return next
  })
  return <section className="page" aria-labelledby="splits-heading">
    <h1 className="page-title" id="splits-heading">Splits</h1>
    <p className="page-lede">Each review with today's length cuts and the rule-based topic cuts (PLAN-023). <mark className="cut cut-topic">✂ cue</mark> is a topic cut, <span className="cut cut-length">│ length</span> a cut only the length splitter makes.</p>
    <div className="split-views" role="group" aria-label="Which reviews">
      {VIEWS.map(([id, name]) => <button key={id} type="button" className="btn-sm" aria-pressed={view === id} onClick={() => setView(id)}>{name}</button>)}
    </div>
    <LoadState {...result} />
    {result.data && <>
      <Summary data={result.data} judgements={judgements} />
      {!result.data.reviews.length && <p className="empty-state">No reviews in this view.</p>}
      <ol className="split-list">{result.data.reviews.map((review) => <li key={review.record_id} className="split-card">
        <Marked review={review} />
        <div className="split-meta">
          <a href={`#/records/${encodeURIComponent(review.record_id)}`}>Review {review.record_id.slice(0, 8)}</a>
          <span>{review.length_cuts.length + 1} length blocks · {review.rule_cuts.length + 1} rule blocks</span>
          {review.topic_cuts.length > 0 && <span className="split-judge" role="group" aria-label="Is this topic split right?">
            {(['right', 'wrong'] as const).map((value) => <button key={value} type="button" className="btn-sm"
              aria-pressed={judgements[review.record_id] === value} onClick={() => judge(review.record_id, value)}>
              {value === 'right' ? 'Right split' : 'Wrong split'}</button>)}
          </span>}
        </div>
      </li>)}</ol>
    </>}
  </section>
}
