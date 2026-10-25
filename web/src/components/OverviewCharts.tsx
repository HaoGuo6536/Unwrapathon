import { useId } from 'react'
import type { OverviewActivity, OverviewData, ReviewSentiment } from '../api/types'
import { chartCeiling } from '../api/share'
import { ChartHover } from './ChartHover'
import './overview-charts.css'

const sentimentOrder: ReviewSentiment[] = ['positive', 'neutral', 'negative', 'unrated']
const sentimentLabels: Record<ReviewSentiment, string> = {
  positive: 'Positive', neutral: 'Neutral', negative: 'Negative', unrated: 'Unrated',
}
const sourceSentiments = (data: OverviewData) => sentimentOrder.filter(sentiment => data.product.source_type !== 'steam' || sentiment !== 'neutral')
const number = new Intl.NumberFormat('en-US')
const shortDate = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })
const fullDate = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' })

function dateValue(date: string) {
  const value = new Date(`${date.slice(0, 10)}T00:00:00Z`)
  return Number.isNaN(value.getTime()) ? null : value
}

function formatDate(date: string, full = false) {
  const value = dateValue(date)
  return value ? (full ? fullDate : shortDate).format(value) : date
}

function latestDays(data: OverviewData): OverviewActivity[] {
  const available = [...data.activity].sort((a, b) => a.date.localeCompare(b.date))
  const end = available.at(-1)?.date ?? data.window.end
  const lastDate = end ? dateValue(end) : null
  if (!lastDate) return available.slice(-7)
  const byDate = new Map(available.map(day => [day.date.slice(0, 10), day]))
  return Array.from({ length: 7 }, (_, index) => {
    const date = new Date(lastDate.getTime() - (6 - index) * 86_400_000).toISOString().slice(0, 10)
    return byDate.get(date) ?? { date, count: 0, positive: 0, neutral: 0, negative: 0, unrated: 0 }
  })
}

function ratingNote(data: OverviewData) {
  if (data.product.source_type === 'steam') return null
  if (data.product.source_type === 'app_store') return 'Based on star ratings: 4–5 positive, 3 neutral, 1–2 negative. Missing ratings are unrated.'
  return 'Only source ratings are used. Reviews without a supported rating are unrated.'
}

export function ReviewActivity({ data }: { data: OverviewData }) {
  const id = useId()
  const days = latestDays(data)
  const series = sourceSentiments(data).filter(sentiment => sentiment !== 'unrated' || data.sentiment.unrated > 0 || days.some(day => day.unrated > 0))
  const ceiling = chartCeiling(Math.max(0, ...days.flatMap(day => series.map(sentiment => day[sentiment]))))
  const ticks = [ceiling, ceiling * 2 / 3, ceiling / 3, 0]
  const total = days.reduce((sum, day) => sum + day.count, 0)
  const range = days.length ? `${formatDate(days[0].date, true)} – ${formatDate(days[days.length - 1].date, true)}` : 'Date range unavailable'
  const summary = days.length
    ? `${number.format(total)} reviews from ${range}. Daily counts are grouped by ${series.map(sentiment => sentimentLabels[sentiment].toLowerCase()).join(', ')}. Dates use UTC.`
    : 'No dated reviews are available for this dataset.'

  return <section className="ov-panel ov-activity" aria-labelledby={`${id}-heading`}>
    <div className="ov-chart-heading">
      <div>
        <h2 className="ov-panel-heading" id={`${id}-heading`}>Review activity</h2>
        <p className="ov-muted ov-chart-subtitle">Latest 7 days <span className="ov-chart-date-range">{range}</span></p>
      </div>
      <ul className="ov-chart-legend" aria-label="Review sentiment legend">
        {series.map(sentiment => <li key={sentiment}>
          <span className={`ov-chart-key ov-tone-${sentiment}`} aria-hidden="true" />
          {sentimentLabels[sentiment]}
        </li>)}
      </ul>
    </div>
    {days.length ? <>
      <div className="ov-activity-chart">
        <div className="ov-chart-y-axis" aria-hidden="true">
          {ticks.map((tick, index) => <span key={tick} style={{ top: `${index * 100 / 3}%` }}>{number.format(tick)}</span>)}
        </div>
        {/* Each day's whole column is its hover target; the tooltip lists every series that day. */}
        <ChartHover count={days.length} label="Daily review counts" indexAt={(x) => Math.floor(x * days.length)}
          anchor={(index) => ({ x: (index + .5) / days.length, y: 1 - Math.max(0, ...series.map(sentiment => days[index][sentiment])) / ceiling })}
          readout={(index) => ({ title: formatDate(days[index].date, true), rows: [
            ...series.map(sentiment => ({ value: number.format(days[index][sentiment]), label: sentimentLabels[sentiment].toLowerCase(), tone: `ov-tone-${sentiment}` })),
            ...(series.length > 1 ? [{ value: number.format(days[index].count), label: 'reviews in all' }] : []),
          ] })}>
          {(active) => <svg className="ov-activity-plot" viewBox="0 0 700 128" preserveAspectRatio="none" role="img" aria-labelledby={`${id}-title ${id}-description`}>
            <title id={`${id}-title`}>Daily review counts</title>
            <desc id={`${id}-description`}>{summary}</desc>
            {active !== null && <rect className="ov-chart-band" x={active * 100} y="0" width="100" height="128" />}
            {ticks.map((tick, index) => <line key={tick} className="ov-chart-gridline" x1="0" x2="700" y1={index * 128 / 3} y2={index * 128 / 3} />)}
            {days.map((day, index) => <g key={day.date} className={active !== null && active !== index ? 'is-dim' : undefined}>
              {series.map((sentiment, seriesIndex) => {
                // A day's bars take up to 72% of its slot, 4 apart, and never grow past 30 wide.
                const barWidth = Math.min(30, (72 - (series.length - 1) * 4) / series.length)
                const groupWidth = series.length * barWidth + (series.length - 1) * 4
                const height = day[sentiment] / ceiling * 128
                return <rect key={sentiment} className={`ov-chart-bar ov-tone-${sentiment}`}
                  x={index * 100 + (100 - groupWidth) / 2 + seriesIndex * (barWidth + 4)} y={128 - height} width={barWidth} height={height} />
              })}
            </g>)}
          </svg>}
        </ChartHover>
        <div className="ov-chart-x-axis" aria-hidden="true">
          {days.map(day => <span key={day.date}><span className="ov-axis-month">{formatDate(day.date).split(' ')[0]} </span>{dateValue(day.date)?.getUTCDate() ?? day.date}</span>)}
        </div>
      </div>
      <p className="ov-muted ov-activity-caption">{total > 0 ? `${number.format(total)} reviews in this period` : 'No reviews in this period'} <span>Daily counts · UTC</span></p>
      <div className="sr-only"><table>
        <caption>Daily review counts for {range}</caption>
        <thead><tr><th scope="col">Date</th>{series.map(sentiment => <th scope="col" key={sentiment}>{sentimentLabels[sentiment]}</th>)}<th scope="col">Total</th></tr></thead>
        <tbody>{days.map(day => <tr key={day.date}><th scope="row">{formatDate(day.date, true)}</th>{series.map(sentiment => <td key={sentiment}>{day[sentiment]}</td>)}<td>{day.count}</td></tr>)}</tbody>
      </table></div>
    </> : <p className="ov-chart-empty">No dated reviews available. Review activity will appear when this dataset includes review dates.</p>}
  </section>
}

function SentimentFace({ sentiment }: { sentiment: ReviewSentiment }) {
  return <svg className="ov-sentiment-face" width="30" height="30" viewBox="0 0 30 30" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
    <circle cx="15" cy="15" r="12" />
    <path d="M10 11.5v1M20 11.5v1" strokeLinecap="round" />
    {sentiment === 'positive' ? <path d="M9.5 18a6.3 6.3 0 0 0 11 0" strokeLinecap="round" />
      : sentiment === 'negative' ? <path d="M10 21a5.8 5.8 0 0 1 10 0" strokeLinecap="round" />
      : sentiment === 'unrated' ? <path d="M11 19h8m-8 4h8" strokeLinecap="round" />
      : <path d="M10 19h10" strokeLinecap="round" />}
  </svg>
}

export function ReviewSentimentChart({ data }: { data: OverviewData }) {
  const id = useId()
  const series = sourceSentiments(data).filter(sentiment => sentiment !== 'unrated' || data.sentiment.unrated > 0)
  const total = sentimentOrder.reduce((sum, sentiment) => sum + data.sentiment[sentiment], 0)
  const percentage = (value: number) => total ? Math.round(value / total * 100) : 0
  // Where each segment ends, in reviews from the bar's left end.
  const edges = series.map((_, index) => series.slice(0, index + 1).reduce((sum, sentiment) => sum + data.sentiment[sentiment], 0))

  return <section className="ov-panel ov-sentiment" aria-labelledby={`${id}-heading`}>
    <div className="ov-chart-heading">
      <h2 className="ov-panel-heading" id={`${id}-heading`}>Review sentiment</h2>
      <span className="ov-muted ov-sentiment-total">{number.format(total)} reviews · Full dataset</span>
    </div>
    {total > 0 ? <ChartHover count={series.length} label="Review sentiment distribution"
      indexAt={(x) => { const index = edges.findIndex(edge => x * total < edge); return index < 0 ? series.length - 1 : index }}
      anchor={(index) => ({ x: (edges[index] - data.sentiment[series[index]] / 2) / total, y: 0 })}
      readout={(index) => ({ title: sentimentLabels[series[index]], rows: [
        { value: number.format(data.sentiment[series[index]]), label: 'reviews', tone: `ov-tone-${series[index]}` },
        { value: `${percentage(data.sentiment[series[index]])}%`, label: `of ${number.format(total)}` },
      ] })}>
      {(active) => <svg className="ov-sentiment-bar" viewBox="0 0 1000 20" preserveAspectRatio="none" role="img" aria-labelledby={`${id}-title ${id}-description`}>
        <title id={`${id}-title`}>Review sentiment distribution</title>
        <desc id={`${id}-description`}>{series.map(sentiment => `${sentimentLabels[sentiment]}: ${number.format(data.sentiment[sentiment])} reviews, ${percentage(data.sentiment[sentiment])}%`).join('. ')}.</desc>
        {series.map((sentiment, index) => {
          const width = data.sentiment[sentiment] / total * 1000
          const x = (edges[index] - data.sentiment[sentiment]) / total * 1000
          return <rect key={sentiment} className={`ov-chart-bar ov-tone-${sentiment}${active !== null && active !== index ? ' is-dim' : ''}`} x={x} y="0" width={width} height="20" />
        })}
      </svg>}
    </ChartHover> : <div className="ov-sentiment-no-data">No reviews available</div>}
    <dl className={`ov-sentiment-metrics ov-sentiment-metrics-${series.length === 2 ? 'two' : series.length === 4 ? 'four' : 'three'}`}>
      {series.map(sentiment => <div className={`ov-sentiment-metric ov-tone-${sentiment}`} key={sentiment}>
        <SentimentFace sentiment={sentiment} />
        <div>
          <dt>{sentimentLabels[sentiment]}</dt>
          <dd><strong>{total ? `${percentage(data.sentiment[sentiment])}%` : '—'}</strong><span>{number.format(data.sentiment[sentiment])} reviews</span></dd>
        </div>
      </div>)}
    </dl>
    {ratingNote(data) && <p className="ov-muted ov-sentiment-note">{ratingNote(data)}</p>}
  </section>
}
