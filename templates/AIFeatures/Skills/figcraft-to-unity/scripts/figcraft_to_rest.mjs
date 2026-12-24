#!/usr/bin/env node
// Writes a FigCraft file as the offline input of the EZG Figma Bridge (com.ezg.figma-bridge):
//   Assets/FigmaOutput.json                          the document in the Figma REST file shape
//   <ImageFillFolder>/<document name>/<hash>.png      every image fill, named by its imageRef (= FigCraft image hash)
//   <AssetsRootFolder>/ServerRenderedImages/<id>.png  a 1x render of every node the bridge renders instead of drawing
//   Library/FigmaVisualCheck/<prefab>/figma.png       the 1x frame render the bridge's Visual Check compares with
// Then the bridge's "Re-import from cache (offline)" builds the prefabs with no Figma call.
// The bridge settings must have NameImageFillsByNodePath and NameServerRendersByNodePath off.
//
// node figcraft_to_rest.mjs --unity <project> (--file <x.figcraft> | --attach [port] [--document <id|path>])
//   [--root Assets/_Project/UI] [--fills <folder>] [--doc-name <name>] [--prefab Frame=Prefab ...]
//   [--screens-page Screens] [--no-renders] [--no-reference] [--dry-run]
import { mkdirSync, writeFileSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { join, resolve, basename, dirname } from 'node:path';
import { homedir } from 'node:os';
import { pathToFileURL } from 'node:url';

const HYGIENE = join(homedir(), '.claude', 'skills', 'figcraft-hygiene', 'scripts', 'figcraft-client.mjs');
const MAX_BYTES = 256 * 1024 * 1024;

const TYPE = {
  FRAME: 'FRAME', GROUP: 'GROUP', RECTANGLE: 'RECTANGLE', ELLIPSE: 'ELLIPSE', TEXT: 'TEXT', VECTOR: 'VECTOR',
  LINE: 'LINE', ARROW: 'LINE', STAR: 'STAR', POLYGON: 'REGULAR_POLYGON', REGULAR_POLYGON: 'REGULAR_POLYGON',
  BOOLEAN_OPERATION: 'BOOLEAN_OPERATION', BOOLEAN: 'BOOLEAN_OPERATION', SLICE: 'SLICE', SECTION: 'SECTION',
  COMPONENT: 'COMPONENT', COMPONENT_SET: 'COMPONENT_SET', INSTANCE: 'INSTANCE',
};
const H = { left: 'LEFT', right: 'RIGHT', center: 'CENTER', leftRight: 'LEFT_RIGHT', scale: 'SCALE' };
const V = { top: 'TOP', bottom: 'BOTTOM', center: 'CENTER', topBottom: 'TOP_BOTTOM', scale: 'SCALE' };
const PAINT = { solid: 'SOLID', image: 'IMAGE', linearGradient: 'GRADIENT_LINEAR', radialGradient: 'GRADIENT_RADIAL', angularGradient: 'GRADIENT_ANGULAR', diamondGradient: 'GRADIENT_DIAMOND', video: 'VIDEO', pattern: 'PATTERN' };
const SCALE = { fill: 'FILL', fit: 'FIT', tile: 'TILE', crop: 'STRETCH' };
const EFFECT = { dropShadow: 'DROP_SHADOW', innerShadow: 'INNER_SHADOW', layerBlur: 'LAYER_BLUR', backgroundBlur: 'BACKGROUND_BLUR', glass: 'GLASS', noise: 'NOISE', texture: 'TEXTURE' };
const WEIGHT = { thin: 100, hairline: 100, extralight: 200, ultralight: 200, light: 300, regular: 400, normal: 400, book: 400, medium: 500, semibold: 600, demibold: 600, bold: 700, extrabold: 800, ultrabold: 800, black: 900, heavy: 900 };
const BLEND = (b) => (b ? String(b).replace(/([a-z])([A-Z])/g, '$1_$2').toUpperCase() : 'NORMAL');

export function color(c) {
  if (c && typeof c === 'object') return { r: c.r ?? 0, g: c.g ?? 0, b: c.b ?? 0, a: c.a ?? 1 };
  const m = /^#?([0-9a-f]{6})([0-9a-f]{2})?$/i.exec(String(c ?? ''));
  if (!m) return { r: 0, g: 0, b: 0, a: 1 };
  const n = parseInt(m[1], 16);
  return { r: ((n >> 16) & 255) / 255, g: ((n >> 8) & 255) / 255, b: (n & 255) / 255, a: m[2] ? parseInt(m[2], 16) / 255 : 1 };
}

function paint(p) {
  if (typeof p === 'string') p = { type: 'solid', color: p };
  const out = { type: PAINT[p.type] ?? 'UNKNOWN', visible: p.visible !== false, opacity: p.opacity ?? 1, blendMode: BLEND(p.blend) };
  if (out.type === 'SOLID') out.color = color(p.color);
  if (out.type === 'IMAGE') {
    out.imageRef = p.image;
    out.scaleMode = SCALE[p.scale_mode ?? p.scaleMode] ?? 'FILL';
  }
  if (out.type.startsWith('GRADIENT_')) {
    const stops = Array.isArray(p.stops) ? p.stops : [];
    out.gradientStops = stops.map((s, i) => (typeof s === 'string'
      ? { position: stops.length > 1 ? i / (stops.length - 1) : 0, color: color(s) }
      : { position: s.position ?? 0, color: color(s.color) }));
    const from = p.from ?? [0, 0.5], to = p.to ?? [1, 0.5];
    out.gradientHandlePositions = [{ x: from[0], y: from[1] }, { x: to[0], y: to[1] }, { x: from[0], y: from[1] + 1 }];
  }
  return out;
}

function effect(e) {
  const [x, y] = Array.isArray(e.offset) ? e.offset : [e.offset?.x ?? 0, e.offset?.y ?? 0];
  return { type: EFFECT[e.type] ?? 'UNKNOWN', visible: e.visible !== false, radius: e.radius ?? 0, spread: e.spread ?? 0, color: color(e.color), offset: { x, y }, blendMode: BLEND(e.blend), showShadowBehindNode: !!e.showBehind };
}

const pct = (v, size) => {
  if (typeof v === 'number') return v;
  const m = /^(-?[\d.]+)\s*(%|px)?$/.exec(String(v ?? ''));
  if (!m) return null;
  return m[2] === '%' ? (parseFloat(m[1]) / 100) * size : parseFloat(m[1]);
};

function textStyle(n) {
  const size = n.fontSize ?? 12;
  const styleName = String(n.fontStyle ?? 'Regular');
  const key = styleName.toLowerCase().replace(/italic|oblique/g, '').replace(/[\s-]/g, '') || 'regular';
  const lh = pct(n.lineHeight, size);
  return {
    fontFamily: n.fontFamily ?? 'Inter',
    fontPostScriptName: null,
    fontWeight: WEIGHT[key] ?? 400,
    italic: /italic|oblique/i.test(styleName),
    fontSize: size,
    textAlignHorizontal: String(n.textAlign ?? 'left').toUpperCase().replace('JUSTIFY', 'JUSTIFIED').replace('JUSTIFIEDD', 'JUSTIFIED'),
    textAlignVertical: String(n.textAlignVertical ?? 'top').toUpperCase(),
    letterSpacing: pct(n.letterSpacing, size) ?? 0,
    lineHeightPx: lh ?? size * 1.2,
    lineHeightUnit: lh === null ? 'INTRINSIC_%' : 'PIXELS',
    textAutoResize: ({ widthAndHeight: 'WIDTH_AND_HEIGHT', height: 'HEIGHT', none: 'NONE', truncate: 'TRUNCATE' })[n.textAutoResize] ?? 'NONE',
    textCase: ({ upper: 'UPPER', lower: 'LOWER', title: 'TITLE', smallCaps: 'SMALL_CAPS' })[n.textCase] ?? 'ORIGINAL',
  };
}

function transform(n) {
  const r = ((n.rotation ?? 0) * Math.PI) / 180;
  const c = Math.cos(r), s = Math.sin(r);
  return [[c, s, n.x ?? 0], [-s, c, n.y ?? 0]];
}

/** Nodes a plain UGUI Image cannot draw, which the bridge renders (FigmaDataUtils.GetNodeSubstitutionStatus). */
export function needsRender(n) {
  const t = n.type;
  if (['VECTOR', 'BOOLEAN_OPERATION', 'STAR', 'LINE', 'ELLIPSE', 'REGULAR_POLYGON'].includes(t)) return true;
  const kids = n.children ?? [];
  if (t === 'GROUP' && kids.length && kids.every((c) => needsRender(c) && !(c.children ?? []).length)) return true;
  if (kids.length || !['RECTANGLE', 'FRAME', 'COMPONENT', 'INSTANCE'].includes(t)) return false;
  const shown = (l) => (l ?? []).filter((p) => p.visible !== false);
  return shown(n.strokes).length > 0 || (n.cornerRadius ?? 0) > 0 || (n.rectangleCornerRadii ?? []).some((v) => v > 0)
    || shown(n.fills).some((p) => p.type.startsWith('GRADIENT_')) || shown(n.effects).length > 0;
}

/**
 * Converts one FigCraft layer (inspect_document / get_node JSON) to a REST node.
 * ctx: { masters: Map(figcraftId -> raw component), components, componentSets, images:Set, renders:[], idOf }
 * restId: the id this node gets in the REST file (instance children are `I<instance>;<master child>`).
 */
export function toRest(raw, ctx, restId = String(raw.id), parentType = null) {
  const type = TYPE[raw.type] ?? 'VECTOR';
  const b = raw.absoluteBounds ?? { x: raw.x ?? 0, y: raw.y ?? 0, width: raw.width ?? 0, height: raw.height ?? 0 };
  const n = {
    id: restId,
    name: raw.name ?? '',
    type,
    visible: raw.visible !== false,
    opacity: typeof raw.opacity === 'number' ? raw.opacity : 1,
    blendMode: raw.children ? 'PASS_THROUGH' : BLEND(raw.blend),
    absoluteBoundingBox: { x: b.x, y: b.y, width: b.width, height: b.height },
    absoluteRenderBounds: { x: b.x, y: b.y, width: b.width, height: b.height },
    size: { x: raw.width ?? b.width, y: raw.height ?? b.height },
    relativeTransform: transform(raw),
    fills: (raw.fills ?? []).map(paint),
    strokes: (raw.strokes ?? []).map(paint),
    strokeWeight: raw.strokeWeight ?? 1,
    strokeAlign: String(raw.strokeAlign ?? 'inside').toUpperCase(),
    effects: (raw.effects ?? []).map(effect),
    clipsContent: raw.clip === true,
    isMask: raw.isMask === true,
  };
  if (raw.constraints) n.constraints = { horizontal: H[raw.constraints.horizontal] ?? 'LEFT', vertical: V[raw.constraints.vertical] ?? 'TOP' };
  if (Array.isArray(raw.cornerRadius)) n.rectangleCornerRadii = raw.cornerRadius.slice(0, 4);
  else if (typeof raw.cornerRadius === 'number') n.cornerRadius = raw.cornerRadius;
  if (raw.layout?.mode) {
    n.layoutMode = String(raw.layout.mode).toUpperCase();
    n.itemSpacing = raw.layout.gap ?? 0;
    const p = raw.layout.padding ?? [0, 0, 0, 0];
    [n.paddingTop, n.paddingRight, n.paddingBottom, n.paddingLeft] = p;
  }
  if (raw.sizing) {
    n.layoutSizingHorizontal = String(raw.sizing.horizontal ?? 'fixed').toUpperCase();
    n.layoutSizingVertical = String(raw.sizing.vertical ?? 'fixed').toUpperCase();
  }
  if (Array.isArray(raw.exports) && raw.exports.length) n.exportSettings = [{ suffix: '', format: 'PNG', constraint: { type: 'SCALE', value: 1 } }];
  if (type === 'TEXT') {
    n.characters = raw.characters ?? '';
    n.style = textStyle(raw);
  }
  for (const p of n.fills) if (p.imageRef) ctx.images.add(p.imageRef);
  for (const p of n.strokes) if (p.imageRef) ctx.images.add(p.imageRef);

  if (type === 'COMPONENT') {
    ctx.components[restId] = { key: restId, name: n.name, description: raw.description ?? '', ...(parentType === 'COMPONENT_SET' ? { componentSetId: ctx.parentSet } : {}) };
  }
  if (type === 'COMPONENT_SET') ctx.componentSets[restId] = { key: restId, name: n.name, description: raw.description ?? '' };

  let kids = raw.children ?? [];
  let ids = kids.map((c) => String(c.id));
  if (type === 'INSTANCE' && raw.mainComponent != null) {
    n.componentId = String(raw.mainComponent);
    const master = ctx.masters.get(String(raw.mainComponent));
    const prefix = restId.startsWith('I') ? restId : `I${restId}`;
    ids = kids.map((c, i) => {
      const m = master?.children?.[i];
      return m && m.type === c.type && m.name === c.name ? `${prefix};${ctx.idOf.get(String(m.id)) ?? m.id}` : String(c.id);
    });
  }
  ctx.idOf.set(String(raw.id), restId);
  const saveSet = ctx.parentSet;
  if (type === 'COMPONENT_SET') ctx.parentSet = restId;
  if (kids.length) n.children = kids.map((c, i) => toRest(c, ctx, ids[i], type));
  ctx.parentSet = saveSet;
  if (needsRender(n)) ctx.renders.push({ figcraftId: raw.id, restId });
  return n;
}

export function convertDocument(doc, { name } = {}) {
  const masters = new Map();
  (function find(n) {
    if (n.type === 'COMPONENT') masters.set(String(n.id), n);
    for (const c of n.children ?? []) find(c);
  })({ children: doc.pages ?? [] });
  const ctx = { masters, components: {}, componentSets: {}, images: new Set(), renders: [], idOf: new Map() };
  // Masters first, so an instance child can take the REST id of its master child.
  const pages = doc.pages ?? [];
  const order = [...pages].sort((a, b) => (hasMaster(b) - hasMaster(a)));
  const byId = new Map();
  for (const p of order) {
    byId.set(p.id, {
      id: `0:${p.id}`, name: p.name, type: 'CANVAS', visible: true,
      backgroundColor: color(p.background ?? '#F5F5F5'),
      children: (p.children ?? []).map((c) => toRest(c, ctx, String(c.id), 'CANVAS')),
    });
  }
  return {
    file: {
      name: name ?? doc.name ?? 'Document',
      lastModified: new Date(0).toISOString(),
      version: '0',
      schemaVersion: 0,
      document: { id: '0:0', name: 'Document', type: 'DOCUMENT', visible: true, children: pages.map((p) => byId.get(p.id)) },
      components: ctx.components,
      componentSets: ctx.componentSets,
      styles: {},
    },
    images: [...ctx.images],
    renders: ctx.renders,
  };
}

function hasMaster(page) {
  let found = false;
  (function walk(n) { if (found) return; if (n.type === 'COMPONENT') { found = true; return; } for (const c of n.children ?? []) walk(c); })(page);
  return found ? 1 : 0;
}

export function screenFrames(doc, screensPage = 'Screens') {
  const page = (doc.pages ?? []).find((p) => p.name.trim().toLowerCase() === screensPage.toLowerCase());
  const out = [];
  (function take(nodes) {
    for (const n of nodes ?? []) {
      if (n.type === 'FRAME' || n.type === 'COMPONENT') out.push(n);
      else if (n.type === 'SECTION') take(n.children);
    }
  })(page?.children);
  return out;
}

const safe = (id) => String(id).replace(/:/g, '_');
// FigmaPaths.DocumentFolderName / MakeValidFileName: separators, NUL and dots become '_' (runs collapse).
export const folderName = (name) => (String(name ?? '').trim()
  ? String(name).trim().replace(/[\\/]/g, '_').replace(/[\0/.]+/g, '_')
  : 'Document');

function parse(argv) {
  const o = { root: 'Assets/_Project/UI', screensPage: 'Screens', prefab: {}, renders: true, reference: true };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--attach') o.attach = /^\d+$/.test(argv[i + 1] ?? '') ? Number(argv[++i]) : 7980;
    else if (a === '--no-renders') o.renders = false;
    else if (a === '--no-reference') o.reference = false;
    else if (a === '--dry-run') o.dryRun = true;
    else if (a === '--prefab') { const [f, p] = String(argv[++i]).split('='); o.prefab[f] = p; }
    else if (['--unity', '--file', '--document', '--root', '--fills', '--doc-name', '--screens-page'].includes(a)) {
      o[a.slice(2).replace(/-(\w)/g, (_, c) => c.toUpperCase())] = argv[++i];
    } else throw new Error(`unknown argument ${a}`);
  }
  if (!o.unity || (!o.file && o.attach === undefined)) {
    throw new Error('usage: figcraft_to_rest.mjs --unity <project> (--file <x.figcraft> | --attach [port] [--document <id|path>]) [--root <AssetsRootFolder>] [--fills <ImageFillFolder>] [--doc-name <name>] [--prefab Frame=Prefab] [--screens-page Screens] [--no-renders] [--no-reference] [--dry-run]');
  }
  return o;
}

function imageBytes(archive, hash, dest) {
  const bytes = execFileSync('unzip', ['-p', archive, `images/${hash}`], { maxBuffer: MAX_BYTES });
  if (!bytes.length) throw new Error(`image ${hash} is not in ${archive}`);
  const png = bytes.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]));
  if (png) { writeFileSync(dest, bytes); return; }
  const tmp = `${dest}.src`;
  writeFileSync(tmp, bytes);
  execFileSync('sips', ['-s', 'format', 'png', tmp, '--out', dest], { stdio: 'pipe' });
  execFileSync('rm', ['-f', tmp]);
}

async function main(argv) {
  const o = parse(argv);
  const { connect } = await import(pathToFileURL(HYGIENE).href);
  const client = await connect({ attach: o.attach ?? null });
  try {
    let document = o.document;
    if (o.file) document = (await client.call('open_file', { path: resolve(o.file) }))?.document?.id ?? document;
    const docArg = document === undefined ? {} : { document };
    const doc = await client.call('inspect_document', { allPages: true, depth: 1000, maxBytes: MAX_BYTES, ...docArg });
    (function cut(n) { if (n.truncated) throw new Error(`FigCraft cut the tree at ${n.name ?? n.id}`); for (const c of n.children ?? []) cut(c); })({ children: doc.pages });
    const archive = o.file ? resolve(o.file) : doc.path;
    const docName = o.docName ?? doc.name ?? basename(archive ?? 'Document', '.figcraft');
    const { file, images, renders } = convertDocument(doc, { name: docName });
    const unity = resolve(o.unity);
    const at = (...p) => join(unity, ...p);
    const fills = o.fills ?? `${o.root}/Sprites`;
    const plan = {
      document: at('Assets', 'FigmaOutput.json'),
      images: images.map((h) => at(fills, folderName(docName), `${h}.png`)),
      renders: o.renders ? renders.map((r) => at(o.root, 'ServerRenderedImages', `${safe(r.restId)}.png`)) : [],
      references: o.reference ? screenFrames(doc, o.screensPage).map((f) => at('Library', 'FigmaVisualCheck', o.prefab[f.name] ?? folderName(f.name), 'figma.png')) : [],
    };
    if (o.dryRun) {
      process.stdout.write(JSON.stringify({ docName, ...plan, counts: { images: images.length, renders: plan.renders.length } }, null, 2) + '\n');
      return 0;
    }
    if (images.length && (!archive || !existsSync(archive))) throw new Error('image fills need the saved .figcraft file: save it first, or pass --file');
    mkdirSync(dirname(plan.document), { recursive: true });
    writeFileSync(plan.document, JSON.stringify(file, null, 1));
    images.forEach((h, i) => { mkdirSync(dirname(plan.images[i]), { recursive: true }); imageBytes(archive, h, plan.images[i]); });
    const exportPng = async (id, path) => {
      mkdirSync(dirname(path), { recursive: true });
      await client.call('export', { ids: [Number(id)], format: 'png', scale: 1, includeBoundingBox: true, path, ...docArg });
    };
    if (o.renders) for (let i = 0; i < renders.length; i++) await exportPng(renders[i].figcraftId, plan.renders[i]);
    if (o.reference) {
      const frames = screenFrames(doc, o.screensPage);
      for (let i = 0; i < frames.length; i++) await exportPng(frames[i].id, plan.references[i]);
    }
    process.stdout.write(`wrote ${plan.document}\n${images.length} image fills, ${plan.renders.length} renders, ${plan.references.length} visual-check references\n`);
    return 0;
  } finally {
    client.close();
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main(process.argv.slice(2)).then((c) => { process.exitCode = c; }, (e) => { process.stderr.write(`${e.message}\n`); process.exitCode = 2; });
}
