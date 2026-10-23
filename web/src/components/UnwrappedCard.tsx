import type { UnwrappedCardData, UnwrappedData } from '../api/types'
import { QuoteList } from './QuoteList'
import { RansomNote } from './RansomNote'
import { cardTitle, evidenceHref, humanDate, metricLabels, shortLabel, windowText } from '../presentation'
import { useEvidenceLabels } from './EvidenceLabels'
import { VerdictBadge } from './VerdictBadge'

function metricText(key: string, value: unknown): string {
  if (value === null) return 'unavailable'
  if (typeof value === 'number') {
    if (key.includes('share') && !key.includes('lift')) return `${(value * 100).toFixed(1)}%`
    return value.toLocaleString('en-US', { maximumFractionDigits: key === 'growth_ratio' ? 2 : 0 }) + (key === 'growth_ratio' ? '×' : '')
  }
  if (key === 'busiest_day') return humanDate(String(value))
  return typeof value === 'object' ? JSON.stringify(value) : String(value)
}
const headlineKeys: Record<string, string> = {
  C1: 'reviews', C2: 'members', C3: 'members', C4: 'negative_share',
  C5: 'helpful_votes', C6: 'playtime_hours', C7: 'growth_ratio',
}
export function UnwrappedCard({ card, window }: { card: UnwrappedCardData; window: UnwrappedData['window'] }) {
  const labels = useEvidenceLabels()
  const names = metricLabels[card.card_id] ?? {}
  const muted = !!card.withheld || card.verification.verdict === 'REJECTED'
  const key = headlineKeys[card.card_id]
  return <article className={`insight-card unwrapped-card ${muted ? 'is-muted' : ''}`} data-card-id={card.card_id} data-verdict={card.verification.verdict}>
    <div className="card-heading"><p className="eyebrow">{card.card_id === 'C4' && !card.withheld ? 'Your worst period' : 'Your feedback, unwrapped'}</p>
      {!card.withheld && <VerdictBadge verdict={card.verification.verdict} />}</div>
    <h2>{cardTitle(card, window)}</h2>
    <p className="muted">{windowText(window)}</p>
    {card.withheld ? <p className="withheld-reason">{card.withheld}</p> : <>
      {card.card_id === 'C4' ? <>
        <p className="summary">{metricText('reviews', card.numbers.reviews)} reviews · {Math.round(Number(card.numbers.negative_share) * 100)}% negative ({Math.round(Number(card.numbers.window_negative_share) * 100)}% usual)</p>
        {card.topic_label && <p className="summary">Driver: {card.topic_label}</p>}
        {!!card.numbers.app_version && <p>Version {String(card.numbers.app_version)}</p>}
      </> : <>
        {key && key in card.numbers && names[key] && <p className="deck-number">{metricText(key, card.numbers[key])}<span>{names[key]}</span></p>}
        {card.topic_label && <p className="summary">{card.topic_label}</p>}
      </>}
      {card.card_id === 'C8' && card.note ? <RansomNote answer={card.note} showBadge={false} /> : <>
        <dl className="deck-metrics">{Object.entries(card.numbers).filter(([name, value]) => name !== key && names[name] && (name !== 'unrated' || Number(value) > 0)).map(([name, value]) => <div key={name}>
          <dt>{names[name]}</dt><dd>{metricText(name, value)}</dd></div>)}</dl>
        <QuoteList label={{ label: card.title, summary: '', confidence: 0, citations: card.quotes.slice(0, 3) }} verification={card.verification} explanation={card.verification.explanation} />
      </>}
      <p className="related">{[...new Set([...(card.topic_id ? [card.topic_id] : []), ...Object.values(card.quote_topic_ids)])].map((id) =>
        <a key={id} className="related-link" title={(id === card.topic_id && card.topic_label) || labels[id] || id} href={evidenceHref(id, id.startsWith('grp_') ? [] : [id])}>See the evidence: {shortLabel((id === card.topic_id && card.topic_label) || labels[id] || id)}</a>)}</p>
    </>}
    <details className="computation"><summary>How this was computed</summary><p>{card.rule}</p>
      {[card.numbers, card.parameters].map((values, section) => <dl key={section}>{Object.entries(values).map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{JSON.stringify(value)}</dd></div>)}</dl>)}
    </details>
  </article>
}
