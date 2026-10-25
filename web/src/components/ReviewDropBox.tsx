import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import { getRecord } from '../api/client'
import type { RansomFragment, ReviewSentiment, VerificationResult } from '../api/types'
import { fragmentStyle, humanDate } from '../presentation'
import { layoutReviews, rotatedReviewSize } from '../visuals/review-layout'
import type { ReviewPage, ReviewSize } from '../visuals/review-layout'
import { useEvidenceLabels } from './EvidenceLabels'
import { MovableReview } from './MovableReview'
import type { ReviewOffset } from './MovableReview'

interface ReviewEntry {
  key: string
  recordId: string
  quote: string
  fragment?: RansomFragment
  reason?: string
}

interface ReviewPiece extends ReviewSize {
  entry: ReviewEntry
  quote: string
  part: number
  compact: boolean
  fallback: boolean
}

interface MeasuredReviews {
  pieces: ReviewPiece[]
  pages: ReviewPage[]
  width: number
  height: number
}

function sourceName(uri: string) {
  try { return new URL(uri).hostname } catch { return 'Source unavailable' }
}

// Each review's paper says how it rated: blue for a good review, red for a bad one, grey for
// neutral or unrated (and while the record is still loading).
const PAPER: Record<ReviewSentiment, string> = { positive: '#d6e2ff', negative: '#f7d2cd', neutral: '#e1dfdb', unrated: '#e1dfdb' }

function paperStyle(entry: ReviewEntry, sentiment: ReviewSentiment = 'unrated'): CSSProperties {
  const style = fragmentStyle(entry.quote)
  return entry.reason ? { ...style, backgroundColor: undefined, color: undefined } : { ...style, backgroundColor: PAPER[sentiment] }
}

function ReviewText({ entry, quote, part = 0, compact = false, fallback = false, labels, sourceHref }: { entry: ReviewEntry; quote: string; part?: number; compact?: boolean; fallback?: boolean; labels: Record<string, string>; sourceHref?: string }) {
  const linkLabel = `Open review: ${entry.quote} · Topic: ${labels[entry.fragment?.theme_id ?? ''] ?? entry.fragment?.theme_id ?? ''}`
  return <>
    <span className={`review-drop-continuation${compact ? ' sr-only' : ''}`} hidden={!part}>{entry.reason ? 'Excluded fragment continued' : 'Review continued'}</span>
    <span className="review-drop-action" hidden={!fallback}>{entry.reason ? `Excluded · ${entry.reason}` : fallback && sourceHref ? <a href={sourceHref} draggable={false} aria-label={linkLabel}>Open complete review</a> : 'Open complete review'}</span>
    <span className={`review-drop-quote${fallback ? ' sr-only' : ''}`}>{quote}</span>
    {entry.fragment && <>
      <span className="review-drop-meta" hidden={fallback}>
        {!compact && <span aria-hidden="true">{humanDate(entry.fragment.date)} · </span>}
        {sourceHref && !fallback ? <a className="review-drop-source" href={sourceHref} draggable={false} aria-label={linkLabel}>{compact ? 'Open review' : sourceName(entry.fragment.source_uri)}</a> : <span className="review-drop-source">{sourceName(entry.fragment.source_uri)}</span>}
      </span>
      <span className="sr-only"> · {humanDate(entry.fragment.date)} · Topic: {labels[entry.fragment.theme_id] ?? entry.fragment.theme_id} · {sourceName(entry.fragment.source_uri)}</span>
    </>}
    {entry.reason && <span className={`review-drop-reason${fallback ? ' sr-only' : ''}`}>Excluded from the note · {entry.reason}</span>}
  </>
}

export function ReviewDropBox({ fragments, failures, play, active }: {
  fragments: RansomFragment[]
  failures: VerificationResult['failures']
  play: boolean
  active: boolean
}) {
  const labels = useEvidenceLabels()
  const entries = useMemo<ReviewEntry[]>(() => [
    ...fragments.map((fragment, index) => ({ key: `review:${index}:${fragment.record_id}`, recordId: fragment.record_id, quote: fragment.quote, fragment })),
    ...failures.map((failure, index) => ({ key: `excluded:${index}:${failure.record_id}`, recordId: failure.record_id, quote: failure.quote, reason: failure.reason })),
  ], [fragments, failures])
  const fieldRef = useRef<HTMLOListElement>(null)
  const measureRef = useRef<HTMLDivElement>(null)
  const animationsRef = useRef<Animation[]>([])
  const arrivedRef = useRef(new Set<string>())
  const measuredContentRef = useRef('')
  const [measured, setMeasured] = useState<MeasuredReviews>({ pieces: [], pages: [], width: 0, height: 0 })
  const [page, setPage] = useState(0)
  const [sentiments, setSentiments] = useState<Record<string, ReviewSentiment>>({})
  const contentKey = entries.map((entry) => `${entry.key}:${entry.quote}:${entry.reason ?? ''}`).join('|')
  const instructionsId = useId()
  const [arrangement, setArrangement] = useState<{ content: string; offsets: Record<string, ReviewOffset>; order: string[] }>({ content: '', offsets: {}, order: [] })
  const offsets = arrangement.content === contentKey ? arrangement.offsets : {}
  const order = arrangement.content === contentKey ? arrangement.order : []
  const selectNote = (key: string) => setArrangement((previous) => {
    const current = previous.content === contentKey ? previous : { content: contentKey, offsets: {}, order: [] }
    return current.order.at(-1) === key ? current : { ...current, order: [...current.order.filter((item) => item !== key), key] }
  })
  const moveNote = (key: string, offset: ReviewOffset) => setArrangement((previous) => {
    const current = previous.content === contentKey ? previous : { content: contentKey, offsets: {}, order: [] }
    return { ...current, offsets: { ...current.offsets, [key]: offset } }
  })

  // Colour only: a record that fails to load keeps the grey paper.
  useEffect(() => {
    const controller = new AbortController()
    for (const id of new Set(fragments.map((fragment) => fragment.record_id))) {
      getRecord(id, controller.signal).then((record) => {
        if (!controller.signal.aborted && record.sentiment) setSentiments((current) => ({ ...current, [id]: record.sentiment! }))
      }).catch(() => {})
    }
    return () => controller.abort()
  }, [fragments])

  useLayoutEffect(() => {
    const field = fieldRef.current
    const measureRoot = measureRef.current
    if (!field || !measureRoot) return
    let disposed = false
    let frame = 0
    const measure = () => {
      if (disposed) return
      const width = field.clientWidth
      const currentHeight = field.clientHeight
      if (width < 80 || currentHeight < 80) return
      const templates = [...measureRoot.children] as HTMLElement[]
      const inset = 12
      const maximumWidth = width - inset * 2
      const pager = field.parentElement?.querySelector<HTMLElement>('.review-drop-pagination')
      const pagerHeight = pager?.getBoundingClientRect().height ?? 40
      const pagerSpace = pagerHeight + (Number.parseFloat(getComputedStyle(field.parentElement!).rowGap) || 0)
      const fullHeight = currentHeight + (pager ? pagerSpace : 0)
      let best: MeasuredReviews | undefined
      // Solve once with the pager's space restored. Only reserve it if the
      // complete set really needs pages, so a previous batch cannot lock the
      // wider/shorter layout into unnecessary pagination after a resize.
      for (const height of [fullHeight, fullHeight - pagerSpace]) {
        const maximumHeight = height - inset * 2
        best = undefined
        let bestScore = Infinity
        for (const scale of maximumWidth < 600 ? [1] : [1, .85, 1.15, 1.35, .7, .6]) {
          const pieces: ReviewPiece[] = []
          entries.forEach((entry, index) => {
            const template = templates[index]
            if (!template) return
            const style = fragmentStyle(entry.quote) as CSSProperties & { '--tile-tilt': string }
            const angle = Number.parseFloat(style['--tile-tilt']) || 0
            let compact = false
            let fallback = false
            const desiredWidth = maximumWidth < 600 ? maximumWidth : Math.min(520, Math.max(240, (160 + entry.quote.length * 2.3) * scale))
            const radians = Math.abs(angle) * Math.PI / 180
            // A temporary unsplit quote may be thousands of pixels tall. Reserve
            // corners using the final page height, never that temporary height.
            const tileWidth = Math.max(1, Math.min(desiredWidth, (maximumWidth - Math.sin(radians) * maximumHeight) / Math.cos(radians)))
            const quoteNode = template.querySelector<HTMLElement>('.review-drop-quote')!
            const continuation = template.querySelector<HTMLElement>('.review-drop-continuation')!
            const meta = template.querySelector<HTMLElement>('.review-drop-meta')
            const reason = template.querySelector<HTMLElement>('.review-drop-reason')
            const action = template.querySelector<HTMLElement>('.review-drop-action')!
            const measureText = (quote: string, part: number): ReviewSize => {
              quoteNode.textContent = quote
              quoteNode.classList.toggle('sr-only', fallback)
              continuation.hidden = part === 0
              continuation.classList.toggle('sr-only', compact)
              action.hidden = !fallback
              if (meta) meta.hidden = fallback
              reason?.classList.toggle('sr-only', fallback)
              template.style.fontSize = fallback ? '.875rem' : ''
              template.style.padding = fallback ? '6px 10px' : ''
              template.style.lineHeight = fallback ? '1.2' : ''
              template.style.width = `${tileWidth}px`
              return { width: tileWidth, height: template.getBoundingClientRect().height, angle: fallback ? 0 : angle }
            }
            // Keep useful text capacity on short screens. Compact notes keep
            // their source action while shortening the supporting labels.
            if (rotatedReviewSize(measureText(entry.quote.slice(0, 48), 1)).height > maximumHeight) compact = true
            const firstWord = entry.quote.match(/^\s*\S+\s*/)?.[0] ?? entry.quote.slice(0, 1)
            if (rotatedReviewSize(measureText(firstWord, 1)).height > maximumHeight) {
              // There is no useful quote line here. Offer one source action
              // per review, retaining its full exact text for assistive tech.
              compact = true
              fallback = true
            }
            let remaining = entry.quote
            let part = 0
            do {
              let quote = remaining
              let size = measureText(quote, part)
              if (!fallback && rotatedReviewSize(size).height > maximumHeight && quote.length > 1) {
                let low = 1
                let high = quote.length
                while (low < high) {
                  const middle = Math.ceil((low + high) / 2)
                  if (rotatedReviewSize(measureText(remaining.slice(0, middle), part)).height <= maximumHeight) low = middle
                  else high = middle - 1
                }
                // Contiguous slices retain every original character, including
                // whitespace; prefer a word boundary when one fits this page.
                const prefix = remaining.slice(0, low)
                const boundary = [...prefix.matchAll(/\s+/g)].at(-1)
                let end = boundary && boundary.index > 0 ? boundary.index + boundary[0].length : low
                const tailWords = remaining.slice(end).trim().split(/\s+/).filter(Boolean).length
                const earlierBoundary = [...remaining.slice(0, end).matchAll(/\s+/g)].at(-3)
                if (tailWords > 0 && tailWords <= 2 && earlierBoundary && earlierBoundary.index > 0) {
                  const balancedEnd = earlierBoundary.index + earlierBoundary[0].length
                  if (rotatedReviewSize(measureText(remaining.slice(balancedEnd), part + 1)).height <= maximumHeight) end = balancedEnd
                }
                quote = remaining.slice(0, end)
                size = measureText(quote, part)
              }
              pieces.push({ entry, quote, part, compact, fallback, ...size })
              remaining = remaining.slice(quote.length)
              part++
            } while (remaining.length)
          })
          const pages = layoutReviews(pieces, width, height, width >= 900 ? 32 : 16)
          const score = pages.length * 1_000_000 + pages.reduce((total, item) => total + item.usedHeight, 0)
          if (pages.length && score < bestScore) { best = { pieces, pages, width, height }; bestScore = score }
        }
        if (best?.pages.length === 1) break
      }
      const next = best ?? { pieces: [], pages: [], width, height: currentHeight }
      setMeasured((previous) => JSON.stringify(previous) === JSON.stringify(next) ? previous : next)
      const changedContent = measuredContentRef.current !== contentKey
      measuredContentRef.current = contentKey
      setPage((current) => changedContent ? 0 : Math.min(current, Math.max(0, (best?.pages.length ?? 1) - 1)))
    }
    const schedule = () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(measure) }
    const observer = typeof ResizeObserver === 'undefined' ? undefined : new ResizeObserver(schedule)
    observer?.observe(field)
    window.addEventListener('resize', schedule)
    void document.fonts?.ready.then(schedule)
    schedule()
    return () => { disposed = true; cancelAnimationFrame(frame); observer?.disconnect(); window.removeEventListener('resize', schedule) }
  }, [entries, labels, contentKey])

  const currentPage = measured.pages[page]
  useEffect(() => {
    const finish = () => {
      for (const animation of animationsRef.current) animation.finish()
      animationsRef.current = []
    }
    const media = typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : undefined
    const settleWhenHidden = () => { if (document.hidden || media?.matches) finish() }
    document.addEventListener('visibilitychange', settleWhenHidden)
    media?.addEventListener('change', settleWhenHidden)
    const arrival = `${contentKey}:page:${page}`
    if (active && play && !document.hidden && !media?.matches && currentPage && !arrivedRef.current.has(arrival)) {
      arrivedRef.current.add(arrival)
      const tiles = fieldRef.current?.querySelectorAll<HTMLElement>('.review-drop-tile') ?? []
      tiles.forEach((tile, index) => {
        if (tile.parentElement?.dataset.fallback === 'true') return
        if (typeof tile.animate !== 'function') return
        const tilt = tile.style.getPropertyValue('--tile-tilt') || '0deg'
        const distance = (fieldRef.current?.clientHeight ?? 600) + tile.offsetHeight + 32
        const animation = tile.animate([
          { transform: `translateY(-${distance}px) rotate(${tilt})`, opacity: .5 },
          { transform: `translateY(0) rotate(${tilt})`, opacity: 1 },
        ], { duration: 600, delay: Math.min(index * 110, 1400), easing: 'cubic-bezier(.16,1,.3,1)', fill: 'backwards' })
        animationsRef.current.push(animation)
      })
    } else if (!active || !play) finish()
    return () => { finish(); document.removeEventListener('visibilitychange', settleWhenHidden); media?.removeEventListener('change', settleWhenHidden) }
  }, [active, play, currentPage, contentKey, page])

  return <div className="review-drop-box" data-ready={!!currentPage} data-pages={measured.pages.length} style={{ display: 'grid', gridTemplateRows: 'minmax(0, 1fr) auto', minHeight: 0, position: 'relative' }}>
    <span className="sr-only" id={instructionsId}>Drag to move. Use arrow keys to move a focused note, or Shift and arrow keys for larger steps. Selecting a note brings it to the front. Use its review link to open the source.</span>
    <ol className="review-drop-field" ref={fieldRef} start={(currentPage?.items[0]?.index ?? 0) + 1} aria-label="Review fragments in assembled order" style={{ position: 'relative', minHeight: 0, margin: 0, padding: 0, listStyle: 'none', overflow: 'hidden' }}>
      {currentPage?.items.map((placement) => {
        const piece = measured.pieces[placement.index]
        const { entry } = piece
        const key = `${entry.key}:${piece.part}:${piece.quote}`
        const rank = order.indexOf(key)
        const tileStyle = { ...paperStyle(entry, sentiments[entry.recordId]), ...(piece.fallback ? { '--tile-tilt': '0deg', fontSize: '.875rem', padding: '6px 10px', lineHeight: 1.2 } : {}), position: 'absolute', width: placement.width, left: (placement.boundsWidth - placement.width) / 2, top: (placement.boundsHeight - placement.height) / 2 } as CSSProperties
        return <MovableReview key={key} placement={placement} offset={offsets[key] ?? { x: 0, y: 0 }}
          fieldWidth={measured.width} fieldHeight={measured.height}
          zIndex={rank < 0 ? placement.index + 1 : measured.pieces.length + rank + 1} selected={order.at(-1) === key} active={active}
          excluded={!!entry.reason} compact={piece.compact} fallback={piece.fallback} tileStyle={tileStyle} instructionsId={instructionsId}
          onSelect={() => selectNote(key)} onMove={(offset) => moveNote(key, offset)}>
          <ReviewText entry={entry} quote={piece.quote} part={piece.part} compact={piece.compact} fallback={piece.fallback} labels={labels} sourceHref={entry.reason ? undefined : `#/records/${encodeURIComponent(entry.recordId)}`} />
        </MovableReview>
      })}
    </ol>
    {measured.pages.length > 1 && <nav className="review-drop-pagination" aria-label="Review pages">
      <button type="button" onClick={() => setPage((current) => current - 1)} disabled={page === 0}>Previous</button>
      <span role="status" aria-live="polite">Page {page + 1} of {measured.pages.length}</span>
      <button type="button" onClick={() => setPage((current) => current + 1)} disabled={page >= measured.pages.length - 1}>Next</button>
    </nav>}
    <div className="review-drop-measure" ref={measureRef} aria-hidden="true" inert style={{ position: 'absolute', left: 0, top: 0, visibility: 'hidden', pointerEvents: 'none', width: 0, height: 0, overflow: 'hidden' }}>
      {entries.map((entry) => <div key={entry.key} className={`review-drop-tile${entry.reason ? ' review-drop-excluded' : ''}`} style={{ ...paperStyle(entry), position: 'relative', display: 'block', transform: 'none', height: 'auto', maxHeight: 'none' }}><ReviewText entry={entry} quote={entry.quote} labels={labels} /></div>)}
    </div>
  </div>
}
