import { useId } from 'react'
import type { RunMeta, TrustBreakdown } from '../api/types'
import { Icon } from './Icon'
import { Meter } from './Meter'

const dimensions = ['source_reliability', 'temporal_freshness', 'corroboration', 'citation_quality', 'internal_consistency', 'provenance_integrity'] as const
export function TrustHover({ trust, meta }: { trust: TrustBreakdown; meta: RunMeta | null }) {
  const id = useId()
  const label = meta?.trust_label || 'heuristic trust (hand-set weights)'
  return <details className="trust">
    <summary aria-controls={id}>
      <span>{label}: </span><strong className="trust-total">{trust.total.toFixed(3)}</strong>
      <Meter segments={[{ value: trust.total, tone: 'accent' }]} max={1} tone="accent" />
      <Icon name="chevron" />
    </summary>
    <div className="trust-panel" id={id}>
      <p>{label}</p>
      <dl>{dimensions.map((key) => <div key={key}>
        <dt><span className="trust-name">{key.replaceAll('_', ' ')}</span><strong className="num">{trust[key].toFixed(3)}</strong></dt>
        <dd>
          <Meter segments={[{ value: trust[key], tone: 'accent' }]} max={1} tone="accent" />
          <span>{meta?.trust_formulas[key] ?? 'Formula unavailable'}
            {meta?.trust_weights[key] !== undefined && <span> · weight {meta.trust_weights[key]}</span>}</span>
        </dd>
      </div>)}</dl>
      <p className="trust-footer">Total: {trust.total.toFixed(3)} · weighted mean, not a learned score.</p>
    </div>
  </details>
}
