import type { CSSProperties } from 'react'
import type { UnwrappedCardData, UnwrappedData } from './api/types'

export const NOTE_DISCLAIMER = "Every fragment is a real review. The order is the bot's."
export const NO_FRAGMENTS_TEXT = "The reviews don't have the words for that."

// Stable FNV-style text hash; no randomness, remote fonts, or dataset-specific styling.
export function fragmentStyle(text: string): CSSProperties {
  let hash = 2166136261
  for (const character of text) hash = Math.imul(hash ^ character.codePointAt(0)!, 16777619) >>> 0
  return {
    '--tile-tilt': `${hash % 5 - 2}deg`,
    backgroundColor: ['#fff0b5', '#f7dce5', '#dcece8', '#e0e8ff'][hash % 4],
    color: '#141c24',
    fontFamily: ['Georgia, serif', 'var(--font-display)', 'var(--font-ui)'][hash % 3],
  } as CSSProperties
}

// Shares side by side (the Highlights jars): whole percents, unless two different shares
// would read the same (1.4% and 1.2% both "1%"); then one decimal, or two if that still ties.
export function shareLabels(values: number[]): string[] {
  let labels = values.map((value) => `${Math.round(value * 100)}%`)
  for (const digits of [1, 2]) {
    if (new Set(labels).size === new Set(values).size) break
    labels = values.map((value) => `${(value * 100).toFixed(digits)}%`)
  }
  return labels
}
// A review's own page on its store (Steam, Google Play), opened directly; only web links count.
export function webSource(uri: string | null | undefined): string | undefined {
  try { return uri && ['https:', 'http:'].includes(new URL(uri).protocol) ? uri : undefined } catch { return undefined }
}
// A topic (or a theme, by the topic holding it) on the Topics page itself, with a way back
// to Highlights, where these links live.
export function topicHref(id: string) {
  return `#/topics?topic=${encodeURIComponent(id)}&from=highlights`
}

export function humanDate(value: string | number | null, year = true): string {
  if (value === null) return 'unavailable'
  const date = new Date(typeof value === 'number' ? value * 1000 : /^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T00:00:00Z` : value)
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleDateString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric', ...(year ? { year: 'numeric' } : {}) })
}
export function windowText(window: UnwrappedData['window']): string {
  const sameYear = window.start?.slice(0, 4) === window.end?.slice(0, 4)
  return `${humanDate(window.start, !sameYear)} – ${humanDate(window.end)}`
}
export function cardTitle(card: UnwrappedCardData, window: UnwrappedData['window']): string {
  // The deck's own names; the artifact's titles stay as the pipeline wrote them.
  if (card.card_id === 'C1') return 'Feedback Summary'
  if (card.card_id === 'C2') return 'Top Complaints:'
  if (card.card_id === 'C3') return 'Most Loved Feature:'
  if (card.card_id === 'C5') return 'Most Helpful'
  if (card.withheld && card.card_id === 'C4') return 'Nothing broke this window'
  if (!card.withheld && card.card_id === 'C4') {
    const start = String(card.numbers.period_start ?? card.parameters.period_start ?? '')
    const kind = card.numbers.period_kind ?? card.parameters.period_kind
    if (start) {
      if (kind === 'week') return `Week of ${humanDate(start, false)}`
      if (kind === 'month') return new Date(`${start}T00:00:00Z`).toLocaleDateString('en-US', { timeZone: 'UTC', month: 'long' })
      return humanDate(start, false)
    }
  }
  let title = card.title
  for (const value of [window.start, window.end]) if (value) title = title.replaceAll(value, humanDate(value, false))
  // The deck names the window once above the cards, so a title ending in it drops the repeat.
  const repeat = window.start && window.end ? ` from ${humanDate(window.start, false)} to ${humanDate(window.end, false)}` : ''
  return repeat && title.endsWith(repeat) && title.length > repeat.length ? title.slice(0, -repeat.length) : title
}
// Withheld cards make no claim; one plain line says so instead of the rule that withheld them.
export function withheldText(card: UnwrappedCardData): string {
  if (card.card_id === 'C4') return 'No day stood out enough to name.'
  if (card.card_id === 'C8') return 'No checked note for this dataset yet.'
  return 'Not enough evidence for this card in this window.'
}
export const shortLabel = (label: string) => label.length > 48 ? `${label.slice(0, 47).trimEnd()}…` : label

export const metricLabels: Record<string, Record<string, string>> = {
  C1: { reviews: 'Reviews', negative: 'Negative reviews', positive: 'Positive reviews', neutral: 'Neutral reviews', negative_share: 'Negative', positive_share: 'Positive', busiest_day: 'Busiest day', busiest_day_reviews: 'Reviews that day', unrated: 'Unrated reviews' },
  C2: { members: 'Negative Reviews', all_polarity_reviews: 'Negative reviews overall', share_of_all_polarity: 'Share of all negative reviews', topic_negative_share: 'Negative within this topic', topic_reviews: 'Reviews about this topic' },
  C3: { members: 'Positive Reviews', all_polarity_reviews: 'Positive reviews overall', share_of_all_polarity: 'of Positive Reviews Mention It', topic_negative_share: 'Negative within this topic', topic_reviews: 'Reviews about this topic' },
  C4: {}, C5: { helpful_votes: 'Helpful Votes' }, C6: { playtime_hours: 'Hours Played' },
  C7: { growth_ratio: 'Review Share Growth', first_share: 'Share in the first third', last_share: 'Share in the last third', first_members: 'Topic reviews in the first third', last_members: 'Topic reviews in the last third' }, C8: {},
}
