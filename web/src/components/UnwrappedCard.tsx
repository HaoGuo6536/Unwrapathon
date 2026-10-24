import type { UnwrappedCardData, UnwrappedData } from '../api/types'
import { CardVisual } from './CardVisual'
import type { LegendItem } from './CardVisual'
import { CountUp } from './CountUp'
import { QuoteList } from './QuoteList'
import { RansomNote } from './RansomNote'
import { cardTitle, evidenceHref, humanDate, metricLabels, shortLabel, withheldText } from '../presentation'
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
  C1: 'reviews', C2: 'members', C3: 'members',
  C5: 'helpful_votes', C6: 'playtime_hours', C7: 'growth_ratio',
}
const finite = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value)
// Supporting figures label the runs of the card's visual instead of sitting in a metric row.
function legendFor(card: UnwrappedCardData): LegendItem[] {
  const n = card.numbers
  if (card.card_id === 'C1') return [
    ...(finite(n.positive_share) ? [{ tone: 'a', text: `${metricText('share', n.positive_share)} positive` } as const] : []),
    ...(finite(n.neutral) && finite(n.unrated) && n.neutral + n.unrated > 0 ? [{ tone: 'base', text: `${(n.neutral + n.unrated).toLocaleString('en-US')} neutral or unrated` } as const] : []),
    ...(finite(n.negative_share) ? [{ tone: 'ink', text: `${metricText('share', n.negative_share)} negative` } as const] : []),
  ]
  if ((card.card_id === 'C2' || card.card_id === 'C3') && finite(n.share_of_all_polarity)) {
    const polarity = card.card_id === 'C2' ? 'negative' : 'positive'
    return [{ tone: 'lit', text: `${metricText('share', n.share_of_all_polarity)} of all ${polarity} reviews` }, { tone: 'base', text: `the other ${polarity} reviews` }]
  }
  if (card.card_id === 'C5' && finite(n.helpful_votes) && n.helpful_votes > 0) {
    return [{ tone: 'lit', text: n.helpful_votes <= 400 ? 'One ball is one helpful vote' : `One ball is about ${Math.round(n.helpful_votes / 400)} helpful votes` }]
  }
  return []
}
// C4's headline is how many times the usual negative share the bad period reached; the
// jars beside it show the two shares themselves.
function lift(card: UnwrappedCardData): number | null {
  const n = card.numbers
  if (finite(n.negative_share_lift)) return n.negative_share_lift
  return finite(n.negative_share) && finite(n.window_negative_share) && n.window_negative_share > 0 ? n.negative_share / n.window_negative_share : null
}
export function UnwrappedCard({ card, window }: { card: UnwrappedCardData; window: UnwrappedData['window'] }) {
  const names = metricLabels[card.card_id] ?? {}
  const muted = !!card.withheld || card.verification.verdict === 'REJECTED'
  const key = headlineKeys[card.card_id]
  const headline = key && key in card.numbers && names[key] ? card.numbers[key] : undefined
  const times = card.card_id === 'C4' ? lift(card) : null
  return <article className={`unwrapped-card ${muted ? 'is-muted' : ''}`} data-card-id={card.card_id} data-verdict={card.verification.verdict}>
    {!card.withheld && <div className="card-heading"><VerdictBadge verdict={card.verification.verdict} /></div>}
    <h2>{cardTitle(card, window)}</h2>
    {card.withheld ? <p className="withheld-reason">{withheldText(card)}</p> : <>
      <div className="deck-lede">
        {card.card_id === 'C4' ? <>
          {times !== null && <p className="deck-number"><CountUp value={times} format={(value) => `${value.toFixed(1)}×`} /><span>the usual negative share</span></p>}
          {card.topic_label && <p className="summary">Driver: {card.topic_label}</p>}
          {!!card.numbers.app_version && <p className="deck-note">Version {String(card.numbers.app_version)}</p>}
        </> : <>
          {headline !== undefined && <p className="deck-number">{typeof headline === 'number'
            ? <CountUp value={headline} format={(value) => metricText(key, value)} /> : metricText(key, headline)}<span>{names[key]}</span></p>}
          {card.topic_label && <p className="summary">{card.topic_label}</p>}
        </>}
      </div>
      {!muted && <CardVisual card={card} window={window} legend={legendFor(card)} />}
      {card.card_id === 'C8' && card.note ? <RansomNote answer={card.note} showBadge={false} showTopics={false} />
        : <QuoteList label={{ label: card.title, summary: '', confidence: 0, citations: card.quotes.slice(0, 1) }} verification={card.verification} />}
      {card.topic_id && <p className="related"><a className="related-link" title={card.topic_label ?? card.topic_id} href={evidenceHref(card.topic_id, card.topic_id.startsWith('grp_') ? [] : [card.topic_id])}>
        See the evidence<span className="sr-only">: {shortLabel(card.topic_label ?? card.topic_id)}</span></a></p>}
    </>}
  </article>
}
