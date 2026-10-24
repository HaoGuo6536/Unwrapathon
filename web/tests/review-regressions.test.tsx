import { readFileSync } from 'node:fs'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { RunArtifact, Theme, Topic } from '../src/api/types'
import { getRecord, getThemes } from '../src/api/client'
import { useResource } from '../src/hooks/useResource'
import { AskBox } from '../src/components/AskBox'
import { InsightCard } from '../src/components/InsightCard'
import { QuoteList } from '../src/components/QuoteList'
import { Sparkline } from '../src/components/Sparkline'
import { TopicCard } from '../src/components/TopicCard'
import { TrustHover } from '../src/components/TrustHover'
import Shell from '../src/pages/Shell'
import { ThemeDetail } from '../src/pages/ThemeDetail'
import { Themes } from '../src/pages/Themes'

const run = JSON.parse(readFileSync('../tests/fixtures/run_fixture.json', 'utf8')) as RunArtifact
const theme = (id: string) => structuredClone(run.themes.find((value) => value.theme_id === id)!)
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const fetchMock = vi.fn<typeof fetch>()
const headings = () => [...document.querySelectorAll('article h2')].map((element) => element.textContent)
function topic(value: Theme): Topic {
  return { topic_id: value.theme_id, label: value.label, verification: value.verification,
    theme_ids: [], bucket_counts: value.bucket_counts, state: value.state, trust: value.trust }
}
beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
  vi.stubGlobal('scrollTo', vi.fn())
  window.location.hash = ''
  fetchMock.mockImplementation(async () => json({ detail: 'Not Found' }, 404))
})
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.unstubAllEnvs(); fetchMock.mockReset() })

describe('review regressions: attribution and accessibility', () => {
  it('uses the skipped-child verification explanation when the attempt has no error', () => {
    const value = theme('unlabelled')
    const attempt = { ...theme('verified').label_attempts![0], error: null, refusal_category: null,
      verification: { ...theme('verified').verification!, explanation: 'Skipped child with fewer than 3…' } }
    value.label_attempts = [attempt]
    render(<InsightCard insight={value} meta={run.meta} />)
    expect(screen.getByText('Skipped child with fewer than 3…')).toBeTruthy()
    expect(screen.queryByText('No label attempt recorded.')).toBeNull()
  })
  it('does not claim there was no attempt if its explanation is empty', () => {
    const value = theme('unlabelled')
    value.label_attempts = [{ ...theme('verified').label_attempts![0], error: null, refusal_category: null,
      verification: { ...theme('verified').verification!, explanation: '' } }]
    render(<InsightCard insight={value} meta={run.meta} />)
    expect(screen.getByText('Last label attempt returned no label.')).toBeTruthy()
  })
  it('greys a labelled but unchecked card and uses singular child', () => {
    const value = theme('verified')
    value.verification = null
    const { container } = render(<InsightCard insight={value} meta={run.meta} />)
    expect(container.querySelector('[data-verdict="UNCHECKED"].is-muted')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Open theme · 1 child →' })).toBeTruthy()
    expect(screen.queryByText('✓ verified')).toBeNull()
  })
  it('does not grey VERIFIED or PARTIAL cards', () => {
    const { container } = render(<><InsightCard insight={theme('verified')} meta={run.meta} />
      <InsightCard insight={theme('partial')} meta={run.meta} /></>)
    expect(container.querySelector('.is-muted')).toBeNull()
  })
  it('uses only meta.dataset, never a top-level or build-time label', async () => {
    vi.stubEnv('VITE_DATASET', 'local-wrong-dataset')
    fetchMock.mockImplementation(async (url) => String(url) === '/api/themes'
      ? json({ meta: run.meta, dataset: 'top-level-wrong-dataset', themes: [] }) : json({}, 404))
    render(<Shell />)
    await screen.findByText('topics unavailable: showing themes')
    expect(screen.getByText('dataset unknown')).toBeTruthy()
    expect(screen.getByText('dataset unknown: API metadata does not include dataset')).toBeTruthy()
    expect(screen.queryByText(/wrong-dataset/)).toBeNull()
  })
  it('prefers server metadata over competing dataset labels', async () => {
    vi.stubEnv('VITE_DATASET', 'local-wrong-dataset')
    fetchMock.mockImplementation(async (url) => String(url) === '/api/themes'
      ? json({ meta: { ...run.meta, dataset: 'served-dataset' }, dataset: 'wrong', themes: [] }) : json({}, 404))
    render(<Shell />)
    await screen.findByText('served-dataset')
    expect(screen.queryByText('dataset unknown')).toBeNull()
    expect(screen.queryByText('dataset unknown: API metadata does not include dataset')).toBeNull()
  })
  it('keeps the polite answer region mounted before and after an answer', async () => {
    fetchMock.mockResolvedValue(json({ question: 'Question?', theme_ids: [], window: null,
      label: null, verification: null, source: 'cache', error: 'no evidence', evidence_ids: [] }))
    const { container } = render(<AskBox meta={run.meta} />)
    const region = container.querySelector('[aria-live="polite"]')
    expect(region).toBeTruthy()
    expect(region?.textContent).toBe('')
    fireEvent.change(screen.getByLabelText('Your question'), { target: { value: 'Question?' } })
    fireEvent.submit(container.querySelector('form')!)
    await screen.findByText('no evidence')
    expect(container.querySelector('[aria-live="polite"]')).toBe(region)
    expect(region?.textContent).toContain('Rehearsed answer')
  })
  it('uses the backend trust label in summary and panel, with a default when unavailable', () => {
    const { container, rerender } = render(<TrustHover trust={theme('verified').trust} meta={{ ...run.meta, trust_label: 'Server trust definition' }} />)
    expect(container.querySelector('summary')?.textContent).toContain('Server trust definition')
    expect(screen.getByText('Server trust definition')).toBeTruthy()
    rerender(<TrustHover trust={theme('verified').trust} meta={null} />)
    expect(container.querySelector('summary')?.textContent).toContain('heuristic trust (hand-set weights)')
  })
  it.each([
    { values: [1, 2], points: '4,25 236,4', latest: '2.0000' },
    { values: [0, 0], points: '4,46 236,46', latest: '0.0000' },
    { values: [2, 2], points: '4,4 236,4', latest: '2.0000' },
  ])('zero-based strength for $values has latest s in the accessible title', ({ values, points, latest }) => {
    const { container } = render(<Sparkline values={values} />)
    expect(container.querySelector('polyline')?.getAttribute('points')).toBe(points)
    expect(screen.getByRole('img', { name: new RegExp(`latest s = ${latest}; zero-based y axis`) })).toBeTruthy()
  })
  it('puts a single zero on the baseline', () => {
    const { container } = render(<Sparkline values={[0]} />)
    expect(container.querySelector('circle')?.getAttribute('cy')).toBe('46')
  })
})

describe('review regressions: server order and lazy topics', () => {
  it('retains /themes order, even with ties and non-alphabetical IDs', async () => {
    const values = [theme('verified'), theme('rejected'), theme('partial')]
    values.forEach((value) => { value.state!.rank_score = 1 })
    render(<Themes themes={values} meta={run.meta} onFallback={vi.fn()} />)
    await screen.findByText('Verified downloads')
    expect(headings()).toEqual(values.map((value) => value.label!.label))
  })
  it('retains /topics order, even when rank scores disagree', async () => {
    const values = [topic(theme('verified')), topic(theme('partial'))]
    fetchMock.mockResolvedValue(json({ meta: run.meta, topics: values }))
    render(<Themes themes={run.themes} meta={run.meta} onFallback={vi.fn()} />)
    await screen.findByText('Verified downloads')
    expect(headings()).toEqual(values.map((value) => value.label!.label))
  })
  it('retains child order from theme detail', async () => {
    const children = [theme('verified'), theme('partial')]
    fetchMock.mockImplementation(async (url) => String(url) === '/api/themes/rejected'
      ? json({ ...theme('rejected'), children }) : json({}, 404))
    render(<ThemeDetail id="rejected" meta={run.meta} />)
    await screen.findByText('Verified downloads')
    expect(headings()).toEqual(['Rejected downloads', 'Verified downloads', 'Partial downloads'])
  })
  it('does not fetch missing topic members until opened, and keeps them after closing', async () => {
    const value = { ...topic(theme('verified')), theme_ids: ['partial'] }
    // Remove topic quotes to isolate member-related I/O.
    value.label!.citations = []
    fetchMock.mockImplementation(async (url) => String(url) === '/api/themes/partial'
      ? json({ ...theme('partial'), children: [] }) : json({}, 404))
    const { container } = render(<TopicCard topic={value} themes={[]} meta={run.meta} />)
    expect(container.querySelector('.topic-members')).toBeNull()
    expect(fetchMock).not.toHaveBeenCalled()
    const details = container.querySelector('.member-disclosure') as HTMLDetailsElement
    details.open = true
    fireEvent(details, new Event('toggle'))
    await screen.findByText('Partial downloads')
    const members = container.querySelector('.topic-members')
    details.open = false
    fireEvent(details, new Event('toggle'))
    expect(container.querySelector('.topic-members')).toBe(members)
    expect(fetchMock.mock.calls.filter(([url]) => String(url) === '/api/themes/partial')).toHaveLength(1)
  })
})

function ResourceProbe() {
  const result = useResource(getThemes)
  return <p>{result.error || 'No error'}</p>
}
function pendingFetch() {
  fetchMock.mockImplementation((_url, init) => new Promise((_resolve, reject) => {
    init?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')), { once: true })
  }))
}
describe('review regressions: cancellation', () => {
  it.each(['resource', 'attempt', 'quote', 'ask'] as const)('aborts pending %s fetches on unmount', async (kind) => {
    pendingFetch()
    const value = theme('unlabelled')
    const label = { ...theme('verified').label!, citations: [{ record_id: 'cancel-quote', quote: 'Verbatim quote for cancellation test.' }] }
    const { unmount, container } = render(kind === 'resource' ? <ResourceProbe />
      : kind === 'attempt' ? <InsightCard insight={{ ...value, label_attempts: undefined }} meta={run.meta} />
        : kind === 'quote' ? <QuoteList label={label} verification={null} /> : <AskBox meta={run.meta} />)
    if (kind === 'ask') {
      fireEvent.change(screen.getByLabelText('Your question'), { target: { value: 'Question?' } })
      fireEvent.submit(container.querySelector('form')!)
    }
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const signal = fetchMock.mock.calls[0][1]?.signal
    expect(signal).toBeInstanceOf(AbortSignal)
    expect(signal?.aborted).toBe(false)
    await act(async () => unmount())
    expect(signal?.aborted).toBe(true)
  })
  it('does not display AbortError as a resource failure', async () => {
    fetchMock.mockRejectedValue(new DOMException('Aborted', 'AbortError'))
    render(<ResourceProbe />)
    await act(async () => {})
    expect(screen.getByText('No error')).toBeTruthy()
    expect(screen.queryByText(/Aborted/)).toBeNull()
  })
  it('one quote abort cannot cancel or poison another lookup of the same record', async () => {
    pendingFetch()
    const first = new AbortController()
    const aborted = getRecord('shared-cancel-record', first.signal)
    const assertion = expect(aborted).rejects.toMatchObject({ name: 'AbortError' })
    const record = { record_id: 'shared-cancel-record', ...Object.values(run.records)[0] }
    fetchMock.mockResolvedValue(json(record))
    const second = getRecord('shared-cancel-record', new AbortController().signal)
    first.abort()
    await assertion
    await expect(second).resolves.toEqual(record)
    await expect(getRecord('shared-cancel-record')).resolves.toEqual(record)
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })
})
