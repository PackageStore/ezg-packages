// Runs once over every target: repeated art across screens is the point of the rule.
PREDICATES["S-6"] = async function (root, params, ctx) {
  const targets = (ctx && ctx.targets) || [root]
  if (targets[0] !== root) return []
  const round = function (v) { return Math.round(v || 0) }
  const paintKey = function (p) { return [p.type, p.color || '', p.image || p.imageHash || '', p.visible === false ? 0 : 1].join('~') }
  const sig = function (n) {
    const own = [n.type, round(n.width), round(n.height), (n.fills || []).map(paintKey).join(','), n.characters ? 'T' : ''].join('|')
    return n.children && n.children.length ? own + '[' + n.children.map(sig).join(';') + ']' : own
  }
  const groups = {}
  for (const t of targets) {
    walk(t, function (n) {
      if (n === t) return
      if (n.type === 'INSTANCE' || n.type === 'COMPONENT' || n.type === 'COMPONENT_SET') return false
      if (isSliceFrame(n)) return false
      const art = (n.fills || []).some(function (p) { return p.type === 'IMAGE' && p.visible !== false })
      if (!(n.children && n.children.length >= params.minChildren) && !art) return
      const k = sig(n)
      ;(groups[k] = groups[k] || []).push(n)
      if (n.children && n.children.length) return false
    })
  }
  const out = []
  for (const k of Object.keys(groups)) {
    const g = groups[k]
    if (g.length < params.min) continue
    out.push(ctx.finding('S-6', g[0], g.length + ' copies of "' + g[0].name + '" ' + g[0].type + ' ' + round(g[0].width) + 'x' + round(g[0].height)
      + ' (' + g.slice(1, 4).map(function (n) { return n.id }).join(', ') + (g.length > 4 ? ', …' : '') + '); make it a component and swap the copies for instances'))
  }
  return out
}
