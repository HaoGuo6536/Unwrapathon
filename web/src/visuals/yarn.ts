// A ball of yarn seen side-on, drawn once at module load. The ball is a unit sphere in screen
// axes (x right, y down, z toward the viewer). Each band is a run of parallel windings (the
// circles where parallel planes cut the sphere); only their front halves are drawn, and a
// wide stroke in the ball's colour under each band hides the windings beneath it, the way
// the top layer of a real ball covers the layers under it.
type Vec = [number, number, number]
const TAU = Math.PI * 2
const unit = ([x, y, z]: Vec): Vec => { const m = Math.hypot(x, y, z); return [x / m, y / m, z / m] }
const fixed = (value: number) => value.toFixed(3).replace(/\.?0+$/, '').replace(/^(-?)0\./, '$1.')

// Where the hidden-to-visible step crosses the sphere's outline, pushed onto the rim.
function rim(from: Vec, to: Vec): [number, number] {
  const s = from[2] / (from[2] - to[2]), x = from[0] + (to[0] - from[0]) * s, y = from[1] + (to[1] - from[1]) * s
  const r = Math.hypot(x, y) || 1
  return [x / r, y / r]
}

function winding(normal: Vec, offset: number): string {
  const [a, b, c] = unit(normal), m = Math.hypot(a, b)
  const u: Vec = [-b / m, a / m, 0], v: Vec = [-c * a / m, -c * b / m, m]
  const radius = Math.sqrt(1 - offset * offset), steps = 72
  const points = Array.from({ length: steps }, (_, i): Vec => {
    const t = i / steps * TAU, cos = Math.cos(t), sin = Math.sin(t)
    return [offset * a + radius * (u[0] * cos + v[0] * sin), offset * b + radius * (u[1] * cos + v[1] * sin), offset * c + radius * v[2] * sin]
  })
  const start = points.findIndex((point) => point[2] < 0)
  if (start < 0) return `M${points.map(([x, y]) => `${fixed(x)} ${fixed(y)}`).join('L')}Z`
  // A plane cuts the visible hemisphere in at most one arc, so one run is enough.
  const run: [number, number][] = []
  for (let k = 1; k <= steps; k++) {
    const previous = points[(start + k - 1) % steps], point = points[(start + k) % steps]
    if (point[2] >= 0) {
      if (previous[2] < 0) run.push(rim(previous, point))
      run.push([point[0], point[1]])
    } else if (previous[2] >= 0) run.push(rim(previous, point))
  }
  return run.length > 1 ? `M${run.map(([x, y]) => `${fixed(x)} ${fixed(y)}`).join('L')}` : ''
}

// Bottom band first; the last band is the top layer. The first band wraps the whole ball,
// so no bare patch shows; the two on top cover its upper left and its underside.
const spaced = (from: number, count: number) => Array.from({ length: count }, (_, i) => from + i * 0.13)
const BANDS: [Vec, number[]][] = [
  [[0.62, -0.42, 0.66], spaced(-0.91, 15)],
  [[-0.74, -0.36, 0.57], spaced(0.06, 7)],
  [[0.1, 0.86, 0.5], spaced(0.18, 6)],
]
export const YARN_BANDS = BANDS.map(([normal, offsets]) => offsets.map((offset) => winding(normal, offset)).filter(Boolean).join(''))

// Shade: the part of the ball outside a copy shifted toward the light (top left).
function crescent(dx: number, dy: number): string {
  const d = Math.hypot(dx, dy), half = Math.sqrt(1 - (d / 2) ** 2)
  const mx = dx / 2, my = dy / 2, px = -dy / d * half, py = dx / d * half
  const [x1, y1, x2, y2] = [mx + px, my + py, mx - px, my - py]
  return `M${fixed(x1)} ${fixed(y1)}A1 1 0 1 1 ${fixed(x2)} ${fixed(y2)}A1 1 0 0 0 ${fixed(x1)} ${fixed(y1)}Z`
}
export const YARN_SHADE = crescent(-0.34, -0.4)
// The loose end leaves the back of the ball and lies down on the line behind it.
export const YARN_TAIL = 'M-.74 .67C-.92 .95-1.12 1-1.5 1'
// The drawing's box in ball radii: room for the tail on the left, the ball on the right.
export const YARN_BOX = { left: -1.6, top: -1.06, width: 2.66, height: 2.12 }
