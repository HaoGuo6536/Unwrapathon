import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import type { OverviewData, SourceType } from '../src/api/types'
import { ReviewActivity, ReviewSentimentChart } from '../src/components/OverviewCharts'

function fixture(source: SourceType = 'steam', counts = { positive: 8, neutral: 0, negative: 2, unrated: 0 }): OverviewData {
  const total = Object.values(counts).reduce((sum, count) => sum + count, 0)
  return {
    dataset: 'chart-fixture', product: { title: 'Example', source_type: source, source_uri: null },
    window: { start: '2026-10-18', end: '2026-10-24', days: 7 }, total_reviews: total, matched_reviews: total,
    sentiment: counts, activity: [{ date: '2026-10-24', count: total, ...counts }], keywords: [],
    capabilities: { ratings: source === 'app_store', helpful_votes: false }, coverage: 'all_retained',
    coverage_note: null, excluded_records: 0, reviews: [], offset: 0, limit: 6,
  }
}
function charts(data: OverviewData) {
  render(<><ReviewActivity data={data} /><ReviewSentimentChart data={data} /></>)
  return {
    activity: screen.getByRole('region', { name: 'Review activity' }),
    sentiment: screen.getByRole('region', { name: 'Review sentiment' }),
  }
}
function metric(region: HTMLElement, name: string) {
  return within(region).getByText(name, { selector: 'dt' }).parentElement!
}

afterEach(cleanup)

it('presents Steam recommendations as positive and negative throughout both charts', () => {
  const { activity, sentiment } = charts(fixture())
  expect(activity.textContent).not.toMatch(/neutral|unrated/i)
  expect(sentiment.textContent).not.toMatch(/neutral/i)
  expect(within(activity).getAllByRole('columnheader').map(header => header.textContent)).toEqual(['Date', 'Positive', 'Negative', 'Total'])
  expect(within(activity).getByRole('list', { name: 'Review sentiment legend' }).textContent).toBe('PositiveNegative')
  expect(within(sentiment).getAllByRole('term').map(term => term.textContent)).toEqual(['Positive', 'Negative'])
  expect(metric(sentiment, 'Positive').textContent).toContain('80%8 reviews')
  expect(metric(sentiment, 'Negative').textContent).toContain('20%2 reviews')
  expect(within(sentiment).getByText('10 reviews · Full dataset')).toBeTruthy()
})

it('retains genuine neutral star ratings in the activity and sentiment charts', () => {
  const { activity, sentiment } = charts(fixture('app_store', { positive: 6, neutral: 3, negative: 1, unrated: 0 }))
  expect(within(activity).getAllByRole('columnheader').map(header => header.textContent)).toEqual(['Date', 'Positive', 'Neutral', 'Negative', 'Total'])
  const latest = within(activity).getByRole('rowheader', { name: 'Oct 24, 2026' }).closest('tr')!
  expect(within(latest).getAllByRole('cell').map(cell => cell.textContent)).toEqual(['6', '3', '1', '10'])
  expect(within(activity).getByRole('list', { name: 'Review sentiment legend' }).textContent).toBe('PositiveNeutralNegative')
  expect(within(sentiment).getAllByRole('term').map(term => term.textContent)).toEqual(['Positive', 'Neutral', 'Negative'])
  expect(metric(sentiment, 'Neutral').textContent).toContain('30%3 reviews')
  expect(within(sentiment).getByText(/4–5 positive, 3 neutral, 1–2 negative/)).toBeTruthy()
})

it('keeps unrated Steam reviews visible and includes them in the percentage denominator', () => {
  const { activity, sentiment } = charts(fixture('steam', { positive: 6, neutral: 0, negative: 2, unrated: 2 }))
  expect(activity.textContent).not.toMatch(/neutral/i)
  expect(sentiment.textContent).not.toMatch(/neutral/i)
  expect(within(activity).getAllByRole('columnheader').map(header => header.textContent)).toEqual(['Date', 'Positive', 'Negative', 'Unrated', 'Total'])
  expect(within(sentiment).getAllByRole('term').map(term => term.textContent)).toEqual(['Positive', 'Negative', 'Unrated'])
  expect(metric(sentiment, 'Positive').textContent).toContain('60%6 reviews')
  expect(metric(sentiment, 'Negative').textContent).toContain('20%2 reviews')
  expect(metric(sentiment, 'Unrated').textContent).toContain('20%2 reviews')
  expect(within(sentiment).getByText('10 reviews · Full dataset')).toBeTruthy()
  const latest = within(activity).getByRole('rowheader', { name: 'Oct 24, 2026' }).closest('tr')!
  expect(within(latest).getAllByRole('cell').map(cell => cell.textContent)).toEqual(['6', '2', '2', '10'])
})

it('preserves the full total rather than redistributing any unsupported Steam neutral count', () => {
  const { activity, sentiment } = charts(fixture('steam', { positive: 6, neutral: 2, negative: 2, unrated: 0 }))
  expect(activity.textContent).not.toMatch(/neutral/i)
  expect(sentiment.textContent).not.toMatch(/neutral/i)
  expect(metric(sentiment, 'Positive').textContent).toContain('60%6 reviews')
  expect(metric(sentiment, 'Negative').textContent).toContain('20%2 reviews')
  expect(within(sentiment).getByText('10 reviews · Full dataset')).toBeTruthy()
  const latest = within(activity).getByRole('rowheader', { name: 'Oct 24, 2026' }).closest('tr')!
  expect(within(latest).getAllByRole('cell').map(cell => cell.textContent)).toEqual(['6', '2', '10'])
})
