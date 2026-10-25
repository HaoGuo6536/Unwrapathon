import { useId, useState } from 'react'
import type { KeyboardEvent, ReactNode } from 'react'
import { chartCeiling, percent, rollingMean, RECENT_BUCKETS, topicTone } from '../api/share'
import type { TemporalState, Topic } from '../api/types'
import { ChartHover } from './ChartHover'
import type { HoverReadout } from './ChartHover'
import './topic-charts.css'

// Data panels for one topic on the Topics page: plain charts with axes, ticks and numbers
// rather than decoration. Every figure comes from the served temporal state: n is the
// topic's reviews per day and x its share of that day's reviews (x = n / N). Each chart
// groups the days by day, week (from Monday, UTC) or month, picked in its own title. The
// marks take the topic's tone: red when its reviews are mostly negative, green when mostly
// positive, grey when mixed or unrated (topicTone).
type Unit = 'day' | 'week' | 'month'
const UNITS: Unit[] = ['day', 'week', 'month']
const count = (value: number) => Math.round(value).toLocaleString('en-US')
const sum = (values: number[]) => values.reduce((total, value) => total + (Number.isFinite(value) ? value : 0), 0)
const dayLabel = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })
const monthLabel = new Intl.DateTimeFormat('en-US', { month: 'short', year: 'numeric', timeZone: 'UTC' })

interface Series { labels: string[]; n: number[]; share: number[] }
// Reviews add up within a group. The share is the mean of the group's daily shares: a day
// with no topic reviews has x = 0 and no recoverable day total, so a pooled share is unknown.
function group(state: TemporalState, unit: Unit): Series {
  const n = state.n ?? [], x = state.x ?? []
  const groups = new Map<string, { label: string; n: number; shares: number[] }>()
  n.forEach((value, i) => {
    const date = new Date((state.origin + i * state.bucket_seconds) * 1000)
    const start = unit === 'week' ? new Date(date.getTime() - (date.getUTCDay() + 6) % 7 * 86_400_000) : date
    const key = unit === 'day' ? String(i) : unit === 'week' ? start.toISOString().slice(0, 10) : date.toISOString().slice(0, 7)
    const label = unit === 'month' ? monthLabel.format(date) : dayLabel.format(start)
    const entry = groups.get(key) ?? { label, n: 0, shares: [] }
    entry.n += Number.isFinite(value) ? value : 0
    if (Number.isFinite(x[i])) entry.shares.push(x[i])
    groups.set(key, entry)
  })
  const rows = [...groups.values()]
  return { labels: rows.map((row) => row.label), n: rows.map((row) => row.n), share: rows.map((row) => row.shares.length ? sum(row.shares) / row.shares.length : NaN) }
}

// The Build page's Steam / Google Play picker (.source-tabs), small: the picked unit is lit,
// the others stay dark. Arrow keys move the pick, as in any radio group.
function UnitPicker({ value, onChange, label }: { value: Unit; onChange: (unit: Unit) => void; label: string }) {
  function onKeyDown(event: KeyboardEvent<HTMLSpanElement>) {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key]
    if (!step) return
    event.preventDefault()
    event.stopPropagation()
    const next = UNITS[(UNITS.indexOf(value) + step + UNITS.length) % UNITS.length]
    onChange(next)
    event.currentTarget.querySelector<HTMLElement>(`[data-unit="${next}"]`)?.focus()
  }
  return <span className="source-tabs tc-units" role="radiogroup" aria-label={label} onKeyDown={onKeyDown}>
    {UNITS.map((unit) => <button key={unit} type="button" role="radio" data-unit={unit} aria-checked={value === unit}
      tabIndex={value === unit ? 0 : -1} onClick={() => onChange(unit)}>{unit}</button>)}
  </span>
}

// Three gridlines and a zero line, labelled in HTML so the text stays sharp when the SVG stretches.
// Date labels sit under each bar's centre (`slots`) or under each point; up to seven are all
// shown, longer runs show the first, middle and last.
// The plot reads out each position on hover and keyboard focus (ChartHover): `values` gives
// the marks' heights for the tooltip's anchor and `readout` the tooltip itself.
function Plot({ ceiling, format, labels, children, title, description, values, readout, slots = false }: {
  ceiling: number; format: (value: number) => string; labels: string[]; children: (active: number | null) => ReactNode; title: string; description: string
  values: number[]; readout: (index: number) => HoverReadout; slots?: boolean
}) {
  const id = useId(), ticks = [ceiling, ceiling * 2 / 3, ceiling / 3, 0]
  const shown = labels.length > 7 ? [0, Math.floor((labels.length - 1) / 2), labels.length - 1] : labels.map((_, i) => i)
  const left = (i: number) => slots ? (i + .5) * 100 / labels.length : labels.length === 1 ? 50 : i * 100 / (labels.length - 1)
  // Bars answer for their whole slot; points for the nearest one that has a value.
  const indexAt = (x: number) => {
    if (slots) return Math.floor(x * labels.length)
    const near = labels.length > 1 ? Math.round(x * (labels.length - 1)) : 0
    for (let step = 0; step < labels.length; step++) for (const i of [near - step, near + step]) if (Number.isFinite(values[i])) return i
    return null
  }
  return <div className="tc-plot">
    <div className="tc-y" aria-hidden="true">{ticks.map((tick, i) => <span key={i} style={{ top: `${i * 100 / 3}%` }}>{format(tick)}</span>)}</div>
    <ChartHover count={labels.length} label={title} indexAt={indexAt} readout={readout}
      anchor={(i) => ({ x: left(i) / 100, y: 1 - Math.max(0, Number.isFinite(values[i]) ? values[i] : 0) / ceiling })}>
      {(active) => <svg viewBox="0 0 100 60" preserveAspectRatio="none" role="img" aria-labelledby={`${id}-t ${id}-d`}>
        <title id={`${id}-t`}>{title}</title><desc id={`${id}-d`}>{description}</desc>
        {active !== null && (slots ? <rect className="tc-band" x={active * 100 / labels.length} width={100 / labels.length} y="0" height="60" />
          : <line className="tc-hair" x1={left(active)} x2={left(active)} y1="0" y2="60" />)}
        {ticks.map((_, i) => <line key={i} className={i === 3 ? 'tc-zero' : 'tc-grid'} x1="0" x2="100" y1={i * 20} y2={i * 20} />)}
        {children(active)}
      </svg>}
    </ChartHover>
    <div className={`tc-x${slots ? ' is-slots' : ''}`} aria-hidden="true">{shown.map((i) => <span key={i} style={{ left: `${left(i)}%` }}>{labels[i]}</span>)}</div>
  </div>
}

const plural = (unit: Unit, length: number) => `${length} ${unit}${length === 1 ? '' : 's'}`
// A tooltip heading: a week is labelled by its Monday.
const unitTitle = (unit: Unit, label: string) => unit === 'week' ? `Week of ${label}` : label

function ReviewsPer({ state }: { state: TemporalState }) {
  // Weeks by default (user brief, 2026-10-25): days are one click away in the title.
  const [unit, setUnit] = useState<Unit>('week')
  const { labels, n } = group(state, unit), daily = unit === 'day'
  const ceiling = chartCeiling(Math.max(0, ...n)), mean = rollingMean(n)
  const slot = 100 / n.length, y = (value: number) => 60 - value / ceiling * 60
  const peak = n.reduce((best, value, i) => value > n[best] ? i : best, 0)
  const points = mean.map((value, i) => `${(i + .5) * slot},${y(value)}`).join(' ')
  return <figure className="tc-panel">
    <figcaption className="tc-head">
      <span className="tc-title"><h3>Reviews per</h3><UnitPicker value={unit} onChange={setUnit} label="Reviews per" /></span>
      <span className="tc-key"><i className="tc-swatch" />Reviews{daily && <><i className="tc-swatch tc-swatch-line" />{RECENT_BUCKETS}-day avg</>}</span>
    </figcaption>
    <Plot ceiling={ceiling} format={count} labels={labels} slots values={n}
      title={`Reviews per ${unit} over ${plural(unit, n.length)}`}
      description={`Bars are the reviews each ${unit}${daily ? `, the line is the ${RECENT_BUCKETS}-day average` : ''}. Peak ${count(n[peak])} in ${labels[peak]}.`}
      readout={(i) => ({ title: unitTitle(unit, labels[i]), rows: [
        { value: count(n[i]), label: n[i] === 1 ? 'review' : 'reviews', tone: 'tc-key-mark' },
        ...(daily && Number.isFinite(mean[i]) ? [{ value: mean[i].toFixed(1), label: `${RECENT_BUCKETS}-day avg`, tone: 'tc-key-line' }] : []),
      ] })}>
      {(active) => <>
        {n.map((value, i) => <rect key={i} className={`tc-bar${i === peak ? ' is-peak' : ''}${i === active ? ' is-active' : ''}`}
          x={i * slot + slot * .18} width={slot * .64} y={y(value)} height={60 - y(value)} />)}
        {daily && n.length > 1 && <polyline className="tc-line" points={points} />}
      </>}
    </Plot>
    <p className="tc-foot"><span>Peak: <strong>{count(n[peak])}</strong></span><span>Avg <strong>{(sum(n) / n.length).toFixed(1)}</strong> / {unit}</span></p>
    <table className="sr-only"><caption>Reviews per {unit}</caption><tbody>{n.map((value, i) => <tr key={i}><th scope="row">{labels[i]}</th><td>{value}</td></tr>)}</tbody></table>
  </figure>
}

function ShareOf({ state }: { state: TemporalState }) {
  const [unit, setUnit] = useState<Unit>('week')
  const { labels, share } = group(state, unit)
  const finite = share.filter(Number.isFinite), latest = share.at(-1) ?? NaN
  const ceiling = chartCeiling(Math.max(0, ...finite) * 100) / 100
  const at = (i: number) => share.length > 1 ? i * 100 / (share.length - 1) : 50
  const y = (value: number) => 60 - value / ceiling * 60
  const line = share.map((value, i) => Number.isFinite(value) ? `${at(i)},${y(value)}` : '').filter(Boolean).join(' ')
  return <figure className="tc-panel">
    <figcaption className="tc-head">
      <span className="tc-title"><h3>% of each</h3><UnitPicker value={unit} onChange={setUnit} label="Share of reviews each" /></span>
      <span className="tc-key"><i className="tc-swatch tc-swatch-dot" />Share of reviews</span>
    </figcaption>
    <Plot ceiling={ceiling} format={(value) => `${Math.round(value * 100)}%`} labels={labels} values={share}
      title={`Share of each ${unit}'s reviews over ${plural(unit, share.length)}`}
      description={`Dots, joined in order, are this topic's share of each ${unit}'s reviews${unit === 'day' ? '' : ' (the mean of its daily shares)'}. Latest ${percent(latest)}.`}
      readout={(i) => ({ title: unitTitle(unit, labels[i]), rows: [
        { value: percent(share[i]), label: unit === 'day' ? 'of the day’s reviews' : `of the ${unit}’s reviews (daily mean)`, tone: 'tc-key-mark' },
      ] })}>
      {(active) => <>
        {share.length > 1 && <polyline className="tc-line tc-line-accent" points={line} />}
        {/* Each dot is a zero-length line with a round cap and a stroke that ignores the plot's
            stretch, so it stays a circle however wide the panel is. */}
        {share.map((value, i) => Number.isFinite(value) && <line key={i} className={`tc-dot${i === active ? ' is-active' : ''}`} x1={at(i)} x2={at(i)} y1={y(value)} y2={y(value)} />)}
      </>}
    </Plot>
    <p className="tc-foot"><span>Latest <strong>{percent(latest)}</strong></span><span>Avg <strong>{finite.length ? percent(sum(finite) / finite.length) : 'n/a'}</strong></span></p>
  </figure>
}

export function TopicCharts({ topic }: { topic: Topic }) {
  const state = topic.state!
  return <div className={`topic-charts tone-${topicTone(topic.sentiment).tone}`}>
    <ReviewsPer state={state} />
    {state.x?.length === state.n?.length && <ShareOf state={state} />}
  </div>
}
