import { calendarPage, calendarSlot } from './calendar-layout'
import type { CalendarLayout } from './calendar-layout'
import { calendarDuration, calendarFrame } from './calendar-motion'
import { H, W } from './shapes'

const clamp = (n: number) => Math.max(0, Math.min(1, n))
const ease = (n: number) => 1 - (1 - clamp(n)) ** 3
const lerp = (a: number, b: number, t: number) => a + (b - a) * t

// One bound calendar travels through the grid. Each completed sheet tears free and settles
// in its old slot while the backing slides onward; the last month stays on that backing.
export class CalendarPainter {
  private readonly canvas: HTMLCanvasElement
  private readonly layout: CalendarLayout
  private ctx: CanvasRenderingContext2D | null = null
  private layer: HTMLCanvasElement | null = null
  private matrix: [number, number, number, number, number, number] = [1, 0, 0, 1, 0, 0]
  private colors = { ink: '#e8cf8a', ground: '#3a3968', mark: '#ff6666', font: 'Jost Variable' }
  private state: 'idle' | 'running' | 'done'
  private frame = 0
  private start = -1
  private previous = 0
  private gaps = 0
  private frames = 0
  private settled = 0
  private readonly observer: ResizeObserver | null = null
  private readonly total: number
  private readonly dense: boolean

  constructor(canvas: HTMLCanvasElement, layout: CalendarLayout, animate: boolean) {
    this.canvas = canvas
    this.layout = layout
    this.dense = layout.count > 1600
    this.state = animate && !this.dense ? 'idle' : 'done'
    this.total = calendarDuration(layout.count)
    if (canvas.parentElement && typeof ResizeObserver === 'function') {
      this.observer = new ResizeObserver(() => this.resize())
      this.observer.observe(canvas.parentElement)
    }
    document.addEventListener('visibilitychange', this.visibility)
    this.resize()
  }

  play() {
    if (this.state !== 'idle') return
    this.state = 'running'
    if (document.hidden) return this.finish()
    this.frame = requestAnimationFrame(this.tick)
  }

  settle() { if (this.state === 'running') this.finish() }

  dispose() {
    this.observer?.disconnect()
    document.removeEventListener('visibilitychange', this.visibility)
    cancelAnimationFrame(this.frame)
    this.state = 'done'
  }

  private visibility = () => { if (document.hidden) this.settle() }
  private finish() {
    cancelAnimationFrame(this.frame)
    this.frame = 0
    this.state = 'done'
    this.paint(Infinity)
  }
  private tick = (now: number) => {
    this.frame = 0
    if (this.state !== 'running') return
    if (this.start < 0) this.start = now
    else { this.gaps += now - this.previous; this.frames++ }
    this.previous = now
    const time = now - this.start
    if (time >= this.total || (this.frames >= 6 && this.gaps / this.frames > 50)) return this.finish()
    this.paint(time)
    this.frame = requestAnimationFrame(this.tick)
  }

  private resize() {
    const width = this.canvas.parentElement?.clientWidth ?? 0, height = this.canvas.parentElement?.clientHeight ?? 0
    if (!width || !height) return
    const cap = (navigator.hardwareConcurrency ?? 8) <= 4 ? 1.5 : 2
    const ratio = Math.min(window.devicePixelRatio || 1, cap)
    const pixelWidth = Math.round(width * ratio), pixelHeight = Math.round(height * ratio)
    if (this.ctx && pixelWidth === this.canvas.width && pixelHeight === this.canvas.height) return
    this.canvas.width = pixelWidth; this.canvas.height = pixelHeight
    this.ctx ??= this.canvas.getContext('2d')
    if (!this.ctx) return
    const scale = Math.min(pixelWidth / W, pixelHeight / H)
    this.matrix = [scale, 0, 0, scale, (pixelWidth - W * scale) / 2, (pixelHeight - H * scale) / 2]
    const style = getComputedStyle(this.canvas)
    this.colors = {
      ink: style.getPropertyValue('--ink').trim() || this.colors.ink,
      ground: style.getPropertyValue('--ground').trim() || this.colors.ground,
      mark: style.getPropertyValue('--calendar-mark').trim() || this.colors.mark,
      font: style.getPropertyValue('--font-ui').trim() || this.colors.font,
    }
    this.layer ??= document.createElement('canvas')
    this.layer.width = pixelWidth; this.layer.height = pixelHeight
    this.settled = 0
    this.paint(this.state === 'done' ? Infinity : this.start < 0 ? 0 : performance.now() - this.start)
  }

  private paint(time: number) {
    const ctx = this.ctx, layer = this.layer?.getContext('2d')
    if (!ctx || !layer) return
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height)
    if (this.dense) { ctx.setTransform(...this.matrix); this.paintDense(ctx); return }
    const frame = calendarFrame(this.layout.count, time)
    layer.setTransform(...this.matrix)
    for (; this.settled < frame.completed; this.settled++) this.sheet(layer, this.settled, 1, false, 1)
    ctx.drawImage(this.layer!, 0, 0)
    ctx.setTransform(...this.matrix)
    if (frame.tear > 0 && frame.month < this.layout.count - 1) {
      const from = calendarSlot(this.layout, frame.month)!, to = calendarSlot(this.layout, frame.month + 1)!
      const travel = ease(frame.travel)
      // Reveal the fresh month on the same backing, then slide it out from under the sheet.
      this.base(ctx, frame.month + 1, 0, lerp(from.x, to.x, travel), lerp(from.y, to.y, travel))
      // Detach along the top edge while the paper stays flat in its original slot.
      this.sheet(ctx, frame.month, 1, false, clamp(frame.tear / .3))
    } else this.base(ctx, frame.month, frame.fill)
  }

  private base(ctx: CanvasRenderingContext2D, index: number, progress: number, x?: number, y?: number) {
    const slot = calendarSlot(this.layout, index)!, s = slot.size
    const { ink, ground } = this.colors
    ctx.save()
    ctx.translate(x ?? slot.x, y ?? slot.y)
    ctx.fillStyle = ground
    ctx.fillRect(-s * .026, -s * .04, s * 1.052, s * 1.08)
    ctx.strokeStyle = ink; ctx.lineWidth = s * .012
    ctx.strokeRect(-s * .026, -s * .04, s * 1.052, s * 1.08)
    // The backing's lower rail and two bindings belong to the travelling calendar only.
    ctx.fillStyle = ink
    ctx.fillRect(-s * .026, s * 1.015, s * 1.052, s * .025)
    this.sheet(ctx, index, progress, true)
    for (const pin of [.18, .82]) {
      ctx.fillStyle = ground
      ctx.fillRect(s * (pin - .013), -s * .04, s * .026, s * .085)
      ctx.strokeStyle = ink; ctx.lineWidth = s * .009
      ctx.strokeRect(s * (pin - .013), -s * .04, s * .026, s * .085)
    }
    ctx.restore()
  }

  private outline(ctx: CanvasRenderingContext2D, size: number, torn: number) {
    ctx.beginPath()
    ctx.moveTo(0, 0)
    for (let tooth = 1; tooth <= 24; tooth++) ctx.lineTo(size * tooth / 24, tooth % 2 * size * .013 * torn)
    ctx.lineTo(size, size); ctx.lineTo(0, size); ctx.closePath()
  }

  private sheet(ctx: CanvasRenderingContext2D, index: number, progress: number, atOrigin = false, torn = 0) {
    const slot = calendarSlot(this.layout, index)!, page = calendarPage(this.layout, index)!
    const s = slot.size, header = s * .19, pad = s * .055
    const cellW = (s - pad * 2) / 7, cellH = (s - header - pad * 1.65) / 5
    const { ink, ground, mark, font } = this.colors
    ctx.save()
    if (!atOrigin) ctx.translate(slot.x, slot.y)
    this.outline(ctx, s, torn)
    ctx.fillStyle = ground; ctx.fill()
    ctx.save(); ctx.clip()
    ctx.fillStyle = ink; ctx.fillRect(0, 0, s, header)
    ctx.textAlign = 'left'; ctx.textBaseline = 'middle'
    ctx.font = `700 ${s * .071}px ${font}`
    ctx.fillStyle = ground
    ctx.fillText(page.name.toUpperCase(), pad, header * .55)
    const circled = (page.completeDays + page.partialDay) * progress
    const digitSize = s * .043
    ctx.font = `500 ${digitSize}px ${font}`
    ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic'
    for (let day = 0; day < page.days; day++) {
      const x = pad + day % 7 * cellW, y = header + pad * .7 + Math.floor(day / 7) * cellH
      ctx.strokeStyle = ink; ctx.globalAlpha = .28; ctx.lineWidth = s * .003
      ctx.strokeRect(x, y, cellW, cellH)
      ctx.globalAlpha = 1
      ctx.fillStyle = ink
      const cx = x + cellW / 2, cy = y + cellH / 2
      const label = String(day + 1), bounds = ctx.measureText(label)
      // Center the visible glyphs, including asymmetric single digits, on the circle.
      const left = bounds.actualBoundingBoxLeft ?? 0, right = bounds.actualBoundingBoxRight ?? bounds.width
      const ascent = bounds.actualBoundingBoxAscent ?? digitSize * .7, descent = bounds.actualBoundingBoxDescent ?? 0
      ctx.fillText(label, cx + (left - right) / 2, cy + (ascent - descent) / 2)
      const share = clamp(circled - day)
      if (!share) continue
      // A partial final day is an open arc; a complete circle always means 12 hours.
      ctx.strokeStyle = mark; ctx.lineWidth = s * .008; ctx.lineCap = 'round'
      ctx.beginPath()
      ctx.arc(cx, cy, Math.min(cellW, cellH) * .37, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * share)
      ctx.stroke()
    }
    ctx.restore()
    this.outline(ctx, s, torn)
    ctx.strokeStyle = ink; ctx.lineWidth = s * .008; ctx.stroke()
    ctx.restore()
  }

  private paintDense(ctx: CanvasRenderingContext2D) {
    // At subpixel cell sizes, occupied row bands preserve the exact row-major extent
    // without iterating over unbounded input. The caption retains the precise counts.
    const first = calendarSlot(this.layout, 0)!, next = calendarSlot(this.layout, 1)!
    const pitch = next.x - first.x, rows = Math.floor(this.layout.count / this.layout.side)
    const remaining = this.layout.count % this.layout.side
    ctx.fillStyle = this.colors.ink; ctx.globalAlpha = .7
    if (rows) ctx.fillRect(first.x, first.y, (this.layout.side - 1) * pitch + first.size, rows * pitch - (pitch - first.size))
    if (remaining) ctx.fillRect(first.x, first.y + rows * pitch, (remaining - 1) * pitch + first.size, first.size)
    ctx.globalAlpha = 1
  }
}
