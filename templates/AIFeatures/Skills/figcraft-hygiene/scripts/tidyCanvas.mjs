// S-10: a page reads at one glance. Masters sit in family sections; the page and every
// section are packed in rows about ASPECT wide per tall, at most GAP apart; every child of
// a section lies inside the section's box.
//
// checkPage(page) reads a page tree (FigCraft JSON: the page with its children and each
// section's children; x/y of a section child are relative to the section) and returns
// { pass, rows, overlaps, wideGaps, longRows, looseMasters, outside }.
// tidyPage(client, pageId, opts) moves masters into family sections (made when missing),
// deletes empty sections, packs every section from PAD, fits it, then packs the page,
// through FigCraft commands; then checks again.
//
// CLI: node tidyCanvas.mjs (--file <x.figcraft> | --attach [port]) [--document <id|path>]
//        --page <name|id> [--mode check|tidy] [--save]
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { connect } from './figcraft-client.mjs';

export const GAP = 100;
export const PAD = 100;
const ASPECT = 1.6;
const SLACK = 1.25;
const STEPS = 60;
const TOL = 0.5;

const label = (n) => ({ id: String(n.id), name: n.name });
export const isMaster = (n) => n.type === 'COMPONENT' || n.type === 'COMPONENT_SET';
export const family = (n) => n.name.split(/[-/]/)[0].trim() || n.name;
const sectionsOf = (page) => (page.children ?? []).filter((n) => n.type === 'SECTION');

export function misplacedMasters(page) {
  return [
    ...(page.children ?? []).filter(isMaster),
    ...sectionsOf(page).flatMap((s) => (s.children ?? []).filter((n) => isMaster(n) && family(n) !== s.name)),
  ];
}

function rowsOf(nodes) {
  const rows = [];
  for (const n of nodes.slice().sort((a, b) => a.y - b.y || a.x - b.x)) {
    const row = rows[rows.length - 1];
    if (row && n.y < row.bottom) {
      row.nodes.push(n);
      row.bottom = Math.max(row.bottom, n.y + n.height);
    } else {
      rows.push({ nodes: [n], top: n.y, bottom: n.y + n.height });
    }
  }
  for (const row of rows) row.nodes.sort((a, b) => a.x - b.x || a.y - b.y);
  return rows;
}

// Sections and masters pack tallest first, so a short block never sits beside a tall one; screens keep reading order.
function packOrder(nodes) {
  const read = rowsOf(nodes).flatMap((r) => r.nodes);
  return nodes.every((n) => n.type === 'SECTION' || isMaster(n)) ? read.sort((a, b) => b.height - a.height) : read;
}

function shelves(seq, limit) {
  const spots = [];
  let x = 0, y = 0, h = 0, w = 0;
  for (const n of seq) {
    if (x > 0 && x + n.width > limit) {
      x = 0;
      y = Math.round(y + h + GAP);
      h = 0;
    }
    spots.push([x, y]);
    w = Math.max(w, x + n.width);
    x = Math.round(x + n.width + GAP);
    h = Math.max(h, n.height);
  }
  return { spots, w, h: y + h };
}

// The row limit whose packed extent comes closest to ASPECT wide per tall.
export function plan(nodes) {
  const seq = packOrder(nodes);
  const widest = Math.max(...seq.map((n) => n.width));
  const total = seq.reduce((s, n) => s + n.width + GAP, -GAP);
  let best = null;
  for (let i = 0; i <= STEPS; i++) {
    const limit = widest * Math.pow(Math.max(1, total / widest), i / STEPS);
    const s = shelves(seq, limit);
    const miss = Math.abs(Math.log(s.w / Math.max(1, s.h) / ASPECT));
    if (!best || miss < best.miss - 1e-9) best = { ...s, seq, limit, miss };
  }
  return best;
}

export function checkPage(page) {
  const overlaps = [], wideGaps = [], longRows = [], outside = [];
  function checkInside(section) {
    for (const n of section.children ?? []) {
      const past = { left: -n.x, top: -n.y, right: n.x + n.width - section.width, bottom: n.y + n.height - section.height };
      if (Object.values(past).every((d) => d <= TOL)) continue;
      const by = {};
      for (const k in past) by[k] = Math.max(0, Math.round(past[k]));
      outside.push({ ...label(n), in: label(section), ...by });
    }
  }
  function checkContainer(container) {
    const nodes = (container.children ?? []).slice();
    if (!nodes.length) return [];
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i], b = nodes[j];
        if (a.x < b.x + b.width - TOL && b.x < a.x + a.width - TOL && a.y < b.y + b.height - TOL && b.y < a.y + a.height - TOL) {
          overlaps.push([label(a), label(b)]);
        }
      }
    }
    const rows = rowsOf(nodes);
    const limit = plan(nodes).limit;
    const where = label(container);
    rows.forEach((row, r) => {
      let right = row.nodes[0].x + row.nodes[0].width;
      for (let i = 1; i < row.nodes.length; i++) {
        const n = row.nodes[i];
        const gap = n.x - right;
        if (gap > GAP + TOL) wideGaps.push({ in: where, row: r, before: label(n), gap: Math.round(gap) });
        right = Math.max(right, n.x + n.width);
      }
      const width = right - row.nodes[0].x;
      if (row.nodes.length > 1 && width > SLACK * limit + TOL) longRows.push({ in: where, row: r, width: Math.round(width), limit: Math.round(limit) });
      if (r > 0) {
        const gap = row.top - rows[r - 1].bottom;
        if (gap > GAP + TOL) wideGaps.push({ in: where, row: r, above: true, gap: Math.round(gap) });
      }
    });
    return rows;
  }
  const rows = checkContainer(page);
  for (const s of sectionsOf(page)) {
    checkContainer(s);
    checkInside(s);
  }
  const looseMasters = misplacedMasters(page).map((n) => ({ ...label(n), family: family(n) }));
  return {
    pass: !overlaps.length && !wideGaps.length && !longRows.length && !looseMasters.length && !outside.length,
    rows: rows.map((row) => row.nodes.map((n) => n.name)),
    overlaps, wideGaps, longRows, looseMasters, outside,
  };
}

/** The node.set steps that pack `nodes` from (x0, y0); returns the packed extent too. */
export function packSteps(nodes, x0, y0) {
  const p = plan(nodes);
  const steps = [];
  p.seq.forEach((n, i) => {
    const x = x0 + p.spots[i][0], y = y0 + p.spots[i][1];
    if (Math.abs(n.x - x) > TOL || Math.abs(n.y - y) > TOL) steps.push({ command: 'node.set', params: { ids: [n.id], props: { x, y } } });
    n.x = x;
    n.y = y;
  });
  return { steps, w: p.w, h: p.h };
}

const FIELDS = ['name', 'type', 'x', 'y', 'width', 'height'];
export async function readPage(client, pageId, document) {
  const doc = document === undefined ? {} : { document };
  return client.call('get_node', { id: pageId, depth: 2, fields: FIELDS, maxBytes: 64 * 1024 * 1024, ...doc });
}

export async function tidyPage(client, pageId, { document } = {}) {
  const doc = document === undefined ? {} : { document };
  const run = (command, params) => client.call('run_command', { command, params, ...doc });
  let page = await readPage(client, pageId, document);
  for (const n of misplacedMasters(page)) {
    let section = sectionsOf(page).find((s) => s.name === family(n));
    if (!section) {
      const made = await client.call('create_node', {
        type: 'section', name: family(n), x: n.x, y: n.y, width: n.width + 2 * PAD, height: n.height + 2 * PAD, select: false, ...doc,
      });
      section = { id: made.id ?? made?.node?.id, name: family(n) };
    }
    await run('node.reparent', { ids: [n.id], parent: section.id });
    page = await readPage(client, pageId, document);
  }
  const steps = [];
  for (const s of sectionsOf(page)) {
    if (!(s.children ?? []).length) {
      steps.push({ command: 'edit.delete', params: { ids: [s.id] } });
      continue;
    }
    const packed = packSteps(s.children.slice(), PAD, PAD);
    steps.push(...packed.steps, { command: 'node.set', params: { ids: [s.id], props: { width: packed.w + 2 * PAD, height: packed.h + 2 * PAD } } });
  }
  if (steps.length) await client.call('batch', { commands: steps, label: 'Tidy canvas: sections', ...doc });
  page = await readPage(client, pageId, document);
  const top = (page.children ?? []).slice();
  if (top.length) {
    const packed = packSteps(top, Math.round(Math.min(...top.map((n) => n.x))), Math.round(Math.min(...top.map((n) => n.y))));
    if (packed.steps.length) await client.call('batch', { commands: packed.steps, label: 'Tidy canvas: page', ...doc });
  }
  return checkPage(await readPage(client, pageId, document));
}

export async function findPage(client, nameOrId, document) {
  const doc = document === undefined ? {} : { document };
  const d = await client.call('inspect_document', { allPages: true, depth: 0, fields: ['name', 'type'], ...doc });
  const pages = d.pages ?? [];
  const page = pages.find((p) => p.name === nameOrId || String(p.id) === String(nameOrId));
  if (!page) throw new Error(`no page ${nameOrId}; pages: ${pages.map((p) => p.name).join(', ')}`);
  return page;
}

async function main(argv) {
  const o = { mode: 'check' };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--save') o.save = true;
    else if (a === '--attach') o.attach = /^\d+$/.test(argv[i + 1] ?? '') ? argv[++i] : 7980;
    else if (['--file', '--page', '--mode', '--document'].includes(a)) o[a.slice(2)] = argv[++i];
    else throw new Error(`unknown argument ${a}`);
  }
  if (!o.page || (!o.file && !o.attach)) throw new Error('usage: tidyCanvas.mjs (--file <x.figcraft> | --attach [port]) [--document <id|path>] --page <name|id> [--mode check|tidy] [--save]');
  const client = await connect({ attach: o.attach ?? null });
  try {
    let document = o.document;
    if (o.file) {
      const opened = await client.call('open_file', { path: resolve(o.file) });
      document = opened?.document?.id ?? document;
    }
    const page = await findPage(client, o.page, document);
    const result = o.mode === 'tidy' ? await tidyPage(client, page.id, { document }) : checkPage(await readPage(client, page.id, document));
    if (o.mode === 'tidy' && o.save) await client.call('save_file', document === undefined ? {} : { document });
    process.stdout.write(JSON.stringify({ mode: o.mode, page: page.name, ...result }, null, 2) + '\n');
    return result.pass ? 0 : 1;
  } finally {
    client.close();
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main(process.argv.slice(2)).then((c) => { process.exitCode = c; }, (e) => { process.stderr.write(`${e.message}\n`); process.exitCode = 2; });
}
