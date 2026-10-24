import { easeOut } from '../motion'
import { H, W } from './shapes'
import type { Drawing, Mark } from './shapes'

// C6's entrance, on one canvas: a single big clock spins through the hours, stops, shrinks
// into the spiral's first slot, and the other days unspool from it along the strand, each
// clock's minute hand sweeping one turn (one day) as it lands. Same contract as Painter:
// idle until play(), settle() jumps to the end, and slow frames skip to the finished picture.
// Clocks that have landed are kept on an offscreen layer, so a frame paints the strand, one
// copy of that layer and only the clocks still moving.
const SPIN = 1150, HOLD = 140, MOVE = 620, ARRIVE = 560
// The moving clocks start leaving the first one before it has quite settled in its slot.
const UNSPOOL = SPIN + HOLD + MOVE * 0.75
const BIG = 168, TURNS = 9
// Every clock rests at ten past ten, the pose that reads as a clock at any size.
const MINUTE = Math.PI / 3, HOUR = -Math.PI / 3
const SLOW_FRAME = 50
const easeCubic = (t: number) => 1 - (1 - t) ** 3
const easeInOut = (t: number) => t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2
const clamp = (t: number) => Math.max(0, Math.min(1, t))
const lerp = (a: number, b: number, t: number) => a + (b - a) * t

interface Pose { x: number; y: number; r: number; minute: number; hour: number; alpha: number; part?: number }

export class ClockPainter {
  private readonly canvas: HTMLCanvasElement
  private readonly marks: Mark[]
  private readonly strand: number[]
  private readonly lengths: number[] = []
  private readonly step: number
  private readonly total: number
  private ctx: CanvasRenderingContext2D | null = null
  private layer: HTMLCanvasElement | null = null
  private colors: { ink: string; ground: string } | null = null
  private matrix: [number, number, number, number, number, number] = [1, 0, 0, 1, 0, 0]
  private state: 'idle' | 'running' | 'done'
  private start = -1
  private frame = 0
  // marks[1, settled) are on the offscreen layer; the first clock is drawn live until it lands.
  private settled = 1
  private previous = 0
  private gaps = 0
  private frames = 0
  private readonly observer: ResizeObserver | null = null

  constructor(canvas: HTMLCanvasElement, drawing: Drawing, animate: boolean) {
    this.canvas = canvas
    this.marks = drawing.marks
    this.strand = drawing.strand ?? []
    this.state = animate ? 'idle' : 'done'
    const count = this.marks.length
    this.step = count > 1 ? Math.min(40, 1300 / (count - 1)) : 0
    this.total = count > 1 ? UNSPOOL + (count - 2) * this.step + ARRIVE : SPIN + HOLD + MOVE
    for (let i = 0, length = 0; i < this.strand.length; i += 2) {
      if (i) length += Math.hypot(this.strand[i] - this.strand[i - 2], this.strand[i + 1] - this.strand[i - 1])
      this.lengths.push(length)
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
    this.state = 'done'
    this.redraw()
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
    this.paintFrame(time)
    this.frame = requestAnimationFrame(this.tick)
  }

  private resize() {
    const box = this.canvas.parentElement
    const width = box?.clientWidth ?? 0, height = box?.clientHeight ?? 0
    if (!width || !height) return
    const cap = (navigator.hardwareConcurrency ?? 8) <= 4 ? 1.5 : 2
    const ratio = Math.min(window.devicePixelRatio || 1, cap)
    const pixelWidth = Math.round(width * ratio), pixelHeight = Math.round(height * ratio)
    if (this.ctx && pixelWidth === this.canvas.width && pixelHeight === this.canvas.height) return
    this.canvas.width = pixelWidth
    this.canvas.height = pixelHeight
    this.ctx ??= this.canvas.getContext('2d')
    if (!this.ctx) return
    const scale = Math.min(pixelWidth / W, pixelHeight / H)
    this.matrix = [scale, 0, 0, scale, (pixelWidth - W * scale) / 2, (pixelHeight - H * scale) / 2]
    if (!this.colors) {
      const style = getComputedStyle(this.canvas)
      this.colors = { ink: style.getPropertyValue('--ink').trim() || '#000', ground: style.getPropertyValue('--ground').trim() || '#fff' }
    }
    this.layer ??= document.createElement('canvas')
    this.layer.width = pixelWidth
    this.layer.height = pixelHeight
    this.redraw()
  }

  private redraw() {
    const ctx = this.ctx
    if (!ctx) return
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height)
    if (this.state === 'idle') return
    const layer = this.layer?.getContext('2d')
    layer?.setTransform(1, 0, 0, 1, 0, 0)
    layer?.clearRect(0, 0, this.canvas.width, this.canvas.height)
    this.settled = 1
    this.paintFrame(this.state === 'done' ? Infinity : performance.now() - this.start)
  }

  // Where the first clock is: centre stage and spinning, then shrinking into its slot.
  private first(time: number): Pose {
    const slot = this.marks[0]
    if (time < SPIN + HOLD) {
      const spin = easeCubic(clamp(time / SPIN)), enter = easeOut(clamp(time / 260))
      return { x: W / 2, y: H / 2, r: BIG * lerp(0.82, 1, enter), alpha: enter,
        minute: MINUTE - Math.PI * 2 * TURNS * (1 - spin), hour: HOUR - Math.PI / 6 * TURNS * (1 - spin) }
    }
    const move = easeInOut(clamp((time - SPIN - HOLD) / MOVE))
    return { x: lerp(W / 2, slot.x, move), y: lerp(H / 2, slot.y, move), r: lerp(BIG, slot.size, move), alpha: 1,
      minute: MINUTE, hour: HOUR, part: move >= 1 ? slot.part : undefined }
  }

  // Clock i leaves the one before it and grows into its own slot while its day ticks past.
  private arriving(i: number, time: number): Pose | null {
    const t = clamp((time - UNSPOOL - (i - 1) * this.step) / ARRIVE)
    if (t <= 0) return null
    const from = this.marks[i - 1], to = this.marks[i], p = easeOut(t)
    return { x: lerp(from.x, to.x, p), y: lerp(from.y, to.y, p), r: to.size * lerp(0.25, 1, p), alpha: clamp(p * 1.6),
      minute: MINUTE - Math.PI * 2 * (1 - p), hour: HOUR - Math.PI / 6 * (1 - p), part: to.part === undefined ? undefined : to.part * p }
  }

  private paintFrame(time: number) {
    const ctx = this.ctx, layer = this.layer?.getContext('2d')
    if (!ctx || !layer || !this.colors) return
    const count = this.marks.length, done = (i: number) => time >= UNSPOOL + (i - 1) * this.step + ARRIVE
    const from = this.settled
    while (this.settled < count && done(this.settled)) this.settled++
    layer.setTransform(...this.matrix)
    for (let i = from; i < this.settled; i++) {
      const mark = this.marks[i]
      this.clock(layer, { x: mark.x, y: mark.y, r: mark.size, minute: MINUTE, hour: HOUR, alpha: 1, part: mark.part })
    }
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height)
    // The strand runs just ahead of the newest clock, so each day follows it out.
    const head = count > 1 ? clamp((time - UNSPOOL) / ((count - 1) * this.step + ARRIVE * 0.4)) : 0
    this.paintStrand(ctx, head)
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.drawImage(this.layer!, 0, 0)
    ctx.setTransform(...this.matrix)
    for (let i = count - 1; i >= this.settled; i--) {
      const pose = this.arriving(i, time)
      if (pose) this.clock(ctx, pose)
    }
    this.clock(ctx, this.first(time))
  }

  private paintStrand(ctx: CanvasRenderingContext2D, share: number) {
    const strand = this.strand, lengths = this.lengths
    if (strand.length < 4 || share <= 0) return
    const goal = lengths[lengths.length - 1] * share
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

  // A filled face with the hands cut out of it in the field's colour; a partial day is an
  // empty rim filled, from twelve, to its share of a turn.
  private clock(ctx: CanvasRenderingContext2D, { x, y, r, minute, hour, alpha, part }: Pose) {
    const { ink, ground } = this.colors!
    if (alpha <= 0 || r <= 0) return
    ctx.globalAlpha = alpha
    if (part !== undefined && part < 1) {
      ctx.beginPath()
      ctx.arc(x, y, r * 0.94, 0, Math.PI * 2)
      ctx.lineWidth = Math.max(1.5, r * 0.12)
      ctx.strokeStyle = ink
      ctx.stroke()
      if (part > 0) {
        ctx.beginPath()
        ctx.moveTo(x, y)
        ctx.arc(x, y, r * 0.94, -Math.PI / 2, -Math.PI / 2 + part * Math.PI * 2)
        ctx.closePath()
        ctx.fillStyle = ink
        ctx.fill()
      }
      ctx.globalAlpha = 1
      return
    }
    ctx.beginPath()
    ctx.arc(x, y, r, 0, Math.PI * 2)
    ctx.fillStyle = ink
    ctx.fill()
    ctx.strokeStyle = ground
    ctx.lineCap = 'round'
    // Hour marks only where they can be seen: the big clock and the larger slots.
    if (r > 16) {
      ctx.beginPath()
      for (let k = 0; k < 12; k++) {
        const a = k * Math.PI / 6, inner = k % 3 ? 0.8 : 0.72, sin = Math.sin(a), cos = Math.cos(a)
        ctx.moveTo(x + sin * r * inner, y - cos * r * inner)
        ctx.lineTo(x + sin * r * 0.88, y - cos * r * 0.88)
      }
      ctx.lineWidth = r * 0.05
      ctx.stroke()
    }
    ctx.beginPath()
    ctx.moveTo(x, y)
    ctx.lineTo(x + Math.sin(hour) * r * 0.46, y - Math.cos(hour) * r * 0.46)
    ctx.lineWidth = r * 0.13
    ctx.stroke()
    ctx.beginPath()
    ctx.moveTo(x, y)
    ctx.lineTo(x + Math.sin(minute) * r * 0.68, y - Math.cos(minute) * r * 0.68)
    ctx.lineWidth = r * 0.09
    ctx.stroke()
    ctx.globalAlpha = 1
  }
}
