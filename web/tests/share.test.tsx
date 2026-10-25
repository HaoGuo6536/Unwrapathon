import { readFileSync } from 'node:fs'
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { bucketDates, bucketUnit, percent, recentShare } from '../src/api/share'
import type { RunArtifact, TemporalState } from '../src/api/types'
import { InsightCard } from '../src/components/InsightCard'
import Shell from '../src/pages/Shell'

const run = JSON.parse(readFileSync('../tests/fixtures/run_fixture.json', 'utf8')) as RunArtifact
const FROZEN = 'FALLBACK: temporal gate: memory frozen in 70.4% of theme-buckets'
// Hades-shaped: the gate froze at s = 0 while the theme held ~7% of each day's reviews.
const frozenState = (): TemporalState => ({
  ...structuredClone(run.themes[0].state!), origin: 1784851200, bucket_seconds: 86400,
  n: [0, 1, 2, 0, 1, 1, 0, 1, 0], x: [0, .1, .2, 0, .1, .1, 0, .1, 0], s: Array(9).fill(0),
})
beforeEach(() => {
  window.location.hash = ''
  vi.stubGlobal('scrollTo', vi.fn())
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 404 })))
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('share helpers', () => {
  it.each([[0, '0.0%'], [.0743, '7.4%'], [.00002, '<0.1%'], [1, '100.0%'], [NaN, 'n/a']])('percent(%s) = %s', (value, text) => {
    expect(percent(value)).toBe(text)
  })
  it('averages the last 7 daily shares and sums their reviews', () => {
    expect(recentShare(frozenState())).toEqual({ share: expect.closeTo(.5 / 7, 10), reviews: 5, buckets: 7 })
    expect(recentShare({ ...frozenState(), x: [.2, .4], n: undefined })).toEqual({ share: expect.closeTo(.3, 10), reviews: null, buckets: 2 })
    expect(recentShare({ ...frozenState(), x: undefined })).toBeNull()
  })
  it('keeps daily and non-daily bucket labels explicit', () => {
    expect(bucketUnit(86400)).toBe('day')
    expect(bucketUnit(604800)).toBe('bucket')
    expect(bucketUnit(null)).toBe('bucket')
  })
  it('labels the first and last bucket in UTC', () => {
    expect(bucketDates(1784851200, 86400, 92)).toEqual(['Jul 24', 'Oct 23'])
    expect(bucketDates(null, 86400, 3)).toBeUndefined()
    expect(bucketDates(0, null, 3)).toBeUndefined()
  })
})

describe('share chart on a card', () => {
  it('headlines review counts and charts reviews per day with a 7-day average line', () => {
    const { container } = render(<InsightCard insight={{ ...run.themes[0], state: frozenState() }} meta={{ ...run.meta, fallbacks: [FROZEN] }} />)
    expect(container.querySelector('.history-latest strong')?.textContent).toBe('5')
    expect(container.querySelector('.history-latest')?.textContent).toBe('5reviews · last 7 days')
    expect(screen.getByRole('img', { name: /^Reviews per day over 9 buckets: bars are the reviews each day, the line is the 7-day average; latest count = 0; latest average = 1; zero-based y axis from 0 to 2/ })).toBeTruthy()
    expect(container.querySelectorAll('rect.sparkline-bar')).toHaveLength(5)
    expect([...container.querySelectorAll('.sparkline-dates span')].map((item) => item.textContent)).toEqual(['Jul 24', 'Aug 1'])
  })
  it('headlines observed share and labels the EMA line when the server sends no counts', () => {
    const { container } = render(<InsightCard insight={{ ...run.themes[0], state: { ...frozenState(), n: undefined } }} meta={{ ...run.meta, fallbacks: [FROZEN] }} />)
    expect(container.querySelector('.history-latest strong')?.textContent).toBe('7.1%')
    expect(container.querySelector('.history-latest')?.textContent).toBe('7.1%of reviews · last 7 days')
    // The legend and axis scale are removed; the accessible title still names both series and the scale.
    expect(screen.queryByText('daily share')).toBeNull()
    expect(screen.queryByText('smoothed share (EMA)')).toBeNull()
    expect(container.querySelector('.history-note')).toBeNull()
    expect(screen.getByRole('img', { name: /^Share of reviews per day over 9 buckets: .*the line is the smoothed share \(EMA\); latest share = 0\.0%; latest smoothed share = 0\.0%; zero-based y axis from 0 to 20\.0%/ })).toBeTruthy()
    expect(container.querySelectorAll('rect.sparkline-bar')).toHaveLength(5)
    expect(container.querySelector('polyline')?.getAttribute('points')?.split(' ').every((point) => point.endsWith(',46'))).toBe(true)
    expect(container.querySelector('.sparkline-scale')).toBeNull()
    expect([...container.querySelectorAll('.sparkline-dates span')].map((item) => item.textContent)).toEqual(['Jul 24', 'Aug 1'])
    expect(screen.queryByText(/latest strength/)).toBeNull()
  })
  it('omits the frozen note when the run has no such FALLBACK', () => {
    render(<InsightCard insight={{ ...run.themes[0], state: frozenState() }} meta={run.meta} />)
    expect(screen.queryByText(/Gated memory frozen/)).toBeNull()
  })
  it('falls back to smoothed share as a percentage when the server sends no shares', () => {
    const state = { ...structuredClone(run.themes[0].state!), x: undefined, n: undefined }
    const { container } = render(<InsightCard insight={{ ...run.themes[0], state }} meta={{ ...run.meta, fallbacks: [FROZEN] }} />)
    expect(container.querySelector('.history-latest')?.textContent).toBe('3.0%smoothed share · latest')
    expect(screen.getByText('Smoothed share over time')).toBeTruthy()
    expect(container.querySelector('rect.sparkline-bar')).toBeNull()
    expect(screen.queryByText(/Read the bars/)).toBeNull()
  })
})

it.each([
  ['ema_baseline', { alpha: 0.12 }, 'Smoothing: EMA (α 0.12)'],
  ['ema_baseline', null, 'Smoothing: EMA'],
  ['trained', null, 'Gate: trained'],
])('keeps the %s deployment line (policy %j) out of the footer', async (source, policy, text) => {
  const meta = { ...run.meta, dataset: run.dataset, gate_source: source, policy }
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url === '/api/themes') return new Response(JSON.stringify({ meta, themes: run.themes }), { status: 200 })
    if (url === '/api/topics') return new Response(JSON.stringify({ meta, topics: run.topics }), { status: 200 })
    return new Response('{}', { status: 404 })
  }))
  render(<Shell />)
  await screen.findAllByText(run.topics![0].label!.label)
  expect(document.querySelector('footer')).toBeNull()
  expect(document.body.textContent).not.toContain(text)
})
