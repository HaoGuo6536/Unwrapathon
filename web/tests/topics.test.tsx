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
  it('keeps server order, labels, singular/plural header counts and lazy members', async () => {
    const topics = [...structuredClone(run.topics!)].reverse()
    const { container } = render(<TopicList topics={topics} themes={run.themes} meta={run.meta} />)
    expect([...container.querySelectorAll('.topic-card > article h2')].map((node) => node.textContent))
      .toEqual(topics.map((value) => value.label!.label))
    // The member count is said once, on the disclosure that opens the members.
    const summaries = container.querySelectorAll('.topic-card > .member-disclosure > summary')
    expect(summaries[0].textContent).toBe('2 member themes · open cards')
    expect(summaries[1].textContent).toBe('1 member theme · open cards')
    expect(container.querySelector('.topic-card > article .card-heading')?.textContent).not.toContain('member')
    expect(container.querySelector('.topic-members')).toBeNull()
    fireEvent.click(screen.getByText('2 member themes · open cards'))
    const members = await screen.findByText('Member themes · server order')
    const region = members.closest('.topic-members') as HTMLElement
    await within(region).findByText('Verified downloads')
    expect([...region.querySelectorAll('h2')].map((node) => node.textContent))
      .toEqual(['Partial downloads', 'Verified downloads'])
  })
  it('collapses topics set aside by the cap under Other topics (PLAN-020 D2)', () => {
    const topics = structuredClone(run.topics!)
    topics[1].set_aside = true
    const { container } = render(<TopicList topics={topics} themes={run.themes} meta={run.meta} />)
    const others = container.querySelector('details.other-topics') as HTMLElement
    expect(within(others).getByText('Other topics (1)')).toBeTruthy()
    expect(within(others).getByText(topics[1].label!.label)).toBeTruthy()
    expect(container.querySelectorAll(':scope > .card-list > .topic-card').length).toBe(1)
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
    expect(screen.getByRole('img', { name: /^Share of reviews per day over 2 buckets: bars are the daily share/ })).toBeTruthy()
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
