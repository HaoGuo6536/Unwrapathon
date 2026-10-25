import { useLayoutEffect, useRef, useState } from 'react'
import type { CSSProperties, KeyboardEvent, PointerEvent, ReactNode } from 'react'
import './chart-hover.css'

// What a chart reads out for one position: its heading (a date or a category) and one row
// per series at that position, the value first and its label after.
export interface HoverRow { value: string; label: string; tone?: string }
export interface HoverReadout { title: string; rows: HoverRow[] }

// The hover layer for one plot (user brief, 2026-10-25: hover any chart to see its numbers).
// It wraps an SVG that fills it; `indexAt` turns a pointer position (fractions of the box)
// into a data index, so the whole column or neighbourhood is the hit target, not just the
// painted mark. `anchor` places the tooltip above that index's mark (fractions of the box)
// and `children` draws the plot with the active index lit. Keyboard focus reads the same
// values with the arrow keys; the charts' tables keep every value reachable without either.
export function ChartHover({ count, indexAt, anchor, readout, label, children }: {
  count: number; indexAt: (x: number, y: number) => number | null; anchor: (index: number) => { x: number; y: number }
  readout: (index: number) => HoverReadout; label: string; children: (active: number | null) => ReactNode
}) {
  const [active, setActive] = useState<number | null>(null)
  function point(event: PointerEvent<HTMLElement>) {
    const box = event.currentTarget.getBoundingClientRect()
    if (!box.width || !box.height) return
    const index = indexAt((event.clientX - box.left) / box.width, (event.clientY - box.top) / box.height)
    setActive(index === null ? null : Math.max(0, Math.min(count - 1, index)))
  }
  function onKeyDown(event: KeyboardEvent<HTMLElement>) {
    const from = active ?? count - 1
    const next = { ArrowRight: from + 1, ArrowLeft: from - 1, Home: 0, End: count - 1 }[event.key]
    if (next === undefined) return
    // The deck and the topic pages turn on these keys too; inside a chart they read values.
    event.preventDefault()
    event.stopPropagation()
    setActive(Math.max(0, Math.min(count - 1, next)))
  }
  const at = active === null ? null : anchor(active), shown = active === null ? null : readout(active)
  // The tooltip centres on its mark but never crosses the chart's sides (it would widen the
  // panel and give it a scrollbar): measured before paint, it is slid back inside.
  const host = useRef<HTMLSpanElement>(null), tip = useRef<HTMLSpanElement>(null)
  const [nudge, setNudge] = useState(0)
  const anchorX = at?.x
  useLayoutEffect(() => {
    const box = host.current, element = tip.current
    if (!box || !element || anchorX === undefined) return
    const width = box.clientWidth, own = element.offsetWidth, centre = anchorX * width
    const start = Math.min(Math.max(centre - own / 2, 0), Math.max(0, width - own))
    setNudge(Math.round(start - (centre - own / 2)))
  }, [active, anchorX])
  return <span className="chart-hover" ref={host} tabIndex={0} aria-label={`${label}. Use the arrow keys to read each value.`}
    onPointerMove={point} onPointerDown={point} onPointerLeave={() => setActive(null)}
    onFocus={() => setActive((current) => current ?? count - 1)} onBlur={() => setActive(null)} onKeyDown={onKeyDown}>
    {children(active)}
    {shown && at && <span className="chart-tip" role="status" ref={tip}
      style={{ left: `${at.x * 100}%`, top: `${at.y * 100}%`, '--nudge': `${nudge}px` } as CSSProperties}>
      <span className="chart-tip-title">{shown.title}</span>
      {shown.rows.map((row) => <span className="chart-tip-row" key={row.label}>
        {row.tone !== undefined && <span className={`chart-tip-key ${row.tone}`} aria-hidden="true" />}
        <strong>{row.value}</strong> {row.label}
      </span>)}
    </span>}
  </span>
}
