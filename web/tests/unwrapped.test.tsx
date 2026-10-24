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
it('pages sideways by keys, the wheel and yarn checkpoints, ending on the Ask page, with no Back or Next', () => {
  render(<UnwrappedDeck data={deck()} meta={null} />)
  // The deck names the real window once, above the yarn.
  expect(screen.getByText('Oct 1 – Oct 20, 2026 · 20 days')).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Back' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Next' })).toBeNull()
  // Every card is a page, and the ninth-style last page only asks questions.
  const stops = screen.getAllByRole('button', { name: /^Card \d:|^Ask the reviews$/ })
  expect(stops.map((stop) => stop.getAttribute('aria-label'))).toEqual(['Card 1: C1', 'Card 2: Nothing broke this window', 'Card 3: C8', 'Ask the reviews'])
  const current = () => screen.getAllByRole('button', { name: /^Card \d:|^Ask the reviews$/ }).findIndex((stop) => stop.getAttribute('aria-current') === 'step')
  expect(current()).toBe(0)
  const region = screen.getByRole('region', { name: 'Unwrapped story deck' })
  fireEvent.keyDown(region, { key: 'ArrowRight' })
  expect(current()).toBe(1)
  expect(screen.getByRole('status').textContent).toBe('Card 2 of 4: Nothing broke this window')
  fireEvent.wheel(region, { deltaY: 120 })
  expect(current()).toBe(2)
  fireEvent.keyDown(region, { key: 'End' })
  expect(current()).toBe(3)
  expect(screen.getByRole('heading', { name: 'Ask the reviews' })).toBeTruthy()
  fireEvent.keyDown(region, { key: 'ArrowRight' })
  expect(current()).toBe(3)
  fireEvent.click(stops[0])
  expect(current()).toBe(0)
  // Off-screen pages are inert, so Tab never lands on a card you cannot see.
  expect(document.querySelectorAll('.deck-slide[inert]')).toHaveLength(3)
  expect(screen.getAllByText(/Every fragment is a real review/)).toHaveLength(1)
})
it.each(['C4', 'C8'])('withheld %s suppresses candidate claims, numbers, quotes and notes', (id) => {
  const data = deck(), card = data.cards.find((item) => item.card_id === id)!
  card.withheld = 'No valid rehearsal or insufficient evidence'
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  // One plain line replaces the withholding rule.
  expect(screen.getByText(id === 'C4' ? 'No day stood out enough to name.' : 'No checked note for this dataset yet.')).toBeTruthy()
  expect(container.textContent).not.toContain(card.withheld)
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
  // A card shows one quote and no check marks; every failure is still listed, and anything
  // short of VERIFIED keeps its stamp.
  expect(screen.queryByText(/✓/)).toBeNull()
  expect(container.querySelectorAll('.quote:not(.quote-failed)')).toHaveLength(1)
  expect(container.querySelectorAll('.quote-failed')).toHaveLength(verdict === 'VERIFIED' ? 0 : 1)
  expect(container.querySelectorAll('.verdict')).toHaveLength(verdict === 'VERIFIED' ? 0 : 1)
  expect(!!container.querySelector('.is-muted')).toBe(verdict === 'REJECTED')
  // Secondary detail is removed, not hidden: no rule or computation on the card.
  expect(screen.queryByText('How this was computed')).toBeNull()
  expect(container.textContent).not.toContain('countable_feedback')
})
it('lands on Unwrapped without pipeline diagnostics and opens topic and record evidence routes', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url === '/api/themes') return json({ meta: run.meta, themes: run.themes })
    if (url === '/api/unwrapped') return json(deck())
    if (url === '/api/topics/grp_fixture') return json(run.topics![0])
    if (url.startsWith('/api/records/')) return json({ record_id: 'r', ...Object.values(run.records)[0] })
    return json({}, 404)
  }))
  render(<Shell />)
  await screen.findByRole('button', { name: /^Card 1:/ })
  // The deck is a full-screen view: the page itself does not scroll there.
  expect(document.documentElement.classList.contains('deck-view')).toBe(true)
  expect(screen.getAllByRole('heading', { name: 'Ask the reviews' })).toHaveLength(1)
  expect(screen.queryByText('deck diagnostic')).toBeNull()
  const nav = screen.getByRole('navigation', { name: 'Main navigation' })
  expect(within(nav).getAllByRole('link').map((link) => link.textContent)).toEqual(['Unwrapped', 'Topics', 'Emerging', 'Splits'])
  await act(async () => { window.location.hash = '/topics/grp_fixture'; window.dispatchEvent(new HashChangeEvent('hashchange')) })
  expect(await screen.findByText('Topic evidence')).toBeTruthy()
  // Asking lives only on the deck's last page.
  expect(document.documentElement.classList.contains('deck-view')).toBe(false)
  expect(screen.queryByRole('heading', { name: 'Ask the reviews' })).toBeNull()
  await act(async () => { window.location.hash = '/records/r'; window.dispatchEvent(new HashChangeEvent('hashchange')) })
  expect(await screen.findByText('Original review')).toBeTruthy()
})
it('only a 404 redirects Unwrapped to Topics and says so on the Topics page', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => url === '/api/themes' ? json({ meta: run.meta, themes: [] }) : url === '/api/topics' ? json({ meta: run.meta, topics: [] }) : json({}, 404)))
  render(<Shell />)
  expect(await screen.findByText('No Unwrapped recap for this dataset, so here are its topics.')).toBeTruthy()
  expect(window.location.hash).toBe('#/topics')
})
it('does not conceal a non-404 deck error by opening Topics', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => url === '/api/themes' ? json({ meta: run.meta, themes: [] }) : json({ error: 'Broken artifact' }, 500)))
  render(<Shell />)
  expect(await screen.findByRole('alert')).toHaveProperty('textContent', 'HTTP 500: Broken artifact')
  expect(screen.queryByText('No Unwrapped recap for this dataset, so here are its topics.')).toBeNull()
})

it.each([['day', 'Sep 29'], ['week', 'Week of Sep 29'], ['month', 'September']])('names C4 by its %s period without leaking raw metrics', (kind, title) => {
  const data = deck(), card = data.cards[1]
  card.withheld = null
  card.numbers = { period_kind: kind, period_start: '2026-09-29', reviews: 1445, negative_share: .7045, window_negative_share: .3435, app_version: '9.1.86.2432', excess_negative: 521.659 }
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect(screen.getByRole('heading', { level: 2 }).textContent).toBe(title)
  // The headline is the lift; two jars show the shares, labelled underneath.
  expect(container.querySelector('.deck-number')?.textContent).toBe('2.1×the usual negative share')
  expect([...container.querySelectorAll('.jar-value, .jar-name')].map((item) => item.textContent)).toEqual(['34%', 'Usual', '70%', title])
  expect(screen.getByText('Driver: Candidate driver')).toBeTruthy()
  expect(screen.getByText('Version 9.1.86.2432')).toBeTruthy()
  expect(container.querySelector('.deck-metrics')).toBeNull()
  expect(container.querySelector('.computation')).toBeNull()
  expect(container.textContent).not.toContain('521.659')
})
it('uses readable metric labels and shows no raw computation', () => {
  const data = deck(), card = data.cards[0]
  card.numbers = { reviews: 1234.4, window_days: 20, unrated: 0, busiest_day: '2026-10-11', internal_count: 17 }
  card.title = 'Feedback from 2026-10-01 to 2026-10-20'
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  // The deck names the window once, so the card title drops the repeat.
  expect(screen.getByRole('heading', { level: 2 }).textContent).toBe('Feedback')
  expect(container.querySelector('.deck-number')?.textContent).toBe('1,234reviews')
  expect(container.querySelector('.deck-metrics')).toBeNull()
  expect(container.textContent).not.toContain('Busiest day')
  expect(container.querySelector('.computation')).toBeNull()
  expect(container.textContent).not.toContain('internal_count')
  expect(container.querySelector('.verification-note')).toBeNull()
  expect(container.textContent).not.toContain(card.verification.explanation)
})
it('formats UTC dates and cross-year windows without changing unrelated ISO tokens', () => {
  expect(humanDate('2026-10-11T23:30:00-07:00')).toBe('Oct 12, 2026')
  expect(windowText({ start: '2025-12-23', end: '2026-01-20', days: 29 })).toBe('Dec 23, 2025 – Jan 20, 2026 · 29 days')
  const data = deck(), card = data.cards[0]
  card.title = 'Other date 2026-09-29 from 2026-10-01 to 2026-10-20'
  expect(cardTitle(card, data.window)).toBe('Other date 2026-09-29')
  card.title = 'From 2026-10-01 to 2026-10-20 and beyond'
  expect(cardTitle(card, data.window)).toBe('From Oct 1 to Oct 20 and beyond')
  expect(shortLabel('A'.repeat(70))).toBe('A'.repeat(47) + '…')
})
it('C8 names its question with no stamp, model source label or topic list', () => {
  const data = deck(), card = data.cards[2]
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect(container.querySelectorAll('.verdict')).toHaveLength(card.note!.verification.verdict === 'VERIFIED' ? 0 : 1)
  expect(container.querySelector('.ransom-note .related')).toBeNull()
  expect(screen.getByText(card.note!.question)).toBeTruthy()
  expect(screen.queryByText('Rehearsed answer')).toBeNull()
  expect(container.querySelector('.verification-note')).toBeNull()
})
it('labels the C1 runs in a legend instead of a metric row', () => {
  const data = deck(), card = data.cards[0]
  card.numbers = { reviews: 100, positive: 90, negative: 10, neutral: 0, unrated: 0, positive_share: .9, negative_share: .1, busiest_day: '2026-10-11' }
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect([...container.querySelectorAll('.visual-legend span')].map((item) => item.textContent)).toEqual(['90.0% positive', '10.0% negative'])
  // One dot per review in the disc, sorted into a pie.
  expect(container.querySelectorAll('.dot-disc .tone-a')).toHaveLength(90)
  expect(container.querySelectorAll('.dot-disc .tone-ink')).toHaveLength(10)
  expect(container.querySelector('.deck-metrics')).toBeNull()
  expect(screen.getAllByRole('link', { name: /^See the evidence/ })).toHaveLength(1)
})
