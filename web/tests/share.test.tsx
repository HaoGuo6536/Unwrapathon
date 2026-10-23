import { readFileSync } from 'node:fs'
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { bucketDates, frozenGate, percent, recentShare } from '../src/api/share'
import type { RunArtifact, TemporalState } from '../src/api/types'
import { InsightCard } from '../src/components/InsightCard'

const run = JSON.parse(readFileSync('../tests/fixtures/run_fixture.json', 'utf8')) as RunArtifact
const FROZEN = 'FALLBACK: temporal gate: memory frozen in 70.4% of theme-buckets'
// Hades-shaped: the gate froze at s = 0 while the theme held ~7% of each day's reviews.
const frozenState = (): TemporalState => ({
  ...structuredClone(run.themes[0].state!), origin: 1784851200, bucket_seconds: 86400,
  n: [0, 1, 2, 0, 1, 1, 0, 1, 0], x: [0, .1, .2, 0, .1, .1, 0, .1, 0], s: Array(9).fill(0),
})
beforeEach(() => { vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 404 }))) })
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
  it('reads the frozen-memory percentage only from that FALLBACK', () => {
    expect(frozenGate({ ...run.meta, fallbacks: ['FALLBACK: other: memory frozen in 9% of theme-buckets', FROZEN] })).toBe('70.4%')
    expect(frozenGate(run.meta)).toBeNull()
    expect(frozenGate(null)).toBeNull()
  })
  it('labels the first and last bucket in UTC', () => {
    expect(bucketDates(1784851200, 86400, 92)).toEqual(['Jul 24', 'Oct 23'])
    expect(bucketDates(null, 86400, 3)).toBeUndefined()
    expect(bucketDates(0, null, 3)).toBeUndefined()
  })
})

describe('share chart on a card', () => {
  it('headlines the observed share and explains a frozen memory line', () => {
    const { container } = render(<InsightCard insight={{ ...run.themes[0], state: frozenState() }} meta={{ ...run.meta, fallbacks: [FROZEN] }} />)
    expect(container.querySelector('.history-latest strong')?.textContent).toBe('7.1%')
    expect(container.querySelector('.history-latest')?.textContent).toContain('of reviews · last 7 days5 reviews · memory 0.0%')
    expect(screen.getByText('Gated memory frozen in 70.4% of theme-days at this review volume, so the line under-reads. Read the bars.')).toBeTruthy()
    expect(screen.getByRole('img', { name: /^Share of reviews per day over 9 buckets: .*latest share = 0\.0%; latest memory = 0\.0%; zero-based y axis from 0 to 20\.0%/ })).toBeTruthy()
    expect(container.querySelectorAll('rect.sparkline-bar')).toHaveLength(5)
    expect(container.querySelector('polyline')?.getAttribute('points')?.split(' ').every((point) => point.endsWith(',46'))).toBe(true)
    expect([...container.querySelectorAll('.sparkline-scale span')].map((item) => item.textContent)).toEqual(['20.0%', '0.0%'])
    expect([...container.querySelectorAll('.sparkline-dates span')].map((item) => item.textContent)).toEqual(['Jul 24', 'Aug 1'])
    expect(screen.queryByText(/latest strength/)).toBeNull()
  })
  it('omits the frozen note when the run has no such FALLBACK', () => {
    render(<InsightCard insight={{ ...run.themes[0], state: frozenState() }} meta={run.meta} />)
    expect(screen.queryByText(/Gated memory frozen/)).toBeNull()
  })
  it('falls back to the gated memory as a percentage when the server sends no shares', () => {
    const state = { ...structuredClone(run.themes[0].state!), x: undefined, n: undefined }
    const { container } = render(<InsightCard insight={{ ...run.themes[0], state }} meta={{ ...run.meta, fallbacks: [FROZEN] }} />)
    expect(container.querySelector('.history-latest')?.textContent).toBe('3.0%gated memory · latest')
    expect(screen.getByText('Gated memory over time')).toBeTruthy()
    expect(container.querySelector('rect.sparkline-bar')).toBeNull()
    expect(screen.queryByText(/Read the bars/)).toBeNull()
  })
})
