import { readFileSync } from 'node:fs'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import type { OverviewData, RunArtifact, Topic } from '../src/api/types'
import { ReviewActivity, ReviewSentimentChart } from '../src/components/OverviewCharts'
import { Sparkline } from '../src/components/Sparkline'
import { TopicCharts } from '../src/components/TopicCharts'

const run = JSON.parse(readFileSync('../tests/fixtures/run_fixture.json', 'utf8')) as RunArtifact
afterEach(cleanup)
// jsdom has no layout: give a hover layer the box its plot would fill.
function sized(element: Element, width: number, height: number) {
  element.getBoundingClientRect = () => ({ left: 0, top: 0, right: width, bottom: height, width, height, x: 0, y: 0, toJSON() {} }) as DOMRect
  return element
}
const tip = () => document.querySelector('.chart-tip')?.textContent ?? null
function overview(): OverviewData {
  const activity = Array.from({ length: 7 }, (_, i) => ({ date: `2026-10-${18 + i}`, count: 10 + i, positive: 8 + i, neutral: 0, negative: 2, unrated: 0 }))
  return {
    dataset: 'hover', product: { title: 'Example', source_type: 'steam', source_uri: null }, window: { start: '2026-10-18', end: '2026-10-24', days: 7 },
    total_reviews: 91, matched_reviews: 91, sentiment: { positive: 77, neutral: 0, negative: 14, unrated: 0 }, activity, keywords: [],
    capabilities: { ratings: false, helpful_votes: false }, coverage: 'all_retained', coverage_note: null, excluded_records: 0, reviews: [], offset: 0, limit: 6,
  }
}

it('Review activity reads out every series for the day under the pointer, on thicker bars', () => {
  render(<ReviewActivity data={overview()} />)
  // Two series: each bar is 30 of a day's 100 units (it was 13).
  expect(document.querySelector('.ov-chart-bar')?.getAttribute('width')).toBe('30')
  const layer = sized(screen.getByLabelText(/^Daily review counts\./), 700, 128)
  expect(tip()).toBeNull()
  // Anywhere in the last day's column, not only on a bar.
  fireEvent.pointerMove(layer, { clientX: 650, clientY: 5 })
  expect(tip()).toBe('Oct 24, 202614 positive2 negative16 reviews in all')
  expect(document.querySelectorAll('.ov-activity-plot g.is-dim')).toHaveLength(6)
  expect(document.querySelector('.ov-chart-band')).toBeTruthy()
  fireEvent.pointerLeave(layer)
  expect(tip()).toBeNull()
})

it('keyboard focus reads the same values with the arrow keys, without turning the page', () => {
  render(<ReviewActivity data={overview()} />)
  const layer = screen.getByLabelText(/^Daily review counts\./)
  fireEvent.focus(layer)
  expect(tip()).toMatch(/^Oct 24, 2026/)
  const left = fireEvent.keyDown(layer, { key: 'ArrowLeft' })
  expect(left).toBe(false) // handled, so the deck or topic track does not move as well
  expect(tip()).toMatch(/^Oct 23, 202613 positive/)
  fireEvent.keyDown(layer, { key: 'Home' })
  expect(tip()).toMatch(/^Oct 18, 20268 positive/)
  fireEvent.blur(layer)
  expect(tip()).toBeNull()
})

it('Review sentiment reads out the segment under the pointer', () => {
  render(<ReviewSentimentChart data={overview()} />)
  const layer = sized(screen.getByLabelText(/^Review sentiment distribution\./), 1000, 20)
  fireEvent.pointerMove(layer, { clientX: 900, clientY: 10 })
  expect(tip()).toBe('Negative14 reviews15% of 91')
  fireEvent.pointerMove(layer, { clientX: 100, clientY: 10 })
  expect(tip()).toBe('Positive77 reviews85% of 91')
})

it('topic charts read out a bar slot, and the nearest point that has a value', () => {
  const base = structuredClone(run.topics!.find((value) => value.state)!)
  const topic = { ...base, state: { ...base.state!, origin: Date.UTC(2026, 9, 1) / 1000, bucket_seconds: 86400, n: [1, 4, 2], x: [0.1, 0.4, NaN] } } as Topic
  render(<TopicCharts topic={topic} />)
  // The charts open on weeks; read the days.
  for (const group of screen.getAllByRole('radiogroup')) fireEvent.click(within(group).getByRole('radio', { name: 'day' }))
  const bars = sized(screen.getByLabelText(/^Reviews per day over 3 days\./), 100, 120)
  fireEvent.pointerMove(bars, { clientX: 90, clientY: 100 })
  expect(tip()).toBe('Oct 32 reviews2.3 7-day avg')
  expect(document.querySelector('.tc-bar.is-active')).toBeTruthy()
  fireEvent.pointerLeave(bars)
  // The last day has no share, so the pointer there reads the day before.
  const share = sized(screen.getByLabelText(/^Share of each day's reviews over 3 days\./), 100, 120)
  fireEvent.pointerMove(share, { clientX: 95, clientY: 60 })
  expect(tip()).toBe('Oct 240.0% of the day’s reviews')
  expect(document.querySelector('.tc-hair')).toBeTruthy()
})

it('sparklines read out the nearest bucket by its date', () => {
  render(<Sparkline values={[1, 2, 3]} bars={[1, 2, 5]} label="Share of reviews per day" labelAt={(i) => `Oct ${i + 1}`} />)
  const layer = sized(screen.getByLabelText(/^Share of reviews per day\./), 240, 50)
  fireEvent.pointerMove(layer, { clientX: 230, clientY: 20 })
  expect(tip()).toBe('Oct 35 daily share3 smoothed share (EMA)')
  expect(document.querySelector('.sparkline-point')).toBeTruthy()
})

it('slides a tooltip back inside the chart instead of letting it cross the edge', () => {
  render(<ReviewActivity data={overview()} />)
  const layer = sized(screen.getByLabelText(/^Daily review counts\./), 700, 128)
  Object.defineProperty(layer, 'clientWidth', { value: 700, configurable: true })
  Object.defineProperty(HTMLElement.prototype, 'offsetWidth', { configurable: true, get() { return this.classList.contains('chart-tip') ? 200 : 0 } })
  try {
    // The last day centres at 650 of 700: a 200-wide tooltip would end at 750, so it moves 50 left.
    fireEvent.pointerMove(layer, { clientX: 650, clientY: 5 })
    expect((document.querySelector('.chart-tip') as HTMLElement).style.getPropertyValue('--nudge')).toBe('-50px')
    // The first day centres at 50: it would start at -50, so it moves 50 right.
    fireEvent.pointerMove(layer, { clientX: 20, clientY: 5 })
    expect((document.querySelector('.chart-tip') as HTMLElement).style.getPropertyValue('--nudge')).toBe('50px')
  } finally {
    delete (HTMLElement.prototype as { offsetWidth?: number }).offsetWidth
  }
})
