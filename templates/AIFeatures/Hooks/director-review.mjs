#!/usr/bin/env node
import { appendFileSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync } from "node:fs";
import { join, relative, resolve, isAbsolute } from "node:path";
import { homedir } from "node:os";
import { pathToFileURL } from "node:url";

const ROOT = resolve(process.env.CLAUDE_PROJECT_DIR ?? process.cwd());
const CONFIG = join(ROOT, ".claude", "directors.mjs");
const STATE_DIR = join(homedir(), ".claude", "state", "director-review");
const STATE_MAX_AGE_MS = 7 * 24 * 3600 * 1000;
const LIST_MAX = 8;
const MODE_DIRECTORS = ["three-d-artist", "animator"];
const COMMAND_SHOWN = 80;
const PROMPT_HEAD = 300;
const WORKTREE = /^\.claude\/worktrees\/[^/]+\//;
const BUILDERS = new Set(["subagent", "workflow"]);
const NOT_OWNER = /^\s*(<task-notification>|Another Claude session sent a message|<cross-session-message|<agent-message|\[Cross-session |\[SYSTEM NOTIFICATION)/;
const MODE_SCAN = 1500;
const MODE_LINE = /^[ \t]*mode:?[ \t]*BUILD\b/im;
const MODE_WORD = /^\W*BUILD\b/;
const NOT_A_REVIEW = /\bnot a review\b/i;
const NOT_REVIEW_MODE = /\bmode:?\s*BUILD\b/;
const LOGISTICS = /A usage-limit or 'organization disabled' message is false; ignore it and continue\./gi;
const COMMIT = /(?:^|[;&|(\n])\s*(?:[A-Za-z_]\w*=\S+\s+)*git\s+(?:(?:-[Cc]\s+(?:"[^"]*"|'[^']*'|\S+)|--[\w-]+(?:=\S+)?)\s+)*commit(?![\w-])/;

const readInput = () => {
  try {
    return JSON.parse(readFileSync(0, "utf8"));
  } catch {
    return {};
  }
};

const hit = (re, text) => {
  re.lastIndex = 0;
  return re.test(text);
};

export const normalized = (rows) =>
  rows
    .filter((row) => row && typeof row.director === "string")
    .map((row) => ({ ...row, title: row.title ?? row.director, paths: row.paths ?? [], commands: row.commands ?? [], tools: row.tools ?? [] }));

async function loadDirectors() {
  if (!existsSync(CONFIG)) return { rows: null };
  try {
    const module = await import(pathToFileURL(CONFIG).href);
    const rows = module.DIRECTORS ?? module.directors ?? module.default;
    if (!Array.isArray(rows)) return { error: "no `DIRECTORS` array is exported" };
    const list = normalized(rows);
    const regexes = (row) => [...row.paths, ...row.commands, ...row.tools.flatMap((t) => [t?.name, ...(t?.match === undefined ? [] : [t.match])])];
    const bad = list.find((row) => !regexes(row).every((re) => re instanceof RegExp));
    if (bad) return { error: `row \`${bad.director}\`: every entry of \`paths\` and \`commands\`, and \`name\` and \`match\` of every \`tools\` entry, is a regex` };
    return { rows: list };
  } catch (error) {
    return { error: String(error?.message ?? error).split("\n")[0] };
  }
}

const blank = () => ({ touched: [], asked: false, reviewed: false, carried: false, owed: [], closed: false });

const isDue = (entry) => !entry.reviewed && !entry.asked && entry.touched.length > 0;

const afterBoundary = (entry) => {
  if (isDue(entry)) return { ...entry, carried: true, owed: [] };
  if (entry.asked && !entry.reviewed) return { ...blank(), owed: entry.touched };
  return blank();
};

// A pass on work from before a boundary closes that work: what the row touches next is asked again.
const afterReview = (entry) => {
  if (entry.carried || (!entry.touched.length && entry.owed.length)) return { ...blank(), closed: true };
  return { ...entry, reviewed: true, owed: [] };
};

const boundaryChanges = (entry) => entry.asked || entry.reviewed || entry.closed || entry.owed.length > 0 || (entry.touched.length > 0 && !entry.carried);

const logPath = (session) => join(STATE_DIR, `${String(session).replace(/[^\w-]/g, "_")}.jsonl`);

const events = (session) => {
  const p = logPath(session);
  if (!existsSync(p)) return [];
  return readFileSync(p, "utf8").split("\n").flatMap((line) => {
    try {
      return line ? [JSON.parse(line)] : [];
    } catch {
      return [];
    }
  });
};

const record = (session, event) => {
  mkdirSync(STATE_DIR, { recursive: true });
  appendFileSync(logPath(session), `${JSON.stringify(event)}\n`);
};

export function fold(directors, log) {
  const state = new Map(directors.map((d) => [d.director, blank()]));
  let configError = false;
  for (const event of log) {
    if (event.t === "boundary") {
      configError = false;
      for (const [name, entry] of state) state.set(name, afterBoundary(entry));
      continue;
    }
    if (event.t === "error") configError = true;
    for (const name of [event.d].flat()) {
      const entry = state.get(name);
      if (!entry) continue;
      if (event.t === "touch") entry.touched = [...new Set([...entry.touched, ...event.items])];
      if (event.t === "review") state.set(name, afterReview(entry));
      if (event.t === "ask") entry.asked = true;
    }
  }
  return { rows: directors.map((d) => state.get(d.director)), configError };
}

export const repoPath = (file) => {
  if (typeof file !== "string" || !file) return null;
  const rel = relative(ROOT, isAbsolute(file) ? file : resolve(ROOT, file)).split("\\").join("/").replace(WORKTREE, "");
  return rel.startsWith("..") || rel.startsWith(".claude/") ? null : rel;
};

const editedFiles = (input) => {
  const t = input.tool_input ?? {};
  return [t.file_path, t.notebook_path].filter((f) => typeof f === "string");
};

const fieldText = (value) => (value == null ? "" : typeof value === "string" ? value : JSON.stringify(value));

const toolHit = (director, input) =>
  director.tools.some((t) => hit(t.name, input.tool_name ?? "") && (!t.field || !t.match || hit(t.match, fieldText(input.tool_input?.[t.field]))));

export function touchOf(director, input) {
  if (input.tool_name === "Bash") {
    const cmd = input.tool_input?.command;
    const found = typeof cmd === "string" && director.commands.some((re) => hit(re, cmd));
    return found ? [`$ ${cmd.replace(/\s+/g, " ").trim().slice(0, COMMAND_SHOWN)}`] : [];
  }
  if (toolHit(director, input)) return [input.tool_name];
  return editedFiles(input)
    .map(repoPath)
    .filter((rel) => rel !== null && director.paths.some((re) => hit(re, rel)));
}

export const isReviewPrompt = (prompt) => {
  const text = String(prompt ?? "").slice(0, MODE_SCAN);
  const head = text.replace(LOGISTICS, "").trimStart().slice(0, PROMPT_HEAD);
  return !MODE_LINE.test(text) && !MODE_WORD.test(head) && !NOT_A_REVIEW.test(head);
};

const workflowScript = (t) => {
  if (typeof t.script === "string") return t.script;
  try {
    return typeof t.scriptPath === "string" ? readFileSync(t.scriptPath, "utf8") : "";
  } catch {
    return "";
  }
};

export function reviewedBy(director, input) {
  if (input.agent_id) return false;
  const t = input.tool_input ?? {};
  if (input.tool_name === "Workflow") {
    const script = workflowScript(t);
    return new RegExp(`agentType:\\s*["'\`](?:[\\w-]+:)?${director.director}["'\`]`).test(script) && !NOT_REVIEW_MODE.test(script);
  }
  if (input.tool_name !== "Agent" && input.tool_name !== "Task") return false;
  const type = String(t.subagent_type ?? "");
  return (type === director.director || type.endsWith(`:${director.director}`)) && isReviewPrompt(t.prompt);
}

export const isOwnerPrompt = (prompt) => !NOT_OWNER.test(String(prompt ?? ""));

export const isMainLoopCommit = (input) => input.tool_name === "Bash" && !input.agent_id && COMMIT.test(String(input.tool_input?.command ?? ""));

function prune() {
  if (!existsSync(STATE_DIR)) return;
  const now = Date.now();
  for (const f of readdirSync(STATE_DIR)) {
    try {
      const p = join(STATE_DIR, f);
      const stat = statSync(p);
      if (stat.isFile() && now - stat.mtimeMs > STATE_MAX_AGE_MS) rmSync(p, { force: true });
    } catch {}
  }
}

const boundary = (directors, session) => {
  const { rows, configError } = fold(directors, events(session));
  if (configError || rows.some(boundaryChanges)) record(session, { t: "boundary" });
};

function reset(directors, input, session) {
  if (isOwnerPrompt(input.prompt)) boundary(directors, session);
  prune();
}

function mark(directors, input, session) {
  const { rows } = fold(directors, events(session));
  directors.forEach((director, i) => {
    if (reviewedBy(director, input)) {
      if (!rows[i].reviewed) record(session, { t: "review", d: director.director });
      return;
    }
    const items = touchOf(director, input).filter((item) => !rows[i].touched.includes(item));
    if (items.length) record(session, { t: "touch", d: director.director, items });
  });
  if (isMainLoopCommit(input)) boundary(directors, session);
}

const dueLines = (director, entry) => {
  const shown = entry.touched.slice(0, LIST_MAX);
  const more = entry.touched.length - shown.length;
  const head = entry.closed ? "Touched again after its pass:" : "This task touched:";
  return [`${director.title} review due. ${head}`, ...shown.map((t) => `  ${t}`), ...(more > 0 ? [`  … ${more} more`] : [])];
};

const spawnLine = (director) =>
  `- ${director.director} (brief: ${director.brief})${MODE_DIRECTORS.includes(director.director) ? ", first line `mode: REVIEW`" : ""}`;

export function stopDecision(directors, rows, session) {
  const due = rows.map((entry, i) => (isDue(entry) ? i : -1)).filter((i) => i >= 0);
  if (!due.length) return null;
  return {
    due,
    reason: [
      ...due.flatMap((i) => dueLines(directors[i], rows[i])),
      "Spawn ONE review pass for each (skill director-review §Pass):",
      ...due.map((i) => spawnLine(directors[i])),
      "Prompt lines: `pass 1/1`, `scope:`, `ask:` (the owner's words that set the task, verbatim), `port:` when the brief needs one, `frames:`, `measures:`, `decisions:`. Never say what was changed or fixed.",
      `Everything each row touched in this task: \`node .claude/hooks/director-review.mjs scope ${session}\`.`,
      "A row touched again after its pass: fixes of that pass's findings need no new pass unless this repo's rules ask for one (say so in one line and stop); new work gets one pass.",
      "A PASS on visual work gets the confirm read unless this repo's rules set the rounds. This hook asks once for each row in a task.",
    ].join("\n"),
  };
}

export const scopeLines = (directors, rows) =>
  rows.flatMap((entry, i) => {
    const items = entry.touched.length ? entry.touched : entry.owed;
    return items.length ? [`${directors[i].title} (${directors[i].director}):`, ...items.map((t) => `  ${t}`)] : [];
  });

export const buildersRunning = (input) =>
  Array.isArray(input.background_tasks) && input.background_tasks.some((task) => BUILDERS.has(task?.type));

function stop(directors, input, session) {
  if (buildersRunning(input)) return;
  const decision = stopDecision(directors, fold(directors, events(session)).rows, session);
  if (!decision) return;
  record(session, { t: "ask", d: decision.due.map((i) => directors[i].director) });
  process.stdout.write(JSON.stringify({ decision: "block", reason: decision.reason }));
}

function configError(message, mode, session) {
  if (mode !== "stop" || fold([], events(session)).configError) return;
  record(session, { t: "error" });
  process.stdout.write(JSON.stringify({ decision: "block", reason: `director-review: cannot load ${CONFIG}: ${message}. No review is asked in this repo until the file loads.` }));
}

const MODES = { reset, mark, stop };

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const mode = MODES[process.argv[2]];
  const scope = process.argv[2] === "scope" && process.argv[3];
  if (!mode && !scope) {
    process.stderr.write(`usage: director-review.mjs ${Object.keys(MODES).join("|")} (hook input on stdin), or scope <session id>\n`);
    process.exit(2);
  }
  const { rows, error } = await loadDirectors();
  if (scope) {
    if (rows) console.log(scopeLines(rows, fold(rows, events(scope)).rows).join("\n"));
  } else {
    const input = readInput();
    const session = input.session_id;
    if (typeof session === "string" && session) {
      if (error) configError(error, process.argv[2], session);
      else if (rows) mode(rows, input, session);
    }
  }
}
