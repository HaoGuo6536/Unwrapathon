import { useCallback, useEffect, useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { getOverview } from '../api/client'
import type { Dataset, OverviewData, OverviewFilters, OverviewReview, ReviewSentiment } from '../api/types'
import { Icon } from '../components/Icon'
import { LoadState } from '../components/LoadState'
import { ReviewActivity, ReviewSentimentChart } from '../components/OverviewCharts'
import { useResource } from '../hooks/useResource'
import { humanDate, windowText } from '../presentation'
import { takeEntry, usePageEdges } from '../tab-scroll'
import './overview.css'

const DEFAULT_FILTERS: OverviewFilters = { sentiment: 'all', rating: 'all', keyword: '', q: '', sort: 'newest', offset: 0, limit: 5 }
const loadOverview = (signal: AbortSignal) => getOverview(DEFAULT_FILTERS, signal)
const sources = { steam: 'Steam', app_store: 'Google Play', reddit: 'Reddit', youtube: 'YouTube', twitter_support: 'Twitter' }
const sentiments: Record<ReviewSentiment, string> = { positive: 'Positive', neutral: 'Neutral', negative: 'Negative', unrated: 'Unrated' }
const number = (value: number) => value.toLocaleString('en-US')
const safeSource = (uri: string | null) => { try { return uri && ['https:', 'http:'].includes(new URL(uri).protocol) ? uri : null } catch { return null } }

export function Overview({ dataset }: { dataset?: Dataset }) {
  const result = useResource(loadOverview)
  usePageEdges('/overview')
  // Reached by scrolling up out of Unwrapped: open at the bottom, where that scroll comes from.
  // Panels below the charts keep loading, so the page stays pinned to its bottom while it grows
  // (for a moment at most), until the reader scrolls or types.
  const loaded = !!result.data
  useEffect(() => {
    if (!loaded || takeEntry('/overview') !== 'end') return
    const until = performance.now() + 1500
    let frame = 0
    const pin = () => {
      window.scrollTo(0, document.documentElement.scrollHeight)
      frame = performance.now() < until ? requestAnimationFrame(pin) : 0
    }
    const release = () => cancelAnimationFrame(frame)
    frame = requestAnimationFrame(pin)
    const events = ['wheel', 'touchstart', 'keydown', 'pointerdown'] as const
    events.forEach((name) => window.addEventListener(name, release, { once: true, passive: true }))
    return () => { release(); events.forEach((name) => window.removeEventListener(name, release)) }
  }, [loaded])
  return <section className="page overview-page" aria-label="Overview">
    <LoadState {...result} />
    {result.data && <OverviewDashboard key={result.data.dataset} data={result.data} dataset={dataset} />}
  </section>
}

function ProductSummary({ data, dataset }: { data: OverviewData; dataset?: Dataset }) {
  const [artUnavailable, setArtUnavailable] = useState(false)
  const title = dataset?.title || data.product.title || data.dataset
  const steamId = /^steam_(\d+)$/.exec(data.dataset)?.[1]
  const appIcon = data.product.source_type === 'app_store'
  const artwork = steamId ? `https://cdn.akamai.steamstatic.com/steam/apps/${steamId}/library_600x900.jpg`
    : appIcon ? `/api${dataset ? `/d/${encodeURIComponent(dataset.slug)}` : ''}/product-icon` : null
  const source = steamId ? `https://store.steampowered.com/app/${steamId}/` : safeSource(data.product.source_uri)
  return <section className="ov-panel ov-product" aria-labelledby="ov-product-title">
    <div className={`ov-product-art${appIcon ? ' ov-product-icon' : ''}`}>
      {artwork && !artUnavailable ? <img
        src={artwork}
        alt={`${title} ${appIcon ? 'app icon' : 'cover artwork'}`} width="600" height={appIcon ? 600 : 900} onError={() => setArtUnavailable(true)} />
        : <div className="ov-art-fallback"><Icon name="quote" size={48} /><span>Artwork unavailable</span></div>}
    </div>
    <div className="ov-product-copy">
      <h1 id="ov-product-title">{title}</h1>
      <p className="ov-product-meta"><span>{sources[data.product.source_type]}</span><span>{number(data.total_reviews)} reviews</span></p>
      <p className="ov-product-description">A closer look at what people are saying. Explore recurring keywords, track review activity, and inspect feedback.</p>
      <p className="ov-product-window">{data.window.start && data.window.end ? windowText(data.window) : 'Review dates unavailable'}</p>
      <div className="ov-product-links"><a href="#/topics">Explore topics <Icon name="chevron" size={13} /></a>
        {source && <a href={source} target="_blank" rel="noopener noreferrer">View on {sources[data.product.source_type]} <Icon name="chevron" size={13} /></a>}</div>
    </div>
  </section>
}

function Keywords({ data, active, onSelect }: { data: OverviewData; active: string; onSelect: (word: string) => void }) {
  const most = Math.max(0, ...data.keywords.map(({ count }) => count))
  return <section className="ov-panel ov-keywords" aria-labelledby="ov-keywords-title">
    <div className="ov-panel-heading"><h2 id="ov-keywords-title">Top keywords</h2><span className="ov-muted">{number(data.total_reviews)} reviews</span></div>
    {/* Bars show each word's review count, scaled to the most-mentioned word. */}
    {data.keywords.length ? <ul className="ov-keyword-list">{data.keywords.map(({ keyword, count }) => {
      const width = most ? count / most * 100 : 0
      return <li key={keyword}><button type="button" className="ov-keyword" aria-pressed={active === keyword} onClick={() => onSelect(active === keyword ? '' : keyword)}
        aria-label={`${keyword}: ${number(count)} reviews`}>
        <span className="ov-keyword-name">{keyword}</span><span className="ov-keyword-track" aria-hidden="true"><span style={{ width: `${width}%` }} /></span>
        <span className="ov-keyword-percent" aria-hidden="true">{number(count)}</span>
      </button></li>
    })}</ul> : <p className="ov-empty">No recurring keywords in this dataset yet.</p>}
    <p className="ov-chart-footnote">Select a word to filter reviews. Words can overlap.</p>
  </section>
}

function ReviewEntry({ review }: { review: OverviewReview }) {
  const [opened, setOpened] = useState(false)
  const opener = useRef<HTMLButtonElement>(null)
  const wasOpen = useRef(false)
  useEffect(() => {
    if (wasOpen.current && !opened) opener.current?.focus()
    wasOpen.current = opened
  }, [opened])
  const source = safeSource(review.source_uri)
  return <><article className="ov-review">
    <div className={`ov-review-mark ov-tone-${review.sentiment}`} aria-hidden="true"><Icon name="quote" size={22} /></div>
    <div className="ov-review-body">
      <div className="ov-review-heading"><span className="ov-review-source">{sources[review.source_type]} review</span><time dateTime={new Date(review.timestamp_source * 1000).toISOString()}>{humanDate(review.timestamp_source, false)}</time></div>
      <div className="ov-review-badges"><span className={`ov-sentiment-label ov-tone-${review.sentiment}`}>{sentiments[review.sentiment]}</span>
        {review.stars != null && <span>{review.stars}/5 rating</span>}
        {review.playtime_hours != null && <span>{number(Math.round(review.playtime_hours))} hours played</span>}
      </div>
      <p className="ov-review-text is-truncated">{review.content_raw}</p>
      <div className="ov-review-actions">
        <button ref={opener} type="button" className="btn-link" aria-haspopup="dialog" onClick={() => setOpened(true)}>Read full review</button>
        {source ? <a href={source} target="_blank" rel="noopener noreferrer">Source <Icon name="chevron" size={12} /></a> : <span>Source link unavailable</span>}
        {review.helpful_votes != null && <span>{number(review.helpful_votes)} found helpful</span>}
      </div>
    </div>
  </article>{opened && <FullReview review={review} onClose={() => setOpened(false)} />}</>
}

function FullReview({ review, onClose }: { review: OverviewReview; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  const source = safeSource(review.source_uri)
  useEffect(() => {
    const element = dialog.current
    if (element && !element.open) {
      if (typeof element.showModal === 'function') element.showModal()
      else element.setAttribute('open', '')
    }
  }, [])
  return <dialog ref={dialog} className="ov-review-dialog" aria-labelledby={titleId} onClose={onClose}
    onCancel={(event) => { event.preventDefault(); onClose() }}>
    <div className="ov-review-dialog-heading"><h2 id={titleId}>Original review</h2><button type="button" className="btn-sm" onClick={onClose}>Close</button></div>
    <div className="ov-review-dialog-content">
      <div className="ov-review-heading"><span>{sources[review.source_type]} review</span><time dateTime={new Date(review.timestamp_source * 1000).toISOString()}>{humanDate(review.timestamp_source, false)}</time></div>
      <div className="ov-review-badges"><span className={`ov-sentiment-label ov-tone-${review.sentiment}`}>{sentiments[review.sentiment]}</span>
        {review.stars != null && <span>{review.stars}/5 rating</span>}
        {review.playtime_hours != null && <span>{number(Math.round(review.playtime_hours))} hours played</span>}
      </div>
      <p className="ov-review-full-text">{review.content_raw}</p>
      <div className="ov-review-actions">{source ? <a href={source} target="_blank" rel="noopener noreferrer">Source <Icon name="chevron" size={12} /></a> : <span>Source link unavailable</span>}
        {review.helpful_votes != null && <span>{number(review.helpful_votes)} found helpful</span>}</div>
    </div>
  </dialog>
}

function ReviewPagination({ data, onPage, disabled = false }: { data: OverviewData; onPage: (page: number) => void; disabled?: boolean }) {
  const currentPage = Math.floor(data.offset / data.limit) + 1
  const totalPages = Math.ceil(data.matched_reviews / data.limit)
  const [page, setPage] = useState(String(currentPage))
  const [error, setError] = useState('')
  const jump = (event: FormEvent) => {
    event.preventDefault()
    if (disabled) return
    const destination = Number(page)
    if (!page.trim() || !Number.isInteger(destination) || destination < 1 || destination > totalPages) {
      setError(`Enter a page from 1 to ${number(totalPages)}.`)
      return
    }
    setError('')
    if (destination !== currentPage) onPage(destination)
  }
  return <div className="ov-pagination">
    <span>{number(data.offset + 1)}–{number(Math.min(data.offset + data.reviews.length, data.matched_reviews))} of {number(data.matched_reviews)}</span>
    <div className="ov-pagination-buttons">
      <button aria-label="Previous reviews" disabled={disabled || currentPage === 1} onClick={() => onPage(currentPage - 1)}>Previous</button>
      <button aria-label="Next reviews" disabled={disabled || currentPage === totalPages} onClick={() => onPage(currentPage + 1)}>Next</button>
    </div>
    <form className="ov-page-jump" onSubmit={jump} noValidate>
      <label htmlFor="ov-review-page">Page</label>
      <input id="ov-review-page" type="number" inputMode="numeric" min="1" max={totalPages} step="1" required value={page} disabled={disabled}
        aria-label="Review page number" aria-invalid={error ? true : undefined} aria-describedby={error ? 'ov-page-error' : 'ov-page-total'}
        onChange={(event) => { setPage(event.target.value); setError('') }} />
      <span id="ov-page-total">of {number(totalPages)}</span><button type="submit" disabled={disabled}>Go</button>
      {error && <p id="ov-page-error" className="ov-page-error" role="alert">{error}</p>}
    </form>
  </div>
}

function OverviewDashboard({ data, dataset }: { data: OverviewData; dataset?: Dataset }) {
  const [filters, setFilters] = useState(DEFAULT_FILTERS)
  const [search, setSearch] = useState('')
  const [lastPage, setLastPage] = useState(data)
  const reviewViewport = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (reviewViewport.current) reviewViewport.current.scrollTop = 0
  }, [filters])
  const load = useCallback((signal: AbortSignal) => filters === DEFAULT_FILTERS ? Promise.resolve(data) : getOverview(filters, signal), [data, filters])
  const reviews = useResource(load)
  const update = (next: Partial<OverviewFilters>) => setFilters((current) => ({ ...current, ...next, offset: 0 }))
  const filtered = !!(filters.q || filters.keyword || filters.sentiment !== 'all')
  const clear = () => { setFilters(current => ({ ...DEFAULT_FILTERS, limit: current.limit })); setSearch('') }
  const searchReviews = (event: FormEvent) => { event.preventDefault(); update({ q: search.trim() }) }
  const shown = reviews.data
  // Keep the page controls in place while the next five reviews load.
  if (shown && shown !== lastPage) setLastPage(shown)
  const pageData = shown ?? lastPage
  const filtersPanel = <section className="ov-panel ov-filters" aria-labelledby="ov-filters-title">
          <div className="ov-panel-heading ov-filter-heading">
            <div className="ov-filter-title"><h2 id="ov-filters-title">Filter reviews</h2>{filtered && <button className="btn-link" onClick={clear}>Clear all</button>}</div>
            <div className="ov-filter-field ov-sort"><label htmlFor="ov-review-sort">Sort by</label><select id="ov-review-sort" value={filters.sort} onChange={(event) => update({ sort: event.target.value as OverviewFilters['sort'] })}>
              <option value="newest">Newest first</option><option value="oldest">Oldest first</option>{data.capabilities.helpful_votes && <option value="helpful">Most helpful</option>}
            </select></div>
          </div>
          <div className="ov-filter-grid">
            <div className="ov-filter-row">
            <fieldset className="ov-filter-group"><legend>Sentiment</legend><div className="ov-filter-options">
              <button aria-pressed={filters.sentiment === 'all'} onClick={() => update({ sentiment: 'all' })}>All</button>
              {(['positive', ...(data.product.source_type === 'steam' ? [] : ['neutral']), 'negative', ...(data.sentiment.unrated ? ['unrated'] : [])] as ReviewSentiment[]).map((sentiment) =>
                <button key={sentiment} aria-pressed={filters.sentiment === sentiment} onClick={() => update({ sentiment })}>{sentiments[sentiment]}</button>)}
            </div></fieldset>
            <form className="ov-search" onSubmit={searchReviews}><label htmlFor="ov-review-search">Search reviews</label><div className="ov-search-controls"><input id="ov-review-search" type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search review text…" maxLength={200} /><button type="submit">Search</button></div></form>
            </div>
            <fieldset className="ov-filter-group"><legend>Keywords</legend>
              {data.keywords.length ? <div className="ov-filter-options ov-keyword-chips">
                <button aria-pressed={!filters.keyword} onClick={() => update({ keyword: '' })}>All keywords</button>
                {data.keywords.map(({ keyword, count }) => <button key={keyword} className="ov-keyword-chip"
                  aria-label={`${keyword}, ${number(count)} reviews`} aria-pressed={filters.keyword === keyword}
                  onClick={() => update({ keyword: filters.keyword === keyword ? '' : keyword })}>
                  {keyword}<span className="ov-chip-count" aria-hidden="true">{number(count)}</span>
                </button>)}
              </div> : <p className="ov-muted">No keywords available.</p>}
            </fieldset>
          </div>
        </section>
  // Scrolling over the reviews reads them; it never carries on into Highlights (tab-scroll.ts).
  const reviewsPanel = <section className="ov-panel ov-reviews" aria-labelledby="ov-reviews-title" aria-busy={reviews.loading} data-tab-scroll="stay">
          <div className="ov-panel-heading ov-reviews-heading">
            <h2 id="ov-reviews-title">Reviews</h2>
            <div className="ov-review-tools"><span role="status" className="ov-muted">{shown ? `${number(shown.matched_reviews)} ${filtered ? 'matching' : 'total'}` : 'Loading…'}</span>
            </div>
          </div>
          {(filters.q || filters.keyword) && <p className="ov-active-filter">{filters.keyword && <>Keyword: <strong>{filters.keyword}</strong>{filters.q ? ' · ' : ''}</>}{filters.q && <>Search: <strong>“{filters.q}”</strong></>}</p>}
          <div className="ov-review-viewport" ref={reviewViewport} role="region" aria-label="Review list" tabIndex={0}>
          <LoadState {...reviews} />
          {shown && (shown.reviews.length ? <div className="ov-review-list">{shown.reviews.map((review) => <ReviewEntry key={review.record_id} review={review} />)}</div> :
            <div className="ov-empty"><p>{data.total_reviews ? 'No reviews match these filters.' : 'No reviews are available in this dataset.'}</p>{filtered && <button className="btn-link" onClick={clear}>Clear filters</button>}</div>)}
          </div>
          <div className="ov-review-footer">
            {pageData.matched_reviews > 1 && <ReviewPagination key={`${pageData.offset}-${pageData.limit}-${pageData.matched_reviews}`} data={pageData} disabled={reviews.loading}
              onPage={(page) => setFilters({ ...filters, offset: (page - 1) * pageData.limit })} />}
          </div>
        </section>
  const product = <ProductSummary data={data} dataset={dataset} />
  const keywords = <Keywords data={data} active={filters.keyword} onSelect={(keyword) => update({ keyword })} />
  const activity = <ReviewActivity data={data} />
  const sentiment = <ReviewSentimentChart data={data} />
  return <>
    {data.coverage_note && <p className="notice">{data.coverage_note}</p>}
    <div className="overview-grid">
      <div className="ov-column ov-left">{product}{sentiment}<div className="ov-insights">{keywords}{activity}</div></div>
      <div className="ov-column ov-right">{filtersPanel}{reviewsPanel}</div>
    </div>
  </>
}
