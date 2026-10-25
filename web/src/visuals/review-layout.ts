export interface ReviewSize {
  width: number
  height: number
  angle: number
}

export interface ReviewPlacement extends ReviewSize {
  index: number
  x: number
  y: number
  boundsWidth: number
  boundsHeight: number
}

export interface ReviewPage {
  items: ReviewPlacement[]
  usedHeight: number
}

export function rotatedReviewSize({ width, height, angle }: ReviewSize) {
  const radians = angle * Math.PI / 180
  return {
    width: Math.abs(Math.cos(radians)) * width + Math.abs(Math.sin(radians)) * height,
    height: Math.abs(Math.sin(radians)) * width + Math.abs(Math.cos(radians)) * height,
  }
}

// Consecutive rows preserve the original reading order. Choose the row breaks
// with the smallest total height before dividing the rows into explicit pages.
export function layoutReviews(sizes: ReviewSize[], width: number, height: number, gap = 16, inset = 12): ReviewPage[] {
  if (!sizes.length || width <= inset * 2 || height <= inset * 2) return []
  const availableWidth = width - inset * 2
  const availableHeight = height - inset * 2
  const bounds = sizes.map(rotatedReviewSize)
  const costs = Array<number>(sizes.length + 1).fill(Infinity)
  const ends = Array<number>(sizes.length).fill(0)
  costs[sizes.length] = 0
  for (let start = sizes.length - 1; start >= 0; start--) {
    let rowWidth = 0
    let rowHeight = 0
    for (let end = start; end < sizes.length; end++) {
      rowWidth += bounds[end].width + (end === start ? 0 : gap)
      if (rowWidth > availableWidth + .5) break
      rowHeight = Math.max(rowHeight, bounds[end].height)
      const cost = rowHeight + (end + 1 < sizes.length ? gap : 0) + costs[end + 1]
      if (cost < costs[start]) { costs[start] = cost; ends[start] = end + 1 }
    }
  }
  const rows: { start: number; end: number; width: number; height: number }[] = []
  for (let start = 0; start < sizes.length;) {
    const end = ends[start]
    if (end <= start) return []
    const rowBounds = bounds.slice(start, end)
    rows.push({ start, end, width: rowBounds.reduce((total, item) => total + item.width, 0) + gap * (rowBounds.length - 1), height: Math.max(...rowBounds.map((item) => item.height)) })
    start = end
  }
  const batches: typeof rows[] = []
  let batch: typeof rows = []
  let batchHeight = 0
  for (const row of rows) {
    if (batch.length && batchHeight + gap + row.height > availableHeight + .5) {
      batches.push(batch); batch = []; batchHeight = 0
    }
    batchHeight += (batch.length ? gap : 0) + row.height
    batch.push(row)
  }
  if (batch.length) batches.push(batch)
  return batches.map((pageRows) => {
    const usedHeight = pageRows.reduce((total, row) => total + row.height, 0) + gap * (pageRows.length - 1)
    // Rows stack from the top of the field, right under the card's title, each tile hanging
    // from its row's top edge.
    let y = inset
    const items: ReviewPlacement[] = []
    for (const row of pageRows) {
      let x = (width - row.width) / 2
      for (let index = row.start; index < row.end; index++) {
        items.push({ ...sizes[index], index, x, y, boundsWidth: bounds[index].width, boundsHeight: bounds[index].height })
        x += bounds[index].width + gap
      }
      y += row.height + gap
    }
    return { items, usedHeight }
  })
}
