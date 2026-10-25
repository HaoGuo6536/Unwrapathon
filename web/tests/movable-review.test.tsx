import { useState } from 'react'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { MovableReview } from '../src/components/MovableReview'

// jsdom's MouseEvent does not retain pointer identity or primary-touch state.
class TestPointerEvent extends MouseEvent {
  readonly pointerId: number
  readonly isPrimary: boolean
  constructor(type: string, init: PointerEventInit = {}) {
    super(type, init)
    this.pointerId = init.pointerId ?? 1
    this.isPrimary = init.isPrimary ?? true
  }
}

beforeEach(() => vi.stubGlobal('PointerEvent', TestPointerEvent))
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals() })

function setup(active = true) {
  const deckKey = vi.fn()
  const select = vi.fn()
  const capture = vi.fn()
  const release = vi.fn()
  function Harness() {
    const [offset, setOffset] = useState({ x: 0, y: 0 })
    return <div onKeyDown={deckKey}><ol>
      <MovableReview placement={{ index: 0, x: 50, y: 60, width: 100, height: 60, boundsWidth: 100, boundsHeight: 60, angle: 0 }}
        offset={offset} fieldWidth={400} fieldHeight={300} zIndex={1} selected={false} active={active}
        excluded={false} compact={false} fallback={false} tileStyle={{}} instructionsId="instructions"
        onSelect={select} onMove={setOffset}>
        <span>A review note</span><a href="#/records/one" draggable={false}>Open source</a>
      </MovableReview>
    </ol></div>
  }
  render(<Harness />)
  const tile = screen.getByRole('group', { name: 'Review note 1' })
  Object.assign(tile, { setPointerCapture: capture, hasPointerCapture: () => true, releasePointerCapture: release })
  const item = tile.closest('li')!
  const down = (init: PointerEventInit = {}) => fireEvent.pointerDown(tile, { pointerId: 1, button: 0, isPrimary: true, clientX: 100, clientY: 100, ...init })
  const move = (clientX: number, clientY: number, pointerId = 1) => fireEvent.pointerMove(tile, { pointerId, clientX, clientY })
  return { tile, item, down, move, capture, release, select, deckKey }
}

it('drags within the field and suppresses only the click immediately after release', () => {
  const { tile, item, down, move, capture, release } = setup()
  down()
  expect(capture).toHaveBeenCalledWith(1)
  move(1000, 1000)
  expect(item.style.transform).toBe('translate(288px, 228px)')
  expect(item.dataset.dragging).toBe('true')
  move(-1000, -1000)
  expect(item.style.transform).toBe('translate(12px, 12px)')
  fireEvent.pointerUp(tile, { pointerId: 1 })
  expect(release).toHaveBeenCalledWith(1)
  expect(item.dataset.dragging).toBe('false')
  const link = screen.getByRole('link', { name: 'Open source' })
  expect(fireEvent.click(link, { detail: 1 })).toBe(false)
  expect(fireEvent.click(link)).toBe(true)
})

it('keeps a source link usable without starting a drag', () => {
  const { item, capture, select } = setup()
  const link = screen.getByRole('link', { name: 'Open source' })
  fireEvent.pointerDown(link, { pointerId: 1, button: 0, isPrimary: true })
  fireEvent.pointerMove(link, { pointerId: 1, clientX: 200, clientY: 200 })
  expect(capture).not.toHaveBeenCalled()
  expect(select).toHaveBeenCalled()
  expect(item.style.transform).toBe('translate(50px, 60px)')
  expect(link.getAttribute('href')).toBe('#/records/one')
  expect(fireEvent.click(link)).toBe(true)
})

it('uses arrow keys for bounded movement without advancing the deck', () => {
  const { tile, item, deckKey } = setup()
  fireEvent.keyDown(tile, { key: 'ArrowRight' })
  fireEvent.keyDown(tile, { key: 'ArrowDown', shiftKey: true })
  expect(item.style.transform).toBe('translate(60px, 90px)')
  for (let i = 0; i < 10; i++) fireEvent.keyDown(tile, { key: 'ArrowLeft', shiftKey: true })
  expect(item.style.transform).toBe('translate(12px, 90px)')
  fireEvent.keyDown(tile, { key: 'Enter' })
  fireEvent.keyDown(tile, { key: ' ' })
  expect(deckKey).not.toHaveBeenCalled()
  fireEvent.keyDown(screen.getByRole('link'), { key: 'ArrowRight' })
  expect(deckKey).toHaveBeenCalledTimes(1)
  expect(item.style.transform).toBe('translate(12px, 90px)')
})

it.each(['pointercancel', 'Escape'])('rolls a cancelled drag back to its pickup position: %s', (cancel) => {
  const { tile, item, down, move, release } = setup()
  down()
  move(160, 150)
  expect(item.style.transform).toBe('translate(110px, 110px)')
  if (cancel === 'Escape') fireEvent.keyDown(tile, { key: 'Escape' })
  else fireEvent.pointerCancel(tile, { pointerId: 1 })
  expect(item.style.transform).toBe('translate(50px, 60px)')
  expect(item.dataset.dragging).toBe('false')
  expect(release).toHaveBeenCalledWith(1)
  expect(fireEvent.click(screen.getByRole('link'), { detail: 0 })).toBe(true)
  move(220, 220)
  expect(item.style.transform).toBe('translate(50px, 60px)')
})

it('ignores secondary buttons, nonprimary touches and other pointer identities', () => {
  const { tile, item, down, move, capture } = setup()
  down({ button: 2 })
  down({ pointerId: 2, isPrimary: false })
  expect(capture).not.toHaveBeenCalled()
  down()
  down({ pointerId: 2 })
  move(200, 200, 2)
  fireEvent.pointerUp(tile, { pointerId: 2 })
  expect(item.style.transform).toBe('translate(50px, 60px)')
  move(130, 140)
  expect(item.style.transform).toBe('translate(80px, 100px)')
  expect(capture).toHaveBeenCalledTimes(1)
})

it('keeps subthreshold movement as a click and disables movement on inactive slides', () => {
  const { tile, item, down, move } = setup()
  down()
  move(102, 102)
  expect(item.style.transform).toBe('translate(50px, 60px)')
  fireEvent.pointerUp(tile, { pointerId: 1 })
  expect(fireEvent.click(tile)).toBe(true)
  cleanup()
  const inactive = setup(false)
  inactive.down()
  inactive.move(200, 200)
  fireEvent.keyDown(inactive.tile, { key: 'ArrowRight' })
  expect(inactive.capture).not.toHaveBeenCalled()
  expect(inactive.item.style.transform).toBe('translate(50px, 60px)')
})
