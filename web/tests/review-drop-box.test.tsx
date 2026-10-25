import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { getRecord } from '../src/api/client'
import type { RansomFragment } from '../src/api/types'
import { ReviewDropBox } from '../src/components/ReviewDropBox'

vi.mock('../src/api/client', async (importOriginal) => ({
  ...await importOriginal<typeof import('../src/api/client')>(), getRecord: vi.fn(),
}))

const fragment = (quote: string, record_id = 'review/one'): RansomFragment => ({
  record_id, quote, theme_id: 'easy setup', date: '2026-10-20', source_uri: 'https://example.com/reviews/one',
})
const originalAnimate = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'animate')
let fieldHeight = 280

beforeEach(() => {
  fieldHeight = 280
  vi.mocked(getRecord).mockReset().mockImplementation(async (record_id) => ({
    record_id, source_type: 'steam', source_uri: 'https://example.com/reviews/one', content_raw: 'A review.', timestamp_source: 0, sentiment: 'positive',
  }))
  vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => window.setTimeout(() => callback(0), 0))
  vi.stubGlobal('cancelAnimationFrame', (id: number) => clearTimeout(id))
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(function (this: HTMLElement) {
    return this.classList.contains('review-drop-field') ? 330 : Number.parseFloat(this.style.width) || 0
  })
  vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
    return this.classList.contains('review-drop-field') ? fieldHeight - (this.parentElement?.querySelector('.review-drop-pagination') ? 40 : 0) : 0
  })
  // The browser supplies these measurements in production. This fixture models
  // wrapping, provenance and continuation labels rather than skipping layout.
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    const width = Number.parseFloat(this.style.width) || 330
    if (this.classList.contains('review-drop-pagination')) return new DOMRect(0, 0, width, 40)
    const quote = this.querySelector('.review-drop-quote')?.textContent ?? ''
    const charactersPerLine = Math.max(1, Math.floor((width - 24) / 9))
    const continuation = this.querySelector<HTMLElement>('.review-drop-continuation')
    const continued = continuation?.hidden === false && !continuation?.classList.contains('sr-only')
    const visibleMeta = this.querySelector<HTMLElement>('.review-drop-meta')?.style.display !== 'none'
    const fallback = this.querySelector('.review-drop-quote')?.classList.contains('sr-only')
    const height = fallback ? 29 : 24 + Math.max(1, Math.ceil(quote.length / charactersPerLine)) * 22 + (visibleMeta ? 18 : 0) + (continued ? 16 : 0)
    return new DOMRect(0, 0, width, height)
  })
})

afterEach(() => {
  cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals()
  if (originalAnimate) Object.defineProperty(HTMLElement.prototype, 'animate', originalAnimate)
  else Reflect.deleteProperty(HTMLElement.prototype, 'animate')
})

it('makes a 500-word review completely available through ordered continuation pages', async () => {
  const quote = 'The controls are clunky. ' + Array.from({ length: 500 }, (_, index) => `word${index}`).join('  ')
  const { container } = render(<ReviewDropBox fragments={[fragment(quote)]} failures={[]} play={false} active />)
  await screen.findByRole('button', { name: 'Next' })
  let reconstructed = ''
  let pageCount = 0
  do {
    const tiles = container.querySelectorAll('.review-drop-field .review-drop-quote')
    expect(tiles.length).toBeGreaterThan(0)
    for (const tile of tiles) expect((tile.textContent ?? '').trim().split(/\s+/).length).toBeGreaterThan(2)
    reconstructed += [...tiles].map((tile) => tile.textContent).join('')
    for (const tile of container.querySelectorAll<HTMLElement>('.review-drop-field .review-drop-tile')) {
      expect(Number.parseFloat(tile.style.width)).toBeGreaterThan(240)
      expect(tile.style.backgroundColor).toBe('rgb(247, 210, 205)')
    }
    pageCount++
    const next = screen.getByRole<HTMLButtonElement>('button', { name: 'Next' })
    if (next.disabled) break
    fireEvent.click(next)
  } while (pageCount < 100)
  expect(pageCount).toBeGreaterThan(1)
  expect(reconstructed).toBe(quote)
  expect(container.querySelector('.review-drop-field .review-drop-continuation')?.textContent).toBe('Review continued')
  expect(container.querySelector('.review-drop-field a')?.getAttribute('href')).toBe('https://example.com/reviews/one')
  expect(container.querySelector('.review-drop-field .review-drop-meta')?.textContent).toContain('Oct 20, 2026 · example.com')
})

it('keeps excluded candidates separate and names their reason', async () => {
  const { container } = render(<ReviewDropBox fragments={[fragment('The setup is easy.')]} failures={[{ record_id: 'excluded', quote: 'This candidate failed.', reason: 'NOT_WORD_ALIGNED' }]} play={false} active />)
  await waitFor(() => expect(container.querySelectorAll('.review-drop-field .review-drop-item')).toHaveLength(2))
  const excluded = container.querySelector('.review-drop-field .review-drop-excluded')!
  expect(excluded.textContent).toContain('This candidate failed.')
  expect(excluded.textContent).toContain('Excluded from the note · NOT_WORD_ALIGNED')
  expect(excluded.tagName).toBe('DIV')
  expect(container.querySelectorAll('.review-drop-field a')).toHaveLength(1)
  expect(container.querySelector('.review-drop-field a')?.getAttribute('aria-label')).toContain('Topic: easy setup')
  expect(container.querySelector('.review-drop-measure')?.hasAttribute('inert')).toBe(true)
  expect(container.querySelectorAll('.review-drop-measure a')).toHaveLength(0)
})

it('keeps an unchanged measurement stable after resize', async () => {
  const { container } = render(<ReviewDropBox fragments={[fragment('The setup is easy.')]} failures={[]} play={false} active />)
  await waitFor(() => expect(container.querySelector('.review-drop-field a')).toBeTruthy())
  const settled = container.querySelector('.review-drop-field a')
  act(() => window.dispatchEvent(new Event('resize')))
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 10)) })
  expect(container.querySelector('.review-drop-field a')).toBe(settled)
})

it('restores pager space before deciding whether a resized field still needs pages', async () => {
  fieldHeight = 230
  const fragments = ['The setup is easy.', 'The results are clear.', 'The app works well.'].map((quote, index) => fragment(quote, `review-${index}`))
  const { container } = render(<ReviewDropBox fragments={fragments} failures={[]} play={false} active />)
  await screen.findByRole('button', { name: 'Next' })
  fieldHeight = 290
  act(() => window.dispatchEvent(new Event('resize')))
  await waitFor(() => expect(screen.queryByRole('navigation', { name: 'Review pages' })).toBeNull())
  expect(container.querySelectorAll('.review-drop-field a')).toHaveLength(3)
})

it('uses useful compact quote pieces in a 109px field instead of character pages', async () => {
  fieldHeight = 149 // 109px remains after the 40px pager.
  const quote = Array.from({ length: 120 }, (_, index) => `word${index}`).join(' ')
  const { container } = render(<ReviewDropBox fragments={[fragment(quote)]} failures={[]} play={false} active />)
  await screen.findByRole('button', { name: 'Next' })
  expect(Number(container.querySelector('.review-drop-box')?.getAttribute('data-pages'))).toBeLessThan(40)
  let reconstructed = ''
  for (let count = 0; count < 40; count++) {
    const quoteNode = container.querySelector('.review-drop-field .review-drop-quote')!
    expect(quoteNode.textContent!.trim().split(/\s+/).length).toBeGreaterThan(2)
    expect(container.querySelector('.review-drop-field [data-compact="true"]')).toBeTruthy()
    reconstructed += quoteNode.textContent
    const next = screen.getByRole<HTMLButtonElement>('button', { name: 'Next' })
    if (next.disabled) break
    fireEvent.click(next)
  }
  expect(reconstructed).toBe(quote)
  expect(container.querySelector('.review-drop-field .sr-only')?.textContent).toContain('Review continued')
})

it('offers one bounded source action when a useful word cannot fit', async () => {
  fieldHeight = 149
  const quote = `${'unbreakable'.repeat(40)} and the remaining exact review text.`
  const { container } = render(<ReviewDropBox fragments={[fragment(quote)]} failures={[]} play active />)
  await waitFor(() => expect(container.querySelector('.review-drop-field [data-fallback="true"]')).toBeTruthy())
  expect(container.querySelectorAll('.review-drop-field .review-drop-item')).toHaveLength(1)
  expect(container.querySelector('.review-drop-field .review-drop-action')?.textContent).toBe('Open complete review')
  expect(container.querySelector('.review-drop-field .review-drop-quote')?.textContent).toBe(quote)
  expect(container.querySelector('.review-drop-field a')?.getAttribute('href')).toBe('https://example.com/reviews/one')
  expect(screen.queryByRole('navigation', { name: 'Review pages' })).toBeNull()
})

it('plays one arrival and settles it when the slide becomes inactive', async () => {
  const finish = vi.fn()
  const animate = vi.fn(() => ({ finish }))
  Object.defineProperty(HTMLElement.prototype, 'animate', { configurable: true, value: animate })
  vi.spyOn(document, 'hidden', 'get').mockReturnValue(false)
  vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener() {}, removeEventListener() {} }))
  const fragments = [fragment('The setup is easy.')]
  const failures: [] = []
  const { rerender } = render(<ReviewDropBox fragments={fragments} failures={failures} play active />)
  await waitFor(() => expect(animate).toHaveBeenCalledTimes(1))
  act(() => window.dispatchEvent(new Event('resize')))
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 10)) })
  expect(finish).not.toHaveBeenCalled()
  rerender(<ReviewDropBox fragments={fragments} failures={failures} play active={false} />)
  expect(finish).toHaveBeenCalledTimes(1)
  rerender(<ReviewDropBox fragments={fragments} failures={failures} play active />)
  expect(animate).toHaveBeenCalledTimes(1)
})

it('raises the most recently clicked or focused note above earlier selections', async () => {
  const { container } = render(<ReviewDropBox fragments={[fragment('The setup is easy.'), fragment('The results are clear.', 'review/two')]} failures={[]} play={false} active />)
  await waitFor(() => expect(container.querySelectorAll('.review-drop-field .review-drop-item')).toHaveLength(2))
  const items = [...container.querySelectorAll<HTMLElement>('.review-drop-field .review-drop-item')]
  const tiles = items.map(item => item.querySelector<HTMLElement>('.review-drop-tile')!)
  fireEvent.click(tiles[0])
  expect(Number(items[0].style.zIndex)).toBeGreaterThan(Number(items[1].style.zIndex))
  expect(items[0].dataset.selected).toBe('true')
  fireEvent.focus(tiles[1])
  expect(Number(items[1].style.zIndex)).toBeGreaterThan(Number(items[0].style.zIndex))
  expect(items[0].dataset.selected).toBe('false')
  expect(items[1].dataset.selected).toBe('true')
  fireEvent.click(tiles[0])
  expect(Number(items[0].style.zIndex)).toBeGreaterThan(Number(items[1].style.zIndex))
})

it('preserves a moved note and its selected state when returning to its page', async () => {
  fieldHeight = 230
  const fragments = ['The setup is easy.', 'The results are clear.', 'The app works well.'].map((quote, index) => fragment(quote, `review-${index}`))
  const { container } = render(<ReviewDropBox fragments={fragments} failures={[]} play={false} active />)
  await screen.findByRole('button', { name: 'Next' })
  const item = container.querySelector<HTMLElement>('.review-drop-field .review-drop-item')!
  const tile = item.querySelector<HTMLElement>('.review-drop-tile')!
  const initial = item.style.transform
  fireEvent.keyDown(tile, { key: 'ArrowDown' })
  const moved = item.style.transform
  expect(moved).not.toBe(initial)
  fireEvent.click(screen.getByRole('button', { name: 'Next' }))
  fireEvent.click(screen.getByRole('button', { name: 'Previous' }))
  const restored = container.querySelector<HTMLElement>('.review-drop-field .review-drop-item')!
  expect(restored.style.transform).toBe(moved)
  expect(restored.dataset.selected).toBe('true')
})

it.each([
  ['The setup is fantastic.', 'rgb(214, 226, 255)'],
  ['The controls are clunky.', 'rgb(247, 210, 205)'],
] as const)('colors %s by its text and preserves its arrangement through rerenders', async (quote, color) => {
  const fragments = [fragment(quote), fragment('The results are clear.', 'review/two')]
  const { container, rerender } = render(<ReviewDropBox fragments={fragments} failures={[]} play={false} active />)
  await waitFor(() => expect(container.querySelectorAll('.review-drop-field .review-drop-item')).toHaveLength(2))
  const items = [...container.querySelectorAll<HTMLElement>('.review-drop-field .review-drop-item')]
  const tile = items[0].querySelector<HTMLElement>('.review-drop-tile')!
  const other = items[1].querySelector<HTMLElement>('.review-drop-tile')!
  const source = tile.querySelector('a')!
  const initial = items[0].style.transform
  expect(tile.style.backgroundColor).toBe(color)
  fireEvent.click(other)
  fireEvent.keyDown(tile, { key: 'ArrowDown' })
  const moved = items[0].style.transform
  const front = items[0].style.zIndex
  expect(moved).not.toBe(initial)
  expect(Number(front)).toBeGreaterThan(Number(items[1].style.zIndex))
  expect(items[0].dataset.selected).toBe('true')
  rerender(<ReviewDropBox fragments={[...fragments]} failures={[]} play active />)
  expect(tile.style.backgroundColor).toBe(color)
  expect(container.querySelector('.review-drop-field .review-drop-item')).toBe(items[0])
  expect(items[0].style.transform).toBe(moved)
  expect(items[0].style.zIndex).toBe(front)
  expect(items[0].dataset.selected).toBe('true')
  expect(tile.querySelector('a')).toBe(source)
  expect(source.getAttribute('href')).toBe('https://example.com/reviews/one')
  expect(source.getAttribute('aria-label')).toContain('Topic: easy setup')
  expect(fireEvent.click(source)).toBe(true)
  expect(getRecord).not.toHaveBeenCalled()
})

it('gives praise and a complaint from the same positively rated review different colors', async () => {
  const fragments = [fragment('The world is beautiful.'), fragment('I wish the controls were better.')]
  const { container } = render(<ReviewDropBox fragments={fragments} failures={[]} play={false} active />)
  await waitFor(() => expect(container.querySelectorAll('.review-drop-field .review-drop-tile')).toHaveLength(2))
  const tiles = [...container.querySelectorAll<HTMLElement>('.review-drop-field .review-drop-tile')]
  expect(tiles.map((tile) => tile.style.backgroundColor)).toEqual(['rgb(214, 226, 255)', 'rgb(247, 210, 205)'])
  expect(tiles.map((tile) => tile.querySelector('a')?.getAttribute('href'))).toEqual(['https://example.com/reviews/one', 'https://example.com/reviews/one'])
  expect(getRecord).not.toHaveBeenCalled()
})

it('keeps neutral text grey with a source action without fetching the review rating', async () => {
  const { container } = render(<ReviewDropBox fragments={[fragment('There are three save slots.')]} failures={[]} play={false} active />)
  await waitFor(() => expect(container.querySelector('.review-drop-field .review-drop-tile')).toBeTruthy())
  const tile = container.querySelector<HTMLElement>('.review-drop-field .review-drop-tile')!
  expect(getRecord).not.toHaveBeenCalled()
  expect(tile.style.backgroundColor).toBe('rgb(225, 223, 219)')
  expect(tile.querySelector('a')?.getAttribute('href')).toBe('https://example.com/reviews/one')
  expect(fireEvent.click(tile.querySelector('a')!)).toBe(true)
})
