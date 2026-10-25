import { readFileSync } from 'node:fs'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import type { AskAnswer, RunArtifact, Theme, Topic } from '../src/api/types'
import { ApiError, request } from '../src/api/client'
import { InsightCard } from '../src/components/InsightCard'
import { AskBox } from '../src/components/AskBox'
import { Themes } from '../src/pages/Themes'
import { Emerging } from '../src/pages/Emerging'
import Shell from '../src/pages/Shell'

const run = JSON.parse(readFileSync('../tests/fixtures/run_fixture.json', 'utf8')) as RunArtifact
const theme = (id: string) => structuredClone(run.themes.find((value) => value.theme_id === id)!)
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
const fetchMock = vi.fn<typeof fetch>()
beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
  vi.stubGlobal('scrollTo', vi.fn())
  window.location.hash = ''
  fetchMock.mockImplementation(async (url) => {
    const path = String(url)
    if (path.startsWith('/api/records/')) {
      const id = path.split('/').at(-1)!
      return run.records[id] ? json({ record_id: id, ...run.records[id] }) : json({ detail: 'Unknown record' }, 404)
    }
    if (path === '/api/themes') return json({ meta: { ...run.meta, dataset: run.dataset }, themes: ['partial', 'verified', 'rejected'].map(theme) })
    if (path.startsWith('/api/themes/')) {
      const id = path.split('/').at(-1)!
      const value = run.themes.find((item) => item.theme_id === id)
      return value ? json({ ...value, children: run.themes.filter((item) => item.parent_theme_id === id) }) : json({ detail: 'Unknown theme' }, 404)
    }
    return json({ detail: 'Not Found' }, 404)
  })
})
afterEach(() => { cleanup(); vi.unstubAllGlobals(); fetchMock.mockReset() })

describe('S8 fixture states', () => {
  it('OUTSIDE_MEMBER_SPAN renders as a failed quote without a badge', () => {
    const value = theme('partial')
    value.verification!.failures[0].reason = 'OUTSIDE_MEMBER_SPAN'
    const { container } = render(<InsightCard insight={value} meta={run.meta} />)
    const reason = screen.getByText('OUTSIDE_MEMBER_SPAN')
    expect(reason.closest('.quote-failed')?.textContent).toContain('failed')
    expect(container.querySelectorAll('.quote')).toHaveLength(3)
    expect(screen.queryByText(/✓/)).toBeNull()
  })
  it('VERIFIED shows exactly three quotes with no stamp or marks, original sources and raw records', async () => {
    const { container } = render(<InsightCard insight={theme('verified')} meta={run.meta} />)
    // Verified carries no check mark (2026-10-24); only exceptions are flagged.
    expect(container.querySelectorAll('.quote')).toHaveLength(3)
    expect(container.querySelector('.verdict, .quote-mark')).toBeNull()
    expect(screen.queryByText(/model self-report/)).toBeNull()
    const sources = await screen.findAllByRole('link', { name: 'Source ↗' })
    expect(sources).toHaveLength(3)
    expect(sources[0].getAttribute('href')).toBe(run.records[theme('verified').label!.citations[0].record_id].source_uri)
    expect(sources[0].getAttribute('target')).toBe('_blank')
    expect(sources[0].getAttribute('rel')).toBe('noopener noreferrer')
    // The full review starts collapsed under each quote and opens on request.
    expect(screen.getAllByRole('button', { name: 'Show record' })).toHaveLength(3)
    expect(screen.getAllByRole('button', { name: 'Show record' })[0].getAttribute('aria-expanded')).toBe('false')
    expect(container.querySelectorAll('.record-panel')).toHaveLength(0)
    expect(screen.queryByText(/^Record:/)).toBeNull()
    fireEvent.click(screen.getAllByRole('button', { name: 'Show record' })[0])
    expect(container.querySelectorAll('.record-panel')).toHaveLength(1)
    expect(document.querySelector('.raw-text')?.textContent).toBe(theme('verified').label!.citations[0].quote)
    fireEvent.click(screen.getByRole('button', { name: 'Hide record' }))
    expect(container.querySelectorAll('.record-panel')).toHaveLength(0)
  })
  it('PARTIAL is stamped Partial, lists the passed quote unmarked, then every failure', () => {
    const { container } = render(<InsightCard insight={theme('partial')} meta={run.meta} />)
    expect(container.querySelector('.verdict-partial')?.textContent).toBe('Partial')
    expect(screen.queryByText('passed')).toBeNull()
    expect(screen.queryByText(/✓/)).toBeNull()
    expect(screen.getAllByText('QUOTE_NOT_VERBATIM')).toHaveLength(2)
    expect(container.querySelectorAll('.quote')).toHaveLength(3)
    expect(container.querySelector('.quote:not(.quote-failed) .quote-mark')).toBeNull()
  })
  it('failure matching uses record_id AND quote, preserving another quote from the same record', () => {
    const value = theme('partial')
    value.label!.citations[1].record_id = value.label!.citations[0].record_id
    value.verification!.failures[0].record_id = value.label!.citations[0].record_id
    const { container } = render(<InsightCard insight={value} meta={run.meta} />)
    expect(container.querySelectorAll('.quote:not(.quote-failed)')).toHaveLength(1)
    expect(screen.getAllByText('failed')).toHaveLength(2)
  })
  it('REJECTED is greyed with all failures and no verifier explanation', () => {
    const { container } = render(<InsightCard insight={theme('rejected')} meta={run.meta} />)
    expect(container.querySelector('.is-muted')).toBeTruthy()
    expect(screen.queryByText(theme('rejected').verification!.explanation)).toBeNull()
    expect(screen.getAllByText('QUOTE_NOT_VERBATIM')).toHaveLength(3)
    expect(screen.queryByText(/✓/)).toBeNull()
  })
  it('unlabelled is greyed and explains absence of attempts', () => {
    const { container } = render(<InsightCard insight={theme('unlabelled')} meta={run.meta} />)
    expect(container.querySelector('.is-muted')).toBeTruthy()
    expect(screen.getByText('No label attempt recorded.')).toBeTruthy()
  })
  it('unlabelled list summaries hydrate the last attempt error without showing stale labels', async () => {
    const value = theme('unlabelled')
    const attempt = { ...theme('verified').label_attempts![0], theme_id: value.theme_id, error: 'last provider refusal' }
    const summary = { ...value, label_attempts: undefined }
    fetchMock.mockResolvedValue(json({ ...value, label_attempts: [attempt], children: [] }))
    render(<InsightCard insight={summary} meta={run.meta} />)
    expect(await screen.findByText('last provider refusal')).toBeTruthy()
    expect(screen.queryByText('Verified downloads')).toBeNull()
  })
  it('never truncates supplied evidence to five items or hides unknown failure reasons', () => {
    const value = theme('verified')
    value.label!.citations = [...value.label!.citations, ...value.label!.citations]
    const { container } = render(<InsightCard insight={value} meta={run.meta} />)
    expect(container.querySelectorAll('.quote')).toHaveLength(6)
  })
})

describe('time series and trust', () => {
  it('Emerging uses e + 1, Fading is visible, and drift is optional', () => {
    const value = theme('partial')
    value.state!.fading = true
    value.drift = { delta: .2, p: .01, shifting: true }
    render(<InsightCard insight={value} meta={run.meta} />)
    expect(screen.getByText('Emerging · 3.0× baseline')).toBeTruthy()
    expect(screen.getByText('Fading')).toBeTruthy()
    expect(screen.getByText('Shifting')).toBeTruthy()
    expect(screen.getByRole('img', { name: /^Share of reviews per day over 2 buckets/ })).toBeTruthy()
  })
  it('cards carry no trust breakdown or formulas', () => {
    const { container } = render(<InsightCard insight={theme('verified')} meta={run.meta} />)
    expect(container.querySelector('.trust')).toBeNull()
    expect(container.textContent).not.toContain('heuristic trust')
    for (const formula of Object.values(run.meta.trust_formulas)) expect(container.textContent).not.toContain(formula)
  })
})

describe('pages and forward-compatible topics', () => {
  it('404 alone falls back to all ranked themes and says so, with no model metadata in the footer', async () => {
    render(<Shell />)
    expect(await screen.findByText('No topics for this dataset, so here are its themes.')).toBeTruthy()
    const cards = [...document.querySelectorAll('article h2')]
    expect(cards.map((card) => card.textContent)).toEqual(['Partial downloads', 'Verified downloads', 'Rejected downloads'])
    expect(document.querySelector('footer')).toBeNull()
    expect(screen.queryByText(/actual-embed/)).toBeNull()
    expect(screen.queryByText('shared')).toBeNull()
  })
  it('dataset is read from meta.dataset when provided', async () => {
    fetchMock.mockImplementation(async (url) => String(url) === '/api/themes' ? json({ meta: { ...run.meta, dataset: 'reported-dataset' }, themes: [] }) : json({ detail: 'Not Found' }, 404))
    render(<Shell />)
    expect(await screen.findByText('reported-dataset')).toBeTruthy()
  })
  it('500 does not silently fall back to themes', async () => {
    fetchMock.mockResolvedValue(json({ error: 'topic service failed' }, 500))
    render(<Themes themes={run.themes} meta={run.meta} />)
    expect(await screen.findByRole('alert')).toHaveProperty('textContent', 'HTTP 500: topic service failed')
    expect(screen.queryByText('Verified downloads')).toBeNull()
  })
  it('prospective topic label uses S8 and opens members in server order', async () => {
    const value = theme('partial')
    const topic: Topic = { topic_id: 'topic', label: value.label, verification: value.verification, theme_ids: ['verified', 'partial'], bucket_counts: value.bucket_counts, state: value.state, trust: value.trust }
    fetchMock.mockResolvedValue(json({ meta: run.meta, topics: [topic] }))
    render(<Themes themes={run.themes} meta={run.meta} />)
    const summary = await screen.findByText('2 member themes · open cards')
    fireEvent.click(summary)
    await waitFor(() => expect(document.querySelector('.topic-members')).toBeTruthy())
    const members = document.querySelector('.topic-members') as HTMLElement
    await waitFor(() => expect(members.querySelectorAll('article')).toHaveLength(2))
    expect([...members.querySelectorAll('h2')].map((heading) => heading.textContent)).toEqual(['Verified downloads', 'Partial downloads'])
    const topicCard = document.querySelector('.topic-card > article')!
    expect(topicCard.querySelectorAll('.quote-failed')).toHaveLength(2)
    expect(topicCard.textContent).not.toContain('✓')
  })
  it('Emerging requests only flagged themes and reports an empty state', async () => {
    fetchMock.mockResolvedValue(json({ meta: run.meta, themes: [] }))
    render(<Emerging meta={run.meta} />)
    expect(await screen.findByText('No theme met the Emerging rule.')).toBeTruthy()
    expect(fetchMock).toHaveBeenCalledWith('/api/emerging', { signal: expect.any(AbortSignal) })
  })
  it('Emerging preserves server order even when scores would sort differently', async () => {
    const values: Theme[] = [theme('partial'), theme('verified')]
    fetchMock.mockResolvedValue(json({ meta: run.meta, themes: values }))
    render(<Emerging meta={run.meta} />)
    await screen.findByText('Verified downloads')
    expect([...document.querySelectorAll('article h2')].map((heading) => heading.textContent)).toEqual(['Partial downloads', 'Verified downloads'])
  })
})

describe('HTTP errors and questions', () => {
  it('retains HTTP status and the server error body', async () => {
    fetchMock.mockResolvedValue(json({ error: 'server explanation' }, 503))
    try { await request('/ask'); expect.fail('should reject') } catch (error) {
      expect(error).toBeInstanceOf(ApiError)
      expect(error).toMatchObject({ status: 503, error: 'server explanation', body: { error: 'server explanation' } })
    }
  })
  it.each([503, 422])('shows an actionable %i response', async (status) => {
    fetchMock.mockResolvedValue(json(status === 503 ? { error: 'live questions need the network; try a rehearsed question' } : { detail: [{ msg: 'question must not be empty' }] }, status))
    render(<AskBox meta={run.meta} />)
    fireEvent.change(screen.getByLabelText('Your question'), { target: { value: 'A question?' } })
    fireEvent.submit(document.querySelector('form')!)
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain(status === 503 ? 'live questions need the network' : 'Question validation failed')
    expect(fetchMock).toHaveBeenCalledWith('/api/ask', expect.objectContaining({ method: 'POST', body: JSON.stringify({ question: 'A question?' }) }))
  })
  it.each(['cache', 'live'] as const)('renders %s answers through the same S8 card', async (source) => {
    const value = theme('partial')
    const answer: AskAnswer = { question: 'Question?', theme_ids: ['partial'], window: null, label: value.label, verification: value.verification, source, error: null, evidence_ids: value.member_record_ids }
    fetchMock.mockResolvedValue(json(answer))
    render(<AskBox meta={run.meta} />)
    fireEvent.change(screen.getByLabelText('Your question'), { target: { value: 'Question?' } })
    fireEvent.submit(document.querySelector('form')!)
    expect(await screen.findByText('Partial')).toBeTruthy()
    expect(screen.queryByText(/Rehearsed answer|Live answer/)).toBeNull()
    expect(screen.queryByText('passed')).toBeNull()
    expect(screen.getAllByText('QUOTE_NOT_VERBATIM')).toHaveLength(2)
    expect(screen.queryByText(/✓/)).toBeNull()
  })
  it('shows no-evidence answers rather than hiding them', async () => {
    fetchMock.mockResolvedValue(json({ question: 'Question?', theme_ids: [], window: null, label: null, verification: null, source: 'live', error: 'no verified evidence for this question', evidence_ids: [] }))
    render(<AskBox meta={run.meta} />)
    fireEvent.change(screen.getByLabelText('Your question'), { target: { value: 'Question?' } })
    fireEvent.submit(document.querySelector('form')!)
    expect(await screen.findByText('no verified evidence for this question')).toBeTruthy()
    expect(document.querySelector('.is-muted')).toBeTruthy()
  })
})
