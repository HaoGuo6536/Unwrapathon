import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { ParkingPainter } from '../src/visuals/parking'
import { parkingArrival, parkingDelay, parkingLayout, parkingStream } from '../src/visuals/parking-layout'

let frames: Map<number, FrameRequestCallback>, next: number
let resize: ResizeObserverCallback
let disconnect: ReturnType<typeof vi.fn>
const instances: ParkingPainter[] = []
beforeEach(() => {
  frames = new Map(); next = 0
  disconnect = vi.fn()
  vi.stubGlobal('requestAnimationFrame', vi.fn((callback: FrameRequestCallback) => { frames.set(++next, callback); return next }))
  vi.stubGlobal('cancelAnimationFrame', vi.fn((id: number) => frames.delete(id)))
  vi.stubGlobal('ResizeObserver', class {
    constructor(callback: ResizeObserverCallback) { resize = callback }
    observe() {}
    disconnect = disconnect
  })
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation(() => new Proxy({}, {
    get: () => () => {}, set: () => true,
  }) as CanvasRenderingContext2D)
})
afterEach(() => {
  instances.splice(0).forEach((p) => p.dispose())
  document.body.replaceChildren(); vi.restoreAllMocks(); vi.unstubAllGlobals()
})
function setup(count: number, animate = true) {
  const box = document.createElement('div'), canvas = document.createElement('canvas')
  Object.defineProperties(box, { clientWidth: { value: 600, configurable: true }, clientHeight: { value: 500, configurable: true } })
  box.append(canvas); document.body.append(box)
  const painter = new ParkingPainter(canvas, parkingLayout(count)!, animate)
  instances.push(painter)
  return { painter, canvas, box }
}
function frame(time: number) {
  const pending = [...frames.values()]; frames.clear(); pending.forEach((fn) => fn(time))
}
it('waits until the page arrives, drives in, and parks every car exactly once', () => {
  const { painter, canvas } = setup(43)
  painter.settle()
  expect(frames.size).toBe(0)
  expect(canvas.dataset.parkedCars).toBe('0')
  const layout = parkingLayout(43)!
  painter.play(); painter.play(); frame(0)
  const streams = Array.from({ length: 2 * Math.ceil(layout.count / layout.columns) }, (_, index) => parkingStream(layout, index)).filter(s => s !== null)
  const launches = streams.map(stream => parkingDelay(layout, stream.first))
  frame(Math.min(...launches) + 1)
  expect(Number(canvas.dataset.drivingCars)).toBeGreaterThan(0)
  frame(Math.max(...launches) + 1)
  expect(streams.length).toBe(8)
  expect(Number(canvas.dataset.drivingCars)).toBe(8)
  frame(Math.min(...streams.map(stream => parkingArrival(layout, stream.first))) + 1)
  expect(Number(canvas.dataset.parkedCars)).toBeGreaterThan(0)
  expect(Number(canvas.dataset.parkedCars)).toBeLessThan(43)
  frame(Math.max(...Array.from({ length: layout.count }, (_, index) => parkingArrival(layout, index))) + 1)
  expect(canvas.dataset.parkedCars).toBe('43')
  expect(canvas.dataset.drivingCars).toBe('0')
  expect(frames.size).toBe(0)
  painter.play()
  expect(frames.size).toBe(0)
})
it.each([0, 1, 401, 10000])('shows all %i cars immediately with reduced motion', (count) => {
  const { painter, canvas } = setup(count, false)
  expect(canvas.dataset.parkedCars).toBe(String(count))
  painter.play()
  expect(requestAnimationFrame).not.toHaveBeenCalled()
})
it('settles interrupted entrances and preserves the complete lot after resizing', () => {
  const { painter, canvas, box } = setup(401)
  painter.play(); frame(0); frame(800); painter.settle()
  expect(frames.size).toBe(0)
  expect(canvas.dataset.parkedCars).toBe('401')
  Object.defineProperty(box, 'clientWidth', { value: 320 })
  resize([], {} as ResizeObserver)
  expect(canvas.width).toBe(320)
  expect(canvas.dataset.parkedCars).toBe('401')
})
it('cancels motion and disconnects the size observer on disposal', () => {
  const { painter } = setup(12)
  painter.play(); frame(0); painter.dispose()
  expect(frames.size).toBe(0)
  expect(disconnect).toHaveBeenCalled()
})
