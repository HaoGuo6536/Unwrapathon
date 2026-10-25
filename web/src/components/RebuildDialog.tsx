import { useEffect, useId, useRef } from 'react'
import type { BuildRequest } from '../api/types'
import './rebuild-dialog.css'

export function RebuildDialog({ request, disabled, onCancel, onConfirm }: {
  request: BuildRequest | null; disabled: boolean; onCancel: () => void; onConfirm: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  const descriptionId = useId()
  const open = request !== null
  useEffect(() => {
    if (!open) return
    const node = dialog.current!
    const previousOverflow = document.documentElement.style.overflow
    node.showModal()
    document.documentElement.style.overflow = 'hidden'
    return () => {
      node.close()
      document.documentElement.style.overflow = previousOverflow
    }
  }, [open])

  return <dialog ref={dialog} className="rebuild-dialog" aria-labelledby={titleId} aria-describedby={descriptionId}
    onCancel={(event) => { event.preventDefault(); onCancel() }}
    onClick={(event) => { if (event.target === event.currentTarget) onCancel() }}>
    <div className="rebuild-dialog-content">
      <div className="rebuild-dialog-icon" aria-hidden="true">
        {/* Lucide Refresh CW (ISC): https://lucide.dev/icons/refresh-cw. Notice: public/licenses/lucide.txt. */}
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8" />
          <path d="M21 3v5h-5" />
          <path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16" />
          <path d="M8 16H3v5" />
        </svg>
      </div>
      <h2 id={titleId}>Rebuild this dataset?</h2>
      <p className="rebuild-dialog-product">{request?.title || request?.app_id}</p>
      <p id={descriptionId} className="rebuild-dialog-description">We’ll reuse cached answers where possible. Rebuilding may use additional model calls.</p>
      <div className="rebuild-dialog-actions">
        <button type="button" className="rebuild-dialog-cancel" onClick={onCancel}>Cancel</button>
        <button type="button" className="btn-primary" disabled={disabled} onClick={onConfirm}>Rebuild dataset</button>
      </div>
    </div>
  </dialog>
}
