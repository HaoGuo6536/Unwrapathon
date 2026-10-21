export function LoadState({ loading, error, retry }: { loading: boolean; error: string; retry: () => void }) {
  if (loading) return <p role="status" className="empty-state">Loading evidence…</p>
  if (error) return <div className="empty-state"><p role="alert" className="error">{error}</p><button onClick={retry}>Try again</button></div>
  return null
}
