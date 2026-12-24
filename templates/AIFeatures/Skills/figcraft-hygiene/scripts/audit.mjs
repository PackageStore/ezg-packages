import { readFileSync, writeFileSync } from 'node:fs';
import { join, dirname, resolve, basename } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { connect } from './figcraft-client.mjs';
import { adapt, assertWhole } from './adapt.mjs';
import { checkPage, readPage } from './tidyCanvas.mjs';
import {
  loadTable, loadCodes, loadDebt, resolveRows, validateDebt, applyDebt, verdict, ConfigError,
  boundNameRegex, dropBoundNames,
} from './rules.mjs';

const H = join(dirname(fileURLToPath(import.meta.url)), '..');
const TARGET_MODES = ['screens', 'page', 'nodes'];
const MAX_BYTES = 64 * 1024 * 1024;
const DEEP = 1000;

const USAGE = `usage: node audit.mjs --project <project.json>
                 (--file <x.figcraft> | --attach [port] | --from-json <inspect.json>) [--document <id|path>]
                 (--screens A,B | --page <name> | --nodes 12,34 | --jobs <jobs.json>)
                 [--rules S-3,V-5] [--fail-on block|any|none] [--json <out>]

Source: --file opens a .figcraft file headless; --attach drives the running FigCraft app
(default port 7980; --document picks an open file, else the one in front); --from-json reads an
inspect_document dump made with allPages: true and enough depth (offline; S-10 runs on it too).
The project's "file" key stands in for --file when no source flag is given.

--jobs runs several audits over one connection. jobs.json is an array of
  {"name": "...", "screens" | "page" | "nodes": ..., "rules": [...], "json": "<out>"}

exit: 0 policy passed, 1 findings failed --fail-on, 2 usage/config/debt error, 3 FigCraft unreachable`;

export function parseArgs(argv) {
  const opts = { failOn: 'block' };
  const valued = {
    '--project': 'project', '--screens': 'screens', '--page': 'page', '--nodes': 'nodes',
    '--rules': 'rules', '--fail-on': 'failOn', '--json': 'json', '--jobs': 'jobs',
    '--file': 'file', '--from-json': 'fromJson', '--document': 'document',
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--help' || a === '-h') { opts.help = true; continue; }
    if (a === '--attach') {
      opts.attach = /^\d+$/.test(argv[i + 1] ?? '') ? Number(argv[++i]) : 7980;
      continue;
    }
    const key = valued[a];
    if (!key) throw new ConfigError(`unknown argument ${a}`);
    const v = argv[++i];
    if (v === undefined || v.startsWith('--')) throw new ConfigError(`${a} needs a value`);
    opts[key] = v;
  }
  if (opts.help) return opts;
  if (!opts.project) throw new ConfigError('--project is required');
  const modes = [...TARGET_MODES, 'jobs'].filter((k) => opts[k] !== undefined);
  if (modes.length !== 1) throw new ConfigError('give exactly one of --screens, --page, --nodes, --jobs');
  if (['file', 'attach', 'fromJson'].filter((k) => opts[k] !== undefined).length > 1) {
    throw new ConfigError('give at most one of --file, --attach, --from-json');
  }
  if (!['block', 'any', 'none'].includes(opts.failOn)) throw new ConfigError('--fail-on must be block, any or none');
  for (const k of ['screens', 'nodes', 'rules']) {
    if (opts[k] !== undefined) opts[k] = opts[k].split(',').map((s) => s.trim()).filter(Boolean);
  }
  return opts;
}

function readJson(path) {
  let text;
  try { text = readFileSync(path, 'utf8'); } catch (e) { throw new ConfigError(`cannot read ${path}: ${e.message}`); }
  try { return JSON.parse(text); } catch (e) { throw new ConfigError(`invalid JSON in ${path}: ${e.message}`); }
}

// debtKey names the debt file (<debtDir>/<debtKey>.json); it defaults to the .figcraft file's base name.
function loadProject(path) {
  const project = readJson(path);
  for (const k of ['screensPage', 'debtDir']) {
    if (typeof project[k] !== 'string' || !project[k]) throw new ConfigError(`${path}: missing ${k}`);
  }
  const base = dirname(path);
  if (project.file) project.file = resolve(base, project.file);
  project.debtKey = project.debtKey || (project.file ? basename(project.file).replace(/\.[^.]+$/, '') : '');
  if (!project.debtKey) throw new ConfigError(`${path}: missing debtKey (or file)`);
  project.nineSlice = project.nineSliceRegistry ? readJson(resolve(base, project.nineSliceRegistry)) : {};
  project.debtDir = resolve(base, project.debtDir);
  return project;
}

const idList = (v) => (Array.isArray(v) ? v : String(v).split(',')).map((s) => String(s).trim()).filter(Boolean);

export function loadJobs(path) {
  const jobs = readJson(path);
  if (!Array.isArray(jobs) || !jobs.length) throw new ConfigError(`${path}: expected a non-empty array of jobs`);
  return jobs.map((j, i) => {
    const at = `${path}[${i}]`;
    if (typeof j?.name !== 'string' || !j.name) throw new ConfigError(`${at}: missing name`);
    if (TARGET_MODES.filter((k) => j[k] !== undefined).length !== 1) throw new ConfigError(`${at}: give exactly one of screens, page, nodes`);
    const job = { name: j.name };
    if (j.page !== undefined) job.page = String(j.page);
    if (j.screens !== undefined) job.screens = idList(j.screens);
    if (j.nodes !== undefined) job.nodes = idList(j.nodes);
    if (j.rules !== undefined) job.rules = idList(j.rules);
    if (j.json !== undefined) job.json = String(j.json);
    return job;
  });
}

const readHere = (...p) => readFileSync(join(H, ...p), 'utf8');

/** Loads prelude.js and the predicate files into one scope; returns {PREDICATES, finding}. */
export function loadPredicates(files) {
  const src = ['prelude.js', ...files].map((f) => readHere('predicates', f)).join('\n');
  return new Function(`${src}\nreturn { PREDICATES, finding };`)();
}

export async function runEval(rows, roots, project) {
  const evalRows = rows.filter((r) => r.engine === 'eval');
  if (!evalRows.length) return [];
  const { PREDICATES, finding } = loadPredicates([...new Set(evalRows.map((r) => r.eval.predicate))]);
  const ctx = { project, finding, targets: roots };
  const out = [];
  for (const root of roots) {
    for (const row of evalRows) {
      try {
        out.push(...await PREDICATES[row.id](root, row.params ?? {}, ctx));
      } catch (e) {
        out.push(finding(row.id, root, `rule ${row.id} failed: ${e?.message ?? e}`));
      }
    }
  }
  return out;
}

export function mapTidy(result, page) {
  const out = [];
  for (const [a, b] of result.overlaps ?? []) out.push({ rule: 'S-10', nodeId: b.id, name: b.name, path: b.name, detail: `overlaps ${a.name}` });
  for (const g of result.wideGaps ?? []) {
    const where = g.in ?? page;
    if (g.above) out.push({ rule: 'S-10', nodeId: where.id, name: where.name, path: where.name, detail: `row ${g.row} sits ${g.gap} px below the previous row` });
    else out.push({ rule: 'S-10', nodeId: g.before.id, name: g.before.name, path: g.before.name, detail: `${g.gap} px from its left neighbour in row ${g.row}` });
  }
  for (const l of result.longRows ?? []) out.push({ rule: 'S-10', nodeId: l.in.id, name: l.in.name, path: l.in.name, detail: `row ${l.row} is ${l.width} px wide, over its ${l.limit} px row limit` });
  for (const m of result.looseMasters ?? []) out.push({ rule: 'S-10', nodeId: m.id, name: m.name, path: m.name, detail: `master is not in its family section ${m.family}` });
  for (const o of result.outside ?? []) {
    const by = ['left', 'top', 'right', 'bottom'].filter((k) => o[k] > 0).map((k) => `${k} ${o[k]} px`).join(', ');
    out.push({ rule: 'S-10', nodeId: o.id, name: o.name, path: `${o.in.name} / ${o.name}`, detail: `lies outside the box of its section ${o.in.name} (${by})` });
  }
  return out;
}

// --- Where the tree comes from: a live FigCraft session or a dump on disk. ---

function findIn(tree, id) {
  let hit = null;
  (function walk(n) {
    if (hit) return;
    if (String(n.id) === String(id)) { hit = n; return; }
    for (const c of n.children ?? []) walk(c);
  })(tree);
  return hit;
}

function liveSource(client, document) {
  const doc = document === undefined ? {} : { document };
  let outline = null;
  return {
    async pages() {
      outline ??= await client.call('inspect_document', { allPages: true, depth: DEEP, fields: ['name', 'type'], maxBytes: MAX_BYTES, ...doc });
      return outline.pages ?? [];
    },
    async styles() {
      return (await client.call('inspect_document', { depth: 0, fields: [], ...doc })).styles ?? [];
    },
    async node(id) {
      const raw = await client.call('get_node', { id: Number.isNaN(Number(id)) ? id : Number(id), depth: DEEP, maxBytes: MAX_BYTES, ...doc });
      assertWhole(raw, `node ${id}`);
      return raw;
    },
    async page(id) { return readPage(client, Number(id), document); },
  };
}

function dumpSource(dump) {
  const d = dump.document ?? dump;
  return {
    async pages() { return d.pages ?? []; },
    async styles() { return d.styles ?? []; },
    async node(id) {
      for (const p of d.pages ?? []) {
        const hit = findIn(p, id);
        if (hit) { assertWhole(hit, `node ${id}`); return hit; }
      }
      return null;
    },
    async page(id) { return (d.pages ?? []).find((p) => String(p.id) === String(id)); },
  };
}

export async function resolveTargets(source, job, project) {
  const pages = await source.pages();
  if (job.nodes) {
    const targets = [], missing = [];
    for (const id of job.nodes) {
      const page = pages.find((p) => findIn(p, id));
      const n = page && findIn(page, id);
      if (n) targets.push({ id: String(n.id), name: n.name, pageId: String(page.id), pageName: page.name });
      else missing.push(id);
    }
    return { targets, missing };
  }
  const pageName = job.page ?? project.screensPage;
  const page = pages.find((p) => p.name === pageName);
  if (!page) throw new ConfigError(`no page named ${pageName}`);
  const frames = [];
  (function take(nodes) {
    for (const n of nodes ?? []) {
      if (n.type === 'FRAME') frames.push(n);
      else if (n.type === 'SECTION') take(n.children);
    }
  })(page.children);
  const hit = job.screens ? frames.filter((n) => job.screens.includes(n.name)) : frames;
  const missing = job.screens ? job.screens.filter((w) => !frames.some((n) => n.name === w)) : [];
  return { targets: hit.map((n) => ({ id: String(n.id), name: n.name, pageId: String(page.id), pageName: page.name })), missing };
}

function summarize(rows, kept, doc) {
  const lines = [];
  for (const r of rows) lines.push(`${r.id}  ${r.blocks ? 'blocks' : 'warns '}  ${r.engine.padEnd(6)}  ${kept.filter((f) => f.rule === r.id).length}`);
  for (const f of kept) lines.push(`${f.rule} ${f.blocks ? '[block]' : '[warn]'} ${f.path} - ${f.detail} (${f.nodeId})`);
  for (const w of doc.warnings) lines.push(`warning: ${w}`);
  lines.push(`debt: ${doc.debt.waived.length} waived, ${doc.debt.stale.length} stale`);
  for (const s of doc.debt.stale) lines.push(`stale debt: ${s.rule} ${s.nodeId} (${s.code})`);
  lines.push(doc.pass ? 'PASS' : 'FAIL');
  return lines.join('\n');
}

export async function auditJob(source, job, rows, ctx) {
  const { project, debt, boundNames, failOn } = ctx;
  const selected = new Set(rows.map((r) => r.id));
  const entries = debt.entries.filter((e) => selected.has(e.rule));
  const { targets, missing } = await resolveTargets(source, job, project);
  if (missing.length) throw new ConfigError(`not found: ${missing.join(', ')}`);
  const warnings = [];
  const styles = await source.styles();
  const roots = [];
  for (const t of targets) roots.push(adapt(await source.node(t.id), { styles }));

  const found = [...await runEval(rows, roots, project)];
  if (rows.some((r) => r.engine === 'script')) {
    const pages = new Map(targets.map((t) => [t.pageId, { id: t.pageId, name: t.pageName }]));
    for (const p of pages.values()) found.push(...mapTidy(checkPage(await source.page(p.id)), p));
  }
  const kept0 = dropBoundNames(found, rows, boundNames);
  const { kept, waived, stale } = applyDebt(kept0, entries);
  const v = verdict(kept, rows, failOn);
  const blocksOf = new Map(rows.map((r) => [r.id, r.blocks]));
  return {
    debtKey: project.debtKey,
    targets: targets.map((t) => ({ id: t.id, name: t.name })),
    rows: rows.map((r) => ({ id: r.id, blocks: r.blocks, engine: r.engine, count: kept.filter((f) => f.rule === r.id).length })),
    findings: kept.map((f) => ({ ...f, blocks: blocksOf.get(f.rule) })),
    debt: { waived, stale, errors: [] },
    warnings,
    pass: v.pass,
    exit: v.pass ? 0 : 1,
  };
}

export async function run(argv, io = {}) {
  const out = io.out ?? ((s) => process.stdout.write(s + '\n'));
  const err = io.err ?? ((s) => process.stderr.write(s + '\n'));
  let client;
  try {
    const opts = parseArgs(argv);
    if (opts.help) { out(USAGE); return 0; }
    const project = loadProject(resolve(opts.project));
    const table = loadTable(join(H, 'rules.json'));
    const codes = loadCodes(join(H, 'debt-codes.json'));
    const boundNames = boundNameRegex(project);
    const debt = loadDebt(project.debtDir, project.debtKey);
    const errors = validateDebt(debt.entries, codes, table.rules.map((r) => r.id));
    if (errors.length) throw new ConfigError(errors.join('\n'));
    const jobs = opts.jobs ? loadJobs(resolve(opts.jobs)) : [{ screens: opts.screens, page: opts.page, nodes: opts.nodes, json: opts.json }];
    const plans = jobs.map((job) => ({ job, rows: resolveRows(table, project, job.rules ?? opts.rules) }));

    let source;
    if (opts.fromJson) {
      source = dumpSource(readJson(resolve(opts.fromJson)));
    } else {
      const file = opts.file ? resolve(opts.file) : (opts.attach === undefined ? project.file : undefined);
      if (!file && opts.attach === undefined) throw new ConfigError('no source: give --file, --attach or --from-json, or set "file" in the project');
      client = await (io.connect ?? connect)({ attach: opts.attach ?? null });
      let document = opts.document;
      if (file) document = (await client.call('open_file', { path: file }))?.document?.id ?? document;
      source = liveSource(client, document);
    }

    const ctx = { project, debt, boundNames, failOn: opts.failOn };
    const docs = [];
    for (const { job, rows } of plans) {
      let doc;
      try {
        doc = await auditJob(source, job, rows, ctx);
      } catch (e) {
        if (!opts.jobs || !(e instanceof ConfigError)) throw e;
        doc = { error: e.message, pass: false, exit: 2 };
      }
      if (opts.jobs) { doc = { name: job.name, ...doc }; out(`job ${job.name}`); }
      out(doc.error ? `config error: ${doc.error}` : summarize(rows, doc.findings, doc));
      if (job.json) writeFileSync(resolve(job.json), JSON.stringify(doc, null, 2) + '\n');
      docs.push(doc);
    }
    const exit = Math.max(...docs.map((d) => d.exit));
    if (opts.jobs && opts.json) {
      writeFileSync(resolve(opts.json), JSON.stringify({ debtKey: project.debtKey, jobs: docs, pass: docs.every((d) => d.pass), exit }, null, 2) + '\n');
    }
    return exit;
  } catch (e) {
    if (e instanceof ConfigError) { err(`config error: ${e.message}`); return 2; }
    err(`figcraft error: ${e?.message ?? e}`);
    return 3;
  } finally {
    client?.close();
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  process.exitCode = await run(process.argv.slice(2));
}
