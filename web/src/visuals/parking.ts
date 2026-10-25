import { parkingDelay, parkingDuration, parkingPose, parkingStream, parkingSlot } from './parking-layout'
import type { ParkingLayout, ParkingPose, ParkingStream } from './parking-layout'

// Parked cars and bay markings live on one retained bitmap. Only arriving cars are
// repainted each frame, so a vote always remains one car even beyond the old 400-mark cap.
export class ParkingPainter {
  private canvas: HTMLCanvasElement
  private layout: ParkingLayout
  private ctx: CanvasRenderingContext2D | null = null
  private layer: HTMLCanvasElement | null = null
  private observer: ResizeObserver | null = null
  private matrix: [number, number, number, number, number, number] = [1, 0, 0, 1, 0, 0]
  private colors = { ink: '#1f2133', paper: '#ebdfc7', car: '#c4714a' }
  private state: 'idle' | 'running' | 'done'
  private frame = 0
  private start = -1
  private elapsed = 0
  private parked = 0
  private streams: ParkingStream[]
  private nextInStream: number[] = []
  private driving = new Set<number>()
  private sprites: HTMLCanvasElement[] = []

  constructor(canvas: HTMLCanvasElement, layout: ParkingLayout, animate: boolean) {
    this.canvas = canvas
    this.layout = layout
    this.streams = Array.from({ length: layout.count ? 2 * Math.ceil(layout.count / layout.columns) : 0 },
      (_, index) => parkingStream(layout, index)).filter((stream): stream is ParkingStream => stream !== null)
    this.state = animate && layout.count > 0 ? 'idle' : 'done'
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
  // Offscreen, unseen slides stay ready for their first entrance.
  settle() { if (this.state === 'running') this.finish() }
  dispose() {
    cancelAnimationFrame(this.frame)
    this.observer?.disconnect()
    document.removeEventListener('visibilitychange', this.visibility)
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
    this.elapsed = now - this.start
    if (this.elapsed >= parkingDuration(this.layout.count)) return this.finish()
    this.paint(this.elapsed)
    if (this.parked === this.layout.count) { this.state = 'done'; return }
    this.frame = requestAnimationFrame(this.tick)
  }

  private resize() {
    const width = this.canvas.parentElement?.clientWidth ?? 0, height = this.canvas.parentElement?.clientHeight ?? 0
    if (!width || !height) return
    const ratio = Math.min(window.devicePixelRatio || 1, 2)
    const w = Math.round(width * ratio), h = Math.round(height * ratio)
    if (this.ctx && this.canvas.width === w && this.canvas.height === h) return
    this.canvas.width = w; this.canvas.height = h
    this.ctx ??= this.canvas.getContext('2d')
    if (!this.ctx) return
    const style = getComputedStyle(this.canvas)
    this.colors = { ink: style.getPropertyValue('--ink').trim() || '#1f2133',
      paper: style.getPropertyValue('--ground').trim() || '#ebdfc7',
      car: style.getPropertyValue('--parking-car').trim() || '#c4714a' }
    const scale = Math.max(.001, Math.min((w - 36 * ratio) / this.layout.width, (h - 32 * ratio) / this.layout.height, 3.2 * ratio))
    this.matrix = [scale, 0, 0, scale, (w - this.layout.width * scale) / 2, (h - this.layout.height * scale) / 2]
    this.layer ??= document.createElement('canvas')
    this.layer.width = w; this.layer.height = h
    this.sprites = [this.colors.car, this.colors.paper, '#d4ad5b'].map((color) => this.carSprite(color))
    this.parked = 0
    this.driving.clear()
    this.nextInStream = this.streams.map((stream) => stream.first)
    const layer = this.layer.getContext('2d')
    if (layer) { layer.setTransform(...this.matrix); this.lot(layer) }
    this.paint(this.state === 'done' ? Infinity : this.elapsed)
  }

  private lot(ctx: CanvasRenderingContext2D) {
    const l = this.layout
    ctx.fillStyle = this.colors.ink
    ctx.fillRect(0, 0, l.width, l.height)
    ctx.strokeStyle = this.colors.paper
    ctx.lineWidth = 1.2
    ctx.globalAlpha = .72
    ctx.beginPath()
    // A three-sided bay stays open toward the driving aisle.
    for (let i = 0; i < l.count; i++) {
      const s = parkingSlot(l, i)!, x = s.x - s.width / 2, end = s.y + s.direction * s.height / 2, open = s.y - s.direction * s.height / 2
      ctx.moveTo(x, open); ctx.lineTo(x, end); ctx.lineTo(x + s.width, end); ctx.lineTo(x + s.width, open)
    }
    ctx.stroke()
    ctx.globalAlpha = 1
    // Both entrances have an upper and lower lane, each serving its half of the bays.
    for (const { first, fromRight } of this.streams) {
      const s = parkingSlot(l, first)!
      const x = fromRight ? l.width - l.padding - l.access * .35 : l.padding + l.access * .35
      const y = s.aisleY + s.direction * l.aisle / 4, size = Math.min(7, l.aisle * .14), direction = fromRight ? -1 : 1
      ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + direction * size * 1.8, y)
      ctx.moveTo(x + direction * size, y - size * .55); ctx.lineTo(x + direction * size * 1.8, y); ctx.lineTo(x + direction * size, y + size * .55)
      ctx.stroke()
    }
  }

  private carSprite(color: string) {
    const sprite = document.createElement('canvas')
    sprite.width = 60; sprite.height = 100
    const ctx = sprite.getContext('2d')
    if (!ctx) return sprite
    ctx.fillStyle = this.colors.paper
    for (const x of [5, 49]) for (const y of [18, 66]) ctx.fillRect(x, y, 6, 17)
    ctx.fillStyle = color
    ctx.beginPath(); ctx.roundRect(10, 3, 40, 94, 10); ctx.fill()
    ctx.fillStyle = this.colors.ink
    ctx.beginPath(); ctx.moveTo(16, 26); ctx.lineTo(44, 26); ctx.lineTo(41, 40); ctx.lineTo(19, 40); ctx.closePath(); ctx.fill()
    ctx.fillRect(18, 70, 24, 12)
    ctx.fillStyle = this.colors.paper
    ctx.fillRect(15, 9, 8, 4); ctx.fillRect(37, 9, 8, 4)
    return sprite
  }
  private car(ctx: CanvasRenderingContext2D, index: number, x: number, y: number, angle: number) {
    const slot = parkingSlot(this.layout, index)!
    const width = slot.width * .68, height = Math.min(slot.height * .78, width * 100 / 60)
    ctx.save(); ctx.translate(x, y); ctx.rotate(angle)
    ctx.drawImage(this.sprites[index % this.sprites.length], -width / 2, -height / 2, width, height)
    ctx.restore()
  }
  private paint(time: number) {
    const ctx = this.ctx, layer = this.layer?.getContext('2d')
    if (!ctx || !layer) return
    const count = this.layout.count
    layer.setTransform(...this.matrix)
    const moving: { index: number; pose: ParkingPose }[] = []
    if (time === Infinity) {
      for (let index = 0; index < count; index++) {
        const slot = parkingSlot(this.layout, index)!
        this.car(layer, index, slot.x, slot.y, slot.direction === -1 ? 0 : Math.PI)
      }
      this.parked = count
      this.driving.clear()
    } else {
      // Each half-row fills from the middle outward, so opposing streams never cross.
      for (let index = 0; index < this.streams.length; index++) {
        const queue = this.streams[index]
        while (queue.step * (this.nextInStream[index] - queue.last) <= 0 && parkingDelay(this.layout, this.nextInStream[index]) <= time) {
          this.driving.add(this.nextInStream[index])
          this.nextInStream[index] += queue.step
        }
      }
      for (const index of this.driving) {
        const pose = parkingPose(this.layout, index, time)!
        if (pose.parked) {
          this.car(layer, index, pose.x, pose.y, pose.angle)
          this.driving.delete(index)
          this.parked++
        } else if (pose.visible) moving.push({ index, pose })
      }
    }
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height)
    ctx.drawImage(this.layer!, 0, 0)
    ctx.setTransform(...this.matrix)
    for (const { index, pose } of moving) this.car(ctx, index, pose.x, pose.y, pose.angle)
    this.canvas.dataset.parkedCars = String(this.parked)
    this.canvas.dataset.drivingCars = String(moving.length)
  }
}
