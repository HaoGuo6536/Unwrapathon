import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { UnwrappedDeck } from '../src/components/UnwrappedDeck'
import { UnwrappedCard } from '../src/components/UnwrappedCard'
import Shell from '../src/pages/Shell'
import { deck, json, run } from './presentation-fixture'
import { cardTitle, humanDate, shortLabel, windowText } from '../src/presentation'

beforeEach(() => {
  window.location.hash = ''
  vi.stubGlobal('scrollTo', vi.fn())
  vi.stubGlobal('fetch', vi.fn(async (url: string) => url.includes('/records/') ? json({ record_id: 'r', ...Object.values(run.records)[0] }) : json({}, 404)))
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })
it('navigates by buttons, keys, dots and horizontal swipe without an animation dependency', () => {
  render(<UnwrappedDeck data={deck()} />)
  expect(screen.getByRole('button', { name: 'Back' })).toHaveProperty('disabled', true)
  fireEvent.click(screen.getByRole('button', { name: 'Next' }))
  expect(screen.getByText('Nothing broke this window')).toBeTruthy()
  const region = screen.getByRole('region', { name: 'Unwrapped story deck' })
  fireEvent.keyDown(region, { key: 'ArrowRight' })
  expect(screen.getAllByText(/Every fragment is a real review/)).toHaveLength(1)
  expect(screen.getByRole('button', { name: 'Next' })).toHaveProperty('disabled', true)
  fireEvent.keyDown(region, { key: 'ArrowLeft' })
  fireEvent.click(screen.getByRole('button', { name: /^Card 1:/ }))
  expect(screen.getByText('Card 1 of 3')).toBeTruthy()
  fireEvent.touchStart(region, { touches: [{ clientX: 200, clientY: 20 }] })
  fireEvent.touchEnd(region, { changedTouches: [{ clientX: 100, clientY: 25 }] })
  expect(screen.getByText('Card 2 of 3')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Back' }))
  expect(screen.getByText('Card 1 of 3')).toBeTruthy()
})
it.each(['C4', 'C8'])('withheld %s suppresses candidate claims, numbers, quotes and notes', (id) => {
  const data = deck(), card = data.cards.find((item) => item.card_id === id)!
  card.withheld = 'No valid rehearsal or insufficient evidence'
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect(screen.getByText(card.withheld)).toBeTruthy()
  expect(container.querySelector('.deck-number, .quote, .ransom-tile')).toBeNull()
  expect(card.topic_label).toBeTruthy()
  expect(card.topic_id).toBeTruthy()
  expect(container.textContent).not.toContain(card.topic_label!)
  expect(container.textContent).not.toContain(card.topic_id!)
  expect(screen.queryByText(/See the evidence/)).toBeNull()
  if (id === 'C4') expect(screen.getByRole('heading', { name: 'Nothing broke this window' })).toBeTruthy()
})
it.each(['VERIFIED', 'PARTIAL', 'REJECTED'] as const)('applies S8 to %s cards and preserves every failure', (verdict) => {
  const data = deck(), card = data.cards[0]
  card.verification.verdict = verdict
  card.verification.failures = verdict === 'VERIFIED' ? [] : [{ ...card.quotes[1], reason: 'QUOTE_NOT_VERBATIM' }]
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect(screen.queryAllByText('✓ verified')).toHaveLength(verdict === 'VERIFIED' ? 3 : 0)
  expect(container.querySelectorAll('.quote-failed')).toHaveLength(verdict === 'VERIFIED' ? 0 : 1)
  expect(!!container.querySelector('.is-muted')).toBe(verdict === 'REJECTED')
  expect(screen.getByText('Oct 1 – Oct 20, 2026 · 20 days')).toBeTruthy()
  expect(screen.getByText('How this was computed')).toBeTruthy()
  expect(screen.getByText('countable_feedback')).toBeTruthy()
})
it('lands on Unwrapped, retains its fallbacks, and opens topic and record evidence routes', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url === '/api/themes') return json({ meta: run.meta, themes: run.themes })
    if (url === '/api/unwrapped') return json(deck())
    if (url === '/api/topics/grp_fixture') return json(run.topics![0])
    if (url.startsWith('/api/records/')) return json({ record_id: 'r', ...Object.values(run.records)[0] })
    return json({}, 404)
  }))
  render(<Shell />)
  await screen.findByText('Card 1 of 3')
  expect(await screen.findByText('deck diagnostic')).toBeTruthy()
  const nav = screen.getByRole('navigation', { name: 'Main navigation' })
  expect(within(nav).getAllByRole('link').map((link) => link.textContent)).toEqual(['Unwrapped', 'Topics', 'Emerging'])
  await act(async () => { window.location.hash = '/topics/grp_fixture'; window.dispatchEvent(new HashChangeEvent('hashchange')) })
  expect(await screen.findByText('Topic evidence')).toBeTruthy()
  await act(async () => { window.location.hash = '/records/r'; window.dispatchEvent(new HashChangeEvent('hashchange')) })
  expect(await screen.findByText('Original review')).toBeTruthy()
})
it('only a 404 redirects Unwrapped to Topics and discloses it in the footer', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => url === '/api/themes' ? json({ meta: run.meta, themes: [] }) : url === '/api/topics' ? json({ meta: run.meta, topics: [] }) : json({}, 404)))
  render(<Shell />)
  expect(await screen.findByText('unwrapped unavailable: showing Topics')).toBeTruthy()
  expect(window.location.hash).toBe('#/topics')
})
it('does not conceal a non-404 deck error by opening Topics', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => url === '/api/themes' ? json({ meta: run.meta, themes: [] }) : json({ error: 'Broken artifact' }, 500)))
  render(<Shell />)
  expect(await screen.findByRole('alert')).toHaveProperty('textContent', 'HTTP 500: Broken artifact')
  expect(screen.queryByText('unwrapped unavailable: showing Topics')).toBeNull()
})

it.each([['day', 'Sep 29'], ['week', 'Week of Sep 29'], ['month', 'September']])('names C4 by its %s period without leaking raw metrics', (kind, title) => {
  const data = deck(), card = data.cards[1]
  card.withheld = null
  card.numbers = { period_kind: kind, period_start: '2026-09-29', reviews: 1445, negative_share: .7045, window_negative_share: .3435, app_version: '9.1.86.2432', excess_negative: 521.659 }
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect(screen.getByRole('heading', { level: 2 }).textContent).toBe(title)
  expect(screen.getByText('1,445 reviews · 70% negative (34% usual)')).toBeTruthy()
  expect(screen.getByText('Driver: Candidate driver')).toBeTruthy()
  expect(screen.getByText('Version 9.1.86.2432')).toBeTruthy()
  expect(container.querySelector('.deck-metrics')?.textContent).toBe('')
  expect(container.querySelector('.computation')?.textContent).toContain('521.659')
})
it('uses readable metric labels but preserves every raw number and parameter in computation', () => {
  const data = deck(), card = data.cards[0]
  card.numbers = { reviews: 1234.4, window_days: 20, unrated: 0, busiest_day: '2026-10-11', internal_count: 17 }
  card.title = 'Feedback from 2026-10-01 to 2026-10-20'
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect(screen.getByRole('heading', { level: 2 }).textContent).toBe('Feedback from Oct 1 to Oct 20')
  expect(container.querySelector('.deck-number')?.textContent).toBe('1,234reviews')
  expect(container.querySelector('.deck-metrics')?.textContent).toBe('Busiest dayOct 11, 2026')
  for (const [key, value] of Object.entries(card.numbers)) {
    expect(container.querySelector('.computation')?.textContent).toContain(key)
    expect(container.querySelector('.computation')?.textContent).toContain(JSON.stringify(value))
  }
  expect(container.querySelector('.verification-note')).toBeNull()
  expect(container.querySelector('.evidence h3')?.textContent).toContain(card.verification.explanation)
})
it('formats UTC dates and cross-year windows without changing unrelated ISO tokens', () => {
  expect(humanDate('2026-10-11T23:30:00-07:00')).toBe('Oct 12, 2026')
  expect(windowText({ start: '2025-12-23', end: '2026-01-20', days: 29 })).toBe('Dec 23, 2025 – Jan 20, 2026 · 29 days')
  const data = deck(), card = data.cards[0]
  card.title = 'Other date 2026-09-29 from 2026-10-01 to 2026-10-20'
  expect(cardTitle(card, data.window)).toBe('Other date 2026-09-29 from Oct 1 to Oct 20')
  expect(shortLabel('A'.repeat(70))).toBe('A'.repeat(47) + '…')
})
it('C8 has one verdict badge and every answer names its question and rehearsal source', () => {
  const data = deck(), card = data.cards[2]
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect(container.querySelectorAll('.verdict')).toHaveLength(1)
  expect(screen.getByText(card.note!.question)).toBeTruthy()
  expect(screen.getByText('Rehearsed answer')).toBeTruthy()
  expect(container.querySelector('.verification-note')?.textContent).toBe('3/3 fragments passed')
})
