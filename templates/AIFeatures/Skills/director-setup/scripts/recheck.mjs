// Re-check of a repo that already has directors: per row, the tracked files its ledger cites that no `paths` regex of that row matches.
// A change to such a file never marks the row, so the hook never asks for its review.
// usage: node recheck.mjs [repo=.]
// Exit: 0 every cited file is covered, 1 at least one is not, 64 the repo has no .claude/directors.mjs or it does not load.
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const repo = path.resolve(process.argv[2] || '.');
const config = path.join(repo, '.claude', 'directors.mjs');
const usage = msg => { console.error(msg + '\nusage: node recheck.mjs [repo]'); process.exit(64); };
if (!fs.existsSync(config)) usage('no ' + config);
let rows;
try { rows = (await import(pathToFileURL(config).href)).DIRECTORS; } catch (e) { usage(`${config} does not load: ${e.message}`); }
if (!Array.isArray(rows)) usage(config + ' exports no DIRECTORS list');

// Files under .claude/ never mark a row, so they are left out.
const tracked = execFileSync('git', ['-C', repo, 'ls-files', '-z'], { encoding: 'utf8', maxBuffer: 1 << 28 }).split('\0').filter(f => f && !f.startsWith('.claude/'));
const byPath = new Set(tracked), byName = new Map();
for (const f of tracked) { const n = path.basename(f); byName.set(n, (byName.get(n) || []).concat(f)); }
// A cited name counts when it is a tracked path, or the basename of exactly one tracked file.
const resolve = token => {
  const t = token.replace(/^\.\//, '');
  if (byPath.has(t)) return t;
  const same = t.includes('/') ? [] : byName.get(t) || [];
  return same.length === 1 ? same[0] : null;
};
const covers = (row, file) => (row.paths || []).some(p => { p.lastIndex = 0; return p.test(file); });

let uncovered = 0;
for (const row of rows) {
  if (![row.paths, row.commands, row.tools].some(l => l && l.length)) { console.log(`${row.director}  no triggers: the hook never asks for it`); continue; }
  const ledger = path.join(repo, row.ledger || '');
  if (!row.ledger || !fs.existsSync(ledger)) { console.log(`${row.director}  no ledger at ${row.ledger}`); continue; }
  const cited = new Set((fs.readFileSync(ledger, 'utf8').match(/[\w@./-]+\.\w+/g) || []).map(resolve).filter(Boolean));
  const miss = [...cited].filter(f => !covers(row, f)).sort();
  uncovered += miss.length;
  console.log(`${row.director}  ${row.ledger}  cited ${cited.size}  uncovered ${miss.length}`);
  for (const f of miss) {
    const others = rows.filter(r => r !== row && covers(r, f)).map(r => r.director);
    console.log(`  ${f}${others.length ? `  (a path of ${others.join(', ')} matches it)` : ''}`);
  }
}
process.exit(uncovered ? 1 : 0);
