import { Icon } from './Icon'
import type { IconName } from './Icon'

// Verdict strings come from the verifier (S8). A VERIFIED card carries no stamp (2026-10-24,
// at the session user's request): only the exceptions are flagged, so anything not fully
// checked still says so.
const badges: Record<string, { icon: IconName; text: string }> = {
  PARTIAL: { icon: 'half-circle', text: 'Partial' },
  REJECTED: { icon: 'x-circle', text: 'Rejected' },
  UNCHECKED: { icon: 'dash-circle', text: 'Not checked' },
  UNLABELLED: { icon: 'dash-circle', text: 'Unlabelled' },
}
export function VerdictBadge({ verdict }: { verdict: string }) {
  if (verdict === 'VERIFIED') return null
  const badge = badges[verdict] ?? { icon: 'dash-circle', text: verdict }
  return <span className={`verdict verdict-${verdict.toLowerCase()}`}><Icon name={badge.icon} />{badge.text}</span>
}
