import { useEffect, useState } from 'react'
import { errorMessage, getTheme, isAbortError } from '../api/client'
import { shiftingText } from '../api/drift'
import { bucketDates, bucketUnit, frozenGate, percent, recentShare } from '../api/share'
import type { LabelAttempt, RunMeta, TemporalState, Theme, ThemeLabel, TrustBreakdown, VerificationResult } from '../api/types'
import { Icon } from './Icon'
import { Meter } from './Meter'
import { QuoteList } from './QuoteList'
import { Sparkline } from './Sparkline'
import { TrustHover } from './TrustHover'
import { VerdictBadge } from './VerdictBadge'

export interface Insight {
  label: ThemeLabel | null; verification: VerificationResult | null
  theme_id?: string; state?: TemporalState | null; trust?: TrustBreakdown
  topic_id?: string; theme_ids?: string[]; bucket_counts?: Record<string, number>
  record_count?: number; label_attempts?: LabelAttempt[]; child_theme_ids?: string[]
  drift?: Theme['drift']; error?: string | null
}
export function InsightCard({ insight, meta, detail = false, kind }: { insight: Insight; meta: RunMeta | null; detail?: boolean; kind?: 'Topic' }) {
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
  const checked = insight.verification?.checked ?? 0
  const passed = insight.verification?.passed ?? 0
  const state = insight.state
  const strength = state?.s.filter(Number.isFinite) ?? []
  const recent = state ? recentShare(state) : null
  const frozen = frozenGate(meta)
  const unit = bucketUnit(state?.bucket_seconds ?? meta?.bucket_seconds)
  const latest = meta?.latest_bucket
  const counts = kind === 'Topic' && !state && insight.bucket_counts && Object.keys(insight.bucket_counts).length &&
    latest != null && Number.isInteger(latest) && latest >= 0
    ? Array.from({ length: latest + 1 }, (_, bucket) => insight.bucket_counts![String(bucket)] ?? 0) : null
  const countsLabel = 'Records per bucket (all member themes)'
  const hasMetrics = insight.record_count !== undefined || state?.emerging || state?.fading || insight.drift?.shifting
  return <article className={`insight-card ${muted ? 'is-muted' : ''}`} data-verdict={verdict}>
    <div className="card-heading">
      <div><p className="eyebrow">{kind ?? (insight.theme_id ? 'Theme' : 'Answer')}</p>
        <h2>{insight.label?.label ?? (kind === 'Topic' ? `Unlabelled topic · ${insight.topic_id}` : `Unlabelled${insight.theme_id ? ` · ${insight.theme_id}` : ' answer'}`)}</h2>
        {kind === 'Topic' && insight.theme_ids && <p className="muted">{insight.theme_ids.length} member {insight.theme_ids.length === 1 ? 'theme' : 'themes'}</p>}
      </div>
      <VerdictBadge verdict={verdict} />
    </div>
    {insight.label && <p className="summary">{insight.label.summary}</p>}
    {insight.verification && <div className="verification">
      {checked > 0 && <Meter segments={[{ value: passed, tone: verdict === 'VERIFIED' ? 'ok' : 'neutral' }, { value: checked - passed, tone: 'danger' }]} max={checked} />}
      <p className="verification-note">{insight.verification.explanation}</p>
    </div>}
    {insight.label && !insight.verification && <p className="verification-note">Not checked by the verifier.</p>}
    {!insight.label && !(kind === 'Topic' && insight.verification?.explanation) && <p className="verification-note">{insight.error ?? last?.error ??
      (last?.refusal_category ? `Provider refusal: ${last.refusal_category}` : null) ??
      (last?.verification?.explanation || historyError ||
        (attempts === undefined && insight.theme_id ? 'Loading last labelling attempt…' :
          attempts?.length ? 'Last label attempt returned no label.' : 'No label attempt recorded.'))}</p>}
    {hasMetrics && <div className="card-metrics">
      {insight.record_count !== undefined && <span className="stat"><strong>{insight.record_count.toLocaleString()}</strong> records</span>}
      {state?.emerging && <span className="tag emerging"><Icon name="trend-up" />Emerging · {(state.emerging_score + 1).toFixed(1)}× baseline</span>}
      {state?.fading && <span className="tag"><Icon name="trend-down" />Fading</span>}
      {insight.drift?.shifting && <span className="tag shifting"><Icon name="wave" />{shiftingText(insight.drift, meta)}</span>}
    </div>}
    {state && recent && <>
      <div className="history"><span className="muted">Share of reviews per {unit}
        <span className="history-legend"><span className="legend-bars">daily share</span><span className="legend-line">gated memory</span></span></span>
        <Sparkline values={state.s} bars={state.x} label={`Share of reviews per ${unit}`} format={percent}
          dates={bucketDates(state.origin, state.bucket_seconds, state.x!.length)} />
        <span className="history-latest"><strong className="num">{percent(recent.share)}</strong>of reviews · last {recent.buckets} {unit}{recent.buckets === 1 ? '' : 's'}
          <span className="history-sub">{recent.reviews != null && `${recent.reviews.toLocaleString()} ${recent.reviews === 1 ? 'review' : 'reviews'} · `}memory {percent(strength.at(-1) ?? NaN)}</span></span>
      </div>
      {frozen && <p className="history-note">Gated memory frozen in {frozen} of theme-{unit}s at this review volume, so the line under-reads. Read the bars.</p>}
    </>}
    {state && !recent && <div className="history"><span className="muted">Gated memory over time</span><Sparkline values={state.s} format={percent} />
      {strength.length > 0 && <span className="history-latest"><strong className="num">{percent(strength[strength.length - 1])}</strong>gated memory · latest</span>}</div>}
    {counts && <div className="history"><span className="muted">{countsLabel}</span><Sparkline values={counts} label={countsLabel} format={(value) => value.toLocaleString()}
      dates={bucketDates(meta?.bucket_origin, meta?.bucket_seconds, counts.length)} />
      <span className="history-latest"><strong className="num">{counts[counts.length - 1].toLocaleString()}</strong>latest bucket</span></div>}
    {insight.label && <p className="confidence">Confidence: <strong className="num">{insight.label.confidence.toFixed(2)}</strong> · model self-report</p>}
    <QuoteList label={insight.label} verification={insight.verification} />
    {(insight.trust || (insight.theme_id && !detail)) && <div className="card-bottom">
      {insight.trust && <TrustHover trust={insight.trust} meta={meta} />}
      {insight.theme_id && !detail && <a className="card-link" href={`#/themes/${encodeURIComponent(insight.theme_id)}`}>Open theme{insight.child_theme_ids?.length ? ` · ${insight.child_theme_ids.length} ${insight.child_theme_ids.length === 1 ? 'child' : 'children'}` : ''} →</a>}
    </div>}
  </article>
}
