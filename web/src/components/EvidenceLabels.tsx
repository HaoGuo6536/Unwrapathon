import { createContext, useContext } from 'react'
import type { ReactNode } from 'react'
import { ApiError, getTopics } from '../api/client'
import type { Theme } from '../api/types'
import { useResource } from '../hooks/useResource'

const Labels = createContext<Record<string, string>>({})
const load = (signal: AbortSignal) => getTopics(signal).catch((error: unknown) => {
  if (error instanceof ApiError && error.status === 404) return null
  throw error
})
const idle = () => Promise.resolve(null)
// Disabled while no dataset is chosen in hub mode, so /topics is never requested unprefixed.
export function EvidenceLabels({ themes, enabled = true, children }: { themes: Theme[]; enabled?: boolean; children: ReactNode }) {
  const result = useResource(enabled ? load : idle)
  const labels: Record<string, string> = {}
  for (const theme of themes) if (theme.label?.label) labels[theme.theme_id] = theme.label.label
  for (const topic of result.data?.topics ?? []) if (topic.label?.label) labels[topic.topic_id] = topic.label.label
  return <Labels.Provider value={labels}>{children}</Labels.Provider>
}
// This context and its hook are deliberately colocated with their only provider.
// oxlint-disable-next-line react/only-export-components
export const useEvidenceLabels = () => useContext(Labels)
