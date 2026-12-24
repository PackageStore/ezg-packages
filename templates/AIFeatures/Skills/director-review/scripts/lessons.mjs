#!/usr/bin/env node
import { existsSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join, relative, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const MAX_LINES = 12;
const MAX_CHARS = 400;
const HEADING = /^## +(.+?)\s*$/;
const ENTRY = /^- (\S+) {2,}(.*?) {2,}→ (rule|method)\s*$/;
const KEY = /^[a-z0-9][a-z0-9-]*$/;
const LEARNED = /^\s*(?:[-*>]\s*)?`?LEARNED\s+(.+?)\s+([a-z0-9][a-z0-9-]*):\s+(.+?)\s*→\s*(rule|method)`?\s*$/;
const AXIS_ROW = /^\| `([a-z-]+)` \|/;
const LEARNED_LINE = /^\s*(?:[-*>]\s*)?`?LEARNED\b(?!\s+none\b)/;
const PROFILE_LINE = /^([a-z][a-z0-9-]*):\s*(.+?)(?:\s+\((owner|repo): .+\))?\s*$/;
const PROFILE_SKILL = join(homedir(), ".claude/skills/game-profile/SKILL.md");
const TITLE = "# Lessons\n\nInbox: lines that wait for their home (`director-review` §Lessons). Empty is the normal state.\n";

export function parse(text) {
  const head = [];
  const sections = [];
  let current = null;
  for (const line of text.split("\n")) {
    const heading = HEADING.exec(line);
    if (!heading) (current?.lines ?? head).push(line);
    else if (!(current = sections.find((s) => s.lens.toLowerCase() === heading[1].toLowerCase()))) sections.push((current = { lens: heading[1], lines: [] }));
  }
  return { head, sections };
}

export function format({ head, sections }) {
  const trim = (lines) => lines.join("\n").replace(/\n+$/, "");
  const parts = [trim(head), ...sections.map((s) => `## ${s.lens}\n${trim(s.lines)}`.trimEnd())];
  return `${parts.filter(Boolean).join("\n\n")}\n`;
}

const keyOf = (line) => {
  const entry = ENTRY.exec(line);
  return entry && KEY.test(entry[1]) ? entry[1] : null;
};

const isItem = (line) => line.startsWith("- ");

export function learned(report) {
  return report.split("\n").flatMap((line) => {
    const hit = LEARNED.exec(line);
    return hit ? [{ lens: hit[1].replace(/[`*]/g, "").trim(), key: hit[2], text: hit[3], kind: hit[4] }] : [];
  });
}

export const unread = (report) => report.split("\n").filter((line) => LEARNED_LINE.test(line) && !LEARNED.test(line));

export function take(text, report) {
  const doc = parse(text || TITLE);
  const counts = { added: 0, rewritten: 0 };
  for (const { lens, key, text: lesson, kind } of learned(report)) {
    const line = `- ${key}  ${lesson}  → ${kind}`;
    let section = doc.sections.find((s) => s.lens.toLowerCase() === lens.toLowerCase());
    if (!section) doc.sections.push((section = { lens, lines: [] }));
    const at = section.lines.findIndex((l) => keyOf(l) === key);
    if (at >= 0) {
      section.lines[at] = line;
      counts.rewritten += 1;
    } else {
      section.lines.push(line);
      counts.added += 1;
    }
  }
  return { text: format(doc), ...counts };
}

export function dedupe(text) {
  const doc = parse(text);
  let dropped = 0;
  for (const section of doc.sections) {
    const lastOfKey = new Map();
    section.lines.forEach((line, i) => {
      const key = keyOf(line);
      if (key) lastOfKey.set(key, i);
    });
    const seen = new Set();
    section.lines = section.lines.filter((line, i) => {
      if (!isItem(line)) return line.trim() !== "";
      const key = keyOf(line);
      const keep = key ? lastOfKey.get(key) === i : !seen.has(line);
      seen.add(line);
      if (!keep) dropped += 1;
      return keep;
    });
  }
  return { text: format(doc), dropped };
}

export function checkLessons(text, { maxLines = MAX_LINES, maxChars = MAX_CHARS } = {}) {
  const { head, sections } = parse(text);
  const all = [{ lens: "(no lens)", lines: head }, ...sections];
  const problems = [];
  const keys = new Map();
  let entries = 0;
  let legacy = 0;
  for (const { lens, lines } of all) {
    const items = lines.filter(isItem);
    entries += items.length;
    if (items.length > maxLines) problems.push(`FOLD ${lens}: ${items.length} lines (max ${maxLines})`);
    for (const line of items) {
      const key = keyOf(line);
      if (!key) legacy += 1;
      else keys.set(`${lens} ${key}`, (keys.get(`${lens} ${key}`) ?? 0) + 1);
      if (key && line.length > maxChars) problems.push(`LONG ${key}: ${line.length} characters (max ${maxChars})`);
    }
  }
  if (legacy) problems.push(`LEGACY ${legacy} lines with no \`<key>  …  → rule|method\``);
  for (const [key, n] of keys) if (n > 1) problems.push(`DUP ${key} ×${n}`);
  return { sections: sections.length, entries, problems };
}

export function axes(skillText) {
  return skillText.split("\n").flatMap((line) => AXIS_ROW.exec(line)?.[1] ?? []);
}

export function checkProfile(text, names) {
  const set = new Map();
  const extra = [];
  const unsourced = [];
  for (const line of text.split("\n")) {
    const hit = PROFILE_LINE.exec(line.trim());
    if (!hit) continue;
    const [, axis, value, source] = hit;
    if (names.includes(axis)) set.set(axis, value);
    else if (axis.startsWith("x-")) extra.push(axis);
    else continue;
    if (value !== "unknown" && !source) unsourced.push(axis);
  }
  const unknown = names.filter((n) => !set.has(n) || set.get(n) === "unknown" || unsourced.includes(n));
  return { settled: names.length - unknown.length, total: names.length, unknown, extra, unsourced };
}

function lessonFiles(root) {
  const skills = join(root, ".claude/skills");
  if (!existsSync(skills)) return [];
  return readdirSync(skills)
    .map((brief) => join(skills, brief, "references/lessons.md"))
    .filter(existsSync);
}

function check(root, limits) {
  let due = false;
  const out = [];
  for (const file of lessonFiles(root)) {
    const { sections, entries, problems } = checkLessons(readFileSync(file, "utf8"), limits);
    out.push(`lessons ${relative(root, file)}: ${sections} sections, ${entries} lines${problems.length ? "" : ", ok"}`);
    for (const p of problems) out.push(`  ${p}`);
    due ||= problems.length > 0;
  }
  const profile = join(root, ".claude/game-profile.md");
  if (!existsSync(profile)) {
    out.push("profile .claude/game-profile.md: none (create it: skill game-profile §The repo file)");
    due = true;
  } else {
    const names = axes(readFileSync(PROFILE_SKILL, "utf8"));
    const p = checkProfile(readFileSync(profile, "utf8"), names);
    out.push(`profile .claude/game-profile.md: ${p.settled} of ${p.total} axes settled${p.unknown.length ? `, unknown: ${p.unknown.join(", ")}` : ""}${p.extra.length ? `, repo axes: ${p.extra.join(", ")}` : ""}`);
    if (p.unsourced.length) {
      out.push(`  NO SOURCE ${p.unsourced.join(", ")}`);
      due = true;
    }
  }
  console.log(out.join("\n"));
  return due ? 1 : 0;
}

const USAGE = `usage:
  lessons.mjs check [repo root] [--max-lines n] [--max-chars n]   exit 1 when a fold or a fix is due
  lessons.mjs take <lessons.md>     reads a report on stdin, writes its LEARNED lines into the inbox; exit 1 when it could not read one
  lessons.mjs dedupe <lessons.md>   after a merge: one line per key, no repeated line`;

function main(argv) {
  const [command, ...rest] = argv;
  const flag = (name, fallback) => {
    const at = rest.indexOf(name);
    return at >= 0 ? Number(rest.splice(at, 2)[1]) : fallback;
  };
  if (command === "check") {
    const limits = { maxLines: flag("--max-lines", MAX_LINES), maxChars: flag("--max-chars", MAX_CHARS) };
    return check(resolve(rest[0] ?? process.cwd()), limits);
  }
  if ((command === "take" || command === "dedupe") && rest[0]) {
    const file = resolve(rest[0]);
    const before = existsSync(file) ? readFileSync(file, "utf8") : "";
    const report = command === "take" ? readFileSync(0, "utf8") : "";
    const result = command === "take" ? take(before, report) : dedupe(before);
    if (result.text !== before) writeFileSync(file, result.text);
    console.log(command === "take" ? `added ${result.added}, rewritten ${result.rewritten}` : `dropped ${result.dropped}`);
    const skipped = unread(report);
    for (const line of skipped) console.log(`skipped: ${line.trim()}`);
    return skipped.length ? 1 : 0;
  }
  console.error(USAGE);
  return 64;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) process.exit(main(process.argv.slice(2)));
