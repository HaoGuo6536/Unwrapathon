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
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
          <path d="M20 7v5h-5M4 17v-5h5" /><path d="M6 7a7 7 0 0 1 12-1l2 2M4 16l2 2a7 7 0 0 0 12-1" />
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
