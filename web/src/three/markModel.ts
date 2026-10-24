import { BufferAttribute, BufferGeometry, EdgesGeometry, ExtrudeGeometry, Shape, Vector2 } from 'three'
import { markOutline } from '../brand/markShape'

// Extruded from the same outline as the flat SVG mark, then turned half a turn about y so the
// ribbon trails behind (toward -x) when the mark travels left to right. The turn shows the
// back cap, which is the mirrored outline.
export function markGeometry(): ExtrudeGeometry {
  const shape = new Shape(markOutline().map(([x, y]) => new Vector2(x, y)))
  const geometry = new ExtrudeGeometry(shape, {
    depth: 0.42, bevelEnabled: true, bevelThickness: 0.08, bevelSize: 0.05, bevelSegments: 1, curveSegments: 1,
  })
  geometry.rotateY(Math.PI)
  geometry.center()
  geometry.computeBoundingBox()
  return geometry
}

// The wireframe comes from the model's real edges, never a hand-drawn outline. Segments are
// sorted by their smallest x, so raising a draw range draws a copy from ribbon to ring.
// Hedron's faceted FBX used a 1° threshold; this mark's arcs are sampled every ~5°, so 8°
// keeps the outlines and creases and drops the facet seams that turned the trail into a rope.
export function sortedEdges(geometry: BufferGeometry): BufferAttribute {
  const edges = new EdgesGeometry(geometry, 8)
  const source = edges.getAttribute('position')
  const segments: number[][] = []
  for (let i = 0; i < source.count; i += 2) {
    segments.push([source.getX(i), source.getY(i), source.getZ(i), source.getX(i + 1), source.getY(i + 1), source.getZ(i + 1)])
  }
  edges.dispose()
  segments.sort((a, b) => Math.min(a[0], a[3]) - Math.min(b[0], b[3]))
  return new BufferAttribute(new Float32Array(segments.flat()), 3)
}
