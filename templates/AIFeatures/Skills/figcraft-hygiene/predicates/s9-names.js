PREDICATES["S-9"] = async function (root, params, ctx) {
  const ok = new RegExp(params.pattern)
  const out = []
  const styles = {}
  walk(root, function (n) {
    if (!ok.test(n.name)) out.push(ctx.finding('S-9', n, 'name "' + n.name + '" breaks the naming pattern'))
    for (const s of n.boundStyleNames || []) {
      if (!ok.test(s) && !styles[s]) {
        styles[s] = true
        out.push(ctx.finding('S-9', n, 'bound style "' + s + '" breaks the naming pattern'))
      }
    }
    if (n !== root && n.type === 'INSTANCE') return false
  })
  return out
}
