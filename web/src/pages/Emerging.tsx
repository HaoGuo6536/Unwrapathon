import { getEmerging } from '../api/client'
import type { RunMeta } from '../api/types'
import { useResource } from '../hooks/useResource'
import { InsightCard } from '../components/InsightCard'
import { LoadState } from '../components/LoadState'

const load = (signal: AbortSignal) => getEmerging(false, signal)
export function Emerging({ meta }: { meta: RunMeta | null }) {
  const result = useResource(load)
  const themes = result.data?.themes
  return <section className="page" aria-labelledby="emerging-heading">
    <h1 className="page-title" id="emerging-heading">Emerging</h1>
    <p className="page-lede">Themes taking a bigger share of reviews than they usually do.</p>
    <LoadState {...result} />
    {themes?.length === 0 && <p className="empty-state">No theme met the Emerging rule.</p>}
    <div className="card-list">{themes?.map((theme) => <InsightCard key={theme.theme_id} insight={theme} meta={result.data?.meta ?? meta} />)}</div>
  </section>
}
