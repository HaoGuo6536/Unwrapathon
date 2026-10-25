import { useEffect, useId, useRef } from 'react'
import './rebuild-dialog.css'

// The Rebuild dialog's frame, asking before a dataset is deleted for good.
export function DeleteDialog({ label, busy, error, onCancel, onConfirm }: {
  label: string | null; busy: boolean; error: string; onCancel: () => void; onConfirm: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  const descriptionId = useId()
  const open = label !== null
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

  return <dialog ref={dialog} className="rebuild-dialog delete-dialog" aria-labelledby={titleId} aria-describedby={descriptionId}
    onCancel={(event) => { event.preventDefault(); if (!busy) onCancel() }}
    onClick={(event) => { if (event.target === event.currentTarget && !busy) onCancel() }}>
    <div className="rebuild-dialog-content">
      <div className="rebuild-dialog-icon" aria-hidden="true">
        {/* Lucide Trash 2 (ISC): https://lucide.dev/icons/trash-2. Notice: public/licenses/lucide.txt. */}
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M3 6h18" />
          <path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6" />
          <path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2" />
          <path d="M10 11v6" />
          <path d="M14 11v6" />
        </svg>
      </div>
      <h2 id={titleId}>Delete this dataset?</h2>
      <p className="rebuild-dialog-product">{label}</p>
      <p id={descriptionId} className="rebuild-dialog-description">Its topics, highlights and build history are removed. Cached reviews and answers stay, so building it again is quicker.</p>
      {error && <p role="alert" className="error">{error}</p>}
      <div className="rebuild-dialog-actions">
        <button type="button" className="rebuild-dialog-cancel" disabled={busy} onClick={onCancel}>Cancel</button>
        <button type="button" className="btn-danger" disabled={busy} aria-busy={busy} onClick={onConfirm}>{busy ? 'Deleting…' : 'Delete dataset'}</button>
      </div>
    </div>
  </dialog>
}
