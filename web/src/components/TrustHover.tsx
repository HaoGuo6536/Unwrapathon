import { useId } from 'react'
import type { RunMeta, TrustBreakdown } from '../api/types'

const dimensions = ['source_reliability', 'temporal_freshness', 'corroboration', 'citation_quality', 'internal_consistency', 'provenance_integrity'] as const
export function TrustHover({ trust, meta }: { trust: TrustBreakdown; meta: RunMeta | null }) {
  const id = useId()
  const label = meta?.trust_label || 'heuristic trust (hand-set weights)'
  return <details className="trust">
    <summary aria-controls={id}>{label}: {trust.total.toFixed(3)}</summary>
    <div className="trust-panel" id={id}>
      <p>{label}</p>
      <dl>{dimensions.map((key) => <div key={key}>
        <dt>{key.replaceAll('_', ' ')}: <strong>{trust[key].toFixed(3)}</strong></dt>
        <dd>{meta?.trust_formulas[key] ?? 'Formula unavailable'}
          {meta?.trust_weights[key] !== undefined && <span> · weight {meta.trust_weights[key]}</span>}
        </dd>
      </div>)}</dl>
      <p>Total: {trust.total.toFixed(3)} · weighted mean, not a learned score.</p>
    </div>
  </details>
}
