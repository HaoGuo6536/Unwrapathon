import { useEffect, useState } from 'react'
import { errorMessage, getTheme, isAbortError } from '../api/client'
import { shiftingText } from '../api/drift'
import type { LabelAttempt, RunMeta, TemporalState, Theme, ThemeLabel, TrustBreakdown, VerificationResult } from '../api/types'
import { QuoteList } from './QuoteList'
import { Sparkline } from './Sparkline'
import { TrustHover } from './TrustHover'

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
  const state = insight.state
  const latest = meta?.latest_bucket
  const counts = kind === 'Topic' && !state && insight.bucket_counts && Object.keys(insight.bucket_counts).length &&
    latest != null && Number.isInteger(latest) && latest >= 0
    ? Array.from({ length: latest + 1 }, (_, bucket) => insight.bucket_counts![String(bucket)] ?? 0) : null
  const countsLabel = 'Records per bucket (all member themes)'
  return <article className={`insight-card ${muted ? 'is-muted' : ''}`} data-verdict={insight.label ? insight.verification?.verdict ?? 'UNCHECKED' : 'UNLABELLED'}>
    <div className="card-heading">
      <div><p className="eyebrow">{kind ?? (insight.theme_id ? 'Theme' : 'Answer')}</p>
        <h2>{insight.label?.label ?? (kind === 'Topic' ? `Unlabelled topic · ${insight.topic_id}` : `Unlabelled${insight.theme_id ? ` · ${insight.theme_id}` : ' answer'}`)}</h2>
        {kind === 'Topic' && insight.theme_ids && <p className="muted">{insight.theme_ids.length} member {insight.theme_ids.length === 1 ? 'theme' : 'themes'}</p>}
      </div>
      <span className={`verdict verdict-${insight.verification?.verdict.toLowerCase() ?? (insight.label ? 'unchecked' : 'unlabelled')}`}>{insight.label ? insight.verification?.verdict ?? 'UNCHECKED' : 'UNLABELLED'}</span>
    </div>
    {insight.label && <p>{insight.label.summary}</p>}
    {insight.verification && <p className="verification-note">{insight.verification.explanation}</p>}
    {insight.label && !insight.verification && <p className="verification-note">Not checked by the verifier.</p>}
    {!insight.label && !(kind === 'Topic' && insight.verification?.explanation) && <p className="verification-note">{insight.error ?? last?.error ??
      (last?.refusal_category ? `Provider refusal: ${last.refusal_category}` : null) ??
      (last?.verification?.explanation || historyError ||
        (attempts === undefined && insight.theme_id ? 'Loading last labelling attempt…' :
          attempts?.length ? 'Last label attempt returned no label.' : 'No label attempt recorded.'))}</p>}
    <div className="card-metrics">
      {insight.record_count !== undefined && <span><strong>{insight.record_count.toLocaleString()}</strong> records</span>}
      {state?.emerging && <span className="tag emerging">Emerging · {(state.emerging_score + 1).toFixed(1)}× baseline</span>}
      {state?.fading && <span className="tag">Fading</span>}
      {insight.drift?.shifting && <span className="tag">{shiftingText(insight.drift, meta)}</span>}
    </div>
    {state && <div className="history"><span className="muted">Strength over time</span><Sparkline values={state.s} /></div>}
    {counts && <div className="history"><span className="muted">{countsLabel}</span><Sparkline values={counts} label={countsLabel} /></div>}
    {insight.label && <p className="muted">Confidence: {insight.label.confidence.toFixed(2)} · model self-report</p>}
    <QuoteList label={insight.label} verification={insight.verification} />
    <div className="card-bottom">
      {insight.trust && <TrustHover trust={insight.trust} meta={meta} />}
      {insight.theme_id && !detail && <a href={`#/themes/${encodeURIComponent(insight.theme_id)}`}>Open theme{insight.child_theme_ids?.length ? ` · ${insight.child_theme_ids.length} ${insight.child_theme_ids.length === 1 ? 'child' : 'children'}` : ''} →</a>}
    </div>
  </article>
}
