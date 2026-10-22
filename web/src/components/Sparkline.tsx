import { useId } from 'react'

// Geometry is fixed (240x50 viewBox, baseline y = 46, zero-based y axis): the 2px line,
// the 12% area wash and the ringed end-dot are styling only, so points never change.
export function Sparkline({ values, label }: { values: number[]; label?: string }) {
  const title = useId()
  const finite = values.filter(Number.isFinite)
  if (!finite.length) return <span className="muted">No strength history</span>
  const max = Math.max(0, ...finite)
  const y = (value: number) => max === 0 ? 46 : 46 - value * 42 / max
  const coords = values.map((value, i) => ({ value, x: values.length === 1 ? 120 : 4 + i * 232 / (values.length - 1), y: y(value) }))
    .filter((point) => Number.isFinite(point.value))
  const points = coords.map((point) => `${point.x},${point.y}`).join(' ')
  const last = coords[coords.length - 1]
  return <svg className="sparkline" viewBox="0 0 240 50" role="img" aria-labelledby={title}>
    <title id={title}>{label ? `${label} over ${values.length} buckets; latest count = ${finite.at(-1)}; zero-based y axis, scaled to this topic's maximum` : `Theme strength over ${values.length} buckets; latest s = ${finite.at(-1)?.toFixed(4)}; zero-based y axis, scaled to this theme's maximum`}</title>
    <line x1="4" x2="236" y1="46" y2="46" className="sparkline-axis" />
    {values.length === 1 ? <circle cx="120" cy={y(values[0])} r="4" className="sparkline-end" /> : <>
      <path className="sparkline-area" d={`M${coords[0].x},46 L${points.replaceAll(' ', ' L')} L${last.x},46 Z`} />
      <polyline points={points} className="sparkline-line" />
      <circle cx={last.x} cy={last.y} r="4" className="sparkline-end" />
    </>}
  </svg>
}
