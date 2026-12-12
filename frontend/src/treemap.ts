// Treemap «squarified» (Bruls et al.): reparte un rectángulo en trozos proporcionales a cada valor,
// lo más cuadrados posible (así se leen mejor). Es el dibujo de los mapas de calor de bolsa.

export type Rect = { x: number; y: number; w: number; h: number }
export type Placed<T> = Rect & { item: T }

function worst(row: number[], side: number): number {
  const sum = row.reduce((a, b) => a + b, 0)
  const max = Math.max(...row)
  const min = Math.min(...row)
  return Math.max((side * side * max) / (sum * sum), (sum * sum) / (side * side * min))
}

export function squarify<T>(items: T[], value: (t: T) => number, box: Rect): Placed<T>[] {
  const total = items.reduce((a, t) => a + value(t), 0)
  if (total <= 0 || box.w <= 0 || box.h <= 0) return []
  const scale = (box.w * box.h) / total
  const queue = [...items].sort((a, b) => value(b) - value(a)).map((t) => ({ t, a: value(t) * scale }))
  const out: Placed<T>[] = []
  let { x, y, w, h } = box
  while (queue.length) {
    const side = Math.min(w, h)
    const row = [queue.shift()!]
    while (queue.length && worst([...row.map((r) => r.a), queue[0].a], side) <= worst(row.map((r) => r.a), side)) {
      row.push(queue.shift()!)
    }
    const sum = row.reduce((a, r) => a + r.a, 0)
    const thick = sum / side
    let offset = 0
    for (const r of row) {
      const len = r.a / thick
      out.push(w >= h ? { x, y: y + offset, w: thick, h: len, item: r.t } : { x: x + offset, y, w: len, h: thick, item: r.t })
      offset += len
    }
    if (w >= h) {
      x += thick
      w -= thick
    } else {
      y += thick
      h -= thick
    }
  }
  return out
}
