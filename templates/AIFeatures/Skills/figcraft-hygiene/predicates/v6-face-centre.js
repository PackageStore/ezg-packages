PREDICATES["V-6"] = async function (root, params, ctx) {
  const tol = params.tol
  const facePattern = new RegExp(params.facePattern, 'i')
  const construction = new RegExp(params.constructionPattern, 'i')
  const axes = params.axes || 'xy'
  const r = function (v) { return Math.round(v * 10) / 10 }
  const shown = function (n) { return n.visible !== false && n.opacity !== 0 }
  const paints = function (list) { return (list || []).some(function (p) { return p.visible !== false && p.opacity !== 0 }) }
  // A kit text frame paints nothing and wraps one text, yet reports its whole box as render bounds; a bare text reports its ink.
  const textOf = function (n) {
    if (!n.children || paints(n.fills) || paints(n.strokes) || (n.effects || []).some(function (e) { return e.visible !== false })) return null
    const kids = n.children.filter(shown)
    return kids.length === 1 && kids[0].type === 'TEXT' ? kids[0] : null
  }
  // A clip around the part (a scroll viewport, the screen frame) does not move what it cuts: render bounds stop at
  // that clip, so a node it cuts is measured by its full boxes. A mask inside the part is the part's own shape and counts.
  const cut = function (n, part) {
    const b = n.absoluteBoundingBox
    if (!b || !part) return false
    for (let a = part.parent; a; a = a === root ? null : a.parent) {
      const p = a.absoluteBoundingBox
      if (a.clipsContent && p && (b.x < p.x || b.y < p.y || b.x + b.width > p.x + p.width || b.y + b.height > p.y + p.height)) return true
    }
    return false
  }
  // A state hidden in the screen has no render bounds, so its box is the union of its shown leaves; so is a node that a
  // clip around its part cuts. A clipping node inside shows nothing past its own box.
  const boxOf = function (n, part) {
    const text = textOf(n)
    if (text) return boxOf(text, part)
    const b = n.absoluteRenderBounds
    if (b && !cut(n, part)) return [b.x, b.y, b.width, b.height]
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity
    walk(n, function (d) {
      if (!shown(d)) return false
      if (d.children && d.children.length && !d.clipsContent) return
      const a = d.absoluteBoundingBox
      if (!a) return
      x0 = Math.min(x0, a.x); y0 = Math.min(y0, a.y); x1 = Math.max(x1, a.x + a.width); y1 = Math.max(y1, a.y + a.height)
      if (d.clipsContent) return false
    })
    return x1 > x0 ? [x0, y0, x1 - x0, y1 - y0] : null
  }

  // An inner shadow pulled up from the bottom is the lip: the band it paints is thickness, not face.
  const lipOf = function (n) {
    const band = [0, 0, 0, 0]
    const holders = [n].concat((n.children || []).filter(function (c) {
      const b = c.absoluteBoundingBox, p = n.absoluteBoundingBox
      return shown(c) && b && p && Math.abs(b.width - p.width) <= tol && Math.abs(b.height - p.height) <= tol
    }))
    for (const h of holders) {
      for (const e of h.effects || []) {
        if (e.type !== 'INNER_SHADOW' || e.visible === false) continue
        // Figma paints no band from an inner shadow's spread on these plates (measured on renders), so only the offset counts.
        const ox = (e.offset && e.offset.x) || 0, oy = (e.offset && e.offset.y) || 0
        band[0] = Math.max(band[0], oy)
        band[1] = Math.max(band[1], -ox)
        band[2] = Math.max(band[2], -oy)
        band[3] = Math.max(band[3], ox)
      }
    }
    return band
  }
  const faceBox = function (f) {
    const b = f.absoluteBoundingBox
    const lip = lipOf(f)
    return [b.x + lip[3], b.y + lip[0], b.width - lip[1] - lip[3], b.height - lip[0] - lip[2]]
  }

  // Hidden states are walked too. A face instance can hold the kit's own face and lip; the innermost face is the one the player sees.
  let faces = []
  walk(root, function (n) {
    if (n !== root && shown(n) && facePattern.test(n.name) && n.absoluteBoundingBox && n.absoluteBoundingBox.height <= params.maxFaceHeight)
      faces.push(n)
  })
  faces = faces.filter(function (f) {
    return !faces.some(function (g) {
      for (let p = g.parent; p; p = p.parent) if (p === f) return true
      return false
    })
  })

  const out = []
  const seen = {}
  for (const f of faces) {
    const face = faceBox(f)
    if (face[2] <= 0 || face[3] <= 0) continue
    const inFace = function (b) {
      const cx = b[0] + b[2] / 2, cy = b[1] + b[3] / 2
      return cx >= face[0] - tol && cx <= face[0] + face[2] + tol && cy >= face[1] - tol && cy <= face[1] + face[3] + tol
    }
    let part = null, content = []
    let below = f
    for (let a = f.parent, depth = 0; a && a !== root && depth < params.maxAscend; a = a.parent, depth++) {
      for (const c of a.children || []) {
        if (c === below || !shown(c) || construction.test(c.name) || facePattern.test(c.name)) continue
        const b = boxOf(c, a)
        if (b && b[2] > 0 && b[3] > 0 && inFace(b)) content.push({ node: c, box: b })
      }
      if (content.length) { part = a; break }
      below = a
    }
    if (!part || seen[part.id]) continue
    seen[part.id] = true

    const problems = []
    for (const c of content) {
      const b = c.box
      const over = [face[1] - b[1], b[0] + b[2] - face[0] - face[2], b[1] + b[3] - face[1] - face[3], face[0] - b[0]]
      const sides = ['top', 'right', 'bottom', 'left'].filter(function (_, k) { return over[k] > tol })
      if (sides.length) problems.push(c.node.name + ' leaves the face on the ' + sides.join(', ') + ' by ' + sides.map(function (s) { return r(over[['top', 'right', 'bottom', 'left'].indexOf(s)]) }).join(', ') + ' px')
    }
    const x0 = Math.min.apply(null, content.map(function (c) { return c.box[0] }))
    const y0 = Math.min.apply(null, content.map(function (c) { return c.box[1] }))
    const x1 = Math.max.apply(null, content.map(function (c) { return c.box[0] + c.box[2] }))
    const y1 = Math.max.apply(null, content.map(function (c) { return c.box[1] + c.box[3] }))
    const dx = (x0 + x1) / 2 - (face[0] + face[2] / 2)
    const dy = (y0 + y1) / 2 - (face[1] + face[3] / 2)
    if ((axes.indexOf('x') >= 0 && Math.abs(dx) > tol) || (axes.indexOf('y') >= 0 && Math.abs(dy) > tol))
      problems.push('content centre is ' + r(dx) + ', ' + r(dy) + ' px off the face centre')
    if (problems.length)
      out.push(ctx.finding('V-6', part, problems.join('; ') + ' (face ' + f.name + ' ' + face.map(r).join(', ') + ')'))
  }
  return out
}
