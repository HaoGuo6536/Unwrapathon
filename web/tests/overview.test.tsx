import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { configureDataset } from '../src/api/client'
import type { OverviewData, OverviewReview } from '../src/api/types'
import { Overview } from '../src/pages/Overview'

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
})
const fetchMock = vi.fn<typeof fetch>()
const review = (index: number, extra: Partial<OverviewReview> = {}): OverviewReview => ({
  record_id: `review-${index}`, source_type: 'steam', source_uri: `https://steamcommunity.com/reviews/${index}`,
  content_raw: `Review ${index}: the soundtrack is memorable.`, timestamp_source: Date.UTC(2026, 9, 24 - index) / 1000,
  sentiment: 'positive', stars: null, recommended: true, helpful_votes: index, app_version: null,
  playtime_hours: 20 + index, ...extra,
})
function fixture(extra: Partial<OverviewData> = {}): OverviewData {
  return {
    dataset: 'steam_42', product: { title: 'Example game', source_type: 'steam', source_uri: 'https://store.steampowered.com/app/42/' },
    window: { start: '2026-10-18', end: '2026-10-24', days: 7 }, total_reviews: 7, matched_reviews: 7,
    sentiment: { positive: 5, neutral: 0, negative: 1, unrated: 1 },
    activity: Array.from({ length: 7 }, (_, index) => ({ date: `2026-10-${18 + index}`, count: 1,
      positive: index < 5 ? 1 : 0, neutral: 0, negative: index === 5 ? 1 : 0, unrated: index === 6 ? 1 : 0 })),
    keywords: [{ keyword: 'soundtrack', count: 5 }, { keyword: 'controls', count: 2 }],
    capabilities: { ratings: false, helpful_votes: true }, coverage: 'all_retained', coverage_note: null,
    excluded_records: 0, reviews: [review(0), review(1), review(2), review(3), review(4)],
    offset: 0, limit: 5, ...extra,
  }
}
const requests = () => fetchMock.mock.calls.map(([url]) => new URL(String(url), 'http://localhost').searchParams)
const lastRequest = () => requests().at(-1)!
const feed = () => screen.getByRole('region', { name: 'Reviews' })
async function open(data = fixture()) {
  fetchMock.mockImplementation(async () => json(data))
  render(<Overview />)
  await screen.findByRole('heading', { name: 'Example game' })
  await waitFor(() => expect(within(feed()).getAllByRole('article')).toHaveLength(data.reviews.length))
  return data
}

beforeEach(() => { configureDataset(null); vi.stubGlobal('fetch', fetchMock) })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); fetchMock.mockReset(); configureDataset(null) })

it('sends keyword selection to the API and keeps the full-dataset summaries unchanged', async () => {
  const data = await open()
  const activity = screen.getByRole('region', { name: 'Review activity' }).textContent
  const sentiment = screen.getByRole('region', { name: 'Review sentiment' }).textContent
  fetchMock.mockResolvedValueOnce(json({ ...data, matched_reviews: 1, reviews: [data.reviews[0]] }))
  const chips = within(screen.getByRole('group', { name: 'Keywords' }))
  expect(chips.getAllByRole('button').map(button => button.getAttribute('aria-label') || button.textContent))
    .toEqual(['All keywords', 'soundtrack, 5 reviews', 'controls, 2 reviews'])
  fireEvent.click(chips.getByRole('button', { name: 'soundtrack, 5 reviews' }))
  await screen.findByText('1 matching')
  expect(screen.queryByRole('button', { name: 'Expand reviews' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Next reviews' })).toBeNull()
  expect(lastRequest().get('keyword')).toBe('soundtrack')
  expect(lastRequest().get('offset')).toBe('0')
  const keyword = screen.getByRole('button', { name: 'soundtrack: 5 reviews' })
  expect(keyword.getAttribute('aria-pressed')).toBe('true')
  expect(screen.getByRole('region', { name: 'Review activity' }).textContent).toBe(activity)
  expect(screen.getByRole('region', { name: 'Review sentiment' }).textContent).toBe(sentiment)
  expect(screen.getByRole('heading', { name: 'Example game' })).toBeTruthy()
  expect(screen.getByText('7 reviews', { selector: '.ov-product-meta span' })).toBeTruthy()
  fireEvent.click(keyword)
  await screen.findByText('7 total')
  expect(lastRequest().get('keyword')).toBe('')
  expect(chips.getByRole('button', { name: 'soundtrack, 5 reviews' }).getAttribute('aria-pressed')).toBe('false')
  expect(chips.getByRole('button', { name: 'All keywords' }).getAttribute('aria-pressed')).toBe('true')
})

it('keeps genuine app-store sentiment and combines it with sort without a rating filter', async () => {
  const data = await open(fixture({
    dataset: 'app_example', product: { title: 'Example game', source_type: 'app_store', source_uri: 'https://play.google.com/store/apps/details?id=example' },
    capabilities: { ratings: true, helpful_votes: true },
    reviews: [review(0, { source_type: 'app_store', stars: 3, sentiment: 'neutral', recommended: null })],
  }))
  fetchMock.mockImplementation(async () => json({ ...data, matched_reviews: 1 }))
  fireEvent.click(within(screen.getByRole('group', { name: 'Sentiment' })).getByRole('button', { name: 'Neutral' }))
  await waitFor(() => expect(lastRequest().get('sentiment')).toBe('neutral'))
  expect(screen.queryByRole('group', { name: 'Rating' })).toBeNull()
  fireEvent.change(screen.getByLabelText('Sort by'), { target: { value: 'helpful' } })
  await waitFor(() => expect(Object.fromEntries(lastRequest())).toMatchObject({ sentiment: 'neutral', rating: 'all', sort: 'helpful', offset: '0' }))
  expect(await screen.findByText('3/5 rating')).toBeTruthy()
  expect(screen.getByText(/4–5 positive, 3 neutral, 1–2 negative/)).toBeTruthy()
})

it('submits trimmed search text explicitly and clears an empty result back to the initial list', async () => {
  const data = await open()
  const before = fetchMock.mock.calls.length
  const search = screen.getByRole('searchbox', { name: 'Search reviews' })
  fireEvent.change(search, { target: { value: '  missing phrase  ' } })
  expect(fetchMock.mock.calls.length).toBe(before)
  fetchMock.mockResolvedValueOnce(json({ ...data, matched_reviews: 0, reviews: [] }))
  fireEvent.click(screen.getByRole('button', { name: 'Search' }))
  expect(await screen.findByText('No reviews match these filters.')).toBeTruthy()
  expect(lastRequest().get('q')).toBe('missing phrase')
  expect(within(feed()).queryByRole('article')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }))
  await waitFor(() => expect(within(feed()).getAllByRole('article')).toHaveLength(5))
  expect((search as HTMLInputElement).value).toBe('')
  expect(screen.queryByRole('button', { name: 'Clear all' })).toBeNull()
  expect(screen.getByText('7 total')).toBeTruthy()
})

it('pages through matching reviews and resets the offset after a filter change', async () => {
  const data = await open()
  const list = within(feed()).getByRole('region', { name: 'Review list' })
  expect((screen.getByRole('button', { name: 'Previous reviews' }) as HTMLButtonElement).disabled).toBe(true)
  list.scrollTop = 120
  fetchMock.mockResolvedValueOnce(json({ ...data, offset: 5, reviews: [review(5, { sentiment: 'negative', recommended: false }), review(6, { sentiment: 'unrated', recommended: null })] }))
  fireEvent.click(screen.getByRole('button', { name: 'Next reviews' }))
  expect(await screen.findByText('6–7 of 7')).toBeTruthy()
  expect(lastRequest().get('offset')).toBe('5')
  expect(lastRequest().get('limit')).toBe('5')
  expect(list.scrollTop).toBe(0)
  expect((screen.getByRole('button', { name: 'Next reviews' }) as HTMLButtonElement).disabled).toBe(true)
  fetchMock.mockResolvedValueOnce(json(data))
  fireEvent.click(screen.getByRole('button', { name: 'Previous reviews' }))
  await screen.findByText('1–5 of 7')
  expect(lastRequest().get('offset')).toBe('0')
  fetchMock.mockResolvedValueOnce(json({ ...data, offset: 5, reviews: [review(5), review(6)] }))
  fireEvent.click(screen.getByRole('button', { name: 'Next reviews' }))
  await screen.findByText('6–7 of 7')
  list.scrollTop = 80
  fetchMock.mockResolvedValueOnce(json({ ...data, matched_reviews: 1, offset: 0, reviews: [review(5, { sentiment: 'negative', recommended: false })] }))
  fireEvent.click(within(screen.getByRole('group', { name: 'Sentiment' })).getByRole('button', { name: 'Negative' }))
  await screen.findByText('1 matching')
  expect(Object.fromEntries(lastRequest())).toMatchObject({ sentiment: 'negative', offset: '0' })
  expect(list.scrollTop).toBe(0)
})

it('omits Steam neutral and rating filters and replaces failed artwork with an honest fallback', async () => {
  await open()
  expect(screen.queryByRole('group', { name: 'Rating' })).toBeNull()
  expect(screen.queryByText('Rating', { exact: true })).toBeNull()
  expect(within(screen.getByRole('group', { name: 'Sentiment' })).queryByRole('button', { name: 'Neutral' })).toBeNull()
  expect(screen.queryByText(/Based on Steam recommendations/)).toBeNull()
  fireEvent.error(screen.getByRole('img', { name: 'Example game cover artwork' }))
  expect(screen.getByText('Artwork unavailable')).toBeTruthy()
  expect(screen.queryByRole('img', { name: 'Example game cover artwork' })).toBeNull()
})

it('shows a square Google Play app icon and falls back if the lookup or image fails', async () => {
  await open(fixture({ dataset: 'gplay_com_example_app', product: {
    title: 'Example game', source_type: 'app_store',
    source_uri: 'https://play.google.com/store/apps/details?id=com.example.app',
  } }))
  const icon = screen.getByRole('img', { name: 'Example game app icon' })
  expect(icon.getAttribute('src')).toBe('/api/product-icon')
  expect(icon.getAttribute('width')).toBe(icon.getAttribute('height'))
  expect(icon.parentElement?.classList.contains('ov-product-icon')).toBe(true)
  fireEvent.error(icon)
  expect(screen.getByText('Artwork unavailable')).toBeTruthy()
})

it('loads the selected hub dataset icon rather than the default app icon', async () => {
  const data = fixture({ dataset: 'gplay_com_example_app', product: {
    title: 'Example game', source_type: 'app_store', source_uri: null,
  } })
  fetchMock.mockResolvedValue(json(data))
  render(<Overview dataset={{ slug: data.dataset, title: 'Example game', source_type: 'app_store',
    records: 7, topics: 1, window: 7, created_at: null, protected: false, loaded: true, has_unwrapped: false }} />)
  const icon = await screen.findByRole('img', { name: 'Example game app icon' })
  expect(icon.getAttribute('src')).toBe('/api/d/gplay_com_example_app/product-icon')
})

it('opens the original review without fetching or navigating, restores focus on close, and only exposes safe source links', async () => {
  const long = 'This soundtrack is memorable, but the controls need more adjustment. '.repeat(8)
  await open(fixture({ product: { title: 'Example game', source_type: 'steam', source_uri: 'javascript:alert(1)' },
    reviews: [review(0, { record_id: 'review /?#0', content_raw: long }), review(1, { source_uri: 'javascript:alert(1)' }), review(2, { source_uri: 'not a URL' })] }))
  const articles = within(feed()).getAllByRole('article')
  for (const article of articles) {
    expect(within(article).getByRole('button', { name: 'Read full review' })).toBeTruthy()
    expect(within(article).queryByRole('link', { name: 'Read full review' })).toBeNull()
    expect(within(article).queryByRole('button', { name: 'Show less' })).toBeNull()
  }
  const source = within(articles[0]).getByRole('link', { name: 'Source' })
  expect(source.getAttribute('href')).toBe('https://steamcommunity.com/reviews/0')
  expect(source.getAttribute('target')).toBe('_blank')
  expect(source.getAttribute('rel')).toBe('noopener noreferrer')
  expect(within(articles[1]).queryByRole('link', { name: 'Source' })).toBeNull()
  expect(within(articles[2]).queryByRole('link', { name: 'Source' })).toBeNull()
  expect(screen.getByRole('link', { name: 'View on Steam' }).getAttribute('href')).toBe('https://store.steampowered.com/app/42/')
  const before = fetchMock.mock.calls.length
  const hash = window.location.hash
  const opener = within(articles[0]).getByRole('button', { name: 'Read full review' })
  opener.focus()
  fireEvent.click(opener)
  const dialog = await screen.findByRole('dialog', { name: 'Original review' })
  expect(within(dialog).getByText(long.trim()).textContent).toBe(long)
  const dialogSource = within(dialog).getByRole('link', { name: 'Source' })
  expect(dialogSource.getAttribute('href')).toBe('https://steamcommunity.com/reviews/0')
  expect(dialogSource.getAttribute('target')).toBe('_blank')
  expect(dialogSource.getAttribute('rel')).toBe('noopener noreferrer')
  expect(fetchMock.mock.calls.length).toBe(before)
  expect(window.location.hash).toBe(hash)
  fireEvent.click(within(dialog).getByRole('button', { name: /Close/ }))
  await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Original review' })).toBeNull())
  expect(document.activeElement).toBe(opener)
  expect(fetchMock.mock.calls.length).toBe(before)
  expect(within(feed()).getAllByRole('article')).toHaveLength(3)
  expect(screen.getByText('1–3 of 7')).toBeTruthy()

  const unsafeOpener = within(articles[1]).getByRole('button', { name: 'Read full review' })
  unsafeOpener.focus()
  fireEvent.click(unsafeOpener)
  const unsafeDialog = await screen.findByRole('dialog', { name: 'Original review' })
  expect(within(unsafeDialog).getByText('Review 1: the soundtrack is memorable.')).toBeTruthy()
  expect(within(unsafeDialog).queryByRole('link', { name: 'Source' })).toBeNull()
  fireEvent(unsafeDialog, new Event('cancel', { cancelable: true }))
  await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Original review' })).toBeNull())
  expect(document.activeElement).toBe(unsafeOpener)
  expect(fetchMock.mock.calls.length).toBe(before)
})

it('shows explicit empty dataset states without inventing sentiment or dated activity', async () => {
  const data = fixture({ total_reviews: 0, matched_reviews: 0, reviews: [], keywords: [], activity: [],
    window: { start: null, end: null, days: 0 }, sentiment: { positive: 0, neutral: 0, negative: 0, unrated: 0 } })
  fetchMock.mockResolvedValue(json(data))
  render(<Overview />)
  expect(await screen.findByText('No reviews are available in this dataset.')).toBeTruthy()
  expect(screen.getByText('No recurring keywords in this dataset yet.')).toBeTruthy()
  expect(screen.getByText(/No dated reviews available/)).toBeTruthy()
  expect(screen.getByText('No reviews available')).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Next reviews' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Expand reviews' })).toBeNull()
  expect(screen.getByText('Review dates unavailable')).toBeTruthy()
})

it('offers retry after an Overview API failure', async () => {
  fetchMock.mockResolvedValueOnce(json({ error: 'Dataset temporarily unavailable' }, 503))
  render(<Overview />)
  expect(await screen.findByRole('alert')).toHaveProperty('textContent', 'HTTP 503: Dataset temporarily unavailable')
  fetchMock.mockResolvedValueOnce(json(fixture()))
  fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(await screen.findByRole('heading', { name: 'Review activity' })).toBeTruthy()
})

it('keeps the product and summary charts ahead of filters and reviews in reading and keyboard order', async () => {
  await open()
  const regions = ['Example game', 'Review sentiment', 'Top keywords', 'Review activity', 'Filter reviews', 'Reviews']
    .map(name => screen.getByRole('region', { name }))
  for (let index = 1; index < regions.length; index++) {
    expect(regions[index - 1].compareDocumentPosition(regions[index]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  }
  const keyword = screen.getByRole('button', { name: 'soundtrack: 5 reviews' })
  const filter = within(screen.getByRole('group', { name: 'Sentiment' })).getByRole('button', { name: 'All' })
  expect(keyword.compareDocumentPosition(filter) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
})

it('jumps to a review page and rejects empty, fractional, and out-of-range page numbers', async () => {
  const data = await open()
  const page = screen.getByRole('spinbutton', { name: 'Review page number' })
  const before = fetchMock.mock.calls.length
  for (const value of ['', '0', '3', '1.5']) {
    fireEvent.change(page, { target: { value } })
    fireEvent.click(screen.getByRole('button', { name: /^Go$/ }))
    expect(screen.getByRole('alert').textContent).toBe('Enter a page from 1 to 2.')
    expect(fetchMock.mock.calls.length).toBe(before)
  }
  fireEvent.change(page, { target: { value: '2' } })
  expect(screen.queryByRole('alert')).toBeNull()
  fetchMock.mockResolvedValueOnce(json({ ...data, offset: 5, reviews: [review(5), review(6)] }))
  fireEvent.click(screen.getByRole('button', { name: /^Go$/ }))
  await screen.findByText('6–7 of 7')
  expect(lastRequest().get('offset')).toBe('5')
  expect((screen.getByRole('spinbutton', { name: 'Review page number' }) as HTMLInputElement).value).toBe('2')
  fetchMock.mockResolvedValueOnce(json({ ...data, matched_reviews: 1, reviews: [data.reviews[0]], offset: 0 }))
  fireEvent.click(within(screen.getByRole('group', { name: 'Keywords' })).getByRole('button', { name: 'soundtrack, 5 reviews' }))
  await screen.findByText('1 matching')
  expect(lastRequest().get('offset')).toBe('0')
  expect(screen.queryByRole('spinbutton', { name: 'Review page number' })).toBeNull()
})

it('shows five reviews in a focusable list region with pagination and no expand or collapse control', async () => {
  await open()
  const list = within(feed()).getByRole('region', { name: 'Review list' })
  expect(within(list).getAllByRole('article')).toHaveLength(5)
  expect(list.getAttribute('tabindex')).toBe('0')
  list.focus()
  expect(document.activeElement).toBe(list)
  expect(screen.getByText('1–5 of 7')).toBeTruthy()
  expect(screen.getByRole('spinbutton', { name: 'Review page number' })).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Next reviews' })).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Expand reviews' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Collapse reviews' })).toBeNull()
  expect(lastRequest().get('limit')).toBe('5')
})

it('pages through five reviews then the final two without skipping records', async () => {
  const data = fixture()
  const allReviews = Array.from({ length: 7 }, (_, index) => review(index))
  fetchMock.mockImplementation(async url => {
    const params = new URL(String(url), 'http://localhost').searchParams
    const offset = Number(params.get('offset'))
    const limit = Number(params.get('limit'))
    return json({ ...data, offset, limit, reviews: allReviews.slice(offset, offset + limit) })
  })
  render(<Overview />)
  await screen.findByText('1–5 of 7')
  expect(Object.fromEntries(lastRequest())).toMatchObject({ offset: '0', limit: '5' })
  const visibleReviews = () => within(feed()).getAllByRole('article').map(article => within(article).getByText(/^Review \d+:/).textContent)
  const visited = visibleReviews()
  expect(within(feed()).getAllByRole('article')).toHaveLength(5)
  fireEvent.click(screen.getByRole('button', { name: 'Next reviews' }))
  await screen.findByText('6–7 of 7')
  expect(Object.fromEntries(lastRequest())).toMatchObject({ offset: '5', limit: '5' })
  visited.push(...visibleReviews())
  expect(visited).toEqual(allReviews.map(({ content_raw }) => content_raw))
  expect(within(feed()).getAllByRole('article')).toHaveLength(2)
  expect((screen.getByRole('button', { name: 'Next reviews' }) as HTMLButtonElement).disabled).toBe(true)
})

it('preserves filtered pagination when opening a review and returns to five reviews when cleared', async () => {
  const data = fixture({ sentiment: { positive: 7, neutral: 0, negative: 0, unrated: 0 }, keywords: [{ keyword: 'soundtrack', count: 7 }] })
  const allReviews = Array.from({ length: 7 }, (_, index) => review(index))
  fetchMock.mockImplementation(async url => {
    const params = new URL(String(url), 'http://localhost').searchParams
    const offset = Number(params.get('offset'))
    const limit = Number(params.get('limit'))
    return json({ ...data, offset, limit, reviews: allReviews.slice(offset, offset + limit) })
  })
  render(<Overview />)
  await screen.findByText('1–5 of 7')
  fireEvent.click(within(screen.getByRole('group', { name: 'Sentiment' })).getByRole('button', { name: 'Positive' }))
  await waitFor(() => expect(lastRequest().get('sentiment')).toBe('positive'))
  fireEvent.click(within(screen.getByRole('group', { name: 'Keywords' })).getByRole('button', { name: 'soundtrack, 7 reviews' }))
  await waitFor(() => expect(lastRequest().get('keyword')).toBe('soundtrack'))
  fireEvent.change(screen.getByRole('searchbox', { name: 'Search reviews' }), { target: { value: 'memorable' } })
  fireEvent.click(screen.getByRole('button', { name: 'Search' }))
  await waitFor(() => expect(lastRequest().get('q')).toBe('memorable'))
  fireEvent.change(screen.getByLabelText('Sort by'), { target: { value: 'oldest' } })
  await waitFor(() => expect(lastRequest().get('sort')).toBe('oldest'))
  await waitFor(() => expect(feed().getAttribute('aria-busy')).toBe('false'))
  fireEvent.click(screen.getByRole('button', { name: 'Next reviews' }))
  await screen.findByText('6–7 of 7')
  const beforeDialog = fetchMock.mock.calls.length
  const opener = within(within(feed()).getAllByRole('article')[0]).getByRole('button', { name: 'Read full review' })
  opener.focus()
  fireEvent.click(opener)
  const dialog = await screen.findByRole('dialog', { name: 'Original review' })
  expect(within(dialog).getByText(review(5).content_raw)).toBeTruthy()
  fireEvent.click(within(dialog).getByRole('button', { name: /Close/ }))
  await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Original review' })).toBeNull())
  expect(document.activeElement).toBe(opener)
  expect(screen.getByText('6–7 of 7')).toBeTruthy()
  expect(fetchMock.mock.calls.length).toBe(beforeDialog)
  expect(Object.fromEntries(lastRequest())).toMatchObject({ sentiment: 'positive', keyword: 'soundtrack', q: 'memorable', sort: 'oldest', offset: '5', limit: '5' })
  expect((screen.getByRole('searchbox', { name: 'Search reviews' }) as HTMLInputElement).value).toBe('memorable')
  expect((screen.getByRole('spinbutton', { name: 'Review page number' }) as HTMLInputElement).value).toBe('2')
  fireEvent.click(screen.getByRole('button', { name: 'Clear all' }))
  await screen.findByText('1–5 of 7')
  expect(Object.fromEntries(lastRequest())).toMatchObject({ sentiment: 'all', rating: 'all', keyword: '', q: '', sort: 'newest', offset: '0', limit: '5' })
  expect((screen.getByRole('searchbox', { name: 'Search reviews' }) as HTMLInputElement).value).toBe('')
  expect(screen.queryByRole('button', { name: 'Clear all' })).toBeNull()
  expect(screen.getByText('7 total')).toBeTruthy()
  expect(within(feed()).getAllByRole('article')).toHaveLength(5)
  expect(within(feed()).getAllByRole('article').map(article => within(article).getByText(/^Review \d+:/).textContent))
    .toEqual(allReviews.slice(0, 5).map(({ content_raw }) => content_raw))
})
