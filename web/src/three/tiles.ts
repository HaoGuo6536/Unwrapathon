import {
  Color, InstancedMesh, MeshBasicMaterial, Object3D, OrthographicCamera, PlaneGeometry, Scene, SRGBColorSpace, WebGLRenderer,
} from 'three'

// A field of square tiles, one per review (or per few reviews on very large datasets), drawn
// as one instanced mesh. Each tile eases from `from` to its slot and may later light up.
// Coordinates are CSS pixels with y down. Rendering stops as soon as the sequence settles.
export interface Tile {
  x: number; y: number; color: string
  from?: [number, number] // omitted: the tile grows in place
  delay: number; lit?: string; litAt?: number
}
export interface TileScene { tiles: Tile[]; size: number }
export type TileLayout = (width: number, height: number) => TileScene

const MOVE = 0.7, LIGHT = 0.35
const ease = (value: number) => value >= 1 ? 1 : 1 - 2 ** (-10 * value)
const clamp01 = (value: number) => Math.min(1, Math.max(0, value))

export function mountTiles(host: HTMLElement, build: TileLayout, still: boolean): () => void {
  const canvas = document.createElement('canvas')
  host.append(canvas)
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true })
  renderer.outputColorSpace = SRGBColorSpace
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.7))
  const scene = new Scene()
  const camera = new OrthographicCamera(0, 1, 0, -1, -10, 10)
  const plane = new PlaneGeometry(1, 1)
  const material = new MeshBasicMaterial()
  let mesh: InstancedMesh | null = null
  let layout: TileScene = { tiles: [], size: 0 }
  let colors: { base: Color; lit: Color | null }[] = []
  let end = 0, elapsed = 0, frame = 0, last = 0, started = false
  const dummy = new Object3D(), mixed = new Color()

  function rebuild() {
    const width = host.clientWidth, height = host.clientHeight
    if (!width || !height) return false
    renderer.setSize(width, height, false)
    camera.right = width; camera.bottom = -height
    camera.updateProjectionMatrix()
    layout = build(width, height)
    colors = layout.tiles.map((tile) => ({ base: new Color(tile.color), lit: tile.lit ? new Color(tile.lit) : null }))
    end = Math.max(0, ...layout.tiles.map((tile) => Math.max(tile.delay + MOVE, (tile.litAt ?? 0) + LIGHT)))
    if (mesh?.count !== layout.tiles.length) {
      if (mesh) { scene.remove(mesh); mesh.dispose() }
      mesh = new InstancedMesh(plane, material, Math.max(1, layout.tiles.length))
      mesh.count = layout.tiles.length
      scene.add(mesh)
    }
    return true
  }

  function draw(time: number) {
    if (!mesh) return
    const { size } = layout
    layout.tiles.forEach((tile, i) => {
      const move = ease(clamp01((time - tile.delay) / MOVE))
      const [fromX, fromY] = tile.from ?? [tile.x, tile.y]
      const grow = tile.from ? 1 : move
      dummy.position.set(fromX + (tile.x - fromX) * move + size / 2, -(fromY + (tile.y - fromY) * move + size / 2), 0)
      dummy.scale.set(size * grow, size * grow, 1)
      dummy.updateMatrix()
      mesh!.setMatrixAt(i, dummy.matrix)
      const { base, lit } = colors[i]
      const light = lit && tile.litAt !== undefined ? ease(clamp01((time - tile.litAt) / LIGHT)) : 0
      mesh!.setColorAt(i, light ? mixed.copy(base).lerp(lit!, light) : base)
    })
    mesh.instanceMatrix.needsUpdate = true
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
    renderer.render(scene, camera)
  }

  function tick(now: number) {
    elapsed += last ? Math.min(0.05, (now - last) / 1000) : 0
    last = now
    draw(elapsed)
    frame = elapsed < end ? requestAnimationFrame(tick) : 0
  }
  function play() {
    if (started) return
    started = true
    if (still) { elapsed = end; draw(end) } else frame = requestAnimationFrame(tick)
  }

  let ready = rebuild()
  if (ready && still) play()
  else if (ready) draw(0)
  // Play once the field is on screen; a hidden or offscreen card waits.
  const view = new IntersectionObserver((entries) => { if (entries.some((entry) => entry.isIntersecting) && ready) play() }, { threshold: 0.25 })
  view.observe(host)
  const resize = new ResizeObserver(() => {
    const first = !ready
    ready = rebuild()
    if (ready) draw(started ? elapsed : 0)
    if (first && ready && still) play()
  })
  resize.observe(host)

  return () => {
    cancelAnimationFrame(frame)
    view.disconnect(); resize.disconnect()
    if (mesh) mesh.dispose()
    plane.dispose(); material.dispose(); renderer.dispose()
    canvas.remove()
  }
}

// Grid geometry shared by the layouts: fit `count` square cells into width x height.
export function fitGrid(count: number, width: number, height: number) {
  const cols = Math.max(1, Math.min(count, Math.round(Math.sqrt(count * width / height))))
  const rows = Math.max(1, Math.ceil(count / cols))
  const pitch = Math.min(width / cols, height / rows)
  return { cols, rows, pitch, size: pitch * 0.8, left: (width - cols * pitch) / 2, top: (height - rows * pitch) / 2 }
}

// Scale group counts down to at most `cap` tiles, keeping their proportions (largest remainder).
export function scaleCounts(counts: number[], cap: number): number[] {
  const total = counts.reduce((sum, value) => sum + value, 0)
  if (total <= cap) return counts
  const exact = counts.map((value) => value * cap / total)
  const floors = exact.map(Math.floor)
  let left = cap - floors.reduce((sum, value) => sum + value, 0)
  exact.map((value, i) => [value - floors[i], i]).sort((a, b) => b[0] - a[0]).forEach(([, i]) => { if (left-- > 0) floors[i]++ })
  return floors
}
