PREDICATES["V-3"] = async function (root, params, ctx) {
  const out = []
  walk(root, function (n) {
    if (n !== root && n.type === 'INSTANCE') return false
    if (n.type !== 'TEXT') return
    if (n.textStyleMixed) out.push(ctx.finding('V-3', n, 'text has mixed text styles'))
    else if (typeof n.textStyleId !== 'string' || n.textStyleId === '') out.push(ctx.finding('V-3', n, 'text has no text style'))
  })
  return out
}
