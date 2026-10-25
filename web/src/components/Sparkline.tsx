import { useId, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import { canAnimate, useInView } from '../motion'
import { ChartHover } from './ChartHover'

// Geometry is fixed (240x50 viewBox, baseline y = 46, zero-based y axis): the line, bars and
// end mark are styling only, so points never change. With `bars` (daily share) the line is
// the smoothed share (EMA), on the same y axis; the last `recent` bars are the ones the card's
// headline averages. The accessible title carries the scale; the date labels are HTML so they
// stay legible when the SVG stretches. On first view the bars grow and the line draws in.
// `series` names the bars and line in the accessible title; it defaults to the share wording.
// Hovering (or focusing and arrowing) reads out each bucket: `labelAt` names it (its date).
const SHARE_SERIES = { bars: 'the daily share', line: 'the smoothed share (EMA)', latestBar: 'latest share', latestLine: 'latest smoothed share' }
const name = (text: string) => text.replace(/^the /, '')
export function Sparkline({ values, bars, label, format = String, dates, recent = 0, series = SHARE_SERIES, labelAt }: {
  values: number[]; bars?: number[]; label?: string; format?: (value: number) => string; dates?: [string, string]; recent?: number
  series?: typeof SHARE_SERIES; labelAt?: (index: number) => string
}) {
  const title = useId()
  const plot = useRef<SVGSVGElement>(null)
  const [animate] = useState(canAnimate)
  const drawn = useInView(plot, animate)
  const finite = values.filter(Number.isFinite)
  const finiteBars = bars?.filter(Number.isFinite) ?? []
  if (!finite.length && !finiteBars.length) return <span className="quiet">No strength history</span>
  const max = Math.max(0, ...finite, ...finiteBars)
  const y = (value: number) => max === 0 ? 46 : 46 - value * 42 / max
  const x = (i: number, length: number) => length === 1 ? 120 : 4 + i * 232 / (length - 1)
  const coords = values.map((value, i) => ({ value, x: x(i, values.length), y: y(value) }))
    .filter((point) => Number.isFinite(point.value))
  const points = coords.map((point) => `${point.x},${point.y}`).join(' ')
  const last = coords[coords.length - 1]
  const width = bars ? Math.max(1, Math.min(8, 232 / Math.max(1, bars.length - 1) * 0.6)) : 0
  const scale = `zero-based y axis from 0 to ${format(max)}`
  const text = bars
    ? `${label ?? 'Daily share'} over ${bars.length} buckets: bars are ${series.bars}, the line is ${series.line}; ${series.latestBar} = ${format(finiteBars.at(-1) ?? NaN)}; ${series.latestLine} = ${format(finite.at(-1) ?? NaN)}; ${scale}`
    : label ? `${label} over ${values.length} buckets; latest count = ${finite.at(-1)}; ${scale}, scaled to this topic's maximum`
      : `Smoothed share over ${values.length} buckets; the line is the smoothed share (EMA); latest s = ${finite.at(-1)?.toFixed(4)}; zero-based y axis, scaled to this theme's maximum`
  const motion = animate ? drawn ? ' is-drawn' : ' will-draw' : ''
  // Bars and line share one x per bucket; the pointer reads the nearest bucket.
  const length = bars?.length ?? values.length
  const readout = (i: number) => ({ title: labelAt?.(i) ?? `Bucket ${i + 1} of ${length}`, rows: bars
    ? [{ value: format(bars[i]), label: name(series.bars), tone: 'sparkline-key-bar' }, { value: format(values[i]), label: name(series.line), tone: 'sparkline-key-line' }]
    : [{ value: format(values[i]), label: label ? label.toLowerCase() : 'smoothed share', tone: 'sparkline-key-line' }] })
  const top = (i: number) => Math.min(...[bars?.[i], values[i]].filter((value): value is number => Number.isFinite(value)).map(y), 46)
  return <span className="sparkline-figure">
    <ChartHover count={length} label={label ?? 'Smoothed share over time'} readout={readout}
      indexAt={(fraction) => length === 1 ? 0 : Math.round((fraction * 240 - 4) / 232 * (length - 1))}
      anchor={(i) => ({ x: x(i, length) / 240, y: top(i) / 50 })}>
      {(active) => <svg ref={plot} className={`sparkline${bars ? ' has-bars' : ''}${motion}`} viewBox="0 0 240 50" role="img" aria-labelledby={title}>
        <title id={title}>{text}</title>
        {active !== null && <line className="sparkline-hair" x1={x(active, length)} x2={x(active, length)} y1="2" y2="46" />}
        <line x1="4" x2="236" y1="46" y2="46" className="sparkline-axis" />
        {bars?.map((value, i) => Number.isFinite(value) && value > 0 &&
          <rect key={i} className={`sparkline-bar${i >= bars.length - recent ? ' is-recent' : ''}${i === active ? ' is-active' : ''}`} style={{ '--i': i / bars.length } as CSSProperties}
            x={x(i, bars.length) - width / 2} y={y(value)} width={width} height={46 - y(value)} />)}
        {coords.length > 0 && (values.length === 1 ? <circle cx="120" cy={y(values[0])} r="4" className="sparkline-end" /> : <>
          {!bars && <path className="sparkline-area" d={`M${coords[0].x},46 L${points.replaceAll(' ', ' L')} L${last.x},46 Z`} />}
          <polyline points={points} className="sparkline-line" pathLength={1} />
          <circle cx={last.x} cy={last.y} r={bars ? 3 : 4} className="sparkline-end" />
        </>)}
        {active !== null && Number.isFinite(values[active]) && <circle className="sparkline-point" cx={x(active, values.length)} cy={y(values[active])} r="3.5" />}
      </svg>}
    </ChartHover>
    {dates && <span className="sparkline-dates" aria-hidden="true"><span>{dates[0]}</span><span>{dates[1]}</span></span>}
  </span>
}
