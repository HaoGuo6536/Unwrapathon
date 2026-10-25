import { readFileSync } from 'node:fs'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { RunArtifact } from '../src/api/types'
import { InsightCard } from '../src/components/InsightCard'
import { TopicCard } from '../src/components/TopicCard'
import { TopicList } from '../src/components/TopicList'

const run = JSON.parse(readFileSync('../tests/fixtures/run_fixture.json', 'utf8')) as RunArtifact
const topic = () => structuredClone(run.topics!.find((value) => value.theme_ids.length === 2)!)
const countsLabel = 'Records per bucket (all member themes)'
// Topics served before PLAN-012 change 6 (or with no temporal.json) have no state.
const stateless = () => ({ ...topic(), state: null })
beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 404 })))
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('served topic list', () => {
  it('keeps server order and labels, with no member cards', () => {
    const topics = [...structuredClone(run.topics!)].reverse()
    const { container } = render(<TopicList topics={topics} themes={run.themes} meta={run.meta} />)
    expect([...container.querySelectorAll('.topic-card > article h2')].map((node) => node.textContent))
      .toEqual(topics.map((value) => value.label!.label))
    // Member themes stay on the topic's evidence page, not the Topics deck.
    expect(topics.some((value) => value.theme_ids.length > 1)).toBe(true)
    expect(container.querySelector('.member-disclosure, .topic-members')).toBeNull()
    expect(screen.queryByText(/member theme/)).toBeNull()
  })
  it('collapses topics set aside by the cap under Other topics (PLAN-020 D2)', () => {
    const topics = structuredClone(run.topics!)
    topics[1].set_aside = true
    const { container } = render(<TopicList topics={topics} themes={run.themes} meta={run.meta} />)
    const others = container.querySelector('details.other-topics') as HTMLElement
    expect(within(others).getByText('Other topics (1)')).toBeTruthy()
    expect(within(others).getByRole('heading', { name: topics[1].label!.label })).toBeTruthy()
    // One page per shown topic, then one page for the set-aside topics.
    expect(container.querySelectorAll('.topics-track > .topic-slide > .topic-card').length).toBe(1)
    expect(container.querySelectorAll('.topics-track > .topic-slide').length).toBe(2)
  })
  it('opens review summaries in a popup on the paged view, keeping the charts', () => {
    const value = { ...topic(), state: run.themes[0].state }
    const { container } = render(<TopicCard topic={value} themes={[]} meta={run.meta} paged />)
    const open = screen.getByRole('button', { name: 'Show review summaries' })
    expect(open.getAttribute('aria-haspopup')).toBe('dialog')
    expect(container.querySelector('.quote')).toBeNull()
    fireEvent.click(open)
    const dialog = container.querySelector('dialog.summaries-dialog') as HTMLDialogElement
    expect(dialog).toBeTruthy()
    expect(within(dialog).getByRole('heading', { name: value.label!.label })).toBeTruthy()
    expect(dialog.querySelectorAll('.quote').length).toBe(value.label!.citations.length + value.verification!.failures.length)
    expect(container.querySelector('.topic-charts')).toBeTruthy()
    fireEvent.click(within(dialog).getByRole('button', { name: 'Close' }))
    expect(container.querySelector('dialog')).toBeNull()
  })
  it('picks day, week or month in each chart title', () => {
    const state = { ...structuredClone(run.themes[0].state!), origin: 1791936000, bucket_seconds: 86400, n: [2, 10, 21, 13, 17, 11, 6, 7, 9], x: [.1, .1, .3, .2, .2, .2, .1, .1, .2] }
    const { container } = render(<TopicCard topic={{ ...topic(), state }} themes={[]} meta={run.meta} paged />)
    const [reviews, share] = screen.getAllByRole('radiogroup')
    // Both charts open on weeks. Oct 14-22 2026 starts on a Wednesday: weeks from Oct 12 and Oct 19.
    expect(within(reviews).getByRole('radio', { name: 'week' }).getAttribute('aria-checked')).toBe('true')
    expect(screen.getByRole('img', { name: /^Reviews per week over 2 weeks/ })).toBeTruthy()
    expect(container.querySelectorAll('.tc-bar')).toHaveLength(2)
    fireEvent.click(within(reviews).getByRole('radio', { name: 'day' }))
    expect(within(reviews).getByRole('radio', { name: 'day' }).getAttribute('aria-checked')).toBe('true')
    expect(container.querySelectorAll('.tc-bar')).toHaveLength(9)
    // The other chart keeps its own pick.
    expect(within(share).getByRole('radio', { name: 'week' }).getAttribute('aria-checked')).toBe('true')
    fireEvent.keyDown(within(share).getByRole('radio', { name: 'week' }), { key: 'ArrowRight' })
    expect(screen.getByRole('img', { name: /^Share of each month's reviews over 1 month/ })).toBeTruthy()
  })
  it.each([
    // Visible text is the share alone; the sr-only tail says which way it points.
    [{ positive: 2, neutral: 1, negative: 7, unrated: 0 }, 'bad', '70% of rated reviews are negative'],
    [{ positive: 6, neutral: 0, negative: 4, unrated: 3 }, 'good', '60% of rated reviews are positive'],
    [{ positive: 5, neutral: 1, negative: 4, unrated: 0 }, 'mixed', '50% positive, 40% negative'],
    [{ positive: 0, neutral: 0, negative: 0, unrated: 9 }, 'mixed', 'No star ratings'],
  ])('colours the charts by the topic tone %j', (sentiment, tone, text) => {
    const { container } = render(<TopicCard topic={{ ...topic(), state: run.themes[0].state, sentiment }} themes={[]} meta={run.meta} paged />)
    expect(container.querySelector('.topic-charts')?.classList.contains(`tone-${tone}`)).toBe(true)
    expect(container.querySelector('.topic-tone')?.textContent).toBe(text)
  })
  it('shows quotes without a popup button off the paged view', () => {
    const { container } = render(<TopicCard topic={topic()} themes={[]} meta={run.meta} />)
    expect(screen.queryByRole('button', { name: 'Show review summaries' })).toBeNull()
    expect(container.querySelector('.quote')).toBeTruthy()
  })
  it('shows the exact empty state', () => {
    render(<TopicList topics={[]} themes={run.themes} meta={run.meta} />)
    expect(screen.getByText('No topics in this run.')).toBeTruthy()
    expect(document.querySelector('article')).toBeNull()
  })
  it('includes the topic ID in an unlabelled header', () => {
    const value = { ...topic(), label: null, verification: null }
    render(<TopicCard topic={value} themes={[]} meta={run.meta} />)
    expect(screen.getByRole('heading', { name: `Unlabelled topic · ${value.topic_id}` })).toBeTruthy()
    expect(document.querySelector('[data-verdict="UNLABELLED"].is-muted')).toBeTruthy()
  })
  it('does not claim no attempt when an unlabelled topic has a verification explanation', () => {
    const value = { ...topic(), label: null }
    render(<TopicCard topic={value} themes={[]} meta={run.meta} />)
    expect(screen.getByText(value.verification!.explanation)).toBeTruthy()
    expect(screen.queryByText('No label attempt recorded.')).toBeNull()
  })
})

describe('combined topic history', () => {
  it('zero-fills the full grid using string keys, ignoring counts outside it', () => {
    const value = { ...stateless(), bucket_counts: { '1': 2, '3': 4, '7': 99 } }
    const { container } = render(<TopicCard topic={value} themes={[]} meta={{ ...run.meta, latest_bucket: 4, bucket_seconds: null, bucket_origin: null }} />)
    expect(screen.getByText(countsLabel)).toBeTruthy()
    expect(screen.getByRole('img', { name: /Records per bucket.*5 buckets; latest count = 0/ })).toBeTruthy()
    expect(container.querySelector('polyline')?.getAttribute('points')).toBe('4,46 62,25 120,46 178,4 236,46')
    expect(screen.queryByRole('img', { name: /^Share of reviews per/ })).toBeNull()
  })
  it.each([null, undefined])('draws nothing without latest_bucket (%s)', (latest_bucket) => {
    render(<TopicCard topic={stateless()} themes={[]} meta={{ ...run.meta, latest_bucket: latest_bucket as null }} />)
    expect(screen.queryByRole('img')).toBeNull()
    expect(screen.queryByText(countsLabel)).toBeNull()
  })
  it.each([{}, undefined])('draws nothing without counts (%s)', (bucket_counts) => {
    render(<TopicCard topic={{ ...stateless(), bucket_counts: bucket_counts! }} themes={[]} meta={run.meta} />)
    expect(screen.queryByRole('img')).toBeNull()
    expect(screen.queryByText(countsLabel)).toBeNull()
  })
  it('draws nothing without metadata', () => {
    render(<TopicCard topic={stateless()} themes={[]} meta={null} />)
    expect(screen.queryByRole('img')).toBeNull()
  })
  it('accepts bucket zero and keeps explicitly zero counts on the baseline', () => {
    const { container } = render(<TopicCard topic={{ ...stateless(), bucket_counts: { '0': 0 } }} themes={[]} meta={{ ...run.meta, latest_bucket: 0 }} />)
    expect(container.querySelector('circle')?.getAttribute('cy')).toBe('46')
    expect(screen.getByText(countsLabel)).toBeTruthy()
  })
  it('prefers the state share chart when a topic has state', () => {
    render(<TopicCard topic={{ ...stateless(), state: run.themes[0].state }} themes={[]} meta={run.meta} />)
    // Daily counts give the topic its chart panels in place of the sparkline.
    expect(screen.getByRole('img', { name: /^Reviews per week over \d+ weeks? Bars are the reviews each week/ })).toBeTruthy()
    expect(screen.getByRole('img', { name: /^Share of each week's reviews over \d+ weeks?/ })).toBeTruthy()
    expect(screen.queryByText(countsLabel)).toBeNull()
  })
  it('does not add a counts history to a theme without state', () => {
    render(<InsightCard insight={{ ...run.themes[0], state: null }} meta={run.meta} />)
    expect(screen.queryByRole('img')).toBeNull()
    expect(screen.queryByText(countsLabel)).toBeNull()
  })
})

describe('Shifting is driven only by drift.shifting', () => {
  for (const kind of ['topic', 'theme'] as const) {
    it.each([undefined, false, true])(`${kind}: shifting=%s`, (shifting) => {
      const drift = shifting === undefined ? undefined : { delta: .2, p: .01, shifting }
      render(kind === 'topic'
        ? <TopicCard topic={{ ...topic(), drift }} themes={[]} meta={run.meta} />
        : <InsightCard insight={{ ...run.themes[0], drift }} meta={run.meta} />)
      expect(screen.queryByText('Shifting') !== null).toBe(shifting === true)
    })
  }
})

describe('opened from a Highlights card', () => {
  it('starts on the linked topic, by its ID or a theme it holds', () => {
    const topics = structuredClone(run.topics!)
    const stop = () => document.querySelector('[aria-current="step"]')?.getAttribute('aria-label')
    for (const focus of [topics[1].topic_id, topics[1].theme_ids[0]]) {
      render(<TopicList topics={topics} themes={run.themes} meta={run.meta} focus={focus} />)
      expect(stop()).toContain(topics[1].label!.label)
      cleanup()
    }
  })
  it('opens the Other topics on their page', () => {
    const topics = structuredClone(run.topics!)
    topics[1].set_aside = true
    const { container } = render(<TopicList topics={topics} themes={run.themes} meta={run.meta} />)
    expect((container.querySelector('details.other-topics') as HTMLDetailsElement).open).toBe(true)
  })
})
