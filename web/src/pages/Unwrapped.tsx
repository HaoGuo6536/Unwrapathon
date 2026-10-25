import { useEffect } from 'react'
import type { RunMeta } from '../api/types'
import { ApiError, getUnwrapped } from '../api/client'
import { useResource } from '../hooks/useResource'
import { LoadState } from '../components/LoadState'
import { UnwrappedDeck } from '../components/UnwrappedDeck'

const load = (signal: AbortSignal) => getUnwrapped(signal).catch((error: unknown) => {
  if (error instanceof ApiError && error.status === 404) return null
  throw error
})
export function Unwrapped({ onUnavailable, meta }: { onUnavailable: () => void; meta: RunMeta | null }) {
  const result = useResource(load)
  useEffect(() => {
    if (!result.loading && !result.error && !result.data) onUnavailable()
  }, [result.loading, result.error, result.data, onUnavailable])
  return <section className="page"><h1 className="sr-only">Highlights</h1>
    <LoadState {...result} />{result.data && <UnwrappedDeck data={result.data} meta={meta} />}</section>
}
