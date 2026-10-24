// The Unwrapathon mark: a speech-bubble ring left open at the bottom right, its end peeling
// away as a swallowtail ribbon. Original artwork that nods to Unwrap's bubble logo.
// One outline (math axes, y up, ring radius 1) feeds the flat SVG and the extruded 3D model.
const OUTER = 1, INNER = 0.6, SLOPE = -0.12, TIP_X = 1.62, NOTCH_X = 1.36
const START = -20 * Math.PI / 180, BOTTOM = 1.5 * Math.PI

function arc(radius: number, from: number, to: number, steps: number): [number, number][] {
  return Array.from({ length: steps + 1 }, (_, i) => {
    const angle = from + (to - from) * i / steps
    return [radius * Math.cos(angle), radius * Math.sin(angle)]
  })
}

export function markOutline(steps = 56): [number, number][] {
  const ribbon = (x: number, y: number): [number, number] => [x, y + SLOPE * x]
  return [
    ...arc(OUTER, START, BOTTOM, steps),
    ribbon(TIP_X, -OUTER), ribbon(NOTCH_X, -(OUTER + INNER) / 2), ribbon(TIP_X, -INNER),
    ...arc(INNER, BOTTOM, START, Math.round(steps * 0.8)),
  ]
}

// SVG wants y down; the viewBox below fits the outline with a small margin.
export const MARK_VIEWBOX = '-1.06 -1.06 2.76 2.32'
export const markPath = (): string => markOutline(40)
  .map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(3)} ${(-y).toFixed(3)}`).join('') + 'Z'
