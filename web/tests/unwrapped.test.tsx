import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { UnwrappedDeck } from '../src/components/UnwrappedDeck'
import { UnwrappedCard } from '../src/components/UnwrappedCard'
import Shell from '../src/pages/Shell'
import { deck, json, run } from './presentation-fixture'
import { cardTitle, humanDate, shareLabels, shortLabel, windowText } from '../src/presentation'
import { drawingFor } from '../src/visuals/shapes'

beforeEach(() => {
  window.location.hash = ''
  vi.stubGlobal('scrollTo', vi.fn())
  vi.stubGlobal('fetch', vi.fn(async (url: string) => url.includes('/records/') ? json({ record_id: 'r', ...Object.values(run.records)[0] }) : json({}, 404)))
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })
it('keeps the selected page when a resize scroll arrives before ResizeObserver', () => {
  let resized: ResizeObserverCallback = () => {}
  vi.stubGlobal('ResizeObserver', class {
    constructor(callback: ResizeObserverCallback) { resized = callback }
    observe() {}
    disconnect() {}
  })
  render(<UnwrappedDeck data={deck()} meta={null} />)
  const track = document.querySelector('.deck-track')!
  Object.defineProperty(track, 'clientWidth', { value: 360, configurable: true })
  act(() => resized([], {} as ResizeObserver))
  fireEvent.click(screen.getByRole('button', { name: 'Ask the reviews' }))
  Object.defineProperty(track, 'clientWidth', { value: 1440, configurable: true })
  track.scrollLeft = 2880
  fireEvent.scroll(track)
  expect(screen.getByRole('button', { name: 'Ask the reviews' }).getAttribute('aria-current')).toBe('step')
  act(() => resized([], {} as ResizeObserver))
  fireEvent.scroll(track)
  expect(track.scrollLeft).toBe(2880)
  expect(screen.getByRole('button', { name: 'Ask the reviews' }).getAttribute('aria-current')).toBe('step')
})
it('a page starts playing as it scrolls in, before the scroll settles', () => {
  render(<UnwrappedDeck data={deck()} meta={null} />)
  const track = document.querySelector('.deck-track')!, slides = document.querySelectorAll('.deck-slide')
  Object.defineProperty(track, 'clientWidth', { value: 1000, configurable: true })
  track.scrollLeft = 150
  fireEvent.scroll(track)
  // 15% in: not yet.
  expect(slides[1].hasAttribute('data-seen')).toBe(false)
  track.scrollLeft = 300
  fireEvent.scroll(track)
  // 30% in and still moving: the page has arrived while page 1 is still the current one.
  expect(slides[1].hasAttribute('data-seen')).toBe(true)
  expect(screen.getByRole('button', { name: 'Card 1: Feedback Summary' }).getAttribute('aria-current')).toBe('step')
  expect(slides[2].hasAttribute('data-seen')).toBe(false)
})
it('pages sideways by keys, the wheel and yarn checkpoints, ending on the Ask page, with no Back or Next', () => {
  render(<UnwrappedDeck data={deck()} meta={null} />)
  // The date range belongs to the shell now, above every dataset tab, not to the deck.
  expect(screen.queryByText('Oct 1 – Oct 20, 2026')).toBeNull()
  expect(screen.queryByRole('button', { name: 'Back' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Next' })).toBeNull()
  // Every card is a page, and the ninth-style last page only asks questions.
  const stops = screen.getAllByRole('button', { name: /^Card \d:|^Ask the reviews$/ })
  expect(stops.map((stop) => stop.getAttribute('aria-label'))).toEqual(['Card 1: Feedback Summary', 'Card 2: C8', 'Ask the reviews'])
  expect(document.querySelector('[data-card-id="C4"]')).toBeNull()
  const current = () => screen.getAllByRole('button', { name: /^Card \d:|^Ask the reviews$/ }).findIndex((stop) => stop.getAttribute('aria-current') === 'step')
  expect(current()).toBe(0)
  const region = screen.getByRole('region', { name: 'Unwrapped story deck' })
  fireEvent.keyDown(region, { key: 'ArrowRight' })
  expect(current()).toBe(1)
  // A page counts as reached (and plays its shapes) once the deck has arrived on it.
  expect(document.querySelectorAll('.deck-slide')[1].hasAttribute('data-seen')).toBe(true)
  expect(screen.getByText('Card 2 of 3: C8').getAttribute('role')).toBe('status')
  fireEvent.wheel(region, { deltaY: 120 })
  expect(current()).toBe(2)
  fireEvent.keyDown(region, { key: 'End' })
  expect(current()).toBe(2)
  // The ball rolls to the last stop, a little smaller, its strand fully laid behind it.
  const ball = () => (document.querySelector('.yarn-ball') as SVGSVGElement).style.transform
  const strand = () => (document.querySelector('.yarn-strand') as HTMLElement).style.transform
  const ahead = () => (document.querySelector('.yarn-ahead') as HTMLElement).style.transform
  const laid = () => Number(/scaleX\(([\d.]+)\)/.exec(strand())?.[1])
  expect(ball()).toContain('scale(0.680)')
  // The strand stops where the ball's loose end lands, so the two read as one thread.
  expect(laid()).toBeGreaterThan(0.9)
  expect(laid()).toBeLessThan(1)
  expect(ahead()).toBe('scaleX(0.0000)')
  expect(document.querySelector('.yarn-ghost')).toBeNull()
  expect(screen.getByRole('heading', { name: 'Ask the reviews' })).toBeTruthy()
  fireEvent.keyDown(region, { key: 'ArrowRight' })
  expect(current()).toBe(2)
  fireEvent.click(stops[0])
  expect(current()).toBe(0)
  expect(ball()).toContain('scale(1.000)')
  expect(laid()).toBe(0)
  expect(ahead()).toBe('scaleX(1.0000)')
  // Off-screen pages are inert, so Tab never lands on a card you cannot see.
  expect(document.querySelectorAll('.deck-slide[inert]')).toHaveLength(2)
  expect(screen.queryByText(/Every fragment is a real review/)).toBeNull()
})
it('keeps review scrolling and paging keys inside the review, including its bottom edge', () => {
  render(<UnwrappedDeck data={deck()} meta={null} />)
  const review = screen.getAllByRole('region', { name: 'Original review' })[0]
  Object.defineProperties(review, { scrollHeight: { value: 1000 }, clientHeight: { value: 120 } })
  review.style.overflowY = 'auto'
  review.scrollTop = 880
  fireEvent.wheel(review, { deltaY: 120 })
  for (const key of ['End', 'Home', 'PageDown', 'PageUp']) fireEvent.keyDown(review, { key })
  const stops = document.querySelectorAll('.yarn-stop')
  expect(stops[0].getAttribute('aria-current')).toBe('step')
  // Explicit horizontal navigation still works from within the review.
  fireEvent.keyDown(review, { key: 'ArrowRight' })
  expect(stops[1].getAttribute('aria-current')).toBe('step')
})
it.each([true, false])('keeps Ask usable when every card is withheld or absent (withheld: %s)', (withheld) => {
  const data = deck()
  data.cards = withheld ? data.cards.map((card) => ({ ...card, withheld: 'Insufficient evidence' })) : []
  const { container } = render(<UnwrappedDeck data={data} meta={null} />)
  expect(container.querySelector('.unwrapped-card')).toBeNull()
  expect(container.querySelectorAll('.yarn-stop')).toHaveLength(1)
  expect(screen.getByRole('button', { name: 'Ask the reviews' }).getAttribute('aria-current')).toBe('step')
  expect(screen.getByRole('heading', { name: 'Ask the reviews' })).toBeTruthy()
  expect(screen.getByLabelText('Your question')).toBeTruthy()
})
it('filters withheld insights without hiding a populated rejected card', () => {
  const data = deck()
  data.cards[0].verification.verdict = 'REJECTED'
  const { container } = render(<UnwrappedDeck data={data} meta={null} />)
  expect(container.querySelector('[data-card-id="C1"][data-verdict="REJECTED"]')).toBeTruthy()
  expect(container.querySelector('[data-card-id="C4"]')).toBeNull()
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
  expect(screen.queryByRole('link', { name: /^Evidence/ })).toBeNull()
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
it('lands on Highlights without pipeline diagnostics, opens topic evidence, and has no review page', async () => {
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
  expect(within(nav).getAllByRole('link').map((link) => link.textContent)).toEqual(['Overview', 'Highlights', 'Topics'])
  // The date range sits above the deck in the shell, as on Overview and Topics.
  expect(document.querySelector('.dataset-window')?.textContent).toMatch(/days?$/)
  expect(document.querySelector('.deck-progress')?.textContent).not.toMatch(/\d{4}/)
  const retainedDeck = document.querySelector('.deck-host')
  await act(async () => { window.location.hash = '/overview'; window.dispatchEvent(new HashChangeEvent('hashchange')) })
  const overview = screen.getByRole('region', { name: 'Overview' })
  expect(overview).toBeTruthy()
  // This fixture deliberately has no Overview response; its failure stays on that page.
  expect(await within(overview).findByRole('alert')).toHaveProperty('textContent', 'HTTP 404')
  expect(document.querySelector('.deck-host')).toBe(retainedDeck)
  expect(screen.getByRole('link', { name: 'Overview' }).getAttribute('aria-current')).toBe('page')
  await act(async () => { window.location.hash = '/topics/grp_fixture'; window.dispatchEvent(new HashChangeEvent('hashchange')) })
  expect(await screen.findByText('Topic evidence')).toBeTruthy()
  // Asking lives only on the deck's last page.
  expect(document.documentElement.classList.contains('deck-view')).toBe(false)
  expect(screen.queryByRole('heading', { name: 'Ask the reviews' })).toBeNull()
  // Reviews open on their store directly; the old in-app review page is gone.
  await act(async () => { window.location.hash = '/records/r'; window.dispatchEvent(new HashChangeEvent('hashchange')) })
  expect(await screen.findByText('Page not found')).toBeTruthy()
})
it('only a 404 redirects Unwrapped to Topics and says so on the Topics page', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => url === '/api/themes' ? json({ meta: run.meta, themes: [] }) : url === '/api/topics' ? json({ meta: run.meta, topics: [] }) : json({}, 404)))
  render(<Shell />)
  expect(await screen.findByText('No Highlights for this dataset, so here are its topics.')).toBeTruthy()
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
  expect(container.querySelector('.deck-number')?.textContent).toBe('2.1× Usual Negative Share')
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
  // C1 has the deck's own name, whatever the artifact calls it.
  expect(screen.getByRole('heading', { level: 2 }).textContent).toBe('Feedback Summary')
  expect(container.querySelector('.deck-number')?.textContent).toBe('1,234 Reviews')
  expect(container.querySelector('.deck-metrics')).toBeNull()
  expect(container.textContent).not.toContain('Busiest day')
  expect(container.querySelector('.computation')).toBeNull()
  expect(container.textContent).not.toContain('internal_count')
  expect(container.querySelector('.verification-note')).toBeNull()
  expect(container.textContent).not.toContain(card.verification.explanation)
})
it('formats UTC dates and cross-year windows without changing unrelated ISO tokens', () => {
  expect(humanDate('2026-10-11T23:30:00-07:00')).toBe('Oct 12, 2026')
  expect(windowText({ start: '2025-12-23', end: '2026-01-20', days: 29 })).toBe('Dec 23, 2025 – Jan 20, 2026')
  // The deck names the window once, so a card title drops the repeat.
  const data = deck(), card = { ...data.cards[0], card_id: 'C6' }
  card.title = 'Other date 2026-09-29 from 2026-10-01 to 2026-10-20'
  expect(cardTitle(card, data.window)).toBe('Other date 2026-09-29')
  card.title = 'From 2026-10-01 to 2026-10-20 and beyond'
  expect(cardTitle(card, data.window)).toBe('From Oct 1 to Oct 20 and beyond')
  expect(shortLabel('A'.repeat(70))).toBe('A'.repeat(47) + '…')
})
it('C8 gives its space to the review notes without question or disclaimer copy', () => {
  const data = deck(), card = data.cards[2]
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect(container.querySelectorAll('.verdict')).toHaveLength(card.note!.verification.verdict === 'VERIFIED' ? 0 : 1)
  expect(container.querySelector('.ransom-note .related')).toBeNull()
  expect(screen.queryByText(card.note!.question)).toBeNull()
  expect(container.querySelector('.ransom-note .note-disclaimer')).toBeNull()
  expect(screen.queryByText('Rehearsed answer')).toBeNull()
  expect(container.querySelector('.verification-note')).toBeNull()
})
it('labels the C1 runs in a legend instead of a metric row', () => {
  const data = deck(), card = data.cards[0]
  card.numbers = { reviews: 100, positive: 90, negative: 10, neutral: 0, unrated: 0, positive_share: .9, negative_share: .1, busiest_day: '2026-10-11' }
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect([...container.querySelectorAll('.visual-legend span')].map((item) => item.textContent)).toEqual(['90.0% positive', '10.0% negative'])
  // One dot per review in the disc, sorted into a pie, drawn on one canvas.
  expect(container.querySelector('canvas.card-canvas.dot-disc')).toBeTruthy()
  const marks = drawingFor(card)!.marks
  expect(marks.filter((mark) => mark.tone === 'a')).toHaveLength(90)
  expect(marks.filter((mark) => mark.tone === 'ink')).toHaveLength(10)
  expect(container.querySelector('.deck-metrics')).toBeNull()
  // The card's Topic link opens that topic on the Topics page, not a separate evidence page.
  const topic = screen.getByRole('link', { name: /^Topic/ })
  expect(topic.getAttribute('href')).toBe(`#/topics?topic=${encodeURIComponent(card.topic_id!)}&from=highlights`)
  expect(screen.queryByRole('link', { name: /^Evidence/ })).toBeNull()
})
it('rounds Top Complaints to a complete pyramid laid bottom-up, keeping the share, with a mention/other legend', () => {
  const data = deck(), card = { ...data.cards[0], card_id: 'C2' }
  // 62 reviews round to the nearest complete pyramid: 8 rows, 64 triangles, none missing at the top.
  card.numbers = { members: 17, all_polarity_reviews: 62, share_of_all_polarity: 17 / 62 }
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect([...container.querySelectorAll('.visual-legend span')].map((item) => item.textContent)).toEqual(['Mention this complaint', 'Other negative reviews'])
  expect(container.querySelector('canvas.card-canvas.pyramid')).toBeTruthy()
  const drawing = drawingFor(card)!
  expect(drawing.marks).toHaveLength(64)
  expect(drawing.marks.filter((mark) => mark.shape === 'up')).toHaveLength(36)
  expect(drawing.marks.filter((mark) => mark.tone === 'lit')).toHaveLength(Math.round(64 * 17 / 62))
  // Bricks are laid one at a time, the bottom row first, and the lit topic reviews first, so
  // they are the foundation.
  const delays = drawing.marks.map((mark) => mark.delay), ys = drawing.marks.map((mark) => mark.y)
  expect(delays).toEqual([...delays].sort((x, y) => x - y))
  expect(new Set(delays).size).toBe(64)
  expect(ys[0]).toBeGreaterThan(ys[ys.length - 1])
  expect(drawing.marks.slice(0, 18).every((mark) => mark.tone === 'lit')).toBe(true)
})
it('counts the longest goodbye in leap-year calendars with 12 hours per circled day, and says why they quit', () => {
  const data = deck(), card = { ...data.cards[0], card_id: 'C6', topic_label: 'Punishing late bosses' }
  card.numbers = { playtime_hours: 140 }
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect(container.querySelector('.summary')?.textContent).toBe('Why they quit: Punishing late bosses')
  expect(container.querySelector('.calendar-stage figcaption')?.textContent).toBe('12 Hours per Day')
  expect(container.querySelector('canvas.card-canvas.month-calendars[aria-hidden="true"]')).toBeTruthy()
  // 140 hours is eleven complete 12-hour days and eight hours toward the twelfth.
  expect(container.querySelector('.calendar-stage .sr-only')?.textContent).toContain('1 calendar in a 1 by 1 grid. 11 complete days circled.')
  expect(container.querySelector('.calendar-stage .sr-only')?.textContent).toContain('8 remaining hours')
  expect(container.querySelector('svg.clock-backdrop')).toBeNull()
})
it('names the cards Feedback Summary, Most Loved Feature: and Most Helpful', () => {
  const data = deck(), card = data.cards[0]
  expect(['C1', 'C3', 'C5'].map((id) => cardTitle({ ...card, card_id: id }, data.window))).toEqual(['Feedback Summary', 'Most Loved Feature:', 'Most Helpful'])
})
it('uses exactly one car per helpful vote, including counts above the old visual cap', () => {
  const data = deck(), card = { ...data.cards[0], card_id: 'C5', numbers: { helpful_votes: 1001 } }
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect(screen.getByRole('heading', { name: 'Most Helpful' })).toBeTruthy()
  expect(container.querySelector('.parking-lot')?.getAttribute('data-car-count')).toBe('1001')
  expect(container.querySelector('.parking-stage .sr-only')?.textContent).toBe('1,001 cars, one for each helpful vote on this review.')
  expect(container.querySelector('.parking-stage figcaption')?.textContent).toBe('people who found this helpful')
  expect(container.querySelector('.parking-legend-car')).toBeTruthy()
  expect(container.querySelector('.ball-stack')).toBeNull()
})
it('shows Most Loved Feature as the share of positive reviews that mention it, in a heart of hexagons', () => {
  const data = deck(), card = { ...data.cards[0], card_id: 'C3' }
  card.numbers = { members: 132, all_polarity_reviews: 587, share_of_all_polarity: 132 / 587, topic_reviews: 140 }
  const { container } = render(<UnwrappedCard card={card} window={data.window} />)
  expect(container.querySelector('.deck-number')?.textContent).toBe('22.5% of Positive Reviews Mention It')
  expect([...container.querySelectorAll('.visual-legend span')].map((item) => item.textContent)).toEqual(['Mention this feature', 'Other positive reviews'])
  expect(container.querySelector('canvas.card-canvas.hex-heart')).toBeTruthy()
  // Every cell is drawn once, and the fill covers the share of them from the bottom up.
  const drawing = drawingFor(card)!, cells = drawing.marks.filter((mark) => mark.tone === 'base'), fill = drawing.marks.filter((mark) => mark.tone === 'lit')
  expect(drawing.marks.every((mark) => mark.shape === 'hex')).toBe(true)
  expect(cells.length).toBeGreaterThan(300)
  expect(fill).toHaveLength(Math.round(cells.length * 132 / 587))
  expect(Math.min(...fill.map((mark) => mark.y))).toBeGreaterThan(Math.min(...cells.map((mark) => mark.y)))
  expect(Math.max(...fill.map((mark) => mark.y))).toBe(Math.max(...cells.map((mark) => mark.y)))
  expect(drawing.beat).toBe(true)
  // Geometry is computed once per card.
  expect(drawingFor(card)).toBe(drawing)
})
it('alternates which side each page puts its visual on', () => {
  const data = deck()
  data.cards[1].withheld = null
  render(<UnwrappedDeck data={data} meta={null} />)
  expect([...document.querySelectorAll('.unwrapped-card')].map((card) => card.classList.contains('is-flipped'))).toEqual([false, true, false])
})
it('jar labels add decimals only when two different shares would read the same', () => {
  expect(shareLabels([0.34, 0.7])).toEqual(['34%', '70%'])
  expect(shareLabels([0.012, 0.014])).toEqual(['1.2%', '1.4%'])
  expect(shareLabels([0.0121, 0.0124])).toEqual(['1.21%', '1.24%'])
  // Equal shares stay whole: there is nothing to tell apart.
  expect(shareLabels([0.05, 0.05])).toEqual(['5%', '5%'])
})
