import { Icon } from './Icon'

export function LoadState({ loading, error, retry }: { loading: boolean; error: string; retry: () => void }) {
  if (loading) return <p role="status" className="empty-state"><span className="spinner" aria-hidden="true" />Loading evidence…</p>
  if (error) return <div className="empty-state"><Icon name="alert" /><div><p role="alert" className="error">{error}</p><button className="btn-sm" onClick={retry}>Try again</button></div></div>
  return null
}
