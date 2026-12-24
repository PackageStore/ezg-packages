import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { spawnSync } from "node:child_process";
import { test } from "node:test";
import { axes, checkLessons, checkProfile, dedupe, learned, take, unread } from "./lessons.mjs";

const SCRIPT = join(import.meta.dirname, "lessons.mjs");
const run = (args, input = "") => spawnSync("node", [SCRIPT, ...args], { input, encoding: "utf8" });

test("learned reads LEARNED lines with a one-word or a many-word lens", () => {
  const report = [
    "VERDICT: PASS",
    "LEARNED silhouette tail-fin-read: the fin reads only at 1.2x its concept width; measure at the smallest size → rule",
    "- `LEARNED axes and origin turret-pivot: the turret pivots at its ring, not its centre → rule`",
    "LEARNED Evidence clay-copy-light: light the clay copy from the game camera, not the top → method",
    "LEARNED none",
    "LEARNED rig Bad_Key: not a key → rule",
  ].join("\n");
  assert.deepEqual(learned(report).map((l) => [l.lens, l.key, l.kind]), [
    ["silhouette", "tail-fin-read", "rule"],
    ["axes and origin", "turret-pivot", "rule"],
    ["Evidence", "clay-copy-light", "method"],
  ]);
  assert.deepEqual(unread(report), ["LEARNED rig Bad_Key: not a key → rule"], "a line that cannot be read is named, `LEARNED none` is not");
});

test("take adds a new key under its lens and rewrites a known key in place", () => {
  const first = take("", "LEARNED budget crate-tris: the crate is 300 tris → rule");
  assert.equal(first.added, 1);
  assert.match(first.text, /^# Lessons\n/);
  assert.match(first.text, /## budget\n- crate-tris {2}the crate is 300 tris {2}→ rule\n$/);
  const second = take(first.text, "LEARNED BUDGET crate-tris: the crate is 240 tris → rule\nLEARNED paint lid-tint: the lid keeps its grey → rule");
  assert.deepEqual([second.added, second.rewritten], [1, 1]);
  assert.equal(second.text.match(/crate-tris/g).length, 1);
  assert.match(second.text, /the crate is 240 tris/);
  assert.match(second.text, /## paint\n- lid-tint/);
});

test("dedupe keeps the last line of a key and one copy of a repeated line", () => {
  const text = "# T\n\n## rig\n- a-b  old  → rule\n- Evidence  legacy line\n- a-b  new  → rule\n- Evidence  legacy line\n\n## paint\n- a-b  other lens  → rule\n";
  const { text: out, dropped } = dedupe(text);
  assert.equal(dropped, 2);
  assert.equal(out, "# T\n\n## rig\n- Evidence  legacy line\n- a-b  new  → rule\n\n## paint\n- a-b  other lens  → rule\n");
  const merged = dedupe("# T\n\n## Rig\n- a-b  ours  → method\n\n## rig\n- a-b  theirs  → method\n- c-d  kept  → rule\n");
  assert.equal(merged.dropped, 1, "a merge that left the same lens heading twice");
  assert.equal(merged.text, "# T\n\n## Rig\n- a-b  theirs  → method\n- c-d  kept  → rule\n");
});

test("checkLessons reports a full section, legacy lines, a repeated key and a long line", () => {
  const lines = Array.from({ length: 4 }, (_, i) => `- key-${i}  lesson ${i}  → rule`);
  const text = `# T\n\n- Evidence  an old line with no key\n\n## rig\n${lines.join("\n")}\n- key-1  again  → method\n- long-one  ${"x".repeat(60)}  → rule\n`;
  const { sections, entries, problems } = checkLessons(text, { maxLines: 5, maxChars: 50 });
  assert.deepEqual([sections, entries], [1, 7]);
  assert.deepEqual(problems, ["FOLD rig: 6 lines (max 5)", "LONG long-one: 80 characters (max 50)", "LEGACY 1 lines with no `<key>  …  → rule|method`", "DUP rig key-1 ×2"]);
  assert.deepEqual(checkLessons("# T\n\nInbox.\n").problems, []);
  assert.deepEqual(checkLessons("# T\n\n## rig\n- a-b  one  → rule\n\n## paint\n- a-b  other lens  → rule\n").problems, [], "one key under two lenses is two lessons");
});

test("checkProfile counts settled axes, unknown ones, repo axes and values with no source", () => {
  const names = axes("| Axis | Values |\n| --- | --- |\n| `monet` | a |\n| `platform` | b |\n| `render` | c |\n");
  assert.deepEqual(names, ["monet", "platform", "render"]);
  const text = '# Game profile\nplatform: mobile  (repo: ProjectSettings/ProjectSettings.asset)\nrender: 3d\nmonet: unknown\nx-session-length: short  (owner: "two minutes a session")\n';
  assert.deepEqual(checkProfile(text, names), { settled: 1, total: 3, unknown: ["monet", "render"], extra: ["x-session-length"], unsourced: ["render"] });
  const long = 'monet: ad-first, IAP later  (owner: "<the words>")\nx-screen: portrait, one hand  (repo: CLAUDE.md)\n';
  assert.deepEqual(checkProfile(long, names), { settled: 1, total: 3, unknown: ["platform", "render"], extra: ["x-screen"], unsourced: [] }, "a value of several words");
});

test("the command line writes the inbox, cleans a merge and exits 1 when a fold is due", () => {
  const root = mkdtempSync(join(tmpdir(), "lessons-"));
  const file = join(root, ".claude/skills/mesh/references/lessons.md");
  mkdirSync(dirname(file), { recursive: true });
  assert.equal(run(["take", file], "LEARNED rig a-b: one → rule\nLEARNED rig a-b: two → rule\n").stdout.trim(), "added 1, rewritten 1");
  assert.match(readFileSync(file, "utf8"), /- a-b {2}two {2}→ rule/);
  writeFileSync(file, `${readFileSync(file, "utf8")}- a-b  three  → rule\n`);
  assert.equal(run(["dedupe", file]).stdout.trim(), "dropped 1");
  const check = run(["check", root]);
  assert.equal(check.status, 1);
  assert.match(check.stdout, /lessons \.claude\/skills\/mesh\/references\/lessons\.md: 1 sections, 1 lines, ok/);
  assert.match(check.stdout, /profile \.claude\/game-profile\.md: none/);
  writeFileSync(join(root, ".claude/game-profile.md"), "# Game profile\nplatform: mobile  (repo: Packages/manifest.json)\n");
  assert.equal(run(["check", root]).status, 0);
  const bad = run(["take", file], "LEARNED rig Bad_Key: nope → rule\nLEARNED rig c-d: fine → rule\n");
  assert.equal(bad.status, 1);
  assert.match(bad.stdout, /^added 1, rewritten 0\nskipped: LEARNED rig Bad_Key: nope → rule$/m);
  assert.equal(run(["nope"]).status, 64);
});
