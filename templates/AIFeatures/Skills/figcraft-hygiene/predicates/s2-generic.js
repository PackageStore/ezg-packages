PREDICATES["S-2"] = async function (root, params, ctx) {
  const generic = new RegExp(params.pattern)
  const out = []
  walk(root, function (n) {
    if (generic.test(n.name)) out.push(ctx.finding('S-2', n, 'generic name "' + n.name + '"'))
    if (n !== root && n.type === 'INSTANCE') return false
  })
  return out
}
