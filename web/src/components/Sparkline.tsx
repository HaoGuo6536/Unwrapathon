import { useId } from 'react'

export function Sparkline({ values, label }: { values: number[]; label?: string }) {
  const title = useId()
  const finite = values.filter(Number.isFinite)
  if (!finite.length) return <span className="muted">No strength history</span>
  const max = Math.max(0, ...finite)
  const y = (value: number) => max === 0 ? 46 : 46 - value * 42 / max
  const points = values.map((value, i) => {
    const x = values.length === 1 ? 120 : 4 + i * 232 / (values.length - 1)
    return Number.isFinite(value) ? `${x},${y(value)}` : ''
  }).filter(Boolean).join(' ')
  return <svg className="sparkline" viewBox="0 0 240 50" role="img" aria-labelledby={title}>
    <title id={title}>{label ? `${label} over ${values.length} buckets; latest count = ${finite.at(-1)}; zero-based y axis, scaled to this topic's maximum` : `Theme strength over ${values.length} buckets; latest s = ${finite.at(-1)?.toFixed(4)}; zero-based y axis, scaled to this theme's maximum`}</title>
    <line x1="4" x2="236" y1="46" y2="46" className="sparkline-axis" />
    {values.length === 1 ? <circle cx="120" cy={y(values[0])} r="3" fill="currentColor" /> :
      <polyline points={points} fill="none" stroke="currentColor" strokeWidth="2.5" />}
  </svg>
}
