import {
  AmbientLight, BufferGeometry, DirectionalLight, DoubleSide, LineBasicMaterial, LineSegments, Mesh,
  MeshStandardMaterial, NoToneMapping, Object3D, OrthographicCamera, Scene, SRGBColorSpace, Vector3, WebGLRenderer,
} from 'three'
import { markGeometry, sortedEdges } from './markModel'

// Scroll flight: the solid 3D mark flies along a thin divider strip, rolling about its
// direction of travel and leaving a dense trail of wireframe copies that each draw in from
// ribbon to ring. The picture depends only on scroll progress, so scrolling back plays it in
// reverse, and nothing renders unless that progress changes. Rebuilt from the Hedron³ site's
// loadLogoFlight() as described by its author; wide strips only, since this UI's dividers
// are always wider than they are tall.
const MARK_FILL = 0.72 // mark height as a share of strip thickness
// Hedron uses .2; this mark is a ring, so its copies stack into a solid coil at that pitch.
const SPACING = 0.3 // gap between copies, in mark lengths
const MAX_COPIES = 180
const ROLL_EVERY = 4 // one full roll per this many mark lengths
const DRAW_OVER = 0.6 // mark lengths of travel for one copy to finish drawing
const CORAL = 0xf6524a

const clamp01 = (value: number) => Math.min(1, Math.max(0, value))

// Progress is 0 while the strip is about 60% visible at the bottom of the screen (or at the
// top of the page if it starts in view) and reaches 1 near the upper third, over ≥ 200px.
export function defaultMeasure(band: HTMLElement): number {
  const rect = band.getBoundingClientRect()
  const top = rect.top + window.scrollY
  const from = Math.max(0, top - (window.innerHeight - rect.height * 0.6))
  const to = Math.max(top - window.innerHeight * 0.35, from + 200)
  return clamp01((window.scrollY - from) / (to - from))
}

export function initLogoFlight(band: HTMLElement, { measure = defaultMeasure } = {}): () => void {
  const canvas = band.querySelector('canvas')
  if (!canvas) throw new Error('logo flight needs a canvas')
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true })
  renderer.outputColorSpace = SRGBColorSpace
  renderer.toneMapping = NoToneMapping
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.7))

  const scene = new Scene()
  const camera = new OrthographicCamera(0, 1, 1, -1, 0.1, 100)
  scene.add(new AmbientLight(0xffffff, 1.8))
  const sun = new DirectionalLight(0xffffff, 2.4)
  sun.position.set(-3, 4, 5)
  scene.add(sun)

  const geometry = markGeometry()
  const rawSize = geometry.boundingBox!.getSize(new Vector3())
  const solidMaterial = new MeshStandardMaterial({ color: CORAL, metalness: 0.18, roughness: 0.62, flatShading: true, side: DoubleSide })
  const solid = new Mesh(geometry, solidMaterial)
  solid.rotation.order = 'ZXY'
  scene.add(solid)
  const segments = sortedEdges(geometry)
  const segmentCount = segments.count / 2
  const lineMaterial = new LineBasicMaterial({ color: CORAL, transparent: true, opacity: 0.38 })
  let stamps: LineSegments[] = []

  let length = 0, thickness = 0, start = 0, travel = 1, count = 2, roll = 0, drawSpan = 1
  const place = (object: Object3D, along: number, depth: number) => object.position.set(along, 0, depth)

  function layout() {
    length = band.clientWidth
    thickness = band.clientHeight
    if (!length || !thickness) return false
    renderer.setSize(length, thickness, false)
    camera.left = 0; camera.right = length
    camera.top = thickness / 2; camera.bottom = -thickness / 2
    camera.near = 0.1; camera.far = thickness * 10
    camera.position.set(0, 0, thickness * 4)
    camera.updateProjectionMatrix()
    const scale = thickness * MARK_FILL / rawSize.y
    const markLength = rawSize.x * scale
    start = markLength / 2
    travel = Math.max(length - markLength, markLength)
    count = Math.min(MAX_COPIES, Math.max(2, Math.round(travel / (markLength * SPACING))))
    // Whole turns only, so the mark starts and ends face-on.
    roll = 2 * Math.PI * Math.max(1, Math.round(travel / (markLength * ROLL_EVERY)))
    drawSpan = markLength * DRAW_OVER / travel
    solid.scale.setScalar(scale)
    for (const stamp of stamps) { scene.remove(stamp); stamp.geometry.dispose() }
    stamps = Array.from({ length: count }, (_, i) => {
      const stampGeometry = new BufferGeometry()
      stampGeometry.setAttribute('position', segments)
      const stamp = new LineSegments(stampGeometry, lineMaterial)
      stamp.rotation.order = 'ZXY'
      stamp.rotation.x = roll * i / count
      stamp.scale.setScalar(scale)
      // One thickness behind the solid, so the trail never crosses in front of it.
      place(stamp, start + travel * i / count, -thickness)
      scene.add(stamp)
      return stamp
    })
    return true
  }

  function draw(progress: number) {
    place(solid, start + travel * progress, 0)
    solid.rotation.x = roll * progress
    stamps.forEach((stamp, i) => {
      const drawn = Math.round(clamp01((progress - i / count) / drawSpan) * segmentCount)
      stamp.geometry.setDrawRange(0, drawn * 2)
      stamp.visible = drawn > 0
    })
    renderer.render(scene, camera)
  }

  const still = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
  let current = still ? 1 : measure(band), target = current, frame = 0, last = 0, ready = layout()
  if (ready) draw(current)

  // Smoothing: ease toward the measured progress; the loop stops once it has caught up.
  function tick(now: number) {
    const dt = last ? Math.min(0.1, (now - last) / 1000) : 1 / 60
    last = now
    current += (target - current) * (1 - Math.exp(-14 * dt))
    if (Math.abs(target - current) < 0.0004) current = target
    if (ready) draw(current)
    frame = current === target ? 0 : requestAnimationFrame(tick)
    if (!frame) last = 0
  }
  function onScroll() {
    if (still) return
    target = measure(band)
    if (!frame && target !== current) frame = requestAnimationFrame(tick)
  }
  const resize = new ResizeObserver(() => {
    ready = layout()
    target = still ? 1 : measure(band)
    current = target
    if (ready) draw(current)
  })
  resize.observe(band)
  function onLost(event: Event) { event.preventDefault(); cancelAnimationFrame(frame); frame = 0 }
  function onRestored() { ready = layout(); if (ready) draw(current) }
  canvas.addEventListener('webglcontextlost', onLost)
  canvas.addEventListener('webglcontextrestored', onRestored)
  window.addEventListener('scroll', onScroll, { passive: true })

  return () => {
    cancelAnimationFrame(frame)
    window.removeEventListener('scroll', onScroll)
    canvas.removeEventListener('webglcontextlost', onLost)
    canvas.removeEventListener('webglcontextrestored', onRestored)
    resize.disconnect()
    for (const stamp of stamps) stamp.geometry.dispose()
    geometry.dispose(); solidMaterial.dispose(); lineMaterial.dispose()
    renderer.dispose()
  }
}
