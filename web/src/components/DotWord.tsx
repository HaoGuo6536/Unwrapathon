import { useEffect, useRef } from 'react'
import { canAnimate } from '../motion'

// A word drawn as a grid of small dots in the display face. Every few seconds the dots leave
// their places in random order and travel to random places in the next word, so one word
// reorganises itself into the next. One canvas, one fill per frame, and frames run only
// during a change; reduced motion and test DOMs show the first word, still.
const HOLD = 2600, MOVE = 760, SPREAD = 420
const easeInOut = (t: number) => t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2

type Dot = [number, number]

function sample(word: string, width: number, height: number, font: (size: number) => string, size: number): { dots: Dot[]; step: number } {
  const canvas = document.createElement('canvas')
  canvas.width = Math.max(1, Math.round(width)); canvas.height = Math.max(1, Math.round(height))
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  if (!ctx) return { dots: [], step: 1 }
  // Shrink the word until it fits the line, leaving a dot's width either side for side bearings.
  const pad = Math.max(3, Math.round(size / 20))
  let fit = size
  ctx.font = font(fit)
  const measured = ctx.measureText(word).width
  if (measured > width - 2 * pad) { fit = size * (width - 2 * pad) / measured; ctx.font = font(fit) }
  const metrics = ctx.measureText(word)
  const ascent = metrics.actualBoundingBoxAscent, descent = metrics.actualBoundingBoxDescent
  ctx.fillStyle = '#000'
  ctx.textBaseline = 'alphabetic'
  ctx.fillText(word, pad, (height + ascent - descent) / 2)
  const step = Math.max(3, Math.round(fit / 20))
  const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height)
  const dots: Dot[] = []
  for (let y = step / 2; y < canvas.height; y += step) {
    for (let x = step / 2; x < canvas.width; x += step) {
      if (data[(Math.floor(y) * canvas.width + Math.floor(x)) * 4 + 3] > 110) dots.push([x, y])
    }
  }
  return { dots, step }
}

function shuffle<T>(items: T[]): T[] {
  for (let i = items.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [items[i], items[j]] = [items[j], items[i]] }
  return items
}

export function DotWord({ words }: { words: string[] }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = ref.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx || !words.length) return
    const animate = canAnimate()
    let index = 0, frame = 0, timer: ReturnType<typeof setTimeout> | undefined, disposed = false
    let shapes: { dots: Dot[]; step: number }[] = []
    let current: Dot[] = [], radius = 1, color = '#fff'
    // Moving dots: from, to and each one's own start delay.
    let moves: { from: Dot; to: Dot; delay: number }[] = [], started = 0

    const paint = (dots: Dot[]) => {
      const ratio = canvas.width / Math.max(1, canvas.clientWidth)
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
      ctx.clearRect(0, 0, canvas.clientWidth, canvas.clientHeight)
      const path = new Path2D()
      for (const [x, y] of dots) { path.moveTo(x + radius, y); path.arc(x, y, radius, 0, Math.PI * 2) }
      ctx.fillStyle = color
      ctx.fill(path)
    }
    const layout = () => {
      const width = canvas.clientWidth, height = canvas.clientHeight
      if (!width || !height) return
      const ratio = Math.min(window.devicePixelRatio || 1, 2)
      canvas.width = Math.round(width * ratio); canvas.height = Math.round(height * ratio)
      const style = getComputedStyle(canvas)
      color = style.color
      const size = parseFloat(style.fontSize) || 64
      const family = style.fontFamily, weight = style.fontWeight
      shapes = words.map((word) => sample(word.toUpperCase(), width, height, (px) => `${weight} ${px}px ${family}`, size))
      radius = shapes[index].step * 0.36
      cancelAnimationFrame(frame); moves = []
      current = shapes[index].dots
      paint(current)
    }
    const tick = (now: number) => {
      if (disposed) return
      if (!started) started = now
      const elapsed = now - started
      let done = true
      const dots = moves.map(({ from, to, delay }) => {
        const t = Math.max(0, Math.min(1, (elapsed - delay) / MOVE))
        if (t < 1) done = false
        const e = easeInOut(t)
        return [from[0] + (to[0] - from[0]) * e, from[1] + (to[1] - from[1]) * e] as Dot
      })
      paint(dots)
      if (done) { current = shapes[index].dots; paint(current); moves = []; schedule() }
      else frame = requestAnimationFrame(tick)
    }
    const change = () => {
      if (disposed) return
      if (document.hidden || !shapes.length) return schedule()
      index = (index + 1) % words.length
      const target = shapes[index].dots, from = current.length ? current : target
      // Pair every target with a random source, so the dots land in random order; when the
      // words differ in size, sources are reused or doubled up on the same target.
      const count = Math.max(from.length, target.length)
      const sources = shuffle(Array.from({ length: count }, (_, i) => from[i % from.length]))
      const targets = shuffle(Array.from({ length: count }, (_, i) => target[i % target.length]))
      moves = sources.map((source, i) => ({ from: source, to: targets[i], delay: Math.random() * SPREAD }))
      started = 0
      frame = requestAnimationFrame(tick)
    }
    const schedule = () => { if (animate && words.length > 1) timer = setTimeout(change, HOLD) }

    let observer: ResizeObserver | null = null
    void document.fonts?.ready.then(() => {
      if (disposed) return
      layout()
      schedule()
      if (typeof ResizeObserver === 'function') {
        let last = canvas.clientWidth
        observer = new ResizeObserver(() => { if (canvas.clientWidth !== last) { last = canvas.clientWidth; layout() } })
        observer.observe(canvas)
      }
    })
    return () => { disposed = true; cancelAnimationFrame(frame); clearTimeout(timer); observer?.disconnect() }
  }, [words])
  return <canvas ref={ref} className="dot-word" aria-hidden="true" />
}
