import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { errorMessage, getTheme, isAbortError } from '../api/client'
import { shiftingText } from '../api/drift'
import { bucketDates, bucketLabel, bucketUnit, percent, recentShare, rollingMean, RECENT_BUCKETS } from '../api/share'
import type { LabelAttempt, RunMeta, TemporalState, Theme, ThemeLabel, TrustBreakdown, VerificationResult } from '../api/types'
import { CountUp } from './CountUp'
import { Icon } from './Icon'
import { QuoteList } from './QuoteList'
import { Sparkline } from './Sparkline'
import { VerdictBadge } from './VerdictBadge'

export interface Insight {
  label: ThemeLabel | null; verification: VerificationResult | null
  theme_id?: string; state?: TemporalState | null; trust?: TrustBreakdown
  topic_id?: string; theme_ids?: string[]; bucket_counts?: Record<string, number>
  record_count?: number; label_attempts?: LabelAttempt[]; child_theme_ids?: string[]
  drift?: Theme['drift']; error?: string | null
}
const count = (value: number) => Math.round(value).toLocaleString()
const sum = (values: number[]) => values.reduce((total, value) => total + (Number.isFinite(value) ? value : 0), 0)
// `charts` (the Topics page) replaces the aside's sparkline with a row of panels under the
// summary; `quotes={false}` leaves the citations out (the page shows them in that row on
// request), and `control` closes the aside (the page's review-summaries switch).
export function InsightCard({ insight, meta, detail = false, kind, charts, quotes = true, control }: {
  insight: Insight; meta: RunMeta | null; detail?: boolean; kind?: 'Topic'; charts?: ReactNode; quotes?: boolean; control?: ReactNode
}) {
  const [history, setHistory] = useState<LabelAttempt[] | undefined>(insight.label_attempts)
  const [historyError, setHistoryError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    if (insight.theme_id && !insight.label && insight.label_attempts === undefined) {
      getTheme(insight.theme_id, controller.signal).then((theme) => { if (!controller.signal.aborted) setHistory(theme.label_attempts ?? []) })
        .catch((err: unknown) => { if (!controller.signal.aborted && !isAbortError(err)) setHistoryError(errorMessage(err)) })
    }
    return () => controller.abort()
  }, [insight.theme_id, insight.label, insight.label_attempts])
  const attempts = insight.label_attempts ?? history
  const last = attempts?.at(-1)
  const muted = !insight.label || !['VERIFIED', 'PARTIAL'].includes(insight.verification?.verdict ?? '')
  const verdict = insight.label ? insight.verification?.verdict ?? 'UNCHECKED' : 'UNLABELLED'
  const state = insight.state
  const strength = state?.s.filter(Number.isFinite) ?? []
  const recent = state ? recentShare(state) : null
  const unit = bucketUnit(state?.bucket_seconds ?? meta?.bucket_seconds)
  const latest = meta?.latest_bucket
  const counts = kind === 'Topic' && !state && insight.bucket_counts && Object.keys(insight.bucket_counts).length &&
    latest != null && Number.isInteger(latest) && latest >= 0
    ? Array.from({ length: latest + 1 }, (_, bucket) => insight.bucket_counts![String(bucket)] ?? 0) : null
  const countsLabel = 'Records per bucket (all member themes)'
  // Daily review counts, when the server sends them, chart the topic's actual volume.
  const daily = state?.n?.length ? state.n : null
  const reviews = insight.record_count === undefined && (daily ?? counts) ? sum(daily ?? counts!) : undefined
  const hasTags = state?.emerging || state?.fading || insight.drift?.shifting
  const hasAside = insight.record_count !== undefined || reviews !== undefined || hasTags || !!state || !!counts || !!control
  return <article className={`insight-card ${muted ? 'is-muted' : ''}`} data-verdict={verdict}>
    <div className="card-heading">
      <VerdictBadge verdict={verdict} />
      <h2>{insight.label?.label ?? (kind === 'Topic' ? `Unlabelled topic · ${insight.topic_id}` : `Unlabelled${insight.theme_id ? ` · ${insight.theme_id}` : ' answer'}`)}</h2>
    </div>
    {insight.label && <p className="summary">{insight.label.summary}</p>}
    {!insight.label && !(kind === 'Topic' && insight.verification?.explanation) && <p className="card-note">{insight.error ?? last?.error ??
      (last?.refusal_category ? `Provider refusal: ${last.refusal_category}` : null) ??
      (last?.verification?.explanation || historyError ||
        (attempts === undefined && insight.theme_id ? 'Loading last labelling attempt…' :
          attempts?.length ? 'Last label attempt returned no label.' : 'No label attempt recorded.'))}</p>}
    {!insight.label && kind === 'Topic' && insight.verification?.explanation && <p className="card-note">{insight.verification.explanation}</p>}
    {hasAside && <div className="card-aside">
      {insight.record_count !== undefined && <p className="stat"><strong><CountUp value={insight.record_count} format={count} /></strong> records</p>}
      {reviews !== undefined && <p className="stat"><strong><CountUp value={reviews} format={count} /></strong> {reviews === 1 ? 'review' : 'reviews'}</p>}
      {hasTags && <div className="card-metrics">
        {state?.emerging && <span className="tag emerging"><Icon name="trend-up" />Emerging · {(state.emerging_score + 1).toFixed(1)}× baseline</span>}
        {state?.fading && <span className="tag"><Icon name="trend-down" />Fading</span>}
        {insight.drift?.shifting && <span className="tag shifting"><Icon name="wave" />{shiftingText(insight.drift, meta)}</span>}
      </div>}
      {!charts && state && recent && daily && recent.reviews != null && <div className="history">
        <span className="history-latest"><strong className="num">{count(recent.reviews)}</strong>{recent.reviews === 1 ? 'review' : 'reviews'} · last {recent.buckets} {unit}{recent.buckets === 1 ? '' : 's'}</span>
        <Sparkline values={rollingMean(daily)} bars={daily} label={`Reviews per ${unit}`} format={count} recent={RECENT_BUCKETS}
          series={{ bars: `the reviews each ${unit}`, line: `the ${RECENT_BUCKETS}-${unit} average`, latestBar: 'latest count', latestLine: 'latest average' }}
          dates={bucketDates(state.origin, state.bucket_seconds, daily.length)} labelAt={bucketLabel(state.origin, state.bucket_seconds)} />
      </div>}
      {!charts && state && recent && !(daily && recent.reviews != null) && <div className="history">
        <span className="history-latest"><strong className="num">{percent(recent.share)}</strong>of reviews · last {recent.buckets} {unit}{recent.buckets === 1 ? '' : 's'}</span>
        <Sparkline values={state.s} bars={state.x} label={`Share of reviews per ${unit}`} format={percent} recent={RECENT_BUCKETS}
          dates={bucketDates(state.origin, state.bucket_seconds, state.x!.length)} labelAt={bucketLabel(state.origin, state.bucket_seconds)} />
      </div>}
      {state && !recent && <div className="history"><span className="history-label">Smoothed share over time</span>
        {strength.length > 0 && <span className="history-latest"><strong className="num">{percent(strength[strength.length - 1])}</strong>smoothed share · latest</span>}
        <Sparkline values={state.s} format={percent} labelAt={bucketLabel(state.origin, state.bucket_seconds)} /></div>}
      {counts && <div className="history"><span className="history-label">{countsLabel}</span>
        <span className="history-latest"><strong className="num">{counts[counts.length - 1].toLocaleString()}</strong>latest bucket</span>
        <Sparkline values={counts} label={countsLabel} format={(value) => value.toLocaleString()}
          dates={bucketDates(meta?.bucket_origin, meta?.bucket_seconds, counts.length)} labelAt={bucketLabel(meta?.bucket_origin, meta?.bucket_seconds)} /></div>}
      {control}
    </div>}
    {charts}
    {quotes && <QuoteList label={insight.label} verification={insight.verification} />}
    {insight.theme_id && !detail && <div className="card-bottom">
      <a className="card-link" href={`#/themes/${encodeURIComponent(insight.theme_id)}`}>Open theme{insight.child_theme_ids?.length ? ` · ${insight.child_theme_ids.length} ${insight.child_theme_ids.length === 1 ? 'child' : 'children'}` : ''} →</a>
    </div>}
  </article>
}
