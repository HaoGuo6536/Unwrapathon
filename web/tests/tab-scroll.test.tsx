import { readFileSync } from 'node:fs'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import type { RunArtifact } from '../src/api/types'
import { TopicList } from '../src/components/TopicList'
import { UnwrappedDeck } from '../src/components/UnwrappedDeck'
import { continueTab, GESTURE_GAP_MS, usePageEdges } from '../src/tab-scroll'
import { deck } from './presentation-fixture'

const run = JSON.parse(readFileSync('../tests/fixtures/run_fixture.json', 'utf8')) as RunArtifact
beforeEach(async () => {
  // A tab switch swallows the rest of its gesture; let each test start a fresh one.
  await new Promise((resolve) => setTimeout(resolve, GESTURE_GAP_MS + 30))
  window.location.hash = '#/start'
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 404 })))
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })
const stop = () => screen.getAllByRole('button', { name: /^Card \d:|^Ask the reviews$/ }).findIndex((node) => node.getAttribute('aria-current') === 'step')

it('scrolling down past the deck’s last page carries on into Topics, and up past its first into Overview', async () => {
  render(<UnwrappedDeck data={deck()} meta={null} />)
  const region = screen.getByRole('region', { name: 'Unwrapped story deck' })
  fireEvent.wheel(region, { deltaY: -120 })
  expect(window.location.hash).toBe('#/overview')
  await new Promise((resolve) => setTimeout(resolve, GESTURE_GAP_MS + 30))
  fireEvent.keyDown(region, { key: 'End' })
  fireEvent.wheel(region, { deltaY: 120 })
  expect(window.location.hash).toBe('#/topics')
  // The rest of that gesture is swallowed rather than moving anything else.
  const later = new WheelEvent('wheel', { deltaY: 120, bubbles: true, cancelable: true })
  region.dispatchEvent(later)
  expect(later.defaultPrevented).toBe(true)
})

it('arriving at the deck by scrolling up opens it on its last page', async () => {
  render(<UnwrappedDeck data={deck()} meta={null} />)
  expect(stop()).toBe(0)
  continueTab('/topics', -1)
  expect(window.location.hash).toBe('#/unwrapped')
  await waitFor(() => expect(stop()).toBe(2))
})

it('scrolling up from the first topic carries on into Unwrapped', () => {
  const { container } = render(<TopicList topics={structuredClone(run.topics!)} themes={run.themes} meta={run.meta} />)
  fireEvent.wheel(container.querySelector('.topics-deck')!, { deltaY: -120 })
  expect(window.location.hash).toBe('#/unwrapped')
})

function Page({ path }: { path: string }) {
  usePageEdges(path)
  return <div><p>page</p><dialog open><p>popup</p></dialog>
    <header className="site-header"><p>dataset list</p></header>
    <section data-tab-scroll="stay"><p>reviews</p></section>
    <div className="scroll-box" style={{ overflowY: 'auto' }}><p>long list</p></div></div>
}
it('an ordinary page hands off at its edges, but not from a dialog, the header, the reviews or a scroll box', () => {
  render(<Page path="/overview" />)
  // A box that scrolls on its own keeps the wheel even at its end.
  const box = document.querySelector('.scroll-box')!
  Object.defineProperty(box, 'scrollHeight', { value: 400, configurable: true })
  Object.defineProperty(box, 'clientHeight', { value: 100, configurable: true })
  box.scrollTop = 300
  // jsdom lays nothing out, so the page sits at both its top and its bottom.
  for (const text of ['popup', 'dataset list', 'reviews', 'long list']) {
    fireEvent.wheel(screen.getByText(text), { deltaY: 120 })
    expect(window.location.hash).toBe('#/start')
  }
  fireEvent.wheel(screen.getByText('page'), { deltaY: -120 })
  expect(window.location.hash).toBe('#/start') // nothing before Overview
  fireEvent.wheel(screen.getByText('page'), { deltaY: 120 })
  expect(window.location.hash).toBe('#/unwrapped')
})
