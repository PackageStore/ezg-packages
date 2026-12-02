#!/usr/bin/env python3
"""campaign-simple -- the whole GDD on autopilot, lean: a prompt chain instead of TechSpecs, one task at a
time, gated by objective checks only: the Unity compile check, the test suite (EditMode + PlayMode boot
smoke, run in the live Editor) and the deterministic preflight.

The skill /campaign-simple (.claude/skills/campaign-simple/SKILL.md) is the entry point; this script is the
deterministic core. One controller process repeats until the GDD is built:

    PLAN     one headless planner session (default opus, effort xhigh) turns the GDD into the next batch
             (<= plan.batchSize) of self-contained task prompts: goal, GDD refs, acceptance criteria,
             depends_on, tier. Round 1 also writes the section map (every GDD section -> planned / pending
             / na) and the shared decisions (notes). `campaign-simple.py validate-plan` gates the batch.
    EXECUTE  per task, in order, ONE fresh headless session (opus for every tier by default, effort high):
             implement + write the task's tests -> Unity compile check -> whole test suite -> preflight ->
             fix. The controller then checks the evidence itself, without any model: a
             unity_get_compilation_errors call after the last C# edit that shows no `error CS`; a finished,
             unfiltered EditMode AND PlayMode test run (Unity MCP unity_testing_*) after that compile check
             with no failure -- every earlier task's tests included, so a regression is caught at once; the
             task's test file holds every expected literal the planner wrote; no earlier task's test or the
             boot smoke was edited; a preflight without a definite critical finding; a non-empty diff --
             and commits. A failed attempt is retried on the large model with the error brief; after
             execute.maxAttempts the task is parked (its work saved in refs/campaign-simple/parked/<id>,
             the tree reset to HEAD) and the tasks that do not depend on it go on.
    DONE     no GDD section pending, every task done

Tests: the controller writes the scaffold when it is missing (<sourceRoot>/Tests/EditMode + PlayMode asmdefs
referencing every runtime asmdef of the source root, and the PlayMode boot smoke from
.claude/skills/campaign-simple/tests/); it lands in the next task's commit. The planner turns every
criterion that names a value into a test spec {call, expect}; the executor writes it as
<sourceRoot>/Tests/<Mode>/T012_<Name>Tests.cs. Discord: the same report /campaign + the backlog loop send
(task done / retried / parked with tokens, per-model cost, per-tool time, running total, position, duration;
round planned / done; waits, API retries, Editor recovery; started / stuck / stopped / done).

Each task is a fresh session: nothing of an earlier task's context is carried over except what the
planner wrote into the task, the shared notes and the one-paragraph summaries of the tasks it depends on.
The fixed part of every prompt comes first, so the prompt cache serves it across tasks. Lean context
(leanContext=true): only the unity + codegraph servers of .mcp.json (copied into <state>/mcp-lean.json,
--strict-mcp-config),
no claude.ai connectors, no skill/command listing (--disable-slash-commands -- the executor gets a compact
index of the project's knowledge skills instead), no subagents.

Runtime (process control, the headless claude runner, usage-limit / API-retry handling, lease, Discord
notices) is campaign.py's, imported -- keep the two files side by side.

USAGE
-----
    campaign-simple.py start            launch the controller in its own window (what the skill runs)
    campaign-simple.py run              the controller itself, in the foreground
    campaign-simple.py status [--json]  progress, cost so far, what comes next
    campaign-simple.py stop [--now]     stop after the current session (--now: at once)
    campaign-simple.py retry <id>... | --all    put parked tasks back in the queue
    campaign-simple.py config [show | set key=value ... | unset key ... | reset | path]
    campaign-simple.py validate-plan <file>     the planner's own gate (JSON verdict)
    campaign-simple.py doctor           check the machine and the project before a long run

Config: .claude/project/campaign-simple.json (optional, project-owned; DEFAULTS below). State: <git-common-dir>/campaign-simple/
(tasks.json, plan.json, state.json -- per developer, never committed). Logs: logs/campaign-simple/.

EXIT CODES (run / start)
------------------------
    0 done / started    1 error    2 bad config / environment    3 stuck    4 not logged in    6 stopped

Python 3.9+, standard library only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
import traceback
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve()
SCRIPT_DIR = SCRIPT_PATH.parent
sys.path.insert(0, str(SCRIPT_DIR))
import campaign as C  # noqa: E402  -- shared runtime

VERSION = "1.1.1"
IS_WINDOWS, IS_MAC = C.IS_WINDOWS, C.IS_MAC

TIERS = ("XS", "S", "M", "L")
SMALL_TIERS = ("XS", "S")
WORKFLOWS = ("none", "new-feature", "new-ui", "new-package")
SECTION_STATUS = ("planned", "pending", "na")
TASK_ID_RE = re.compile(r"^T(\d{3,4})$")
SECTION_ID_RE = re.compile(r"^S(\d{2,4})$")
CODE_EXT = (".cs", ".asmdef", ".asmref")
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SHELL_TOOLS = ("Bash", "PowerShell", "run_shell_command")  # Claude Code on Windows may get PowerShell only
MTIME_SLACK_S = 2.0  # file-system timestamp granularity: closer than this to the compile check is not "after"
RESULT_RE = re.compile(r"CAMPAIGN_SIMPLE_RESULT:\s*(?P<body>\{.*)")
PLAN_RESULT_RE = re.compile(r"CAMPAIGN_SIMPLE_PLAN_RESULT:")
COMPILE_ERROR_RE = re.compile(r"error\s*CS\d{4}", re.I)

# Test gate. A task's own test files are <tests>/<Mode>/<task id>_<Name>.cs; the scaffold is the controller's.
TEST_MODES = ("EditMode", "PlayMode")
TEST_SPEC_MAX = 8
TEST_FRAMEWORK = "com.unity.test-framework"
TEST_FILTER_KEYS = ("testNames", "categories", "assemblies", "groupNames", "filter")
TASK_TEST_RE = re.compile(r"^(T\d{3,4})_[A-Za-z0-9_]*\.cs$")
EDIT_ASMDEF, PLAY_ASMDEF = "CampaignTests.EditMode", "CampaignTests.PlayMode"
SMOKE_FILE = "CampaignBootSmokeTests.cs"
SMOKE_TEMPLATE = "CampaignBootSmokeTests.cs.txt"
CALLEE_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*(?:<[^()]*>)?\s*\(")
IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
TRIVIAL_LITERALS = {"true", "false", "null", "0", "1"}

# Discord wording of /campaign-simple: the event NAME stays the one /campaign and the backlog loop send
# (notify.sh / notify.ps1 pick colour and layout from it), the title / sentence say what this controller
# really does (--title / --description override the event's fixed text).
NOTICE_TEXT = {
    "CAMPAIGN_STARTED": ("🚀 Campaign-simple Started",
                         "The /campaign-simple controller started: a planner turns the GDD into batches of "
                         "self-contained task prompts, then one fresh session builds each task; the compile check, "
                         "the whole test suite and the preflight gate every commit."),
    "CAMPAIGN_PHASE_PLANNED": ("🗺️ Campaign-simple - Round Planned",
                               "The planner turned the next GDD sections into a batch of task prompts (checked by "
                               "validate-plan); the controller builds them one by one next."),
    "CAMPAIGN_PHASE_DONE": ("🏁 Campaign-simple - Round Done",
                            "Every task of the planning round is finished; the planner maps the next GDD sections."),
    "CAMPAIGN_WAITING": ("⏳ Campaign-simple Waiting",
                         "A usage limit was hit: campaign-simple sleeps until the reset, then reruns the same "
                         "session. It has NOT stopped."),
    "CAMPAIGN_STUCK": ("🟠 Campaign-simple Stuck",
                       "Campaign-simple cannot go on by itself and stopped. Fix the reason below, then run "
                       "/campaign-simple again (parked tasks get a fresh budget)."),
    "CAMPAIGN_DONE": ("✅ Campaign-simple Complete",
                      "Every GDD section is planned or N/A and every task is built, tested and committed."),
    "CAMPAIGN_STOPPED": ("⏹️ Campaign-simple Stopped",
                         "The campaign-simple controller stopped (on request or on an error). Run /campaign-simple "
                         "to resume where it is."),
    "TASK_RECOVERING": ("🛠️ Self-Heal - Retrying Task",
                        "A gate rejected the task's session (compile, tests, preflight or no result). Campaign-simple "
                        "has NOT stopped: the next session retries the task on the large model with the error brief."),
    "TASK_PARKED": ("🅿️ Self-Heal - Task Parked",
                    "The task failed every attempt of its budget. Its work is saved under "
                    "refs/campaign-simple/parked/<id> and the tasks that do not depend on it go on; /campaign-simple "
                    "retries parked tasks with a fresh budget."),
    "LIMIT_WAIT": (None, "A usage limit was hit while a task ran: campaign-simple sleeps until the reset and reruns "
                         "the same task session. It has NOT stopped."),
    "API_RETRY": (None, "A transient API error, org quota or OAuth refresh race hit the session: campaign-simple "
                        "retries the same session. It has NOT stopped."),
    "CLI_ERROR": ("🔴 Session Ended Without Success",
                  "A claude session ended without success after its retries. Campaign-simple has NOT stopped: the "
                  "gates decide whether the task is retried or parked (planning: whether the round is planned again)."),
    "EDITOR_RECOVERY": (None, "No Unity Editor answered for this checkout: campaign-simple waited for it or "
                              "(re)started it (restart-unity) and reruns the task - not counted as an attempt."),
}
# Controller events that become a Discord notice by themselves (the shared runtime raises them).
AUTO_NOTIFY = {"API_RETRY": "API_RETRY", "RUN_FAILED": "CLI_ERROR", "EDITOR_WAIT": "EDITOR_RECOVERY",
               "EDITOR_RESTART": "EDITOR_RECOVERY"}

# Skills that orchestrate or ship work, or need an MCP server / desktop tool a lean session does not load
# (Figma, Blender, the ezg MCP) -- not knowledge an executor needs (the index lists the rest).
NOT_KNOWLEDGE = {
    "add-to-backlog", "auto-clear", "auto-test-device", "campaign", "campaign-simple", "compile-check",
    "execute-backlog-tasks", "fix-bug", "package-module", "planning-system", "planning-task", "push",
    "push-in-session", "refactor-ui", "restart-unity", "run-backlog", "ui-kit",
    # EZG: setup / publish / maintenance workflows
    "bughub-setup", "publish-feature", "publish-unity-package", "setup-package-push", "setup-project",
    "update-ai", "validate-release",
    # EZG: need an MCP server or app the lean session does not load (Figma, Blender, the ezg MCP sheets)
    "add-localize", "blender-rig-animate", "figma-build", "figma-components", "figma-hygiene", "figma-to-unity",
    "figma-tokens", "game-docs", "psd-to-feature", "psd-to-figma",
}
WORKFLOW_COMMANDS = ("new-feature", "new-ui", "new-package", "new-class")
# `need localize: ...` / `need art: ...` / `need model: ...` in an executor's notes: work its lean session
# could not do (no ezg / ezg-3d MCP, no image model) -- `status` lists them for the owner.
NEED_RE = re.compile(r"need (?:localize|art|model):[^;\n]*", re.I)
# MCP servers of a lean task / planning session: the Editor (compile, tests, prefabs) and the code index.
LEAN_MCP_SERVERS = ("unity", "codegraph")

DEFAULTS = {
    # The design input: a folder (README.md = read order) or one file.
    "gdd": "GDD",
    "plan": {
        "model": "opus",
        "effort": "xhigh",
        "batchSize": 20,              # tasks per planning round
        "maxAttempts": 3,             # planning runs in a row whose output fails validate-plan -> stuck
        "inactivityMinutes": 60,      # watchdog: no output this long -> kill
        "hardTimeoutMinutes": 240,    # watchdog: one planning run longer than this -> kill
    },
    "execute": {
        # EZG: opus is the floor of every agent role (backlog-system.md -- sonnet left the pipeline 2026-09-10);
        # set "sonnet" here only to trade accuracy for cost on XS / S tasks.
        "smallModel": "opus",         # XS / S tasks, first attempt
        "largeModel": "opus",         # M / L tasks, and every retry
        "effort": "high",
        "maxAttempts": 2,             # sessions per task before it is parked
        "inactivityMinutes": 45,
        "hardTimeoutMinutes": 240,
    },
    "tests": {
        "enabled": True,              # gate: whole EditMode + PlayMode suite after the compile check, every task
        "smoke": True,                # the controller adds the PlayMode boot smoke when it is missing
        "smokeSeconds": 8,            # how long the boot smoke lets the first build scene run
    },
    "leanContext": True,              # only .mcp.json servers, no claude.ai connectors, no skill listing, no subagents
    "push": True,                     # push each task commit when an origin remote exists
    "notify": True,                   # Discord notices through notify.ps1 / notify.sh (DISCORD_* in .env)
    "maxUsageWaitMinutes": 720,       # longest single wait for a usage-limit reset
}

SCHEMA = {
    "gdd": ("str", None),
    "plan.model": ("model", None),
    "plan.effort": ("enum", C.EFFORTS),
    "plan.batchSize": ("int", (1, 60)),
    "plan.maxAttempts": ("int", (1, 10)),
    "plan.inactivityMinutes": ("int", (5, 1440)),
    "plan.hardTimeoutMinutes": ("int", (10, 10080)),
    "execute.smallModel": ("model", None),
    "execute.largeModel": ("model", None),
    "execute.effort": ("enum", C.EFFORTS),
    "execute.maxAttempts": ("int", (1, 10)),
    "execute.inactivityMinutes": ("int", (5, 1440)),
    "execute.hardTimeoutMinutes": ("int", (10, 10080)),
    "tests.enabled": ("bool", None),
    "tests.smoke": ("bool", None),
    "tests.smokeSeconds": ("int", (2, 120)),
    "leanContext": ("bool", None),
    "push": ("bool", None),
    "notify": ("bool", None),
    "maxUsageWaitMinutes": ("int", (5, 10080)),
}

EXIT_DONE, EXIT_ERROR, EXIT_CONFIG, EXIT_STUCK, EXIT_AUTH, EXIT_STOPPED = 0, 1, 2, 3, 4, 6


# --------------------------------------------------------------------------- config
def canonical_key(key: str) -> str:
    norm = key.strip().replace("_", "").replace("-", "").lower()
    for k in SCHEMA:
        if k.replace("_", "").lower() == norm:
            return k
    raise KeyError(f"unknown config key {key!r} (known: {', '.join(sorted(SCHEMA))})")


def coerce(key: str, raw):
    kind, rule = SCHEMA[key]
    if kind == "bool":
        if isinstance(raw, bool):
            return raw
        s = str(raw).strip().lower()
        if s in ("1", "true", "yes", "on"):
            return True
        if s in ("0", "false", "no", "off"):
            return False
        raise ValueError(f"{key}: expected true/false, got {raw!r}")
    if kind == "int":
        try:
            val = int(str(raw).strip())
        except ValueError:
            raise ValueError(f"{key}: expected a whole number, got {raw!r}")
        lo, hi = rule
        if not lo <= val <= hi:
            raise ValueError(f"{key}: {val} is outside {lo}..{hi}")
        return val
    if kind == "enum":
        s = str(raw).strip().lower()
        if s not in rule:
            raise ValueError(f"{key}: {raw!r} is not one of {', '.join(rule)}")
        return s
    if kind == "model":
        s = str(raw).strip()
        if not s or not re.fullmatch(r"[A-Za-z0-9._:\[\]-]+", s):
            raise ValueError(f"{key}: {raw!r} is not a model alias or id (e.g. opus, sonnet)")
        return s
    return str(raw).strip()


def validate_config(cfg: dict) -> list:
    errors = []
    for key in SCHEMA:
        try:
            coerce(key, C.get_path(cfg, key))
        except KeyError:
            errors.append(f"{key}: missing")
        except ValueError as e:
            errors.append(str(e))
    return errors


def unknown_keys(over: dict, prefix: str = "") -> list:
    out = []
    for k, v in (over or {}).items():
        if k.startswith("$"):
            continue
        full = f"{prefix}{k}"
        if isinstance(v, dict) and any(s.startswith(full + ".") for s in SCHEMA):
            out += unknown_keys(v, full + ".")
        elif full not in SCHEMA:
            out.append(full)
    return out


# --------------------------------------------------------------------------- repo + store
class Repo(C.Repo):
    def __init__(self, root: Path):
        super().__init__(root)
        self.state_dir = self.common_dir / "campaign-simple"
        self.logs = self.root / "logs" / "campaign-simple"
        # .claude/project/ is project-owned (rule base-ownership): /update-ai never touches it.
        self.config_path = self.claude_dir / "project" / "campaign-simple.json"
        self.skill_dir = self.claude_dir / "skills" / "campaign-simple"
        self.tasks_path = self.state_dir / "tasks.json"
        self.plan_path = self.state_dir / "plan.json"

    @staticmethod
    def locate(start: Path | None = None) -> "Repo":
        return Repo(C.Repo.find(start or SCRIPT_DIR).root)

    def load_config(self) -> tuple:
        over = C.read_json(self.config_path, {}) if self.config_path.exists() else {}
        problems = []
        if self.config_path.exists() and not isinstance(over, dict):
            problems.append(f"{self.rel(self.config_path)} is not a JSON object -- using the defaults")
            over = {}
        for k in unknown_keys(over):
            problems.append(f"{self.rel(self.config_path)}: unknown key {k!r} (ignored)")
        cfg = C.deep_merge(DEFAULTS, {k: v for k, v in over.items() if not k.startswith("$")})
        problems += validate_config(cfg)
        return cfg, over, problems

    def py(self) -> str:
        return "py -3" if IS_WINDOWS else "python3"

    def head(self) -> str | None:
        return self.git_out("rev-parse", "HEAD")

    def dirty(self) -> list:
        r = self.git("status", "--porcelain")
        return [l for l in r.stdout.splitlines() if l.strip()] if r.returncode == 0 else []

    def source_root(self) -> str:
        """`sourceRoot` of .claude/project-profile.json (the template's default when absent)."""
        data = C.read_json(self.claude_dir / "project-profile.json", {}) or {}
        return str(data.get("sourceRoot") or "Assets/_Project").strip().strip("/")

    def tests_rel(self) -> str:
        return f"{self.source_root()}/Tests"

    def has_test_framework(self) -> bool:
        try:
            return f'"{TEST_FRAMEWORK}"' in (self.root / "Packages" / "manifest.json").read_text(encoding="utf-8")
        except OSError:
            return False

    def tracked(self, rel: str) -> bool:
        return self.git("ls-files", "--error-unmatch", "--", rel).returncode == 0


def load_tasks(repo: Repo) -> list:
    return list((C.read_json(repo.tasks_path, {}) or {}).get("tasks") or [])


def save_tasks(repo: Repo, tasks: list) -> None:
    C.write_json(repo.tasks_path, {"version": 1, "tasks": tasks})


def load_plan(repo: Repo) -> dict | None:
    return C.read_json(repo.plan_path, None)


def save_plan(repo: Repo, plan: dict) -> None:
    C.write_json(repo.plan_path, plan)


def task_number(tid: str) -> int:
    m = TASK_ID_RE.match(tid or "")
    return int(m.group(1)) if m else 0


def next_task_number(tasks: list) -> int:
    return max([task_number(t.get("id", "")) for t in tasks] or [0]) + 1


def counts(tasks: list) -> dict:
    out = {"pending": 0, "running": 0, "done": 0, "parked": 0}
    for t in tasks:
        out[t.get("status", "pending")] = out.get(t.get("status", "pending"), 0) + 1
    return out


# --------------------------------------------------------------------------- plan validation
def validate_batch(data, plan: dict | None, tasks: list, batch_size: int, require_tests: bool = True) -> list:
    """Errors of a planner output (empty = ok). Same check for the planner itself and the controller.
    require_tests: every task carries `tests` (the test gate is on); specs given anyway are always checked."""
    if not isinstance(data, dict):
        return ["the file is not a JSON object {notes, sections, tasks}"]
    errs = []
    notes, sections, new = data.get("notes"), data.get("sections"), data.get("tasks")

    if not isinstance(notes, list) or not all(isinstance(n, str) and n.strip() for n in notes):
        errs.append("notes: a list of non-empty strings")
    elif len(notes) > 60:
        errs.append(f"notes: {len(notes)} entries -- keep at most 60 (merge or drop stale ones)")
    elif any(len(n) > 400 for n in notes):
        errs.append("notes: every note at most 400 characters")

    if not isinstance(sections, list) or not sections:
        errs.append("sections: the full GDD section map (a non-empty list)")
        sections = sections if isinstance(sections, list) else []
    sec_ids, sec_by_id = [], {}
    for i, s in enumerate(sections):
        where = f"sections[{i}]"
        if not isinstance(s, dict):
            errs.append(f"{where}: an object")
            continue
        sid = s.get("id")
        if not isinstance(sid, str) or not SECTION_ID_RE.match(sid):
            errs.append(f"{where}.id: like S01")
        elif sid in sec_by_id:
            errs.append(f"{where}.id: {sid} is used twice")
        else:
            sec_ids.append(sid)
            sec_by_id[sid] = s
        for key in ("ref", "title"):
            if not isinstance(s.get(key), str) or not s.get(key).strip():
                errs.append(f"{where}.{key}: a non-empty string")
        st = s.get("status")
        if st not in SECTION_STATUS:
            errs.append(f"{where}.status: one of {', '.join(SECTION_STATUS)}")
        elif st == "na" and not str(s.get("reason") or "").strip():
            errs.append(f"{where}: status na needs a reason")
        elif st == "planned" and (not isinstance(s.get("tasks"), list) or not s.get("tasks")):
            errs.append(f"{where}: status planned needs the ids of its tasks in `tasks`")

    for old in (plan or {}).get("sections") or []:
        sid = old.get("id")
        cur = sec_by_id.get(sid)
        if cur is None:
            errs.append(f"section {sid} ({old.get('ref')}) from an earlier round is missing -- keep every section")
        elif old.get("status") == "planned":
            if cur.get("status") != "planned":
                errs.append(f"section {sid} was planned in an earlier round -- it stays planned")
            elif not set(old.get("tasks") or []) <= set(cur.get("tasks") or []):
                errs.append(f"section {sid}: keep its earlier task ids {old.get('tasks')}")

    if not isinstance(new, list):
        errs.append("tasks: a list (empty when no section is pending)")
        new = []
    if len(new) > batch_size:
        errs.append(f"tasks: {len(new)} tasks -- at most {batch_size} per round")
    known = {t.get("id") for t in tasks}
    first = next_task_number(tasks)
    batch_ids = []
    for i, t in enumerate(new):
        where = f"tasks[{i}]"
        if not isinstance(t, dict):
            errs.append(f"{where}: an object")
            continue
        tid = t.get("id")
        want = f"T{first + i:03d}"
        if tid != want:
            errs.append(f"{where}.id: {tid!r} -- must be {want} (ids continue from earlier rounds, in order)")
        if not isinstance(t.get("title"), str) or not 3 <= len(t.get("title").strip()) <= 120:
            errs.append(f"{where}.title: 3..120 characters")
        if t.get("tier") not in TIERS:
            errs.append(f"{where}.tier: one of {', '.join(TIERS)}")
        if t.get("workflow") not in WORKFLOWS:
            errs.append(f"{where}.workflow: one of {', '.join(WORKFLOWS)}")
        if not isinstance(t.get("goal"), str) or len(t.get("goal").strip()) < 20:
            errs.append(f"{where}.goal: 1-4 concrete sentences")
        ctx = t.get("context")
        if not isinstance(ctx, list) or not all(isinstance(x, str) and x.strip() for x in ctx) or len(ctx) > 12:
            errs.append(f"{where}.context: a list of at most 12 refs (GDD file#heading, code paths)")
        crit = t.get("criteria")
        if not isinstance(crit, list) or not 2 <= len(crit) <= 8 or not all(isinstance(x, str) and x.strip() for x in crit):
            errs.append(f"{where}.criteria: 2..8 checkable statements")
        deps = t.get("depends_on")
        if not isinstance(deps, list):
            errs.append(f"{where}.depends_on: a list of earlier task ids ([] when none)")
        else:
            for d in deps:
                if d not in known and d not in batch_ids:
                    errs.append(f"{where}.depends_on: {d!r} is not an earlier task")
        secs = t.get("sections")
        if not isinstance(secs, list):
            errs.append(f"{where}.sections: a list of section ids")
        else:
            for sid in secs:
                if sid not in sec_by_id:
                    errs.append(f"{where}.sections: {sid!r} is not in the section map")
        if require_tests or "tests" in t:
            errs += validate_test_specs(t, where, crit if isinstance(crit, list) else [])
        upd = t.get("updates_tests", [])
        if not isinstance(upd, list):
            errs.append(f"{where}.updates_tests: a list of earlier task ids ([] or left out when none)")
        else:
            for d in upd:
                if d not in known and d not in batch_ids:
                    errs.append(f"{where}.updates_tests: {d!r} is not an earlier task")
        if isinstance(tid, str):
            batch_ids.append(tid)

    all_ids = known | set(batch_ids)
    for s in sections:
        if isinstance(s, dict) and s.get("status") == "planned":
            for tid in s.get("tasks") or []:
                if tid not in all_ids:
                    errs.append(f"section {s.get('id')}: task {tid!r} does not exist")
    pending = [s for s in sections if isinstance(s, dict) and s.get("status") == "pending"]
    if not new and pending:
        errs.append(f"no tasks while {len(pending)} section(s) are pending -- plan the next pending sections "
                    "(or mark them na with a reason)")
    return errs


def callee(call: str) -> str:
    """The name a test spec's call is about: `WaveBudget(10, 1.5)` -> WaveBudget, `Stages.Get("6-10").Hp` -> Get."""
    m = CALLEE_RE.search(call or "")
    if m:
        return m.group(1)
    m = IDENT_RE.search(call or "")
    return m.group(0) if m else ""


def literal(expect: str) -> str:
    """A spec's expected value as it must appear in the test file (surrounding quotes dropped)."""
    s = str(expect or "").strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        s = s[1:-1]
    return s


def validate_test_specs(t: dict, where: str, criteria: list) -> list:
    """`tests`: what the executor must assert, derived from the criteria -- so the test pins the spec, not
    whatever the code happens to return."""
    if "tests" not in t:
        return [f"{where}.tests: missing -- a list of {{call, expect}} specs, [] when no criterion names a value"]
    specs = t.get("tests")
    if not isinstance(specs, list) or len(specs) > TEST_SPEC_MAX:
        return [f"{where}.tests: a list of at most {TEST_SPEC_MAX} {{call, expect}} specs"]
    errs = []
    crit_text = " ".join(str(c) for c in criteria).lower()
    for j, sp in enumerate(specs):
        w = f"{where}.tests[{j}]"
        if not isinstance(sp, dict) or not all(isinstance(sp.get(k), str) and sp.get(k).strip() for k in ("call", "expect")):
            errs.append(f'{w}: {{"call": "<expression>", "expect": "<literal>"}} with non-empty strings')
            continue
        if sp.get("mode", "EditMode") not in TEST_MODES:
            errs.append(f"{w}.mode: one of {', '.join(TEST_MODES)} (default EditMode)")
        if not callee(sp["call"]):
            errs.append(f"{w}.call: name what the test calls, e.g. WaveBudget(10, 1.5)")
        lit = literal(sp["expect"])
        if lit.lower() not in TRIVIAL_LITERALS and lit.lower() not in crit_text:
            errs.append(f"{w}.expect: {lit!r} is not in this task's criteria -- a spec only pins a value a "
                        "criterion states (copy it verbatim)")
    return errs


def merge_batch(repo: Repo, data: dict, round_no: int) -> list:
    tasks = load_tasks(repo)
    added = []
    for t in data.get("tasks") or []:
        entry = {k: t.get(k) for k in ("id", "title", "tier", "workflow", "goal", "context", "criteria",
                                       "depends_on", "sections", "tests", "updates_tests")}
        entry["tests"] = entry.get("tests") or []
        entry["updates_tests"] = entry.get("updates_tests") or []
        entry.update(status="pending", attempts=0, round=round_no)
        tasks.append(entry)
        added.append(entry)
    save_tasks(repo, tasks)
    save_plan(repo, {"notes": data.get("notes") or [], "sections": data.get("sections") or [],
                     "rounds": round_no, "updated_at": C.iso()})
    return added


# --------------------------------------------------------------------------- decision
def decide(tasks: list, plan: dict | None) -> tuple:
    """(kind, task|None, reason) -- derived from disk every turn."""
    by_id = {t.get("id"): t for t in tasks}
    for t in tasks:
        if t.get("status") == "running":
            return "EXECUTE", t, f"resume {t['id']} {t.get('title', '')} (attempt {int(t.get('attempts') or 0) + 1})"
    for t in tasks:
        if t.get("status") == "pending":
            deps = [by_id.get(d) for d in t.get("depends_on") or []]
            if all(d and d.get("status") == "done" for d in deps):
                return "EXECUTE", t, f"{t['id']} {t.get('title', '')}"
    parked = [t["id"] for t in tasks if t.get("status") == "parked"]
    blocked = [t["id"] for t in tasks if t.get("status") == "pending"]
    if parked or blocked:
        why = f"parked: {', '.join(parked)}" if parked else "no runnable task"
        return "STUCK", None, why + (f"; blocked behind them: {', '.join(blocked)}" if blocked else "")
    if plan is None:
        return "PLAN", None, "no plan yet -- round 1 maps the GDD and plans the first batch"
    pending = [s for s in plan.get("sections") or [] if s.get("status") == "pending"]
    if pending:
        return "PLAN", None, f"{len(pending)} GDD section(s) still pending"
    return "DONE", None, f"every GDD section planned or N/A, all {len(tasks)} task(s) done"


# --------------------------------------------------------------------------- prompts
def frontmatter_description(path: Path) -> str:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    if not lines or lines[0].strip() != "---":
        return ""
    for i, line in enumerate(lines[1:], 1):
        if line.strip() == "---":
            break
        if line.startswith("description:"):
            val = line.split(":", 1)[1].strip()
            if val in (">", "|", ">-", "|-"):
                parts = []
                for nxt in lines[i + 1:]:
                    if not nxt.startswith((" ", "\t")):
                        break
                    parts.append(nxt.strip())
                val = " ".join(parts)
            return val.strip().strip('"')
    return ""


def first_sentence(text: str, limit: int = 110) -> str:
    text = " ".join(text.split())
    m = re.search(r"(?<=[a-z0-9)\]])[.;](\s|$)| — | - ", text)
    if m:
        text = text[: m.start()]
    return C.short(text, limit)


def knowledge_index(repo: Repo) -> str:
    lines = []
    for skill in sorted((repo.claude_dir / "skills").glob("*/SKILL.md")):
        name = skill.parent.name
        if name in NOT_KNOWLEDGE:
            continue
        desc = first_sentence(frontmatter_description(skill))
        lines.append(f"- `{repo.rel(skill)}` — {desc}" if desc else f"- `{repo.rel(skill)}`")
    for cmd in WORKFLOW_COMMANDS:
        p = repo.claude_dir / "commands" / f"{cmd}.md"
        if p.exists():
            desc = first_sentence(frontmatter_description(p))
            lines.append(f"- workflow `{repo.rel(p)}`" + (f" — {desc}" if desc else ""))
    return "\n".join(lines) or "- (no project knowledge skills)"


def template(repo: Repo, name: str, tests: bool = True, **values) -> str:
    """A prompt file with its {{KEY}} values filled. `<!-- tests -->...<!-- /tests -->` blocks are kept only
    when the test gate is on, `<!-- no-tests -->...<!-- /no-tests -->` only when it is off."""
    text = (repo.skill_dir / "prompts" / name).read_text(encoding="utf-8")
    keep, drop = ("tests", "no-tests") if tests else ("no-tests", "tests")
    text = re.sub(rf"<!-- {drop} -->.*?<!-- /{drop} -->\n?", "", text, flags=re.S)
    text = re.sub(rf"<!-- /?{keep} -->\n?", "", text)
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    return text.rstrip() + "\n"


def tests_active(repo: Repo, cfg: dict) -> bool:
    return bool(C.get_path(cfg, "tests.enabled")) and repo.has_test_framework()


def task_line(t: dict, limit: int = 320) -> str:
    files = ", ".join((t.get("files") or [])[:6])
    bits = f"{t['id']} [{t.get('status')}] {t.get('title', '')}"
    if t.get("summary"):
        bits += f" — {C.short(t['summary'], limit)}"
    if files:
        bits += f" · files: {files}"
    if t.get("status") == "parked" and t.get("last_error"):
        bits += f" · parked because: {C.short(t['last_error'], 200)}"
    return "- " + bits


def build_plan_prompt(repo: Repo, cfg: dict, round_no: int, out: Path, plan: dict | None, tasks: list,
                      repair: list | None) -> str:
    py = repo.py()
    validate = f"{py} .claude/scripts/campaign-simple.py validate-plan {repo.rel(out)}"
    fixed = template(repo, "plan.md", tests_active(repo, cfg), BATCH=str(cfg["plan"]["batchSize"]), PY=py,
                     TESTS_DIR=repo.tests_rel(), SPEC_MAX=str(TEST_SPEC_MAX))
    _, gdd_desc = C.gdd_reference(repo, cfg)
    first = f"T{next_task_number(tasks):03d}"
    lines = ["", "## THIS RUN", f"- round: {round_no}",
             f"- GDD input: {gdd_desc}",
             f"- output file: `{repo.rel(out)}` (overwrite it)",
             f"- first task id of this round: {first}; at most {cfg['plan']['batchSize']} tasks",
             f"- validate: `{validate}`"]
    if plan is None:
        lines.append("- no plan yet: build the full section map and the notes, then plan the first batch.")
    else:
        lines += ["", "### Current plan (keep every section; rewrite the whole map with updated statuses)",
                  "```json", json.dumps({"notes": plan.get("notes") or [], "sections": plan.get("sections") or []},
                                        ensure_ascii=False, indent=1), "```"]
        if tasks:
            lines += ["", "### Tasks of earlier rounds (their summaries say what the code has now)"]
            lines += [task_line(t, 220) for t in tasks]
    if repair:
        lines += ["", "### Your previous output failed validation -- fix these, then validate again:"]
        lines += [f"- {e}" for e in repair[:40]]
    return fixed + "\n".join(lines) + "\n"


def build_exec_prompt(repo: Repo, task: dict, tasks: list, plan: dict | None, attempt: int, leftovers: bool,
                      tests: bool = False, scaffold_new: bool = False) -> str:
    tdir = repo.tests_rel()
    fixed = template(repo, "execute.md", tests, PY=repo.py(), KNOWLEDGE=knowledge_index(repo), TESTS_DIR=tdir)
    by_id = {t.get("id"): t for t in tasks}
    lines = ["", "## Shared notes (decisions every task follows)"]
    lines += [f"- {n}" for n in (plan or {}).get("notes") or []] or ["- (none)"]
    deps = [by_id[d] for d in task.get("depends_on") or [] if d in by_id]
    if deps:
        lines += ["", "## Done tasks this one builds on"]
        lines += [task_line(d) for d in deps]
    lines += ["", f"## TASK {task['id']} — {task.get('title', '')}",
              f"tier {task.get('tier')} · workflow {task.get('workflow') or 'none'}"
              + (f" · GDD sections {', '.join(task.get('sections') or [])}" if task.get("sections") else ""),
              "", f"Goal: {task.get('goal', '').strip()}"]
    if task.get("context"):
        lines += ["", "Read first:"] + [f"- {c}" for c in task["context"]]
    lines += ["", "Acceptance criteria:"] + [f"{i}. {c}" for i, c in enumerate(task.get("criteria") or [], 1)]
    if tests:
        specs = [s for s in task.get("tests") or [] if isinstance(s, dict)]
        if specs:
            lines += ["", f"Tests to write (step 4) — `{tdir}/<Mode>/{task['id']}_<Name>Tests.cs`, one assert per "
                          "spec, the expected value written exactly as given:"]
            lines += [f"- [{s.get('mode') or 'EditMode'}] `{s.get('call')}` == `{s.get('expect')}`" for s in specs]
        else:
            lines += ["", "Tests: no value spec for this task — still run the whole suite (step 4); add a "
                          f"`{task['id']}_*Tests.cs` only for pure logic you wrote."]
        if task.get("updates_tests"):
            lines += ["", f"This task changes values that tests of {', '.join(task['updates_tests'])} pin: you may "
                          "edit those test files — only the asserts these criteria change."]
        if scaffold_new:
            lines += ["", f"The test scaffold under `{tdir}/` (asmdefs + `{SMOKE_FILE}`) is new and lands in this "
                          "task's commit: it must compile and pass with your change. Never edit or delete the boot "
                          "smoke; add an asmdef reference only when a test needs it."]
    if attempt > 1 and task.get("last_error"):
        lines += ["", f"## Attempt {attempt} — the previous attempt was rejected:", task["last_error"].strip()]
    elif task.get("last_error"):
        lines += ["", "## An earlier run parked this task because:", task["last_error"].strip(),
                  "Its partial work is not in the tree; start fresh and avoid that failure."]
    if leftovers:
        lines += ["", "The working tree already holds changes of an earlier session of THIS task: start from "
                      "`git status` / `git diff`, keep what is right, fix what failed."]
    return fixed + "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- evidence
def parse_exec_result(run) -> dict:
    text = run.result_text or "\n".join(run.texts)
    found = None
    for m in RESULT_RE.finditer(text or ""):
        found = m.group("body")
    if not found:
        return {}
    obj = C.first_json(found)
    if obj is None:
        # the JSON may run past the line end: try up to the last brace of the message
        tail = text[text.rfind("CAMPAIGN_SIMPLE_RESULT:") + len("CAMPAIGN_SIMPLE_RESULT:"):]
        obj = C.first_json(tail)
    return obj if isinstance(obj, dict) else {}


def _content_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(c.get("text", "")) for c in content if isinstance(c, dict))
    return str(content or "")


def _json_error_count(text: str) -> int:
    obj = C.first_json(text)
    if obj is None:
        return 0
    found = 0

    def walk(x):
        nonlocal found
        if isinstance(x, dict):
            for k, v in x.items():
                kl = k.lower()
                if kl in ("errorcount", "error_count", "errors_count", "numerrors") and isinstance(v, int):
                    found = max(found, v)
                elif kl == "errors" and isinstance(v, list):
                    found = max(found, len(v))
                elif kl in ("severity", "type", "level") and str(v).lower() == "error":
                    found = max(found, 1)
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(obj)
    return found


def _read_stream(log: Path) -> list | None:
    """Every JSON object of a session's stream log (None when the log is missing)."""
    try:
        fh = open(log, encoding="utf-8", errors="replace")
    except (OSError, TypeError):
        return None
    out = []
    with fh:
        for raw in fh:
            raw = raw.strip()
            if not raw.startswith("{"):
                continue
            try:
                obj = json.loads(raw)
            except ValueError:
                continue
            if isinstance(obj, dict):
                out.append(obj)
    return out


def _unity_call(name: str, inp: dict) -> tuple:
    """(tool, params) of a Unity MCP call, direct or through unity_advanced_tool."""
    if name.endswith("unity_advanced_tool"):
        tool, params = str(inp.get("tool") or ""), inp.get("params")
    else:
        tool, params = name, inp
    return tool, (params if isinstance(params, dict) else {})


def _test_call(name: str, inp: dict) -> tuple:
    """('run' | 'job' | '', params) of a Unity MCP test-runner call, direct or through unity_advanced_tool."""
    tool, params = _unity_call(name, inp)
    if tool.endswith("unity_testing_run_tests"):
        return "run", params
    if tool.endswith("unity_testing_get_job"):
        return "job", params
    return "", params


def _find_job(obj):
    """The test-job object of a tool result (the plugin's answer may come wrapped)."""
    if isinstance(obj, dict):
        if "jobId" in obj and ("status" in obj or "success" in obj):
            return obj
        for v in obj.values():
            found = _find_job(v)
            if found:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = _find_job(v)
            if found:
                return found
    return None


def _test_mode(value) -> str:
    return "PlayMode" if str(value or "EditMode").strip().lower().startswith("play") else "EditMode"


# A shell command or Editor C# that may WRITE a code file. Naming one is not enough: grep / find -newer / cat /
# Select-String / git add only read. Every rule here is pinned by tests/test_campaign_simple.py.
_CODE_REF_RE = re.compile(r"\.(?:cs|asmdef|asmref)\b", re.I)
# redirections that write no file: 2>/dev/null, 2>&1, &>/dev/null, PowerShell 2>$null, cmd 2>nul
_NULL_REDIRECT_RE = re.compile(r"\d*>>?\s*(?:/dev/null\b|\$null\b|nul\b|&\d)|&>\s*/dev/null\b", re.I)
# .NET file API: PowerShell [IO.File]::WriteAllText, C# File.Delete, StreamWriter, AssetDatabase moves
_CSHARP_WRITE = (r"\bFile\s*\]?\s*(?:::|\.)\s*(?:Write|Append|Copy|Move|Delete|Replace|Create)\w*\s*\("
                 r"|\bnew\s+StreamWriter\s*\("
                 r"|\bAssetDatabase\s*\.\s*(?:DeleteAsset|MoveAsset|MoveAssetToTrash|CopyAsset|RenameAsset)\s*\(")
_CSHARP_WRITE_RE = re.compile(_CSHARP_WRITE)
_SHELL_WRITE_RE = re.compile(
    r"(?<![=\-\\])(?:>>?|\btee(?:\s+-a)?)\s*['\"]?(?:\$|[^\s'\";|&<>]*\.(?:cs|asmdef|asmref)\b)"  # into a code file / $var
    r"|\b(?:sed|perl)\s+(?:-\w+\s+)*(?:-\w*i|--in-place)"                    # in-place sed / perl
    r"|\b(?:mv|cp|rm|patch|truncate)\s"                                       # moves / copies / deletes / patches
    r"|\bgit\s+(?:checkout|restore|apply|stash|reset|mv|rm)\b"                # git rewrites the tree
    r"|\bopen\((?:[^()]|\([^()]*\))*['\"](?:[wax]|r\+)b?\+?['\"]"             # Python open(..., 'w'|'a'|'x'|'r+')
    r"|\.write_(?:text|bytes)\(|\bos\.(?:replace|rename|remove|unlink)\(|\bshutil\.(?:copy\w*|move)\("
    r"|(?i:\b(?:set|add|clear)-content\b|\bout-file\b|\b(?:new|copy|move|remove|rename)-item\b)"  # PowerShell
    r"|\b(?:dotnet\s+format|csharpier|jb\s+cleanupcode)\b"                   # formatters rewrite sources
    r"|" + _CSHARP_WRITE)


def _shell_edits_code(cmd: str) -> bool:
    """A Bash / PowerShell command that may write a C# / asmdef file."""
    return bool(_CODE_REF_RE.search(cmd) and _SHELL_WRITE_RE.search(_NULL_REDIRECT_RE.sub(" ", cmd)))


def _editor_code_edits_code(code: str) -> bool:
    """C# run in the Editor (unity_execute_code) that writes, moves or deletes a code file."""
    return bool(_CODE_REF_RE.search(code) and _CSHARP_WRITE_RE.search(code))


def scan_session(log: Path) -> dict | None:
    """One pass over a session's stream log -- the evidence every gate reads, no model involved:
    last_edit = seq of the last C# edit; compiles [(seq, is_error, text)] + compile_ts {seq: timestamp of its
    result}; runs [{seq, mode, filtered, job}] (test runs started); jobs [{seq, job}] (finished or polled
    test-job answers). None when the log is missing."""
    objs = _read_stream(log)
    if objs is None:
        return None
    seq, last_edit = 0, -1
    pending = {}  # tool_use id -> (kind, seq, extra)
    compiles, runs, jobs, compile_ts = [], [], [], {}
    for obj in objs:
        content = (obj.get("message") or {}).get("content") or []
        if not isinstance(content, list):
            continue
        if obj.get("type") == "assistant":
            for c in content:
                if not isinstance(c, dict) or c.get("type") != "tool_use":
                    continue
                seq += 1
                name, inp = str(c.get("name") or ""), c.get("input") or {}
                inp = inp if isinstance(inp, dict) else {}
                path = str(inp.get("file_path") or inp.get("path") or "").lower()
                cmd = str(inp.get("command") or "")
                tool, uparams = _unity_call(name, inp)
                kind, params = _test_call(name, inp)
                if name in EDIT_TOOLS and path.endswith(CODE_EXT):
                    last_edit = seq
                elif tool.endswith(("unity_script_create", "unity_script_update")):
                    last_edit = seq
                elif name in SHELL_TOOLS and _shell_edits_code(cmd):
                    last_edit = seq
                elif tool.endswith("unity_execute_code") and _editor_code_edits_code(str(uparams.get("code") or "")):
                    last_edit = seq
                elif name.endswith("unity_get_compilation_errors"):
                    pending[c.get("id")] = ("compile", seq, None)
                elif kind == "run":
                    pending[c.get("id")] = ("run", seq, {"mode": _test_mode(params.get("mode")),
                                                         "filtered": any(params.get(k) for k in TEST_FILTER_KEYS)})
                elif kind == "job":
                    pending[c.get("id")] = ("job", seq, None)
        elif obj.get("type") == "user":
            for c in content:
                if not (isinstance(c, dict) and c.get("type") == "tool_result" and c.get("tool_use_id") in pending):
                    continue
                kind, s, extra = pending.pop(c["tool_use_id"])
                is_error, text = bool(c.get("is_error")), _content_text(c.get("content"))
                if kind == "compile":
                    compiles.append((s, is_error, text))
                    compile_ts[s] = obj.get("timestamp")
                elif not is_error:
                    job = _find_job(C.first_json(text))
                    if kind == "run":
                        runs.append(dict(extra, seq=s, job=str((job or {}).get("jobId") or "")))
                        # the Unity MCP server polls once inside run_tests: a short suite's answer is already
                        # the job's final state (a get_job answer), so no get_job follows it
                        if job and str(job.get("status") or "").lower() in ("succeeded", "failed"):
                            jobs.append({"seq": s, "job": job})
                    elif job:
                        jobs.append({"seq": s, "job": job})
    return {"last_edit": last_edit, "compiles": compiles, "runs": runs, "jobs": jobs, "compile_ts": compile_ts}


def _accepted_compile(scan: dict) -> tuple:
    """(status, detail, seq) of the last compile check after the last C# edit."""
    after = [x for x in scan["compiles"] if x[0] > scan["last_edit"]]
    if not after:
        why = "no unity_get_compilation_errors call after the last C# edit" if scan["compiles"] else \
            "the session never called unity_get_compilation_errors"
        return "missing", why, -1
    s, is_error, text = after[-1]
    if is_error:
        return "missing", f"the last compile check failed to run: {C.short(text, 300)}", s
    if COMPILE_ERROR_RE.search(text) or _json_error_count(text) > 0:
        return "errors", f"the last compile check still shows errors: {C.short(text, 600)}", s
    return "ok", "", s


def compile_evidence(log: Path) -> tuple:
    """('ok' | 'missing' | 'errors', detail) from the session's stream log -- no model involved."""
    scan = scan_session(log)
    if scan is None:
        return "missing", "the session log is missing"
    status, detail, _ = _accepted_compile(scan)
    return status, detail


def code_touched_after_compile(root: Path, log: Path, paths: list) -> list:
    """Observe-only cross-check of the compile gate that does not depend on HOW a file was written:
    [(path, seconds)] for each code file of the change whose mtime is later than the result of the accepted
    compile check (stream-log timestamp). Empty without an accepted check or a timestamp. A code generator or
    a checkout that rewrites a file with the same content shows up too -- so it warns, it does not gate."""
    scan = scan_session(log)
    if scan is None:
        return []
    status, _, seq = _accepted_compile(scan)
    at = _parse_ts((scan.get("compile_ts") or {}).get(seq)) if status == "ok" else None
    if at is None:
        return []
    out = []
    for rel in paths:
        if not str(rel).lower().endswith(CODE_EXT):
            continue
        try:
            mtime = (Path(root) / rel).stat().st_mtime
        except OSError:
            continue  # deleted by the change
        if mtime > at + MTIME_SLACK_S:
            out.append((str(rel), round(mtime - at, 1)))
    return out


def _job_failures(job: dict) -> list:
    rows = []
    for f in ((job.get("progress") or {}).get("failuresSoFar") or []) + [
            t for t in job.get("tests") or [] if isinstance(t, dict) and str(t.get("status")) in ("Failed", "Inconclusive")]:
        if isinstance(f, dict):
            name = f.get("fullName") or f.get("name") or "?"
            msg = C.short(f.get("message") or "", 160)
            row = f"{name}{': ' + msg if msg else ''}"
            if row not in rows:
                rows.append(row)
    return rows


def test_evidence(log: Path, need_smoke: bool = True) -> tuple:
    """('ok' | 'missing' | 'failed', detail, summary). Each mode (EditMode, PlayMode) needs a finished,
    UNFILTERED run started after the last C# edit and after the compile check that passed it, with no failure:
    the whole suite is the regression check of every earlier task. need_smoke: PlayMode must run >= 1 test."""
    scan = scan_session(log)
    if scan is None:
        return "missing", "the session log is missing", ""
    _, _, compile_seq = _accepted_compile(scan)
    floor = max(scan["last_edit"], compile_seq)
    finished = {}
    for j in scan["jobs"]:  # later answers about the same job win
        job = j["job"]
        if str(job.get("status") or "").lower() in ("succeeded", "failed"):
            finished[str(job.get("jobId"))] = job
    parts, missing, failed = [], [], []
    for mode in TEST_MODES:
        runs = [r for r in scan["runs"] if r["mode"] == mode and r["seq"] > floor and r["job"]]
        full = [r for r in runs if not r["filtered"] and r["job"] in finished]
        if not full:
            if any(r["filtered"] for r in runs):
                missing.append(f"{mode}: the run used a filter -- run the WHOLE suite (no testNames / categories / "
                               "assemblies / groupNames / filter): it is the regression check of every earlier task")
            elif runs:
                missing.append(f"{mode}: the run never finished -- poll unity_testing_get_job (jobId, waitTimeout 60) "
                               "until its status is succeeded or failed")
            else:
                missing.append(f"{mode}: no test run after the last C# edit and its compile check -- "
                               f"unity_testing_run_tests mode {mode} (no filter), then unity_testing_get_job")
            continue
        job = finished[full[-1]["job"]]
        summ = job.get("summary") if isinstance(job.get("summary"), dict) else (job.get("progress") or {})
        total, passed, nfail = (int(summ.get("total") or 0), int(summ.get("passed") or 0),
                                int(summ.get("failed") or 0))
        parts.append(f"{mode} {passed}/{total}")
        if str(job.get("status")).lower() == "failed" or nfail > 0:
            rows = _job_failures(job)
            err = str(job.get("error") or "").strip()
            failed.append(f"{mode}: {nfail} of {total} test(s) failed" + (f" -- {'; '.join(rows[:4])}" if rows else "")
                          + (f" (run error: {C.short(err, 200)})" if err else ""))
        elif mode == "PlayMode" and need_smoke and total == 0:
            failed.append(f"PlayMode ran 0 tests -- the boot smoke ({SMOKE_FILE}) must compile and run")
    summary = " · ".join(parts)
    if failed:
        return "failed", "; ".join(failed), summary
    if missing:
        return "missing", "; ".join(missing), summary
    return "ok", "", summary


def staged_status(repo: Repo) -> list:
    """[(code, path)] of the whole change, staged with `git add -A`; a rename counts as D + A."""
    repo.git("add", "-A")
    r = repo.git("diff", "--cached", "--name-status", "--no-renames", "-z")
    out = []
    if r.returncode == 0:
        tokens = [t for t in r.stdout.split("\0")]
        i = 0
        while i + 1 < len(tokens):
            code, path = tokens[i].strip(), tokens[i + 1].strip()
            if code and path:
                out.append((code[0], path))
            i += 2
    return out


def staged_files(repo: Repo) -> list:
    return [p for _, p in staged_status(repo)]


def test_file_problems(repo: Repo, task: dict, entries: list) -> list:
    """Deterministic checks on the test files of the change: the task's own test file asserts every spec (its
    expected literal and the name it calls are in the file); no earlier task's test, scaffold asmdef or the
    boot smoke was edited or deleted (unless the task's updates_tests names that task)."""
    pre = repo.tests_rel() + "/"
    tid = task.get("id")
    allowed = set(task.get("updates_tests") or [])
    problems, own = [], []
    for code, path in entries:
        if not path.startswith(pre):
            continue
        base = path.rsplit("/", 1)[-1]
        m = TASK_TEST_RE.match(base)
        if base == SMOKE_FILE and code in ("M", "D"):
            problems.append(f"{path}: the boot smoke belongs to the campaign -- do not edit or delete it; fix the "
                            "code it catches")
        elif base in (f"{EDIT_ASMDEF}.asmdef", f"{PLAY_ASMDEF}.asmdef") and code == "D":
            problems.append(f"{path}: the test scaffold belongs to the campaign -- do not delete it")
        elif m and m.group(1) != tid and code in ("M", "D") and m.group(1) not in allowed:
            problems.append(f"{path}: the tests of {m.group(1)} pin that task's criteria -- fix your code instead "
                            "(a test changes only when this task's criteria change that value: updates_tests)")
        elif m and m.group(1) == tid and code != "D":
            own.append(path)
    specs = [s for s in task.get("tests") or [] if isinstance(s, dict) and s.get("call") and s.get("expect")]
    if specs:
        if not own:
            problems.append(f"no test file of this task -- write {pre}<Mode>/{tid}_<Name>Tests.cs with one assert "
                            "per spec")
        else:
            text = ""
            for p in own:
                try:
                    text += (repo.root / p).read_text(encoding="utf-8", errors="replace") + "\n"
                except OSError:
                    pass
            miss = [f"`{s['call']}` == `{s['expect']}`" for s in specs
                    if literal(s["expect"]) not in text or (callee(s["call"]) and callee(s["call"]) not in text)]
            if miss:
                problems.append(f"the task's tests ({', '.join(own)}) do not assert every spec -- missing the expected "
                                "literal or the name called: " + "; ".join(miss))
    return problems


def preflight(repo: Repo) -> tuple:
    """(passed, findings text) -- definite critical findings of backlog-preflight.py block."""
    if not (repo.scripts / "backlog-preflight.py").exists():
        return True, "preflight script missing -- skipped"
    rc, js, text = repo.run_script("backlog-preflight.py", timeout=600)
    if not isinstance(js, dict):
        return True, f"preflight did not run ({C.short(text, 200)}) -- skipped"
    hard = [f for f in js.get("findings") or [] if f.get("severity") == "critical" and f.get("confidence") == "definite"]
    lines = [f"{f.get('file')}:{f.get('line')} [{f.get('rule')}] {C.short(f.get('evidence'), 160)} -> "
             f"{C.short(f.get('suggestion'), 200)}" for f in hard[:15]]
    return not hard, "\n".join(lines)


# --------------------------------------------------------------------------- test scaffold
def _read_asmdef(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def game_assemblies(repo: Repo) -> list:
    """Names of the runtime asmdefs under the source root (not Editor-only, not test assemblies): what the
    test assemblies reference, so a test can call any game code."""
    root = repo.root / repo.source_root()
    tests = (repo.root / repo.tests_rel()).resolve()
    names = set()
    for p in sorted(root.rglob("*.asmdef")) if root.is_dir() else []:
        if tests == p.resolve().parent or tests in p.resolve().parents:
            continue
        data = _read_asmdef(p)
        name = str((data or {}).get("name") or "").strip()
        if not name:
            continue
        if (data.get("includePlatforms") or []) == ["Editor"] or "UNITY_INCLUDE_TESTS" in (data.get("defineConstraints") or []):
            continue
        names.add(name)
    return sorted(names)


def asmdef_text(name: str, editor_only: bool, refs: list) -> str:
    data = {
        "name": name, "rootNamespace": "CampaignTests",
        "references": ["UnityEngine.TestRunner", "UnityEditor.TestRunner", *refs],
        "includePlatforms": ["Editor"] if editor_only else [], "excludePlatforms": [],
        "allowUnsafeCode": False, "overrideReferences": True, "precompiledReferences": ["nunit.framework.dll"],
        "autoReferenced": False, "defineConstraints": ["UNITY_INCLUDE_TESTS"], "versionDefines": [],
        "noEngineReferences": False,
    }
    return json.dumps(data, indent=4) + "\n"


def scaffold_paths(repo: Repo) -> dict:
    base = f"{repo.tests_rel()}"
    return {"edit": f"{base}/EditMode/{EDIT_ASMDEF}.asmdef", "play": f"{base}/PlayMode/{PLAY_ASMDEF}.asmdef",
            "smoke": f"{base}/PlayMode/{SMOKE_FILE}"}


def ensure_scaffold(repo: Repo, cfg: dict) -> list:
    """Write the missing pieces of the test scaffold (never overwrites); the repo-relative paths written."""
    paths, refs, written = scaffold_paths(repo), None, []
    for key, name, editor_only in (("edit", EDIT_ASMDEF, True), ("play", PLAY_ASMDEF, False)):
        path = repo.root / paths[key]
        if not path.exists():
            refs = game_assemblies(repo) if refs is None else refs
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(asmdef_text(name, editor_only, refs), encoding="utf-8")
            written.append(paths[key])
    smoke, tpl = repo.root / paths["smoke"], repo.skill_dir / "tests" / SMOKE_TEMPLATE
    if C.get_path(cfg, "tests.smoke") and not smoke.exists() and tpl.exists():
        text = tpl.read_text(encoding="utf-8").replace("{{SOURCE_ROOT}}", repo.source_root()) \
            .replace("{{SMOKE_SECONDS}}", str(int(C.get_path(cfg, "tests.smokeSeconds") or 8)))
        smoke.parent.mkdir(parents=True, exist_ok=True)
        smoke.write_text(text, encoding="utf-8")
        written.append(paths["smoke"])
    return written


# --------------------------------------------------------------------------- Discord report
# Python twins of the backlog loop's get_token_report / get_timing_breakdown / format_loop_cumulative
# (run-backlog-loop.sh): same fields, same wording, same rounding, so a /campaign-simple notice reads like
# the loop's.
def _round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


def _num(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else repr(round(x, 1))


def fmt_tokens(n: float) -> str:
    if n >= 1_000_000:
        return _num(_round_half_up(n / 100_000) / 10) + "M"
    if n >= 1000:
        return _num(_round_half_up(n / 100) / 10) + "K"
    return str(_round_half_up(n))


def fmt_cost(c: float) -> str:
    cents = _round_half_up(c * 100)
    return f"{cents // 100}.{cents % 100:02d}"


def fmt_secs(s: float) -> str:
    return _num(_round_half_up(s / 6) / 10) + "m" if s >= 60 else f"{_round_half_up(s)}s"


def fmt_duration(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def session_report(log: Path) -> dict:
    """{summary, per_model, total_tokens, cost_usd} of one session from the CLI's result line(s): modelUsage /
    total_cost_usd are session-cumulative (last / max), usage / num_turns per segment (summed); no result line
    -> the assistant snapshots (tokens only, marked partial)."""
    empty = {"summary": "", "per_model": "", "total_tokens": 0, "cost_usd": 0.0}
    objs = _read_stream(log)
    if not objs:
        return empty
    results = [o for o in objs if o.get("type") == "result"]
    mus = [o["modelUsage"] for o in results if isinstance(o.get("modelUsage"), dict) and o["modelUsage"]]
    turns = sum(int(o.get("num_turns") or 0) for o in results)
    rows, partial = [], False

    def n(d, k):
        return float((d or {}).get(k) or 0)

    if mus:
        for name, v in mus[-1].items():
            rows.append({"name": re.sub(r"^claude-", "", str(name)), "tin": n(v, "inputTokens"),
                         "tout": n(v, "outputTokens"), "tcw": n(v, "cacheCreationInputTokens"),
                         "tcr": n(v, "cacheReadInputTokens"), "cost": n(v, "costUSD")})
        tin, tout, tcw, tcr = (sum(r[k] for r in rows) for k in ("tin", "tout", "tcw", "tcr"))
        cost = sum(r["cost"] for r in rows)
    elif results:
        tin, tout, tcw, tcr = (sum(n(o.get("usage"), k) for o in results) for k in
                               ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        cost = max(float(o.get("total_cost_usd") or 0) for o in results)
    else:
        best = {}
        for o in objs:
            msg = o.get("message") or {}
            if o.get("type") == "assistant" and msg.get("id") is not None and isinstance(msg.get("usage"), dict):
                cur = best.get(msg["id"])
                if cur is None or n(msg["usage"], "output_tokens") >= n(cur, "output_tokens"):
                    best[msg["id"]] = msg["usage"]
        tin, tout, tcw, tcr = (sum(n(u, k) for u in best.values()) for k in
                               ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        cost, turns, partial = 0.0, len(best), True
    total = tin + tout + tcw + tcr
    if total <= 0:
        return empty
    summary = [f"{fmt_tokens(total)} total" + (f" | ~${fmt_cost(cost)}" if cost > 0 else ""),
               f"In {fmt_tokens(tin)} | Out {fmt_tokens(tout)}", f"Cache W {fmt_tokens(tcw)} | R {fmt_tokens(tcr)}"]
    if turns > 0:
        summary.append(f"{turns} turns")
    if partial:
        summary.append("(partial: no result line)")
    srt = sorted(({**r, "tok": r["tin"] + r["tout"] + r["tcw"] + r["tcr"]} for r in rows), key=lambda r: -r["cost"])
    top, rest = srt[:4], srt[4:]
    per_model = [f"{r['name']}: {fmt_tokens(r['tok'])} | ~${fmt_cost(r['cost'])}" for r in top]
    if rest:
        per_model.append(f"+{len(rest)} more: {fmt_tokens(sum(r['tok'] for r in rest))} | "
                         f"~${fmt_cost(sum(r['cost'] for r in rest))}")
    return {"summary": "\n".join(summary), "per_model": "\n".join(per_model), "total_tokens": int(total),
            "cost_usd": float(cost)}


def _tool_category(name: str) -> str:
    if name in SHELL_TOOLS:
        return "exec"
    if name.startswith("mcp__"):
        parts = name.split("__")
        return parts[2] if len(parts) >= 3 else name[len("mcp__"):]
    return name


def _parse_ts(ts: str) -> float | None:
    try:
        s = str(ts).rstrip("Z")
        main, _, frac = s.partition(".")
        base = dt.datetime.strptime(main, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp()
        return base + (float("0." + frac) if frac.isdigit() else 0.0)
    except (TypeError, ValueError):
        return None


def timing_breakdown(log: Path) -> str:
    """Approximate per-tool time + tokens table: the gap between consecutive tool results goes to the tool whose
    result ends it; a turn's usage is split evenly over the tool calls it made. Header + top 8 + '+N more'."""
    objs = _read_stream(log) or []
    asst = [o for o in objs if o.get("type") == "assistant" and (o.get("message") or {}).get("id") is not None]
    idcat, msgcats, usage = {}, {}, {}
    for o in asst:
        msg = o["message"]
        cats = []
        for c in msg.get("content") or []:
            if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") is not None:
                cat = _tool_category(str(c["name"]))
                cats.append(cat)
                if c.get("id") is not None:
                    idcat[c["id"]] = cat
        if cats:
            msgcats[msg["id"]] = cats  # the last snapshot with tool calls wins
        if isinstance(msg.get("usage"), dict):
            cur = usage.get(msg["id"])
            if cur is None or float(msg["usage"].get("output_tokens") or 0) >= float(cur.get("output_tokens") or 0):
                usage[msg["id"]] = msg["usage"]
    toks = {}
    for mid, u in usage.items():
        cats = msgcats.get(mid) or []
        if cats:
            tok = sum(float(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "output_tokens",
                                                     "cache_read_input_tokens"))
            for cat in cats:
                toks[cat] = toks.get(cat, 0.0) + tok / len(cats)
    events = []
    for o in objs:
        if o.get("type") == "user" and o.get("timestamp") is not None and o.get("message") is not None:
            t = _parse_ts(o["timestamp"])
            content = (o.get("message") or {}).get("content")
            cats = [idcat[c["tool_use_id"]] for c in (content if isinstance(content, list) else [])
                    if isinstance(c, dict) and c.get("type") == "tool_result" and c.get("tool_use_id") in idcat]
            if t is not None and cats:
                events.append((t, cats))
    events.sort(key=lambda e: e[0])
    secs = {}
    for i in range(1, len(events)):
        gap = events[i][0] - events[i - 1][0]
        if gap >= 0:
            for cat in events[i][1]:
                secs[cat] = secs.get(cat, 0.0) + gap / len(events[i][1])
    cats = sorted(set(secs) | set(toks))
    if not cats:
        return ""
    rows = sorted(({"name": c, "secs": secs.get(c, 0.0), "toks": toks.get(c, 0.0)} for c in cats),
                  key=lambda r: -r["secs"])
    top, rest = rows[:8], rows[8:]
    w = max([12] + [len(r["name"]) for r in top])
    lines = ["Tool".ljust(w) + "  " + "Time".rjust(7) + "  " + "Tokens".rjust(8)]
    lines += [r["name"].ljust(w) + "  " + fmt_secs(r["secs"]).rjust(7) + "  " + fmt_tokens(r["toks"]).rjust(8)
              for r in top]
    if rest:
        lines.append(f"+{len(rest)} more".ljust(w) + "  " + fmt_secs(sum(r["secs"] for r in rest)).rjust(7) + "  "
                     + fmt_tokens(sum(r["toks"] for r in rest)).rjust(8))
    return "\n".join(lines)


def format_cumulative(sessions: int, tokens: float, usd: float) -> str:
    """'12 sessions | 41.2M tok | ~$28.90' -- empty before the first measured session."""
    if sessions <= 0:
        return ""
    tf = f"{tokens / 1e6:.1f}M" if tokens >= 1e6 else f"{tokens / 1e3:.1f}K" if tokens >= 1e3 else f"{int(tokens)}"
    return f"{sessions} sessions | {tf} tok" + (f" | ~${usd:.2f}" if usd > 0 else "")


# --------------------------------------------------------------------------- session environment
def configure_session_env(repo: Repo, cfg: dict) -> str:
    """campaign.py's runner builds `<CAMPAIGN_CLAUDE_CMD> -p --output-format stream-json ...`: the lean
    flags ride in that prefix. Returns a one-line description for the banner."""
    base = C.resolve_cmd("CAMPAIGN_SIMPLE_CLAUDE_CMD", [C.claude_executable()])
    desc = "full context"
    if cfg.get("leanContext", True):
        mcp, servers = write_lean_mcp_config(repo)
        if mcp:
            base += ["--strict-mcp-config", "--mcp-config", str(mcp)]
        base += ["--disable-slash-commands", "--disallowedTools", "Agent"]
        os.environ["ENABLE_CLAUDEAI_MCP_SERVERS"] = "false"
        desc = "lean context (" + (f"MCP {' + '.join(servers)} only" if mcp else "no unity/codegraph in .mcp.json!") + \
               ", no skill listing, no subagents)"
    os.environ["CAMPAIGN_CLAUDE_CMD"] = json.dumps(base)
    return desc


def write_lean_mcp_config(repo: Repo) -> tuple:
    """(path, names) of an MCP config holding ONLY the servers a task session needs (LEAN_MCP_SERVERS, copied
    as they are from the project's .mcp.json), or (None, []) when .mcp.json has none of them. The project's
    .mcp.json also lists servers a task never uses (gitlab, the http servers of the company); passing it whole
    would start them in every session -- tokens for their tool schemas, a login prompt nobody answers, and a
    server whose ${TOKEN} is unset."""
    data = C.read_json(repo.root / ".mcp.json", {}) or {}
    servers = {k: v for k, v in (data.get("mcpServers") or {}).items() if k in LEAN_MCP_SERVERS}
    if not servers:
        return None, []
    path = repo.state_dir / "mcp-lean.json"
    C.write_json(path, {"mcpServers": servers})
    return path, [k for k in LEAN_MCP_SERVERS if k in servers]


def mcp_has_unity(repo: Repo) -> bool:
    data = C.read_json(repo.root / ".mcp.json", {}) or {}
    return "unity" in (data.get("mcpServers") or {})


# EZG commit format `<prefix> Tag: <subject>` (skill push-in-session): exactly one tag, by the task's workflow.
COMMIT_TAGS = {"new-ui": "UI", "new-package": "Mon"}


def commit_message(task: dict) -> str:
    """`+ Feat: T012 <title>` (`+ UI:` for a new-ui task, `+ Mon:` for a new-package task)."""
    title = " ".join(str(task.get("title") or "").split())
    tag = COMMIT_TAGS.get(str(task.get("workflow") or ""), "Feat")
    return f"+ {tag}: {task['id']} {title}".rstrip()


def restart_unity_script(repo: Repo) -> Path:
    """The restart-unity skill's own script (EZG keeps it under the skill, not in .claude/scripts/)."""
    return repo.claude_dir / "skills" / "restart-unity" / "scripts" / (
        "restart-unity.ps1" if IS_WINDOWS else "restart-unity.sh")


def restart_unity_cmd(repo: Repo, open_only: bool, windows: bool | None = None) -> list | None:
    """kill + reopen this project's Editor, or (open_only) open it only when no Editor GUI runs. None when the
    script is missing. Its last stdout line is the status (RESTARTED / OPENED / ALREADY_RUNNING / ERROR ...)."""
    windows = IS_WINDOWS if windows is None else windows
    script = repo.claude_dir / "skills" / "restart-unity" / "scripts" / (
        "restart-unity.ps1" if windows else "restart-unity.sh")
    if not script.exists():
        return None
    if windows:
        return ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
                "-Project", str(repo.root), *(["-OpenOnly"] if open_only else [])]
    return ["bash", str(script), "--project", str(repo.root), *(["--open-only"] if open_only else [])]


def editor_running(repo: Repo):
    """True / False, or None when unknown (Windows)."""
    if IS_WINDOWS or not shutil.which("pgrep"):
        return None
    r = subprocess.run(["pgrep", "-if", "--", f"-projectpath {repo.root}"], capture_output=True, timeout=30)
    return r.returncode == 0


# --------------------------------------------------------------------------- controller
class Controller(C.Controller):
    def title(self) -> str:
        return "Campaign-simple"

    def open_log(self) -> None:
        self.repo.logs.mkdir(parents=True, exist_ok=True)
        self.log_path = self.repo.logs / f"controller-{C.stamp()}.log"
        self.log_file = open(self.log_path, "a", encoding="utf-8")

    # -- Discord -----------------------------------------------------------
    def context(self) -> dict:
        return getattr(self, "_ctx", None) or {"label": self.title(), "kind": "campaign"}

    def set_context(self, label: str, kind: str, run=None) -> None:
        self._ctx = {"label": label, "kind": kind}

    def progress(self) -> str:
        tasks = load_tasks(self.repo)
        return f"{counts(tasks)['done']}/{len(tasks)}" if tasks else ""

    def cumulative(self) -> str:
        r = self.state.get("report_totals") or {}
        return format_cumulative(int(r.get("sessions") or 0), float(r.get("tokens") or 0), float(r.get("usd") or 0))

    def notify(self, event: str, details: str, run=None, label: str | None = None, **over) -> None:
        """One Discord notice with the backlog loop's full report: the session's tokens / per-model cost /
        per-tool time / duration / log (when a run is given), the campaign's running total and position."""
        title, desc = NOTICE_TEXT.get(event, (None, None))
        fields = {"title": title, "description": desc, "cumulative": self.cumulative(), "progress": self.progress()}
        if run is not None and getattr(run, "log", None):
            rep = session_report(run.log)
            fields.update(tokens=rep["summary"], per_model=rep["per_model"], breakdown=timing_breakdown(run.log),
                          duration=fmt_duration(C.now() - float(getattr(run, "started", C.now()))),
                          url=str(run.log))
        fields.update({k: v for k, v in over.items() if v is not None})
        C.notify(self.repo, self.cfg, event, task=label or self.context()["label"], details=details, **fields)

    def event(self, kind: str, message: str, notify_event: str | None = None, **data) -> None:
        """Every controller event lands in state + the console; the ones the shared runtime raises without a
        notice (API retries, failed runs, Editor recovery) and the usage-limit wait also go to Discord."""
        ctx = self.context()
        if kind == "LIMIT_WAIT":
            message = message.replace("the same planning run again",
                                      "the same task session again" if ctx["kind"] == "task" else
                                      "the same planning session again")
            notify_event = "LIMIT_WAIT" if ctx["kind"] == "task" else "CAMPAIGN_WAITING"
        super().event(kind, message, None, **data)
        ev = notify_event or AUTO_NOTIFY.get(kind)
        if ev:
            self.notify(ev, message)

    # -- main --------------------------------------------------------------
    def run(self) -> int:
        ok, lease = self.lease.acquire({"run_id": self.run_id, "log": None})
        if not ok:
            print(f"campaign-simple: another controller runs already (pid {lease.get('pid')}, since "
                  f"{lease.get('started_at')}).", file=sys.stderr)
            return EXIT_ERROR
        self.open_log()
        self.lease.update(log=self.repo.rel(self.log_path))
        try:
            (self.repo.state_dir / "stop.json").unlink()
        except OSError:
            pass
        self.install_signal_handlers()
        C.set_console_title(f"Campaign-simple - {self.repo.root.name}")
        ctx = configure_session_env(self.repo, self.cfg)
        self.state.set(status="running", run_id=self.run_id, started_at=C.iso(), pid=os.getpid(), last_error=None,
                       stuck_reason=None, plan_attempts=0, editor_recoveries=0, ram_skip_notified=False)
        p, e = self.cfg["plan"], self.cfg["execute"]
        self.tests_on = tests_active(self.repo, self.cfg)
        gates = "compile · " + (f"tests (EditMode + PlayMode{' + boot smoke' if self.cfg['tests']['smoke'] else ''}, "
                                f"{self.repo.tests_rel()})" if self.tests_on else
                                "tests OFF" + ("" if self.cfg["tests"]["enabled"] else " (tests.enabled=false)") +
                                ("" if self.repo.has_test_framework() else f" ({TEST_FRAMEWORK} not in Packages/manifest.json)")) \
            + " · preflight"
        self.say(f"Campaign-simple {VERSION} -- {self.repo.root.name} ({self.repo.root})")
        self.say(f"plan: {p['model']} / effort {p['effort']} · execute: XS/S {e['smallModel']}, M/L + retries "
                 f"{e['largeModel']} / effort {e['effort']} · {ctx}")
        self.say(f"gates: {gates}")
        self.say(f"log: {self.repo.rel(self.log_path)} · stop: close this window, Ctrl+C, or `campaign-simple.py stop`")
        tasks, plan = load_tasks(self.repo), load_plan(self.repo)
        kind, task, reason = decide(tasks, plan)
        c = counts(tasks)
        self.event("STARTED", f"controller {self.run_id} started (pid {os.getpid()})\n"
                              f"Plan {p['model']}/{p['effort']} · execute XS/S {e['smallModel']}, M/L + retries "
                              f"{e['largeModel']} / {e['effort']} · {ctx}\n"
                              f"Gates: {gates}\n"
                              f"Progress: {c['done']}/{len(tasks)} task(s) done, {c['parked']} parked, "
                              f"{(plan or {}).get('rounds', 0)} planning round(s), "
                              f"{sum(1 for s in (plan or {}).get('sections') or [] if s.get('status') == 'pending')} "
                              f"GDD section(s) pending\nNext: {kind} -- {reason}\nCost so far: {self.cost_line()}",
                   "CAMPAIGN_STARTED")
        code = EXIT_ERROR
        try:
            code = self.loop()
        except KeyboardInterrupt:
            self.event("STOPPED", "interrupted (Ctrl+C)")
            code = EXIT_STOPPED
        except C.AuthFailure:
            code = EXIT_AUTH
        except Exception as exc:
            self.state.set(last_error=f"{type(exc).__name__}: {exc}")
            self.set_context(self.title(), "campaign")
            self.event("ERROR", f"{type(exc).__name__}: {exc}\nProgress: {self.progress()} task(s) done · "
                                f"{self.cost_line()}", "CAMPAIGN_STOPPED")
            self.say(traceback.format_exc())
            code = EXIT_ERROR
        finally:
            self.kill_child()
            status = {EXIT_DONE: "done", EXIT_STUCK: "stuck", EXIT_AUTH: "auth-failed",
                      EXIT_STOPPED: "stopped"}.get(code, "error")
            self.state.set(status=status, ended_at=C.iso(), pid=None)
            self.lease.release()
            if self.log_file:
                self.log_file.close()
        return code

    def loop(self) -> int:
        while True:
            self.set_context(self.title(), "campaign")
            mode = self.stop_request()
            if mode:
                self.event("STOPPED", f"stopped on request ({mode}) · {self.progress()} task(s) done · "
                                      f"{self.cost_line()}", "CAMPAIGN_STOPPED")
                return EXIT_STOPPED
            tasks, plan = load_tasks(self.repo), load_plan(self.repo)
            kind, task, reason = decide(tasks, plan)
            self.lease.update(step=kind, task=(task or {}).get("id"), reason=reason, at=C.iso())
            self.state.set(step=kind, step_reason=reason)
            self.say(f"STEP  {kind} -- {reason}")
            if kind in ("PLAN", "DONE"):
                self.round_done(tasks, plan)
            if kind == "EXECUTE":
                code = self.execute(task["id"])
            elif kind == "PLAN":
                code = self.plan(plan, tasks)
            elif kind == "STUCK":
                return self.stuck(reason + " -- `/campaign-simple` again retries the parked tasks with a fresh budget "
                                           "(`status` shows why each was parked)")
            else:
                done = [t for t in tasks if t.get("status") == "done"]
                avg = sum(float(t.get("cost_usd") or 0) for t in done) / len(done) if done else 0
                self.event("DONE", f"{reason}\n{len(done)} task(s) built and committed in {(plan or {}).get('rounds', 0)} "
                                   f"planning round(s) · {sum(1 for s in (plan or {}).get('sections') or [] if s.get('status') == 'na')} "
                                   f"GDD section(s) N/A\nCost: {self.cost_line()}"
                                   + (f" · avg ${avg:.2f} per task" if done else ""), "CAMPAIGN_DONE")
                return EXIT_DONE
            if code is not None:
                return code

    def round_done(self, tasks: list, plan: dict | None) -> None:
        """CAMPAIGN_PHASE_DONE once per planning round, when none of its tasks is pending or running any more."""
        r = int((plan or {}).get("rounds") or 0)
        if r <= 0 or int(self.state.get("round_done_sent") or 0) >= r:
            return
        mine = [t for t in tasks if int(t.get("round") or 0) == r]
        if not mine or any(t.get("status") in ("pending", "running") for t in mine):
            return
        done = [t for t in mine if t.get("status") == "done"]
        parked = [t for t in mine if t.get("status") == "parked"]
        commits = [t.get("commit") for t in done if t.get("commit")]
        usd = sum(float(t.get("cost_usd") or 0) for t in mine)
        pending = sum(1 for s in (plan or {}).get("sections") or [] if s.get("status") == "pending")
        self.state.set(round_done_sent=r)
        self.event("ROUND_DONE", f"round {r}: {len(done)}/{len(mine)} task(s) done"
                                 + (f", parked {', '.join(t['id'] for t in parked)}" if parked else "")
                                 + (f" · commits {commits[0]}..{commits[-1]}" if commits else "")
                                 + f" · round cost ${usd:.2f}\n{pending} GDD section(s) still pending"
                                 + (" -- planning the next round" if pending else ""),
                   "CAMPAIGN_PHASE_DONE")

    def stuck(self, reason: str) -> int:
        self.state.set(stuck_reason=reason)
        tasks = load_tasks(self.repo)
        parked = [f"{t['id']} {C.short(t.get('title'), 60)}: {C.short(t.get('last_error'), 160)}"
                  for t in tasks if t.get("status") == "parked"]
        self.set_context(self.title(), "campaign")
        self.event("STUCK", reason + (("\nParked:\n" + "\n".join(parked[:5])) if parked else "")
                   + f"\nProgress: {self.progress()} task(s) done · {self.cost_line()}", "CAMPAIGN_STUCK")
        return EXIT_STUCK

    # -- cost --------------------------------------------------------------
    def add_cost(self, bucket: str, run, task: dict | None = None) -> None:
        r = run.result or {}
        usd = float(r.get("total_cost_usd") or 0)
        usage = r.get("usage") or {}
        keys = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
        totals = self.state.get("totals") or {}
        b = totals.setdefault(bucket, {"usd": 0.0, "sessions": 0, **{k: 0 for k in keys}})
        b["usd"] = round(b["usd"] + usd, 4)
        b["sessions"] += 1
        for k in keys:
            b[k] = int(b.get(k) or 0) + int(usage.get(k) or 0)
        rep = session_report(run.log) if getattr(run, "log", None) else {"total_tokens": 0, "cost_usd": 0.0}
        rt = self.state.get("report_totals") or {"sessions": 0, "tokens": 0, "usd": 0.0}
        rt = {"sessions": int(rt.get("sessions") or 0) + 1, "tokens": int(rt.get("tokens") or 0) + rep["total_tokens"],
              "usd": round(float(rt.get("usd") or 0) + (rep["cost_usd"] or usd), 4)}
        self.state.set(totals=totals, report_totals=rt)
        if task is not None:
            task["cost_usd"] = round(float(task.get("cost_usd") or 0) + usd, 4)
            task["sessions"] = int(task.get("sessions") or 0) + 1

    def cost_line(self) -> str:
        return cost_summary(self.state.get("totals") or {})

    # -- PLAN --------------------------------------------------------------
    def plan(self, plan: dict | None, tasks: list) -> int | None:
        p = self.cfg["plan"]
        round_no = int((plan or {}).get("rounds") or 0) + 1
        self.set_context(f"Planning round {round_no}", "plan")
        out = self.repo.logs / "plan" / f"round-{round_no:02d}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        repair = self.state.get("plan_errors")
        if not repair and out.exists():
            # the controller died between a planner run and the merge: a valid output is used as it is
            data = C.read_json(out, None)
            if data is not None and not validate_batch(data, plan, tasks, int(p["batchSize"]),
                                                   tests_active(self.repo, self.cfg)):
                return self.accept_plan(data, round_no, "recovered output")
            out.rename(out.with_name(f"{out.stem}-stale-{C.stamp()}.json"))
        prompt = build_plan_prompt(self.repo, self.cfg, round_no, out, plan, tasks, repair)
        run = self.claude(prompt, p["model"], p["effort"], f"plan-r{round_no:02d}", int(p["inactivityMinutes"]) * 60,
                          int(p["hardTimeoutMinutes"]) * 60)
        if run is None or run.stopped:
            return None
        self.add_cost("plan", run)
        data = C.read_json(out, None)
        errs = validate_batch(data, plan, tasks, int(p["batchSize"]), tests_active(self.repo, self.cfg)) \
            if data is not None else \
            [f"{self.repo.rel(out)} was not written or is not valid JSON"]
        if errs:
            attempts = int(self.state.get("plan_attempts") or 0) + 1
            self.state.set(plan_attempts=attempts, plan_errors=errs)
            if attempts >= int(p["maxAttempts"]):
                return self.stuck(f"planning round {round_no} failed validation {attempts} time(s): "
                                  f"{C.short('; '.join(errs), 400)} (log {self.repo.rel(run.log)})")
            self.event("PLAN_RETRY", f"round {round_no} output rejected ({len(errs)} problem(s)) -- planning again "
                                     f"({attempts}/{p['maxAttempts']})", errors=errs[:20])
            self.notify("TASK_RECOVERING", f"validate-plan rejected the round {round_no} output ({len(errs)} problem(s)):\n"
                        + "\n".join(f"- {C.short(x, 200)}" for x in errs[:8])
                        + f"\nPlanning session {attempts + 1}/{p['maxAttempts']} gets these errors and fixes them. "
                          "Campaign-simple has NOT stopped.", run,
                        title="🛠️ Campaign-simple - Planning Retry",
                        description="The planner's output failed validate-plan; the next planning session gets the "
                                    "errors and fixes the file. It has NOT stopped.")
            return None
        return self.accept_plan(data, round_no, f"log {self.repo.rel(run.log)}", run)

    def accept_plan(self, data: dict, round_no: int, how: str, run=None) -> None:
        added = merge_batch(self.repo, data, round_no)
        self.state.set(plan_attempts=0, plan_errors=None)
        secs = data["sections"]
        pending = sum(1 for s in secs if s.get("status") == "pending")
        span = f"{added[0]['id']}..{added[-1]['id']}" if added else "none"
        message = f"round {round_no}: {len(added)} task(s) {span} · {pending} GDD section(s) still pending ({how})"
        self.event("PLANNED", message)
        tiers = {k: sum(1 for t in added if t.get("tier") == k) for k in TIERS}
        tested = sum(1 for t in added if t.get("tests"))
        lines = [f"Round {round_no}: {len(added)} task(s) {span} · tiers "
                 + ", ".join(f"{k} {v}" for k, v in tiers.items() if v)
                 + (f" · {tested} with test specs" if added else ""),
                 f"GDD sections: {sum(1 for s in secs if s.get('status') == 'planned')} planned, {pending} pending, "
                 f"{sum(1 for s in secs if s.get('status') == 'na')} N/A · {len(data.get('notes') or [])} shared note(s)"]
        lines += [f"{t['id']} [{t.get('tier')}] {C.short(t.get('title'), 70)}" for t in added[:12]]
        if len(added) > 12:
            lines.append(f"+{len(added) - 12} more")
        self.notify("CAMPAIGN_PHASE_PLANNED", "\n".join(lines), run)
        return None

    # -- EXECUTE -----------------------------------------------------------
    def execute(self, task_id: str) -> int | None:
        e = self.cfg["execute"]
        tasks = load_tasks(self.repo)
        task = next(t for t in tasks if t.get("id") == task_id)
        label = f"{task_id} {task.get('title', '')}".strip()
        self.set_context(label, "task")
        attempt = int(task.get("attempts") or 0) + 1
        model = e["smallModel"] if task.get("tier") in SMALL_TIERS and attempt == 1 else e["largeModel"]
        leftovers = bool(self.repo.dirty())
        tests_on = getattr(self, "tests_on", tests_active(self.repo, self.cfg))
        if tests_on:
            for rel in ensure_scaffold(self.repo, self.cfg):
                self.say(f"  test scaffold: wrote {rel}")
        scaffold_new = tests_on and not self.repo.tracked(scaffold_paths(self.repo)["edit"])
        task["status"] = "running"
        task.setdefault("started_at", C.iso())
        save_tasks(self.repo, tasks)
        plan = load_plan(self.repo)
        prompt = build_exec_prompt(self.repo, task, tasks, plan, attempt, leftovers, tests_on, scaffold_new)
        head_before = self.repo.head()
        self.say(f"  {task_id} attempt {attempt}/{e['maxAttempts']} · tier {task.get('tier')} · {model}")
        run = self.claude(prompt, model, e["effort"], f"task-{task_id}-a{attempt}", int(e["inactivityMinutes"]) * 60,
                          int(e["hardTimeoutMinutes"]) * 60)
        if run is None or run.stopped:
            return None  # the task stays running: the next controller resumes it on the same attempt
        tasks = load_tasks(self.repo)
        task = next(t for t in tasks if t.get("id") == task_id)
        self.add_cost("execute", run, task)
        save_tasks(self.repo, tasks)
        result = parse_exec_result(run)
        status = str(result.get("status") or "")

        if status == "editor_required":
            n = int(self.state.get("editor_recoveries") or 0) + 1
            self.state.set(editor_recoveries=n)
            if n > 3:
                return self.stuck(f"{task_id}: no Unity Editor answered for this checkout after 3 recoveries -- open "
                                  "the project in Unity (with the Unity MCP plugin), then /campaign-simple")
            self.editor_recovery(n)
            return None  # not counted as an attempt
        if status == "blocked" and str(result.get("reason") or "").lower().startswith("baseline"):
            return self.stuck(f"{task_id}: the project fails without this task's changes (baseline: compile errors or "
                              f"failing tests in code it did not touch) -- "
                              f"{C.short(result.get('notes') or result.get('reason'), 400)} -- fix the project, then "
                              "/campaign-simple" + (f" (a boot smoke that fails at baseline: fix the boot exception, or "
                                                    f"delete {scaffold_paths(self.repo)['smoke']} and `config set "
                                                    "tests.smoke=false`)" if tests_on else ""))

        problems, tests_summary, late = [], "", []  # problems: (gate event, text); late: observe-only mtime check
        if status != "done":
            if not result:
                problems.append(("SILENT_FAIL", f"the session ended without a CAMPAIGN_SIMPLE_RESULT line "
                                                f"({C.failure_kind(run) if run.failed else 'no result line'}: "
                                                f"{C.short(run.result_text or ' '.join(run.texts), 300)})"))
            else:
                problems.append(("TASK_BLOCKED", f"the agent reported {status or 'no status'}: "
                                                 f"{C.short(result.get('reason'), 400)}"))
        else:
            head_now = self.repo.head()
            if head_before and head_now and head_now != head_before:
                self.repo.git("reset", "--soft", head_before)  # it committed anyway: the controller commits
            entries = staged_status(self.repo)
            changed = [p for _, p in entries]
            if not changed and not result.get("nochange"):
                problems.append(("NO_CHANGE", "nothing changed in the working tree (report nochange: true only when "
                                              "the task was already fully implemented)"))
            if any(f.lower().endswith(CODE_EXT) for f in changed):
                ev, detail = compile_evidence(run.log)
                if ev != "ok":
                    problems.append(("COMPILE_BLOCKED", f"compile gate: {detail} -- run the compile check "
                                                        "(Assets/Refresh, wait, unity_get_compilation_errors severity "
                                                        "error) after the last C# edit and fix every error"))
                else:
                    late = code_touched_after_compile(self.repo.root, run.log, changed)
                    if late:  # observe-only: measures what the log-based gate cannot see, rejects nothing
                        self.event("COMPILE_MTIME_WARN", f"{task_id}: {len(late)} code file(s) changed on disk after "
                                   "the accepted compile check: " + ", ".join(f"{p} (+{s}s)" for p, s in late[:6]),
                                   files=[p for p, _ in late[:20]])
            if tests_on and changed:
                if any(f.startswith("Assets/") for f in changed):
                    ev, detail, tests_summary = test_evidence(run.log, bool(self.cfg["tests"]["smoke"]))
                    if ev != "ok":
                        problems.append(("TESTS_BLOCKED", f"test gate: {detail}" + (
                            " -- fix the code (not the test) and run the whole suite again" if ev == "failed" else "")))
                problems += [("TESTS_BLOCKED", f"test files: {x}") for x in test_file_problems(self.repo, task, entries)]
            if changed:
                ok, findings = preflight(self.repo)
                if not ok:
                    problems.append(("PREFLIGHT_BLOCKED", "preflight found definite critical rule violations:\n"
                                     + findings))

        if not problems:
            sha, push, err = self.commit_task(task)
            if err:
                problems.append(("COMMIT_FAILED", f"git commit failed: {err}"))
            else:
                earlier = task.get("last_error")
                task.update(status="done", attempts=attempt, last_error=None, finished_at=C.iso(), commit=sha,
                            summary=C.short(result.get("summary") or "", 600),
                            files=[str(f) for f in (result.get("files") or [])][:12],
                            notes=C.short(result.get("notes") or "", 2000) or None, tests_result=tests_summary or None)
                save_tasks(self.repo, tasks)
                self.state.set(editor_recoveries=0)
                c = counts(tasks)
                self.event("TASK_DONE", f"{task_id} {task.get('title')} · {sha or 'no change'} · "
                                        f"${task.get('cost_usd', 0):.2f} · {c['done']}/{len(tasks)} done")
                nk, nt, nr = decide(tasks, load_plan(self.repo))
                branch = self.repo.git_out("rev-parse", "--abbrev-ref", "HEAD") or "HEAD"
                what = f"Committed `{sha}` to `{branch}`, {push}" if sha else "Nothing to commit (already built)"
                nxt = f"{nt['id']} {C.short(nt.get('title'), 60)}" if nt else nr
                lines = [f"{what} - next: {nk.lower()} {nxt}."]
                gate_bits = ["compile ok" if any(f.lower().endswith(CODE_EXT) for f in changed) else "compile n/a"]
                gate_bits.append(f"tests {tests_summary}" if tests_summary else
                                 ("tests n/a" if tests_on else "tests off"))
                gate_bits.append("preflight ok")
                lines.append("Gates: " + " · ".join(gate_bits))
                if late:
                    lines.append("Watch (observe-only, not a gate): changed on disk after the last compile check -- "
                                 + ", ".join(f"{C.short(p.rsplit('/', 1)[-1], 60)} +{s}s" for p, s in late[:4])
                                 + (f" +{len(late) - 4} more" if len(late) > 4 else ""))
                if result.get("summary"):
                    lines.append(C.short(result.get("summary"), 300))
                if result.get("notes"):
                    lines.append("Notes: " + C.short(result.get("notes"), 200))
                if attempt > 1:
                    lines.append(f"Finished by retry attempt {attempt}/{e['maxAttempts']} on {model}"
                                 + (f" (after: {C.short(earlier, 160)})" if earlier else "") + ".")
                lines.append(f"Task cost ${task.get('cost_usd', 0):.2f} over {task.get('sessions', 1)} session(s).")
                self.notify("TASK_COMPLETED", "\n".join(lines), run, label=label)
                return None

        brief = "\n".join(f"- {t}" for _, t in problems)
        gates = ", ".join(dict.fromkeys(g for g, _ in problems))
        task.update(attempts=attempt, last_error=brief)
        if attempt >= int(e["maxAttempts"]):
            ref = self.park(task_id, brief)
            task.update(status="parked", parked_ref=ref, parked_at=C.iso())
            save_tasks(self.repo, tasks)
            self.event("PARKED", f"{task_id} parked after {attempt} attempt(s): {C.short(brief, 300)}"
                                 f"{' · work saved in ' + ref if ref else ''}")
            blocked = [t["id"] for t in tasks if task_id in (t.get("depends_on") or []) and t.get("status") == "pending"]
            self.notify("TASK_PARKED", f"{gates}:\n{brief}\nBudget spent after {attempt} attempt(s): task parked"
                        + (f" (work saved under {ref})" if ref else " (nothing to save)")
                        + (f"; waiting on it: {', '.join(blocked[:8])}" if blocked else "")
                        + ". Campaign-simple goes on with the tasks that do not depend on it.", run, label=label)
        else:
            save_tasks(self.repo, tasks)  # stays running: the next turn retries it on the large model
            self.event("RETRY", f"{task_id} attempt {attempt} rejected: {C.short(brief, 300)}")
            self.notify("TASK_RECOVERING", f"{gates}:\n{brief}\nAttempt {attempt + 1}/{e['maxAttempts']} starts next "
                                           f"on {e['largeModel']} with this brief. Campaign-simple has NOT stopped.",
                        run, label=label)
        return None

    # -- git ---------------------------------------------------------------
    def commit_task(self, task: dict) -> tuple:
        """(sha or '' when nothing to commit, push outcome, error or '')."""
        self.repo.git("add", "-A")
        if not self.repo.git_out("diff", "--cached", "--name-only"):
            return "", "nothing to push", ""
        r = self.repo.git("commit", "-m", commit_message(task))
        if r.returncode != 0:
            return "", "", C.short(r.stdout + r.stderr, 600)
        sha = self.repo.git_out("rev-parse", "--short", "HEAD") or ""
        if not self.cfg.get("push", True):
            return sha, "not pushed (push=false)", ""
        if not self.repo.git_out("remote", "get-url", "origin"):
            return sha, "not pushed (no remote)", ""
        push = self.repo.git("push", "origin", "HEAD", timeout=300)
        if push.returncode != 0:
            self.say(f"  git push failed (the next task pushes it): {C.short(push.stderr, 300)}")
            return sha, "PUSH FAILED (the next task pushes it)", ""
        return sha, "pushed", ""

    def park(self, task_id: str, reason: str) -> str:
        """Save the tree (tracked + untracked, not ignored) on refs/campaign-simple/parked/<id>, reset to HEAD."""
        if not self.repo.dirty():
            return ""
        ref = f"refs/campaign-simple/parked/{task_id}"
        idx = self.repo.state_dir / "park.index"
        env = dict(os.environ, GIT_INDEX_FILE=str(idx))
        root = str(self.repo.root)

        def git(*args):
            return subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True, timeout=300)

        try:
            git("read-tree", "HEAD")
            git("add", "-A")
            tree = git("write-tree").stdout.strip()
            commit = git("commit-tree", tree, "-p", "HEAD", "-m",
                         f"campaign-simple parked {task_id}\n\n{reason[:2000]}").stdout.strip()
            if not commit:
                raise RuntimeError("git commit-tree gave no commit")
            git("update-ref", ref, commit)
        except Exception as exc:  # never throw the work away when it could not be saved
            self.say(f"  could not save the parked work ({exc}) -- leaving the tree as it is")
            return ""
        finally:
            try:
                idx.unlink()
            except OSError:
                pass
        self.repo.git("reset", "--hard", "HEAD")
        self.repo.git("clean", "-fd")
        return ref

    # -- Unity -------------------------------------------------------------
    def editor_recovery(self, n: int) -> None:
        running = editor_running(self.repo)
        if n == 1 and running:
            self.event("EDITOR_WAIT", "the Unity Editor of this project runs but did not answer -- giving it 5 min",
                       "EDITOR_RECOVERY")
        else:
            # Not running -> open it without a kill (`--open-only`, which also passes -ignoreCompilerErrors so
            # the Safe Mode dialog cannot hold it); running but silent (or unknown on Windows) -> kill + reopen.
            open_only = running is False
            self.event("EDITOR_RESTART", f"{'starting' if open_only else 'restarting'} this project's Unity Editor "
                                         f"({n}/3), then 5 min to boot", "EDITOR_RECOVERY")
            cmd = restart_unity_cmd(self.repo, open_only)
            if cmd is None:
                self.say(f"  restart-unity: {self.repo.rel(restart_unity_script(self.repo))} is missing -- "
                         "open the project in Unity yourself")
            else:
                try:
                    r = subprocess.run(cmd, cwd=str(self.repo.root), capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", timeout=300)
                    last = next((l.strip() for l in reversed((r.stdout or "").splitlines()) if l.strip()), "")
                    self.say(f"  restart-unity: {last or f'exit {r.returncode}'}")
                except (OSError, subprocess.SubprocessError) as exc:
                    self.say(f"  restart-unity: {exc}")
        self.sleep(300)


# --------------------------------------------------------------------------- commands
def cost_summary(totals: dict) -> str:
    parts = []
    for bucket in ("plan", "execute"):
        b = totals.get(bucket)
        if b:
            tok = (int(b.get("input_tokens") or 0) + int(b.get("output_tokens") or 0)
                   + int(b.get("cache_read_input_tokens") or 0) + int(b.get("cache_creation_input_tokens") or 0))
            parts.append(f"{bucket} ${b['usd']:.2f} / {b['sessions']} session(s) / {tok / 1e6:.1f}M tokens")
    return " · ".join(parts) or "no session yet"


def launch_detached(repo: Repo) -> tuple:
    """Start `campaign-simple.py run` outside the caller's process tree (same strategy as campaign.py)."""
    args = [*C.python_cmd(), str(SCRIPT_PATH), "--repo", str(repo.root), "run", "--launched"]
    repo.logs.mkdir(parents=True, exist_ok=True)
    if IS_WINDOWS:
        new_console, breakaway = 0x00000010, 0x01000000
        for flags in (new_console | breakaway, new_console):
            try:
                p = subprocess.Popen(args, cwd=str(repo.root), creationflags=flags, close_fds=True)
                return p.pid, "its own console window"
            except OSError:
                continue
    elif IS_MAC and shutil.which("osascript") and os.environ.get("CAMPAIGN_NO_TERMINAL") != "1":
        cmd = "cd " + shlex.quote(str(repo.root)) + " && " + " ".join(shlex.quote(a) for a in args)
        script = 'on run argv\n tell application "Terminal" to do script (item 1 of argv)\nend run\n'
        try:
            r = subprocess.run(["osascript", "-", cmd], input=script, text=True, capture_output=True, timeout=60)
            if r.returncode == 0:
                return None, "a new Terminal window"
        except (OSError, subprocess.SubprocessError):
            pass
    out_path = repo.logs / f"controller-out-{C.stamp()}.log"
    with open(out_path, "ab") as out:
        p = subprocess.Popen(args, cwd=str(repo.root), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                             start_new_session=True, close_fds=True)
    return p.pid, f"the background (output: {repo.rel(out_path)})"


def doctor_checks(repo: Repo, cfg: dict, quick: bool = False) -> list:
    out = []

    def add(level, msg):
        out.append((level, msg))

    if sys.version_info < (3, 9):
        add("FAIL", f"Python {sys.version.split()[0]} is too old (3.9+ needed)")
    if not repo.git_out("rev-parse", "--git-dir"):
        add("FAIL", f"{repo.root} is not a git repository")
    elif not repo.head():
        add("FAIL", "the repository has no commit yet -- commit the project once (every task becomes one commit on top)")
    for name in ("plan.md", "execute.md"):
        if not (repo.skill_dir / "prompts" / name).exists():
            add("FAIL", f"{repo.rel(repo.skill_dir / 'prompts' / name)} is missing (reinstall the campaign-simple skill)")
    claude = C.resolve_cmd("CAMPAIGN_SIMPLE_CLAUDE_CMD", [C.claude_executable()])
    if not shutil.which(claude[0]) and not Path(claude[0]).exists():
        add("FAIL", "the claude CLI is not on PATH")
    g = C.gdd_path(repo, cfg)
    add("OK" if g.exists() else "FAIL", f"GDD: {repo.rel(g)}" if g.exists() else
        f"no GDD at {repo.rel(g)} -- set it: campaign-simple.py config set gdd=<folder or file>")
    if cfg.get("leanContext", True) and not mcp_has_unity(repo):
        add("FAIL", "leanContext loads only .mcp.json servers, and .mcp.json has no `unity` server -- add it there, "
                    "or `campaign-simple.py config set leanContext=false`")
    other = C.Lease(C.Repo(repo.root)).read()
    if C.Lease.alive(other):
        add("FAIL", f"a /campaign controller runs on this clone (pid {other.get('pid')}) -- stop it first")
    if not (repo.scripts / "backlog-preflight.py").exists():
        add("WARN", "backlog-preflight.py is missing -- the preflight gate is skipped")
    if not C.get_path(cfg, "tests.enabled"):
        add("WARN", "tests.enabled=false -- no test gate: only the compile check and the preflight judge a task")
    elif not repo.has_test_framework():
        add("WARN", f"{TEST_FRAMEWORK} is not in Packages/manifest.json -- the test gate is OFF until it is added")
    elif not (repo.skill_dir / "tests" / SMOKE_TEMPLATE).exists() and C.get_path(cfg, "tests.smoke"):
        add("WARN", f"{repo.rel(repo.skill_dir / 'tests' / SMOKE_TEMPLATE)} is missing -- no boot smoke is added "
                    "(reinstall the campaign-simple skill)")
    else:
        sp = scaffold_paths(repo)
        have = [k for k in ("edit", "play", "smoke") if (repo.root / sp[k]).exists()]
        add("OK", f"test gate: EditMode + PlayMode suite{' + boot smoke' if C.get_path(cfg, 'tests.smoke') else ''} "
                  f"· {repo.tests_rel()} " + ("ready" if len(have) == 3 else
                                              "(the scaffold is written before the next task)")
                  + f" · references {', '.join(game_assemblies(repo)) or 'no asmdef of the source root!'}")
    if not quick:
        try:
            v = subprocess.run([*claude, "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
            add("OK", f"claude CLI: {v}")
        except (OSError, subprocess.SubprocessError) as e:
            add("FAIL", f"claude --version failed: {e}")
        running = editor_running(repo)
        if running is False:
            add("WARN", "no Unity Editor has this project open -- the first task (re)starts it (restart-unity)")
        elif running:
            add("OK", "Unity Editor: running for this checkout")
        inprog = repo.backlog / "in-progress"
        if inprog.is_dir() and any(inprog.glob("*.md")):
            add("WARN", "the backlog has a task in progress -- do not run the backlog loop at the same time "
                        "(both commit with `git add -A`)")
        configured, why = C.discord_status(repo)
        add("OK" if configured else "WARN", "Discord notices: " + why)
        dirty = repo.dirty()
        add("WARN" if dirty else "OK", f"working tree: {len(dirty)} uncommitted path(s) -- commit or stash them "
                                        "before start" if dirty else "working tree clean")
        add("OK", f"state: {repo.state_dir} · logs: {repo.rel(repo.logs)}")
    return out


def config_or_exit(repo: Repo) -> tuple:
    cfg, over, problems = repo.load_config()
    for p in problems:
        print(f"config: {p}", file=sys.stderr)
    hard = [p for p in problems if "unknown key" not in p and "using the defaults" not in p]
    return cfg, (EXIT_CONFIG if hard else None)


def cmd_start(repo: Repo, ns) -> int:
    cfg, bad = config_or_exit(repo)
    if bad:
        return bad
    lease = C.Lease(repo).read()
    if C.Lease.alive(lease):
        print(f"campaign-simple: already running (pid {lease.get('pid')}, since {lease.get('started_at')}, step "
              f"{lease.get('step', '?')} {lease.get('task') or ''}). Log: {lease.get('log')}")
        return 0
    fatal = [m for lvl, m in doctor_checks(repo, cfg, quick=True) if lvl == "FAIL"]
    if fatal:
        for m in fatal:
            print(f"campaign-simple: {m}", file=sys.stderr)
        return EXIT_CONFIG
    tasks, plan = load_tasks(repo), load_plan(repo)
    in_flight = any(t.get("status") == "running" for t in tasks)
    dirty = repo.dirty()
    if dirty and not in_flight:
        print(f"campaign-simple: the working tree has {len(dirty)} uncommitted path(s) -- commit or stash them first "
              "(every task is committed with `git add -A`):", file=sys.stderr)
        for line in dirty[:15]:
            print(f"  {line}", file=sys.stderr)
        return EXIT_CONFIG
    retried = []
    for t in tasks:  # a fresh run is a fresh budget: parked tasks go back in the queue
        if t.get("status") == "parked":
            t.update(status="pending", attempts=0)
            retried.append(t["id"])
    kind, task, reason = decide(tasks, plan)
    if kind == "DONE" and not ns.force:
        print(f"campaign-simple: nothing to do -- {reason}.")
        return 0
    if retried:
        save_tasks(repo, tasks)
    try:
        (repo.state_dir / "stop.json").unlink()
    except OSError:
        pass
    pid, how = launch_detached(repo)
    deadline = time.monotonic() + (60 if IS_MAC else 30)
    lease = None
    while time.monotonic() < deadline:
        lease = C.Lease(repo).read()
        if C.Lease.alive(lease):
            break
        if pid and not C.pid_alive(pid):
            break
        time.sleep(0.5)
    if not C.Lease.alive(lease):
        print(f"campaign-simple: the controller did not start ({how}). See {repo.rel(repo.logs)}/.", file=sys.stderr)
        return EXIT_ERROR
    print(f"campaign-simple: started in {how} -- pid {lease.get('pid')}, log {lease.get('log')}")
    if retried:
        print(f"retrying parked task(s): {', '.join(retried)}")
    print(f"next step: {kind} -- {reason}")
    return 0


def cmd_run(repo: Repo, ns) -> int:
    cfg, bad = config_or_exit(repo)
    if bad:
        return bad
    code = Controller(repo, cfg, ns).run()
    if getattr(ns, "launched", False) and IS_WINDOWS and code != EXIT_STOPPED:
        print("\nCampaign-simple controller ended (exit %d). This window closes in 10 minutes." % code)
        try:
            import msvcrt
            end = time.monotonic() + 600
            while time.monotonic() < end and not msvcrt.kbhit():
                time.sleep(0.5)
        except Exception:
            pass
    return code


def status_payload(repo: Repo) -> dict:
    cfg, _, problems = repo.load_config()
    state = C.State(repo)
    lease = C.Lease(repo).read()
    running = C.Lease.alive(lease)
    tasks, plan = load_tasks(repo), load_plan(repo)
    kind, task, reason = decide(tasks, plan)
    secs = (plan or {}).get("sections") or []
    sec_counts = {s: sum(1 for x in secs if x.get("status") == s) for s in SECTION_STATUS}
    done = [t for t in tasks if t.get("status") == "done"]
    return {
        "running": running, "lease": lease if running else None,
        "status": "running" if running else (state.get("status") or "never run"),
        "next": {"kind": kind, "task": (task or {}).get("id"), "reason": reason},
        "gdd": repo.rel(C.gdd_path(repo, cfg)),
        "rounds": (plan or {}).get("rounds", 0), "sections": sec_counts, "tasks": counts(tasks), "total": len(tasks),
        "parked": [{"id": t["id"], "title": t.get("title"), "why": C.short(t.get("last_error"), 300),
                    "ref": t.get("parked_ref")} for t in tasks if t.get("status") == "parked"],
        # Follow-ups the lean sessions could not do themselves (`need localize|art|model: ...` in their notes).
        "needs": [{"id": t["id"], "need": n} for t in tasks if t.get("status") == "done"
                  for n in NEED_RE.findall(str(t.get("notes") or ""))],
        "totals": state.get("totals") or {},
        "avg_task_usd": round(sum(float(t.get("cost_usd") or 0) for t in done) / len(done), 3) if done else None,
        "stuck_reason": state.get("stuck_reason"), "last_error": state.get("last_error"),
        "tests": {"active": tests_active(repo, cfg), "smoke": cfg["tests"]["smoke"], "dir": repo.tests_rel(),
                  "framework": repo.has_test_framework(),
                  "last": next((f"{t['id']}: {t['tests_result']}" for t in reversed(done) if t.get("tests_result")), None)},
        "config": {"plan": cfg["plan"], "execute": cfg["execute"], "leanContext": cfg["leanContext"],
                   "problems": problems},
        "history": (state.get("history") or [])[-10:],
        "logs": repo.rel(repo.logs),
    }


def cmd_status(repo: Repo, ns) -> int:
    s = status_payload(repo)
    if ns.json:
        print(json.dumps(s, indent=2, ensure_ascii=False, default=str))
        return 0
    lines = [f"Campaign-simple -- {repo.root.name}"]
    if s["running"]:
        lz = s["lease"]
        lines.append(f"  controller : running · pid {lz.get('pid')} · since {lz.get('started_at')} · log {lz.get('log')}")
        lines.append(f"  doing now  : {lz.get('step', '?')} -- {C.short(lz.get('reason', ''), 160)}")
    else:
        lines.append(f"  controller : not running (last status: {s['status']})")
        lines.append(f"  next step  : {s['next']['kind']} -- {s['next']['reason']}")
    sc = s["sections"]
    lines.append(f"  GDD        : {s['gdd']} · {s['rounds']} planning round(s) · sections planned {sc['planned']}, "
                 f"pending {sc['pending']}, n/a {sc['na']}")
    t = s["tasks"]
    lines.append(f"  tasks      : {t['done']}/{s['total']} done · pending {t['pending']} · running {t['running']} · "
                 f"parked {t['parked']}")
    for p in s["parked"]:
        lines.append(f"    parked {p['id']} {p['title']} -- {p['why']}" + (f" (work: {p['ref']})" if p["ref"] else ""))
    if s.get("needs"):
        lines.append(f"  follow-ups : {len(s['needs'])} `need ...` note(s) from done tasks (add them by hand):")
        for n in s["needs"][:30]:
            lines.append(f"    {n['id']} {C.short(n['need'], 160)}")
    lines.append(f"  cost       : {cost_summary(s['totals'])}"
                 + (f" · avg ${s['avg_task_usd']:.2f} per done task" if s["avg_task_usd"] is not None else ""))
    c = s["config"]
    ts = s["tests"]
    lines.append("  gates      : compile · " + (f"tests on ({ts['dir']}, EditMode + PlayMode"
                                                f"{' + boot smoke' if ts['smoke'] else ''})" if ts["active"] else
                                                "tests OFF" + ("" if ts["framework"] else f" ({TEST_FRAMEWORK} missing)"))
                 + " · preflight" + (f" · last suite {ts['last']}" if ts["last"] else ""))
    lines.append(f"  models     : plan {c['plan']['model']}/{c['plan']['effort']} · execute XS/S "
                 f"{c['execute']['smallModel']}, M/L {c['execute']['largeModel']} / {c['execute']['effort']} · "
                 f"{'lean' if c['leanContext'] else 'full'} context")
    if s["stuck_reason"] and not s["running"]:
        lines.append(f"  stuck      : {s['stuck_reason']}")
    for p in c["problems"]:
        lines.append(f"  config     : {p}")
    if s["history"]:
        lines.append("  recent     :")
        for h in s["history"][-8:]:
            lines.append(f"    {h['at']}  {h['kind']:<12} {C.short(h['message'], 150)}")
    print("\n".join(lines))
    return 0


def cmd_stop(repo: Repo, ns) -> int:
    lease = C.Lease(repo).read()
    if not C.Lease.alive(lease):
        print("campaign-simple: no controller is running.")
        return 0
    C.write_json(repo.state_dir / "stop.json", {"mode": "now" if ns.now else "graceful", "at": C.iso(), "by": os.getpid()})
    if not ns.now:
        print("campaign-simple: stop requested -- the controller stops after the current session.")
        return 0
    pid = lease["pid"]
    if IS_WINDOWS:
        C.kill_tree(pid)
    else:
        try:
            os.kill(int(pid), signal.SIGTERM)
        except OSError:
            pass
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and C.pid_alive(pid):
            time.sleep(0.5)
        if lease.get("child"):
            C.kill_tree(lease["child"])
        if C.pid_alive(pid):
            C.kill_tree(pid)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and C.pid_alive(pid):
        time.sleep(0.5)
    if not C.pid_alive(pid):
        for p in (repo.state_dir / "lease.json", repo.state_dir / "lease.lock"):
            try:
                p.unlink()
            except OSError:
                pass
    st = C.State(repo)
    st.set(status="stopped", pid=None)
    st.event("STOPPED", "stopped at once (campaign-simple.py stop --now)")
    print("campaign-simple: stopped (the task in flight resumes from the working tree on the next start).")
    return 0


def cmd_retry(repo: Repo, ns) -> int:
    if C.Lease.alive(C.Lease(repo).read()):
        print("campaign-simple: the controller is running -- stop it first.", file=sys.stderr)
        return EXIT_ERROR
    tasks = load_tasks(repo)
    want = set(ns.ids or [])
    changed = []
    for t in tasks:
        if t.get("status") == "parked" and (ns.all or t.get("id") in want):
            t.update(status="pending", attempts=0)
            changed.append(t["id"])
    save_tasks(repo, tasks)
    print(f"campaign-simple: back in the queue: {', '.join(changed) or 'nothing (no matching parked task)'}")
    return 0


def cmd_config(repo: Repo, ns) -> int:
    action = ns.action or "show"
    cfg, over, problems = repo.load_config()
    if action == "path":
        print(repo.config_path)
        return 0
    if action == "show":
        print(json.dumps(cfg, indent=2, ensure_ascii=False))
        print(f"# file: {repo.rel(repo.config_path)} ({'exists' if repo.config_path.exists() else 'not created -- defaults'})")
        for p in problems:
            print(f"# problem: {p}")
        return 0 if not problems else EXIT_CONFIG
    if action == "reset":
        if repo.config_path.exists():
            repo.config_path.unlink()
        print("config: back to the defaults")
        return 0
    if action not in ("set", "unset"):
        print(f"config: unknown action {action!r} (show | set k=v ... | unset k ... | reset | path)", file=sys.stderr)
        return EXIT_CONFIG
    if not ns.items:
        print(f"config {action}: nothing given", file=sys.stderr)
        return EXIT_CONFIG
    over = dict(over or {})
    for item in ns.items:
        try:
            if action == "set":
                if "=" not in item:
                    raise ValueError(f"{item!r}: use key=value")
                k, _, v = item.partition("=")
                key = canonical_key(k)
                value = coerce(key, v)
                cur = over
                parts = key.split(".")
                for part in parts[:-1]:
                    cur = cur.setdefault(part, {})
                cur[parts[-1]] = value
                print(f"config: {key} = {json.dumps(value)}")
            else:
                key = canonical_key(item)
                parts = key.split(".")
                cur = over
                for part in parts[:-1]:
                    cur = cur.get(part, {})
                cur.pop(parts[-1], None)
                print(f"config: {key} back to the default ({json.dumps(C.get_path(DEFAULTS, key))})")
        except (KeyError, ValueError) as e:
            print(f"config: {e}", file=sys.stderr)
            return EXIT_CONFIG
    over = C.prune_empty(over)
    if over:
        over.setdefault("$comment", "campaign-simple.py config -- keys not set here take the default "
                                    "(campaign-simple.py config show prints the effective values)")
        C.write_json(repo.config_path, over)
    elif repo.config_path.exists():
        repo.config_path.unlink()
    return 0


def cmd_validate_plan(repo: Repo, ns) -> int:
    cfg, _, _ = repo.load_config()
    path = Path(ns.file)
    path = path if path.is_absolute() else repo.root / path
    data = C.read_json(path, None)
    tasks, plan = load_tasks(repo), load_plan(repo)
    errs = validate_batch(data, plan, tasks, int(cfg["plan"]["batchSize"]), tests_active(repo, cfg)) \
        if data is not None else \
        [f"{repo.rel(path)} is missing or not valid JSON"]
    pending = sum(1 for s in (data or {}).get("sections") or [] if isinstance(s, dict) and s.get("status") == "pending")
    print(json.dumps({"ok": not errs, "errors": errs, "tasks": len((data or {}).get("tasks") or []),
                      "pending_sections": pending}, indent=1, ensure_ascii=False))
    return 0 if not errs else 1


def cmd_doctor(repo: Repo, ns) -> int:
    cfg, _, problems = repo.load_config()
    checks = doctor_checks(repo, cfg)
    for p in problems:
        checks.append(("WARN", f"config: {p}"))
    for level, msg in checks:
        print(f"[{level:4}] {msg}")
    return EXIT_CONFIG if any(level == "FAIL" for level, _ in checks) else 0


def main(argv=None) -> int:
    C.configure_output()
    ap = argparse.ArgumentParser(prog="campaign-simple.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", help="project root (default: the repo this script lives in)")
    ap.add_argument("--version", action="version", version=f"campaign-simple.py {VERSION}")
    sub = ap.add_subparsers(dest="command")
    p_start = sub.add_parser("start", help="launch the controller in its own window (default)")
    p_start.add_argument("--force", action="store_true", help="launch even when nothing seems left to do")
    p_run = sub.add_parser("run", help="the controller itself, in the foreground")
    p_run.add_argument("--launched", action="store_true", help=argparse.SUPPRESS)
    p_status = sub.add_parser("status", help="progress, cost, next step")
    p_status.add_argument("--json", action="store_true")
    p_stop = sub.add_parser("stop", help="stop the controller")
    p_stop.add_argument("--now", action="store_true", help="kill it now instead of after the current session")
    p_retry = sub.add_parser("retry", help="put parked tasks back in the queue")
    p_retry.add_argument("ids", nargs="*")
    p_retry.add_argument("--all", action="store_true")
    p_cfg = sub.add_parser("config", help="show / change .claude/project/campaign-simple.json")
    p_cfg.add_argument("action", nargs="?", default="show")
    p_cfg.add_argument("items", nargs="*")
    p_val = sub.add_parser("validate-plan", help="check a planner output file (JSON verdict)")
    p_val.add_argument("file")
    sub.add_parser("doctor", help="check the machine and the project")
    ns = ap.parse_args(argv)
    repo = Repo(Path(ns.repo)) if ns.repo else Repo.locate()
    command = ns.command or "start"
    if command == "start" and not hasattr(ns, "force"):
        ns.force = False
    handlers = {"start": cmd_start, "run": cmd_run, "status": cmd_status, "stop": cmd_stop, "retry": cmd_retry,
                "config": cmd_config, "validate-plan": cmd_validate_plan, "doctor": cmd_doctor}
    return handlers[command](repo, ns)


if __name__ == "__main__":
    sys.exit(main())
