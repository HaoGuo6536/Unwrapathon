import { useEffect, useMemo, useRef, useState } from 'react'
import { canAnimate } from '../motion'
import { calendarLayout } from '../visuals/calendar-layout'
import { CalendarPainter } from '../visuals/calendars'

export function CalendarVisual({ hours, play, active }: { hours: unknown; play: boolean; active: boolean }) {
  const layout = useMemo(() => calendarLayout(hours), [hours])
  const [motion] = useState(canAnimate)
  const canvas = useRef<HTMLCanvasElement>(null), painter = useRef<CalendarPainter | null>(null)
  useEffect(() => {
    if (!canvas.current || !layout) return
    const instance = new CalendarPainter(canvas.current, layout, motion)
    painter.current = instance
    return () => { instance.dispose(); painter.current = null }
  }, [layout, motion])
  useEffect(() => {
    if (!active) painter.current?.settle()
    else if (play) painter.current?.play()
  }, [play, active, layout, motion])
  if (!layout) return null
  const remainder = layout.remainderHours.toLocaleString('en-US', { maximumFractionDigits: 2 })
  return <figure className="visual-stage calendar-stage">
    <div className="visual-box"><canvas ref={canvas} className="card-canvas month-calendars" aria-hidden="true" /></div>
    <span className="sr-only">{layout.count} {layout.count === 1 ? 'calendar' : 'calendars'} in a {layout.side} by {layout.side} grid. {layout.completeDays} complete days circled.{layout.remainderHours > 0 ? ` The partial circle represents ${remainder} remaining hours toward the next 12-hour day.` : ''} Months follow a leap-year calendar starting in January and represent playtime, not the dates played.</span>
    <figcaption className="visual-legend">
      <span data-tone="none">12 Hours per Day</span>
    </figcaption>
  </figure>
}
