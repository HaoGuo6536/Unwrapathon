import { useEffect, useId, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import type { Dataset } from '../api/types'
import { openDataset } from '../api/hub'

const SOURCES: Record<string, string> = { steam: 'Steam', app_store: 'Google Play' }
// Each option reads "Source: Title", e.g. "Steam: Terraria". The Build page's list uses the same names.
export const datasetLabel = (row: Pick<Dataset, 'source_type' | 'title'>) => `${SOURCES[row.source_type] ?? row.source_type}: ${row.title}`

// A select-only combobox (WAI-ARIA APG pattern): the native select's option list cannot take
// the page's styles, so this draws its own. The button's value is the chosen slug, like a select's.
export function DatasetPicker({ datasets, selected }: { datasets: Dataset[]; selected: string | null }) {
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const root = useRef<HTMLDivElement>(null)
  const list = useRef<HTMLUListElement>(null)
  const id = useId()
  const current = datasets.find((row) => row.slug === selected)
  useEffect(() => {
    if (!open) return
    const close = (event: PointerEvent) => { if (!root.current?.contains(event.target as Node)) setOpen(false) }
    document.addEventListener('pointerdown', close)
    return () => document.removeEventListener('pointerdown', close)
  }, [open])
  useEffect(() => {
    if (open) list.current?.children[active]?.scrollIntoView?.({ block: 'nearest' })
  }, [open, active])
  function show() {
    setActive(Math.max(0, datasets.findIndex((row) => row.slug === selected)))
    setOpen(true)
  }
  function choose(index: number) {
    setOpen(false)
    const row = datasets[index]
    if (row && row.slug !== selected) openDataset(row.slug)
  }
  function onKeyDown(event: KeyboardEvent) {
    const last = datasets.length - 1
    if (!open) {
      if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(event.key)) { event.preventDefault(); show() }
      return
    }
    const moves: Record<string, number> = { ArrowDown: Math.min(last, active + 1), ArrowUp: Math.max(0, active - 1), Home: 0, End: last,
      PageDown: Math.min(last, active + 8), PageUp: Math.max(0, active - 8) }
    if (event.key in moves) { event.preventDefault(); setActive(moves[event.key]) }
    else if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); choose(active) }
    else if (event.key === 'Escape') { event.preventDefault(); setOpen(false) }
    else if (event.key === 'Tab') setOpen(false)
  }
  return <div className="dataset-picker" ref={root}>
    <span className="dataset-picker-label" id={`${id}-label`}>Dataset</span>
    <button type="button" role="combobox" className="dataset-picker-button" value={selected ?? ''} disabled={!datasets.length}
      aria-labelledby={`${id}-label`} aria-haspopup="listbox" aria-expanded={open} aria-controls={`${id}-list`}
      aria-activedescendant={open ? `${id}-option-${active}` : undefined}
      onClick={() => open ? setOpen(false) : show()} onKeyDown={onKeyDown}>
      <span className="dataset-picker-value">{current ? datasetLabel(current) : datasets.length ? 'Choose a dataset' : 'No built datasets'}</span>
      <svg className="dataset-picker-chevron" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 6l4.5 4.5L12.5 6" fill="none" stroke="currentColor" strokeWidth="2" /></svg>
    </button>
    <ul className="dataset-picker-list" id={`${id}-list`} role="listbox" aria-labelledby={`${id}-label`} ref={list} hidden={!open}>
      {datasets.map((row, index) => <li key={row.slug} id={`${id}-option-${index}`} role="option" aria-selected={row.slug === selected}
        data-active={index === active || undefined} onPointerMove={() => setActive(index)}
        onClick={() => choose(index)}>{datasetLabel(row)}</li>)}
    </ul>
  </div>
}
