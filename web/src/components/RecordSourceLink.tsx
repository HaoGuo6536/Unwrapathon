import { useCallback } from 'react'
import { getRecord } from '../api/client'
import { useResource } from '../hooks/useResource'
import { webSource } from '../presentation'

// A link straight to a review on its store, for evidence that carries only the record's ID:
// the record is looked up for its source address first.
export function RecordSourceLink({ id, children }: { id: string; children: string }) {
  const load = useCallback((signal: AbortSignal) => getRecord(id, signal), [id])
  const result = useResource(load)
  const href = webSource(result.data?.source_uri)
  return href ? <a href={href} target="_blank" rel="noopener noreferrer">{children} ↗</a>
    : <span className="quiet">{result.loading ? 'Loading source…' : 'Source link unavailable'}</span>
}
