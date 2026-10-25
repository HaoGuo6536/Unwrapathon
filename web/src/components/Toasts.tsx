import { useEffect, useState } from 'react'
import { dismissToast, subscribeToasts } from '../toast'
import type { Toast } from '../toast'

// Each popup hides itself after a while; hovering or focusing it holds it open.
const VISIBLE_MS = 8000

function ToastItem({ toast }: { toast: Toast }) {
  const [held, setHeld] = useState(false)
  useEffect(() => {
    if (held) return
    const timer = setTimeout(() => dismissToast(toast.id), VISIBLE_MS)
    return () => clearTimeout(timer)
  }, [held, toast.id])
  return <div className="toast" onMouseEnter={() => setHeld(true)} onMouseLeave={() => setHeld(false)}
    onFocus={() => setHeld(true)} onBlur={() => setHeld(false)}>
    <p className="toast-title">{toast.title}</p>
    <p className="toast-message">{toast.message}</p>
    <button type="button" className="toast-close" aria-label="Dismiss" onClick={() => dismissToast(toast.id)}>×</button>
  </div>
}

export function Toasts() {
  const [toasts, setToasts] = useState<Toast[]>([])
  useEffect(() => subscribeToasts(setToasts), [])
  return <div className="toasts" aria-live="assertive" aria-relevant="additions">
    {toasts.map((toast) => <ToastItem key={toast.id} toast={toast} />)}
  </div>
}
