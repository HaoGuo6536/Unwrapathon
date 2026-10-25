import { easeOut } from '../motion'
import { H, W } from './shapes'
import type { Drawing, Mark, Tone } from './shapes'

// Draws one card's shapes on a canvas and plays their entrance without per-frame layout or
// style work. Two caches keep each frame cheap on slow CPUs and without GPU acceleration:
//  - Popping shapes only grow, so each frame paints just the shapes still moving, over the
//    last frame; a finished shape is never painted again until a resize.
//  - Dropping balls and the spiral's strand move over finished shapes, so finished ones are
//    kept on an offscreen layer and copied in with one drawImage per frame.
// If frames still arrive slowly, the painter skips to the finished picture rather than
// stutter, and once finished the canvas is a static bitmap the browser simply composites.
const HEX = Array.from({ length: 6 }, (_, i) => [Math.cos(Math.PI / 6 + i * Math.PI / 3), Math.sin(Math.PI / 6 + i * Math.PI / 3)])
const UP = [[-0.5, 0.2887], [0.5, 0.2887], [0, -0.5774]], DOWN = [[-0.5, -0.2887], [0.5, -0.2887], [0, 0.5774]]
const corners = { hex: HEX, up: UP, down: DOWN }
const TONE_VARS: Record<Tone, string> = { a: '--tile-a', base: '--tile-base', lit: '--tile-lit', ink: '--ink' }
const SLOW_FRAME = 50

function trace(ctx: CanvasRenderingContext2D, mark: Mark, scale: number, lift: number) {
  const size = mark.size * scale, y = mark.y - lift
  if (mark.shape === 'circle') {
    ctx.moveTo(mark.x + size, y)
    ctx.arc(mark.x, y, size, 0, Math.PI * 2)
    return
  }
  const points = corners[mark.shape]
  ctx.moveTo(mark.x + points[0][0] * size, y + points[0][1] * size)
  for (let i = 1; i < points.length; i++) ctx.lineTo(mark.x + points[i][0] * size, y + points[i][1] * size)
  ctx.closePath()
}

export class Painter {
  private readonly canvas: HTMLCanvasElement
  private readonly drawing: Drawing
  private readonly onDone?: () => void
  private readonly layered: boolean
  private readonly total: number
  private readonly strandLengths: number[] = []
  private ctx: CanvasRenderingContext2D | null = null
  private layer: HTMLCanvasElement | null = null
  private colors: Record<Tone, string> | null = null
  private matrix: [number, number, number, number, number, number] = [1, 0, 0, 1, 0, 0]
  // The canvas's top edge in drawing units: where dropped balls start.
  private top = 0
  private state: 'idle' | 'running' | 'done'
  private start = -1
  private frame = 0
  // marks[low, high) may still be moving; marks[0, settled) are on the offscreen layer.
  private low = 0
  private high = 0
  private settled = 0
  private previous = 0
  private gaps = 0
  private frames = 0
  private readonly observer: ResizeObserver | null = null

  constructor(canvas: HTMLCanvasElement, drawing: Drawing, animate: boolean, onDone?: () => void) {
    this.canvas = canvas
    this.drawing = drawing
    this.onDone = onDone
    this.state = animate ? 'idle' : 'done'
    this.layered = drawing.motion === 'drop' || !!drawing.strand
    const last = drawing.marks.reduce((end, mark) => Math.max(end, mark.delay), 0)
    this.total = Math.max(last + drawing.duration, drawing.strandDuration ?? 0)
    const strand = drawing.strand ?? []
    for (let i = 0, length = 0; i < strand.length; i += 2) {
      if (i) length += Math.hypot(strand[i] - strand[i - 2], strand[i + 1] - strand[i - 1])
      this.strandLengths.push(length)
    }
    const box = canvas.parentElement
    if (box && typeof ResizeObserver === 'function') {
      this.observer = new ResizeObserver(() => this.resize())
      this.observer.observe(box)
    }
    this.resize()
  }

  play() {
    if (this.state !== 'idle') return
    this.state = 'running'
    this.frame = requestAnimationFrame(this.tick)
  }

  // A page left mid-entrance finishes at once, so no hidden page keeps animating.
  settle() {
    if (this.state === 'running') this.finish()
  }

  dispose() {
    this.observer?.disconnect()
    cancelAnimationFrame(this.frame)
    this.state = 'done'
  }

  private finish() {
    cancelAnimationFrame(this.frame)
    const played = this.state === 'running'
    this.state = 'done'
    this.redraw()
    if (played) this.onDone?.()
  }

  private tick = (now: number) => {
    this.frame = 0
    if (this.state !== 'running') return
    if (this.start < 0) this.start = now
    else {
      this.gaps += now - this.previous
      this.frames++
    }
    this.previous = now
    const time = now - this.start
    if (time >= this.total || (this.frames >= 6 && this.gaps / this.frames > SLOW_FRAME)) return this.finish()
    this.step(time)
    this.frame = requestAnimationFrame(this.tick)
  }

  private resize() {
    // Dropping shapes get a canvas taller than their box (see styles.css), so they fall in
    // from above the drawing instead of appearing cut off at its top edge.
    const box = this.canvas.parentElement
    const width = box?.clientWidth ?? 0, height = box?.clientHeight ?? 0, tall = Math.max(height, this.canvas.clientHeight)
    // Hidden or not laid out (a parked deck, a test DOM): nothing to draw yet.
    if (!width || !height) return
    const cap = (navigator.hardwareConcurrency ?? 8) <= 4 ? 1.5 : 2
    const ratio = Math.min(window.devicePixelRatio || 1, cap)
    const pixelWidth = Math.round(width * ratio), pixelHeight = Math.round(tall * ratio)
    if (this.ctx && pixelWidth === this.canvas.width && pixelHeight === this.canvas.height) return
    this.canvas.width = pixelWidth
    this.canvas.height = pixelHeight
    this.ctx ??= this.canvas.getContext('2d')
    if (!this.ctx) return
    const scale = Math.min(pixelWidth / W, height * ratio / H), dy = (tall - height) * ratio + (height * ratio - H * scale) / 2
    this.matrix = [scale, 0, 0, scale, (pixelWidth - W * scale) / 2, dy]
    this.top = -dy / scale
    if (!this.colors) {
      const style = getComputedStyle(this.canvas)
      this.colors = Object.fromEntries(Object.entries(TONE_VARS).map(([tone, name]) => [tone, style.getPropertyValue(name).trim() || '#000'])) as Record<Tone, string>
    }
    if (this.layered) {
      this.layer ??= document.createElement('canvas')
      this.layer.width = pixelWidth
      this.layer.height = pixelHeight
    }
    this.redraw()
  }

  // Repaint from scratch at the current time: after a resize, and once more when finished
  // so popping shapes end with clean edges.
  private redraw() {
    const ctx = this.ctx
    if (!ctx) return
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height)
    if (this.state === 'idle') return
    const layer = this.layer?.getContext('2d')
    layer?.setTransform(1, 0, 0, 1, 0, 0)
    layer?.clearRect(0, 0, this.canvas.width, this.canvas.height)
    this.low = this.high = this.settled = 0
    this.step(this.state === 'done' ? Infinity : performance.now() - this.start)
  }

  private step(time: number) {
    const ctx = this.ctx
    if (!ctx) return
    const { marks, duration } = this.drawing
    while (this.high < marks.length && marks[this.high].delay <= time) this.high++
    if (this.layered) {
      const layer = this.layer!.getContext('2d')!
      const from = this.settled
      while (this.settled < this.high && marks[this.settled].delay + duration <= time) this.settled++
      if (this.settled > from) this.paint(layer, from, this.settled, Infinity)
      ctx.setTransform(1, 0, 0, 1, 0, 0)
      ctx.clearRect(0, 0, this.canvas.width, this.canvas.height)
      this.paintStrand(ctx, time)
      ctx.setTransform(1, 0, 0, 1, 0, 0)
      ctx.drawImage(this.layer!, 0, 0)
      this.paint(ctx, this.settled, this.high, time)
      return
    }
    this.paint(ctx, this.low, this.high, time)
    while (this.low < this.high && marks[this.low].delay + duration <= time) this.low++
  }

  // One path and one fill per tone, so a frame costs a few fills however many shapes move.
  private paint(ctx: CanvasRenderingContext2D, from: number, to: number, time: number) {
    if (from >= to) return
    const { marks, duration, motion, tones } = this.drawing
    ctx.setTransform(...this.matrix)
    for (const tone of tones) {
      ctx.beginPath()
      let any = false
      for (let i = from; i < to; i++) {
        const mark = marks[i]
        if (mark.tone !== tone) continue
        const progress = easeOut(Math.min(1, (time - mark.delay) / duration))
        if (progress <= 0) continue
        any = true
        if (motion === 'drop') trace(ctx, mark, 1, (mark.y - this.top + mark.size) * (1 - progress))
        else trace(ctx, mark, progress, 0)
      }
      if (!any) continue
      ctx.fillStyle = this.colors![tone]
      ctx.fill()
    }
  }

  private paintStrand(ctx: CanvasRenderingContext2D, time: number) {
    const strand = this.drawing.strand
    if (!strand || strand.length < 4) return
    const lengths = this.strandLengths, goal = lengths[lengths.length - 1] * easeOut(Math.min(1, time / (this.drawing.strandDuration ?? 1)))
    ctx.setTransform(...this.matrix)
    ctx.beginPath()
    ctx.moveTo(strand[0], strand[1])
    for (let i = 1; i < lengths.length; i++) {
      const x = strand[i * 2], y = strand[i * 2 + 1]
      if (lengths[i] <= goal) { ctx.lineTo(x, y); continue }
      const part = (goal - lengths[i - 1]) / (lengths[i] - lengths[i - 1] || 1)
      ctx.lineTo(strand[i * 2 - 2] + (x - strand[i * 2 - 2]) * part, strand[i * 2 - 1] + (y - strand[i * 2 - 1]) * part)
      break
    }
    ctx.globalAlpha = 0.45
    ctx.lineWidth = 2
    ctx.lineJoin = 'round'
    ctx.strokeStyle = this.colors!.ink
    ctx.stroke()
    ctx.globalAlpha = 1
  }
}
