// node --test .claude/skills/director-setup/scripts/recheck.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const script = path.join(path.dirname(fileURLToPath(import.meta.url)), 'recheck.mjs');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'director-recheck-'));
test.after(() => fs.rmSync(tmp, { recursive: true, force: true }));

const repoWith = (name, files) => {
  const repo = path.join(tmp, name);
  for (const [f, text] of Object.entries(files)) {
    fs.mkdirSync(path.dirname(path.join(repo, f)), { recursive: true });
    fs.writeFileSync(path.join(repo, f), text);
  }
  execFileSync('git', ['init', '-q', repo]);
  execFileSync('git', ['-C', repo, 'add', '-A']);
  return repo;
};
const run = repo => { const r = spawnSync(process.execPath, [script, repo], { encoding: 'utf8' }); return { code: r.status, out: r.stdout, err: r.stderr }; };

const config = `export const DIRECTORS = [
  { title: "Mesh", director: "three-d-artist", brief: "mesh-craft", ledger: ".claude/mesh-ledger.md", paths: [/^assets\\/models\\//], commands: [], tools: [] },
  { title: "Animation", director: "animator", brief: "animation", ledger: ".claude/anim-ledger.md", paths: [/^src\\/anim\\//g], commands: [], tools: [] },
];
`;

test('lists the cited files that no path of the row matches', () => {
  const repo = repoWith('gaps', {
    '.claude/directors.mjs': config,
    '.claude/mesh-ledger.md': '# Mesh ledger\n- 2026-01-01  FAIL  unit-silhouette  the blade reads thin  →  `src/view/UnitView.js`, assets/models/unit.glb\n- 2026-01-02  PASS  unit-scale  →  Swing.js, missing.js, 1.5\n',
    '.claude/anim-ledger.md': '# Animation ledger\n- 2026-01-03  FAIL  swing-contact-late  →  src/anim/Swing.js\n',
    'assets/models/unit.glb': 'x', 'src/view/UnitView.js': 'x', 'src/anim/Swing.js': 'x', 'src/anim/Idle.js': 'x',
  });
  const r = run(repo);
  assert.equal(r.code, 1, r.err);
  assert.deepEqual(r.out.trim().split('\n'), [
    'three-d-artist  .claude/mesh-ledger.md  cited 3  uncovered 2',
    '  src/anim/Swing.js  (a path of animator matches it)',
    '  src/view/UnitView.js',
    'animator  .claude/anim-ledger.md  cited 1  uncovered 0',
  ]);
});

test('says when a row has no ledger, and skips a row with no triggers', () => {
  const repo = repoWith('rows', {
    '.claude/directors.mjs': `export const DIRECTORS = [
  { title: "Mesh", director: "three-d-artist", brief: "mesh-craft", ledger: ".claude/mesh-ledger.md", paths: [/^assets\\//], commands: [], tools: [] },
  { title: "Animation", director: "animator", brief: "animation", ledger: ".claude/anim-ledger.md", paths: [], commands: [], tools: [] },
];
`,
    '.claude/anim-ledger.md': '- 2026-01-04  FAIL  idle-pop  →  src/anim/Idle.js\n',
    'src/anim/Idle.js': 'x',
  });
  const r = run(repo);
  assert.equal(r.code, 0, r.out + r.err);
  assert.deepEqual(r.out.trim().split('\n'), [
    'three-d-artist  no ledger at .claude/mesh-ledger.md',
    'animator  no triggers: the hook never asks for it',
  ]);
});

test('exits 0 when every cited file is covered, and skips a basename that two files share', () => {
  const repo = repoWith('clean', {
    '.claude/directors.mjs': config,
    '.claude/mesh-ledger.md': '- 2026-01-01  PASS  prop-scale  →  assets/models/a/crate.glb, View.js\n',
    'assets/models/a/crate.glb': 'x', 'src/a/View.js': 'x', 'src/b/View.js': 'x',
  });
  const r = run(repo);
  assert.equal(r.code, 0, r.out + r.err);
  assert.match(r.out, /^three-d-artist {2}\.claude\/mesh-ledger\.md {2}cited 1 {2}uncovered 0$/m);
});

test('a repo with no directors file, or one that does not load, is a usage error', () => {
  assert.equal(run(repoWith('none', { 'a.txt': 'x' })).code, 64);
  const broken = run(repoWith('broken', { '.claude/directors.mjs': 'export const DIRECTORS = [' }));
  assert.equal(broken.code, 64);
  assert.match(broken.err, /does not load/);
});
