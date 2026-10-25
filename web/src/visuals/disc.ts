import { H, W } from './shapes'
import type { Drawing, Mark, Tone } from './shapes'

// C1's entrance, on one canvas. Every review starts as a flat dot that drops, with a small
// bounce, into the finished disc's exact shape, filling it from the bottom up, but each into
// a random review's place, so the colours land mixed. Then each dot moves at its own random
// moment and speed to its own place, and the mix sorts itself into the sentiment pie: the
// sunflower disc whose dots, sorted by angle, form it. Same contract as Painter: idle until
// play(), settle() jumps to the finished disc, and reduced motion and slow frames start there.
const DROP_SPREAD = 900, FALL = 420, BOUNCE = 260, HOLD = 300
const RISE_SPREAD = 750, RISE_MIN = 520, RISE_MAX = 950
// How far up the disc the drop order runs: 1 drops strictly bottom first, less mixes it up.
const ORDER = 0.8
const SLOW_FRAME = 50
const TONE_VARS: Record<Tone, string> = { a: '--tile-a', base: '--tile-base', lit: '--tile-lit', ink: '--ink' }
const clamp = (t: number) => Math.max(0, Math.min(1, t))
const lerp = (a: number, b: number, t: number) => a + (b - a) * t
const easeIn = (t: number) => t * t
const easeInOut = (t: number) => t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2

// A small seeded generator, so the pile and the rise are the same on every visit.
function random(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

interface Ball { mark: Mark; px: number; py: number; drop: number; rise: number; riseFor: number }

export class DiscPainter {
  private readonly canvas: HTMLCanvasElement
  private readonly balls: Ball[]
  private readonly radius: number
  private readonly end: number
  private ctx: CanvasRenderingContext2D | null = null
  private colors: Partial<Record<Tone, string>> = {}
  private matrix: [number, number, number, number, number, number] = [1, 0, 0, 1, 0, 0]
  // The canvas's top edge in drawing units: where falling dots start.
  private top = 0
  private state: 'idle' | 'running' | 'done'
  private clock = 0
  private previous = -1
  private frame = 0
  private gaps = 0
  private frames = 0
  private readonly observer: ResizeObserver | null = null

  constructor(canvas: HTMLCanvasElement, drawing: Drawing, animate: boolean) {
    this.canvas = canvas
    this.state = animate ? 'idle' : 'done'
    const marks = drawing.marks, total = marks.length, next = random(total * 7919 + 17)
    const r = marks[0]?.size ?? 4
    this.radius = r
    // Each review drops into another, random review's place, so the drop fills the disc's
    // exact shape with the colours mixed.
    const order = marks.map((_, i) => i)
    for (let i = order.length - 1; i > 0; i--) { const j = Math.floor(next() * (i + 1)); [order[i], order[j]] = [order[j], order[i]] }
    const lowest = Math.max(...marks.map((mark) => mark.y)), highest = Math.min(...marks.map((mark) => mark.y)), span = lowest - highest || 1
    this.balls = marks.map((mark, i) => {
      const slot = marks[order[i]]
      // Lower places fill first, as a pile would, with enough randomness to look dropped.
      return { mark, px: slot.x, py: slot.y, drop: (ORDER * (lowest - slot.y) / span + (1 - ORDER) * next()) * DROP_SPREAD, rise: 0, riseFor: 0 }
    })
    const landed = DROP_SPREAD + FALL + BOUNCE + HOLD
    for (const ball of this.balls) {
      ball.rise = landed + next() * RISE_SPREAD
      ball.riseFor = lerp(RISE_MIN, RISE_MAX, next())
    }
    this.end = this.balls.reduce((end, ball) => Math.max(end, ball.rise + ball.riseFor), landed)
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
    this.previous = -1
    this.frame = requestAnimationFrame(this.tick)
  }

  settle() {
    if (this.state !== 'running') return
    cancelAnimationFrame(this.frame)
    this.state = 'done'
    this.redraw()
  }

  dispose() {
    this.observer?.disconnect()
    cancelAnimationFrame(this.frame)
    this.state = 'done'
  }

  private tick = (now: number) => {
    this.frame = 0
    if (this.state !== 'running') return
    if (this.previous >= 0) {
      const gap = now - this.previous
      this.clock += Math.min(gap, 50)
      this.gaps += gap
      this.frames++
    }
    this.previous = now
    if (this.clock >= this.end || (this.frames >= 6 && this.gaps / this.frames > SLOW_FRAME)) {
      this.state = 'done'
      return this.redraw()
    }
    this.paint()
    this.frame = requestAnimationFrame(this.tick)
  }

  private resize() {
    // Dropping shapes get a canvas taller than their box (see styles.css), so they fall in
    // from above the drawing instead of appearing cut off at its top edge.
    const box = this.canvas.parentElement
    const width = box?.clientWidth ?? 0, height = box?.clientHeight ?? 0, tall = Math.max(height, this.canvas.clientHeight)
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
    const style = getComputedStyle(this.canvas)
    for (const tone of Object.keys(TONE_VARS) as Tone[]) this.colors[tone] = style.getPropertyValue(TONE_VARS[tone]).trim() || '#000'
    this.redraw()
  }

  private redraw() {
    const ctx = this.ctx
    if (!ctx) return
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height)
    if (this.state === 'idle') return
    if (this.state === 'done') this.clock = this.end
    this.paint()
  }

  private paint() {
    const ctx = this.ctx
    if (!ctx) return
    const time = this.clock, r = this.radius
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height)
    ctx.setTransform(...this.matrix)
    // One path per tone, so a frame costs three fills however many dots move.
    const paths: Partial<Record<Tone, Path2D>> = {}
    for (const ball of this.balls) {
      const { mark } = ball
      let x: number, y: number
      if (time < ball.rise) {
        // Falling from the canvas's top edge, speeding up, then a small bounce on landing.
        const fall = clamp((time - ball.drop) / FALL)
        if (fall <= 0) continue
        x = ball.px
        y = lerp(this.top - r, ball.py, easeIn(fall))
        const bounce = clamp((time - ball.drop - FALL) / BOUNCE)
        if (bounce > 0 && bounce < 1) y -= r * 0.9 * Math.sin(Math.PI * bounce) * (1 - bounce)
      } else {
        // Moving to its own place in the disc along a slight arc.
        const e = easeInOut(clamp((time - ball.rise) / ball.riseFor))
        x = lerp(ball.px, mark.x, e)
        y = lerp(ball.py, mark.y, e) - Math.sin(Math.PI * e) * r * 2
      }
      const path = paths[mark.tone] ??= new Path2D()
      path.moveTo(x + mark.size, y)
      path.arc(x, y, mark.size, 0, Math.PI * 2)
    }
    for (const [tone, path] of Object.entries(paths) as [Tone, Path2D][]) {
      ctx.fillStyle = this.colors[tone]!
      ctx.fill(path)
    }
    ctx.globalAlpha = 1
  }
}
