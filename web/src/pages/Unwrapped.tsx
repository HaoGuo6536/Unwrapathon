import { useEffect } from 'react'
import { ApiError, getUnwrapped } from '../api/client'
import { useResource } from '../hooks/useResource'
import { LoadState } from '../components/LoadState'
import { UnwrappedDeck } from '../components/UnwrappedDeck'

const load = (signal: AbortSignal) => getUnwrapped(signal).catch((error: unknown) => {
  if (error instanceof ApiError && error.status === 404) return null
  throw error
})
export function Unwrapped({ onFallbacks, onUnavailable }: { onFallbacks: (messages: string[]) => void; onUnavailable: () => void }) {
  const result = useResource(load)
  useEffect(() => {
    if (result.loading || result.error) return
    if (result.data) onFallbacks(result.data.fallbacks)
    else onUnavailable()
  }, [result.loading, result.error, result.data, onFallbacks, onUnavailable])
  return <section><div className="page-heading"><p className="eyebrow">A recap, with receipts</p><h1>Unwrapped</h1>
    <p className="muted">Real reviews. The actual window. Every quote checked against its own evidence.</p></div>
    <LoadState {...result} />{result.data && <UnwrappedDeck data={result.data} />}</section>
}
