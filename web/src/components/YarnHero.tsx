import { useEffect, useRef } from 'react'
import { reducedMotion } from '../motion'
import { YARN_BANDS, YARN_SHADE } from '../visuals/yarn'
import { follow, grabs, inside, settle } from '../visuals/yarn-hand'

// The Build page's hero, on one canvas. A ball of yarn rolls round and round in ovals, each oval
// slowly turning and drifting across the space, so the thread it lays loops like a spirograph
// (user brief, 2026-10-24: circles and ovals, not random directions). Its thread peels off the ball's side edge,
// tangent to it, and the ball spins at exactly the rate that pays the thread out, so the yarn
// visibly unwinds from the edge. The ball keeps most of its size for most of the run (its
// thread is its volume) and only collapses at the end. A new ball then appears where the old
// one started, rolls along the laid thread winding it up and growing, and arrives full at
// the end, where it sets off on a new oval. Each oval's centre drifts toward an aim point kept
// far enough inside the box that the whole oval fits. No blur; frames run only while the hero
// is on screen and the tab visible.
// While it travels the ball can be picked up and dragged: it follows the hand on a short leash
// (yarn-hand.ts), still unwinding as it rolls, and when let go it carries on from where and
// how fast it was going, on a new oval that leaves along the throw, easing back to its pace.
const SPEED = 0.17       // box heights per second while unwinding
const RUN = 20           // seconds to unwind one ball
const HOLD = 0.6         // seconds between unwinding and picking up
const PICKUP = 9         // seconds to wind the thread back up
const DRIFT = 0.1        // the oval's centre moves at this share of the ball's speed
const PRECESS = 0.12     // radians per second the oval itself turns
const START = { x: 0.62, y: 0.26 }
const TAU = Math.PI * 2
const easeInOut = (t: number) => t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2

// One laid thread: points where it left the ball's edge, the heading there, and arc length.
interface Thread { xs: number[]; ys: number[]; headings: number[]; lengths: number[] }

export function YarnHero() {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = ref.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx || typeof Path2D !== 'function') return
    const bands = YARN_BANDS.map((d) => new Path2D(d)), shade = new Path2D(YARN_SHADE)
    let width = 0, height = 0, ratio = 1, radius = 0, length = 0, speed = 0, line = 3
    let colors = { yarn: '#d9774f', deep: '#9d4a2b', shade: '#1d1e30' }
    let phase: 'travel' | 'hold' | 'pickup' = 'travel', clock = 0
    // The head: centre, heading, distance unwound and spin. It rides an oval with half-axes
    // a and b, turned by tilt, at angle psi (sense +1 or -1) round a centre (cx, cy) that
    // drifts toward aim.
    let x = 0, y = 0, heading = 0, travelled = 0, spin = 0
    let cx = 0, cy = 0, a = 1, b = 1, tilt = 0, psi = 0, sense = 1, aim = [0, 0]
    let thread: Thread = { xs: [], ys: [], headings: [], lengths: [] }
    let frame = 0, previous = -1, visible = true, disposed = false
    // The pace it rolls at (cruising is `speed`), and the hand holding it, if any.
    // `course` is the way the hand last moved it, which a released ball sets off along.
    let pace = 0, held: number | null = null, hand: [number, number] = [0, 0], course = 0

    // Real yarn: the thread is the ball's volume, so the radius goes with the cube root.
    const unwinding = () => radius * Math.max(0, 1 - travelled / length) ** (1 / 3)
    const winding = (wound: number) => radius * Math.max(0.12, Math.min(1, wound / length) ** (1 / 3))

    // Where an oval's centre may go: the whole oval, and the full-size ball that later winds
    // the thread up beside it, stay inside the box.
    function room(reach: number) {
      const inset = 2 * radius + line + 4 + reach
      const span = (low: number, high: number) => low <= high ? [low, high] : [(low + high) / 2, (low + high) / 2]
      return [span(inset, width - inset), span(inset, height - inset)]
    }
    const ovalPoint = (angle: number) => {
      const ex = a * Math.cos(angle), ey = b * Math.sin(angle)
      return [ex * Math.cos(tilt) - ey * Math.sin(tilt), ex * Math.sin(tilt) + ey * Math.cos(tilt)]
    }
    function setOff(fromX: number, fromY: number, towards: number) {
      x = fromX; y = fromY; heading = towards; travelled = 0; spin = 0; pace = speed
      fit(fromX, fromY, towards)
      thread = { xs: [], ys: [], headings: [], lengths: [] }
      lay(unwinding())
      phase = 'travel'; clock = 0
    }
    // A new oval through (fromX, fromY) whose tangent there points `towards`. Of a few tries,
    // keep the one whose centre needs the least moving to fit inside the box.
    function fit(fromX: number, fromY: number, towards: number) {
      // The tightest turn, b * b / a, stays above 1.5 ball radii so the laid thread never kinks.
      const size = Math.min(width, height)
      let best = Infinity
      for (let attempt = 0; attempt < 24; attempt++) {
        const ta = size * (0.24 + Math.random() * 0.08), tb = Math.max(ta * (0.62 + Math.random() * 0.2), Math.sqrt(1.5 * radius * ta))
        const tsense = Math.random() < 0.5 ? 1 : -1, tpsi = Math.random() * TAU
        // The oval's own tangent direction at tpsi, then the tilt that turns it onto `towards`.
        const ttilt = towards - Math.atan2(tsense * tb * Math.cos(tpsi), -tsense * ta * Math.sin(tpsi))
        const ex = ta * Math.cos(tpsi), ey = tb * Math.sin(tpsi)
        const tcx = fromX - (ex * Math.cos(ttilt) - ey * Math.sin(ttilt)), tcy = fromY - (ex * Math.sin(ttilt) + ey * Math.cos(ttilt))
        const [[left, right], [top, bottom]] = room(ta)
        const miss = Math.max(0, left - tcx, tcx - right) + Math.max(0, top - tcy, tcy - bottom)
        if (miss < best) { best = miss; [a, b, sense, psi, tilt, cx, cy] = [ta, tb, tsense, tpsi, ttilt, tcx, tcy] }
      }
      retarget()
    }
    function retarget() {
      const [[left, right], [top, bottom]] = room(a)
      aim = [left + Math.random() * (right - left), top + Math.random() * (bottom - top)]
    }
    // The thread leaves the ball on its right-hand side, where the spinning surface moves
    // backward at the ball's own speed, so the laid thread stays still on the ground.
    function lay(r: number) {
      const px = x + Math.cos(heading + Math.PI / 2) * r, py = y + Math.sin(heading + Math.PI / 2) * r
      const n = thread.xs.length
      if (n && Math.hypot(px - thread.xs[n - 1], py - thread.ys[n - 1]) < 2) return
      thread.lengths.push(n ? thread.lengths[n - 1] + Math.hypot(px - thread.xs[n - 1], py - thread.ys[n - 1]) : 0)
      thread.xs.push(px); thread.ys.push(py); thread.headings.push(heading)
    }
    function resize() {
      const w = canvas!.clientWidth, h = canvas!.clientHeight
      if (!w || !h) return
      ratio = Math.min(window.devicePixelRatio || 1, 2)
      canvas!.width = Math.round(w * ratio); canvas!.height = Math.round(h * ratio)
      width = w; height = h
      radius = Math.min(w, h) * 0.09
      line = Math.max(3, radius * 0.06)
      speed = SPEED * h
      length = speed * RUN
      const style = getComputedStyle(canvas!)
      colors = { yarn: style.getPropertyValue('--yarn').trim() || colors.yarn, deep: style.getPropertyValue('--yarn-deep').trim() || colors.deep, shade: style.getPropertyValue('--navy').trim() || colors.shade }
      // Set off down and to the left, into the open space, with a little variety.
      setOff(START.x * w, START.y * h, Math.PI * (0.62 + Math.random() * 0.3))
      if (reducedMotion()) {
        // A still: the ball part-way through its first run.
        while (travelled < length * 0.5) step(1 / 60)
        draw()
      }
    }
    // Advance the head round its oval at its pace (a thrown ball eases back to `speed`), while
    // the oval turns and its centre drifts toward the aim point (a new one once it gets there).
    function step(dt: number) {
      pace = settle(pace, speed, dt)
      const along = Math.hypot(a * Math.sin(psi), b * Math.cos(psi)) || 1
      psi += sense * pace * dt / along
      tilt += PRECESS * dt
      const toAim = Math.hypot(aim[0] - cx, aim[1] - cy), drift = DRIFT * speed * dt
      if (toAim <= drift) retarget()
      else { cx += (aim[0] - cx) / toAim * drift; cy += (aim[1] - cy) / toAim * drift }
      const [ox, oy] = ovalPoint(psi), nx = cx + ox, ny = cy + oy
      if (Math.hypot(nx - x, ny - y) > 1e-6) heading = Math.atan2(ny - y, nx - x)
      // The inset is two full radii: the ball that later winds this thread up arrives full
      // size beside it, and must still fit inside the box.
      roll(nx, ny, 2 * radius + line + 4)
    }
    // A held frame: the hand pulls the ball toward itself and swings its heading round.
    function drag(dt: number) {
      const next = follow({ x, y, heading, pace }, hand, { radius: unwinding(), height }, dt)
      heading = next.heading; pace = next.pace
      if (next.moved) course = Math.atan2(next.y - y, next.x - x)
      roll(next.x, next.y, 2 * radius + line + 4)
    }
    function roll(toX: number, toY: number, inset: number) {
      const fromX = x, fromY = y
      x = inside(toX, inset, width); y = inside(toY, inset, height)
      const distance = Math.hypot(x - fromX, y - fromY)
      travelled = Math.min(length, travelled + distance)
      // Rolling without slipping at the edge: the spin pays out exactly the distance moved.
      spin += distance / Math.max(unwinding(), line)
      lay(unwinding())
    }

    // The thread from sample `from` to the end, smoothed with midpoint quadratics.
    function trail(from: number, startX?: number, startY?: number) {
      const { xs, ys } = thread, n = xs.length
      if (n - from < 2) return
      ctx!.beginPath()
      ctx!.moveTo(startX ?? xs[from], startY ?? ys[from])
      for (let i = from + 1; i < n - 1; i++) ctx!.quadraticCurveTo(xs[i], ys[i], (xs[i] + xs[i + 1]) / 2, (ys[i] + ys[i + 1]) / 2)
      ctx!.lineTo(xs[n - 1], ys[n - 1])
      ctx!.lineWidth = line; ctx!.lineCap = 'round'; ctx!.lineJoin = 'round'
      ctx!.strokeStyle = colors.yarn
      ctx!.stroke()
    }
    // The ball, its bands turned by `turn`; the thread meets it at its rim.
    function ball(cx: number, cy: number, r: number, turn: number) {
      if (r < 0.5) return
      ctx!.save()
      ctx!.translate(cx, cy)
      ctx!.save(); ctx!.scale(r, r)
      ctx!.beginPath(); ctx!.arc(0, 0, 1, 0, TAU)
      ctx!.fillStyle = colors.yarn; ctx!.fill()
      ctx!.clip()
      ctx!.save(); ctx!.rotate(turn)
      ctx!.lineCap = 'round'
      for (const band of bands) {
        ctx!.strokeStyle = colors.yarn; ctx!.lineWidth = 0.21; ctx!.stroke(band)
        ctx!.strokeStyle = colors.deep; ctx!.lineWidth = 0.06; ctx!.stroke(band)
      }
      ctx!.restore()
      ctx!.globalAlpha = 0.24; ctx!.fillStyle = colors.shade; ctx!.fill(shade)
      ctx!.restore()
      ctx!.restore()
    }
    function draw() {
      ctx!.setTransform(ratio, 0, 0, ratio, 0, 0)
      ctx!.clearRect(0, 0, width, height)
      if (phase === 'pickup') {
        // The new ball rides the laid thread from its start, winding it up as it goes.
        const total = thread.lengths[thread.lengths.length - 1] || 0
        const wound = total * easeInOut(Math.min(1, clock / PICKUP))
        let i = 0
        while (i < thread.lengths.length - 1 && thread.lengths[i + 1] <= wound) i++
        const span = (thread.lengths[i + 1] ?? wound) - thread.lengths[i] || 1, f = Math.min(1, (wound - thread.lengths[i]) / span)
        const tx = thread.xs[i] + ((thread.xs[i + 1] ?? thread.xs[i]) - thread.xs[i]) * f
        const ty = thread.ys[i] + ((thread.ys[i + 1] ?? thread.ys[i]) - thread.ys[i]) * f
        const h = thread.headings[i], r = winding(wound * length / Math.max(total, 1))
        // The thread joins the ball on its right-hand side, exactly as it left the old one.
        const cx = tx - Math.cos(h + Math.PI / 2) * r, cy = ty - Math.sin(h + Math.PI / 2) * r
        trail(i + 1, tx, ty)
        ball(cx, cy, r, wound / Math.max(r, line))
      } else {
        trail(0)
        ball(x, y, unwinding(), spin)
      }
    }
    // Reduced motion leaves the ball still unless a hand is moving it.
    const running = () => held !== null || !reducedMotion()
    function tick(now: number) {
      frame = 0
      if (disposed || !visible || document.hidden || !running()) { previous = -1; return }
      const dt = previous < 0 ? 0 : Math.min(0.05, (now - previous) / 1000)
      previous = now
      if (phase === 'travel') {
        if (held !== null) drag(dt); else step(dt)
        // A ball dragged to its end drops from the hand like one that rolled there.
        if (travelled >= length) { phase = 'hold'; clock = 0; release() }
      } else {
        clock += dt
        if (phase === 'hold' && clock >= HOLD) { phase = 'pickup'; clock = 0 }
        else if (phase === 'pickup' && clock >= PICKUP) {
          // Full again at the far end of the thread: set off from there on a new path.
          const n = thread.xs.length - 1, h = thread.headings[n]
          setOff(thread.xs[n] - Math.cos(h + Math.PI / 2) * radius, thread.ys[n] - Math.sin(h + Math.PI / 2) * radius, h)
        }
      }
      draw()
      frame = requestAnimationFrame(tick)
    }
    const wake = () => { if (!frame && visible && !document.hidden && running() && width) frame = requestAnimationFrame(tick) }

    // Only a travelling ball can be picked up; while one winds the thread back up, the hand
    // has nothing to hold.
    const point = (event: PointerEvent): [number, number] => {
      const box = canvas!.getBoundingClientRect()
      return [event.clientX - box.left, event.clientY - box.top]
    }
    const over = (event: PointerEvent) => phase === 'travel' && grabs(...point(event), { x, y }, unwinding())
    function release() {
      if (held === null) return
      if (canvas!.hasPointerCapture?.(held)) canvas!.releasePointerCapture(held)
      held = null
      // A flick ends before the heading has swung round, so the ball sets off the way it was
      // thrown rather than the way it happened to face, on a fresh oval leaving along it.
      heading = course
      fit(x, y, course)
      canvas!.style.cursor = ''
    }
    function onDown(event: PointerEvent) {
      if (held !== null || event.button !== 0 || !over(event)) return
      event.preventDefault()
      held = event.pointerId
      hand = point(event)
      course = heading
      canvas!.setPointerCapture?.(event.pointerId)
      canvas!.style.cursor = 'grabbing'
      wake()
    }
    function onMove(event: PointerEvent) {
      if (held === event.pointerId) hand = point(event)
      else if (held === null) canvas!.style.cursor = over(event) ? 'grab' : ''
    }
    const onUp = (event: PointerEvent) => { if (held === event.pointerId) release() }
    canvas.addEventListener('pointerdown', onDown)
    canvas.addEventListener('pointermove', onMove)
    canvas.addEventListener('pointerup', onUp)
    canvas.addEventListener('pointercancel', onUp)
    canvas.addEventListener('lostpointercapture', onUp)

    const resizer = typeof ResizeObserver === 'function' ? new ResizeObserver(() => { resize(); wake() }) : null
    resizer?.observe(canvas)
    const watcher = typeof IntersectionObserver === 'function' ? new IntersectionObserver((entries) => { visible = entries.some((entry) => entry.isIntersecting); wake() }) : null
    watcher?.observe(canvas)
    document.addEventListener('visibilitychange', wake)
    resize(); wake()
    return () => {
      disposed = true; cancelAnimationFrame(frame); resizer?.disconnect(); watcher?.disconnect(); document.removeEventListener('visibilitychange', wake)
      canvas.removeEventListener('pointerdown', onDown)
      canvas.removeEventListener('pointermove', onMove)
      canvas.removeEventListener('pointerup', onUp)
      canvas.removeEventListener('pointercancel', onUp)
      canvas.removeEventListener('lostpointercapture', onUp)
    }
  }, [])
  return <div className="yarn-hero" aria-hidden="true"><canvas ref={ref} /></div>
}
