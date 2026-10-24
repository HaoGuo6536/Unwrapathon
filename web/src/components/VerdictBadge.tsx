import { Icon } from './Icon'
import type { IconName } from './Icon'

// Verdict strings come from the verifier (S8); only VERIFIED gets the check mark.
const badges: Record<string, { icon: IconName; text: string }> = {
  VERIFIED: { icon: 'check-circle', text: 'Verified' },
  PARTIAL: { icon: 'half-circle', text: 'Partial' },
  REJECTED: { icon: 'x-circle', text: 'Rejected' },
  UNCHECKED: { icon: 'dash-circle', text: 'Not checked' },
  UNLABELLED: { icon: 'dash-circle', text: 'Unlabelled' },
}
export function VerdictBadge({ verdict }: { verdict: string }) {
  const badge = badges[verdict] ?? { icon: 'dash-circle', text: verdict }
  return <span className={`verdict verdict-${verdict.toLowerCase()}`}><Icon name={badge.icon} />{badge.text}</span>
}
