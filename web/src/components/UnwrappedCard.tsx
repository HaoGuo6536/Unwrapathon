import { memo } from 'react'
import type { UnwrappedCardData, UnwrappedData } from '../api/types'
import { CardVisual, ClockBackdrop } from './CardVisual'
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
  C1: 'reviews', C2: 'members', C3: 'share_of_all_polarity',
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
  if (card.card_id === 'C2' && finite(n.share_of_all_polarity)) {
    return [{ tone: 'lit', text: `${metricText('share', n.share_of_all_polarity)} of all negative reviews` }, { tone: 'base', text: 'the other negative reviews' }]
  }
  // C3's headline is already the share, so its legend names the two parts of the heart.
  if (card.card_id === 'C3' && finite(n.share_of_all_polarity)) {
    return [{ tone: 'lit', text: 'Mention this feature' }, { tone: 'base', text: 'Other positive reviews' }]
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
// The deck preloads every card once. Navigation only changes the slide wrappers; retain
// the drawings and review panels instead of rebuilding them per step. `play` turns true
// once the card's page has arrived and `active` while it is the current page; `flip` puts
// the visual on the left so the deck alternates sides.
export const UnwrappedCard = memo(function UnwrappedCard({ card, window, flip = false, play = true, active = true }: {
  card: UnwrappedCardData; window: UnwrappedData['window']; flip?: boolean; play?: boolean; active?: boolean
}) {
  const names = metricLabels[card.card_id] ?? {}
  const muted = !!card.withheld || card.verification.verdict === 'REJECTED'
  const key = headlineKeys[card.card_id]
  const headline = key && key in card.numbers && names[key] ? card.numbers[key] : undefined
  const times = card.card_id === 'C4' ? lift(card) : null
  return <article className={`unwrapped-card${muted ? ' is-muted' : ''}${flip ? ' is-flipped' : ''}`} data-card-id={card.card_id} data-verdict={card.verification.verdict}>
    {card.card_id === 'C6' && !muted && <ClockBackdrop play={play} />}
    {!card.withheld && <div className="card-heading"><VerdictBadge verdict={card.verification.verdict} /></div>}
    <h2>{cardTitle(card, window)}</h2>
    {card.withheld ? <p className="withheld-reason">{withheldText(card)}</p> : <>
      <div className="deck-lede">
        {card.card_id === 'C4' ? <>
          {times !== null && <p className="deck-number"><CountUp value={times} play={play} format={(value) => `${value.toFixed(1)}×`} /> <span className="metric-unit">Usual Negative Share</span></p>}
          {card.topic_label && <p className="summary">Driver: {card.topic_label}</p>}
          {!!card.numbers.app_version && <p className="deck-note">Version {String(card.numbers.app_version)}</p>}
        </> : <>
          {headline !== undefined && <p className="deck-number">{typeof headline === 'number'
            ? <CountUp value={headline} play={play} format={(value) => metricText(key, value)} /> : metricText(key, headline)} <span className="metric-unit">{names[key]}</span></p>}
          {/* The longest goodbye is one player's review: its topic is why they left. */}
          {card.topic_label && <p className="summary">{card.card_id === 'C6' ? `Why they quit: ${card.topic_label}` : card.topic_label}</p>}
        </>}
      </div>
      {!muted && <CardVisual card={card} window={window} legend={legendFor(card)} play={play} active={active} />}
      {card.card_id === 'C8' && card.note ? <RansomNote answer={card.note} showBadge={false} showTopics={false} />
        : <QuoteList label={{ label: card.title, summary: '', confidence: 0, citations: card.quotes.slice(0, 1) }} verification={card.verification} />}
      {card.topic_id && <p className="related"><a className="related-link" title={card.topic_label ?? card.topic_id} href={evidenceHref(card.topic_id, card.topic_id.startsWith('grp_') ? [] : [card.topic_id])}>
        See the evidence<span className="sr-only">: {shortLabel(card.topic_label ?? card.topic_id)}</span></a></p>}
    </>}
  </article>
})
