/**
 * Resolve 1-click AI packs declared in `templates/AIFeatures/ai-manifest.json`.
 *
 * Each pack declares `{ id, name, description, includes?: string[], items: string[] }`.
 * `includes` pulls in other packs transitively (e.g. `director-core`). Entries in `items` may be
 * exact catalog ids (`Skills/game-mesh-craft`) or prefix wildcards (`Skills/figcraft-*`).
 */

function matchPattern(pattern, id) {
  if (!pattern.endsWith("*")) return pattern === id;
  return id.startsWith(pattern.slice(0, -1));
}

export function resolvePacks(rawPacks, items) {
  if (!Array.isArray(rawPacks) || rawPacks.length === 0) return [];
  const itemById = new Map(items.map((item) => [item.id, item]));
  const packById = new Map();

  for (const pack of rawPacks) {
    if (!pack?.id || typeof pack.id !== "string")
      throw new Error("ai-manifest.json packs: mỗi pack phải có id (string).");
    if (packById.has(pack.id))
      throw new Error(`ai-manifest.json packs: trùng id "${pack.id}".`);
    packById.set(pack.id, pack);
  }

  const resolvedMap = new Map();
  const visiting = new Set();

  function expand(packId) {
    if (resolvedMap.has(packId)) return resolvedMap.get(packId);
    if (visiting.has(packId))
      throw new Error(`ai-manifest.json packs: vòng lặp includes tại "${packId}".`);
    const pack = packById.get(packId);
    if (!pack) throw new Error(`ai-manifest.json packs: không tìm thấy pack "${packId}".`);

    visiting.add(packId);
    const ordered = [];
    const seen = new Set();
    const pushId = (id) => {
      if (seen.has(id)) return;
      seen.add(id);
      ordered.push(id);
    };

    for (const depId of pack.includes || []) {
      for (const id of expand(depId)) pushId(id);
    }

    for (const rule of pack.items || []) {
      if (rule.endsWith("*")) {
        const matched = items.filter((item) => matchPattern(rule, item.id)).map((item) => item.id);
        if (matched.length === 0)
          throw new Error(`ai-manifest.json packs["${packId}"]: pattern "${rule}" không khớp item nào.`);
        for (const id of matched) pushId(id);
      } else {
        if (!itemById.has(rule))
          throw new Error(`ai-manifest.json packs["${packId}"]: không tìm thấy item "${rule}".`);
        pushId(rule);
      }
    }

    visiting.delete(packId);
    resolvedMap.set(packId, ordered);
    return ordered;
  }

  return rawPacks.map((pack) => {
    const resolvedIds = expand(pack.id);
    const totalSize = resolvedIds.reduce((sum, id) => sum + (itemById.get(id)?.size || 0), 0);
    return {
      id: pack.id,
      name: pack.name || pack.id,
      description: pack.description || "",
      includes: Array.isArray(pack.includes) ? [...pack.includes] : [],
      items: resolvedIds,
      itemCount: resolvedIds.length,
      totalSize,
    };
  });
}
