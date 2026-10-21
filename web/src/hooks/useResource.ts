import { useEffect, useState } from 'react'
import { errorMessage, isAbortError } from '../api/client'

export function useResource<T>(load: (signal: AbortSignal) => Promise<T>) {
  const [generation, setGeneration] = useState(0)
  const [result, setResult] = useState<{ load: typeof load; generation: number; data: T | null; error: string } | null>(null)
  useEffect(() => {
    const controller = new AbortController()
    load(controller.signal).then((data) => { if (!controller.signal.aborted) setResult({ load, generation, data, error: '' }) })
      .catch((err: unknown) => { if (!controller.signal.aborted && !isAbortError(err)) setResult({ load, generation, data: null, error: errorMessage(err) }) })
    return () => controller.abort()
  }, [load, generation])
  // Derive loading from request identity, so retries cannot flash stale data or errors.
  const current = result?.load === load && result.generation === generation ? result : null
  return { data: current?.data ?? null, error: current?.error ?? '', loading: current === null,
    retry: () => setGeneration((value) => value + 1) }
}
