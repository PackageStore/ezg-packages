#!/usr/bin/env python3
"""planning-audit — read-only quality gate for drafted backlog/planning tasks.

`backlog-ops.py lint` checks the index and the filenames; this checks what a
task SAYS, before it is promoted:

  provenance   every M/L and HYBRID body was drafted by research (`**Drafted by:**`)
  depth        inline `| Verify:` on every criterion, Mobile impact + Scope control
               groups (M/L), Phases + Risks (L), >= 3 manual verification steps,
               real paths (or [NEW] / [ASSUMED] / produced by <task>), an explicit
               cheat decision and an explicit polish decision (PolishRules ids), no
               template placeholders or comments left
  duplication  a batch stamped out of one template (shared non-trivial lines)
  batch        NN continuous per batch timestamp, `**Depends on:**` resolves and
               points earlier (no forward edge, no cycle), one owner per [NEW]
               path, one task per `**Work item:**`, GDD coverage map

Run by /planning-system after every batch (phase) and once across all phases,
and by /planning-task on the file it just wrote. It never writes anything.

Usage
  planning-audit.py <batchTS>...          all planning files of these batches (batch rules)
  planning-audit.py <planning file>...    only these files (single-task rules; --batch forces batch rules)
Options
  --coverage FILE    coverage map (TechSpec/<Name>-Coverage.md): table with columns
                     `GDD section | Work item | Phase | Task`
  --final            coverage rows may no longer be pending (last phase / cross-batch run)
  --owner-delegated  the owner delegated decisions: every open decision must be a line
                     `Assumption (owner-delegated): <value> - <rationale>`
  --json             machine-readable result on stdout

Exit: 0 clean (warnings allowed) · 1 findings · 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path

PLANNING_RE = re.compile(
    r"^(?P<ts>\d{8}T\d{6,9})(?:-(?P<idx>\d+))?-(?P<tier>XS|S|M|L)-(?P<slug>.+)\.md$"
)
QUEUE_RE = re.compile(r"^(?P<nnn>\d{3,})-(?:(?:XS|S|M|L)-)?(?P<slug>.+)\.md$")
BATCH_TS_RE = re.compile(r"^\d{8}T\d{6,9}$")
SECTION_RE = re.compile(r"^\*\*(?P<name>[^*]+?):?\*\*:?\s*(?P<rest>.*)$")
CHECKBOX_RE = re.compile(r"^\s*[-*]\s*\[[ xX]\]\s*(?P<text>.*)$")
NUMBERED_RE = re.compile(r"^\s*\d+\.\s+\S")
VERIFY_RE = re.compile(r"\|\s*Verify:\s*\S", re.IGNORECASE)
DEP_REF_RE = re.compile(r"`\s*([^`\s]+\.md)\s*`")
PATH_TOKEN_RE = re.compile(
    r"`([^`\s<>*]+/[^`\s<>*]+\.(?:cs|prefab|csv|asset|asmdef|asmref|unity|mat|shader|anim|controller|"
    r"overrideController|png|jpg|psd|json|md|html|txt|py|ps1|sh|uss|uxml|spriteatlas|mixer|ttf|otf))`"
)
PRODUCED_RE = re.compile(r"produced by\s+(?:task\s+)?`?(?P<ref>[A-Za-z0-9_.-]+)", re.IGNORECASE)
ASSUMPTION_LINE_RE = re.compile(r"^\s*(?:[-*]\s*)?(?:\*\*)?Assumption\b", re.IGNORECASE)
ASSUMPTION_OK_RE = re.compile(r"Assumption \(owner-delegated\)(?:\*\*)?:\s*\S.*\s[-–—]\s+\S", re.IGNORECASE)

DRAFTERS = ("task-planner", "research-drafter", "main-context", "template")
CHEAT_WORKFLOWS = ("/new-feature", "/new-package", "/new-ui")
POLISH_ID_RE = re.compile(r"\bP\d{2}\b")
HEADER_FIELDS = (
    "tier", "drafted by", "work item", "context docs", "depends on", "requires", "required skills",
    "guardrails", "guardrails skipped", "backed by workflow", "workflow args", "mockup", "file",
)
MOBILE_AXES = (
    ("GC alloc", r"gc[\s_-]*alloc"), ("APK size", r"apk[\s_-]*size"), ("Draw calls", r"draw[\s_-]*calls?"),
    ("Save data", r"save[\s_-]*data"), ("Localize", r"locali[sz]e"), ("Backend write", r"backend[\s_-]*write"),
    ("CSV", r"csv(?:[\s_-]*config)?"),
)
SCOPE_KEYS = (
    ("Broad change", r"broad(?:[\s_-]*change)?"), ("Affected areas", r"affected[\s_-]*areas?"),
    ("Out of scope", r"out[\s_-]*of[\s_-]*scope"), ("Migration plan", r"migration(?:[\s_-]*plan)?"),
    ("Test/regression plan", r"(?:test|regression)[\w /_-]*plan"), ("Checkpoints", r"checkpoints?"),
    ("Rollback/fallback", r"(?:rollback|fallback)[\w /_-]*"),
)
# Checked on the text OUTSIDE backtick spans (a span may legitimately quote `<!-- x -->` or `<slug>:<ip>`).
PLACEHOLDERS = (
    (re.compile(r"<!--"), "template comment left in the task"),
    (re.compile(r"\[PRIORITY\]"), "template heading placeholder [PRIORITY]"),
    (re.compile(r"Short output-focused title|Functional criterion \d"), "template text left in the task"),
    (re.compile(r"\[DECISION NEEDED\]"), "open [DECISION NEEDED] marker"),
    (re.compile(r"(?<![\w`])\[\?\](?![\w`])"), "open [?] marker"),
    (re.compile(r"\bTBD\b"), "TBD placeholder"),
    (re.compile(r'<or "none">|<none, or|<e\.g\.'), "unfilled template placeholder"),
)
# Also checked inside path-like backtick spans (`TechSpec/<Name>-Implementation.md`, `<featuresRoot>/X`).
TEMPLATE_VARS = (
    (re.compile(r"<(?:sourceRoot|featuresRoot|gameplayRoot|uiTemplatesRoot)>"),
     "unresolved profile key (resolve it with project_profile.py)"),
    (re.compile(r"<(?:Name|FeatureName|Feature|Screen|SubFeature|Module|F|S|NN|TIER|batchTS|"
                r"ExistingPrefab|Prefab|Btn\d|PRIORITY)>"), "unfilled template variable"),
)
GENERIC_PLACEHOLDER_RE = re.compile(r"<[A-Za-z][^<>\n]*\s[^<>\n]*\s[^<>\n]*>")
BACKTICK_SPAN_RE = re.compile(r"`[^`]*`")
PATHLIKE_SPAN_RE = re.compile(r"/|\.\w{1,6}$")
# Runtime output and pattern paths (`Skill{sid}.cs`) are not deliverables to verify on disk.
SKIP_PATH_RE = re.compile(r"[{}]|^(?:Temp|Library|Logs|obj|Builds?)/|/tmp/")


# --------------------------------------------------------------------------- locations
def _git(*args, cwd=None):
    try:
        out = subprocess.run(["git", *args], capture_output=True, text=True, cwd=cwd, check=True)
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def default_root() -> Path:
    out = _git("rev-parse", "--show-toplevel")
    return Path(out) if out else Path(__file__).resolve().parents[2]


def default_backlog(root: Path) -> Path:
    out = _git("rev-parse", "--git-common-dir", cwd=str(root))
    return ((root / out).resolve() if out else root / ".git") / "backlog"


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("`", "")).strip().lower()


def body_line(line: str) -> str:
    """A line without its list / checkbox / numbering marker, normalised."""
    return norm(re.sub(r"^\s*(?:[-*]\s*(?:\[[ xX]\]\s*)?|\d+\.\s+)", "", line))


# --------------------------------------------------------------------------- parsing
class Task:
    def __init__(self, path: Path):
        self.path = path
        self.name = path.name
        self.stem = path.name[:-3]
        m = PLANNING_RE.match(path.name)
        self.ts = m.group("ts") if m else None
        self.idx = int(m.group("idx")) if m and m.group("idx") else None
        self.tier = m.group("tier") if m else None
        self.slug = m.group("slug") if m else path.stem
        self.raw = path.read_text(encoding="utf-8").splitlines()
        self.lines = []          # (lineno, text) outside fenced code blocks
        fenced = False
        for i, line in enumerate(self.raw, 1):
            if line.strip().startswith("```"):
                fenced = not fenced
                continue
            if not fenced:
                self.lines.append((i, line))
        self.fields, self.sections = {}, {}
        current = None
        for i, line in self.lines:
            s = SECTION_RE.match(line)
            if s:
                current = s.group("name").strip().rstrip(":").lower()
                self.fields.setdefault(current, s.group("rest").strip())
                self.sections.setdefault(current, [])
                continue
            if line.startswith("#") or line.strip() == "---":
                current = None
                continue
            if current is not None:
                self.sections[current].append((i, line))
        self.body_tier = (self.fields.get("tier", "").split() or [None])[0]
        self.drafted_by = self.fields.get("drafted by", "").strip("` ")
        self.work_item = self.fields.get("work item", "").strip()
        wf = re.search(r"/new-[a-z-]+", self.fields.get("backed by workflow", ""))
        self.workflow = wf.group(0) if wf else None
        if self.workflow is None:
            self.kind = "PLAIN"
        elif any(k.startswith("custom delta") for k in self.sections):
            self.kind = "WF"
        else:
            self.kind = "HYBRID"
        deps_raw = self.fields.get("depends on", "")
        deps = DEP_REF_RE.findall(deps_raw)
        if not deps:
            deps = [t.strip().strip("`") for t in deps_raw.split(",")]
        self.depends = [d for d in deps if d and d.lower() not in ("none", "n/a", "-")]

    def section(self, prefix: str):
        for name, lines in self.sections.items():
            if name.startswith(prefix):
                return lines
        return None

    @property
    def sort_key(self):
        return (self.ts or "", self.idx or 0, self.name)


def template_lines(templates: Path) -> set:
    fixed = set()
    if templates.is_dir():
        for tpl in templates.glob("_TEMPLATE*.md"):
            for line in tpl.read_text(encoding="utf-8").splitlines():
                b = body_line(line)
                if len(b) > 30:
                    fixed.add(b)
    return fixed


def backlog_names(backlog: Path) -> dict:
    """Every task filename already in the backlog: stem -> state dir."""
    names = {}
    for state in ("planning", "todo", "in-progress", "done"):
        d = backlog / state
        if d.is_dir():
            for f in d.glob("*.md"):
                names.setdefault(f.name[:-3], state)
    return names


# --------------------------------------------------------------------------- audit
class Audit:
    def __init__(self, tasks, root, backlog, templates, batch_mode, owner_delegated):
        self.tasks = sorted(tasks, key=lambda t: t.sort_key)
        self.root, self.backlog = root, backlog
        self.fixed = template_lines(templates)
        self.batch_mode, self.owner_delegated = batch_mode, owner_delegated
        self.findings = []
        self.known = backlog_names(backlog)
        self.claims = {}        # [NEW] path -> [task names]

    def add(self, task, code, msg, level="error", line=None):
        where = task.name if task else "batch"
        if line:
            where += f":{line}"
        self.findings.append({"level": level, "code": code, "where": where, "msg": msg})

    # ---- per task ---------------------------------------------------------
    def run_task(self, t: Task):
        full = t.tier in ("M", "L") and t.kind != "WF"
        self.check_tier(t)
        self.check_provenance(t)
        self.check_placeholders(t)
        self.check_criteria(t)
        if t.tier in ("M", "L") or t.kind == "WF":
            self.check_manual_steps(t)
        if full:
            self.check_group(t, "mobile impact", MOBILE_AXES, "D2", mobile=True)
            self.check_group(t, "scope control", SCOPE_KEYS, "D3")
            if not t.fields.get("guardrails"):
                self.add(t, "D10", "M/L task has no `**Guardrails:**` tag line")
        if t.tier == "L" and t.kind != "WF":
            self.check_phases_risks(t)
        if full or (t.kind == "WF" and t.workflow in CHEAT_WORKFLOWS):
            self.check_cheat(t)
            self.check_polish(t)
        self.check_paths(t)
        if self.owner_delegated:
            self.check_delegated(t)

    def check_tier(self, t):
        if t.tier is None:
            self.add(t, "D11", "filename does not match <timestamp>[-<NN>]-<TIER>-<slug>.md")
        elif t.body_tier != t.tier:
            self.add(t, "D11", f"tier mismatch: filename={t.tier}, body **Tier:**={t.body_tier or 'missing'}")

    def check_provenance(self, t):
        research = (t.tier in ("M", "L") and t.kind != "WF") or t.kind == "HYBRID"
        value = t.drafted_by.lower()
        if not value:
            if self.batch_mode or research:
                self.add(t, "P1", "missing `**Drafted by:**` (task-planner | research-drafter | main-context | template)")
            return
        kind = next((d for d in DRAFTERS if value.startswith(d)), None)
        if kind is None:
            self.add(t, "P1", f"`**Drafted by:** {t.drafted_by}` is not one of {', '.join(DRAFTERS)}")
            return
        if kind == "template" and t.kind != "WF":
            self.add(t, "P1", f"{t.kind} {t.tier} drafted from a template — `template` is only allowed for a pure "
                              "workflow-backed (_TEMPLATE_WF) task; M/L/HYBRID bodies come from task-planner")
            return
        if research and kind not in ("task-planner", "research-drafter"):
            single_simple_m = (not self.batch_mode and t.tier == "M" and t.kind == "PLAIN"
                               and kind == "main-context")
            if not single_simple_m:
                self.add(t, "P1", f"{t.kind} {t.tier} body must come from task-planner (or a research drafter "
                                  f"following task-planner steps 1-7), got `{t.drafted_by}`")

    def check_placeholders(self, t):
        for i, line in enumerate(t.raw, 1):
            spanned = re.sub(r"`{3,}", "", line)      # an inline ``` would pair the wrong backticks
            outside = BACKTICK_SPAN_RE.sub(" ", spanned)
            pathlike = " ".join(s for s in BACKTICK_SPAN_RE.findall(spanned) if PATHLIKE_SPAN_RE.search(s.strip("`")))
            why = next((w for rx, w in PLACEHOLDERS if rx.search(outside)), None) \
                or next((w for rx, w in TEMPLATE_VARS if rx.search(outside) or rx.search(pathlike)), None)
            if why is None and GENERIC_PLACEHOLDER_RE.search(outside):
                why = "unfilled template placeholder"
            if why:
                self.add(t, "D7", f"{why}: {line.strip()[:90]!r}", line=i)

    def check_criteria(self, t):
        boxes = [(i, line) for i, line in t.lines if CHECKBOX_RE.match(line)]
        if not boxes and t.tier in ("S", "M", "L"):
            self.add(t, "D1", "no completion criteria (`- [ ] ... | Verify: ...`)")
        for i, line in boxes:
            if not VERIFY_RE.search(line):
                self.add(t, "D1", f"criterion without an inline `| Verify:` recipe: {line.strip()[:80]!r}", line=i)

    def check_manual_steps(self, t):
        lines = t.section("required verification steps")
        steps = [l for _, l in (lines or []) if NUMBERED_RE.match(l) and body_line(l) not in self.fixed]
        if len(steps) < 3:
            self.add(t, "D5", f"{len(steps)} task-specific manual verification step(s) — need >= 3 "
                              "(happy path, edge case, regression)")

    def check_group(self, t, prefix, keys, code, mobile=False):
        lines = t.section(prefix)
        if lines is None:
            self.add(t, code, f"missing `**{prefix.capitalize()}:**` group")
            return
        for label, rx in keys:
            hit = None
            for i, line in lines:
                m = re.match(r"^\s*[-*]\s*(?:\*\*)?(?:" + rx + r")(?:\*\*)?\s*:\s*(?P<v>.*)$", line, re.IGNORECASE)
                if m:
                    hit = (i, m.group("v").strip())
                    break
            if hit is None:
                self.add(t, code, f"`**{prefix.capitalize()}:**` has no `{label}:` entry")
                continue
            i, value = hit
            if not value or "<" in value:
                self.add(t, code, f"`{label}:` is empty or a placeholder", line=i)
            elif mobile and not value.lower().startswith("none") and "mitigation" not in value.lower():
                self.add(t, code, f"`{label}:` needs `none — <why>` or `<risk> — mitigation: <how>`", line=i)

    def check_phases_risks(self, t):
        phases = t.section("phases")
        if phases is None:
            self.add(t, "D4", "L task has no `**Phases:**` section")
        else:
            items, cur = [], None
            for _, line in phases:
                if NUMBERED_RE.match(line):
                    cur = [line]
                    items.append(cur)
                elif cur is not None and line.strip():
                    cur.append(line)
            if not 1 <= len(items) <= 4:
                self.add(t, "D4", f"L task has {len(items)} phase(s) — need 1..4 sequential phases")
            for item in items:
                if "checkpoint:" not in " ".join(item).lower():
                    self.add(t, "D4", f"phase without `Checkpoint:` — {item[0].strip()[:70]!r}")
        risks = t.section("risks")
        if not risks or not any(re.match(r"^\s*[-*]\s+\S.{9,}", l) for _, l in risks):
            self.add(t, "D4", "L task has no `**Risks:**` entries")

    def check_cheat(self, t):
        guard = t.fields.get("guardrails", "")
        skipped = t.fields.get("guardrails skipped", "")
        if "[CHEAT]" in guard.upper():
            if not any("cheat" in l.lower() for _, l in t.lines if CHECKBOX_RE.match(l)):
                self.add(t, "D9", "[CHEAT] is tagged but no completion criterion names the cheat buttons")
        elif not re.search(r"cheat\s*\(([^)]{10,})\)", skipped, re.IGNORECASE):
            self.add(t, "D9", "no cheat decision: `[CHEAT]` on **Guardrails:** or `cheat (<reason >= 10 chars>)` "
                              "on **Guardrails skipped:**")

    def check_polish(self, t):
        """EZG rule game-polish: anything a player sees or touches carries `[POLISH]` with a criterion naming
        the PolishRules ids it must pass (`P08 P11 ...`), else `**Guardrails skipped:** polish (<reason>)`."""
        guard = t.fields.get("guardrails", "")
        skipped = t.fields.get("guardrails skipped", "")
        if "[POLISH]" in guard.upper():
            if not any("polish" in l.lower() and POLISH_ID_RE.search(l) for _, l in t.lines if CHECKBOX_RE.match(l)):
                self.add(t, "D12", "[POLISH] is tagged but no completion criterion names the PolishRules ids "
                                   "(`[POLISH] PolishRules P08 P11 ... pass | Verify: ...`)")
        elif not re.search(r"polish\s*\(([^)]{10,})\)", skipped, re.IGNORECASE):
            self.add(t, "D12", "no polish decision: `[POLISH]` on **Guardrails:** (+ a criterion with the PolishRules "
                               "ids) or `polish (<reason >= 10 chars>)` on **Guardrails skipped:**")

    def check_paths(self, t):
        for i, line in t.lines:
            if line.lower().startswith("**depends on"):
                continue
            tokens = [tok for tok in PATH_TOKEN_RE.findall(line) if not SKIP_PATH_RE.search(tok)]
            if not tokens:
                continue
            low = line.lower()
            marker = "new" if "[new]" in low else "assumed" if "[assumed]" in low else \
                "produced" if "produced by" in low else None
            rest = tokens
            if marker:
                first, rest = tokens[0], tokens[1:]
                exists = self.resolve(first).exists()
                if marker == "new":
                    if exists:
                        self.add(t, "D6", f"`{first}` is marked [NEW] but already exists — reference it, "
                                          "do not recreate it (duplicate deliverable)", line=i)
                    self.claims.setdefault(first, []).append(t.name)
                elif marker == "assumed":
                    self.add(t, "D6", f"`{first}` is [ASSUMED] — run _REVALIDATION-PLAYBOOK.md before promote",
                             level="warn", line=i)
                else:
                    self.check_producer(t, line, i)
            for tok in rest:
                if not self.resolve(tok).exists():
                    self.add(t, "D6", f"`{tok}` does not exist — mark it [NEW] (this task creates it), [ASSUMED], "
                                      "or `produced by <task file>`", line=i)

    def check_producer(self, t, line, i):
        m = PRODUCED_RE.search(line)
        ref = m.group("ref").strip(".`") if m else ""
        if not ref or not self.task_ref_exists(ref):
            self.add(t, "D6", f"`produced by {ref or '?'}` names no task of this batch or the backlog "
                              "(write `produced by <planning filename>` or `produced by task <NN>`)", line=i)

    def check_delegated(self, t):
        for i, line in t.lines:
            if ASSUMPTION_LINE_RE.match(line) and not ASSUMPTION_OK_RE.search(line):
                self.add(t, "D8", "owner-delegated assumption must read "
                                  "`Assumption (owner-delegated): <value> - <rationale>`", line=i)
        open_q = t.section("open questions")
        if open_q and any(l.strip(" -*") and not l.strip(" -*").lower().startswith("none") for _, l in open_q):
            self.add(t, "D8", "owner-delegated run left open questions — decide them as "
                              "`Assumption (owner-delegated): ...` lines")

    # ---- helpers ------------------------------------------------------------
    def resolve(self, token: str) -> Path:
        if token.startswith("backlog/"):
            return self.backlog.parent / token
        return self.root / token

    def task_ref_exists(self, ref: str) -> bool:
        ref = ref[:-3] if ref.endswith(".md") else ref
        if ref.isdigit():
            n = int(ref)
            if any(t.idx == n for t in self.tasks) and len(ref) <= 2:
                return True
            return any(QUEUE_RE.match(k + ".md") and k.startswith(ref.zfill(3) + "-") for k in self.known)
        return any(t.stem == ref for t in self.tasks) or ref in self.known or self.promoted_twin(ref)

    def promoted_twin(self, stem: str) -> bool:
        """A planning filename of a task that was already promoted: promote renames
        `<ts>-<NN>-<TIER>-<slug>` to `NNN-<TIER>-<slug>` (or `-<slug>-2` on a clash) in
        todo/in-progress/done. A phased system promoted one phase at a time (/campaign) keeps
        naming its earlier tasks by their planning filename in the coverage map and in
        `produced by`, so those references must resolve through the twin."""
        pm = PLANNING_RE.match(stem + ".md")
        if not pm:
            return False
        slug = pm.group("slug")
        for k, state in self.known.items():
            if state == "planning":
                continue
            q = QUEUE_RE.match(k + ".md")
            if q and q.group("slug") in (slug, slug + "-2"):
                return True
        return False

    def dep_target(self, dep: str):
        """(task in this audit | 'backlog' | None)"""
        d = dep[:-3] if dep.endswith(".md") else dep
        for t in self.tasks:
            if t.stem == d:
                return t
        if d in self.known:
            return "backlog"
        if d.isdigit() and any(k.startswith(d.zfill(3) + "-") for k in self.known):
            return "backlog"
        pm = PLANNING_RE.match(d + ".md")
        slug = pm.group("slug") if pm else d
        for k in self.known:
            q = QUEUE_RE.match(k + ".md")
            if q and q.group("slug") in (slug, slug + "-2"):
                return "backlog"
        return None

    # ---- batch ----------------------------------------------------------------
    def run_batch(self):
        by_ts = {}
        for t in self.tasks:
            by_ts.setdefault(t.ts, []).append(t)
        if self.batch_mode:
            for ts, group in by_ts.items():
                idxs = [t.idx for t in group]
                if None in idxs:
                    for t in group:
                        if t.idx is None:
                            self.add(t, "B1", "batch file without an NN index (<batchTS>-<NN>-<TIER>-<slug>.md)")
                    continue
                if sorted(idxs) != list(range(1, len(group) + 1)):
                    self.add(None, "B1", f"batch {ts}: NN must be continuous 01..{len(group):02d}, "
                                         f"got {sorted(idxs)}")
        self.check_deps()
        for path, owners in self.claims.items():
            if len(set(owners)) > 1:
                self.add(None, "B3", f"`{path}` is [NEW] in {len(set(owners))} tasks ({', '.join(sorted(set(owners)))})"
                                     " — one owner, the others reference it as `produced by`")
        if self.batch_mode:
            seen = {}
            for t in self.tasks:
                if not t.work_item:
                    self.add(t, "B4", "missing `**Work item:**` (the mapping row this task owns)")
                else:
                    seen.setdefault(norm(t.work_item), []).append(t.name)
            for wi, names in seen.items():
                if len(names) > 1:
                    self.add(None, "B4", f"work item {wi!r} has {len(names)} tasks ({', '.join(names)}) — exactly one")
            self.check_duplication()

    def check_deps(self):
        graph = {}
        for t in self.tasks:
            graph[t.name] = []
            for dep in t.depends:
                target = self.dep_target(dep)
                if target is None:
                    self.add(t, "B2", f"**Depends on:** {dep!r} matches no task in this batch or the backlog")
                elif isinstance(target, Task):
                    graph[t.name].append(target.name)
                    if target.sort_key >= t.sort_key:
                        self.add(t, "B2", f"forward dependency on {target.name} — a dependency must sort EARLIER "
                                          "(promote order = timestamp, NN)")
        state, stack = {}, []

        def visit(n):
            state[n] = 1
            stack.append(n)
            for m in graph.get(n, []):
                if state.get(m) == 1:
                    cyc = stack[stack.index(m):] + [m]
                    self.add(None, "B2", "dependency cycle: " + " -> ".join(cyc))
                elif state.get(m) is None:
                    visit(m)
            stack.pop()
            state[n] = 2

        for n in graph:
            if state.get(n) is None:
                visit(n)

    def check_duplication(self):
        n = len(self.tasks)
        if n < 2:
            return
        threshold = max(2, math.ceil(0.2 * n))
        per_task, owners = {}, {}
        for t in self.tasks:
            chunks, section = [], None
            for _, line in t.lines:
                s = SECTION_RE.match(line)
                if s:
                    section = s.group("name").strip().rstrip(":").lower()
                    if section in HEADER_FIELDS:
                        continue
                if line.startswith("#"):
                    continue
                b = body_line(line)
                if len(b) <= 30 or b in self.fixed:
                    continue
                if section and section.startswith(("mobile impact", "scope control")) and \
                        re.match(r"^[\w /-]+:\s*(?:none|no)\b", b):
                    continue          # a "none" answer to a fixed checklist axis
                chunks.append(b)
            per_task[t.name] = chunks
            for b in set(chunks):
                owners.setdefault(b, set()).add(t.name)
        shared = {b for b, who in owners.items() if len(who) >= threshold}
        for t in self.tasks:
            chunks = per_task[t.name]
            total = sum(len(c) for c in chunks)
            dup = [c for c in chunks if c in shared]
            share = sum(len(c) for c in dup) / total if total else 0.0
            if share > 0.10:
                sample = "; ".join(repr(c[:60]) for c in dup[:3])
                self.add(t, "U1", f"{share:.0%} of the task text is shared verbatim with >= {threshold} task(s) of "
                                  f"the batch (limit 10%) — redraft it from its own research. e.g. {sample}")

    def check_coverage(self, path: Path, final: bool):
        if not path.exists():
            self.add(None, "B5", f"coverage map {path} not found")
            return
        rows, header = [], None
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip().startswith("|"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if header is None:
                if any("work item" in c.lower() for c in cells):
                    header = [c.lower() for c in cells]
                continue
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            rows.append(cells)
        if header is None:
            self.add(None, "B5", f"{path.name}: no table with a `Work item` column")
            return

        def col(*keys):
            return next((i for i, h in enumerate(header) if any(k in h for k in keys)), None)

        c_gdd, c_wi, c_task = col("gdd", "section"), col("work item"), col("task")
        if None in (c_gdd, c_wi, c_task):
            self.add(None, "B5", f"{path.name}: table needs columns `GDD section | Work item | ... | Task`")
            return
        by_name = {t.name: t for t in self.tasks}
        by_name.update({t.stem: t for t in self.tasks})
        wi_to_task, listed = {}, set()
        for cells in rows:
            cells += [""] * (len(header) - len(cells))
            gdd, wi, task = (cells[c_gdd].strip("` "), cells[c_wi].strip("` "), cells[c_task].strip("` "))
            if not gdd:
                self.add(None, "B5", f"coverage row without a GDD section: {' | '.join(cells)[:90]!r}")
            if wi.lower().startswith("n/a"):
                if len(wi) < 13:
                    self.add(None, "B5", f"GDD section {gdd!r} is N/A without a reason (`N/A — <reason>`)")
                continue
            if not task or task == "-" or task.lower().startswith(("pending", "phase")):
                if final:
                    self.add(None, "B5", f"work item {wi!r} ({gdd}) still has no task — final run")
                continue
            t = by_name.get(task) or by_name.get(task[:-3] if task.endswith(".md") else task)
            if t is None:
                stem = task[:-3] if task.endswith(".md") else task
                if stem not in self.known and not self.promoted_twin(stem):
                    self.add(None, "B5", f"coverage row {wi!r} points at {task!r}, which is no task")
                continue
            listed.add(t.name)
            if norm(t.work_item) != norm(wi):
                self.add(t, "B5", f"coverage map says work item {wi!r}, the task says {t.work_item or 'nothing'!r}")
            prev = wi_to_task.setdefault(norm(wi), t.name)
            if prev != t.name:
                self.add(None, "B5", f"work item {wi!r} is mapped to two tasks ({prev}, {t.name})")
        for t in self.tasks:
            if t.name not in listed:
                self.add(t, "B5", "task is missing from the coverage map (GDD section -> work item -> task)")


# --------------------------------------------------------------------------- main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="planning-audit.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="+", help="batch timestamp(s) and/or planning file(s)")
    ap.add_argument("--batch", action="store_true", help="apply batch rules to explicit files")
    ap.add_argument("--coverage", help="coverage map markdown (GDD section | Work item | Phase | Task)")
    ap.add_argument("--final", action="store_true", help="no coverage row may still be pending")
    ap.add_argument("--owner-delegated", action="store_true", help="open decisions must be Assumption lines")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--root", help=argparse.SUPPRESS)
    ap.add_argument("--backlog", help=argparse.SUPPRESS)
    ns = ap.parse_args(argv)

    root = Path(ns.root).resolve() if ns.root else default_root()
    backlog = Path(ns.backlog).resolve() if ns.backlog else default_backlog(root)
    templates = Path(__file__).resolve().parent.parent / "backlog-templates"
    planning = backlog / "planning"

    files, batch_mode = [], ns.batch
    for target in ns.targets:
        if BATCH_TS_RE.match(target):
            batch_mode = True
            found = sorted(planning.glob(f"{target}-*.md"))
            if not found:
                print(f"planning-audit: no planning file for batch {target} in {planning}", file=sys.stderr)
                return 2
            files += found
        else:
            p = Path(target)
            for cand in (p, root / target, planning / p.name):
                if cand.exists():
                    files.append(cand.resolve())
                    break
            else:
                print(f"planning-audit: planning file not found: {target}", file=sys.stderr)
                return 2
    files = list(dict.fromkeys(files))
    tasks = [Task(f) for f in files]

    audit = Audit(tasks, root, backlog, templates, batch_mode, ns.owner_delegated)
    for t in audit.tasks:
        audit.run_task(t)
    audit.run_batch()
    if ns.coverage:
        cov = Path(ns.coverage)
        audit.check_coverage(cov if cov.is_absolute() else root / cov, ns.final)

    errors = [f for f in audit.findings if f["level"] == "error"]
    warns = [f for f in audit.findings if f["level"] == "warn"]
    result = {"ok": not errors, "mode": "batch" if batch_mode else "single",
              "tasks": [t.name for t in audit.tasks], "errors": errors, "warnings": warns}
    if ns.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"planning-audit: {len(audit.tasks)} task(s), {result['mode']} rules — "
              f"{len(errors)} error(s), {len(warns)} warning(s)")
        for f in errors + warns:
            print(f"  {f['level'].upper():5} {f['code']:3} {f['where']}: {f['msg']}")
        print("  OK — clean" if not errors else "  FIX the errors, then re-run until clean")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
