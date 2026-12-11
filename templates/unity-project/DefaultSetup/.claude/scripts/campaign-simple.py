#!/usr/bin/env python3
"""campaign-simple -- the whole GDD on autopilot, lean: a prompt chain instead of TechSpecs, one task at a
time, gated by objective checks only: the Unity compile check, the test suite (EditMode + PlayMode boot
smoke, run in the live Editor) and the deterministic preflight.

The skill /campaign-simple (.claude/skills/campaign-simple/SKILL.md) is the entry point; this script is the
deterministic core. One controller process repeats until every GDD requirement is in a final state:

    EXTRACT  (no model, every start and before each PLAN) campaign_simple_ledger.py turns the GDD into the
             requirement ledger: one req per element of every entry JSON field / Markdown bullet, row,
             paragraph / CSV file, every field and file classified (unclassified -> stuck), "extracted
             everything" checked, Markdown copies of entries deduped, build order from contract.requires.
             A project that ran an earlier version is adopted: its code is checked against every req first.
    PLAN     one headless planner session (default opus, effort xhigh) gets the next slice of open reqs
             (verbatim, build order, weight budget) and turns it into <= plan.batchSize self-contained task
             prompts that `covers` every req (or resolves it: duplicate / na_gdd / external_dependency).
             `campaign-simple.py validate-plan` gates the batch (coverage, weight ceiling, [R…] tags + numbers
             in the criteria, Decisions labelled resolves / deviates).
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
             the task's own paths put back -- files dirty before the task stay) and the tasks that do not
             depend on it go on. A task commit holds only the paths its session changed (never `git add -A`):
             `+ Feat: T012 <title>` (`+ UI:` new-ui, `+ Mon:` new-package -- the EZG push-in-session format).
    MOCKUP   (new-ui tasks, mockup.enabled) before the build: one headless drafting session writes
             TechSpec/Mockups/<Feature>/<Screen>.ui-spec.json + .html (mockup-drafter rules, the EZG kit); the
             controller approves it without a model (ui-spec-validator --mode approve, ui-review.py approve) and
             the build gets it as ground truth (new-ui guide §0a), gated by: the spec was read, left unchanged,
             and the saved prefab is a Variant of screen_template referencing every kit template the spec places.
    CONFORM  (end of each round, then a final pass) deterministic checks first (params, events, save fields,
             analytics, tables, CSV, languages, device-clock resets), then read-only conformance sessions
             (conformance.model) judge the rest: verified with path:line, or partial -> planned again.
    DONE     every req verified / duplicate / na_gdd (DONE) or only owner items left (DONE_WITH_OWNER_ITEMS:
             awaiting_owner deviations, external_dependency values, owner_deferred priorities, follow-ups);
             <reportDir>/GDD-Coverage.md + requirements.json are committed once per round.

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
    campaign-simple.py validate-conform <file>  the conformance session's own gate
    campaign-simple.py extract [--dry-run] [--json]   build / refresh the GDD requirement ledger
    campaign-simple.py adopt            check the existing code against every open req (before planning)
    campaign-simple.py gdd add <path>   one more GDD input (new reqs pending, old ones keep their state)
    campaign-simple.py followups [close <n>... | --all]
    campaign-simple.py backup [push | restore [--name <dev>] [--force]]
    campaign-simple.py doctor           check the machine and the project before a long run

Config: .claude/project/campaign-simple.json (optional, project-owned; DEFAULTS below). State:
<git-common-dir>/campaign-simple/ (tasks.json, plan.json, state.json, ledger.json -- per developer, backed up
to origin branch campaign-simple/<dev> when push is on). Reports: <ledger.reportDir> (committed as
`* AI: campaign-simple ledger ...`). Logs: logs/campaign-simple/.

EXIT CODES (run / start)
------------------------
    0 done / started    1 error    2 bad config / environment    3 stuck    4 not logged in    6 stopped

Python 3.9+, standard library only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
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
try:
    import campaign_simple_ledger as L  # noqa: E402  -- the GDD requirement ledger
except ImportError:  # an install that brought this file without its sibling: main() says so
    L = None

VERSION = "1.3.1"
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
MOCKUP_RESULT_RE = re.compile(r"CAMPAIGN_SIMPLE_MOCKUP_RESULT:\s*(?P<body>\{.*)")
SCREEN_RE = re.compile(r"^[A-Z][A-Za-z0-9]*/[A-Z][A-Za-z0-9]*$")  # new-ui task `screen`: <Feature>/<Screen>
BRANCHES = ("FullScreen", "Popup")
MOCKUPS_DIR = "TechSpec/Mockups"
# EZG: every feature / package screen is a Prefab Variant of screen_template (new-ui guide §1-§2).
BASE_TEMPLATES = ("screen_template",)
# Chrome the base template owns: never instanced on its own, inherited (not serialized) in a Variant.
BASE_CHROME_TEMPLATES = ("screen_template", "popup_template", "top_container_popup", "top_container")
# Container flags -> the kit template the builder instantiates for them (new-ui guide §3d).
SCROLL_TEMPLATE, LOOP_TEMPLATE, SECTION_TEMPLATE = "ScrollViewTemplate", "ScrollViewLoopTemplate", "panel_template"
GUID_RE = re.compile(r"guid:\s*([0-9a-f]{32})")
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
                         "The /campaign-simple controller started: the GDD is extracted into a requirement ledger, a "
                         "planner turns open reqs into self-contained task prompts, one fresh session builds each task; "
                         "compile, the whole test suite, the preflight and per-req checks gate every commit, and "
                         "conformance sessions verify every req before DONE."),
    "CAMPAIGN_PHASE_PLANNED": ("🗺️ Campaign-simple - Round Planned",
                               "The planner turned the next slice of GDD requirements into a batch of task prompts "
                               "(validate-plan checked every req is covered or resolved); the controller builds them next."),
    "CAMPAIGN_PHASE_DONE": ("🏁 Campaign-simple - Round Done",
                            "Every task of the planning round is finished and checked; the coverage report is "
                            "committed and the planner takes the next open requirements."),
    "CAMPAIGN_WAITING": ("⏳ Campaign-simple Waiting",
                         "A usage limit was hit: campaign-simple sleeps until the reset, then reruns the same "
                         "session. It has NOT stopped."),
    "CAMPAIGN_STUCK": ("🟠 Campaign-simple Stuck",
                       "Campaign-simple cannot go on by itself and stopped. Fix the reason below, then run "
                       "/campaign-simple again (parked tasks get a fresh budget)."),
    "CAMPAIGN_DONE": ("✅ Campaign-simple Complete",
                      "Every GDD requirement is in a final state: verified in the code, or a checked duplicate / "
                      "not-at-launch (owner items, if any, are listed)."),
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
    "UNITY_RAM_RESTART": (None, "This project's Unity Editor held at least the RAM limit (BACKLOG_UNITY_RAM_LIMIT_GB, "
                                "default 10 GB), so campaign-simple restarted it before the next task. It has NOT stopped."),
    "UNITY_RAM_RESTART_FAILED": (None, "The Editor was over the RAM limit but restart-unity could not restart it "
                                       "(reason below). Campaign-simple goes on; a task that finds no Editor "
                                       "(re)starts it."),
    "UNITY_RAM_RESTART_SKIPPED": (None, "The Editor holds at least the RAM limit but was not restarted (reason below). "
                                        "Sent once per run; campaign-simple goes on."),
    "UNITY_RAM_GUARD_TIMEOUT": (None, "The Unity RAM guard did not finish in time and was stopped. Campaign-simple "
                                      "goes on with the task."),
}
# Controller events that become a Discord notice by themselves (the shared runtime raises them).
AUTO_NOTIFY = {"API_RETRY": "API_RETRY", "RUN_FAILED": "CLI_ERROR", "EDITOR_WAIT": "EDITOR_RECOVERY",
               "EDITOR_RESTART": "EDITOR_RECOVERY"}
# unity-ram-guard exit code -> notice (0 = nothing to do, 1 = could not measure: logged only).
RAM_GUARD_EVENTS = {3: "UNITY_RAM_RESTART", 4: "UNITY_RAM_RESTART", 2: "UNITY_RAM_RESTART_FAILED",
                    5: "UNITY_RAM_RESTART_SKIPPED", 124: "UNITY_RAM_GUARD_TIMEOUT"}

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
# could not do (no ezg / ezg-3d MCP, no image model). With the ledger they become follow-ups (FOLLOWUP_RE):
# the run ends DONE_WITH_OWNER_ITEMS until `campaign-simple.py followups close` closes them.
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
        "decisions": "owner-delegated",  # ask = a Decision that deviates from the GDD in a forbidden group stops
        "maxNotes": 40,               # shared notes (prompt and validator read the same ceilings)
        "maxCriteria": 12,
        "maxContext": 8,
        "maxReqWeightPerTask": 12,    # weighted reqs one task may cover (short reqs 0.5, others 1)
        "maxDataCharsPerTask": 6000,  # data text in a task prompt; the rest is named by path
    },
    "ledger": {
        "reportDir": "CampaignSimple",    # GDD-Coverage.md + requirements.json, committed once per round
        "include": ["core", "telemetry", "polish"],  # priorities in scope; the others are owner_deferred
        "exclude": [],                # extra globs (GDD- or repo-relative) that are not design input
        "extraSources": [],           # more GDD inputs (`campaign-simple.py gdd add <path>`)
        "precedence": [],             # files that win when two GDD places disagree (first wins)
        "dedupeSimilarity": 0.75,
        "maxPendingRounds": 2,        # rounds a req may sit in the planner's slice uncovered
        "approvedDeviations": [],     # Decision ids (D03) the owner accepts
        "rejectedDeviations": [],     # Decision ids the owner rejects: build what the GDD says
        "fieldClasses": [],           # `path=class[:kind]` overrides of the field classes
        "templateSystems": [],        # `requires` targets that are template systems, not GDD entries
    },
    "conformance": {
        "enabled": True,              # layer 3: is every built req really in the code?
        # EZG: opus is the floor of every agent role, judges included (backlog-system.md); "sonnet" here only to
        # trade accuracy for cost.
        "model": "opus",
        "effort": "medium",
        "batchReqs": 150,             # reqs one read-only session judges
        "maxCycles": 3,               # final passes that still find gaps before stuck
        "maxAttempts": 2,             # sessions per batch whose output is unusable before stuck
        "inactivityMinutes": 45,
        "hardTimeoutMinutes": 180,
    },
    "wiring": {
        "enforce": False,             # P12: false = report unwired symbols only; true = their reqs go partial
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
    "mockup": {
        "enabled": True,              # new-ui tasks: draft + auto-approve a spec-first mockup before the build
        "model": "opus",              # EZG: the mockup-drafter agent's model (opus is the floor)
        "effort": "high",
        "maxAttempts": 2,             # drafting sessions per screen; still failing -> the task builds without one
        "inactivityMinutes": 30,
        "hardTimeoutMinutes": 90,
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
    "plan.decisions": ("enum", ("owner-delegated", "ask")),
    "plan.maxNotes": ("int", (5, 120)),
    "plan.maxCriteria": ("int", (2, 40)),
    "plan.maxContext": ("int", (1, 30)),
    "plan.maxReqWeightPerTask": ("float", (1, 60)),
    "plan.maxDataCharsPerTask": ("int", (500, 100000)),
    "ledger.reportDir": ("str", None),
    "ledger.include": ("list", ("core", "telemetry", "polish")),
    "ledger.exclude": ("list", None),
    "ledger.extraSources": ("list", None),
    "ledger.precedence": ("list", None),
    "ledger.dedupeSimilarity": ("float", (0.3, 1.0)),
    "ledger.maxPendingRounds": ("int", (0, 20)),
    "ledger.approvedDeviations": ("list", None),
    "ledger.rejectedDeviations": ("list", None),
    "ledger.fieldClasses": ("list", None),
    "ledger.templateSystems": ("list", None),
    "conformance.enabled": ("bool", None),
    "conformance.model": ("model", None),
    "conformance.effort": ("enum", C.EFFORTS),
    "conformance.batchReqs": ("int", (10, 1000)),
    "conformance.maxCycles": ("int", (1, 20)),
    "conformance.maxAttempts": ("int", (1, 10)),
    "conformance.inactivityMinutes": ("int", (5, 1440)),
    "conformance.hardTimeoutMinutes": ("int", (10, 10080)),
    "wiring.enforce": ("bool", None),
    "execute.smallModel": ("model", None),
    "execute.largeModel": ("model", None),
    "execute.effort": ("enum", C.EFFORTS),
    "execute.maxAttempts": ("int", (1, 10)),
    "execute.inactivityMinutes": ("int", (5, 1440)),
    "execute.hardTimeoutMinutes": ("int", (10, 10080)),
    "mockup.enabled": ("bool", None),
    "mockup.model": ("model", None),
    "mockup.effort": ("enum", C.EFFORTS),
    "mockup.maxAttempts": ("int", (1, 5)),
    "mockup.inactivityMinutes": ("int", (5, 1440)),
    "mockup.hardTimeoutMinutes": ("int", (10, 1440)),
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
    if kind == "float":
        try:
            val = float(str(raw).strip())
        except ValueError:
            raise ValueError(f"{key}: expected a number, got {raw!r}")
        lo, hi = rule
        if not lo <= val <= hi:
            raise ValueError(f"{key}: {val} is outside {lo}..{hi}")
        return int(val) if val.is_integer() else val
    if kind == "list":
        if isinstance(raw, (list, tuple)):
            items = [str(x).strip() for x in raw]
        else:
            text = str(raw).strip()
            if text.startswith("["):
                try:
                    items = [str(x).strip() for x in json.loads(text)]
                except ValueError:
                    raise ValueError(f"{key}: {raw!r} is not a JSON list")
            else:
                items = [x.strip() for x in text.split(",")]
        items = [x for x in items if x]
        if rule:
            bad = [x for x in items if x not in rule]
            if bad:
                raise ValueError(f"{key}: {', '.join(bad)} not in {', '.join(rule)}")
        return items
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


# --------------------------------------------------------------------------- task ids (P14: never reused)
# A task commit is `+ Feat: T012 <title>` / `+ UI: T012 …` / `+ Mon: T012 …` (commit_message); the
# legacy `CampaignSimple: T012 …` form is read too, so ids never restart.
COMMIT_ID_RE = re.compile(r"^(?:CampaignSimple:|\+ (?:Feat|UI|Mon):) (T\d{3,4})\b")
COMMIT_GREP = r"^(CampaignSimple:|\+ (Feat|UI|Mon):) T[0-9]{3,4}( |$)"


def git_task_numbers(repo) -> int:
    """The highest task number any campaign-simple task commit of the repository carries (0 when none):
    a new run continues after it, so an id -- and its test files -- are never reused."""
    if repo is None:
        return 0
    out = repo.git_out("log", "--all", "--format=%s", "--extended-regexp", f"--grep={COMMIT_GREP}") or ""
    best = 0
    for line in out.splitlines():
        m = COMMIT_ID_RE.match(line.strip())
        if m:
            best = max(best, task_number(m.group(1)))
    return best


def first_task_number(tasks: list, repo=None) -> int:
    return max(next_task_number(tasks), git_task_numbers(repo) + 1)


# --------------------------------------------------------------------------- ledger store
def report_dir(repo: Repo, cfg: dict) -> Path:
    rd = Path(str(L.ledger_cfg(cfg).get("reportDir") or "CampaignSimple"))
    return rd if rd.is_absolute() else repo.root / rd


def ledger_path(repo: Repo) -> Path:
    return repo.state_dir / "ledger.json"


def load_ledger(repo: Repo) -> dict | None:
    data = C.read_json(ledger_path(repo), None)
    return data if isinstance(data, dict) and isinstance(data.get("reqs"), dict) else None


def save_ledger(repo: Repo, ledger: dict) -> None:
    ledger = {k: v for k, v in ledger.items() if k not in ("errors",)}
    C.write_json(ledger_path(repo), ledger)


def refresh_ledger(repo: Repo, cfg: dict, plan: dict | None = None, save: bool = True) -> tuple:
    """(ledger, errors, warnings, notes): a fresh extract of the GDD merged with the stored ledger (every
    state carried over), owner config applied (include, approved / rejected deviations). Errors (an
    unclassified field or file, a dropped element) leave the stored ledger untouched."""
    old = load_ledger(repo)
    fresh = L.extract(repo.root, C.gdd_path(repo, cfg), cfg, report_dir(repo, cfg))
    errors, warnings = fresh.pop("errors", []), fresh.get("warnings", [])
    if errors:
        return old, errors, warnings, (plan or {}).get("notes") or []
    merged = L.merge(old, fresh, cfg)
    notes, _ = L.apply_owner_decisions(merged, cfg, (plan or {}).get("notes") or [])
    merged["extracted_at"] = C.iso()
    if save:
        save_ledger(repo, merged)
    return merged, [], warnings, notes


def by_tag(ledger: dict | None) -> dict:
    return {q["tag"]: q for q in (ledger or {}).get("reqs", {}).values() if q.get("tag")}


def slice_path(repo: Repo) -> Path:
    return repo.state_dir / "slice.json"


def task_weight(tags: list, tagged: dict) -> float:
    return round(sum(float((tagged.get(t) or {}).get("weight") or 0) for t in tags), 2)


# --------------------------------------------------------------------------- scoped commit (P19)
META_PREFIXES = (".claude/", ".codex/", ".agents/")
META_FILES = ("CLAUDE.md", "CLAUDE_PROJECT.md", "AGENTS.md")
# EZG: the project's own art-style hub, which rule `art-style` tells a visual task to bootstrap / extend --
# it rides in that task's commit (everything else under .claude/ stays out).
TASK_OWNED_META = (".claude/docs/ArtStyle.md", ".claude/docs/ArtStyle/")
DELETED = "<deleted>"


def _sha256(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def is_meta(path: str) -> bool:
    p = path.replace("\\", "/")
    if p == TASK_OWNED_META[0] or p.startswith(TASK_OWNED_META[1]):
        return False
    return p.startswith(META_PREFIXES) or p in META_FILES


def dirty_snapshot(repo: Repo) -> dict:
    """{path: content hash | <deleted>} of every dirty path (untracked files one by one)."""
    r = repo.git("status", "--porcelain", "-z", "--untracked-files=all", "--no-renames")
    out = {}
    if r.returncode != 0:
        return out
    for tok in r.stdout.split("\0"):
        if len(tok) < 4:
            continue
        path = tok[3:]
        p = repo.root / path
        out[path] = _sha256(p)[:16] if p.is_file() else DELETED
    return out


def task_scope(repo: Repo, pre: dict, allow_meta: bool = False) -> dict:
    """What belongs to the task's commit: every path dirty now that was clean when the task started, or
    whose content changed since. Pre-dirty files left as they were and agent-system files stay out."""
    now = dirty_snapshot(repo)
    out = {"paths": [], "watch": [], "meta": [], "untouched": []}
    for path, h in sorted(now.items()):
        if path in (pre or {}) and pre[path] == h:
            out["untouched"].append(path)
        elif is_meta(path) and not allow_meta:
            out["meta"].append(path)
        else:
            out["paths"].append(path)
            if path in (pre or {}):
                out["watch"].append(path)
    return out


def stage_paths(repo: Repo, paths: list) -> list:
    """Stage exactly `paths` (the index is reset first) -> [(code, path)] of the staged change."""
    repo.git("reset", "-q")
    for i in range(0, len(paths), 100):
        repo.git("add", "-A", "--", *paths[i:i + 100])
    r = repo.git("diff", "--cached", "--name-status", "--no-renames", "-z")
    out = []
    if r.returncode == 0:
        toks = r.stdout.split("\0")
        i = 0
        while i + 1 < len(toks):
            code, path = toks[i].strip(), toks[i + 1].strip()
            if code and path:
                out.append((code[0], path))
            i += 2
    return out


def revert_paths(repo: Repo, paths: list) -> None:
    """Put task-scoped paths back to HEAD (a tracked file restored, a new file removed); nothing else."""
    if not paths:
        return
    repo.git("reset", "-q", "--", *paths[:500])
    for p in paths:
        if repo.git("cat-file", "-e", f"HEAD:{p}").returncode == 0:
            repo.git("checkout", "HEAD", "--", p)
        else:
            try:
                (repo.root / p).unlink()
            except OSError:
                pass


# --------------------------------------------------------------------------- ledger-mode plan validation
REPLACE_RE = re.compile(r"\b(replac(?:e|es|ed|ing)|re-?skin(?:s|ned|ning)?|instead of)\b", re.I)
INFRA_RE = re.compile(r"\b(server|backend|cloud|worker|supabase|firebase|remote config|ad unit|sdk|store|receipt|"
                      r"push|att\b|ump\b|gdpr|consent|leaderboard service|play games|game center|mediation|"
                      r"api key|endpoint|url|app id|bundle id)\b", re.I)
DEFERRAL_RE = re.compile(r"\b(later task|in a later|left for (?:a )?later|comes? in (?:a )?later|not (?:yet )?"
                         r"(?:implemented|wired|built|hooked up|connected)|stub(?:bed)? (?:out|for now)|for now)\b",
                         re.I)
# A deferral sentence about work a lean session cannot do (EZG follow-ups: `need localize|art|model`) is a
# declared follow-up, not hidden unfinished work.
ART_RE = re.compile(r"\b(need (?:localize|art|model)|locali[sz](?:e|ed|ation)|translations?|art|sprite|icon|sfx|"
                    r"audio|sound|music|3d model|mesh|placeholder (?:art|sprite|icon|image|model))\b", re.I)


def number_decisions(notes: list) -> list:
    """Give every `Decision: …` note of an earlier version an id (D01, D02, …) so the owner and the
    conformance sessions can name it; labels (resolves / deviates) are the planner's to add."""
    used = {d["id"] for d in (L.parse_decision(n) for n in notes) if d and d["id"]}
    nxt, out = 1, []
    for n in notes:
        d = L.parse_decision(n)
        if d and not d["id"]:
            while f"D{nxt:02d}" in used:
                nxt += 1
            used.add(f"D{nxt:02d}")
            n = re.sub(r"^\s*Decision\s*:", f"Decision D{nxt:02d}:", n, count=1, flags=re.I)
        out.append(n)
    return out


def decision_candidates(ledger: dict, note: str, n: int = 6) -> list:
    """Reqs whose subject is closest to a Decision's text (the tags the planner needs to label it)."""
    d = L.parse_decision(note)
    toks = L.tokens(d["text"] if d else note)
    scored = []
    for q in L.contract_reqs(ledger):
        if q["class"] in L.COVER_CLASSES + (L.DATA,):
            s = L.dice(toks, L.tokens(q["text"]))
            if s > 0.12:
                scored.append((s, q))
    scored.sort(key=lambda x: -x[0])
    return [q for _, q in scored[:n]]


def plan_limits(cfg: dict) -> dict:
    p = cfg.get("plan") or {}
    return {"notes": int(p.get("maxNotes") or 40), "criteria": int(p.get("maxCriteria") or 12),
            "context": int(p.get("maxContext") or 8), "weight": float(p.get("maxReqWeightPerTask") or 12),
            "data_chars": int(p.get("maxDataCharsPerTask") or 6000), "decisions": p.get("decisions") or "owner-delegated"}


def gdd_corpus(repo: Repo, ledger: dict) -> str:
    """Normalised text of the whole GDD input (na_gdd quotes must come from it)."""
    parts = [q.get("text", "") for q in ledger.get("reqs", {}).values()]
    for ctx in (ledger.get("entries") or {}).values():
        parts += [ctx.get("summary", ""), ctx.get("fantasy", ""), ctx.get("title", "")] + list(ctx.get("goals") or [])
    return L.norm_text(" ".join(parts)).lower()


def validate_decisions(notes: list, ledger: dict, cfg: dict, data: dict) -> list:
    errs, ids = [], set()
    tagged = by_tag(ledger)
    lim = plan_limits(cfg)
    for i, n in enumerate(notes):
        if not re.match(r"^\s*Decision\b", n, re.I):
            continue
        d = L.parse_decision(n)
        where = f"notes[{i}]"
        if not d or not d["id"]:
            errs.append(f"{where}: a Decision is `Decision D<nn>: <value> - <why> [resolves: R…]` or "
                        "`[deviates: R…]` -- give it an id (D01, D02, …)")
            continue
        if d["id"] in ids:
            errs.append(f"{where}: Decision id {d['id']} is used twice")
        ids.add(d["id"])
        if not d["resolves"] and not d["deviates"]:
            errs.append(f"{where}: Decision {d['id']} carries no label -- `[resolves: R…]` when the GDD leaves the "
                        "value open, `[deviates: R…]` when it replaces what the GDD states")
        for t in d["resolves"] + d["deviates"]:
            if t not in tagged:
                errs.append(f"{where}: Decision {d['id']} names {t!r}, which is not a req of the ledger")
        nums = L.numbers_of(d["text"])
        for t in d["resolves"]:
            q = tagged.get(t)
            if q and q.get("numbers") and nums and L.numbers_in(nums, q["text"]) and t not in d["deviates"]:
                errs.append(f"{where}: Decision {d['id']} states {', '.join(L.numbers_in(nums, q['text']))} where "
                            f"{t} says otherwise ({L._short(q['text'], 120)}) -- that replaces the GDD: tag it "
                            "`[deviates: …]` (or keep the GDD value)")
        if lim["decisions"] == "ask":
            for t in d["deviates"]:
                q = tagged.get(t)
                grp = L.forbidden_group(q, d["text"]) if q else ""
                if grp:
                    errs.append(f"{where}: Decision {d['id']} deviates from the GDD in a forbidden group ({grp}) while "
                                "plan.decisions=ask -- put it in `questions` (the owner answers) instead")
    return errs


def validate_ledger_batch(data, plan: dict | None, tasks: list, batch_size: int, require_tests: bool,
                          ledger: dict, cfg: dict, first: int, slice_tags: list | None) -> list:
    """Errors of a planner output in ledger mode (doc layer 2: every req of the slice is covered by a task or
    resolved to a checked final state; ceilings of P17; Decisions of P10; the P3 / P13 traces)."""
    if not isinstance(data, dict):
        return ["the file is not a JSON object {notes, tasks, resolutions}"]
    lim = plan_limits(cfg)
    lc = L.ledger_cfg(cfg)
    errs = []
    tagged = by_tag(ledger)
    notes, new, res = data.get("notes"), data.get("tasks"), data.get("resolutions", {})
    questions = data.get("questions") or []
    if not isinstance(notes, list) or not all(isinstance(n, str) and n.strip() for n in notes):
        errs.append("notes: a list of non-empty strings")
        notes = []
    elif len(notes) > lim["notes"]:
        errs.append(f"notes: {len(notes)} entries -- keep at most {lim['notes']} (merge or drop stale ones)")
    elif any(len(n) > 400 for n in notes):
        errs.append("notes: every note at most 400 characters")
    errs += validate_decisions(notes, ledger, cfg, data)
    if questions and (not isinstance(questions, list) or lim["decisions"] != "ask"):
        errs.append("questions: only with plan.decisions=ask -- the owner delegated every decision: decide it "
                    "(`Decision D<nn>: …`)")
    if not isinstance(new, list):
        errs.append("tasks: a list ([] only when nothing is left to plan)")
        new = []
    if not isinstance(res, dict):
        errs.append("resolutions: an object {R…: {state, …}} ({} when none)")
        res = {}
    if len(new) > batch_size:
        errs.append(f"tasks: {len(new)} tasks -- at most {batch_size} per round")
    known = {t.get("id") for t in tasks}
    open_states = ("pending", "partial")
    batch_ids, covered = [], {}
    decision_tags = set()
    for n in notes:
        d = L.parse_decision(n)
        if d:
            decision_tags.update(d["resolves"] + d["deviates"])
    for i, t in enumerate(new):
        where = f"tasks[{i}]"
        if not isinstance(t, dict):
            errs.append(f"{where}: an object")
            continue
        tid = t.get("id")
        want = f"T{first + i:03d}"
        if tid != want:
            errs.append(f"{where}.id: {tid!r} -- must be {want} (ids continue from every earlier run, in order)")
        if not isinstance(t.get("title"), str) or not 3 <= len(t.get("title").strip()) <= 120:
            errs.append(f"{where}.title: 3..120 characters")
        if t.get("tier") not in TIERS:
            errs.append(f"{where}.tier: one of {', '.join(TIERS)}")
        if t.get("workflow") not in WORKFLOWS:
            errs.append(f"{where}.workflow: one of {', '.join(WORKFLOWS)}")
        goal = t.get("goal")
        if not isinstance(goal, str) or len(goal.strip()) < 20:
            errs.append(f"{where}.goal: 1-4 concrete sentences")
            goal = ""
        ctx = t.get("context")
        if not isinstance(ctx, list) or not all(isinstance(x, str) and x.strip() for x in ctx) or len(ctx) > lim["context"]:
            errs.append(f"{where}.context: a list of at most {lim['context']} refs (GDD file#heading, code paths)")
        crit = t.get("criteria")
        if not isinstance(crit, list) or not 2 <= len(crit) <= lim["criteria"] or \
                not all(isinstance(x, str) and x.strip() for x in crit):
            errs.append(f"{where}.criteria: 2..{lim['criteria']} checkable statements")
            crit = crit if isinstance(crit, list) else []
        crit_text = " ".join(str(c) for c in crit)
        deps = t.get("depends_on")
        if not isinstance(deps, list):
            errs.append(f"{where}.depends_on: a list of earlier task ids ([] when none)")
        else:
            for d in deps:
                if d not in known and d not in batch_ids:
                    errs.append(f"{where}.depends_on: {d!r} is not an earlier task")
        cov, cdat = t.get("covers"), t.get("covers_data", [])
        if not isinstance(cov, list) or not all(isinstance(x, str) for x in cov):
            errs.append(f"{where}.covers: a list of req tags (R…) this task builds")
            cov = []
        if not isinstance(cdat, list) or not all(isinstance(x, str) for x in cdat):
            errs.append(f"{where}.covers_data: a list of data req tags ([] when none)")
            cdat = []
        if not cov and not cdat:
            errs.append(f"{where}: covers nothing -- every task builds reqs of the ledger (covers / covers_data)")
        for tg in cov:
            q = tagged.get(tg)
            if q is None:
                errs.append(f"{where}.covers: {tg!r} is not a req of the ledger")
                continue
            if q["class"] == L.DATA:
                errs.append(f"{where}.covers: {tg} is a data req -- put it in covers_data")
            elif q["class"] not in L.COVER_CLASSES and not (q["class"] == L.CONSTRAINT and q.get("status") == "partial"):
                errs.append(f"{where}.covers: {tg} ({q['class']}) is not built by a task")
            if q.get("status") not in open_states:
                errs.append(f"{where}.covers: {tg} is {q.get('status')} -- only pending / partial reqs are planned")
            if tg not in crit_text:
                errs.append(f"{where}.criteria: no criterion carries [{tg}] -- tag the criterion that checks it")
            elif q.get("numbers") and not re.search(re.escape(tg) + r"[^\]]*no-number", crit_text):
                miss = L.numbers_in(q["numbers"], crit_text)
                if miss:
                    errs.append(f"{where}.criteria: {tg} states {', '.join(miss)} -- copy the number(s) verbatim into "
                                f"its criterion (or tag it [{tg} no-number] when a number is only illustrative)")
            if q.get("conflict") and tg not in decision_tags:
                errs.append(f"{where}.covers: {tg} conflicts with {', '.join(q['conflict'])} in the GDD -- settle it "
                            "with `Decision D<nn>: … [resolves: …]` naming both, never pick silently")
            covered.setdefault(tg, []).append(tid)
        for tg in cdat:
            q = tagged.get(tg)
            if q is None:
                errs.append(f"{where}.covers_data: {tg!r} is not a req of the ledger")
            elif q["class"] != L.DATA:
                errs.append(f"{where}.covers_data: {tg} is not a data req -- put it in covers")
            elif q.get("status") not in open_states:
                errs.append(f"{where}.covers_data: {tg} is {q.get('status')} -- only pending / partial reqs are planned")
            covered.setdefault(tg, []).append(tid)
        w = task_weight(cov, tagged)
        if w > lim["weight"]:
            errs.append(f"{where}: covers weight {w:g} > plan.maxReqWeightPerTask {lim['weight']:g} -- split the task")
        if REPLACE_RE.search(goal or "") and not re.search(r"\bunreachable\b", crit_text, re.I):
            errs.append(f"{where}: the goal replaces / re-skins something -- add a criterion that the old one is "
                        "`unreachable` (its screen cannot open, its manager does not start at boot)")
        if t.get("workflow") == "new-ui":
            if not isinstance(t.get("screen"), str) or not SCREEN_RE.match(t.get("screen")):
                errs.append(f"{where}.screen: a new-ui task names its screen as \"<Feature>/<Screen>\" (PascalCase, "
                            "the feature folder + the prefab name) -- its mockup goes to "
                            f"{MOCKUPS_DIR}/<Feature>/<Screen>.ui-spec.json")
            if t.get("branch") not in BRANCHES:
                errs.append(f"{where}.branch: a new-ui task is {' or '.join(BRANCHES)}")
        if require_tests or "tests" in t:
            errs += validate_test_specs(t, where, crit)
        upd = t.get("updates_tests", [])
        if not isinstance(upd, list):
            errs.append(f"{where}.updates_tests: a list of earlier task ids ([] or left out when none)")
        else:
            for d in upd:
                if d not in known and d not in batch_ids:
                    errs.append(f"{where}.updates_tests: {d!r} is not an earlier task")
        if isinstance(tid, str):
            batch_ids.append(tid)
    corpus = None
    for tg, r in res.items():
        where = f"resolutions.{tg}"
        q = tagged.get(tg)
        if q is None:
            errs.append(f"{where}: not a req of the ledger")
            continue
        if not isinstance(r, dict) or r.get("state") not in L.RESOLUTION_STATES:
            errs.append(f"{where}: {{\"state\": one of {', '.join(L.RESOLUTION_STATES)}, …}}")
            continue
        if q.get("status") not in open_states:
            errs.append(f"{where}: {tg} is {q.get('status')} -- only pending / partial reqs are resolved")
        if tg in covered:
            errs.append(f"{where}: {tg} is covered by {', '.join(covered[tg])} and resolved -- one or the other")
        st = r["state"]
        if st == "duplicate":
            of = tagged.get(str(r.get("of") or ""))
            if of is None or of.get("status") == "removed" or of is q:
                errs.append(f"{where}: duplicate needs `of` = the req (R…) that already says it")
            elif q["source"] == "md" and (q["file"].rsplit("/", 1)[-1].lower(), q.get("section") or None) \
                    not in L.ref_keys(of.get("ref")):
                errs.append(f"{where}: {tg} ({q['file']}) is a duplicate only of an entry req with the same `ref` "
                            f"-- {of['tag']} refs {of.get('ref') or 'nothing'}")
            elif q["source"] == "entry" and of.get("entry") != q.get("entry") and not (
                    L.ref_keys(of.get("ref")) & L.ref_keys(q.get("ref"))):
                errs.append(f"{where}: an entry req is a duplicate only of a req of the same entry or the same ref")
        elif st == "na_gdd":
            quote = L.norm_text(r.get("quote")).lower()
            if len(quote) < 20:
                errs.append(f"{where}: na_gdd needs `quote` = the GDD sentence (>= 20 characters) saying it is not "
                            "built at launch")
            else:
                corpus = corpus if corpus is not None else gdd_corpus(None, ledger)
                if quote not in corpus:
                    errs.append(f"{where}: the quote is not in the GDD verbatim -- copy it exactly")
        elif st == "external_dependency":
            if len(L.norm_text(r.get("owner_input"))) < 8:
                errs.append(f"{where}: external_dependency needs `owner_input` = the value only the owner can give "
                            "(ad unit id, server URL, key…)")
            if q.get("kind") not in ("tech", "package", "platform", "monetization", "touchpoint") and \
                    not INFRA_RE.search(q.get("text", "")):
                errs.append(f"{where}: {tg} is not an infrastructure req -- build it (external_dependency is only for "
                            "values the owner must provide)")
    max_rounds = int(lc.get("maxPendingRounds") or 0)
    for tg in slice_tags or []:
        q = tagged.get(tg)
        if q is None or tg in covered or tg in res or q.get("status") not in open_states:
            continue
        if int(q.get("rounds_in_slice") or 0) >= max_rounds:
            errs.append(f"{tg}: in the planner's slice for {int(q.get('rounds_in_slice') or 0) + 1} round(s) and still "
                        "not covered -- cover it in a task or resolve it now")
    if slice_tags and not new and not res and not questions:
        errs.append("nothing planned while the slice holds open reqs -- plan tasks for them (or resolve them)")
    return errs


# --------------------------------------------------------------------------- plan validation
def validate_batch(data, plan: dict | None, tasks: list, batch_size: int, require_tests: bool = True,
                   ledger: dict | None = None, cfg: dict | None = None, first: int | None = None,
                   slice_tags: list | None = None) -> list:
    """Errors of a planner output (empty = ok). Same check for the planner itself and the controller.
    require_tests: every task carries `tests` (the test gate is on); specs given anyway are always checked.
    With a ledger: the ledger-mode contract (covers / resolutions / Decisions); without: the legacy section map."""
    if ledger is not None:
        return validate_ledger_batch(data, plan, tasks, batch_size, require_tests, ledger, cfg or DEFAULTS,
                                     first if first is not None else next_task_number(tasks), slice_tags)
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
        if t.get("workflow") == "new-ui":
            if not isinstance(t.get("screen"), str) or not SCREEN_RE.match(t.get("screen")):
                errs.append(f"{where}.screen: a new-ui task names its screen as \"<Feature>/<Screen>\" (PascalCase, "
                            "the feature folder + the prefab name) -- its mockup goes to "
                            f"{MOCKUPS_DIR}/<Feature>/<Screen>.ui-spec.json")
            if t.get("branch") not in BRANCHES:
                errs.append(f"{where}.branch: a new-ui task is {' or '.join(BRANCHES)}")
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


def literal_in(text: str, expect: str) -> bool:
    """The expected literal of a spec is in the test file. A spec writes a boolean as the call prints it
    (`True` / `False`); C# spells it `true` / `false`, so `Assert.AreEqual(true, …)`, `Assert.IsTrue(…)` and
    `Is.True` all assert it."""
    lit = literal(expect)
    if lit in text:
        return True
    if lit.lower() in ("true", "false"):
        return re.search(r"(?i)\b(?:is)?%s\b" % lit.lower(), text) is not None
    return False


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
                                       "depends_on", "sections", "tests", "updates_tests", "screen", "branch")}
        entry["tests"] = entry.get("tests") or []
        entry["updates_tests"] = entry.get("updates_tests") or []
        if entry.get("workflow") != "new-ui":
            entry.pop("screen", None)
            entry.pop("branch", None)
        entry.update(status="pending", attempts=0, round=round_no)
        tasks.append(entry)
        added.append(entry)
    save_tasks(repo, tasks)
    save_plan(repo, {"notes": data.get("notes") or [], "sections": data.get("sections") or [],
                     "rounds": round_no, "updated_at": C.iso()})
    return added


def merge_ledger_batch(repo: Repo, data: dict, round_no: int, ledger: dict, slice_tags: list) -> list:
    """Accept a validated ledger-mode planner output: tasks appended, covered reqs `planned`, resolutions
    applied (duplicate / na_gdd / external_dependency), Decisions recorded on their reqs, slice reqs left
    uncovered count one more round."""
    tasks = load_tasks(repo)
    tagged = by_tag(ledger)
    added = []
    for t in data.get("tasks") or []:
        entry = {k: t.get(k) for k in ("id", "title", "tier", "workflow", "goal", "context", "criteria",
                                       "depends_on", "covers", "covers_data", "tests", "updates_tests", "screen",
                                       "branch")}
        for k in ("covers", "covers_data", "tests", "updates_tests", "depends_on", "context"):
            entry[k] = entry.get(k) or []
        if entry.get("workflow") != "new-ui":
            entry.pop("screen", None)
            entry.pop("branch", None)
        entry.update(status="pending", attempts=0, round=round_no,
                     weight=task_weight(entry["covers"], tagged))
        tasks.append(entry)
        added.append(entry)
        for tg in entry["covers"] + entry["covers_data"]:
            q = tagged.get(tg)
            if q is not None:
                q["status"] = "planned"
                q["tasks"] = list(dict.fromkeys((q.get("tasks") or []) + [entry["id"]]))
                if q.get("cause"):
                    q["last_cause"] = q.pop("cause")
                q["planned_round"] = round_no
                if re.search(re.escape(tg) + r"[^\]]*no-number", " ".join(entry.get("criteria") or [])):
                    q["no_number"] = entry["id"]
    for tg, r in (data.get("resolutions") or {}).items():
        q = tagged.get(tg)
        if q is None:
            continue
        q["status"] = r["state"]
        q["resolved_by"] = f"planner round {round_no}"
        if r["state"] == "duplicate":
            q["duplicate_of"] = r.get("of")
        elif r["state"] == "na_gdd":
            q["quote"] = L.norm_text(r.get("quote"))
        elif r["state"] == "external_dependency":
            q["owner_input"] = L.norm_text(r.get("owner_input"))
    for n in data.get("notes") or []:
        d = L.parse_decision(n)
        if not d:
            continue
        for tg in d["resolves"]:
            if tg in tagged:
                tagged[tg]["decision"] = d["id"]
        for tg in d["deviates"]:
            if tg in tagged:
                tagged[tg]["decision"] = d["id"]
                tagged[tg]["deviates"] = True
    for tg in slice_tags or []:
        q = tagged.get(tg)
        if q is not None and q.get("status") in ("pending", "partial"):
            q["rounds_in_slice"] = int(q.get("rounds_in_slice") or 0) + 1
    ledger["final_clean"] = ""
    save_tasks(repo, tasks)
    plan = load_plan(repo) or {}
    plan.update(notes=data.get("notes") or [], rounds=round_no, updated_at=C.iso(), mode="ledger")
    save_plan(repo, plan)
    save_ledger(repo, ledger)
    return added


def needs_adopt(ledger: dict, tasks: list) -> bool:
    """P16: tasks of an earlier campaign-simple (no `covers`) are done but no req knows them yet."""
    return bool(ledger) and not ledger.get("adopted") and \
        any(t.get("status") == "done" and not t.get("covers") and not t.get("covers_data") for t in tasks) and \
        not any(q.get("tasks") or q.get("conform") for q in ledger.get("reqs", {}).values())


def ledger_signature(ledger: dict) -> str:
    """Hash of every req's state: a final pass stays valid only while nothing changed."""
    rows = sorted(f"{q.get('tag')}={q.get('status')}" for q in L.contract_reqs(ledger))
    return hashlib.sha1("\n".join(rows).encode("utf-8")).hexdigest()[:16]


def open_reqs(ledger: dict) -> list:
    """Reqs the planner must still cover or resolve."""
    return [q for q in L.contract_reqs(ledger) if q.get("status") in ("pending", "partial")
            and (q["class"] != L.CONSTRAINT or q.get("status") == "partial")]


# --------------------------------------------------------------------------- decision
def decide(tasks: list, plan: dict | None, ledger: dict | None = None, conf: dict | None = None) -> tuple:
    """(kind, task|None, reason) -- derived from disk every turn. kind: EXECUTE | PLAN | CONFORM | STUCK | DONE.
    With a ledger: PLAN while reqs are open, CONFORM while built reqs wait for their check (end of a round, then
    one final pass), DONE when every req is in a final state (the reason names the outcome)."""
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
    if ledger is not None:
        conf = conf or {"enabled": True, "maxCycles": 3}
        reqs = L.contract_reqs(ledger)
        due = [q for q in reqs if q.get("conform") in ("due", "adopt")]
        if due and conf.get("enabled", True):
            adopt = sum(1 for q in due if q.get("conform") == "adopt")
            return "CONFORM", None, (f"adopt: {adopt} req(s) of the existing code to check against the GDD" if adopt
                                     else f"{len(due)} built req(s) to check against the code")
        # a req still partial after PARTIAL_LIMIT tries is set aside: the rest of the GDD is built first, and the
        # run stops on it only when nothing else is left to plan (no endless loop, no starved reqs)
        stubborn = [q for q in reqs if L.is_stubborn(q, PARTIAL_LIMIT)]
        todo = [q for q in open_reqs(ledger) if not L.is_stubborn(q, PARTIAL_LIMIT)]
        if todo:
            part = sum(1 for q in todo if q.get("status") == "partial")
            return "PLAN", None, (f"{len(todo)} req(s) open ({part} partial)"
                                  + (f"; {len(stubborn)} set aside after {PARTIAL_LIMIT} tries" if stubborn else ""))
        planned = [q for q in reqs if q.get("status") == "planned"]
        if planned:
            return "PLAN", None, f"{len(planned)} planned req(s) without a runnable task"
        if stubborn:
            return "STUCK", None, (f"{len(stubborn)} req(s) still partial after {PARTIAL_LIMIT} tries: "
                                   + "; ".join(f"{q['tag']} ({C.short(q.get('cause'), 120)})" for q in stubborn[:5]))
        if conf.get("enabled", True) and ledger.get("final_clean") != ledger_signature(ledger):
            if int(ledger.get("final_cycles") or 0) >= int(conf.get("maxCycles") or 3):
                return "STUCK", None, (f"the final conformance pass still finds gaps after "
                                       f"{ledger.get('final_cycles')} cycle(s) (conformance.maxCycles)")
            return "CONFORM", None, "final pass: unverified reqs, changed evidence, anti-goals, Decisions"
        res, _ = L.outcome(ledger, conf.get("enabled", True))
        if res is None:
            return "PLAN", None, "reqs left outside a final state"
        c = L.counts_by_state(ledger)
        return "DONE", None, (f"{res}: {c['verified']} verified, {c['duplicate']} duplicate, {c['na_gdd']} na_gdd"
                              + (f", owner items: {c['awaiting_owner']} awaiting_owner, {c['owner_deferred']} "
                                 f"owner_deferred, {c['external_dependency']} external_dependency, {c['deviated']} "
                                 f"deviated, {len(L.open_followups(ledger))} follow-up(s)" if res == L.OUTCOME_OWNER else "")
                              + f"; {len(tasks)} task(s) done")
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
    lim = plan_limits(cfg)
    fixed = template(repo, "plan.md", tests_active(repo, cfg), BATCH=str(cfg["plan"]["batchSize"]), PY=py,
                     TESTS_DIR=repo.tests_rel(), SPEC_MAX=str(TEST_SPEC_MAX), MAX_NOTES=str(lim["notes"]),
                     MAX_CRITERIA=str(lim["criteria"]), MAX_CONTEXT=str(lim["context"]),
                     MAX_WEIGHT=f"{lim['weight']:g}", DECISIONS=lim["decisions"],
                     MAX_ROUNDS=str(int(L.ledger_cfg(cfg).get("maxPendingRounds") or 0)))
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


def entry_intent(ledger: dict, group: str, goals: int = 5) -> list:
    """The design intent of a group (entry summary, player fantasy, design goals) -- context, not reqs."""
    ctx = (ledger.get("entries") or {}).get(group)
    if not ctx:
        return []
    out = []
    if ctx.get("summary"):
        out.append(f"Summary: {L._short(ctx['summary'], 400)}")
    if ctx.get("fantasy"):
        out.append(f"Player fantasy: {L._short(ctx['fantasy'], 300)}")
    for g in (ctx.get("goals") or [])[:goals]:
        out.append(f"Design goal: {L._short(g, 200)}")
    return out


def group_title(ledger: dict, group: str) -> str:
    ctx = (ledger.get("entries") or {}).get(group)
    if ctx:
        return f"{group} — {L._short(ctx.get('title', '').split(' — ')[0], 80)} ({ctx.get('kind')}, {ctx.get('file')})"
    return group.replace("file:", "")


def data_line(q: dict) -> str:
    if q["kind"] == "csv":
        return f"[{q['tag']}] (csv) {q['file']}: {q.get('rows', 0)} row(s), columns {', '.join(q.get('header') or [])}"
    return L.req_line(q, 260)


def build_plan_prompt_ledger(repo: Repo, cfg: dict, round_no: int, out: Path, plan: dict | None, tasks: list,
                             ledger: dict, sl: dict, first: int, repair: list | None) -> str:
    py = repo.py()
    lim = plan_limits(cfg)
    fixed = template(repo, "plan.md", tests_active(repo, cfg), BATCH=str(cfg["plan"]["batchSize"]), PY=py,
                     TESTS_DIR=repo.tests_rel(), SPEC_MAX=str(TEST_SPEC_MAX), MAX_NOTES=str(lim["notes"]),
                     MAX_CRITERIA=str(lim["criteria"]), MAX_CONTEXT=str(lim["context"]),
                     MAX_WEIGHT=f"{lim['weight']:g}", DECISIONS=lim["decisions"],
                     MAX_ROUNDS=str(int(L.ledger_cfg(cfg).get("maxPendingRounds") or 0)))
    _, gdd_desc = C.gdd_reference(repo, cfg)
    validate = f"{py} .claude/scripts/campaign-simple.py validate-plan {repo.rel(out)}"
    c = L.counts_by_state(ledger)
    lines = ["", "## THIS RUN", f"- round: {round_no}", f"- GDD input: {gdd_desc}",
             f"- output file: `{repo.rel(out)}` (overwrite it)",
             f"- first task id of this round: T{first:03d}; at most {cfg['plan']['batchSize']} tasks",
             f"- validate: `{validate}`",
             f"- ledger: {sum(v for k, v in c.items() if k != 'removed')} req(s) · open {c['pending'] + c['partial']} "
             f"(partial {c['partial']}) · planned {c['planned']} · built {c['built']} · verified {c['verified']} · "
             f"slice below: {len(sl['build'])} req(s), weight {sl['weight']:g}, {len(sl['data'])} data req(s)"]
    notes = (plan or {}).get("notes") or []
    lines += ["", "### Current notes (keep them; rewrite one only to correct it)", "```json",
              json.dumps(notes, ensure_ascii=False, indent=1), "```"]
    unlabeled = [n for n in notes if (L.parse_decision(n) or {}).get("id") and
                 not (L.parse_decision(n)["resolves"] or L.parse_decision(n)["deviates"])]
    if unlabeled:
        lines += ["", "### Decisions without a label -- add `[resolves: …]` (the GDD leaves it open) or `[deviates: …]` "
                      "(it replaces what the GDD states) to each; candidate reqs by subject:"]
        for n in unlabeled[:30]:
            lines.append(f"- {C.short(n, 220)}")
            lines += [f"    - {L.req_line(q, 160)}" for q in decision_candidates(ledger, n)]
    if tasks:
        groups = set(sl["groups"])
        tagged = by_tag(ledger)
        near = [t for t in tasks if any(L.group_of(tagged[x]) in groups for x in (t.get("covers") or [])
                                        if x in tagged)]
        recent = tasks[-25:]
        show = {t["id"] for t in near + recent}
        lines += ["", "### Earlier tasks (summaries say what the code has now)"]
        for t in tasks:
            if t["id"] in show:
                lines.append(task_line(t, 220))
            else:
                lines.append(f"- {t['id']} [{t.get('status')}] {C.short(t.get('title'), 70)}")
    lines += ["", "## SLICE — the reqs to cover or resolve this round (verbatim GDD, build order)"]
    by_group = {}
    for q in sl["build"] + sl["data"]:
        by_group.setdefault(L.group_of(q), []).append(q)
    for g in sl["groups"] + [g for g in by_group if g not in sl["groups"]]:
        items = by_group.get(g) or []
        if not items:
            continue
        lines += ["", f"### {group_title(ledger, g)}"]
        lines += [f"> {x}" for x in entry_intent(ledger, g)]
        build = [q for q in items if q["class"] != L.DATA]
        data = [q for q in items if q["class"] == L.DATA]
        lines += [f"- {L.req_line(q)}" + (f" <<in the slice {q.get('rounds_in_slice')} round(s) already>>"
                                          if int(q.get("rounds_in_slice") or 0) else "") for q in build]
        if data:
            lines += ["Data (covers_data; the executor reads the full values):"]
            lines += [f"- {data_line(q)}" for q in data]
    qpath = report_dir(repo, cfg) / "questions.md"
    if qpath.exists() and re.search(r"^Answer:\s*\S", qpath.read_text(encoding="utf-8", errors="replace"), re.M):
        lines += ["", f"### Owner answers ({repo.rel(qpath)}) -- follow them; never ask these again",
                  C.short(qpath.read_text(encoding="utf-8", errors="replace"), 6000)]
    if repair:
        lines += ["", "### Your previous output failed validation -- fix these, then validate again:"]
        lines += [f"- {e}" for e in repair[:60]]
    return fixed + "\n".join(lines) + "\n"


def exec_requirements(repo: Repo, cfg: dict, task: dict, ledger: dict | None) -> list:
    """The task's reqs verbatim (the executor builds the GDD, not a summary of it) + its data within
    plan.maxDataCharsPerTask (the rest named by file and field) + the design intent of its entries."""
    if not ledger or not (task.get("covers") or task.get("covers_data")):
        return []
    tagged = by_tag(ledger)
    lines = ["", "## GDD requirements this task builds (verbatim — the source of truth; report each one)"]
    groups = []
    for tg in task.get("covers") or []:
        q = tagged.get(tg)
        if q is None:
            continue
        g = L.group_of(q)
        if g not in groups:
            groups.append(g)
        lines.append(f"- {L.req_line(q)}" + (f" — Decision {q['decision']} applies" if q.get("decision") else ""))
    budget = plan_limits(cfg)["data_chars"]
    data = [tagged[t] for t in task.get("covers_data") or [] if t in tagged]
    if data:
        lines += ["", "Data this task puts in the game (CSV / ScriptableObject / constants — every value exact):"]
        used = 0
        for q in data:
            text = data_line(q)
            if q["kind"] == "table":
                text += f" — rows in `{q['file']}` → `{q['field']}` (name in the text)"
            if used + len(text) > budget:
                lines.append(f"- [{q['tag']}] {q.get('entry') or q['file']}#{q['field']} pos {q.get('pos')} — read it in "
                             f"`{q['file']}`")
            else:
                lines.append(f"- {text}")
                used += len(text)
    intent = []
    for g in groups[:3]:
        intent += entry_intent(ledger, g, 3)
    if intent:
        lines += ["", "Design intent (context, not requirements):"] + [f"- {x}" for x in intent]
    return lines


def build_conform_prompt(repo: Repo, cfg: dict, batch: list, mode: str, out: Path, ledger: dict, tasks: list,
                         plan: dict | None) -> str:
    fixed = template(repo, "conform.md", PY=repo.py())
    by_id = {t.get("id"): t for t in tasks}
    lines = ["", "## THIS RUN", f"- mode: {mode}", f"- output file: `{repo.rel(out)}` (overwrite it)",
             f"- validate: `{repo.py()} .claude/scripts/campaign-simple.py validate-conform {repo.rel(out)}`",
             f"- reqs to judge: {len(batch)}"]
    decisions = [n for n in (plan or {}).get("notes") or [] if L.parse_decision(n)]
    if decisions:
        lines += ["", "### Decisions of the planner (a req built per a Decision is judged against the Decision when "
                      "it carries `[deviates: …]`)"] + [f"- {d}" for d in decisions]
    if mode == "adopt":
        lines += ["", "Adopt: this code was built before the ledger existed. Judge every req against the code as it is "
                      "now (no task to look at): `verified` with evidence, `partial` (there but incomplete / different), "
                      "`pending` (not in the code). A req the code builds differently BECAUSE of one of the Decisions "
                      "above → `partial` with `decision`: the Decision id (the owner approves or rejects it)."]
    task_ids = []
    for q in batch:
        for t in q.get("tasks") or []:
            if t not in task_ids:
                task_ids.append(t)
    if task_ids:
        lines += ["", "### Tasks that built them"]
        for tid in task_ids[-60:]:
            t = by_id.get(tid)
            if t:
                lines.append(task_line(t, 260))
    lines += ["", "### Reqs"]
    for q in batch:
        extra = []
        if q.get("evidence"):
            extra.append(f"claimed evidence {q['evidence']}")
        if q.get("tasks"):
            extra.append("by " + ", ".join(q["tasks"][-3:]))
        if q["kind"] == "reset":
            extra.append("MUST answer: what is the time source when offline or the backend is not configured? the device "
                         "clock -> partial")
        if q["class"] == L.CONSTRAINT:
            extra.append("anti-goal: verified = the code does not violate it (evidence = where it is honoured)")
        if q.get("p20_cause"):
            extra.append(f"deterministic check: {q['p20_cause']}")
        lines.append(f"- {L.req_line(q)}" + (f" · {' · '.join(extra)}" if extra else ""))
    return fixed + "\n".join(lines) + "\n"


def build_exec_prompt(repo: Repo, task: dict, tasks: list, plan: dict | None, attempt: int, leftovers: bool,
                      tests: bool = False, scaffold_new: bool = False,
                      cfg: dict | None = None, ledger: dict | None = None) -> str:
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
              + (f" · GDD sections {', '.join(task.get('sections') or [])}" if task.get("sections") else "")
              + (f" · covers {len(task.get('covers') or [])} req(s) + {len(task.get('covers_data') or [])} data req(s)"
                 if task.get("covers") or task.get("covers_data") else ""),
              "", f"Goal: {task.get('goal', '').strip()}"]
    if task.get("context"):
        lines += ["", "Read first:"] + [f"- {c}" for c in task["context"]]
    lines += ["", "Acceptance criteria:"] + [f"{i}. {c}" for i, c in enumerate(task.get("criteria") or [], 1)]
    lines += exec_requirements(repo, cfg or DEFAULTS, task, ledger)
    m = task.get("mockup") or {}
    if task.get("workflow") == "new-ui" and m.get("status") in ("approved", "validated") and m.get("spec"):
        lines += ["", "Mockup — the approved ground truth of this screen (new-ui guide §0a \"approved mockup\": build "
                      "it, do not redesign it):",
                  f"- spec (authoritative: branch, every template, container flag, size, colour token): `{m['spec']}` — "
                  f"Read it whole before the first Unity call, then run `{repo.py()} .claude/scripts/ui-spec-validator.py "
                  f"{m['spec']} --mode build`; its rows are your §0c spec-sheet (`contentRoot` = `container_content` for a "
                  "Popup, `full_screen_template/content` for a FullScreen)",
                  (f"- frozen PNG (visual truth, {m.get('resolution') or 'the spec designResolution'}): `{m['png']}` — "
                   "Read it once" if m.get("png") else "- no PNG (export unavailable): the spec alone is the contract"),
                  "- groundTruth=" + (m.get("png") or m["spec"]),
                  "- Never edit, move or delete the mockup files. The controller checks the saved prefab: a Variant of "
                  "`screen_template` that references every kit template the spec places (`scroll` → "
                  f"`{SCROLL_TEMPLATE}` / `{LOOP_TEMPLATE}`, `section` → `{SECTION_TEMPLATE}`)."]
    elif task.get("workflow") == "new-ui" and m.get("status") == "skipped":
        lines += ["", f"No mockup for this screen (drafting failed: {C.short(m.get('last_error') or '', 200)}) — "
                      "build from the goal, `.claude/docs/ArtStyle.md` and the UI kit, still from kit templates on a "
                      "`screen_template` Variant."]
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



# --------------------------------------------------------------------------- mockup (new-ui tasks)
# A new-ui task first gets a spec-first mockup (the same contract /ui-mockup + mockup-drafter produce): one
# headless drafting session writes TechSpec/Mockups/<Feature>/<Screen>.ui-spec.json (+ rendered .html), the
# controller approves it deterministically (ui-spec-validator --mode approve, then ui-review.py approve: PNG
# freeze at the spec designResolution + hash-bound approval) and the build session gets the spec as its
# ground truth. A screen that cannot be drafted builds without one -- a mockup is a design aid, never a
# reason to park.
def mockup_wanted(cfg: dict, task: dict) -> bool:
    return task.get("workflow") == "new-ui" and bool(C.get_path(cfg, "mockup.enabled"))


def mockup_html(task: dict) -> str:
    """The planned mockup HTML of a new-ui task ('' when the task names no valid `screen`)."""
    screen = str(task.get("screen") or "")
    return f"{MOCKUPS_DIR}/{screen}.html" if SCREEN_RE.match(screen) else ""


def mockup_files(html_rel: str) -> dict:
    base = html_rel[:-len(".html")] if html_rel.endswith(".html") else html_rel
    return {"html": base + ".html", "spec": base + ".ui-spec.json", "png": base + ".png",
            "approval": base + ".ui-approval.json"}


def valid_mockup_path(html_rel: str) -> bool:
    return bool(re.match(rf"^{re.escape(MOCKUPS_DIR)}/[A-Z][A-Za-z0-9]*/[A-Z][A-Za-z0-9]*\.html$", html_rel or ""))


def mockup_ready(repo: Repo, task: dict) -> bool:
    """The task has an approved (or validated spec-only) mockup whose spec is still on disk."""
    m = task.get("mockup") or {}
    return m.get("status") in ("approved", "validated") and bool(m.get("spec")) and (repo.root / m["spec"]).exists()


def mockup_settled(repo: Repo, task: dict) -> bool:
    """Nothing more to draft for this task: a ready mockup, or drafting already gave up on it."""
    return mockup_ready(repo, task) or (task.get("mockup") or {}).get("status") == "skipped"


def drafter_brief(repo: Repo) -> str:
    """The mockup-drafter agent's body (frontmatter dropped): the rules every /ui-mockup draft follows."""
    p = repo.claude_dir / "agents" / "mockup-drafter.md"
    if not p.exists():
        return ""
    text = p.read_text(encoding="utf-8")
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            text = text[end + 4:]
    return text.strip()


def build_mockup_prompt(repo: Repo, task: dict, tasks: list, plan: dict | None, attempt: int,
                        ledger: dict | None = None, cfg: dict | None = None) -> str:
    fixed = template(repo, "mockup.md", PY=repo.py(),
                     DRAFTER=drafter_brief(repo) or "(.claude/agents/mockup-drafter.md is missing -- follow the "
                                                     "ui-spec schema .claude/docs/ui-spec-schema.json)")
    html = mockup_html(task)
    m = task.get("mockup") or {}
    by_id = {t.get("id"): t for t in tasks}
    lines = ["", "## Shared notes (decisions every task follows)"]
    lines += [f"- {n}" for n in (plan or {}).get("notes") or []] or ["- (none)"]
    deps = [by_id[d] for d in task.get("depends_on") or [] if d in by_id]
    if deps:
        lines += ["", "## Done tasks this screen shows (their code exists now)"]
        lines += [task_line(d) for d in deps]
    lines += ["", f"## SCREEN of task {task['id']} — {task.get('title', '')}"]
    if html:
        feature, screen = task["screen"].split("/", 1)
        lines += [f"- featureName: `{feature}` · screenName: `{screen}`",
                  f"- outputPath: `{html}` (sidecar `{mockup_files(html)['spec']}`)"]
    else:
        lines += ["- featureName / screenName: choose them (PascalCase: the feature folder under the features root + "
                  "the prefab name)",
                  f"- outputPath: `{MOCKUPS_DIR}/<Feature>/<Screen>.html` (sidecar `<Screen>.ui-spec.json`)"]
    branch = task.get("branch") if task.get("branch") in BRANCHES else ""
    lines.append(f"- branch: `{branch}`" if branch else
                 f"- branch: choose {' or '.join(BRANCHES)} from the goal (a HUD / main screen is FullScreen)")
    lines += ["", f"Goal: {task.get('goal', '').strip()}"]
    if task.get("context"):
        lines += ["", "Read first (by section):"] + [f"- {c}" for c in task["context"]]
    lines += ["", "Acceptance criteria of the build (the screen must make them possible):"]
    lines += [f"{i}. {c}" for i, c in enumerate(task.get("criteria") or [], 1)]
    if ledger and (task.get("covers") or task.get("covers_data")):
        # the GDD itself: screens, ui slots, feel, states -- the mockup draws what they ask for
        lines += exec_requirements(repo, cfg or DEFAULTS, task, ledger)
    if attempt > 1 and m.get("last_error"):
        lines += ["", f"## Attempt {attempt} — the previous draft was rejected (fix the existing spec, keep its path):",
                  str(m["last_error"]).strip()]
    return fixed + "\n".join(lines) + "\n"


def approve_mockup(repo: Repo, html_rel: str) -> tuple:
    """(status, info) -- deterministic, no model. 'approved': ui-spec-validator --mode approve passed and
    ui-review.py approve froze the PNG at the spec designResolution + hash-bound approval (files staged).
    'validated': the spec passed but the PNG export could not run (no Chrome) -- the spec alone is the build
    contract. 'rejected': info is the error the next draft gets."""
    f = mockup_files(html_rel)
    spec_p = repo.root / f["spec"]
    if not spec_p.exists():
        return "rejected", f"{f['spec']} was not written"
    if not (repo.root / f["html"]).exists():
        return "rejected", f"{f['html']} is missing -- render it with ui-spec-render.py"
    raw = spec_p.read_text(encoding="utf-8", errors="replace")
    try:
        spec = json.loads(raw)
    except ValueError:
        spec = None
    if not isinstance(spec, dict):
        return "rejected", f"{f['spec']} is not valid JSON"
    if spec.get("questions"):
        return "rejected", (f"{len(spec['questions'])} open question(s) in questions[] -- nobody answers them here: "
                            "decide each one, record it in assumptions[], leave questions[] empty")
    if "[?]" in raw:
        return "rejected", "literal [?] placeholders -- decide the value and record it in assumptions[]"
    rc, js, text = repo.run_script("ui-spec-validator.py", f["html"], "--mode", "approve", timeout=180)
    if not isinstance(js, dict) or not js.get("ok") or not js.get("specHash"):
        return "rejected", "ui-spec-validator --mode approve failed: " + C.short(text, 1200)
    rc, js2, text2 = repo.run_script("ui-review.py", "approve", "--item", f"{f['html']}={js['specHash']}", timeout=300)
    info = dict(f, specHash=js["specHash"], specSha=_sha256(spec_p))
    if rc == 0 and isinstance(js2, dict) and js2.get("ok") and (repo.root / f["png"]).exists():
        info["resolution"] = str(((js2.get("approved") or [{}])[0] or {}).get("resolution") or "")
        return "approved", info
    if "chrome" in (text2 or "").lower():
        repo.git("add", "--", f["spec"], f["html"])
        info.update(png="", approval="", note=C.short(text2, 200))
        return "validated", info
    return "rejected", "ui-review.py approve failed: " + C.short(text2, 1200)


def _norm(path) -> str:
    return str(path or "").replace("\\", "/").lower()


def mockup_evidence(log: Path, spec_rel: str) -> bool:
    """The build session really opened its mockup: a Read of the spec, or a shell command (the validator's
    --mode build run) naming it. Read from the stream log -- the session's own claim never counts."""
    want = _norm(spec_rel)
    name = want.rsplit("/", 1)[-1]
    for obj in _read_stream(log) or []:
        if obj.get("type") != "assistant":
            continue
        for c in (obj.get("message") or {}).get("content") or []:
            if not isinstance(c, dict) or c.get("type") != "tool_use":
                continue
            inp = c.get("input") if isinstance(c.get("input"), dict) else {}
            if str(c.get("name")) == "Read" and _norm(inp.get("file_path")).endswith(want):
                return True
            if str(c.get("name")) in SHELL_TOOLS and name in _norm(inp.get("command")):
                return True
    return False


def ui_kit(repo: Repo) -> dict:
    data = C.read_json(repo.claude_dir / "ui-kit" / "ui-kit.json", {}) or {}
    return data if isinstance(data, dict) else {}


def kit_source(repo: Repo) -> str:
    """The UI kit's template folder (ui-kit.json `_meta.source`, else the profile's `uiTemplatesRoot`)."""
    src = str((ui_kit(repo).get("_meta") or {}).get("source") or "")
    if not src:
        src = str((C.read_json(repo.claude_dir / "project-profile.json", {}) or {}).get("uiTemplatesRoot") or "")
    return src.strip().strip("/")


def _meta_guid(meta: Path) -> str:
    try:
        m = re.search(r"^guid:\s*([0-9a-f]{32})", meta.read_text(encoding="utf-8", errors="replace"), re.M)
    except OSError:
        return ""
    return m.group(1) if m else ""


def template_guids(repo: Repo) -> dict:
    """{kit template name: prefab guid}. The kit's own `path` per template first (EZG names a few templates
    differently from their file: `TextAlreadyAtTheBottom Variant.prefab` -> `TextAlreadyAtTheBottom_Variant`),
    then the `.prefab.meta` files under the kit's folder by file name."""
    out = {}
    src = kit_source(repo)
    root = repo.root / src if src else None
    if root and root.is_dir():
        for meta in root.rglob("*.prefab.meta"):
            g = _meta_guid(meta)
            if g:
                out[meta.name[:-len(".prefab.meta")]] = g
    for name, t in (ui_kit(repo).get("templates") or {}).items():
        if not isinstance(t, dict):
            continue
        cands = []
        p = str(t.get("path") or "")
        if p:
            cands.append(p if p.endswith(".prefab") else p + ".prefab")
            if t.get("prefab"):
                cands.append(str(Path(p).parent / f"{t['prefab']}.prefab"))
        for c in cands:
            g = _meta_guid(repo.root / (c + ".meta"))
            if g:
                out[name] = g
                break
    return out


def base_nested(repo: Repo) -> set:
    """Templates nested inside the base template (screen_template ships title, close, info, body text): a
    Variant inherits them without serializing their guid, so the gate never asks for them."""
    out = set()
    for b in BASE_TEMPLATES:
        out.update((ui_kit(repo).get("templates") or {}).get(b, {}).get("nested") or [])
    return out


def spec_templates(spec: dict, inherited: set | None = None) -> list:
    """Kit templates a spec asks the build to place in the feature content: its elements outside the base
    chrome (a `baseChrome` node, or anything inside a `baseChrome` container), plus the scroll / section templates
    its container flags stand for (new-ui guide §3d). Base-owned chrome and templates the base nests are skipped."""
    containers = [c for c in spec.get("containers") or [] if isinstance(c, dict)]
    chrome = {c.get("id") for c in containers if c.get("baseChrome")}
    grew = True
    while grew:
        grew = False
        for c in containers:
            if c.get("id") not in chrome and c.get("parent") in chrome:
                chrome.add(c.get("id"))
                grew = True
    skip = set(BASE_CHROME_TEMPLATES) | set(inherited or ())
    want = []
    for e in spec.get("elements") or []:
        if isinstance(e, dict) and not e.get("baseChrome") and e.get("parent") not in chrome \
                and isinstance(e.get("template"), str) and e["template"] not in skip:
            want.append(e["template"])
    for c in containers:
        if c.get("id") in chrome:
            continue
        scroll = str(c.get("scroll") or "")
        if scroll in ("vertical", "horizontal"):
            want.append(SCROLL_TEMPLATE)
        elif scroll == "loop":
            want.append(LOOP_TEMPLATE)
        if c.get("section"):
            want.append(SECTION_TEMPLATE)
    return list(dict.fromkeys(want))


def template_problems(repo: Repo, spec_rel: str, changed: list) -> list:
    """Deterministic check that the built prefab(s) follow the mockup: the screen prefab is a Variant of
    screen_template and references every kit template the spec places (its guid appears in a prefab of the
    change: a nested instance, or a serialized field the code spawns it from)."""
    guids = template_guids(repo)
    if not guids:
        return []  # no kit on disk: nothing to compare against
    try:
        spec = json.loads((repo.root / spec_rel).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        spec = None
    if not isinstance(spec, dict):
        return [f"the mockup spec {spec_rel} is gone or not JSON -- never edit or delete it"]
    tdir = _norm(kit_source(repo)) + "/"
    prefabs = [p for p in changed if p.lower().endswith(".prefab") and not _norm(p).startswith(tdir)
               and (repo.root / p).exists()]
    if not prefabs:
        return ["no screen prefab in the change -- build the screen as a Prefab Variant of screen_template "
                "(new-ui guide §2) and save it"]
    seen = set()
    for p in prefabs:
        seen.update(GUID_RE.findall((repo.root / p).read_text(encoding="utf-8", errors="replace")))
    out = []
    base = [guids[b] for b in BASE_TEMPLATES if guids.get(b)]
    if base and not any(g in seen for g in base):
        out.append("the screen prefab is not a Prefab Variant of screen_template (new-ui guide §2: instantiate the "
                   "base template, then save it as a Variant -- never a fresh Canvas or a plain copy)")
    missing = [t for t in spec_templates(spec, base_nested(repo)) if t in guids and guids[t] not in seen]
    if missing:
        out.append(f"the mockup places kit templates the built prefab never references: {', '.join(missing)} -- "
                   "instance them from the UI kit where the spec puts them (or reference them in the serialized "
                   "field the code spawns them from); never rebuild a template's look with a raw Image / Text")
    return out


# --------------------------------------------------------------------------- evidence
def _parse_marker(run, regex, marker: str) -> dict:
    text = run.result_text or "\n".join(run.texts)
    found = None
    for m in regex.finditer(text or ""):
        found = m.group("body")
    if not found:
        return {}
    obj = C.first_json(found)
    if obj is None:
        # the JSON may run past the line end: try up to the last brace of the message
        tail = text[text.rfind(marker) + len(marker):]
        obj = C.first_json(tail)
    return obj if isinstance(obj, dict) else {}


def parse_exec_result(run) -> dict:
    return _parse_marker(run, RESULT_RE, "CAMPAIGN_SIMPLE_RESULT:")


def parse_mockup_result(run) -> dict:
    return _parse_marker(run, MOCKUP_RESULT_RE, "CAMPAIGN_SIMPLE_MOCKUP_RESULT:")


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


def created_by(repo: Repo, path: str, tid: str, title: str = "") -> bool:
    """The file was added by this very task's commit (`+ Feat: <tid> <title>`, any tag of commit_message, or the
    legacy `CampaignSimple: <tid> <title>`) or is not committed yet. An earlier run that reused the id (before ids
    were global) wrote it under another title."""
    out = repo.git_out("log", "--diff-filter=A", "--format=%s", "--", path)
    if not out:
        return True
    first = out.splitlines()[-1].strip()
    m = COMMIT_ID_RE.match(first)
    return bool(m) and m.group(1) == tid and \
        " ".join(first[m.end():].split()) == " ".join(str(title or "").split())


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
        elif m and m.group(1) == tid and code in ("M", "D") and not created_by(repo, path, tid, task.get("title", "")):
            problems.append(f"{path}: an earlier run's task {tid} wrote this test (same id, other commit) -- it pins "
                            "that task's criteria; name this task's tests after its own id only")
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
                    if not literal_in(text, s["expect"]) or (callee(s["call"]) and callee(s["call"]) not in text)]
            if miss:
                problems.append(f"the task's tests ({', '.join(own)}) do not assert every spec -- missing the expected "
                                "literal or the name called: " + "; ".join(miss))
    return problems


# --------------------------------------------------------------------------- requirement report (P5)
# EZG follow-ups: `need localize: <key> = <English> / <Vietnamese>`, `need art: …`, `need model: …` (what a lean
# session cannot do -- no ezg / ezg-3d MCP, no image model), plus `need owner|audio|sfx: …`.
FOLLOWUP_RE = re.compile(r"need (?:localize|art|model|owner|audio|sfx)\s*:\s*[^;\n]+", re.I)


def requirement_report(repo: Repo, task: dict, result: dict, ledger: dict, changed: list) -> tuple:
    """({tag: (state, evidence, cause)}, problems). The executor reports every req of the task:
    done + an existing `path:line` -> built; partial / deferred / no evidence / not reported -> partial;
    needs_owner + a `need <kind>: <what>` line -> blocked (everything this session can build is built, the rest
    needs a tool or a person it does not have: the req waits for that follow-up instead of being planned again).
    No report at all, or a summary that defers work while every req says done -> the attempt is rejected."""
    want = list(task.get("covers") or []) + list(task.get("covers_data") or [])
    reqs = result.get("requirements") if isinstance(result.get("requirements"), dict) else {}
    report, problems = {}, []
    for tg in want:
        r = reqs.get(tg) if isinstance(reqs.get(tg), dict) else None
        if r is None:
            report[tg] = ("partial", "", "the executor did not report this req")
            continue
        st = str(r.get("state") or "").strip().lower()
        ev = str(r.get("evidence") or "").strip().strip("`")
        if st == "done":
            if L.evidence_ok(repo.root, ev):
                report[tg] = ("built", ev, "")
            else:
                report[tg] = ("partial", ev, f"evidence {ev or '(none)'} is not an existing path:line")
        elif st in ("partial", "deferred"):
            report[tg] = ("partial", ev, f"{st}: {C.short(r.get('why') or 'no reason given', 300)}")
        elif st == "needs_owner":
            need = FOLLOWUP_RE.search(f"{r.get('need') or ''}\n{r.get('why') or ''}")
            if need:
                report[tg] = ("blocked", ev, C.short(" ".join(need.group(0).split()), 300))
            else:
                report[tg] = ("partial", ev, "needs_owner without a `need art|model|localize|owner|audio|sfx: <what>` "
                                             f"line: {C.short(r.get('why') or 'no reason given', 200)}")
        else:
            report[tg] = ("partial", ev, f"unknown state {st!r}")
    if want and not reqs:
        problems.append(("REQS_UNREPORTED", "the result line has no `requirements` map -- report every req of the task "
                                            "({\"R…\": {\"state\": \"done|partial|deferred|needs_owner\", \"evidence\": \"path:line\", "
                                            "\"why\": \"…\"}})"))
    text = f"{result.get('summary') or ''} {result.get('notes') or ''}"
    defer = [x for x in re.split(r"(?<=[.;])\s+", text) if DEFERRAL_RE.search(x) and not ART_RE.search(x)]
    if defer and report and all(v[0] == "built" for v in report.values()):
        problems.append(("DEFERRAL_UNDECLARED", "the summary / notes defer work ("
                         + "; ".join(C.short(x, 120) for x in defer[:3]) + ") while every req is reported done -- "
                         "finish it, or report the reqs it leaves as `deferred` with the reason"))
    return report, problems


def followups_of(result: dict, task_id: str) -> list:
    items = [str(x) for x in result.get("followups") or [] if str(x).strip()] if isinstance(result.get("followups"), list) else []
    items += [m.group(0) for m in FOLLOWUP_RE.finditer(str(result.get("notes") or ""))]
    return list(dict.fromkeys(C.short(x, 300) for x in items))


def add_followups(ledger: dict, items: list, task_id: str) -> int:
    fus = ledger.setdefault("followups", [])
    known = {(f.get("task"), f.get("text")) for f in fus}
    n = max([int(f.get("n") or 0) for f in fus] or [0])
    added = 0
    for text in items:
        if (task_id, text) in known:
            continue
        n += 1
        fus.append({"n": n, "task": task_id, "text": text, "status": "open", "at": C.iso()})
        added += 1
    return added


def release_blocked(ledger: dict) -> int:
    """Reqs that waited for a follow-up (`blocked_on`) whose follow-up is closed now: back to the adopt check
    (deterministic checks, then a conformance session) -> verified, or partial / pending for the planner."""
    still = {f.get("text") for f in L.open_followups(ledger)}
    n = 0
    for q in L.contract_reqs(ledger):
        if q.get("status") == "awaiting_owner" and q.get("blocked_on") and q["blocked_on"] not in still:
            q.update(status="partial", conform="adopt", partial_count=0,
                     cause=C.short(f"follow-up closed ({q['blocked_on']}) -- check what is there now", 400))
            q.pop("blocked_on", None)
            n += 1
    if n:
        ledger.pop("adopt_p20", None)
        ledger["final_clean"] = ""
    return n


def source_index(repo: Repo) -> L.SourceIndex:
    return L.SourceIndex(repo.root, repo.source_root(), repo.tests_rel())


PARTIAL_LIMIT = 4  # a req planned again this many times and still partial stops the run (no endless loop)


def mark_partial(q: dict, cause: str) -> None:
    q.update(status="partial", cause=C.short(cause, 400))
    q["partial_count"] = int(q.get("partial_count") or 0) + 1
    q.pop("conform", None)


def apply_p20(q: dict, verdict: str, ev: str, cause: str, repo: Repo, conformance_on: bool) -> str:
    """Apply a deterministic verdict to a built req; returns the bucket it landed in. A deterministic
    `partial` counts once: when the req comes back built again the conformance model judges it (a check
    that cannot see the implementation never loops a req forever)."""
    q.pop("conform", None)
    if verdict == "partial" and int(q.get("p20_fails") or 0) >= 1:
        verdict, cause = ("model", f"deterministic check still says: {cause}") if conformance_on else ("model", cause)
    if verdict == "partial":
        q["p20_fails"] = int(q.get("p20_fails") or 0) + 1
    if verdict == "verified":
        q.update(status="verified", evidence=ev or q.get("evidence"), verified_by="P20", verified_at=C.iso())
        q["evidence_sha"] = L.file_sha(repo.root, L.evidence_path(q["evidence"]))
        q.pop("cause", None)
        return "verified"
    if verdict == "partial":
        mark_partial(q, cause)
        return "partial"
    q["status"] = "built"
    if cause:
        q["p20_cause"] = cause
    if verdict == "wait":
        q["conform"] = "wait"
        return "wait"
    if conformance_on:
        q["conform"] = "due"
    return "model"


# --------------------------------------------------------------------------- conformance output (P6)
def conform_batches(reqs: list, size: int) -> list:
    """Batches of at most `size` reqs, whole groups kept together where they fit."""
    groups = {}
    for q in reqs:
        groups.setdefault(L.group_of(q), []).append(q)
    out, cur = [], []
    for g, items in groups.items():
        while items:
            room = size - len(cur)
            if room <= 0:
                out.append(cur)
                cur, room = [], size
            cur += items[:room]
            items = items[room:]
    if cur:
        out.append(cur)
    return out


def validate_conform(repo: Repo, data, tags: list, mode: str) -> list:
    if not isinstance(data, dict) or not isinstance(data.get("results"), dict):
        return ['the file is not a JSON object {"results": {"R…": {"state", "evidence", "cause"}}}']
    errs, res = [], data["results"]
    for tg in tags:
        r = res.get(tg)
        if not isinstance(r, dict):
            errs.append(f"{tg}: missing -- judge every req of the batch")
            continue
        st = r.get("state")
        if st not in L.CONFORM_STATES:
            errs.append(f"{tg}.state: one of {', '.join(L.CONFORM_STATES)}")
        elif st == "verified" and not L.evidence_ok(repo.root, r.get("evidence")):
            errs.append(f"{tg}.evidence: {r.get('evidence')!r} is not an existing path:line -- cite the line that "
                        "implements it, or judge it partial")
        elif st in ("partial", "pending") and not str(r.get("cause") or "").strip():
            errs.append(f"{tg}.cause: say what is missing or different")
    for tg in res:
        if tg not in tags:
            errs.append(f"{tg}: not in this batch -- judge only the reqs listed")
    und = data.get("undeclared_deviations", [])
    if not isinstance(und, list) or not all(isinstance(x, dict) and isinstance(x.get("tags"), list) for x in und):
        errs.append('undeclared_deviations: a list of {"decision": "D03", "tags": ["R…"], "why": "…"} ([] when none)')
    return errs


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


def report_commit_message(label: str) -> str:
    """The coverage report commit (GDD-Coverage.md + requirements.json, never inside a task): tag `AI` -- output
    of the agent tooling, not game code."""
    return f"* AI: campaign-simple ledger {label}"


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
            + " · preflight · ledger (P20 checks" \
            + (f" + conformance {self.cfg['conformance']['model']}/{self.cfg['conformance']['effort']})"
               if self.cfg["conformance"]["enabled"] else ", conformance OFF)") \
            + (f" · new-ui: mockup ({self.cfg['mockup']['model']}) + screen_template gate"
               if self.cfg["mockup"]["enabled"] else "")
        self.say(f"Campaign-simple {VERSION} -- {self.repo.root.name} ({self.repo.root})")
        self.say(f"plan: {p['model']} / effort {p['effort']} · execute: XS/S {e['smallModel']}, M/L + retries "
                 f"{e['largeModel']} / effort {e['effort']} · {ctx}")
        self.say(f"gates: {gates}")
        self.say(f"log: {self.repo.rel(self.log_path)} · stop: close this window, Ctrl+C, or `campaign-simple.py stop`")
        tasks, plan = load_tasks(self.repo), load_plan(self.repo)
        ledger = load_ledger(self.repo)
        kind, task, reason = decide(tasks, plan, ledger, self.conf()) if ledger else \
            ("EXTRACT", None, "the GDD becomes the requirement ledger first" + (
                " (adopt: the existing tasks' code is checked against it)" if tasks else ""))
        c = counts(tasks)
        lc = L.counts_by_state(ledger) if ledger else {}
        self.event("STARTED", f"controller {self.run_id} started (pid {os.getpid()})\n"
                              f"Plan {p['model']}/{p['effort']} · execute XS/S {e['smallModel']}, M/L + retries "
                              f"{e['largeModel']} / {e['effort']} · {ctx}\n"
                              f"Gates: {gates}\n"
                              f"Progress: {c['done']}/{len(tasks)} task(s) done, {c['parked']} parked, "
                              f"{(plan or {}).get('rounds', 0)} planning round(s)"
                              + (f", ledger {lc.get('verified', 0)} verified / {lc.get('pending', 0) + lc.get('partial', 0)} "
                                 f"open of {sum(v for k, v in lc.items() if k != 'removed')} req(s)" if ledger else "")
                              + f"\nNext: {kind} -- {reason}\nCost so far: {self.cost_line()}",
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
            if code == EXIT_DONE and self.state.get("outcome") == L.OUTCOME_OWNER:
                status = "done_with_owner_items"
            self.state.set(status=status, ended_at=C.iso(), pid=None)
            self.lease.release()
            if self.log_file:
                self.log_file.close()
        return code

    def conf(self) -> dict:
        return {"enabled": bool(self.cfg["conformance"]["enabled"]), "maxCycles": int(self.cfg["conformance"]["maxCycles"])}

    def ledger_now(self, plan: dict | None, tasks: list) -> dict | None:
        """The ledger refreshed from the GDD (extract + merge): every start and before each PLAN. A project
        that ran an earlier campaign-simple (tasks, no ledger) is adopted: every req is checked against the
        code before planning (P16). None = the GDD cannot be extracted (stuck reason in state)."""
        first = load_ledger(self.repo) is None
        ledger, errors, warnings, notes = refresh_ledger(self.repo, self.cfg, plan)
        if errors:
            self.state.set(extract_errors=errors[:50])
            return None
        self.state.set(extract_errors=None)
        if plan is not None and notes != (plan.get("notes") or []):
            plan["notes"] = notes
            save_plan(self.repo, plan)
        if first:
            for w in warnings[:10]:
                self.say(f"  ledger: {w}")
        if needs_adopt(ledger, tasks):
            if plan is not None:
                numbered = number_decisions(plan.get("notes") or [])
                if numbered != (plan.get("notes") or []):
                    plan["notes"] = numbered
                    save_plan(self.repo, plan)
            n = 0
            for q in L.contract_reqs(ledger):
                if q.get("status") == "pending" and (q["class"] in L.COVER_CLASSES + (L.DATA, L.CONSTRAINT)):
                    q["conform"] = "adopt"
                    n += 1
            ledger["adopted"] = C.iso()
            save_ledger(self.repo, ledger)
            self.event("ADOPT", f"adopt: {n} req(s) of the GDD are checked against the code the earlier tasks built "
                                "(deterministic checks first, then read-only conformance sessions) before planning")
        return ledger

    def loop(self) -> int:
        refreshed = False
        while True:
            self.set_context(self.title(), "campaign")
            mode = self.stop_request()
            if mode:
                self.event("STOPPED", f"stopped on request ({mode}) · {self.progress()} task(s) done · "
                                      f"{self.cost_line()}", "CAMPAIGN_STOPPED")
                return EXIT_STOPPED
            tasks, plan = load_tasks(self.repo), load_plan(self.repo)
            ledger = load_ledger(self.repo)
            if ledger is None or not refreshed:
                ledger = self.ledger_now(plan, tasks)
                refreshed = True
                if ledger is None:
                    errs = self.state.get("extract_errors") or []
                    return self.stuck(f"the GDD cannot be extracted ({len(errs)} problem(s)): "
                                      + "; ".join(C.short(e, 200) for e in errs[:6])
                                      + " -- fix the GDD or the config (`campaign-simple.py extract --dry-run` lists "
                                        "them), then /campaign-simple")
            kind, task, reason = decide(tasks, plan, ledger, self.conf())
            self.lease.update(step=kind, task=(task or {}).get("id"), reason=reason, at=C.iso())
            self.state.set(step=kind, step_reason=reason)
            self.say(f"STEP  {kind} -- {reason}")
            if kind in ("PLAN", "DONE"):
                self.round_done(tasks, plan, ledger)
            if kind == "EXECUTE":
                code = self.execute(task["id"])
            elif kind == "PLAN":
                fresh = self.ledger_now(plan, tasks)  # the GDD may have changed since the last round
                if fresh is None:
                    refreshed = False
                    continue
                code = self.plan(plan, tasks, fresh)
            elif kind == "CONFORM":
                code = self.conform(ledger, tasks, plan)
            elif kind == "STUCK":
                hint = (" -- `/campaign-simple` again retries the parked tasks with a fresh budget (`status` shows why "
                        "each was parked)") if "parked" in reason or "blocked" in reason else \
                    " -- read GDD-Coverage.md (Still open), fix the cause, then /campaign-simple"
                return self.stuck(reason + hint)
            else:
                return self.finish(tasks, plan, ledger, reason)
            if code is not None:
                return code

    def finish(self, tasks: list, plan: dict | None, ledger: dict, reason: str) -> int:
        """DONE / DONE_WITH_OWNER_ITEMS: retire scan (P13), empty config fields (P11), final report commit."""
        idx = source_index(self.repo)
        touched = set()
        out = self.repo.git_out("log", "--name-only", "--format=", "--extended-regexp", f"--grep={COMMIT_GREP}") or ""
        for line in out.splitlines():
            if line.strip():
                touched.add(line.strip())
        froot = str((C.read_json(self.repo.claude_dir / "project-profile.json", {}) or {}).get("featuresRoot")
                    or f"{self.repo.source_root()}/Features")
        ledger["retire"] = L.retire_scan(self.repo.root, froot, touched, idx)
        ledger["owner_inputs"] = L.gaps_for_gdd(L.config_asset_gaps(self.repo.root), gdd_corpus(self.repo, ledger))
        save_ledger(self.repo, ledger)
        res, _ = L.outcome(ledger, self.conf()["enabled"])
        res = res or L.OUTCOME_DONE
        self.commit_report(ledger, "done")
        done = [t for t in tasks if t.get("status") == "done"]
        avg = sum(float(t.get("cost_usd") or 0) for t in done) / len(done) if done else 0
        c = L.counts_by_state(ledger)
        rd = self.repo.rel(report_dir(self.repo, self.cfg))
        lines = [reason, f"Ledger: {c['verified']} verified · {c['duplicate']} duplicate · {c['na_gdd']} na_gdd"
                 + (f" · {c['built']} built (conformance off)" if c.get("built") else "")]
        if res == L.OUTCOME_OWNER:
            lines.append(f"Owner items: {c['awaiting_owner']} awaiting_owner (approve / reject Decisions, or finish the follow-up they wait for), "
                         f"{c['external_dependency']} external_dependency (values to give), {c['owner_deferred']} "
                         f"owner_deferred (ledger.include), {c['deviated']} deviated, "
                         f"{len(L.open_followups(ledger))} follow-up(s), {len(ledger.get('owner_inputs') or [])} empty "
                         f"config field(s) -- see {rd}/GDD-Coverage.md")
        live = [r for r in ledger.get("retire") or [] if r["status"] == "reachable"]
        if live:
            lines.append(f"Template folders no task touched, still referenced: {', '.join(r['folder'] for r in live[:6])}"
                         + (f" +{len(live) - 6}" if len(live) > 6 else ""))
        lines.append(f"{len(done)} task(s) in {(plan or {}).get('rounds', 0)} planning round(s) · cost {self.cost_line()}"
                     + (f" · avg ${avg:.2f} per task" if done else ""))
        self.state.set(outcome=res)
        self.event("DONE", "\n".join(lines), None)
        self.notify("CAMPAIGN_DONE", "\n".join(lines),
                    title="✅ Campaign-simple Complete" + (" — owner items" if res == L.OUTCOME_OWNER else ""),
                    description=("Every GDD req is verified in the code (or a checked duplicate / not-at-launch)."
                                 if res == L.OUTCOME_DONE else
                                 "Every GDD req is in a final state; some need the owner (listed below and in "
                                 "GDD-Coverage.md)."))
        return EXIT_DONE

    def round_done(self, tasks: list, plan: dict | None, ledger: dict | None = None) -> None:
        """CAMPAIGN_PHASE_DONE once per planning round, when none of its tasks is pending or running any more:
        P12 wiring scan of the round's commits, the coverage report committed, the state backed up."""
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
        self.state.set(round_done_sent=r)
        extra = ""
        if ledger is not None:
            unwired = self.wiring_scan(commits, r, ledger)
            if unwired:
                extra += "\nUnwired (declared, nothing references it outside Tests): " + ", ".join(
                    f"{u['symbol']} ({u['file'].rsplit('/', 1)[-1]})" for u in unwired[:8]) + \
                    (f" +{len(unwired) - 8}" if len(unwired) > 8 else "") + \
                    (" -- their reqs went partial" if self.cfg["wiring"]["enforce"] else " (report only)")
            c = L.counts_by_state(ledger)
            extra += (f"\nLedger: {c['verified']} verified · {c['built']} built · {c['partial']} partial · "
                      f"{c['pending']} pending · {c['planned']} planned")
            self.commit_report(ledger, f"round {r}")
            self.backup()
        pending = sum(1 for s in (plan or {}).get("sections") or [] if s.get("status") == "pending")
        self.event("ROUND_DONE", f"round {r}: {len(done)}/{len(mine)} task(s) done"
                                 + (f", parked {', '.join(t['id'] for t in parked)}" if parked else "")
                                 + (f" · commits {commits[0]}..{commits[-1]}" if commits else "")
                                 + f" · round cost ${usd:.2f}"
                                 + (f"\n{pending} GDD section(s) still pending" if ledger is None else "")
                                 + extra, "CAMPAIGN_PHASE_DONE")

    def wiring_scan(self, commits: list, round_no: int, ledger: dict) -> list:
        """P12 at the end of a round: public symbols / EventName ids the round added that nothing references."""
        if not commits:
            return []
        first, last = commits[0], commits[-1]
        base = self.repo.git_out("rev-parse", f"{first}^") or first
        diff = self.repo.git("diff", "-U0", base, last, "--", "*.cs", timeout=300).stdout or ""
        idx = source_index(self.repo)
        found = L.unwired_symbols(diff, idx, self.repo.tests_rel() + "/")
        rows = [{"symbol": n, "file": f, "round": round_no} for n, f in found]
        ledger["unwired"] = [u for u in ledger.get("unwired") or [] if u.get("round") != round_no] + rows
        if self.cfg["wiring"]["enforce"] and rows:
            files = {u["file"] for u in rows}
            for q in L.contract_reqs(ledger):
                if q.get("kind") in ("rule", "param", "event_emit", "event_listen", "save_field") and \
                        L.evidence_path(q.get("evidence")) in files and q.get("status") in ("built", "verified"):
                    mark_partial(q, "declared, no consumer (P12): wire it where the game reads it")
        save_ledger(self.repo, ledger)
        return rows

    def commit_report(self, ledger: dict, label: str) -> str:
        """<reportDir>/GDD-Coverage.md + requirements.json, committed on their own (never inside a task)."""
        rd = report_dir(self.repo, self.cfg)
        rd.mkdir(parents=True, exist_ok=True)
        cov, req = rd / "GDD-Coverage.md", rd / "requirements.json"
        plan = load_plan(self.repo) or {}
        cov.write_text(L.render_coverage(ledger, {"at": C.iso(), "round": plan.get("rounds", 0),
                                                  "conformance_on": self.conf()["enabled"]}), encoding="utf-8")
        C.write_json(req, L.compact_reqs(ledger))
        paths = [self.repo.rel(cov), self.repo.rel(req)]
        if not self.repo.git_out("status", "--porcelain", "--", *paths):
            return ""
        stage_paths(self.repo, paths)
        r = self.repo.git("commit", "-m", report_commit_message(label))
        if r.returncode != 0:
            self.say(f"  coverage report not committed: {C.short(r.stdout + r.stderr, 300)}")
            self.repo.git("reset", "-q")
            return ""
        sha = self.repo.git_out("rev-parse", "--short", "HEAD") or ""
        self.push()
        return sha

    def backup(self) -> None:
        try:
            ok, msg = backup_push(self.repo, self.cfg)
            if not ok and msg:
                self.say(f"  state backup: {msg}")
        except Exception as exc:  # a backup never stops the campaign
            self.say(f"  state backup failed: {exc}")

    def apply_task_ledger(self, task: dict, report: dict, result: dict) -> str:
        """After a task commit: its reqs built / partial (P5), deterministic checks (P20), Decisions that
        deviate -> awaiting_owner (P10), follow-ups (P7). Returns the notice line."""
        ledger = load_ledger(self.repo)
        if ledger is None:
            return ""
        tagged = by_tag(ledger)
        idx = source_index(self.repo)
        pmap = result.get("param_map") if isinstance(result.get("param_map"), dict) else {}
        on = self.conf()["enabled"]
        n = {"verified": 0, "model": 0, "wait": 0, "partial": 0, "owner": 0, "blocked": 0}
        needs = []
        for tg, (st, ev, cause) in report.items():
            q = tagged.get(tg)
            if q is None:
                continue
            q["tasks"] = list(dict.fromkeys((q.get("tasks") or []) + [task["id"]]))
            q["evidence"] = ev
            q.pop("p20_cause", None)
            if st == "blocked":
                # the session built what it could; the rest is a follow-up -> an owner item, not planned again
                q.update(status="awaiting_owner", blocked_on=cause, cause=C.short(f"waits for the follow-up: {cause}", 400))
                q.pop("conform", None)
                needs.append(cause)
                n["blocked"] += 1
                continue
            if st != "built":
                mark_partial(q, cause)
                n["partial"] += 1
                continue
            if q.get("deviates"):
                q.update(status="awaiting_owner")
                q.pop("conform", None)
                n["owner"] += 1
                continue
            verdict, pev, pcause = L.check_req(q, idx, ledger, [L.evidence_path(ev)], pmap)
            n[apply_p20(q, verdict, pev, pcause, self.repo, on)] += 1
        fus = list(dict.fromkeys(needs + followups_of(result, task["id"])))
        added = add_followups(ledger, fus, task["id"])
        ledger["final_clean"] = ""
        save_ledger(self.repo, ledger)
        built = sum(n.values()) - n["partial"] - n["blocked"]
        bits = [f"Reqs: {built}/{len(report)} built"]
        if n["verified"]:
            bits.append(f"{n['verified']} verified by the deterministic checks")
        if n["model"] or n["wait"]:
            bits.append(f"{n['model'] + n['wait']} to conformance" if on else f"{n['model']} unverified (conformance off)")
        if n["partial"]:
            bits.append(f"{n['partial']} partial (back to the planner)")
        if n["owner"]:
            bits.append(f"{n['owner']} awaiting the owner (Decision deviates)")
        if n["blocked"]:
            bits.append(f"{n['blocked']} waiting for a follow-up (owner item, not planned again)")
        if added:
            bits.append(f"{added} follow-up(s)")
        return " · ".join(bits)

    def conform(self, ledger: dict, tasks: list, plan: dict | None) -> int | None:
        """One step of layer 3: the deterministic checks first (0 tokens), then ONE read-only conformance session
        over at most conformance.batchReqs reqs (resumable: the loop comes back for the next batch). The final
        pass first queues what is left unverified, changed evidence, anti-goals and the Decisions."""
        cc = self.cfg["conformance"]
        reqs = L.contract_reqs(ledger)
        due = [q for q in reqs if q.get("conform") in ("due", "adopt")]
        idx = source_index(self.repo)
        if not due:
            # final pass: queue its targets
            targets = []
            for q in reqs:
                st = q.get("status")
                if q.get("conform") == "wait" or st == "built":
                    targets.append(q)
                elif q["class"] == L.CONSTRAINT and st == "pending":
                    targets.append(q)
                elif st == "verified" and q.get("evidence") and q.get("evidence_sha") and \
                        L.file_sha(self.repo.root, L.evidence_path(q["evidence"])) != q["evidence_sha"]:
                    targets.append(q)
            ledger["final_run"] = {"started": C.iso(), "failures": 0, "decisions": True}
            for q in targets:
                if q["class"] != L.CONSTRAINT:
                    verdict, pev, pcause = L.check_req(q, idx, ledger, [L.evidence_path(q.get("evidence"))], {})
                    if verdict in ("verified", "partial"):
                        if verdict == "partial":
                            ledger["final_run"]["failures"] += 1
                        apply_p20(q, verdict, pev, pcause, self.repo, True)
                        continue
                    if q.get("status") == "verified":
                        q["status"] = "built"
                q["conform"] = "due"
            if not any(q.get("conform") == "due" for q in reqs) and self.decision_notes(plan):
                # the Decision check rides with a batch: the anti-goals get one more look with it
                for q in reqs:
                    if q["class"] == L.CONSTRAINT and q.get("status") in ("verified", "pending"):
                        q["conform"] = "due"
            save_ledger(self.repo, ledger)
            due = [q for q in reqs if q.get("conform") == "due"]
            if not due:
                return self.close_final(ledger)
        mode = "adopt" if any(q.get("conform") == "adopt" for q in due) else (
            "final" if ledger.get("final_run") else "incremental")
        if mode == "adopt" and not ledger.get("adopt_p20"):
            n = {"verified": 0, "partial": 0, "model": 0, "wait": 0}
            for q in due:
                if q["class"] == L.CONSTRAINT:
                    continue
                verdict, pev, pcause = L.check_req(q, idx, ledger, [], {})
                if verdict == "verified":
                    apply_p20(q, verdict, pev, pcause, self.repo, True)
                    n["verified"] += 1
                elif pcause:
                    q["p20_cause"] = pcause
            ledger["adopt_p20"] = C.iso()
            save_ledger(self.repo, ledger)
            self.event("ADOPT_P20", f"adopt: {n['verified']} req(s) verified by the deterministic checks; "
                                    f"{sum(1 for q in due if q.get('conform') == 'adopt')} go to conformance sessions")
            due = [q for q in due if q.get("conform") == "adopt"]
            if not due:
                return None
        batch = conform_batches(due, int(cc["batchReqs"]))[0]
        tags = [q["tag"] for q in batch]
        run_state = ledger.get("conform_run") or {}
        if run_state.get("tags") != tags:
            run_state = {"tags": tags, "attempts": 0, "errors": None, "n": int(run_state.get("n") or 0) + 1}
        out = self.repo.logs / "conform" / f"batch-{int(run_state['n']):03d}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        ledger["conform_run"] = dict(run_state, mode=mode, out=self.repo.rel(out))
        save_ledger(self.repo, ledger)
        self.set_context(f"Conformance batch {run_state['n']} ({mode})", "plan")
        prompt = build_conform_prompt(self.repo, self.cfg, batch, mode, out, ledger, tasks, plan)
        if run_state.get("errors"):
            prompt += "\n### Your previous output failed validation -- fix these:\n" + "\n".join(
                f"- {e}" for e in run_state["errors"][:40]) + "\n"
        if mode == "final" and ledger.get("final_run", {}).get("decisions"):
            prompt += ("\n### Decisions check (final pass)\nCompare EVERY Decision above with the reqs of the same "
                       "subject in this batch and the GDD: a Decision that replaces what the GDD states without "
                       "`[deviates: …]` goes in `undeclared_deviations`.\n")
        pre = dirty_snapshot(self.repo)
        head = self.repo.head()
        run = self.claude(prompt, cc["model"], cc["effort"], f"conform-{int(run_state['n']):03d}",
                          int(cc["inactivityMinutes"]) * 60, int(cc["hardTimeoutMinutes"]) * 60)
        if run is None or run.stopped:
            return None
        self.add_cost("conformance", run)
        # read-only session: whatever it changed goes back
        if head and self.repo.head() != head:
            self.repo.git("reset", "--soft", head)
        stray = task_scope(self.repo, pre, True)["paths"]
        if stray:
            revert_paths(self.repo, [p for p in stray if not p.startswith("logs/")])
            self.say(f"  conformance session changed {len(stray)} file(s) -- put back: {', '.join(stray[:5])}")
        ledger = load_ledger(self.repo) or ledger
        data = C.read_json(out, None)
        errs = validate_conform(self.repo, data, tags, mode) if data is not None else \
            [f"{self.repo.rel(out)} was not written or is not valid JSON"]
        if errs:
            run_state["attempts"] = int(run_state.get("attempts") or 0) + 1
            run_state["errors"] = errs
            ledger["conform_run"] = dict(run_state, mode=mode, out=self.repo.rel(out))
            save_ledger(self.repo, ledger)
            if run_state["attempts"] >= int(cc["maxAttempts"]):
                return self.stuck(f"conformance batch {run_state['n']} output rejected {run_state['attempts']} time(s): "
                                  f"{C.short('; '.join(errs), 400)} (log {self.repo.rel(run.log)})")
            self.event("CONFORM_RETRY", f"conformance batch {run_state['n']} output rejected ({len(errs)} problem(s)) -- "
                                        "running it again", errors=errs[:20])
            return None
        self.apply_conformance(ledger, batch, data, mode)
        ledger["conform_run"] = {"n": run_state["n"]}
        save_ledger(self.repo, ledger)
        left = [q for q in L.contract_reqs(ledger) if q.get("conform") in ("due", "adopt")]
        if not left and ledger.get("final_run"):
            return self.close_final(ledger)
        return None

    def decision_notes(self, plan: dict | None) -> list:
        return [n for n in (plan or {}).get("notes") or [] if L.parse_decision(n)]

    def apply_conformance(self, ledger: dict, batch: list, data: dict, mode: str) -> None:
        tagged = by_tag(ledger)
        res = data.get("results") or {}
        n = {"verified": 0, "partial": 0, "pending": 0, "owner": 0}
        final = mode == "final"
        for q0 in batch:
            q = tagged.get(q0["tag"])
            if q is None:
                continue
            r = res.get(q["tag"]) or {}
            st = r.get("state")
            q.pop("conform", None)
            q["conformance"] = {"state": st, "at": C.iso(), "cause": C.short(r.get("cause") or "", 300)}
            if st == "verified" and L.evidence_ok(self.repo.root, r.get("evidence")):
                if q.get("deviates") and q.get("decision"):
                    q.update(status="awaiting_owner")
                    n["owner"] += 1
                    continue
                q.update(status="verified", evidence=str(r.get("evidence")).strip(), verified_by="conformance",
                         verified_at=C.iso())
                q["evidence_sha"] = L.file_sha(self.repo.root, L.evidence_path(q["evidence"]))
                q.pop("cause", None)
                n["verified"] += 1
                continue
            dec = str(r.get("decision") or "").strip().upper()
            if mode == "adopt" and dec and re.match(r"^D\d{2,3}$", dec):
                q.update(status="awaiting_owner", decision=dec, deviates=True,
                         cause=C.short(r.get("cause") or "", 300))
                n["owner"] += 1
                continue
            if mode == "adopt" and st == "pending":
                q.update(status="pending", cause=C.short(r.get("cause") or "not in the code", 300))
                n["pending"] += 1
                continue
            mark_partial(q, r.get("cause") or "conformance: not found in the code")
            n["partial"] += 1
            if final:
                ledger.setdefault("final_run", {})["failures"] = int(ledger["final_run"].get("failures") or 0) + 1
        for u in data.get("undeclared_deviations") or []:
            for tg in u.get("tags") or []:
                q = tagged.get(tg)
                if q is not None and q.get("status") not in ("awaiting_owner", "deviated"):
                    mark_partial(q, f"Decision {u.get('decision') or '?'} replaces what the GDD states without "
                                    f"[deviates]: {C.short(u.get('why') or '', 200)} -- build the GDD value, or tag the "
                                    "Decision deviates")
                    if final:
                        ledger.setdefault("final_run", {})["failures"] = int(ledger["final_run"].get("failures") or 0) + 1
        if ledger.get("final_run"):
            ledger["final_run"]["decisions"] = False
        self.event("CONFORMED", f"conformance ({mode}): {n['verified']} verified, {n['partial']} partial, "
                                f"{n['pending']} not in the code, {n['owner']} awaiting the owner")

    def close_final(self, ledger: dict) -> None:
        fr = ledger.pop("final_run", None) or {}
        if int(fr.get("failures") or 0) > 0:
            ledger["final_cycles"] = int(ledger.get("final_cycles") or 0) + 1
            self.event("FINAL_GAPS", f"final conformance pass: {fr['failures']} req(s) not met -- planning the fixes "
                                     f"(cycle {ledger['final_cycles']}/{self.cfg['conformance']['maxCycles']})")
            ledger["final_clean"] = ""
        else:
            ledger["final_clean"] = ledger_signature(ledger)
        save_ledger(self.repo, ledger)
        return None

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
    def plan(self, plan: dict | None, tasks: list, ledger: dict) -> int | None:
        p = self.cfg["plan"]
        round_no = int((plan or {}).get("rounds") or 0) + 1
        self.set_context(f"Planning round {round_no}", "plan")
        out = self.repo.logs / "plan" / f"round-{round_no:02d}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        lim = plan_limits(self.cfg)
        if plan is not None:
            numbered = number_decisions(plan.get("notes") or [])
            if numbered != (plan.get("notes") or []):
                plan["notes"] = numbered
                save_plan(self.repo, plan)
        first = first_task_number(tasks, self.repo)
        budget = int(p["batchSize"]) * lim["weight"] * 0.8
        sl = L.plan_slice(ledger, budget, partial_limit=PARTIAL_LIMIT)
        slice_tags = [q["tag"] for q in sl["build"] + sl["data"]]
        C.write_json(slice_path(self.repo), {"round": round_no, "first": first, "tags": slice_tags, "at": C.iso()})
        tests_on = tests_active(self.repo, self.cfg)
        repair = self.state.get("plan_errors")
        if not repair and out.exists():
            # the controller died between a planner run and the merge: a valid output is used as it is
            data = C.read_json(out, None)
            if data is not None and not validate_batch(data, plan, tasks, int(p["batchSize"]), tests_on, ledger,
                                                       self.cfg, first, slice_tags):
                return self.accept_plan(data, round_no, "recovered output", None, ledger, slice_tags)
            out.rename(out.with_name(f"{out.stem}-stale-{C.stamp()}.json"))
        prompt = build_plan_prompt_ledger(self.repo, self.cfg, round_no, out, plan, tasks, ledger, sl, first, repair)
        run = self.claude(prompt, p["model"], p["effort"], f"plan-r{round_no:02d}", int(p["inactivityMinutes"]) * 60,
                          int(p["hardTimeoutMinutes"]) * 60)
        if run is None or run.stopped:
            return None
        self.add_cost("plan", run)
        ledger = load_ledger(self.repo) or ledger
        data = C.read_json(out, None)
        errs = validate_batch(data, plan, tasks, int(p["batchSize"]), tests_on, ledger, self.cfg, first, slice_tags) \
            if data is not None else [f"{self.repo.rel(out)} was not written or is not valid JSON"]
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
        if data.get("questions"):
            qpath = report_dir(self.repo, self.cfg) / "questions.md"
            qpath.parent.mkdir(parents=True, exist_ok=True)
            qpath.write_text("# Questions of the planner (plan.decisions=ask)\n\nAnswer each one below it (`Answer: …`), "
                             "then run /campaign-simple: the planner reads this file.\n\n" + "\n\n".join(
                                 f"## Q{i}\n{C.short(str(q), 2000)}\n\nAnswer: " for i, q in enumerate(data["questions"], 1)),
                             encoding="utf-8")
            self.state.set(plan_attempts=0, plan_errors=None)
            return self.stuck(f"the planner needs the owner on {len(data['questions'])} decision(s) that would deviate "
                              f"from the GDD -- answer {self.repo.rel(qpath)}, then /campaign-simple")
        return self.accept_plan(data, round_no, f"log {self.repo.rel(run.log)}", run, ledger, slice_tags)

    def accept_plan(self, data: dict, round_no: int, how: str, run=None, ledger: dict | None = None,
                    slice_tags: list | None = None) -> None:
        added = merge_ledger_batch(self.repo, data, round_no, ledger, slice_tags or [])
        self.state.set(plan_attempts=0, plan_errors=None)
        span = f"{added[0]['id']}..{added[-1]['id']}" if added else "none"
        c = L.counts_by_state(ledger)
        res = data.get("resolutions") or {}
        message = (f"round {round_no}: {len(added)} task(s) {span} · {sum(len(t.get('covers') or []) for t in added)} "
                   f"req(s) + {sum(len(t.get('covers_data') or []) for t in added)} data req(s) planned, {len(res)} "
                   f"resolved · {c['pending'] + c['partial']} req(s) still open ({how})")
        self.event("PLANNED", message)
        tiers = {k: sum(1 for t in added if t.get("tier") == k) for k in TIERS}
        tested = sum(1 for t in added if t.get("tests"))
        by_state = {}
        for r in res.values():
            by_state[r.get("state")] = by_state.get(r.get("state"), 0) + 1
        lines = [f"Round {round_no}: {len(added)} task(s) {span} · tiers "
                 + ", ".join(f"{k} {v}" for k, v in tiers.items() if v)
                 + (f" · {tested} with test specs" if added else ""),
                 f"Ledger: {c['planned']} planned · {c['pending']} pending · {c['partial']} partial · {c['verified']} "
                 f"verified" + (" · resolved this round: " + ", ".join(f"{k} {v}" for k, v in by_state.items())
                                if by_state else "")
                 + f" · {len(data.get('notes') or [])} shared note(s)"]
        lines += [f"{t['id']} [{t.get('tier')}] w{t.get('weight', 0):g} {C.short(t.get('title'), 70)}" for t in added[:12]]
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
        self.ram_guard()
        resumed = task.get("status") == "running"
        if "pre_dirty" not in task:  # P19: what was dirty before the task stays out of its commit
            task["pre_dirty"] = dirty_snapshot(self.repo)
            save_tasks(self.repo, tasks)
        if mockup_wanted(self.cfg, task) and not mockup_settled(self.repo, task):
            if not self.draft_mockup(task_id):
                return None  # stop requested mid-draft: the next controller drafts again
            tasks = load_tasks(self.repo)
            task = next(t for t in tasks if t.get("id") == task_id)
            self.set_context(label, "task")
        attempt = int(task.get("attempts") or 0) + 1
        model = e["smallModel"] if task.get("tier") in SMALL_TIERS and attempt == 1 else e["largeModel"]
        leftovers = (resumed or attempt > 1) and any(
            not p.startswith(MOCKUPS_DIR + "/") for p in task_scope(self.repo, task.get("pre_dirty") or {})["paths"])
        tests_on = getattr(self, "tests_on", tests_active(self.repo, self.cfg))
        if tests_on:
            for rel in ensure_scaffold(self.repo, self.cfg):
                self.say(f"  test scaffold: wrote {rel}")
        scaffold_new = tests_on and not self.repo.tracked(scaffold_paths(self.repo)["edit"])
        task["status"] = "running"
        task.setdefault("started_at", C.iso())
        save_tasks(self.repo, tasks)
        plan = load_plan(self.repo)
        ledger = load_ledger(self.repo)
        prompt = build_exec_prompt(self.repo, task, tasks, plan, attempt, leftovers, tests_on, scaffold_new,
                                   self.cfg, ledger)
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
        mockup_checked = False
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
            scope = task_scope(self.repo, task.get("pre_dirty") or {}, bool(task.get("allow_meta")))
            entries = stage_paths(self.repo, scope["paths"])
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
            req_report = None
            if ledger is not None and (task.get("covers") or task.get("covers_data")):
                req_report, rproblems = requirement_report(self.repo, task, result, ledger, changed)
                problems += rproblems
            mock = task.get("mockup") or {}
            if task.get("workflow") == "new-ui" and mock.get("status") in ("approved", "validated") and mock.get("spec"):
                mockup_checked = True
                if mock.get("specSha") and _sha256(self.repo.root / mock["spec"]) != mock["specSha"]:
                    restored = self.restore_mockup(task_id, mock)
                    problems.append(("MOCKUP_DRIFT", f"the approved mockup {mock['spec']} was edited or deleted"
                                     + (" (the controller put it back)" if restored else "")
                                     + " -- never touch the mockup files; build the prefab to match the spec"))
                if not mockup_evidence(run.log, mock["spec"]):
                    problems.append(("MOCKUP_UNUSED", f"the session never read the mockup spec {mock['spec']} -- Read it "
                                                      "whole and build the screen from it"))
                problems += [("UI_TEMPLATE", x) for x in template_problems(self.repo, mock["spec"], changed)]
            if changed:
                ok, findings = preflight(self.repo)
                if not ok:
                    problems.append(("PREFLIGHT_BLOCKED", "preflight found definite critical rule violations:\n"
                                     + findings))

        if not problems:
            sha, push, err = self.commit_task(task, scope["paths"] if status == "done" else [])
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
                req_line_out = self.apply_task_ledger(task, req_report, result) if req_report is not None else ""
                c = counts(tasks)
                self.event("TASK_DONE", f"{task_id} {task.get('title')} · {sha or 'no change'} · "
                                        f"${task.get('cost_usd', 0):.2f} · {c['done']}/{len(tasks)} done")
                nk, nt, nr = decide(tasks, load_plan(self.repo), load_ledger(self.repo), self.conf())
                branch = self.repo.git_out("rev-parse", "--abbrev-ref", "HEAD") or "HEAD"
                what = f"Committed `{sha}` to `{branch}`, {push}" if sha else "Nothing to commit (already built)"
                nxt = f"{nt['id']} {C.short(nt.get('title'), 60)}" if nt else nr
                lines = [f"{what} - next: {nk.lower()} {nxt}."]
                gate_bits = ["compile ok" if any(f.lower().endswith(CODE_EXT) for f in changed) else "compile n/a"]
                gate_bits.append(f"tests {tests_summary}" if tests_summary else
                                 ("tests n/a" if tests_on else "tests off"))
                if mockup_checked:
                    gate_bits.append(f"mockup ok ({(task.get('mockup') or {}).get('spec')})")
                gate_bits.append("preflight ok")
                lines.append("Gates: " + " · ".join(gate_bits))
                if req_line_out:
                    lines.append(req_line_out)
                if scope.get("watch"):
                    lines.append("Watch: pre-dirty file also edited (its earlier changes ride in this commit): "
                                 + ", ".join(C.short(p, 80) for p in scope["watch"][:6]))
                if scope.get("untouched") or scope.get("meta"):
                    lines.append("Watch: left out of the commit (dirty before the task, or agent-system files): "
                                 + ", ".join(C.short(p, 80) for p in (scope.get("meta", []) + scope.get("untouched", []))[:6])
                                 + (f" +{len(scope['meta']) + len(scope['untouched']) - 6} more"
                                    if len(scope["meta"]) + len(scope["untouched"]) > 6 else ""))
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
            ref = self.park(task_id, brief, task.get("pre_dirty") or {})
            task.update(status="parked", parked_ref=ref, parked_at=C.iso())
            task.pop("pre_dirty", None)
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

    # -- MOCKUP (new-ui tasks) ----------------------------------------------
    def draft_mockup(self, task_id: str) -> bool:
        """Draft + approve the task's mockup before its build session. False = stop requested (nothing lost: the
        next controller drafts again). Every outcome but a stop lets the build go on -- with the approved spec, or
        without one once mockup.maxAttempts drafts were rejected."""
        mc = self.cfg["mockup"]
        while True:
            tasks = load_tasks(self.repo)
            task = next(t for t in tasks if t.get("id") == task_id)
            m = dict(task.get("mockup") or {})
            if mockup_ready(self.repo, task) or m.get("status") == "skipped":
                return True
            if m.get("status") in ("approved", "validated"):
                m = {}  # approved once, files gone since (a park put the tree back): draft afresh
            n = int(m.get("attempts") or 0) + 1
            if n > int(mc["maxAttempts"]):
                m.update(status="skipped")
                task["mockup"] = m
                save_tasks(self.repo, tasks)
                self.event("MOCKUP_SKIPPED", f"{task_id}: no mockup after {n - 1} draft(s) -- it builds without one: "
                                             f"{C.short(m.get('last_error'), 300)}")
                self.notify("TASK_RECOVERING", f"Mockup of {task_id} rejected {n - 1} time(s):\n"
                            f"{C.short(m.get('last_error'), 600)}\nThe screen builds without a mockup (from the goal, "
                            "ArtStyle.md and the UI kit). Campaign-simple has NOT stopped.",
                            title="🖼️ Campaign-simple - Mockup Skipped",
                            description="The mockup could not be approved; the build goes on without it.")
                return True
            self.set_context(f"{task_id} mockup", "task")
            prompt = build_mockup_prompt(self.repo, task, tasks, load_plan(self.repo), n, load_ledger(self.repo),
                                         self.cfg)
            self.say(f"  {task_id} mockup draft {n}/{mc['maxAttempts']} · {mc['model']}")
            run = self.claude(prompt, mc["model"], mc["effort"], f"mockup-{task_id}-a{n}",
                              int(mc["inactivityMinutes"]) * 60, int(mc["hardTimeoutMinutes"]) * 60)
            if run is None or run.stopped:
                return False
            tasks = load_tasks(self.repo)
            task = next(t for t in tasks if t.get("id") == task_id)
            self.add_cost("mockup", run, task)
            res = parse_mockup_result(run)
            html = mockup_html(task) or str(res.get("path") or "").replace("\\", "/").lstrip("./")
            if not valid_mockup_path(html):
                status, info = "rejected", (f"no mockup at a valid path (reported {html!r}) -- write "
                                            f"{MOCKUPS_DIR}/<Feature>/<Screen>.ui-spec.json, render the .html and "
                                            "report its path in the result line")
            else:
                status, info = approve_mockup(self.repo, html)
            m = dict(task.get("mockup") or {}, attempts=n)
            if status in ("approved", "validated"):
                m.update({k: info.get(k) or "" for k in ("html", "spec", "png", "approval", "specHash", "specSha",
                                                         "resolution")},
                         status=status, last_error=None, cost_usd=round(float(m.get("cost_usd") or 0)
                                                                         + float((run.result or {}).get("total_cost_usd") or 0), 4))
                self.keep_mockup(task_id, m)
                task["mockup"] = m
                save_tasks(self.repo, tasks)
                self.event("MOCKUP_APPROVED", f"{task_id}: {status} {m['spec']}" + (f" · PNG {m['png']}" if m.get("png")
                                                                                     else " · no PNG (" + C.short(info.get("note"), 120) + ")"))
                return True
            m.update(status="drafting", last_error=C.short(info, 1500))
            task["mockup"] = m
            save_tasks(self.repo, tasks)
            self.event("MOCKUP_RETRY", f"{task_id} mockup draft {n} rejected: {C.short(info, 300)}")

    def mockup_copy_dir(self, task_id: str) -> Path:
        return self.repo.state_dir / "mockups" / task_id

    def keep_mockup(self, task_id: str, m: dict) -> None:
        """A private copy of the approved files, so a build that edits or deletes them can be put back."""
        d = self.mockup_copy_dir(task_id)
        d.mkdir(parents=True, exist_ok=True)
        for k in ("spec", "html", "png", "approval"):
            if m.get(k) and (self.repo.root / m[k]).exists():
                shutil.copy2(self.repo.root / m[k], d / Path(m[k]).name)

    def restore_mockup(self, task_id: str, m: dict) -> bool:
        d = self.mockup_copy_dir(task_id)
        ok = True
        for k in ("spec", "html", "png", "approval"):
            if not m.get(k):
                continue
            src = d / Path(m[k]).name
            if src.exists():
                (self.repo.root / m[k]).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, self.repo.root / m[k])
            else:
                ok = False
        return ok

    # -- git ---------------------------------------------------------------
    def commit_task(self, task: dict, paths: list | None = None) -> tuple:
        """(sha or '' when nothing to commit, push outcome, error or ''). P19: only the task's own paths are
        staged (task_scope), never `git add -A`."""
        if paths is None:
            paths = task_scope(self.repo, task.get("pre_dirty") or {}, bool(task.get("allow_meta")))["paths"]
        stage_paths(self.repo, paths)
        if not self.repo.git_out("diff", "--cached", "--name-only"):
            return "", "nothing to push", ""
        r = self.repo.git("commit", "-m", commit_message(task))
        if r.returncode != 0:
            return "", "", C.short(r.stdout + r.stderr, 600)
        sha = self.repo.git_out("rev-parse", "--short", "HEAD") or ""
        return sha, self.push(), ""

    def push(self) -> str:
        if not self.cfg.get("push", True):
            return "not pushed (push=false)"
        if not self.repo.git_out("remote", "get-url", "origin"):
            return "not pushed (no remote)"
        push = self.repo.git("push", "origin", "HEAD", timeout=300)
        if push.returncode != 0:
            self.say(f"  git push failed (the next commit pushes it): {C.short(push.stderr, 300)}")
            return "PUSH FAILED (the next task pushes it)"
        return "pushed"

    def park(self, task_id: str, reason: str, pre: dict | None = None) -> str:
        """Save the tree (tracked + untracked, not ignored) on refs/campaign-simple/parked/<id>, then put back
        only the task's own paths (P19: files dirty before the task are left alone)."""
        scope = task_scope(self.repo, pre or {})
        if not scope["paths"]:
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
        revert_paths(self.repo, [p for p in scope["paths"] if p not in scope["watch"]])
        if scope["watch"]:
            self.say(f"  parked: left as they are (dirty before the task, also edited by it): {', '.join(scope['watch'][:8])}")
        return ref

    # -- Unity -------------------------------------------------------------
    def ram_guard(self) -> None:
        """Unity RAM guard before every task session (unity-ram-guard.sh / .ps1, as the backlog loop runs it):
        restarts a bloated Editor through the restart-unity skill's script. Never stops the run."""
        script = self.repo.scripts / ("unity-ram-guard.ps1" if IS_WINDOWS else "unity-ram-guard.sh")
        if not script.exists():
            return
        cmd = (["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)] if IS_WINDOWS
               else ["bash", str(script)])
        try:
            r = subprocess.run(cmd, cwd=str(self.repo.root), capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=1200)
            code, out = r.returncode, r.stdout or ""
        except subprocess.TimeoutExpired:
            code, out = 124, "unity-ram-guard: did not finish within 20 min -- stopped"
        except (OSError, subprocess.SubprocessError) as exc:
            self.say(f"  unity-ram-guard: {exc}")
            return
        event = RAM_GUARD_EVENTS.get(code)
        if not event:
            return
        for line in out.splitlines()[-6:]:
            if line.strip():
                self.say("  " + line.strip())
        if event == "UNITY_RAM_RESTART_SKIPPED":  # same cause before every task: tell the dev once per run
            if self.state.get("ram_skip_notified"):
                return
            self.state.set(ram_skip_notified=True)
        summary = "\n".join(l.split("unity-ram-guard: ", 1)[1] for l in out.splitlines() if "unity-ram-guard: " in l)
        self.notify(event, summary or C.short(out, 600))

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


# --------------------------------------------------------------------------- state backup (P14)
BACKUP_FILES = ("tasks.json", "plan.json", "state.json", "ledger.json")


def dev_name(repo: Repo) -> str:
    name = repo.git_out("config", "user.name") or os.environ.get("USER") or os.environ.get("USERNAME") or "dev"
    return re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-").lower() or "dev"


def backup_push(repo: Repo, cfg: dict, name: str | None = None) -> tuple:
    """Snapshot the per-developer state (tasks, plan, state, ledger) as a commit on
    refs/campaign-simple/backup/<dev> through a private index (checkout, index and branches untouched) and
    push it to origin as branch campaign-simple/<dev> (never merged or checked out)."""
    files = [repo.state_dir / f for f in BACKUP_FILES if (repo.state_dir / f).exists()]
    if not files:
        return False, "no state to back up"
    name = name or dev_name(repo)
    env = dict(os.environ, GIT_INDEX_FILE=str(repo.state_dir / "backup.index"))
    root = str(repo.root)

    def git(*args, inp=None):
        return subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True, input=inp,
                              timeout=300)
    try:
        git("read-tree", "--empty")
        for f in files:
            h = git("hash-object", "-w", str(f)).stdout.strip()
            git("update-index", "--add", "--cacheinfo", f"100644,{h},{f.name}")
        tree = git("write-tree").stdout.strip()
        ref = f"refs/campaign-simple/backup/{name}"
        parent = repo.git_out("rev-parse", "--verify", "-q", ref)
        if parent and repo.git_out("rev-parse", f"{parent}^{{tree}}") == tree:
            return True, "unchanged"
        args = ["commit-tree", tree, "-m", f"campaign-simple state {C.iso()}"] + (["-p", parent] if parent else [])
        commit = git(*args).stdout.strip()
        if not commit:
            return False, "git commit-tree failed"
        git("update-ref", ref, commit)
    finally:
        try:
            (repo.state_dir / "backup.index").unlink()
        except OSError:
            pass
    if not cfg.get("push", True) or not repo.git_out("remote", "get-url", "origin"):
        return True, f"saved on {ref} (not pushed: no origin or push=false)"
    r = repo.git("push", "-q", "--force", "origin", f"{ref}:refs/heads/campaign-simple/{name}", timeout=300)
    return r.returncode == 0, ("pushed to origin campaign-simple/" + name) if r.returncode == 0 else \
        f"push failed: {C.short(r.stderr, 200)}"


def backup_restore(repo: Repo, name: str | None = None, force: bool = False) -> tuple:
    name = name or dev_name(repo)
    if any((repo.state_dir / f).exists() for f in ("tasks.json", "ledger.json")) and not force:
        return False, f"{repo.state_dir} already holds a state -- `backup restore --force` to overwrite it"
    ref = f"refs/campaign-simple/backup/{name}"
    if repo.git_out("remote", "get-url", "origin"):
        repo.git("fetch", "-q", "origin", f"+refs/heads/campaign-simple/{name}:{ref}", timeout=300)
    if not repo.git_out("rev-parse", "--verify", "-q", ref):
        return False, f"no backup for {name!r} (origin branch campaign-simple/{name})"
    repo.state_dir.mkdir(parents=True, exist_ok=True)
    got = []
    for f in BACKUP_FILES:
        r = repo.git("show", f"{ref}:{f}")
        if r.returncode == 0 and r.stdout.strip():
            (repo.state_dir / f).write_text(r.stdout, encoding="utf-8")
            got.append(f)
    return bool(got), f"restored {', '.join(got)} from campaign-simple/{name}"


# --------------------------------------------------------------------------- commands
def cost_summary(totals: dict) -> str:
    parts = []
    for bucket in ("plan", "mockup", "execute", "conformance"):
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
    for name in ("plan.md", "execute.md", "conform.md"):
        if not (repo.skill_dir / "prompts" / name).exists():
            add("FAIL", f"{repo.rel(repo.skill_dir / 'prompts' / name)} is missing (reinstall the campaign-simple skill)")
    claude = C.resolve_cmd("CAMPAIGN_SIMPLE_CLAUDE_CMD", [C.claude_executable()])
    if not shutil.which(claude[0]) and not Path(claude[0]).exists():
        add("FAIL", "the claude CLI is not on PATH")
    g = C.gdd_path(repo, cfg)
    add("OK" if g.exists() else "FAIL", f"GDD: {repo.rel(g)}" if g.exists() else
        f"no GDD at {repo.rel(g)} -- set it: campaign-simple.py config set gdd=<folder or file>")
    rd = report_dir(repo, cfg)
    if rd.resolve() == (repo.root / "Assets").resolve() or (repo.root / "Assets").resolve() in rd.resolve().parents:
        add("FAIL", f"ledger.reportDir {repo.rel(rd)} is under Assets/ -- Unity would import the reports; use a "
                    "folder at the repo root (default CampaignSimple)")
    elif repo.git("check-ignore", "-q", "--", repo.rel(rd / "GDD-Coverage.md")).returncode == 0:
        add("WARN", f"ledger.reportDir {repo.rel(rd)} is git-ignored -- the coverage report is not committed")
    if g.exists():
        fresh = L.extract(repo.root, g, cfg, rd)
        errs = fresh.get("errors") or []
        if errs:
            add("FAIL", f"GDD ledger: {len(errs)} problem(s) -- {errs[0]} (all: `campaign-simple.py extract --dry-run`)")
        else:
            c = {}
            for q in fresh["reqs"].values():
                c[q["class"]] = c.get(q["class"], 0) + 1
            add("OK", f"GDD ledger: {len(fresh['reqs'])} req(s) ({', '.join(f'{k} {v}' for k, v in sorted(c.items()))}) "
                      f"from {fresh['sources']['entries']} entry JSON, {fresh['sources']['texts']} text, "
                      f"{fresh['sources']['tables']} table file(s); {len(fresh.get('excluded') or [])} excluded")
        if not quick:
            for w in (fresh.get("warnings") or [])[:6]:
                add("WARN", f"GDD ledger: {w}")
    if not quick:
        gaps = L.config_asset_gaps(repo.root)
        # only services the GDD uses (no readable GDD: nothing to judge them against yet)
        gaps = L.gaps_for_gdd(gaps, gdd_corpus(repo, fresh)) if gaps and g.exists() and not (
            fresh.get("errors") or []) else []
        for gap in gaps[:6]:
            add("WARN", f"config asset with empty required field(s) of a service the GDD uses: {gap} -- a value "
                        "only the owner can give (listed as an owner item at the end)")
    if cfg.get("leanContext", True) and not mcp_has_unity(repo):
        add("FAIL", "leanContext loads only .mcp.json servers, and .mcp.json has no `unity` server -- add it there, "
                    "or `campaign-simple.py config set leanContext=false`")
    other = C.Lease(C.Repo(repo.root)).read()
    if C.Lease.alive(other):
        add("FAIL", f"a /campaign controller runs on this clone (pid {other.get('pid')}) -- stop it first")
    if not (repo.scripts / "backlog-preflight.py").exists():
        add("WARN", "backlog-preflight.py is missing -- the preflight gate is skipped")
    if C.get_path(cfg, "mockup.enabled"):
        need = [repo.skill_dir / "prompts" / "mockup.md", repo.claude_dir / "agents" / "mockup-drafter.md",
                repo.claude_dir / "ui-kit" / "ui-kit.json", repo.scripts / "ui-spec-validator.py",
                repo.scripts / "ui-spec-render.py", repo.scripts / "ui-review.py"]
        missing = [repo.rel(p) for p in need if not p.exists()]
        if missing:
            add("WARN", f"mockup step: missing {', '.join(missing)} -- new-ui tasks build without a mockup "
                        "(`config set mockup.enabled=false` to silence)")
        else:
            chrome = any(Path(c).exists() for c in filter(None, (
                shutil.which("google-chrome"), shutil.which("chromium"),
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                r"C:\Program Files\Google\Chrome\Application\chrome.exe")))
            add("OK" if chrome else "WARN", f"mockup step: new-ui tasks draft + approve a spec first "
                f"({C.get_path(cfg, 'mockup.model')})" + ("" if chrome else " -- no Chrome: specs are validated "
                                                                         "without the frozen PNG"))
            guids = template_guids(repo)
            if guids:
                base = [b for b in BASE_TEMPLATES if guids.get(b)]
                add("OK" if base else "WARN", f"UI template gate: {len(guids)} kit templates under {kit_source(repo)}"
                    + (f" · base {', '.join(base)}" if base else " -- screen_template not found: the Variant check is off"))
    else:
        add("WARN", "mockup.enabled=false -- new-ui tasks build without a mockup or the UI template gate")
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
                        "(the loop commits with `git add -A`)")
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
    dirty = [l for l in repo.dirty() if not is_meta(l[3:].strip().strip('"'))]
    if dirty and not in_flight:
        print(f"campaign-simple: the working tree has {len(dirty)} uncommitted path(s) -- commit or stash them first "
              "(a clean start keeps every task commit to that task's own files):", file=sys.stderr)
        for line in dirty[:15]:
            print(f"  {line}", file=sys.stderr)
        return EXIT_CONFIG
    if not tasks and not load_ledger(repo) and git_task_numbers(repo):
        print("campaign-simple: this clone has no campaign-simple state, but the history has CampaignSimple commits "
              "(up to T%03d) -- `campaign-simple.py backup restore` brings the state of another machine back; "
              "without it the ledger is adopted from the code (every req checked once)." % git_task_numbers(repo))
    ledger, errors, warnings, notes = refresh_ledger(repo, cfg, plan)
    if errors:
        print(f"campaign-simple: the GDD cannot be extracted ({len(errors)} problem(s)):", file=sys.stderr)
        for e in errors[:20]:
            print(f"  {e}", file=sys.stderr)
        print("  (`campaign-simple.py extract --dry-run` lists every source; fix the GDD or `config set ledger.exclude=…`)",
              file=sys.stderr)
        return EXIT_CONFIG
    if plan is not None and notes != (plan.get("notes") or []):
        plan["notes"] = notes
        save_plan(repo, plan)
    retried = []
    for t in tasks:  # a fresh run is a fresh budget: parked tasks go back in the queue
        if t.get("status") == "parked":
            t.update(status="pending", attempts=0)
            retried.append(t["id"])
    conf = {"enabled": bool(cfg["conformance"]["enabled"]), "maxCycles": int(cfg["conformance"]["maxCycles"])}
    fresh = False
    if ledger.get("final_cycles") and int(ledger["final_cycles"]) >= conf["maxCycles"]:
        ledger["final_cycles"] = 0  # a new start is a fresh conformance budget too
        fresh = True
    for q in ledger["reqs"].values():
        if q.get("status") == "partial" and int(q.get("partial_count") or 0) >= PARTIAL_LIMIT:
            q["partial_count"] = 0
            fresh = True
    if fresh:
        save_ledger(repo, ledger)
    kind, task, reason = decide(tasks, plan, ledger, conf)
    if needs_adopt(ledger, tasks):
        kind, reason = "CONFORM", "adopt: the existing code is checked against the ledger first"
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
    ledger = load_ledger(repo)
    conf = {"enabled": bool(cfg["conformance"]["enabled"]), "maxCycles": int(cfg["conformance"]["maxCycles"])}
    kind, task, reason = decide(tasks, plan, ledger, conf) if ledger else \
        ("EXTRACT", None, "no ledger yet -- the next start extracts the GDD")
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
        # Follow-ups the lean sessions could not do themselves (`need localize|art|model: ...` in their notes):
        # the ledger keeps them (`followups`, closed one by one); without a ledger they are read from the notes.
        "needs": [{"id": f.get("task"), "need": f.get("text"), "n": f.get("n")} for f in L.open_followups(ledger)]
        if ledger else [{"id": t["id"], "need": n} for t in tasks if t.get("status") == "done"
                        for n in NEED_RE.findall(str(t.get("notes") or ""))],
        "totals": state.get("totals") or {},
        "avg_task_usd": round(sum(float(t.get("cost_usd") or 0) for t in done) / len(done), 3) if done else None,
        "stuck_reason": state.get("stuck_reason"), "last_error": state.get("last_error"),
        "tests": {"active": tests_active(repo, cfg), "smoke": cfg["tests"]["smoke"], "dir": repo.tests_rel(),
                  "framework": repo.has_test_framework(),
                  "last": next((f"{t['id']}: {t['tests_result']}" for t in reversed(done) if t.get("tests_result")), None)},
        "config": {"plan": cfg["plan"], "execute": cfg["execute"], "conformance": cfg["conformance"],
                   "mockup": cfg["mockup"], "leanContext": cfg["leanContext"],
                   "problems": problems},
        "history": (state.get("history") or [])[-10:],
        "logs": repo.rel(repo.logs),
        "ledger": None if not ledger else {
            "counts": L.counts_by_state(ledger), "outcome": L.outcome(ledger, conf["enabled"])[0],
            "followups": len(L.open_followups(ledger)), "final_cycles": int(ledger.get("final_cycles") or 0),
            "report": repo.rel(report_dir(repo, cfg) / "GDD-Coverage.md"), "adopted": ledger.get("adopted"),
            "extracted_at": ledger.get("extracted_at")},
        "extract_errors": state.get("extract_errors"),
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
    if s.get("ledger"):
        lc = s["ledger"]["counts"]
        lines.append(f"  GDD        : {s['gdd']} · {s['rounds']} planning round(s) · ledger "
                     f"{sum(v for k, v in lc.items() if k != 'removed')} req(s)")
        lines.append(f"  reqs       : verified {lc['verified']} · built {lc['built']} · planned {lc['planned']} · "
                     f"pending {lc['pending']} · partial {lc['partial']} · duplicate {lc['duplicate']} · "
                     f"na_gdd {lc['na_gdd']}")
        owner = lc["awaiting_owner"] + lc["owner_deferred"] + lc["external_dependency"] + lc["deviated"]
        if owner or s["ledger"]["followups"]:
            lines.append(f"  owner      : awaiting_owner {lc['awaiting_owner']} · external_dependency "
                         f"{lc['external_dependency']} · owner_deferred {lc['owner_deferred']} · deviated {lc['deviated']}"
                         f" · follow-ups {s['ledger']['followups']} · {s['ledger']['report']}")
    else:
        lines.append(f"  GDD        : {s['gdd']} · {s['rounds']} planning round(s) · sections planned {sc['planned']}, "
                     f"pending {sc['pending']}, n/a {sc['na']}")
    for e in (s.get("extract_errors") or [])[:5]:
        lines.append(f"  extract    : {e}")
    t = s["tasks"]
    lines.append(f"  tasks      : {t['done']}/{s['total']} done · pending {t['pending']} · running {t['running']} · "
                 f"parked {t['parked']}")
    for p in s["parked"]:
        lines.append(f"    parked {p['id']} {p['title']} -- {p['why']}" + (f" (work: {p['ref']})" if p["ref"] else ""))
    if s.get("needs"):
        lines.append(f"  follow-ups : {len(s['needs'])} open `need ...` item(s) from done tasks -- do them by hand "
                     "(`/add-localize` for keys), then `campaign-simple.py followups close <n>|--all`:")
        for n in s["needs"][:30]:
            lines.append(f"    {('#' + str(n['n']) + ' ') if n.get('n') else ''}{n['id']} {C.short(n['need'], 160)}")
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
                 + (f"conformance {c['conformance']['model']}/{c['conformance']['effort']} · "
                    if (c.get("conformance") or {}).get("enabled") else "conformance OFF · ")
                 + (f"new-ui mockup {c['mockup']['model']}/{c['mockup']['effort']} · "
                    if (c.get("mockup") or {}).get("enabled") else "no mockup · ")
                 + f"{'lean' if c['leanContext'] else 'full'} context")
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
    ledger = load_ledger(repo)
    sl = C.read_json(slice_path(repo), {}) or {}
    first = int(sl.get("first") or first_task_number(tasks, repo))
    errs = validate_batch(data, plan, tasks, int(cfg["plan"]["batchSize"]), tests_active(repo, cfg), ledger, cfg,
                          first, sl.get("tags") or []) \
        if data is not None else \
        [f"{repo.rel(path)} is missing or not valid JSON"]
    out = {"ok": not errs, "errors": errs, "tasks": len((data or {}).get("tasks") or [])}
    if ledger is not None and isinstance(data, dict):
        tagged = by_tag(ledger)
        covered = {x for t in data.get("tasks") or [] if isinstance(t, dict) for x in (t.get("covers") or []) +
                   (t.get("covers_data") or [])}
        left = [t for t in sl.get("tags") or [] if t not in covered and t not in (data.get("resolutions") or {})
                and (tagged.get(t) or {}).get("status") in ("pending", "partial")]
        out.update(slice=len(sl.get("tags") or []), covered=len(covered), resolved=len(data.get("resolutions") or {}),
                   slice_left_for_next_round=len(left))
    else:
        out["pending_sections"] = sum(1 for s in (data or {}).get("sections") or []
                                      if isinstance(s, dict) and s.get("status") == "pending")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0 if not errs else 1


def cmd_validate_conform(repo: Repo, ns) -> int:
    path = Path(ns.file)
    path = path if path.is_absolute() else repo.root / path
    data = C.read_json(path, None)
    ledger = load_ledger(repo) or {}
    run = ledger.get("conform_run") or {}
    errs = validate_conform(repo, data, run.get("tags") or [], run.get("mode") or "incremental") if data is not None \
        else [f"{repo.rel(path)} is missing or not valid JSON"]
    print(json.dumps({"ok": not errs, "errors": errs, "judged": len((data or {}).get("results") or {}),
                      "batch": len(run.get("tags") or [])}, indent=1, ensure_ascii=False))
    return 0 if not errs else 1


def cmd_extract(repo: Repo, ns) -> int:
    """Build / refresh the ledger from the GDD (--dry-run: report only, nothing saved)."""
    cfg, _, _ = repo.load_config()
    if ns.dry_run:
        fresh = L.extract(repo.root, C.gdd_path(repo, cfg), cfg, report_dir(repo, cfg))
        errors, warnings = fresh.pop("errors", []), fresh.get("warnings", [])
        ledger = fresh
    else:
        if C.Lease.alive(C.Lease(repo).read()):
            print("campaign-simple: the controller is running -- it refreshes the ledger itself.", file=sys.stderr)
            return EXIT_ERROR
        ledger, errors, warnings, _ = refresh_ledger(repo, cfg, load_plan(repo))
    summary = extract_summary(ledger or {"reqs": {}}, errors, warnings)
    if ns.json:
        print(json.dumps(summary, indent=1, ensure_ascii=False))
    else:
        print_extract_summary(summary)
    return EXIT_CONFIG if errors else 0


def extract_summary(ledger: dict, errors: list, warnings: list) -> dict:
    reqs = list(ledger.get("reqs", {}).values())
    by = {}
    for q in reqs:
        k = f"{q['source']}/{q['class']}"
        row = by.setdefault(k, {})
        row[q.get("status", "pending")] = row.get(q.get("status", "pending"), 0) + 1
    files = {}
    for q in reqs:
        if q["source"] != "entry":
            f = files.setdefault(q["file"], {"reqs": 0, "duplicate": 0, "conflict": 0})
            f["reqs"] += 1
            f["duplicate"] += q.get("status") == "duplicate"
            f["conflict"] += bool(q.get("conflict"))
    cover = [q for q in reqs if q["class"] in L.COVER_CLASSES and q.get("status") in ("pending", "partial")]
    weight = round(sum(float(q.get("weight") or 0) for q in cover), 1)
    return {"errors": errors, "warnings": warnings, "sources": ledger.get("sources"),
            "by_class": by, "files": files, "open_cover_weight": weight,
            "tasks_estimate": [math.ceil(weight / 12), math.ceil(weight / 9)] if weight else [0, 0],
            "counts": L.counts_by_state(ledger) if reqs else {},
            "excluded": ledger.get("excluded") or [], "outside": ledger.get("outside") or []}


def print_extract_summary(s: dict) -> None:
    print("GDD ledger -- extract")
    print(f"  sources : {s['sources']}")
    for k, row in sorted(s["by_class"].items()):
        print(f"  {k:<22} " + ", ".join(f"{st} {n}" for st, n in sorted(row.items())))
    for f, row in sorted(s["files"].items()):
        if row["reqs"] and not f.lower().endswith((".csv", ".tsv")):
            print(f"  text {f}: {row['reqs']} req(s), {row['duplicate']} duplicate of an entry, "
                  f"{row['conflict']} conflict(s)")
    print(f"  open weight to cover: {s['open_cover_weight']} (~{s['tasks_estimate'][0]}-{s['tasks_estimate'][1]} tasks)")
    ex = {}
    for _, why in s["excluded"]:
        ex[why] = ex.get(why, 0) + 1
    print(f"  excluded: {len(s['excluded'])} file(s) -- " + ", ".join(f"{w} {n}" for w, n in sorted(ex.items(), key=lambda x: -x[1])[:12]))
    if s["outside"]:
        print(f"  outside the GDD folder (entries ref them): {', '.join(s['outside'])}")
    for w in s["warnings"][:20]:
        print(f"  WARN  {w}")
    for e in s["errors"][:40]:
        print(f"  ERROR {e}")
    print("  OK -- every field and file is classified, nothing dropped" if not s["errors"] else
          f"  {len(s['errors'])} error(s): the run cannot start until they are fixed")


def cmd_adopt(repo: Repo, ns) -> int:
    """P16: check the existing code against every open req again (deterministic checks, then conformance)."""
    if C.Lease.alive(C.Lease(repo).read()):
        print("campaign-simple: the controller is running -- stop it first.", file=sys.stderr)
        return EXIT_ERROR
    cfg, _, _ = repo.load_config()
    ledger, errors, _, _ = refresh_ledger(repo, cfg, load_plan(repo))
    if errors:
        print("\n".join(errors[:20]), file=sys.stderr)
        return EXIT_CONFIG
    n = 0
    for q in L.contract_reqs(ledger):
        if q.get("status") in ("pending", "partial") and q["class"] in L.COVER_CLASSES + (L.DATA, L.CONSTRAINT):
            q["conform"] = "adopt"
            n += 1
    ledger["adopted"] = C.iso()
    ledger.pop("adopt_p20", None)
    save_ledger(repo, ledger)
    print(f"campaign-simple: {n} open req(s) queued for the adopt check -- `campaign-simple.py start` runs it first.")
    return 0


def cmd_gdd(repo: Repo, ns) -> int:
    """`gdd add <path>`: one more GDD input next to `gdd` (new reqs land `pending`, old ones keep their state)."""
    cfg, over, _ = repo.load_config()
    if ns.action != "add" or not ns.path:
        print("usage: campaign-simple.py gdd add <path>", file=sys.stderr)
        return EXIT_CONFIG
    p = Path(ns.path)
    if not (p if p.is_absolute() else repo.root / p).exists():
        print(f"campaign-simple: {ns.path} does not exist", file=sys.stderr)
        return EXIT_CONFIG
    rel = repo.rel(p if p.is_absolute() else repo.root / p)
    plan = load_plan(repo)
    if plan is not None:
        C.write_json(repo.state_dir / f"plan.before-gdd-add-{C.stamp()}.json", plan)
    over = dict(over or {})
    extra = list((over.get("ledger") or {}).get("extraSources") or [])
    if rel not in extra:
        extra.append(rel)
    over.setdefault("ledger", {})["extraSources"] = extra
    C.write_json(repo.config_path, over)
    cfg, _, _ = repo.load_config()
    ledger, errors, warnings, _ = refresh_ledger(repo, cfg, plan)
    if errors:
        print("\n".join(errors[:20]), file=sys.stderr)
        return EXIT_CONFIG
    new = sum(1 for q in ledger["reqs"].values() if q["file"].startswith(rel) and q.get("status") == "pending")
    print(f"campaign-simple: {rel} added to the GDD input -- {new} new req(s) pending; `start` plans them.")
    return 0


def cmd_followups(repo: Repo, ns) -> int:
    ledger = load_ledger(repo)
    if ledger is None:
        print("campaign-simple: no ledger yet.")
        return 0
    fus = ledger.get("followups") or []
    if ns.action == "close":
        want = {str(x) for x in ns.items or []}
        n = 0
        for f in fus:
            if f.get("status") != "closed" and (ns.all or str(f.get("n")) in want):
                f.update(status="closed", closed_at=C.iso())
                n += 1
        back = release_blocked(ledger)
        save_ledger(repo, ledger)
        print(f"campaign-simple: {n} follow-up(s) closed"
              + (f"; {back} req(s) that waited for them go back to the conformance check on the next start" if back else ""))
        return 0
    for f in fus:
        if f.get("status") != "closed" or ns.all:
            print(f"#{f.get('n')} [{f.get('status')}] {f.get('task')}: {f.get('text')}")
    return 0


def cmd_backup(repo: Repo, ns) -> int:
    cfg, _, _ = repo.load_config()
    if ns.action == "restore":
        if C.Lease.alive(C.Lease(repo).read()):
            print("campaign-simple: the controller is running -- stop it first.", file=sys.stderr)
            return EXIT_ERROR
        ok, msg = backup_restore(repo, ns.name, ns.force)
    elif ns.action in ("push", None):
        ok, msg = backup_push(repo, cfg, ns.name)
    else:
        print("usage: campaign-simple.py backup [push|restore] [--name <dev>] [--force]", file=sys.stderr)
        return EXIT_CONFIG
    print(f"campaign-simple: {msg}")
    return 0 if ok else EXIT_ERROR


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
    if L is None:
        print("campaign-simple: .claude/scripts/campaign_simple_ledger.py is missing next to this script -- update "
              "the agent system (/update-ai or Feature Hub: the campaign-simple skill ships both files).", file=sys.stderr)
        return EXIT_CONFIG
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
    p_vc = sub.add_parser("validate-conform", help="check a conformance output file (JSON verdict)")
    p_vc.add_argument("file")
    p_ex = sub.add_parser("extract", help="build / refresh the GDD requirement ledger")
    p_ex.add_argument("--dry-run", action="store_true", help="report only, save nothing")
    p_ex.add_argument("--json", action="store_true")
    sub.add_parser("adopt", help="check the existing code against every open req (before planning)")
    p_gdd = sub.add_parser("gdd", help="gdd add <path>: one more GDD input")
    p_gdd.add_argument("action", nargs="?")
    p_gdd.add_argument("path", nargs="?")
    p_fu = sub.add_parser("followups", help="list / close follow-ups")
    p_fu.add_argument("action", nargs="?", default="list")
    p_fu.add_argument("items", nargs="*")
    p_fu.add_argument("--all", action="store_true")
    p_bk = sub.add_parser("backup", help="push / restore the per-developer state (origin branch campaign-simple/<dev>)")
    p_bk.add_argument("action", nargs="?", default="push")
    p_bk.add_argument("--name")
    p_bk.add_argument("--force", action="store_true")
    sub.add_parser("doctor", help="check the machine and the project")
    ns = ap.parse_args(argv)
    repo = Repo(Path(ns.repo)) if ns.repo else Repo.locate()
    command = ns.command or "start"
    if command == "start" and not hasattr(ns, "force"):
        ns.force = False
    handlers = {"start": cmd_start, "run": cmd_run, "status": cmd_status, "stop": cmd_stop, "retry": cmd_retry,
                "config": cmd_config, "validate-plan": cmd_validate_plan, "doctor": cmd_doctor,
                "validate-conform": cmd_validate_conform, "extract": cmd_extract, "adopt": cmd_adopt, "gdd": cmd_gdd,
                "followups": cmd_followups, "backup": cmd_backup}
    return handlers[command](repo, ns)


if __name__ == "__main__":
    sys.exit(main())
