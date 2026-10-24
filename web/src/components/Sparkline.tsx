import { useId } from 'react'

// Geometry is fixed (240x50 viewBox, baseline y = 46, zero-based y axis): the 2px line,
// the 12% area wash and the ringed end-dot are styling only, so points never change.
// With `bars` (daily share) the line is the smoothed share (EMA), on the same y axis;
// the scale and date labels are HTML so they stay legible when the SVG stretches.
export function Sparkline({ values, bars, label, format = String, dates }: {
  values: number[]; bars?: number[]; label?: string; format?: (value: number) => string; dates?: [string, string]
}) {
  const title = useId()
  const finite = values.filter(Number.isFinite)
  const finiteBars = bars?.filter(Number.isFinite) ?? []
  if (!finite.length && !finiteBars.length) return <span className="muted">No strength history</span>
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
    ? `${label ?? 'Daily share'} over ${bars.length} buckets: bars are the daily share, the line is the smoothed share (EMA); latest share = ${format(finiteBars.at(-1) ?? NaN)}; latest smoothed share = ${format(finite.at(-1) ?? NaN)}; ${scale}`
    : label ? `${label} over ${values.length} buckets; latest count = ${finite.at(-1)}; ${scale}, scaled to this topic's maximum`
      : `Smoothed share over ${values.length} buckets; the line is the smoothed share (EMA); latest s = ${finite.at(-1)?.toFixed(4)}; zero-based y axis, scaled to this theme's maximum`
  return <span className="sparkline-figure">
    <span className="sparkline-plot">
      <svg className={`sparkline${bars ? ' has-bars' : ''}`} viewBox="0 0 240 50" role="img" aria-labelledby={title}>
        <title id={title}>{text}</title>
        <line x1="4" x2="236" y1="46" y2="46" className="sparkline-axis" />
        {bars?.map((value, i) => Number.isFinite(value) && value > 0 &&
          <rect key={i} className="sparkline-bar" x={x(i, bars.length) - width / 2} y={y(value)} width={width} height={46 - y(value)} />)}
        {coords.length > 0 && (values.length === 1 ? <circle cx="120" cy={y(values[0])} r="4" className="sparkline-end" /> : <>
          {!bars && <path className="sparkline-area" d={`M${coords[0].x},46 L${points.replaceAll(' ', ' L')} L${last.x},46 Z`} />}
          <polyline points={points} className="sparkline-line" />
          <circle cx={last.x} cy={last.y} r={bars ? 3 : 4} className="sparkline-end" />
        </>)}
      </svg>
      <span className="sparkline-scale" aria-hidden="true"><span>{format(max)}</span><span>{format(0)}</span></span>
    </span>
    {dates && <span className="sparkline-dates" aria-hidden="true"><span>{dates[0]}</span><span>{dates[1]}</span></span>}
  </span>
}
