import { getEmerging } from '../api/client'
import type { RunMeta } from '../api/types'
import { useResource } from '../hooks/useResource'
import { InsightCard } from '../components/InsightCard'
import { LoadState } from '../components/LoadState'

const load = (signal: AbortSignal) => getEmerging(false, signal)
export function Emerging({ meta }: { meta: RunMeta | null }) {
  const result = useResource(load)
  const themes = result.data?.themes
  return <section aria-labelledby="emerging-heading">
    <div className="page-heading"><p className="eyebrow">Newly rising</p><h1 id="emerging-heading">Emerging</h1>
      <p className="muted">Themes whose current-bucket share has outrun their decayed baseline, ranked by emergence score e rather than size. The badge reports (e + 1)× baseline.</p></div>
    <LoadState {...result} />
    {themes?.length === 0 && <p className="empty-state">No theme met the Emerging rule.</p>}
    <div className="card-list">{themes?.map((theme) => <InsightCard key={theme.theme_id} insight={theme} meta={result.data?.meta ?? meta} />)}</div>
  </section>
}
