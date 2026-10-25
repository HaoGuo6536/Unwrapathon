import { useEffect, useRef } from 'react'
import { reducedMotion } from '../motion'
import { YARN_BANDS, YARN_SHADE } from '../visuals/yarn'

// The Build page's hero, on one canvas. A ball of yarn steers itself around the space like a
// slither.io head, on smooth, gently curving turns, laying its thread behind it and shrinking
// as it goes until it is fully unwound. A new ball then winds itself up where the first one
// started, reeling the thread back in, and sets off on a new path. Turning is a sum of two
// slow sine waves plus a pull back from the edges, so the path stays smooth and overlaps
// freely. No blur; frames run only while the hero is on screen and the tab is visible.
const SPEED = 0.2        // box heights per second
const RUN = 13           // seconds to unwind one ball
const HOLD = 0.5         // seconds between unwinding and rewinding
const REWIND = 2.4       // seconds to wind a new ball and reel the thread in
const START = { x: 0.62, y: 0.26 }
const TAU = Math.PI * 2
const easeInOut = (t: number) => t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2
const easeOut = (t: number) => 1 - (1 - t) ** 3
const angleTo = (from: number, to: number) => Math.atan2(Math.sin(to - from), Math.cos(to - from))

interface Run { points: number[]; x: number; y: number; heading: number; travelled: number; spin: number; waves: number[] }

export function YarnHero() {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = ref.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx || typeof Path2D !== 'function') return
    const bands = YARN_BANDS.map((d) => new Path2D(d)), shade = new Path2D(YARN_SHADE)
    let width = 0, height = 0, ratio = 1, radius = 0, length = 0, speed = 0
    let colors = { yarn: '#d9774f', deep: '#9d4a2b', shade: '#1d1e30' }
    let run: Run = newRun(), phase: 'travel' | 'hold' | 'rewind' = 'travel', clock = 0
    let frame = 0, previous = -1, visible = true, disposed = false

    function newRun(): Run {
      return { points: [], x: 0, y: 0, heading: 0, travelled: 0, spin: 0,
        waves: [Math.random() * TAU, Math.random() * TAU, 0.8 + Math.random() * 0.4, 2 + Math.random() * 0.6] }
    }
    function begin() {
      run = newRun()
      run.x = START.x * width; run.y = START.y * height
      // Set off down and to the left, into the open space, with a little variety.
      run.heading = Math.PI * (0.62 + Math.random() * 0.3)
      run.points = [run.x, run.y]
      phase = 'travel'; clock = 0
    }
    function resize() {
      const w = canvas!.clientWidth, h = canvas!.clientHeight
      if (!w || !h) return
      ratio = Math.min(window.devicePixelRatio || 1, 2)
      canvas!.width = Math.round(w * ratio); canvas!.height = Math.round(h * ratio)
      width = w; height = h
      radius = Math.min(w, h) * 0.12
      speed = SPEED * h
      length = speed * RUN
      const style = getComputedStyle(canvas!)
      colors = { yarn: style.getPropertyValue('--yarn').trim() || colors.yarn, deep: style.getPropertyValue('--yarn-deep').trim() || colors.deep, shade: style.getPropertyValue('--navy').trim() || colors.shade }
      begin()
      if (reducedMotion()) {
        // A still: the ball part-way through its first run.
        while (run.travelled < length * 0.55) step(1 / 60)
        draw()
      }
    }
    // The ball loses size as its thread pays out, faster near the end, like a real ball.
    const ballRadius = () => radius * Math.max(0, 1 - run.travelled / length) ** 0.55
    // Advance the head: two slow waves turn it, and the edges turn it back toward the middle.
    function step(dt: number) {
      const t = run.travelled / speed, [a, b, f1, f2] = run.waves
      let turn = 1.15 * Math.sin(f1 * t + a) + 0.55 * Math.sin(f2 * t + b)
      const r = ballRadius(), margin = r + Math.min(width, height) * 0.1
      const edge = Math.min(run.x - margin, width - margin - run.x, run.y - margin, height - margin - run.y)
      if (edge < margin) {
        const pull = Math.min(1, (margin - edge) / margin)
        turn = turn * (1 - pull) + angleTo(run.heading, Math.atan2(height / 2 - run.y, width / 2 - run.x)) * 4 * pull
      }
      run.heading += Math.max(-3, Math.min(3, turn)) * dt
      const distance = speed * dt
      run.x += Math.cos(run.heading) * distance; run.y += Math.sin(run.heading) * distance
      run.travelled += distance
      run.spin += distance / Math.max(r, 4)
      const last = run.points.length
      if (Math.hypot(run.x - run.points[last - 2], run.y - run.points[last - 1]) >= 2) run.points.push(run.x, run.y)
    }
    function trail(upTo: number) {
      const points = run.points, end = Math.min(points.length, Math.max(2, Math.round(upTo / 2) * 2))
      if (end < 4) return
      ctx!.beginPath()
      ctx!.moveTo(points[0], points[1])
      // Midpoint quadratics through the samples keep the thread smooth at every scale.
      for (let i = 2; i < end - 2; i += 2) ctx!.quadraticCurveTo(points[i], points[i + 1], (points[i] + points[i + 2]) / 2, (points[i + 1] + points[i + 3]) / 2)
      ctx!.lineTo(points[end - 2], points[end - 1])
      ctx!.lineWidth = Math.max(3, radius * 0.06)
      ctx!.lineCap = 'round'; ctx!.lineJoin = 'round'
      ctx!.strokeStyle = colors.yarn
      ctx!.stroke()
    }
    function ball(x: number, y: number, r: number, spin: number) {
      if (r < 0.5) return
      ctx!.save()
      ctx!.translate(x, y); ctx!.scale(r, r)
      ctx!.beginPath(); ctx!.arc(0, 0, 1, 0, TAU)
      ctx!.fillStyle = colors.yarn; ctx!.fill()
      ctx!.clip()
      ctx!.save(); ctx!.rotate(spin)
      ctx!.lineCap = 'round'
      for (const band of bands) {
        ctx!.strokeStyle = colors.yarn; ctx!.lineWidth = 0.21; ctx!.stroke(band)
        ctx!.strokeStyle = colors.deep; ctx!.lineWidth = 0.06; ctx!.stroke(band)
      }
      ctx!.restore()
      ctx!.globalAlpha = 0.24; ctx!.fillStyle = colors.shade; ctx!.fill(shade)
      ctx!.restore()
    }
    function draw() {
      ctx!.setTransform(ratio, 0, 0, ratio, 0, 0)
      ctx!.clearRect(0, 0, width, height)
      if (phase === 'rewind') {
        // The new ball winds itself up at the start while the thread reels back toward it.
        const t = Math.min(1, clock / REWIND)
        trail(run.points.length * (1 - easeInOut(t)))
        ball(START.x * width, START.y * height, radius * easeOut(t), -t * 7)
      } else {
        trail(run.points.length)
        ball(run.x, run.y, ballRadius(), run.spin)
      }
    }
    function tick(now: number) {
      frame = 0
      if (disposed || !visible || document.hidden) { previous = -1; return }
      const dt = previous < 0 ? 0 : Math.min(0.05, (now - previous) / 1000)
      previous = now
      if (phase === 'travel') {
        step(dt)
        if (run.travelled >= length) { phase = 'hold'; clock = 0 }
      } else {
        clock += dt
        if (phase === 'hold' && clock >= HOLD) { phase = 'rewind'; clock = 0 }
        else if (phase === 'rewind' && clock >= REWIND) begin()
      }
      draw()
      frame = requestAnimationFrame(tick)
    }
    const wake = () => { if (!frame && visible && !document.hidden && !reducedMotion() && width) frame = requestAnimationFrame(tick) }

    const resizer = typeof ResizeObserver === 'function' ? new ResizeObserver(() => { resize(); wake() }) : null
    resizer?.observe(canvas)
    const watcher = typeof IntersectionObserver === 'function' ? new IntersectionObserver((entries) => { visible = entries.some((entry) => entry.isIntersecting); wake() }) : null
    watcher?.observe(canvas)
    document.addEventListener('visibilitychange', wake)
    resize(); wake()
    return () => { disposed = true; cancelAnimationFrame(frame); resizer?.disconnect(); watcher?.disconnect(); document.removeEventListener('visibilitychange', wake) }
  }, [])
  return <div className="yarn-hero" aria-hidden="true"><canvas ref={ref} /></div>
}
