import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { CalendarPainter } from '../src/visuals/calendars'
import { calendarLayout, calendarSlot } from '../src/visuals/calendar-layout'
import { calendarDuration, calendarFrame } from '../src/visuals/calendar-motion'

type Operation = [string, ...unknown[]]
type TextDraw = { label: string; x: number; y: number; align: unknown; baseline: unknown }
type Stroke = { color: unknown; arcs: Operation[] }
let frames: Map<number, FrameRequestCallback>
let nextFrame: number
let operations: Operation[]
let textDraws: TextDraw[]
let strokes: Stroke[]
let textMetrics: (label: string) => Partial<TextMetrics>
let disconnect: ReturnType<typeof vi.fn>
let observe: ReturnType<typeof vi.fn>
let resize: ResizeObserverCallback
const painters: CalendarPainter[] = []

beforeEach(() => {
  frames = new Map()
  nextFrame = 0
  operations = []
  textDraws = []
  strokes = []
  textMetrics = (label) => ({ width: label.length * 7 })
  disconnect = vi.fn()
  observe = vi.fn()
  vi.stubGlobal('requestAnimationFrame', vi.fn((callback: FrameRequestCallback) => {
    frames.set(++nextFrame, callback)
    return nextFrame
  }))
  vi.stubGlobal('cancelAnimationFrame', vi.fn((id: number) => frames.delete(id)))
  vi.stubGlobal('ResizeObserver', class {
    constructor(callback: ResizeObserverCallback) { resize = callback }
    observe = observe
    disconnect = disconnect
  })
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation(function () {
    // Record real drawing commands without depending on rasterization in jsdom.
    const properties: Record<string, unknown> = {}
    let path: Operation[] = []
    return new Proxy(properties, {
      get(target, key: string) {
        if (key in target) return target[key]
        return (...args: unknown[]) => {
          operations.push([key, ...args])
          if (key === 'measureText') return textMetrics(String(args[0]))
          if (key === 'beginPath') path = []
          if (key === 'arc') path.push([key, ...args])
          if (key === 'stroke') strokes.push({ color: target.strokeStyle, arcs: [...path] })
          if (key === 'fillText') textDraws.push({
            label: String(args[0]), x: Number(args[1]), y: Number(args[2]),
            align: target.textAlign, baseline: target.textBaseline,
          })
        }
      },
      set(target, key: string, value) { target[key] = value; return true },
    }) as unknown as CanvasRenderingContext2D
  } as unknown as HTMLCanvasElement['getContext'])
})

afterEach(() => {
  for (const painter of painters.splice(0)) painter.dispose()
  document.body.replaceChildren()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

function painter(hours = 384, animate = true, mark?: string) {
  const box = document.createElement('div'), canvas = document.createElement('canvas')
  if (mark) canvas.style.setProperty('--calendar-mark', mark)
  Object.defineProperties(box, { clientWidth: { value: 600, configurable: true }, clientHeight: { value: 500, configurable: true } })
  box.append(canvas)
  document.body.append(box)
  const instance = new CalendarPainter(canvas, calendarLayout(hours)!, animate)
  painters.push(instance)
  return { instance, box, canvas }
}

function frame(now: number) {
  const pending = [...frames.values()]
  frames.clear()
  for (const callback of pending) callback(now)
}

function timeAt(count: number, predicate: (pose: ReturnType<typeof calendarFrame>) => boolean) {
  for (let time = 0; time <= calendarDuration(count); time++) {
    if (predicate(calendarFrame(count, time))) return time
  }
  throw new Error('Requested calendar animation phase was never reached')
}

it('leaves unseen calendars idle when settled, then starts only one animation', () => {
  const { instance } = painter()
  operations.length = 0
  instance.settle()
  expect(operations).toEqual([])
  expect(frames.size).toBe(0)
  instance.play()
  instance.play()
  expect(frames.size).toBe(1)
  expect(requestAnimationFrame).toHaveBeenCalledTimes(1)
})

it.each(['marking', 'tearing'] as const)('settles an entrance interrupted during %s to the same final picture as reduced motion', (phase) => {
  const { instance } = painter()
  instance.play()
  frame(0)
  if (phase === 'tearing') frame(timeAt(2, (pose) => pose.travel > .4 && pose.travel < .6))
  expect(frames.size).toBe(1)
  operations.length = 0
  instance.settle()
  const settled = [...operations]
  expect(cancelAnimationFrame).toHaveBeenCalled()
  expect(frames.size).toBe(0)
  expect(settled.filter(([command]) => command === 'arc')).toHaveLength(32)
  expect(settled.filter(([command, label]) => command === 'fillText' && ['JANUARY', 'FEBRUARY', 'MARCH', 'APRIL'].includes(String(label))).map(([, label]) => label)).toEqual(['JANUARY', 'FEBRUARY'])
  expect(settled.some(([command]) => command === 'drawImage')).toBe(true)
  operations.length = 0
  painter(384, false)
  expect(operations).toEqual(settled)
  instance.play()
  expect(frames.size).toBe(0)
})

it('renders reduced motion immediately and never schedules animation', () => {
  const { instance } = painter(140, false)
  expect(operations.some(([command]) => command === 'arc')).toBe(true)
  instance.play()
  instance.settle()
  expect(requestAnimationFrame).not.toHaveBeenCalled()
})

it('circles only February days and traces a partial final circle for leftover hours', () => {
  painter((31 + 28) * 12 + 6, false)
  const february = operations.findIndex(([command, label]) => command === 'fillText' && label === 'FEBRUARY')
  expect(february).toBeGreaterThan(0)
  const days = operations.slice(february).filter(([command]) => command === 'fillText').map(([, label]) => label)
  expect(days).toEqual(['FEBRUARY', ...Array.from({ length: 29 }, (_, day) => String(day + 1))])
  const circles = operations.slice(february).filter(([command]) => command === 'arc')
  expect(circles).toHaveLength(29)
  for (const [, , , , start, end] of circles.slice(0, 28)) {
    expect(Number(end) - Number(start)).toBeCloseTo(Math.PI * 2)
  }
  const last = circles.at(-1)!
  expect(Number(last[5]) - Number(last[4])).toBeCloseTo(Math.PI)
})

it.each([undefined, '#d64242'])('strokes day circles with the red mark color %s', (mark) => {
  painter(31 * 12, false, mark)
  const circles = strokes.filter(({ arcs }) => arcs.length > 0)
  expect(circles).toHaveLength(31)
  expect(circles.every(({ color }) => color === (mark ?? '#ff6666'))).toBe(true)
})

it('centers each visible digit glyph within its circle using its actual bounds', () => {
  textMetrics = (label) => {
    const day = Number(label)
    return {
      width: label.length * 11,
      actualBoundingBoxLeft: 1 + day % 3,
      actualBoundingBoxRight: label.length * 8 + day % 2,
      actualBoundingBoxAscent: 8 + day % 3,
      actualBoundingBoxDescent: 1 + day % 2,
    }
  }
  painter(31 * 12, false)
  const days = textDraws.filter(({ label }) => /^\d+$/.test(label))
  const circles = strokes.flatMap(({ arcs }) => arcs)
  expect(days).toHaveLength(31)
  expect(circles).toHaveLength(days.length)
  days.forEach((draw, index) => {
    const bounds = textMetrics(draw.label)
    const [, cx, cy] = circles[index]
    expect(draw.align).toBe('left')
    expect(draw.baseline).toBe('alphabetic')
    const left = draw.x - bounds.actualBoundingBoxLeft!, right = draw.x + bounds.actualBoundingBoxRight!
    const top = draw.y - bounds.actualBoundingBoxAscent!, bottom = draw.y + bounds.actualBoundingBoxDescent!
    expect((left + right) / 2).toBeCloseTo(Number(cx))
    expect((top + bottom) / 2).toBeCloseTo(Number(cy))
  })
})

it('keeps digit positions finite and horizontally centered when only advance widths are available', () => {
  painter(31 * 12, false)
  const days = textDraws.filter(({ label }) => /^\d+$/.test(label))
  const circles = strokes.flatMap(({ arcs }) => arcs)
  expect(days).toHaveLength(31)
  days.forEach((draw, index) => {
    expect(Number.isFinite(draw.x) && Number.isFinite(draw.y)).toBe(true)
    expect(draw.x + textMetrics(draw.label).width! / 2).toBeCloseTo(Number(circles[index][1]))
  })
})

it.each([.1, .5, .9])('keeps January flat in its original slot at tear phase %s while February slides underneath', (tear) => {
  const hours = 360 * 4, layout = calendarLayout(hours)!
  const { instance } = painter(hours)
  const from = calendarSlot(layout, 0)!, to = calendarSlot(layout, 1)!
  instance.play()
  frame(0)
  operations.length = 0
  frame(timeAt(layout.count, (pose) => pose.month === 0 && pose.tear >= tear && pose.tear < tear + .01))
  const february = operations.findIndex(([command, label]) => command === 'fillText' && label === 'FEBRUARY')
  const january = operations.findIndex(([command, label]) => command === 'fillText' && label === 'JANUARY')
  expect(february).toBeGreaterThan(0)
  expect(january).toBeGreaterThan(february)
  expect(operations.slice(february, january).filter(([command]) => command === 'arc')).toHaveLength(0)
  expect(operations.slice(january).filter(([command]) => command === 'arc')).toHaveLength(31)
  expect(operations.some(([command, label]) => command === 'fillText' && label === 'MARCH')).toBe(false)
  const basePosition = operations.slice(0, february).find(([command]) => command === 'translate')!
  if (tear > .22) expect(Number(basePosition[1])).toBeGreaterThan(from.x)
  else expect(basePosition[1]).toBe(from.x)
  expect(Number(basePosition[1])).toBeLessThan(to.x)
  expect(basePosition[2]).toBe(from.y)
  expect(operations.filter(([command]) => command === 'translate')).toEqual([
    basePosition, ['translate', from.x, from.y],
  ])
  expect(operations.some(([command]) => command === 'rotate' || command === 'scale')).toBe(false)
  operations.length = 0
  frame(timeAt(layout.count, (pose) => pose.month === 1 && pose.tear === 0 && pose.fill > .05))
  const composite = operations.findIndex(([command]) => command === 'drawImage')
  const archived = operations.slice(0, composite)
  const active = operations.slice(composite)
  expect(archived.filter(([command, label]) => command === 'fillText' && label === 'JANUARY')).toHaveLength(1)
  expect(archived.some(([command, x, y]) => command === 'translate' && x === from.x && y === from.y)).toBe(true)
  expect(active.some(([command, x, y]) => command === 'translate' && x === to.x && y === to.y)).toBe(true)
  expect(active.some(([command, label]) => command === 'fillText' && label === 'JANUARY')).toBe(false)
})

it('keeps the last month attached at the final slot without another tear or move', () => {
  const layout = calendarLayout(384)!, last = calendarSlot(layout, 1)!
  const { instance } = painter(384)
  instance.play()
  frame(0)
  operations.length = 0
  frame(calendarDuration(layout.count))
  const composite = operations.findIndex(([command]) => command === 'drawImage')
  const active = operations.slice(composite)
  expect(operations.slice(0, composite).some(([command, label]) => command === 'fillText' && label === 'JANUARY')).toBe(true)
  expect(active.filter(([command, label]) => command === 'fillText' && ['JANUARY', 'FEBRUARY', 'MARCH'].includes(String(label))).map(([, label]) => label)).toEqual(['FEBRUARY'])
  expect(active.filter(([command]) => command === 'translate')).toEqual([['translate', last.x, last.y]])
  expect(active.some(([command, x, y]) => command === 'strokeRect' && Number(x) < 0 && Number(y) < 0)).toBe(true)
  expect(active.some(([command]) => command === 'rotate' || command === 'scale')).toBe(false)
  expect(frames.size).toBe(0)
})
it('settles an active entrance when the document becomes hidden', () => {
  const { instance } = painter()
  instance.play()
  frame(0)
  operations.length = 0
  vi.spyOn(document, 'hidden', 'get').mockReturnValue(true)
  document.dispatchEvent(new Event('visibilitychange'))
  expect(frames.size).toBe(0)
  expect(cancelAnimationFrame).toHaveBeenCalled()
  expect(operations.filter(([command]) => command === 'arc')).toHaveLength(32)
  instance.play()
  expect(frames.size).toBe(0)
})

it('disconnects resize observation and cancels an outstanding frame on dispose', () => {
  const { instance, box } = painter()
  expect(observe).toHaveBeenCalledWith(box)
  instance.play()
  const pending = [...frames.values()][0]
  instance.dispose()
  expect(disconnect).toHaveBeenCalledTimes(1)
  expect(frames.size).toBe(0)
  operations.length = 0
  pending(16)
  instance.play()
  expect(operations).toEqual([])
  expect(frames.size).toBe(0)
})

it('redraws a finished calendar after its parent changes size without restarting', () => {
  const { box, canvas } = painter(384, false)
  const originalWidth = canvas.width
  Object.defineProperty(box, 'clientWidth', { value: 300 })
  operations.length = 0
  resize([], {} as ResizeObserver)
  expect(canvas.width).toBeLessThan(originalWidth)
  expect(operations.some(([command]) => command === 'arc')).toBe(true)
  expect(frames.size).toBe(0)
})

it('finishes large calendar counts within a bounded animation duration', () => {
  const { instance } = painter(360 * 1_000)
  instance.play()
  // Normal 60Hz timestamps avoid accidentally testing only the slow-frame escape.
  let ticks = 0
  while (frames.size && ticks < 600) frame(ticks++ * 1000 / 60)
  expect(ticks).toBeLessThan(600)
  expect(frames.size).toBe(0)
  expect(operations.some(([command]) => command === 'arc')).toBe(true)
})

it('renders extremely dense counts as bounded static row bands', () => {
  const { instance } = painter(360 * 10_000)
  expect(operations.filter(([command]) => command === 'fillRect').length).toBeGreaterThan(0)
  expect(operations.filter(([command]) => command === 'fillRect').length).toBeLessThanOrEqual(2)
  instance.play()
  instance.settle()
  expect(requestAnimationFrame).not.toHaveBeenCalled()
})



