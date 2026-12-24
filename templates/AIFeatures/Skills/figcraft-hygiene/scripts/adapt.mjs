// Turns FigCraft layer JSON (inspect_document / get_node) into the node shape the
// predicates read, which is the Figma Plugin API shape: absoluteBoundingBox,
// clipsContent, layoutMode, constraints MIN/CENTER/MAX/STRETCH/SCALE, upper-case
// paint and effect types, per-corner radii, gridStyleId, textStyleId, parent links
// and getMainComponentAsync().

const CONSTRAINT = {
  left: 'MIN', top: 'MIN', right: 'MAX', bottom: 'MAX', center: 'CENTER',
  leftRight: 'STRETCH', topBottom: 'STRETCH', scale: 'SCALE',
};
const PAINT = {
  solid: 'SOLID', image: 'IMAGE', video: 'VIDEO', pattern: 'PATTERN',
  linearGradient: 'GRADIENT_LINEAR', radialGradient: 'GRADIENT_RADIAL',
  angularGradient: 'GRADIENT_ANGULAR', diamondGradient: 'GRADIENT_DIAMOND',
};
const EFFECT = {
  dropShadow: 'DROP_SHADOW', innerShadow: 'INNER_SHADOW', layerBlur: 'LAYER_BLUR',
  backgroundBlur: 'BACKGROUND_BLUR', glass: 'GLASS',
};

const box = (b) => (b ? { x: b.x, y: b.y, width: b.width, height: b.height } : null);
const upper = (v) => String(v).replace(/([a-z])([A-Z])/g, '$1_$2').toUpperCase();

function paint(p) {
  if (typeof p === 'string') return { type: 'SOLID', color: p, visible: true };
  return { ...p, type: PAINT[p.type] ?? upper(p.type), visible: p.visible !== false };
}

function effect(e) {
  const [x, y] = Array.isArray(e.offset) ? e.offset : [e.offset?.x ?? 0, e.offset?.y ?? 0];
  return { ...e, type: EFFECT[e.type] ?? upper(e.type), offset: { x, y }, visible: e.visible !== false };
}

function radii(r) {
  if (Array.isArray(r)) return { topLeftRadius: r[0] ?? 0, topRightRadius: r[1] ?? 0, bottomRightRadius: r[2] ?? 0, bottomLeftRadius: r[3] ?? 0 };
  const v = typeof r === 'number' ? r : 0;
  return { topLeftRadius: v, topRightRadius: v, bottomRightRadius: v, bottomLeftRadius: v };
}

// A text whose ranges carry more than one style (or a range without one) has no single
// text style: Figma reports figma.mixed there; here textStyleId is '' and textStyleMixed true.
function textStyle(n) {
  const ranges = Array.isArray(n.textStyleRanges) ? n.textStyleRanges : [];
  const ids = new Set(ranges.map((r) => r[2] ?? null));
  if (ids.size > 1) return { textStyleId: '', textStyleMixed: true };
  const one = ids.size === 1 ? [...ids][0] : n.styles?.text ?? null;
  return { textStyleId: one ? String(one) : '', textStyleMixed: false };
}

/**
 * @param raw   one FigCraft layer (with children to any depth)
 * @param opts  { styles: [{id, name, type}] } — the document's style list, for style names
 * @param parent the adapted parent, or null
 */
export function adapt(raw, opts = {}, parent = null) {
  const styleNames = opts.styleNames ?? new Map((opts.styles ?? []).map((s) => [String(s.id), s.name]));
  const n = {
    id: String(raw.id),
    name: raw.name ?? '',
    type: raw.type,
    parent,
    visible: raw.visible !== false,
    opacity: typeof raw.opacity === 'number' ? raw.opacity : 1,
    x: raw.x ?? 0,
    y: raw.y ?? 0,
    width: raw.width ?? 0,
    height: raw.height ?? 0,
    rotation: raw.rotation ?? 0,
    absoluteBoundingBox: box(raw.absoluteBounds),
    clipsContent: raw.clip === true,
    layoutMode: raw.layout?.mode ? String(raw.layout.mode).toUpperCase() : 'NONE',
    fills: Array.isArray(raw.fills) ? raw.fills.map(paint) : [],
    strokes: Array.isArray(raw.strokes) ? raw.strokes.map(paint) : [],
    effects: Array.isArray(raw.effects) ? raw.effects.map(effect) : [],
    ...radii(raw.cornerRadius),
    gridStyleId: raw.styles?.grid ? String(raw.styles.grid) : '',
    raw,
  };
  if (raw.constraints) {
    n.constraints = {
      horizontal: CONSTRAINT[raw.constraints.horizontal] ?? upper(raw.constraints.horizontal),
      vertical: CONSTRAINT[raw.constraints.vertical] ?? upper(raw.constraints.vertical),
    };
  }
  if (raw.type === 'TEXT') {
    Object.assign(n, textStyle(raw));
    n.characters = raw.characters ?? '';
  }
  n.boundStyleNames = Object.values(raw.styles ?? {}).filter(Boolean).map((id) => styleNames.get(String(id))).filter(Boolean);
  if (raw.type === 'INSTANCE') {
    const main = raw.mainComponent == null ? null : { id: String(raw.mainComponent), name: raw.mainComponentName ?? raw.name ?? '' };
    n.mainComponentId = main?.id ?? null;
    n.getMainComponentAsync = async () => main;
  }
  if (Array.isArray(raw.children)) n.children = raw.children.map((c) => adapt(c, { styleNames }, n));
  return n;
}

/** Every node in the subtree, the root first. */
export function flatten(root) {
  const out = [];
  (function walk(n) {
    out.push(n);
    for (const c of n.children ?? []) walk(c);
  })(root);
  return out;
}

/** Throws when FigCraft cut the subtree (a `truncated` marker anywhere): a check on part of a tree is no check. */
export function assertWhole(raw, where = 'node') {
  (function walk(n, path) {
    if (n?.truncated) throw new Error(`${where}: FigCraft truncated the tree at ${path} (${JSON.stringify(n.truncated)}); read it with get_node and a larger maxBytes`);
    for (const c of n?.children ?? []) walk(c, `${path} / ${c.name ?? c.id}`);
  })(raw, raw?.name ?? String(raw?.id));
}
