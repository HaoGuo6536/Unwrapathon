import { useEffect, useId, useRef, useState } from 'react'
import { dayMs, formatDay as format, rangeText, shiftDay, spanDays, toDay } from '../dates'

// One button that opens a month calendar: the first click picks the start day, the second the
// end day. Days are UTC calendar days (see dates.ts). Days after `max`, and ranges longer than
// `maxDays` when one is given, are off.
const DAY = 86400000
const WEEKDAYS = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su']
const PRESETS = [7, 30, 90, 365]

export function DateRangePicker({ id, start, end, max, maxDays = Infinity, disabled, onChange }: {
  id?: string; start: string; end: string; max: string; maxDays?: number; disabled?: boolean; onChange: (start: string, end: string) => void
}) {
  const [open, setOpen] = useState(false)
  const [month, setMonth] = useState(end.slice(0, 7))
  // The start day picked so far, while waiting for the end day.
  const [pending, setPending] = useState<string | null>(null)
  const root = useRef<HTMLDivElement>(null)
  const titleId = useId()
  useEffect(() => {
    if (!open) return
    const close = (event: PointerEvent) => { if (!root.current?.contains(event.target as Node)) setOpen(false) }
    document.addEventListener('pointerdown', close)
    return () => document.removeEventListener('pointerdown', close)
  }, [open])
  function show() { setMonth(end.slice(0, 7)); setPending(null); setOpen(true) }
  function pick(day: string) {
    if (pending === null) { setPending(day); return }
    const [from, to] = day < pending ? [day, pending] : [pending, day]
    setPending(null); setOpen(false)
    onChange(from, to)
  }
  function preset(days: number) { setOpen(false); onChange(shiftDay(max, 1 - days), max) }
  const first = dayMs(`${month}-01`), firstDay = (new Date(first).getUTCDay() + 6) % 7
  const length = new Date(Date.UTC(+month.slice(0, 4), +month.slice(5, 7), 0)).getUTCDate()
  const cells = [...Array<null>(firstDay).fill(null), ...Array.from({ length }, (_, i) => toDay(first + i * DAY))]
  const step = (by: number) => setMonth(toDay(Date.UTC(+month.slice(0, 4), +month.slice(5, 7) - 1 + by, 1)).slice(0, 7))
  const [low, high] = pending ? [pending, pending] : [start, end]
  const blocked = (day: string) => day > max || (pending !== null && spanDays(day < pending ? day : pending, day < pending ? pending : day) > maxDays)
  return <div className="date-range" ref={root} onKeyDown={(event) => { if (event.key === 'Escape' && open) { event.stopPropagation(); setOpen(false) } }}>
    <button type="button" id={id} className="date-range-button" disabled={disabled} aria-haspopup="dialog" aria-expanded={open} onClick={() => open ? setOpen(false) : show()}>
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="1" /><path d="M3 10h18M8 3v4M16 3v4" /></svg>
      <span>{rangeText(start, end)}</span>
      <span className="date-range-days">{spanDays(start, end)} days</span>
    </button>
    {open && <div className="date-range-popover" role="dialog" aria-labelledby={titleId}>
      <div className="date-range-head">
        <button type="button" className="date-range-step" aria-label="Previous month" onClick={() => step(-1)}>‹</button>
        <p id={titleId}>{format(`${month}-01`, { month: 'long', year: 'numeric' })}</p>
        <button type="button" className="date-range-step" aria-label="Next month" disabled={month >= max.slice(0, 7)} onClick={() => step(1)}>›</button>
      </div>
      <p className="date-range-hint" aria-live="polite">{pending ? `From ${format(pending, { month: 'short', day: 'numeric' })}: pick the end day` : 'Pick the start day, then the end day'}</p>
      <div className="date-range-grid">
        {WEEKDAYS.map((name) => <span key={name} className="date-range-weekday" aria-hidden="true">{name}</span>)}
        {cells.map((day, index) => day === null ? <span key={`blank-${index}`} /> :
          <button type="button" key={day} aria-label={format(day, { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })}
            aria-pressed={day === low || day === high} disabled={blocked(day)}
            data-edge={day === low || day === high || undefined} data-between={(day > low && day < high) || undefined}
            onClick={() => pick(day)}>{+day.slice(8)}</button>)}
      </div>
      <div className="date-range-presets">{PRESETS.map((days) => <button type="button" key={days} disabled={days > maxDays} onClick={() => preset(days)}>Last {days} days</button>)}</div>
    </div>}
  </div>
}
