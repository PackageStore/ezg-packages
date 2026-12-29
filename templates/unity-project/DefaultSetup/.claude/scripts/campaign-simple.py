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
    EXECUTE  per task, in order, ONE fresh headless session (opus for every tier by default; effort medium for
             XS/S, high for M, L and every retry):
             implement + write the task's tests -> Unity compile check -> source gates (`check`) -> the task's
             own tests + the boot smoke -> fix. The controller then checks the evidence itself, without any model: a
             unity_get_compilation_errors call after the last C# edit that shows no `error CS`; finished
             runs of the task's own test classes and the boot smoke (Unity MCP unity_testing_*) after
             that compile check with no failure; the task's test file holds every expected literal the planner wrote; no earlier task's test (unless a
             req of this task replaces what it pins: updates_tests / updated_tests) or the boot smoke was edited;
             work left out is declared (out_of_scope) or its reqs are not done; a preflight without a definite
             critical finding; a non-empty diff -- and commits. A failed attempt is retried on the large model + effort
             with the error brief; after execute.maxAttempts the task is parked (its work saved in
             refs/campaign-simple/parked/<id>,
             the task's own paths put back -- files dirty before the task stay) and the tasks that do not
             depend on it go on. A task commit holds only the paths changed since it started (never `git add -A`):
             `+ Feat: T012 <title>` (`+ UI:` new-ui, `+ Mon:` new-package -- the EZG push-in-session format).
    MOCKUP   (new-ui tasks, mockup.enabled) before the build: one headless drafting session writes
             TechSpec/Mockups/<Feature>/<Screen>.ui-spec.json + .html (mockup-drafter rules, the EZG kit); the
             controller approves it without a model (ui-spec-validator --mode approve, ui-review.py approve) and
             the build gets it as ground truth (new-ui guide §0a), gated by: the spec was read, left unchanged,
             and the saved prefab is a Variant of screen_template referencing every kit template the spec places.
             Mockups made before the run (mockup.source auto / existing): every approved one in
             TechSpec/Mockups/<Feature>/<Screen> is listed to the planner (a new-ui task for it names exactly that
             screen + branch) and REUSED with no drafting session; its <Screen>.ui-approval.json must bind the files
             as they are -- a mockup edited after its approval is never used, redrawn or overwritten: its screen
             builds without one until it is approved again (heal off: the run stops there). source=existing never
             drafts.
             Cheats (cheats.enabled, when the project has Features/System/GameCheat): every new-ui task lists its dev
             cheats ("<Name>: <effect>", or [] + a reason); the build adds the Cheat_<Name> methods and one button per
             cheat under a CheatMenu instance (skill feature-cheat), gated by CHEAT_MISSING (methods defined, buttons
             call them, the menu that hides them from players is there).
             Polish (polish.enabled): every new-ui build runs the designer pass (Phase D, ui-designer-pass.md) or says
             why not, and opens without a hitch (PolishRules.md §13); POLISH_MISSING asks for it ONCE per task -- like
             Phase D itself it never parks one.
    REGRESS  (no model; every tests.fullEvery tasks and before CONFORM / PLAN / DONE) the controller runs the WHOLE
             EditMode + PlayMode suite in the Editor. Red (also when the failed tests run alone) -> a regression task
             goes to the head of the queue and the suite runs again before the round ends. A test still red after 3
             regression tasks of its own goes to the owner list (never the boot smoke: the run stops).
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
    campaign-simple.py retry --set-aside        open the reqs the self-heal set aside again
    campaign-simple.py watchdog [install | remove | status | check]   (macOS: relaunch a controller that died)
    campaign-simple.py config [show | set key=value ... | unset key ... | reset | path]
    campaign-simple.py check            (the executor) source gates of the running task + the tests it has to run
    campaign-simple.py validate-plan <file>     the planner's own gate (JSON verdict)
    campaign-simple.py validate-conform <file>  the conformance session's own gate
    campaign-simple.py extract [--dry-run] [--json]   build / refresh the GDD requirement ledger
    campaign-simple.py adopt            check the existing code against every open req (before planning)
    campaign-simple.py gdd add <path>   one more GDD input (new reqs pending, old ones keep their state)
    campaign-simple.py followups [close <n>... | --all]
    campaign-simple.py gate [pass|reject --note "..."]   (a gate of the GDD only the owner can open)
    campaign-simple.py backup [push | restore [--name <dev>] [--force]]
    campaign-simple.py doctor           check the machine and the project before a long run

Config: .claude/project/campaign-simple.json (optional, project-owned; DEFAULTS below). State:
<git-common-dir>/campaign-simple/ (tasks.json, plan.json, state.json, ledger.json -- per developer, backed up
to origin branch campaign-simple/<dev> when push is on). Reports: <ledger.reportDir> (committed as
`* AI: campaign-simple ledger ...`). Logs: logs/campaign-simple/.

EXIT CODES (run / start)
------------------------
    0 done / started    1 error    2 bad config / environment    3 stuck    4 not logged in
    5 waiting for the owner (a gate of the GDD)    6 stopped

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
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve()
SCRIPT_DIR = SCRIPT_PATH.parent
sys.path.insert(0, str(SCRIPT_DIR))
import campaign as C  # noqa: E402  -- shared runtime
try:
    import campaign_simple_ledger as L  # noqa: E402  -- the GDD requirement ledger
except ImportError:  # an install that brought this file without its sibling: main() says so
    L = None

VERSION = "1.5.0"
IS_WINDOWS, IS_MAC = C.IS_WINDOWS, C.IS_MAC

TIERS = ("XS", "S", "M", "L")
SMALL_TIERS = ("XS", "S")
MEDIUM_TIERS = ("M",)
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
MOCKUP_SOURCES = ("auto", "existing", "draft")  # mockup.source: reuse approved mockups of TechSpec/Mockups or draft
NAME_RE = re.compile(r"^[A-Z][A-Za-z0-9]*$")
CHEAT_RE = re.compile(r"^([A-Z][A-Za-z0-9]*)\s*:\s*(\S.{3,})$")  # a new-ui task's `cheats` item: "<Name>: <effect>"
CHEATS_MAX = 5  # skill feature-cheat §3: a small set (2-5 buttons)
CHEAT_MENU = "CheatMenu"  # the kit prefab whose GameCheatObjectController hides the cheats from players
CHEAT_MENU_GUID = "ec2aa73aad0a4ea4ab74e7da72c63287"  # as the template ships it; a project's own .meta wins
# POLISH_MISSING: the motion a screen ships on top of the UITransition of its base (ui-designer-pass.md §D5), and a
# list never built whole in one frame (PolishRules §13).
POLISH_TWEEN_RE = re.compile(r"\.DO(?!Kill|Complete|Pause|Play|Restart|Rewind|SmoothRewind|TogglePause|Goto|Flip)"
                             r"[A-Z][A-Za-z]*\s*\(|\bDOTween\.(?:Sequence|To)\s*\(|\bTweenAnimation\b|\bUIMotion")
# motion set up on the prefab: the template's TweenAnimation.cs (guid) or a UI Motion component
TWEEN_COMPONENT_RE = re.compile(r"5284c06484784976a0ee08006eba0cac|\bUIMotion|\.TweenAnimation\b")
DESIGNER_PASS_RE = re.compile(r"designer-pass:\s*(done|skipped|reverted|failed)\b([^\n;]*)", re.I)
DESIGNER_NOTE_RE = re.compile(r"designer-pass:\s*\w+(?:\s*\([^)\n]*\))?", re.I)  # why Phase D was skipped is no deferred work
POLISH_SPAWN_RE = re.compile(r"(?<!PoolingManager\.)\bInstantiate\s*(?:<[^>]*>)?\s*\(")
POLISH_LOOP_RE = re.compile(r"\b(?:for|foreach|while)\s*\(")
POLISH_SMOOTH_RE = re.compile(r"\bUniTask\.(?:Yield|NextFrame|DelayFrame|Delay|WaitForEndOfFrame|WaitForSeconds)\s*\(|"
                              r"\bLoop(?:List|Grid|StaggeredGrid)View2?\b|\bEnhancedScroller\b|"
                              r"\bPoolingManager\b|\bObjectPool\b")
CHEAT_DEF_RE = re.compile(r"\b(?:public|private|protected|internal)\b[^;{}=()]*\bCheat_([A-Za-z0-9_]+)\s*\(")
# A persistent call as Unity saves it: `m_MethodName: X` on a plain Button, an override of two lines
# (`propertyPath: ….m_MethodName` + `value: X`) on a prefab INSTANCE -- every ButtonCheatTemplate is one.
CHEAT_CALL_RE = re.compile(r"\bm_MethodName(?::[ \t]*|[ \t]*\r?\n[ \t]*value:[ \t]*)Cheat_([A-Za-z0-9_]+)")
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
                         "compile, the task's tests, the preflight and per-req checks gate every commit, the whole test "
                         "suite runs every few tasks and at the end of a round, and conformance sessions verify every "
                         "req before DONE."),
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
    "CAMPAIGN_OWNER_GATE": ("🙋 Campaign-simple - Waiting for You",
                            "The GDD says the owner decides here before the next stage is built. Everything before the "
                            "gate is done; campaign-simple stopped and spends nothing until you answer."),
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
HEAL_KINDS = ("REGRESSION", "HEAL", "HEAL_RESTART", "SET_ASIDE", "SUPERSEDED", "TESTS_UPDATED", "MOCKUP_SKIPPED",
              "COMMIT_WAIT")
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
        "effort": "high",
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
        "smallEffort": "medium",
        "mediumModel": "opus",        # M tasks, first attempt
        "mediumEffort": "high",
        "largeModel": "opus",         # L tasks, and every retry of any tier
        "largeEffort": "high",
        "maxAttempts": 2,             # sessions per task before it is parked
        "inactivityMinutes": 45,
        "hardTimeoutMinutes": 240,
    },
    "mockup": {
        "enabled": True,              # new-ui tasks: draft + auto-approve a spec-first mockup before the build
        "model": "opus",              # EZG: the mockup-drafter agent's model (opus is the floor)
        "effort": "high",
        "maxAttempts": 2,             # drafting sessions per screen; still failing -> the task builds without one
        "source": "auto",             # auto: reuse the approved mockup of the screen (TechSpec/Mockups), draft the rest
                                      # existing: never draft (no mockup -> builds without one) · draft: always draft
        "inactivityMinutes": 30,
        "hardTimeoutMinutes": 90,
    },
    "cheats": {
        "enabled": True,              # new-ui tasks list the feature's dev cheats; gate: Cheat_* methods + menu buttons
    },
    "polish": {
        "enabled": True,              # new-ui builds run the designer pass (or say why not) and open without a hitch;
                                      # gate POLISH_MISSING, asked once per task
    },
    "tests": {
        "enabled": True,              # gate: tests after the compile check, every task
        "perTask": "own",             # own: a task runs its own test classes + the boot smoke, the controller runs the
                                      # whole suite · full: every task runs the whole EditMode + PlayMode suite
        "playPerTask": 5,             # PlayMode tests one task should write at most (`check` prints a note above it)
        "fullEvery": 10,              # tasks between two whole suites of the controller (each round also ends with one)
        "smoke": True,                # the controller adds the PlayMode boot smoke when it is missing
        "smokeSeconds": 8,            # how long the boot smoke lets the first build scene run
    },
    "heal": {
        "enabled": True,              # never stop on a stuck state: recover, re-plan, or set the req aside for the owner
        "maxRounds": 2,               # heal rounds of a parked task (its work restored, a fresh budget) before it is re-planned
        "verify": True,               # a session log without gate evidence: the controller compiles + runs the suite itself
    },
    "leanContext": True,              # only .mcp.json servers, no claude.ai connectors, no skill listing, no subagents
    "push": True,                     # push each task commit when an origin remote exists
    "notify": True,                   # Discord notices through notify.ps1 / notify.sh (DISCORD_* in .env)
    "maxUsageWaitMinutes": 720,       # longest single wait for a usage-limit reset
    "usageProbeMinutes": 30,          # during that wait, one tiny request this often: the limit may open early (0 = off)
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
    "execute.smallEffort": ("enum", C.EFFORTS),
    "execute.mediumModel": ("model", None),
    "execute.mediumEffort": ("enum", C.EFFORTS),
    "execute.largeModel": ("model", None),
    "execute.largeEffort": ("enum", C.EFFORTS),
    "execute.maxAttempts": ("int", (1, 10)),
    "execute.inactivityMinutes": ("int", (5, 1440)),
    "execute.hardTimeoutMinutes": ("int", (10, 10080)),
    "mockup.enabled": ("bool", None),
    "mockup.model": ("model", None),
    "mockup.effort": ("enum", C.EFFORTS),
    "mockup.maxAttempts": ("int", (1, 5)),
    "mockup.source": ("enum", MOCKUP_SOURCES),
    "mockup.inactivityMinutes": ("int", (5, 1440)),
    "mockup.hardTimeoutMinutes": ("int", (10, 1440)),
    "cheats.enabled": ("bool", None),
    "polish.enabled": ("bool", None),
    "tests.enabled": ("bool", None),
    "tests.perTask": ("enum", ("own", "full")),
    "tests.playPerTask": ("int", (1, 100)),
    "tests.fullEvery": ("int", (1, 100)),
    "tests.smoke": ("bool", None),
    "tests.smokeSeconds": ("int", (2, 120)),
    "heal.enabled": ("bool", None),
    "heal.maxRounds": ("int", (0, 10)),
    "heal.verify": ("bool", None),
    "leanContext": ("bool", None),
    "push": ("bool", None),
    "notify": ("bool", None),
    "maxUsageWaitMinutes": ("int", (5, 10080)),
    "usageProbeMinutes": ("int", (0, 1440)),
}

EXIT_DONE, EXIT_ERROR, EXIT_CONFIG, EXIT_STUCK, EXIT_AUTH, EXIT_OWNER, EXIT_STOPPED = 0, 1, 2, 3, 4, 5, 6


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


def exec_route(e: dict, tier, attempt: int) -> tuple:
    """(model, effort) of one task session: first attempt by tier (XS/S small, M medium); L and every retry large."""
    if attempt == 1 and tier in SMALL_TIERS:
        return e["smallModel"], e["smallEffort"]
    if attempt == 1 and tier in MEDIUM_TIERS:
        return e["mediumModel"], e["mediumEffort"]
    return e["largeModel"], e["largeEffort"]


def exec_routes_text(e: dict) -> str:
    return (f"XS/S {e['smallModel']}/{e['smallEffort']}, M {e['mediumModel']}/{e['mediumEffort']}, "
            f"L + retries {e['largeModel']}/{e['largeEffort']}")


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

    def git(self, *args, timeout: int = 180, env: dict | None = None) -> subprocess.CompletedProcess:
        """A call that never ends is a failed call (a push that hangs after the commit must not crash the run), and
        none waits for a password nobody types."""
        cmd, began = ["git", *args], time.time()
        p = subprocess.Popen(cmd, cwd=str(self.root), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             encoding="utf-8", errors="replace", env=dict(os.environ, GIT_TERMINAL_PROMPT="0", **(env or {})),
                             start_new_session=not IS_WINDOWS)  # a group of its own: its hooks and filters end with it

        def end() -> None:  # asked first: a killed git leaves its index.lock behind (Windows cannot ask)
            killed = IS_WINDOWS
            if IS_WINDOWS:
                C.kill_tree(p.pid)
            else:
                for sig in (signal.SIGTERM, signal.SIGKILL):
                    killed = sig == signal.SIGKILL
                    try:
                        os.killpg(p.pid, sig)
                        p.wait(timeout=10)
                        break
                    except subprocess.TimeoutExpired:
                        pass
                    except OSError:
                        break
            if killed:
                self.drop_lock(began, env)

        try:
            out, err = p.communicate(timeout=timeout)
            return subprocess.CompletedProcess(cmd, p.returncode, out, err)
        except subprocess.TimeoutExpired:
            end()
            if not IS_WINDOWS:  # not read to the end: a child of git may still hold them (Windows: a thread reads them)
                p.stdout.close()
                p.stderr.close()
            return subprocess.CompletedProcess(cmd, 124, "", f"git {args[0]} timed out after {timeout}s")
        except BaseException:
            end()
            raise

    def drop_lock(self, began: float, env: dict | None = None) -> None:
        """The index.lock a killed git call left: one written since that call began which nobody touches or removes for 5 s
        (the dev's own git may hold it too)."""
        if (env or {}).get("GIT_INDEX_FILE"):
            return
        r = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=str(self.root), capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        lock = Path(r.stdout.strip() or str(self.common_dir)) / "index.lock"
        try:
            was = lock.stat()
            if was.st_mtime < began - 2:
                return
            time.sleep(5)
            now = lock.stat()
            if (now.st_mtime_ns, now.st_size) == (was.st_mtime_ns, was.st_size):
                lock.unlink()
        except OSError:
            pass  # none was left, or it is gone already

    @staticmethod
    def locate(start: Path | None = None) -> "Repo":
        return Repo(C.Repo.find(start or SCRIPT_DIR).root)

    def load_config(self) -> tuple:
        over = C.read_json(self.config_path, {}) if self.config_path.exists() else {}
        problems = []
        if self.config_path.exists() and not isinstance(over, dict):
            problems.append(f"{self.rel(self.config_path)} is not a JSON object -- using the defaults")
            over = {}
        legacy = over.get("execute")
        if isinstance(legacy, dict) and "effort" in legacy:  # <= 1.3.x: one effort for every task session
            ex = {k: v for k, v in legacy.items() if k != "effort"}
            for k in ("smallEffort", "mediumEffort", "largeEffort"):
                ex.setdefault(k, legacy["effort"])
            over = {**over, "execute": ex}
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


SUPERSEDED = "superseded"  # a task the self-heal gave up on: its reqs went back to the planner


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
    notes = number_decisions((plan or {}).get("notes") or [], L.reserved_decision_ids(merged, cfg))
    merged["decisions"] = sorted(set(merged.get("decisions") or []) | L.decision_ids(notes))
    notes, _ = L.apply_owner_decisions(merged, cfg, notes)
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
# The scene the Unity Test Framework writes for a PlayMode run and deletes by itself a moment after the run ended.
TEST_SCENE_RE = re.compile(r"^Assets/InitTestScene[^/]*\.unity(?:\.meta)?$")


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
    """{path: content hash | <deleted>} of every dirty path (untracked files one by one). Raises when git cannot tell:
    an empty answer would make the dev's own files look like the task's."""
    for n in range(3):
        r = repo.git("status", "--porcelain", "-z", "--untracked-files=all", "--no-renames")
        if r.returncode == 0:
            break
        time.sleep(n)
    else:
        raise RuntimeError(f"git status failed: {C.short(r.stderr or r.stdout, 300)}")
    out = {}
    for tok in r.stdout.split("\0"):
        if len(tok) < 4:
            continue
        path = tok[3:]
        if tok[0] in "?A" and TEST_SCENE_RE.match(path):  # new, staged or not
            continue
        p = repo.root / path
        out[path] = _sha256(p)[:16] if p.is_file() else DELETED
    return out


def task_scope(repo: Repo, pre: dict, allow_meta: bool = False) -> dict:
    """What belongs to the task's commit: every path dirty now that was clean when the task started, or
    whose content changed since. Pre-dirty files left as they were and agent-system files stay out."""
    now = dirty_snapshot(repo)
    out = {"paths": [], "watch": [], "meta": [], "untouched": []}
    for path, h in sorted(now.items()):
        if path in (pre or {}) and (pre[path] == h or not h or not pre[path]):  # "" = unreadable then or now: the dev's
            out["untouched"].append(path)
        elif is_meta(path) and not allow_meta:
            out["meta"].append(path)
        else:
            out["paths"].append(path)
            if path in (pre or {}):
                out["watch"].append(path)
    return out


def home_branch(repo: Repo, state) -> str | None:
    """The branch this campaign commits on: HEAD's, or while HEAD is on none the one the last run was on."""
    here = (repo.git_out("symbolic-ref", "-q", "HEAD") or "")[len("refs/heads/"):]
    last = state.get("home_branch") or ""
    if not here and f"branch refs/heads/{last}" in repo.git("worktree", "list", "--porcelain").stdout.split("\n"):
        last = ""  # state.json is shared by all worktrees: that branch is checked out in another one
    return here or (last if last and repo.git_out("rev-parse", "--verify", "-q", f"refs/heads/{last}") else None)


def git_operation(repo: Repo) -> str:
    """The merge / rebase / cherry-pick / stash pop somebody has not finished in this checkout, "" = none. Its files look
    like the task's, and a `git reset` would forget it. The same for a HEAD that left the branch the run started on
    (repo.home_branch) for no branch at all: a commit there would be lost."""
    d = Path(repo.git_out("rev-parse", "--absolute-git-dir") or repo.common_dir)
    for f in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD"):
        if (d / f).exists():
            return f"a git operation is in progress in this checkout ({f}): finish or abort it"
    if any((d / f).is_dir() for f in ("rebase-merge", "rebase-apply")) and not repo.git_out("symbolic-ref", "-q", "HEAD"):
        return "a git operation is in progress in this checkout (rebase): finish or abort it"
    if repo.git("ls-files", "-u", "-z").stdout:
        return "a git operation is in progress in this checkout (conflicts nobody resolved): resolve them and `git add` them"
    home = getattr(repo, "home_branch", None)
    if home and not repo.git_out("symbolic-ref", "-q", "HEAD"):
        return f"a git operation is in progress in this checkout (HEAD is on no branch): `git switch {home}` ends it"
    return ""


def unstage(repo: Repo) -> None:
    if not git_operation(repo):
        repo.git("reset", "-q")


def git_add(repo: Repo, paths: list, env: dict | None = None) -> dict:
    """`git add` of exactly these paths -> {path: error} of those git could not add. One bad path never keeps the others
    out, and a path that is gone (an untracked file deleted since the scope was read) is no error."""
    bad = {}
    for i in range(0, len(paths), 100):
        chunk = paths[i:i + 100]
        r = repo.git("--literal-pathspecs", "add", "-A", "--", *chunk, env=env, timeout=900)
        if r.returncode == 0:
            continue
        if r.returncode == 124:  # it hangs: not once more per file
            bad.update(dict.fromkeys(paths[i:], r.stderr))
            break
        for p in chunk:
            r = repo.git("--literal-pathspecs", "add", "-A", "--", p, env=env, timeout=900)
            if r.returncode != 0 and repo.git("check-ignore", "-q", "--", p, env=env).returncode == 0:
                r = repo.git("--literal-pathspecs", "add", "-f", "--", p, env=env, timeout=900)  # the session forced it in
            gone = r.returncode != 0 and not os.path.lexists(repo.root / p) and \
                not repo.git("--literal-pathspecs", "ls-files", "--", p, env=env).stdout.strip()
            if r.returncode != 0 and not gone:
                bad[p] = C.short((r.stderr or r.stdout).strip() or f"git add {p}: exit {r.returncode}", 600)
    return bad


def stage_paths(repo: Repo, paths: list, errors: list | None = None) -> list:
    """Stage exactly `paths` (the index is reset first) -> [(code, path)] of the staged change. What git could not do
    goes to `errors`: an empty answer alone never means "nothing changed"."""
    bad = []
    op = git_operation(repo)
    if op:
        if errors is not None:
            errors.append(op)
        return []
    r = repo.git("reset", "-q")
    if r.returncode not in (0, 1):
        bad.append(C.short(r.stderr or r.stdout, 600) or f"git reset: exit {r.returncode}")
    else:
        bad += dict.fromkeys(git_add(repo, paths).values())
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
    else:
        bad.append(C.short(r.stderr or r.stdout, 600) or f"git diff: exit {r.returncode}")
    if errors is not None:
        errors += bad
    return out


def save_paths(repo: Repo, paths: list, ref: str, message: str) -> list:
    """Save the current content of `paths`, and of nothing else, as a commit on `ref` -> the paths that are really in
    it: only those may be reverted. An older save on the same ref stays reachable (second parent). Raises when git
    cannot write the commit."""
    idx = repo.state_dir / "park.index"
    env = {"GIT_INDEX_FILE": str(idx)}

    def clean() -> None:
        for f in (idx, idx.with_name(idx.name + ".lock")):  # the lock of a call that was killed would block the next one
            try:
                f.unlink()
            except OSError:
                pass

    def git(*args) -> str:
        r = repo.git(*args, env=env, timeout=300)
        if r.returncode != 0:
            raise RuntimeError(f"git {args[0]}: {C.short(r.stderr or r.stdout, 300) or r.returncode}")
        return r.stdout.strip()

    clean()
    try:
        git("read-tree", "HEAD")
        git_add(repo, paths, env)
        tree = git("write-tree")
        old = repo.git_out("rev-parse", "--verify", "-q", ref)
        commit = git("commit-tree", tree, "-p", "HEAD", *(["-p", old] if old else []), "-m", message)
        git("update-ref", ref, commit)
    finally:
        clean()
    r = repo.git("diff", "--name-only", "--no-renames", "-z", f"{ref}^", ref)
    if r.returncode != 0:
        raise RuntimeError(f"git diff: {C.short(r.stderr, 300)}")
    saved = set(r.stdout.split("\0"))
    return [p for p in paths if p in saved]


def drop_empty_dirs(repo: Repo, paths: list) -> None:
    """The folders that are empty without these deleted files go too: Unity writes a new .meta for one that stays. A folder
    whose .meta is still there belongs to the project."""
    for d in sorted({d for p in paths for d in Path(p).parents if len(d.parts) > 1}, key=lambda d: -len(d.parts)):
        full = repo.root / d
        if full.with_name(full.name + ".meta").exists():
            continue
        try:
            rest = [x for x in full.iterdir()]
            if all(x.name in (".DS_Store", "Thumbs.db", "desktop.ini") for x in rest):
                for x in rest:
                    x.unlink()
                full.rmdir()
        except OSError:
            pass


def unity_folder_meta(repo: Repo, ref: str, p: str) -> bool:
    """A folder's .meta that only the saved work has: the one on disk is Unity's, written while the work was off the tree."""
    return p.endswith(".meta") and (repo.root / p[:-5]).is_dir() and not repo.git_out("rev-parse", "--verify", "-q", f"HEAD:{p}") \
        and bool(repo.git_out("rev-parse", "--verify", "-q", f"{ref}:{p}"))


def revert_paths(repo: Repo, paths: list) -> list:
    """Put task-scoped paths back to HEAD (a tracked file restored, a new file removed), nothing else -> the paths that
    could not be put back (a locked index, a file another program holds): those are left as they are."""
    left, gone, hung = [], [], 0
    for i in range(0, len(paths), 100):
        chunk = paths[i:i + 100]
        r = repo.git("--literal-pathspecs", "reset", "-q", "--", *chunk)
        ls = repo.git("--literal-pathspecs", "ls-tree", "-r", "-z", "--name-only", "HEAD", "--", *chunk)
        if r.returncode not in (0, 1) or ls.returncode != 0:
            left += chunk
            continue
        tracked = set(ls.stdout.split("\0"))
        for p in chunk:
            if p in tracked:
                code = repo.git("--literal-pathspecs", "checkout", "HEAD", "--", p).returncode if hung < 3 else 124
                hung += code == 124  # 3 calls that never end: the others would not either
                if code != 0:
                    left.append(p)
                continue
            try:
                (repo.root / p).unlink()
                gone.append(p)
            except (FileNotFoundError, NotADirectoryError):
                gone.append(p)  # gone, or its folder is a file again
            except OSError:
                left.append(p)
    drop_empty_dirs(repo, gone)
    return left


# --------------------------------------------------------------------------- ledger-mode plan validation
REPLACE_RE = re.compile(r"\b(replac(?:e|es|ed|ing)|re-?skin(?:s|ned|ning)?|instead of)\b", re.I)
INFRA_RE = re.compile(r"\b(server|backend|cloud|worker|supabase|firebase|remote config|ad unit|sdk|store|receipt|"
                      r"push|att\b|ump\b|gdpr|consent|leaderboard service|play games|game center|mediation|"
                      r"api key|endpoint|url|app id|bundle id)\b", re.I)
DEFERRAL_RE = re.compile(r"\b(later task|in a later|left for (?:a )?later|comes? in (?:a )?later|not (?:yet )?"
                         r"(?:implemented|wired|built|hooked up|connected)|stub(?:bed)? (?:out|for now)|for now)\b",
                         re.I)
TEST_SKIP_RE = re.compile(r"[\[,]\s*(?:Ignore|Explicit)\b\s*[(\],]|\bAssert\s*\.\s*(?:Ignore|Inconclusive|Pass)\s*\(")
TEST_NAME_RE = re.compile(r"\bpublic\s+(?:async\s+)?(?:void|IEnumerator|Task|UniTask)\s+(\w+)\s*\(")
# A commit git itself could not make: no session can fix that, so it costs the task no attempt (seen: git-lfs stubs
# had replaced the machine's hooks). A hook that rejects the CONTENT of the change matches none of these.
COMMIT_ENV_RE = re.compile(
    r"index\.lock|another git process|cannot lock ref|unable to (?:create|write|append to|unlink)|insufficient permission"
    r"|no space left|disk quota exceeded|read-only file system|cannot allocate memory|too many open files"
    r"|resource temporarily unavailable|should be run through git's|git lfs (?:update|install)\b"
    r"|configured for git lfs but|(?:clean|smudge|process) filter\b.*\bfailed|external filter\b.*\bfailed"
    r"|gpg failed|failed to sign|gpg: signing|please tell me who you are|unable to auto-detect email"
    r"|command not found|not found on your path|bad interpreter|cannot (?:exec|run|spawn)\b"
    r"|^git [\w-]+ timed out after \d+s|^git status failed:|^a git operation is in progress", re.I)
COMMIT_ENV_TRIES = 20  # 30 s, 1, 2, 4, 8 min, then every 15 min: about 4 hours before it needs a person
# A deferral sentence about work a lean session cannot do (EZG follow-ups: `need localize|art|model`) is a
# declared follow-up, not hidden unfinished work.
ART_RE = re.compile(r"\b(need (?:localize|art|model)|locali[sz](?:e|ed|ation)|translations?|art|sprite|icon|sfx|"
                    r"audio|sound|music|3d model|mesh|placeholder (?:art|sprite|icon|image|model))\b", re.I)


def number_decisions(notes: list, reserved=()) -> list:
    """Give every `Decision: …` of an earlier version an id (D01, D02, …) so the owner and the conformance
    sessions can name it -- a Decision written inside another note first gets a note of its own. Ids in
    `reserved` (used before, approved or rejected by the owner) are never given again. Labels (resolves /
    deviates) are the planner's to add."""
    notes = L.split_decisions(notes)
    used = L.decision_ids(notes) | {str(x).upper() for x in reserved}
    out = []
    for n in notes:
        d = L.parse_decision(n)
        if d and not d["id"]:
            nid = L.next_decision_id(used)
            used.add(nid)
            n = re.sub(r"^\s*Decision\s*:", f"Decision {nid}:", n, count=1, flags=re.I)
        out.append(n)
    return out


def note_ceiling(lim: dict, plan: dict | None) -> int:
    """At most plan.maxNotes notes -- or as many as the plan already keeps (an earlier version kept more):
    the planner is never forced to drop shared decisions to fit."""
    return max(lim["notes"], len((plan or {}).get("notes") or []))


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


def validate_decisions(notes: list, ledger: dict, cfg: dict, data: dict, plan: dict | None = None) -> list:
    errs, ids = [], set()
    tagged = by_tag(ledger)
    lim = plan_limits(cfg)
    prev = L.decision_ids((plan or {}).get("notes") or [])
    retired = L.reserved_decision_ids(ledger, cfg) - prev
    free = L.next_decision_id(L.reserved_decision_ids(ledger, cfg) | prev | L.decision_ids(notes))
    for i, n in enumerate(notes):
        if L.mid_note_decision(n):
            errs.append(f"notes[{i}]: one Decision per note, at its start -- move the `Decision …:` inside "
                        f"{C.short(n, 80)!r} into a note of its own (with its id and label)")
        if not re.match(r"^\s*Decision\b", n, re.I):
            continue
        d = L.parse_decision(n)
        where = f"notes[{i}]"
        if not d or not d["id"]:
            errs.append(f"{where}: a Decision is `Decision D<nn>: <value> - <why> [resolves: R…]` or "
                        f"`[deviates: R…]` -- give it an id (the next free one is {free})")
            continue
        if d["id"] in ids:
            errs.append(f"{where}: Decision id {d['id']} is used twice")
        if d["id"] in retired:
            errs.append(f"{where}: Decision id {d['id']} was used before (an earlier Decision, or one the owner "
                        f"approved / rejected) -- ids are never reused: take {free}")
        ids.add(d["id"])
        if not d["resolves"] and not d["deviates"]:
            errs.append(f"{where}: Decision {d['id']} carries no label -- `[resolves: R…]` when the GDD leaves the "
                        "value open, `[deviates: R…]` when it replaces what the GDD states")
        for t in d["resolves"] + d["deviates"]:
            if t not in tagged:
                errs.append(f"{where}: Decision {d['id']} names {t!r}, which is not a req of the ledger")
        for t in d["resolves"]:
            q = tagged.get(t)
            other = L.contradicting_numbers(d["text"], q["text"]) if q and t not in d["deviates"] else []
            if other:
                errs.append(f"{where}: Decision {d['id']} states {', '.join(other)} where {t} says otherwise "
                            f"({L._short(q['text'], 120)}) -- that replaces the GDD: tag it `[deviates: …]` (or keep "
                            "the GDD value)")
        if lim["decisions"] == "ask":
            for t in d["deviates"]:
                q = tagged.get(t)
                grp = L.forbidden_group(q, d["text"]) if q else ""
                if grp:
                    errs.append(f"{where}: Decision {d['id']} deviates from the GDD in a forbidden group ({grp}) while "
                                "plan.decisions=ask -- put it in `questions` (the owner answers) instead")
    return errs


def owner_gate_errors(gate, tagged: dict) -> list:
    """`owner_gate` of a planner output: the GDD itself makes the owner decide before the next stage is built."""
    if not isinstance(gate, dict):
        return ["owner_gate: {\"reqs\": [\"R…\"], \"quote\": …, \"ask\": …} -- leave it out when there is no gate"]
    errs, tags = [], gate.get("reqs")
    if not isinstance(tags, list) or not tags or not all(isinstance(t, str) for t in tags):
        return ["owner_gate.reqs: the open req tag(s) (R…) whose text states the gate"]
    for t in tags:
        if t not in tagged:
            errs.append(f"owner_gate.reqs: {t!r} is not a req of the ledger")
        elif tagged[t].get("status") not in ("pending", "partial"):
            errs.append(f"owner_gate.reqs: {t} is {tagged[t].get('status')} -- that gate is behind us, plan the next stage")
    quote = L.norm_text(gate.get("quote")).lower()
    if len(quote) < 20 or not any(quote in L.norm_text((tagged.get(t) or {}).get("text")).lower() for t in tags):
        errs.append("owner_gate.quote: the GDD sentence (>= 20 characters, verbatim from one of owner_gate.reqs) that makes "
                    "the owner decide first")
    if len(L.norm_text(gate.get("ask"))) < 20:
        errs.append("owner_gate.ask: what the owner has to do or decide, in one or two plain sentences")
    return errs


def moved_spec_errors(tasks: list, new: list) -> list:
    """A planned test spec that calls what an earlier task's spec calls and expects another value: the earlier test
    fails as soon as this task is right, so the plan names it in `updates_tests` (the last task that set it)."""
    pins, errs = {}, []
    for i, t in enumerate([*tasks, *new]):
        if not isinstance(t, dict) or t.get("status") == SUPERSEDED:
            continue
        upd = t.get("updates_tests") if isinstance(t.get("updates_tests"), list) else []
        for s in t.get("tests") if isinstance(t.get("tests"), list) else []:
            if not isinstance(s, dict) or not s.get("call") or s.get("expect") is None:
                continue
            key = (re.sub(r"\s+", "", str(s["call"])), s.get("mode") or "EditMode")
            val = str(s["expect"]).strip()
            old = pins.get(key)
            if i >= len(tasks) and old and old[0] != t.get("id") and old[1] != val and old[0] not in upd:
                errs.append(f"tasks[{i - len(tasks)}].updates_tests: `{s['call']}` == `{val}` here, but the test of "
                            f"{old[0]} pins `{old[1]}` -- add \"{old[0]}\" (this task changes that value), or keep the "
                            "value")
            pins[key] = (t.get("id"), val)
    return errs


def validate_ledger_batch(data, plan: dict | None, tasks: list, batch_size: int, require_tests: bool,
                          ledger: dict, cfg: dict, first: int, slice_tags: list | None,
                          ui_env: dict | None = None) -> list:
    """Errors of a planner output in ledger mode (doc layer 2: every req of the slice is covered by a task or
    resolved to a checked final state; ceilings of P17; Decisions of P10; the P3 / P13 traces). ui_env: the
    project's new-ui contract (existing mockups, cheats -- see ui_env())."""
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
    elif len(notes) > note_ceiling(lim, plan):
        errs.append(f"notes: {len(notes)} entries -- keep at most {note_ceiling(lim, plan)} (merge or drop stale "
                    "ones; never drop a Decision)")
    else:
        kept = {L.note_core(n) for n in (plan or {}).get("notes") or []}
        long = [i for i, n in enumerate(notes) if len(L._DEC_TAG_RE.sub("", n)) > 400 and L.note_core(n) not in kept]
        if long:
            errs.append(f"notes{long[:5]}: a new or rewritten note is at most 400 characters (labels not counted)")
    errs += validate_decisions(notes, ledger, cfg, data, plan)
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
    seen_screens = set()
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
            errs += new_ui_errors(t, where, ui_env, seen_screens)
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
    errs += moved_spec_errors(tasks, new)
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
    gate = data.get("owner_gate")
    if gate is not None:
        bad = owner_gate_errors(gate, tagged)
        errs += bad
        errs += [f"owner_gate.reqs: {t} is covered or resolved in this same output -- it waits for the owner"
                 for t in (gate.get("reqs") or [] if not bad else []) if t in covered or t in res]
        if not bad:
            return errs  # what is left of the slice waits behind the gate: neither overdue nor forgotten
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
                   slice_tags: list | None = None, ui_env: dict | None = None) -> list:
    """Errors of a planner output (empty = ok). Same check for the planner itself and the controller.
    require_tests: every task carries `tests` (the test gate is on); specs given anyway are always checked.
    ui_env (ui_env()): new-ui tasks name existing mockups exactly and decide `cheats`; None = no check.
    With a ledger: the ledger-mode contract (covers / resolutions / Decisions); without: the legacy section map."""
    if ledger is not None:
        return validate_ledger_batch(data, plan, tasks, batch_size, require_tests, ledger, cfg or DEFAULTS,
                                     first if first is not None else next_task_number(tasks), slice_tags, ui_env)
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
    seen_screens = set()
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
            errs += new_ui_errors(t, where, ui_env, seen_screens)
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


UI_TASK_KEYS = ("screen", "branch", "cheats", "cheats_reason")  # new-ui tasks only


def ui_task_keys(entry: dict, t: dict) -> None:
    """Keep the new-ui fields a task really has (only on new-ui tasks)."""
    for k in UI_TASK_KEYS:
        if entry.get("workflow") != "new-ui" or k not in t:
            entry.pop(k, None)


def merge_batch(repo: Repo, data: dict, round_no: int) -> list:
    tasks = load_tasks(repo)
    added = []
    for t in data.get("tasks") or []:
        entry = {k: t.get(k) for k in ("id", "title", "tier", "workflow", "goal", "context", "criteria",
                                       "depends_on", "sections", "tests", "updates_tests") + UI_TASK_KEYS}
        entry["tests"] = entry.get("tests") or []
        entry["updates_tests"] = entry.get("updates_tests") or []
        ui_task_keys(entry, t)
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
                                       "depends_on", "covers", "covers_data", "tests", "updates_tests") + UI_TASK_KEYS}
        for k in ("covers", "covers_data", "tests", "updates_tests", "depends_on", "context"):
            entry[k] = entry.get(k) or []
        ui_task_keys(entry, t)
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
    gate = data.get("owner_gate")
    if gate:
        ledger["owner_gate"] = {"reqs": list(gate["reqs"]), "quote": L.norm_text(gate["quote"]),
                                "ask": L.norm_text(gate["ask"]), "round": round_no, "at": C.iso()}
    else:
        ledger.pop("owner_gate", None)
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
    """(kind, task|None, reason) -- derived from disk every turn. kind: EXECUTE | PLAN | CONFORM | OWNER | STUCK | DONE.
    With a ledger: PLAN while reqs are open, CONFORM while built reqs wait for their check (end of a round, then
    one final pass), DONE when every req is in a final state (the reason names the outcome)."""
    by_id = {t.get("id"): t for t in tasks}
    for t in tasks:
        if t.get("status") == "running":
            return "EXECUTE", t, f"resume {t['id']} {t.get('title', '')} (attempt {int(t.get('attempts') or 0) + 1})"
    for t in tasks:
        if t.get("status") == "pending":
            deps = [by_id.get(d) for d in t.get("depends_on") or []]
            if all(d and d.get("status") in ("done", SUPERSEDED) for d in deps):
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
        gate = L.gate_waiting(ledger)
        # work of the gate's own round that came back incomplete is still this side of the gate: plan its fix
        if gate and not any(q.get("status") == "partial" and int(q.get("planned_round") or 0) >= int(gate.get("round") or 0)
                            for q in todo):
            return "OWNER", None, f"{gate['ask']} ({len(todo)} req(s) wait behind this gate of the GDD)"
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
    if t.get("status") == SUPERSEDED:
        bits += (" · given up: its reqs are open again, plan them split differently"
                 + (f" (its unfinished code: `git diff {t['parked_ref']}^ {t['parked_ref']}`)" if t.get("parked_ref") else ""))
    if t.get("status") in ("parked", SUPERSEDED) and t.get("last_error"):
        bits += f" · parked because: {C.short(t['last_error'], 200)}"
    return "- " + bits


def plan_ui_lines(repo: Repo, cfg: dict) -> list:
    """THIS RUN lines of the new-ui contract: whether validate-plan requires cheats here, and the mockups that
    already exist (each reused as it is)."""
    env = ui_env(repo, cfg)
    off = "" if env["cheats"] else (" · OFF, leave out: cheats (" + (
        "cheats.enabled=false" if not C.get_path(cfg, "cheats.enabled") else "no GameCheat feature in this project") + ")")
    return ["- new-ui fields required this run: screen, branch" + (", cheats" if env["cheats"] else "") + off] \
        + inventory_lines(env["inventory"], env["source"])


def build_plan_prompt(repo: Repo, cfg: dict, round_no: int, out: Path, plan: dict | None, tasks: list,
                      repair: list | None) -> str:
    py = repo.py()
    validate = f"{py} .claude/scripts/campaign-simple.py validate-plan {repo.rel(out)}"
    lim = plan_limits(cfg)
    fixed = template(repo, "plan.md", tests_active(repo, cfg), BATCH=str(cfg["plan"]["batchSize"]), PY=py,
                     TESTS_DIR=repo.tests_rel(), SPEC_MAX=str(TEST_SPEC_MAX), PLAY_MAX=str(C.get_path(cfg, "tests.playPerTask")),
                     MAX_NOTES=str(note_ceiling(lim, plan)),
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
    lines += plan_ui_lines(repo, cfg)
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
                     TESTS_DIR=repo.tests_rel(), SPEC_MAX=str(TEST_SPEC_MAX), PLAY_MAX=str(C.get_path(cfg, "tests.playPerTask")),
                     MAX_NOTES=str(note_ceiling(lim, plan)),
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
             f"- next free Decision id: "
             f"{L.next_decision_id(L.reserved_decision_ids(ledger, cfg) | L.decision_ids((plan or {}).get('notes')))} "
             "(ids are never reused, the owner's rejected ones included)",
             f"- ledger: {sum(v for k, v in c.items() if k != 'removed')} req(s) · open {c['pending'] + c['partial']} "
             f"(partial {c['partial']}) · planned {c['planned']} · built {c['built']} · verified {c['verified']} · "
             f"slice below: {len(sl['build'])} req(s), weight {sl['weight']:g}, {len(sl['data'])} data req(s)"]
    lines += plan_ui_lines(repo, cfg)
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
    answers = ledger.get("gate_answers") or []
    if answers:
        lines += ["", "### The owner's answers to gates of the GDD -- they outrank a note that still waits for one"]
        lines += [f"- {a['at']} {a['answer'].upper()} ({', '.join(a['reqs'])}): \"{C.short(a['quote'], 240)}\""
                  + (f" -- the owner says: {C.short(a['note'], 600)}" if a.get("note") else "")
                  + (" -> plan the later stages" if a["answer"] == "passed" else
                     " -> plan what the note asks for on the gated stage, then set `owner_gate` again") for a in answers[-5:]]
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
    fixed = template(repo, "execute.md", tests, PY=repo.py(), KNOWLEDGE=knowledge_index(repo), TESTS_DIR=tdir,
                     PLAY_MAX=str(((cfg or {}).get("tests") or {}).get("playPerTask") or DEFAULTS["tests"]["playPerTask"]))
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
        lines += ["", f"No mockup for this screen ({C.short(m.get('last_error') or 'drafting failed', 200)}) — "
                      "build from the goal, `.claude/docs/ArtStyle.md` and the UI kit, still from kit templates on a "
                      "`screen_template` Variant."]
    if task.get("workflow") == "new-ui":
        lines += cheat_lines(task)
        if polish_active(cfg or DEFAULTS):
            lines += polish_lines(task)
    if tests:
        specs = [s for s in task.get("tests") or [] if isinstance(s, dict)]
        if specs:
            lines += ["", f"Tests to write (step 4) — `{tdir}/<Mode>/{task['id']}_<Name>Tests.cs`, one assert per "
                          "spec, the expected value written exactly as given:"]
            lines += [f"- [{s.get('mode') or 'EditMode'}] `{s.get('call')}` == `{s.get('expect')}`" for s in specs]
        else:
            lines += ["", "Tests: no value spec for this task — still run the tests (step 4); add a "
                          f"`{task['id']}_*Tests.cs` only for pure logic you wrote."]
        if task.get("updates_tests"):
            lines += ["", f"This task changes values that tests of {', '.join(task['updates_tests'])} pin: you may "
                          "edit those test files — only the asserts these criteria change."]
        if scaffold_new:
            lines += ["", f"The test scaffold under `{tdir}/` (asmdefs + `{SMOKE_FILE}`) is new and lands in this "
                          "task's commit: it must compile and pass with your change. Never edit or delete the boot "
                          "smoke; add an asmdef reference only when a test needs it."]
    lines += heal_lines(task)
    if attempt > 1 and task.get("last_error"):
        lines += ["", f"## Attempt {attempt} — the previous attempt was rejected:", task["last_error"].strip()]
    elif task.get("last_error"):
        lines += ["", "## An earlier run parked this task because:", task["last_error"].strip()]
        if not task.get("restored"):
            lines.append("Its partial work is not in the tree; start fresh and avoid that failure.")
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


def mockup_base(task: dict) -> str:
    """TechSpec/Mockups/<Feature>/<Screen> of a new-ui task ('' when the task names no valid `screen`)."""
    screen = str(task.get("screen") or "")
    return f"{MOCKUPS_DIR}/{screen}" if SCREEN_RE.match(screen) else ""


MOCKUP_KEYS = ("html", "spec", "png", "approval", "specHash", "specSha", "resolution")  # what an approved mockup records
MOCKUP_FILE_KEYS = ("spec", "html", "png", "approval")  # kept + restored files


def mockup_ready(repo: Repo, task: dict) -> bool:
    """The task has an approved (or validated spec-only) mockup whose spec is still on disk."""
    m = task.get("mockup") or {}
    return m.get("status") in ("approved", "validated") and bool(m.get("spec")) and (repo.root / m["spec"]).exists()


def drafted_here(m: dict) -> bool:
    """This campaign drafted (or is drafting) the mockup itself: its own approval loop owns the files."""
    return not m.get("reused") and bool(m.get("drafted") or m.get("attempts"))


def mockup_settled(repo: Repo, task: dict) -> bool:
    """Nothing more to draft for this task: a ready mockup, or drafting already gave up on it."""
    return mockup_ready(repo, task) or (task.get("mockup") or {}).get("status") == "skipped"


# -- mockups made before the campaign (mockup.source auto / existing) ------------
# The dev (/ui-mockup, /campaign) drafts and approves screens in TechSpec/Mockups/<Feature>/<Screen> before the run;
# the planner is told which exist, a new-ui task for one of them reuses it with no drafting session. An approval binds
# the exact files: a mockup edited after its approval is NOT used until it is approved again -- never redrawn, never
# overwritten.
def mockup_source(cfg: dict) -> str:
    """auto / existing / draft -- 'draft' when the mockup step is off (nothing is reused then either)."""
    if not C.get_path(cfg, "mockup.enabled"):
        return "draft"
    src = str(C.get_path(cfg, "mockup.source") or "auto").lower()
    return src if src in MOCKUP_SOURCES else "auto"


def _sha256_lf(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    except OSError:
        return ""


def _hash_ok(want, path: Path) -> bool:
    """The approval's hash of a file matches it as it is, or with CRLF turned into LF (a Windows checkout)."""
    return bool(want) and want in (_sha256(path), _sha256_lf(path))


def _json_file(path: Path) -> tuple:
    """(parsed JSON or None, raw text)."""
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None, ""
    try:
        return json.loads(raw), raw
    except ValueError:
        return None, raw


def html_spec_hash(repo: Repo, html_rel: str) -> str:
    """The specHash ui-review.py binds an HTML approval to ('' when it cannot be computed here)."""
    try:
        import ui_spec_common as U  # noqa: E402 -- the mockup scripts' shared module, same folder
        spec, _, _ = U.load_spec(repo.root / html_rel)
        return U.spec_hash(spec)
    except Exception:  # noqa: BLE001 -- module missing, bad spec: the caller reports it as not approved
        return ""


def inventory_entry(repo: Repo, base: str) -> dict | None:
    """The mockup already at <base> = TechSpec/Mockups/<Feature>/<Screen> (None: there is none). status 'approved' =
    its <Screen>.ui-approval.json binds the files as they are now (the check of ui-review.py matching_approval);
    'unapproved' + why otherwise."""
    feature, screen = base.split("/")[-2:]
    root, h = repo.root, mockup_files(base + ".html")
    if not ((root / h["spec"]).exists() or (root / h["html"]).exists()):
        return None
    e = dict(h, key=f"{feature}/{screen}", branch="", title="", resolution="")
    spec, raw = _json_file(root / h["spec"])
    appr, _ = _json_file(root / h["approval"])
    appr = appr if isinstance(appr, dict) else {}
    why = ""
    if isinstance(spec, dict):
        e["branch"] = spec.get("branch") if spec.get("branch") in BRANCHES else ""
        e["title"] = str(spec.get("title") or "") if isinstance(spec.get("title"), str) else ""
        res = spec.get("designResolution")
        e["resolution"] = "×".join(str(x) for x in res) if isinstance(res, list) and len(res) == 2 else ""
        if spec.get("questions") or "[?]" in raw:
            why = "open questions / [?] placeholders in the spec"
    elif (root / h["spec"]).exists():
        why = f"{h['spec']} is not valid JSON"
    if not why:
        miss = [h[k] for k in ("spec", "html", "png") if not (root / h[k]).exists()]
        if miss:
            why = f"{', '.join(miss)} missing"
    if not why:
        if not appr:
            why = f"no approval ({h['approval']})"
        elif not _hash_ok(appr.get("htmlSha256"), root / h["html"]):
            why = "the HTML changed after its approval"
        elif appr.get("pngSha256") != _sha256(root / h["png"]):
            why = "the PNG changed after its approval"
        elif (appr.get("specHash") or None) != html_spec_hash(repo, h["html"]):  # '' = no hash here: never approved
            why = "the spec changed after its approval"
    e.update(status="unapproved" if why else "approved", why=why, specSha=_sha256(root / h["spec"]),
             specHash=str(appr.get("specHash") or ""), approvedAt=str(appr.get("approvedAt") or ""))
    return e


def mockup_inventory(repo: Repo) -> dict:
    """{"<Feature>/<Screen>": entry} of every mockup under TechSpec/Mockups (see inventory_entry)."""
    root = repo.root / MOCKUPS_DIR
    out = {}
    if not root.is_dir():
        return out
    for feat in sorted(root.iterdir()):
        if not feat.is_dir() or not NAME_RE.match(feat.name):
            continue
        names = set()
        for p in feat.iterdir():
            for ext in (".ui-spec.json", ".html"):
                if p.is_file() and p.name.endswith(ext):
                    names.add(p.name[:-len(ext)])
        for screen in sorted(n for n in names if NAME_RE.match(n)):
            e = inventory_entry(repo, f"{MOCKUPS_DIR}/{feat.name}/{screen}")
            if e is not None:
                out[e["key"]] = e
    return out


def approve_hint(repo: Repo, e: dict) -> str:
    """How the dev approves one mockup (after looking at it, or asking an AI to fix it first)."""
    return f"/ui-mockup (review dashboard) or {repo.py()} .claude/scripts/ui-review.py approve --item {e['html']}=<specHash>"


def inventory_blockers(repo: Repo, cfg: dict, tasks: list, inv: dict | None = None, planned: bool = False) -> list:
    """Mockups the run must not build from: not approved, and neither drafted by this campaign (its own drafts
    live their own loop) nor the screen of a done task (built already; a later change is a new task).
    planned: only the screens of the tasks still to build."""
    if mockup_source(cfg) == "draft":
        return []
    inv = mockup_inventory(repo) if inv is None else inv
    owned, built, todo = set(), set(), set()
    for t in tasks:
        if t.get("workflow") != "new-ui" or not t.get("screen"):
            continue
        m = t.get("mockup") or {}
        if t.get("status") not in ("done", SUPERSEDED):
            todo.add(t["screen"])
        if t.get("status") == "done":
            built.add(t["screen"])
        elif drafted_here(m):
            owned.add(t["screen"])
    return [e for k, e in sorted(inv.items()) if e["status"] != "approved" and k not in owned and k not in built
            and (k in todo or not planned)]


def inventory_lines(inv: dict, source: str, limit: int = 80) -> list:
    """The planner's list of mockups that exist (THIS RUN)."""
    if not inv:
        return []
    lines = ["", f"### UI mockups already in `{MOCKUPS_DIR}` — reused as they are, never redrawn",
             "A new-ui task for one of these screens uses exactly this `screen` and `branch`; its goal and criteria "
             "describe what the mockup shows (Read the spec when unsure). "
             + ("A screen not listed builds without a mockup (mockup.source=existing)." if source == "existing" else
                "A screen not listed gets a mockup drafted by the controller.")]
    for k, e in sorted(inv.items())[:limit]:
        bits = [f"`{k}`", e.get("branch") or "branch ?"]
        if e.get("title"):
            bits.append(f"title \"{C.short(e['title'], 40)}\"")
        bits.append("approved" if e["status"] == "approved" else
                    f"NOT approved ({e['why']}) — not used until the dev approves it")
        lines.append("- " + " · ".join(bits))
    if len(inv) > limit:
        lines.append(f"- +{len(inv) - limit} more under `{MOCKUPS_DIR}` (same rule)")
    return lines


# -- dev cheats and polish of new-ui tasks --------------------------------------
def features_root(repo: Repo) -> str:
    froot = str((C.read_json(repo.claude_dir / "project-profile.json", {}) or {}).get("featuresRoot") or "")
    return froot.strip().strip("/") or f"{repo.source_root()}/Features"


def cheats_active(repo: Repo, cfg: dict) -> bool:
    """cheats.enabled and the project has the GameCheat feature (CheatMenuController drives the CheatMenu prefab)."""
    if not C.get_path(cfg, "cheats.enabled"):
        return False
    if (repo.root / features_root(repo) / "System" / "GameCheat" / "Scripts" / "CheatMenuController.cs").exists():
        return True
    src = repo.root / repo.source_root()
    return src.is_dir() and next(src.rglob("CheatMenuController.cs"), None) is not None


def polish_active(cfg: dict) -> bool:
    """polish.enabled: a new-ui build runs the designer pass or says why not, and opens without a hitch."""
    return bool(C.get_path(cfg, "polish.enabled"))


def polish_lines(task: dict) -> list:
    """The exec prompt's polish block of a new-ui task: an approved mockup fixes the layout, not the feel."""
    return ["", "Polish — part of every new-ui build, an approved mockup included (it fixes the layout, not the feel):",
            "- Designer pass: Phase D of `.claude/docs/ui-designer-pass.md` right after Phase C (D0 says when to skip it). "
            "Motion = its §D5: the frame's open / close is already the base's `UITransition`, never a second intro on the "
            "root; enter stagger in `override AnimOpenUI()` after `base.AnimOpenUI()`, idle on the focal point only, "
            "feedback on the main CTA (PolishRules §6), values from ArtStyle §7. A project with the UI Motion module uses "
            "that instead (skill `ui-motion`).",
            "- Hitch-free open (PolishRules §13): the open frame binds the shell only. A list whose length comes from CSV / "
            f"runtime data uses `{LOOP_TEMPLATE}` (`LoopListView2`) or `PoolingManager`, or fills across frames in one "
            "cancellable UniTask (`await UniTask.Yield(token)` between items) — never a whole `Instantiate` loop in "
            "`Awake` / `Start` / `LoadData`.",
            "- Say how it ended in `notes`, one line: `designer-pass: done (<what moves>)` · `designer-pass: skipped "
            "(<reason>)` · `designer-pass: reverted (<reason>)`. The controller asks once for a screen with no motion and no "
            "such line, and for a list built whole in one frame."]


def _feature_cs(repo: Repo, task: dict) -> list:
    """C# files of the new-ui task's feature folder(s) under the features root (an earlier screen of the feature may
    own the shared `<Feature>Motion`)."""
    screen = str(task.get("screen") or "")
    if not SCREEN_RE.match(screen):
        return []
    feature = screen.split("/", 1)[0]
    froot = repo.root / features_root(repo)
    out = []
    if froot.is_dir():
        for d in [froot / feature] + [x for x in froot.rglob(feature) if x.is_dir()]:
            for f in (d.rglob("*.cs") if d.is_dir() else []):
                if f not in out:
                    out.append(f)
    return out[:400]


def _loop_spawns(text: str) -> bool:
    """An Instantiate call inside the body of a for / foreach / while of this C# text."""
    text = re.sub(r"//[^\n]*|/\*.*?\*/|\"(?:[^\"\\\n]|\\.)*\"", " ", text, flags=re.S)

    def closing(i: int, a: str, b: str) -> int:
        depth = 0
        for j in range(i, len(text)):
            depth += (text[j] == a) - (text[j] == b)
            if depth == 0:
                return j
        return len(text)

    for m in POLISH_LOOP_RE.finditer(text):
        end = closing(m.end() - 1, "(", ")")
        rest = text[end + 1:]
        start = end + 1 + len(rest) - len(rest.lstrip())
        stop = closing(start, "{", "}") if text[start:start + 1] == "{" else text.find(";", start)
        if POLISH_SPAWN_RE.search(text, start, stop if stop >= 0 else len(text)):
            return True
    return False


def polish_problems(repo: Repo, task: dict, changed: list, result: dict) -> list:
    """POLISH_MISSING (asked once per task): the screen ships motion -- tweens or a tween component -- or the result
    line says how the designer pass ended, and no file this task wrote for the screen builds a whole list in one
    frame."""
    if task.get("workflow") != "new-ui":
        return []
    mine = [repo.root / p for p in changed if p.lower().endswith(".cs") and "/tests/" not in f"/{_norm(p)}"
            and "/editor/" not in f"/{_norm(p)}" and (repo.root / p).exists()]  # Editor tools build no screen
    feature = _feature_cs(repo, task)
    texts = {f: _text(f) for f in mine + [f for f in feature if f not in mine]}
    said = DESIGNER_PASS_RE.search(f"{result.get('summary') or ''}\n{result.get('notes') or ''}")
    out = []
    if not said and not any(POLISH_TWEEN_RE.search(t) for t in texts.values()) and not any(
            TWEEN_COMPONENT_RE.search(_text(repo.root / p)) for p in screen_prefabs(repo, task, changed)):
        out.append("no motion on the screen and no `designer-pass: …` line in `notes` -- run Phase D "
                   "(.claude/docs/ui-designer-pass.md, §D5 motion), or report `designer-pass: skipped | reverted (<reason>)`")
    # the list build is a rule of the screen: a battle actor or an SDK wrapper the task also touched is none
    for f in [f for f in mine if f in feature] if feature else mine:
        if _loop_spawns(texts[f]) and not POLISH_SMOOTH_RE.search(texts[f]):
            out.append(f"{repo.rel(f)} builds a list with `Instantiate` in one loop, all in one frame -- "
                       f"`{LOOP_TEMPLATE}` (`LoopListView2`), `PoolingManager`, or one cancellable UniTask that yields "
                       "between items (PolishRules §13); a fixed handful of items: keep it and say so in `notes`")
    return out


def ui_env(repo: Repo, cfg: dict, inv: dict | None = None) -> dict:
    """What validate-plan asks of new-ui tasks in this project: the mockups to reuse, cheats."""
    src = mockup_source(cfg)
    return {"inventory": (mockup_inventory(repo) if inv is None else inv) if src != "draft" else {},
            "source": src, "cheats": cheats_active(repo, cfg)}


def cheat_items(task: dict) -> list:
    """[(Name, effect)] of a new-ui task's `cheats`."""
    out = []
    for x in task.get("cheats") or []:
        mm = CHEAT_RE.match(str(x).strip())
        if mm:
            out.append((mm.group(1), mm.group(2).strip()))
    return out


def new_ui_errors(t: dict, where: str, env: dict | None, seen: set | None = None) -> list:
    """validate-plan's project checks of one new-ui task: the screen of an existing mockup is named exactly, `cheats`
    is decided (only when the project has the GameCheat feature)."""
    if not env:
        return []
    errs = []
    inv = env.get("inventory") or {}
    screen = t.get("screen")
    if inv and isinstance(screen, str) and SCREEN_RE.match(screen):
        e = inv.get(screen)
        if e:
            if e.get("branch") and t.get("branch") != e["branch"]:
                errs.append(f"{where}.branch: the mockup {MOCKUPS_DIR}/{screen} is a {e['branch']} -- use branch "
                            f"{e['branch']}")
            if seen is not None:
                if screen in seen:
                    errs.append(f"{where}.screen: {screen} has another new-ui task already -- one screen, one task")
                seen.add(screen)
        else:
            same = [k for k in inv if k.split("/", 1)[1] == screen.split("/", 1)[1]]
            if same:
                errs.append(f"{where}.screen: {screen!r} has no mockup but {', '.join(same)} has -- use that exact "
                            "`screen` (Feature/Screen) so the approved mockup is reused, not redrawn")
    if env.get("cheats"):
        ch = t.get("cheats")
        if not isinstance(ch, list) or not all(isinstance(x, str) for x in ch):
            errs.append(f"{where}.cheats: the feature's dev cheats as [\"<Name>: <what it does>\"] (PascalCase Name "
                        "-> method Cheat_<Name>, skill feature-cheat), or [] + `cheats_reason` when nothing is hard "
                        "to reach (static info / confirm popup)")
        elif not ch:
            if len(str(t.get("cheats_reason") or "").strip()) < 10:
                errs.append(f"{where}.cheats_reason: `cheats` is [] -- say why the screen needs none (>= 10 chars)")
        else:
            bad = [x for x in ch if not CHEAT_RE.match(x.strip())]
            names = [n for n, _ in cheat_items(t)]
            if bad:
                errs.append(f"{where}.cheats: {C.short(bad[0], 60)!r} -- each item is \"<Name>: <what it does>\" "
                            "(Name PascalCase, e.g. \"AddCoins: +1000 coins\")")
            if len(ch) > CHEATS_MAX:
                errs.append(f"{where}.cheats: {len(ch)} cheats -- at most {CHEATS_MAX}")
            if len(set(names)) != len(names):
                errs.append(f"{where}.cheats: a cheat name is used twice")
            if names and not any(re.match("Reset|Clear", n) for n in names):
                errs.append(f"{where}.cheats: add one reset cheat (\"Reset…\" or \"Clear…\": back to the first-run state) "
                            "-- a tester must be able to run the flow again")
    return errs


def cheat_lines(task: dict) -> list:
    """The exec prompt's [CHEAT] block of a new-ui task."""
    items = cheat_items(task)
    if not items:
        return []
    return ["", "Cheats [CHEAT] — the dev cheat menu of this feature (skill `feature-cheat`, new-ui guide §4 \"Cheat "
                "buttons\"):"] \
        + [f"- `Cheat_{n}()` — {eff}" for n, eff in items] \
        + ["- each one a `public` method in a `#region Cheats` of the screen's Controller: it calls the feature's real entry "
           "points, saves, emits and refreshes the screen like the real flow; the Reset / Clear one puts the feature back "
           "to its first-run state",
           "- `screen_template` ships no cheat menu: instantiate the kit's `CheatMenu.prefab` under the prefab root (its "
           "`GameCheatObjectController` hides it from players — a cheat button anywhere else would ship), delete its two "
           "sample buttons, then one `ButtonCheatTemplate` (on / off: `ToggleCheatTemplate`) instance per cheat directly "
           "under `CheatMenu/Menu`, short English label without `LocalizeHelper`, persistent onClick → the method",
           "- The controller checks: every `Cheat_<Name>` above is defined in the C# source, and the saved screen prefab "
           "holds a `CheatMenu` instance and calls it (m_MethodName)."]


def _text(path: Path, limit: int | None = None) -> str:
    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            return fh.read(limit) if limit else fh.read()
    except OSError:
        return ""


def screen_prefabs(repo: Repo, task: dict, changed: list) -> list:
    """The saved prefab(s) of a new-ui task's screen: the prefabs of the change outside the UI kit, else those of the
    feature folder named after the screen (`ScreenLuckyWheel` and `LuckyWheel` = `screen_lucky_wheel.prefab`)."""
    kit = _norm(kit_source(repo)) + "/"
    out = [p for p in changed if p.lower().endswith(".prefab") and not _norm(p).startswith(kit) and (repo.root / p).exists()]
    if out:
        return out
    screen = str(task.get("screen") or "")
    if not SCREEN_RE.match(screen):
        return []

    def bare(name: str) -> str:
        return re.sub(r"^screen|[^a-z0-9]", "", re.sub(r"[^a-z0-9]", "", name.lower()))

    feature, name = screen.split("/", 1)
    froot = repo.root / features_root(repo)
    dirs = [d for d in froot.rglob(feature) if d.is_dir()] if froot.is_dir() else []
    return sorted({repo.rel(p) for d in dirs for p in d.rglob("*.prefab") if bare(p.stem) == bare(name)})[:4]


def cheat_menu_guid(repo: Repo) -> str:
    src = kit_source(repo)
    return (_meta_guid(repo.root / src / f"{CHEAT_MENU}.prefab.meta") if src else "") or CHEAT_MENU_GUID


def cheat_problems(repo: Repo, task: dict, changed: list) -> list:
    """CHEAT_MISSING: every listed cheat is a Cheat_<Name> method of the C# source and a button of the screen, and the
    screen holds the CheatMenu that hides them from players."""
    names = [n for n, _ in cheat_items(task)]
    if not names:
        return []
    want = set(names)
    found = set()
    files = [repo.root / p for p in changed if p.lower().endswith(".cs")]
    for p in files:
        found |= set(CHEAT_DEF_RE.findall(_text(p))) & want
    if want - found:
        src = repo.root / repo.source_root()
        for p in (src.rglob("*.cs") if src.is_dir() else []):
            found |= set(CHEAT_DEF_RE.findall(_text(p))) & want
            if not want - found:
                break
    out = []
    missing = [f"Cheat_{n}" for n in names if n not in found]
    if missing:
        out.append(f"cheat method(s) {', '.join(missing)} not defined in the C# source -- write them in a "
                   "`#region Cheats` of the screen's Controller (skill feature-cheat)")
    prefabs = screen_prefabs(repo, task, changed)
    if not prefabs:
        out.append(f"no saved prefab of the screen {task.get('screen')} to wire the cheat buttons into")
        return out
    texts = [_text(repo.root / p) for p in prefabs]
    called = {n for t in texts for n in CHEAT_CALL_RE.findall(t)}
    unwired = [f"Cheat_{n}" for n in names if n not in called]
    if unwired:
        out.append(f"{', '.join(unwired)} not called by any button of {', '.join(prefabs)} -- one ButtonCheatTemplate "
                   "per cheat under CheatMenu/Menu with a persistent onClick to the method")
    menu = cheat_menu_guid(repo)
    if not any(menu in t for t in texts):
        out.append(f"no {CHEAT_MENU} instance in {', '.join(prefabs)} -- instantiate the kit's {CHEAT_MENU}.prefab under the "
                   "prefab root and put the cheat buttons under its Menu: it is what hides them from players")
    return out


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
    base = mockup_base(task)
    m = task.get("mockup") or {}
    by_id = {t.get("id"): t for t in tasks}
    lines = ["", "## Shared notes (decisions every task follows)"]
    lines += [f"- {n}" for n in (plan or {}).get("notes") or []] or ["- (none)"]
    deps = [by_id[d] for d in task.get("depends_on") or [] if d in by_id]
    if deps:
        lines += ["", "## Done tasks this screen shows (their code exists now)"]
        lines += [task_line(d) for d in deps]
    lines += ["", f"## SCREEN of task {task['id']} — {task.get('title', '')}"]
    if base:
        feature, screen = task["screen"].split("/", 1)
        lines += [f"- featureName: `{feature}` · screenName: `{screen}`",
                  f"- outputPath: `{base}.html` (sidecar `{base}.ui-spec.json`)"]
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
        for c in C.content_blocks(obj):
            if c.get("type") != "tool_use":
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


# a shell segment that only reads, or stages / commits, the files it names (when it holds no write itself)
_READONLY_SEG_RE = re.compile(
    r"^\s*[({!]?\s*(?:git\s+(?:-C\s+\S+\s+)?(?:add|status|diff|log|show|ls-files|commit|grep|blame|rev-parse)\b"
    r"|(?:grep|egrep|rg|wc|ls|file|stat|head|tail|cat|find|awk|test)\b)")
_SHELL_SEG_SPLIT_RE = re.compile(r"&&|\|\||;|\n")
# Python open('<literal path>', ...): writes exactly that path -- no code file when the literal names none
_LITERAL_OPEN_RE = re.compile(r"""open\(\s*(['"])([^'"]*)\1\s*,""")
# a quoted word NOT right after a redirection / tee (a grep / awk pattern, not a write target)
_QUOTED_ARG_RE = re.compile(r"""(>>?\s*|\btee(?:\s+-a)?\s+)?('[^']*'|"(?:[^"\\]|\\.)*")""")


def _has_code_write(text: str) -> bool:
    """A write in `text` that may reach a code file: open('/tmp/x.json', 'w') writes only that literal path."""
    for m in _SHELL_WRITE_RE.finditer(text):
        lit = _LITERAL_OPEN_RE.match(m.group(0))
        if lit and not _CODE_REF_RE.search(lit.group(2)):
            continue
        return True
    return False


def _unquote_patterns(seg: str) -> str:
    """A read-only segment without its quoted patterns: `grep -n 'File.WriteAllText(' A.cs` searches for a write,
    it does not run one. A quoted redirect target (`> "A.cs"`) stays."""
    return _QUOTED_ARG_RE.sub(lambda m: m.group(0) if m.group(1) else "''", seg)


def _shell_edits_code(cmd: str) -> bool:
    """A Bash / PowerShell command that may write a C# / asmdef file. A code file named only by read-only
    segments of the command (git add / status / diff, grep, wc ...) next to a write of other files is no edit
    (seen: `for f in a.html b.json; do git show HEAD:$f > $f; done; git add -- A.cs` parked a passing task).
    Neither is a write API quoted in a grep pattern, nor a Python open() of a literal non-code path next to
    code paths named only as data (seen: evidence maps written to /tmp parked passing tasks)."""
    text = _NULL_REDIRECT_RE.sub(" ", cmd)
    if not (_CODE_REF_RE.search(text) and _has_code_write(text)):
        return False
    if "<<" in text:
        return True  # heredoc bodies are not shell segments: keep the whole-command check
    rest = " ; ".join(s for s in _SHELL_SEG_SPLIT_RE.split(text)
                      if not (_READONLY_SEG_RE.match(s) and not _has_code_write(_unquote_patterns(s))))
    return bool(_CODE_REF_RE.search(rest) and _has_code_write(rest))


def _editor_code_edits_code(code: str) -> bool:
    """C# run in the Editor (unity_execute_code) that writes, moves or deletes a code file."""
    return bool(_CODE_REF_RE.search(code) and _CSHARP_WRITE_RE.search(code))


SESSION_COMMITTER = "campaign-simple session"  # author and committer name of every session: whose commit it is, never a guess
_GIT_CALL = r"\bgit\s+(?:-[cC]\s+\S+\s+|-\S+\s+)*"
_GIT_JOIN_RE = re.compile(_GIT_CALL + r"(?:merge|pull|cherry-pick|revert|rebase|am)(?![\w-])")
_GIT_CONFLICTING_RE = re.compile(_GIT_CALL + r"(?:merge|pull|cherry-pick|revert|rebase|am|stash|checkout|switch|apply)(?![\w-])")
_GIT_RESET_RE = re.compile(_GIT_CALL + r"reset(?![\w-])")
_GIT_CONFLICT_RE = re.compile(r"Automatic merge failed|could not apply|^CONFLICT \(", re.M)
_GIT_UNMERGED_RE = re.compile(r"^CONFLICT \(|\bwith conflicts\b", re.M)
# {p} = the path. A command that only reads the file, or a script that cites it while it writes another one, is no match.
_ARG = r"(?:[^\n;|&\"']|\"(?:\\.|[^\"\\\n])*\"|'[^'\n]*')"  # inside one simple command
_SHELL_WRITES = (
    r"(?<![-=])>>?\s*[\"']?{p}",
    rf"(?:^|[\s;&|(])(?:sed|perl)\s(?:{_ARG}*?\s)?(?:-\w*i|--in-place){_ARG}*?\s[\"']?{{p}}",
    r"(?:^|[\s;&|(])(?:git\s+(?:checkout|restore|rm|mv|clean)|rm|mv|tee|touch|truncate|unlink|Set-Content|Add-Content|"
    r"Out-File|Remove-Item|Move-Item|New-Item)\s[^\n;|&]*{p}",
    r"(?:^|[\s;&|(])(?:cp|rsync|install|ln|Copy-Item)\s[^\n;|&]*\s[\"']?{p}[\"']?\s*(?:$|[\n;|&)])",
    r"\bopen\s*\(\s*\w?[\"']{p}[\"']\s*,\s*(?:mode\s*=\s*)?[\"'][wax]",
    r"[\"']{p}[\"']\s*\)\s*\.(?:write_text|write_bytes|unlink|touch|rename|replace)\b",
)


def session_calls(log) -> list:
    """[(tool name, input)] of every tool call in a session log."""
    out = []
    try:
        lines = Path(log).read_text(encoding="utf-8", errors="replace").splitlines()
    except (OSError, TypeError):
        return out
    for line in lines:
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        msg = obj.get("message") if isinstance(obj, dict) and obj.get("type") == "assistant" else None
        for c in (msg.get("content") if isinstance(msg, dict) else None) or []:
            if isinstance(c, dict) and c.get("type") == "tool_use" and isinstance(c.get("input"), dict):
                out.append((str(c.get("name") or ""), c["input"]))
    return out


def session_commands(calls: list) -> list:
    return [str(i["command"]) for n, i in calls if n in SHELL_TOOLS and i.get("command")]


def session_outputs(log) -> list:
    """The text of every tool result in a session log."""
    out = []
    try:
        lines = Path(log).read_text(encoding="utf-8", errors="replace").splitlines()
    except (OSError, TypeError):
        return out
    for line in lines:
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        msg = obj.get("message") if isinstance(obj, dict) and obj.get("type") == "user" else None
        content = msg.get("content") if isinstance(msg, dict) else None
        for c in content if isinstance(content, list) else []:
            if isinstance(c, dict) and c.get("type") == "tool_result":
                t = c.get("content")
                out.append("\n".join(str(x.get("text") or "") for x in t if isinstance(x, dict)) if isinstance(t, list) else str(t or ""))
    return out


def before_own_commits(repo: Repo, log, before: str | None, moved_branch: bool = False) -> str | None:
    """Where HEAD goes back to so that the commits the session made itself (SESSION_COMMITTER) are undone; None = it made
    none. `before` = HEAD when it started. What the dev pulled or committed meanwhile stays, and so does what the session
    only moved: merges, older commits its rebase wrote again. moved_branch: another branch is checked out than at the
    start (the dev's doing, as far as anyone can tell) -- `before` is no place on this one."""
    head = repo.head()
    if not before or not head or head == before:
        return None

    def info(sha: str) -> list:  # parents, committer, author time + subject, author
        return (repo.git("log", "-1", "--format=%P%n%cn%n%at %s%n%an", sha).stdout.split("\n") + [""] * 4)[:4]

    moved, at = set(repo.git("log", "--format=%at %s", f"{head}..{before}").stdout.split("\n")), head
    new = set(repo.git("rev-list", f"{before}..{head}").stdout.split())  # made or pulled since, never older ones
    for _ in range(100):
        parent, who, what, author = info(at)
        own = author == SESSION_COMMITTER or (who == SESSION_COMMITTER and what not in moved)  # the author survives a rebase
        if at not in new or not own or not parent or " " in parent:
            break
        at = parent
    behind = repo.git("merge-base", "--is-ancestor", at, before).returncode == 0
    if at != head:
        return before if behind and not moved_branch else at  # behind: it replaced the commit it started from
    if moved_branch:
        return None
    if info(head)[1] == SESSION_COMMITTER and info(head)[0] == info(before)[0]:
        return before  # amended with the old message
    if behind and any(_GIT_RESET_RE.search(c) for c in session_commands(session_calls(log))):
        return before  # it took back commits that are not its own
    return None


def session_wrote(calls: list, path: str) -> bool:
    """The session changed this repo-relative path: an edit tool named it, or a shell command that writes did. Reading
    it, or citing it in another file, is not enough."""
    path = re.sub(r"\.meta$", "", path)
    for n, i in calls:
        if n in EDIT_TOOLS:
            f = str(i.get("file_path") or i.get("notebook_path") or "").replace("\\", "/")
            if f == path or f.endswith("/" + path):
                return True
    one = r"(?:[^\s\"'|;&()]*/)?" + re.escape(path) + r"(?:\.meta)?(?![\w.-])"
    writes = [re.compile(w.replace("{p}", one)) for w in _SHELL_WRITES]
    return any(path in c and any(w.search(c) for w in writes)
               for c in (x.replace("\\", "/") for x in session_commands(calls)))


def code_disk_time(repo: Repo) -> float | None:
    """When the checkout's code last changed on disk: the newest mtime / ctime of its code files and mtime of the
    folders that hold them (a delete or a move leaves only that trace). Agent-system files are not project code.
    None when git cannot list the files."""
    r = repo.git("ls-files", "-z", "-co", "--exclude-standard", "--", *(f"*{x}" for x in CODE_EXT))
    if r.returncode != 0:
        return None
    newest, dirs = 0.0, set()
    for rel in r.stdout.split("\0"):
        if not rel or is_meta(rel):
            continue
        dirs.update(p for p in Path(rel).parents if len(p.parts) > 1)  # Assets/ itself: PlayMode runs drop a scene there
        try:
            st = (repo.root / rel).stat()
        except OSError:
            continue  # deleted: its folder tells when
        newest = max(newest, st.st_mtime, 0.0 if IS_WINDOWS else st.st_ctime)  # `mv` keeps the mtime
    for d in dirs:
        try:
            newest = max(newest, (repo.root / d).stat().st_mtime)
        except OSError:
            pass
    return newest


_UNITY_WRITE_RE = re.compile(r"_(?:set|add|remove|create|delete|update|save|wire|import|move|rename|apply|execute)(?:_|$)")
_UNITY_READ_RE = re.compile(r"_(?:testing|get|list|find|search|select|info|state|status|history|hierarchy|screenshot|capture|console|"
                            r"log|errors|ping|play|queue|read|name)(?:_|$)")


def _unity_edits(tool: str) -> bool:
    """A Unity MCP call that may change the project (a prefab, a scene, a setting), Editor C# included: also a tool nobody
    listed here. Too many only cost one more test run."""
    name = tool.rsplit("__", 1)[-1]
    return name.startswith("unity_") and bool(_UNITY_WRITE_RE.search(name) or not _UNITY_READ_RE.search(name))


def scan_session(log: Path, disk: float | None = None) -> dict | None:
    """One pass over a session's stream log -- the evidence every gate reads, no model involved:
    last_edit = seq of the last C# edit (edit_what names it); touches [seq] = every edit of another file; compiles [(seq, is_error, text)] + compile_ts {seq:
    timestamp of its result}; runs [{seq, mode, filtered, job}] (test runs started); jobs [{seq, job}] (finished or
    polled test-job answers). None when the log is missing.
    An edit tool is a sure edit. A shell command or Editor C# is only a GUESS read from its text: with `disk`
    (code_disk_time) it counts only when some code really changed on disk since that call (seen: `git restore --staged
    X.cs`, a grep for a write API and a Python map written to /tmp rejected finished tasks)."""
    objs = _read_stream(log)
    if objs is None:
        return None
    seq, last_edit, edit_what = 0, -1, ""
    pending = {}  # tool_use id -> (kind, seq, extra)
    compiles, runs, jobs, compile_ts, touches = [], [], [], {}, []
    for obj in objs:
        content = C.content_blocks(obj)
        if obj.get("type") == "assistant":
            at = _parse_ts(obj.get("timestamp"))
            unchanged = disk is not None and at is not None and disk < at - MTIME_SLACK_S  # no code written since
            for c in content:
                if c.get("type") != "tool_use":
                    continue
                seq += 1
                name, inp = str(c.get("name") or ""), c.get("input") or {}
                inp = inp if isinstance(inp, dict) else {}
                path = str(inp.get("file_path") or inp.get("path") or "").lower()
                cmd = str(inp.get("command") or "")
                tool, uparams = _unity_call(name, inp)
                kind, params = _test_call(name, inp)
                if _unity_edits(tool):
                    touches.append(seq)
                if name in EDIT_TOOLS and path.endswith(CODE_EXT):
                    last_edit, edit_what = seq, f"{name} {path.rsplit('/', 1)[-1]}"
                elif name in EDIT_TOOLS:
                    touches.append(seq)
                elif tool.endswith(("unity_script_create", "unity_script_update")):
                    last_edit, edit_what = seq, tool.rsplit("__", 1)[-1]
                elif name in SHELL_TOOLS and _shell_edits_code(cmd):
                    if not unchanged:
                        last_edit, edit_what = seq, f"{name} `{C.short(cmd, 120)}`"
                elif name in SHELL_TOOLS and re.search(r"\bAssets/", cmd) and _has_code_write(_NULL_REDIRECT_RE.sub(" ", cmd)):
                    touches.append(seq)
                elif tool.endswith("unity_execute_code") and _editor_code_edits_code(str(uparams.get("code") or "")):
                    if not unchanged:
                        last_edit, edit_what = seq, "unity_execute_code writing a code file"
                elif name.endswith("unity_get_compilation_errors"):
                    pending[c.get("id")] = ("compile", seq, None)
                elif kind == "run":
                    pending[c.get("id")] = ("run", seq, {"mode": _test_mode(params.get("mode")), "params": params,
                                                         "filtered": any(params.get(k) for k in TEST_FILTER_KEYS)})
                elif kind == "job":
                    pending[c.get("id")] = ("job", seq, None)
        elif obj.get("type") == "user":
            for c in content:
                if not (c.get("type") == "tool_result" and c.get("tool_use_id") in pending):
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
    return {"last_edit": last_edit, "edit_what": edit_what, "touches": touches, "compiles": compiles, "runs": runs, "jobs": jobs,
            "compile_ts": compile_ts}


def _accepted_compile(scan: dict) -> tuple:
    """(status, detail, seq) of the last compile check after the last C# edit."""
    after = [x for x in scan["compiles"] if x[0] > scan["last_edit"]]
    if not after:
        why = "no unity_get_compilation_errors call after the last C# edit" + (
            f" ({scan['edit_what']})" if scan.get("edit_what") else "") if scan["compiles"] else \
            "the session never called unity_get_compilation_errors"
        return "missing", why, -1
    s, is_error, text = after[-1]
    if is_error:
        return "missing", f"the last compile check failed to run: {C.short(text, 300)}", s
    if COMPILE_ERROR_RE.search(text) or _json_error_count(text) > 0:
        return "errors", f"the last compile check still shows errors: {C.short(text, 600)}", s
    return "ok", "", s


def _clean_since(scan: dict) -> int:
    """seq of the FIRST clean compile check after the last C# edit and the last check that showed errors (-1: none).
    Checking again without an edit proves nothing new: a run between two clean checks stays valid (seen:
    EditMode -> domain reload -> compile check -> PlayMode, all green, was rejected four times)."""
    seq = -1
    for s, is_error, text in scan["compiles"]:
        if s <= scan["last_edit"] or is_error:
            continue
        if COMPILE_ERROR_RE.search(text) or _json_error_count(text) > 0:
            seq = -1
        elif seq < 0:
            seq = s
    return seq


def compile_evidence(log: Path, disk: float | None = None) -> tuple:
    """('ok' | 'missing' | 'errors', detail) from the session's stream log -- no model involved."""
    scan = scan_session(log, disk)
    if scan is None:
        return "missing", "the session log is missing"
    status, detail, _ = _accepted_compile(scan)
    return status, detail


def code_touched_after_compile(root: Path, log: Path, paths: list, disk: float | None = None) -> list:
    """Cross-check of the compile gate that does not depend on HOW a file was written: [(path, seconds)] for each
    code file of the change whose mtime is later than the result of the accepted compile check (stream-log
    timestamp). Empty without an accepted check or a timestamp. A code generator or a checkout that rewrites a file
    with the same content shows up too -- so it rejects nothing: the controller compiles and tests by itself
    (heal.verify), or warns when it may not."""
    scan = scan_session(log, disk)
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


def _filter_covers(params: dict, name: str) -> bool:
    """Whether a run with these filters runs every test of the class (or the one test) `name`. Unity joins the kinds of
    filter with AND; testNames take a full name or one of its parents, groupNames are regexes on the full name."""
    if any(params.get(k) for k in ("categories", "assemblies", "filter")):
        return False
    def rows(key):
        v = params.get(key) or []
        return [str(x) for x in (v if isinstance(v, list) else [v])]
    names, groups = rows("testNames"), rows("groupNames")
    if names and not any(name == n or name.startswith((n + ".", n + "(")) for n in names):  # X(2).Test: parametrised
        return False
    if groups:
        try:
            if not any(re.search(g, name) for g in groups):
                return False
        except re.error:
            return False
    return True


def _failed_names(job: dict) -> list:
    """Full names of a job's failed tests; [] when the job does not name every one of them."""
    rows = ((job.get("progress") or {}).get("failuresSoFar") or []) + [
        t for t in job.get("tests") or [] if isinstance(t, dict) and str(t.get("status")) in ("Failed", "Inconclusive")]
    names = list(dict.fromkeys(str(f.get("fullName") or "") for f in rows if isinstance(f, dict)))
    n = int(((job.get("summary") if isinstance(job.get("summary"), dict) else None) or job.get("progress") or {}).get("failed") or 0)
    return names if names and all(names) and len(names) >= n else []


def _job_counts(job: dict) -> tuple:
    summ = job.get("summary") if isinstance(job.get("summary"), dict) else (job.get("progress") or {})
    return tuple(int(summ.get(k) or 0) for k in ("total", "passed", "failed"))


def _ran_all(job: dict, params: dict, least: int = 0) -> bool:
    """Whether the run holds a test for every name of its filter, and the `least` tests its classes have on disk: a class
    the runner does not know matches nothing, silently."""
    names = params.get("testNames") or []
    return _job_counts(job)[0] >= max(1, least, len(set(names)) if isinstance(names, list) else 1)


def _job_failed(job: dict) -> bool:
    return str(job.get("status") or "").lower() == "failed" or _job_counts(job)[2] > 0


def suite_evidence(log: Path, need_smoke: bool = True, disk: float | None = None, own: dict | None = None,
                   known=(), least: dict | None = None) -> dict:
    """What the session's own test runs prove: {status: ok | missing | failed, detail, summary, gaps, full, flaky}.
    Each mode needs a finished UNFILTERED run started after the last C# edit and after the compile check that passed
    it, or -- when `own` {mode: [classes]} lists what this task has to run (own_tests) -- finished runs that cover every
    one of them (none for a mode without any); the newest run of a class speaks for it. A failed test counts as passed only
    when it passed in a later run of the same files (flaky), or when it is `known`: listed for the owner after its
    regression tasks. least = least_tests(). gaps {mode: None = whole suite | [classes]} = what is still to run; full = both ran unfiltered."""
    out = {"status": "missing", "detail": "the session log is missing", "summary": "", "full": False, "flaky": [],
           "gaps": {m: c for m, c in (own or dict.fromkeys(TEST_MODES)).items() if c is None or c}}
    scan = scan_session(log, disk)
    if scan is None:
        return out
    floor = max(scan["last_edit"], _clean_since(scan))
    finished = {}
    for j in scan["jobs"]:  # later answers about the same job win
        if str(j["job"].get("status") or "").lower() in ("succeeded", "failed"):
            finished[str(j["job"].get("jobId"))] = j["job"]
    parts, missing, failed, gaps, flaky, listed, whole = [], [], [], {}, [], [], 0
    for mode in TEST_MODES:
        want = None if own is None else own.get(mode, [])
        runs = [r for r in scan["runs"] if r["mode"] == mode and r["seq"] > floor and r["job"]]
        done = [dict(r, res=finished[r["job"]]) for r in runs if r["job"] in finished]
        full = [r for r in done if not r["filtered"]]
        if want is not None:  # the newest run that covers a class speaks for it
            used, lost = [], []
            size = (least or {}).get(mode, {})
            done_all = [r for r in done if _ran_all(r["res"], r["params"], sum(
                size.get(c, 1) for c in (want if r["filtered"] else {*want, *size}) if _filter_covers(r["params"], c)))]
            for cls in want:
                hit = next((r for r in reversed(done_all) if _filter_covers(r["params"], cls)), None)
                if hit is None:
                    lost.append(cls)
                elif hit not in used:
                    used.append(hit)
            if lost:
                gaps[mode] = lost
                missing.append(f"{mode}: no finished run of {', '.join(lost[:6])}" + (f" +{len(lost) - 6}" if len(lost) > 6 else "")
                               + " after the last C# edit and its compile check -- run exactly the filter "
                                 "`campaign-simple.py check` prints")
        elif full:
            used = [full[-1]]
        else:
            used, gaps[mode] = [], None
            if any(r["filtered"] for r in runs):
                missing.append(f"{mode}: the run used a filter -- run the WHOLE suite (no testNames / categories / "
                               "assemblies / groupNames / filter): it is the regression check of every earlier task")
            elif runs:
                missing.append(f"{mode}: the run never finished -- poll unity_testing_get_job (jobId, waitTimeout 60) "
                               "until its status is succeeded or failed")
            else:
                missing.append(f"{mode}: no test run after the last C# edit and its compile check -- "
                               f"unity_testing_run_tests mode {mode} (no filter), then unity_testing_get_job")
        total = passed = 0
        for r in used:
            job, (t, ok, nfail) = r["res"], _job_counts(r["res"])
            total, passed = total + t, passed + ok
            if _job_failed(job):
                names, open_, stale = _failed_names(job), [], False
                mine = [n for n in names if n not in known]
                for n in mine:
                    later = [x for x in done if x["seq"] > r["seq"] and _filter_covers(x["params"], n)
                             and _job_counts(x["res"])[0] and not x["res"].get("error")]  # an error: it stopped halfway
                    if not later or (_job_failed(later[-1]["res"]) and n in (_failed_names(later[-1]["res"]) or [n])):
                        open_.append(n)
                    elif any(r["seq"] < x < later[-1]["seq"] for x in scan["touches"]):
                        stale = True
                if names and not open_ and not job.get("error") and stale:  # another file changed in between: not the same project
                    gaps[mode] = want
                    missing.append(f"{mode}: a failed test passed only after another file of the project had changed -- run "
                                   "all of this task's tests again")
                    continue
                if names and not open_ and not job.get("error"):
                    flaky += mine
                    listed += [n for n in names if n in known]
                    continue
                rows = _job_failures(job)
                err = str(job.get("error") or "").strip()
                failed.append(f"{mode}: {nfail} of {t} test(s) failed" + (f" -- {'; '.join(rows[:4])}" if rows else "")
                              + (f" (run error: {C.short(err, 200)})" if err else ""))
            elif mode == "PlayMode" and need_smoke and t == 0:
                failed.append(f"PlayMode ran 0 tests -- the boot smoke ({SMOKE_FILE}) must compile and run")
        if used:
            parts.append(f"{mode} {passed}/{total}" + ("" if want is None or (full and full[-1] in used) else " (own)"))
        whole += bool(full) and (want is None or full[-1] in used or not _job_failed(full[-1]["res"]))
    if flaky:
        parts.append(f"{len(flaky)} flaky, passed when run again")
    if listed:
        parts.append(f"{len(set(listed))} failing test(s) already with the owner")
    out.update(summary=" · ".join(parts), gaps=gaps, flaky=flaky, status="ok", detail="", full=whole == len(TEST_MODES))
    if failed:
        out.update(status="failed", detail="; ".join(failed))
    elif missing:
        out.update(status="missing", detail="; ".join(missing))
    return out


def test_evidence(log: Path, need_smoke: bool = True, disk: float | None = None, own: dict | None = None) -> tuple:
    """(status, detail, summary) of suite_evidence."""
    ev = suite_evidence(log, need_smoke, disk, own)
    return ev["status"], ev["detail"], ev["summary"]


# --------------------------------------------------------------------------- a task's own tests
# A whole suite grows to thousands of tests and up to an hour, and every task ran it 1-3 times: most of a late task's time.
# A task proves its own part; the controller proves the rest with one whole suite every tests.fullEvery tasks and at the
# end of a round.
_CS_SKIP_RE = re.compile(r"""//[^\n]*|/\*.*?(?:\*/|\Z)|(?:\$@|@\$|@)"(?:[^"]|"")*"|\$*"{3,}.*?"{3,}|"(?:\\.|[^"\\\n])*"|"""
                         r"""'(?:\\[^\n]?[^'\n]*|[^'\\\n])'|^[ \t]*\#[^\n]*""", re.S | re.M)
_CS_TOKEN_RE = re.compile(
    r"\bnamespace\s+(?P<ns>[\w.\s]+?)\s*(?P<ns_end>[{;])"
    r"|(?<![\w.@])(?:class|struct|interface|record)\s+(?:(?:class|struct)\s+)?(?!(?:where|in|is|as)\b)@?(?P<type>[A-Za-z_]\w*)\s*"
    r"(?P<generic><[^>{;]*>)?(?P<tail>[^{;]*)(?P<type_end>[{;])"
    r"|(?:(?<=[{};])|\A)\s*(?P<attrs>(?:\[[^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*\]\s*)+)|[{}]")
_CS_IF_RE = re.compile(r"^[ \t]*#[ \t]*if\b", re.M)
_TEST_ATTR_RE = re.compile(r"(?<=[\[,:])\s*(?:\w+\s*\.\s*)*(?:UnityTest|TestCaseSource|TestCase|Test|Theory)(?:Attribute)?\s*(?=[\](,])")
_ODD_TEST_ATTR_RE = re.compile(r"(?<=[\[,:])\s*(?:\w+\s*\.\s*)*(?!UnityTest\b)\w+(?:Test|TestCase|Theory)(?:Attribute)?\s*(?=[\](,])")


def _cs_types(text: str) -> tuple:
    """([{name: full name as the test runner writes it (Namespace.Outer+Inner), simple, abstract, generic, bases, tests,
    odd}], whether all of it was understood) of a C# file. Comments, strings and `#` lines are no code."""
    text, types, stack, base_ns, stray = _CS_SKIP_RE.sub(" ", text), [], [], "", False
    for m in _CS_TOKEN_RE.finditer(text):
        tok = m.group(0)
        if m.group("ns"):
            name = re.sub(r"\s", "", m.group("ns"))
            if m.group("ns_end") == ";":
                base_ns = name
            else:
                stack.append(("ns", name))
        elif m.group("type"):
            before = text[:m.start()]
            before = before[max(before.rfind(c) for c in "{};]") + 1:]
            outer = [x for k, x in stack if k == "type"]
            spaces = ".".join([base_ns] * bool(base_ns) + [x for k, x in stack if k == "ns"])
            bases = re.split(r"\bwhere\b", m.group("tail"))[0].partition(":")[2]
            row = {"name": f"{outer[-1]['name']}+{m.group('type')}" if outer else ".".join(x for x in (spaces, m.group("type")) if x),
                   "simple": m.group("type"), "abstract": bool(re.search(r"\b(?:abstract|interface)\b", before + tok[:9])),
                   "generic": bool(m.group("generic")) or bool(outer and outer[-1]["generic"]), "tests": 0, "odd": False, "least": 0,
                   "bases": re.findall(r"([A-Za-z_]\w*)\s*(?:<[^,]*)?(?:,|\(|$)", bases.strip())}
            types.append(row)
            if m.group("type_end") == "{":
                stack.append(("type", row))
        elif m.group("attrs"):
            own = next((x for k, x in reversed(stack) if k == "type"), None)
            if own is not None:
                n = len(_TEST_ATTR_RE.findall(m.group("attrs")))
                own["tests"] += n
                own["least"] += bool(n) and not re.search(r"\bExplicit\b", m.group("attrs"))  # [Test, TestCase(1)] = one test
                own["odd"] = own["odd"] or bool(_ODD_TEST_ATTR_RE.search(m.group("attrs")))
            else:
                stray = stray or bool(_TEST_ATTR_RE.search(m.group("attrs")))
        elif tok == "{":
            stack.append(("", None))
        elif stack:
            stack.pop()
        else:
            return types, False
    return types, not stack and not stray


def _test_index(repo: Repo, mode: str) -> tuple:
    """({full class name: {tests, least, file, files}} of the mode's test files, the test files whose classes cannot be named for
    sure: a generic fixture, a test attribute or a base class the project defines elsewhere, unbalanced braces)."""
    root = repo.root / repo.tests_rel()
    parsed, named = {}, {}
    for f in sorted(root.rglob("*.cs")) if root.is_dir() else []:
        text = _text(f)
        parsed[f] = _cs_types(text)
        for t in parsed[f][0]:
            if _CS_IF_RE.search(text):  # what is compiled depends on symbols nobody reads here
                t["least"] = min(t["least"], 1)
            named.setdefault(t["simple"], []).append(t)

    def count(t: dict, seen: tuple = ()) -> tuple:  # tests are inherited, also from another file; an override is one test
        up = [count(x, seen + (t["simple"],)) for b in t["bases"] if b not in seen for x in named.get(b, [])]
        same = len({x["name"] for b in t["bases"] for x in named.get(b, [])}) <= len(t["bases"])  # else: which base is not sure
        return t["tests"] + max([n for n, _ in up], default=0), max([t["least"]] + [n for _, n in up] * same)

    out, odd = {}, set()
    for f, (types, whole) in parsed.items():
        if f.relative_to(root).parts[0] != mode:
            continue
        rel = repo.rel(f)
        for t in types:
            n, least = count(t)
            far = [b for b in t["bases"] if b not in named and re.search(r"Tests?|Fixture", b)]
            if t["odd"] or (not t["abstract"] and (t["generic"] if n else far)):
                odd.add(rel)
            if n and not t["abstract"] and not t["generic"]:
                row = out.setdefault(t["name"], {"tests": 0, "least": 0, "own": 0, "file": rel, "files": []})
                row["tests"] += n
                row["own"] += t["least"]
                row["least"] = max(row["least"], row["own"], least)  # a part may override what another part inherits
                row["files"] += [rel] * (rel not in row["files"])
        if not whole:
            odd.add(rel)
    return out, odd


def test_classes(repo: Repo, mode: str) -> dict:
    """{full class name: {tests, file, files}} of the mode's test files: every concrete class that holds or inherits tests."""
    return _test_index(repo, mode)[0]


def least_tests(repo: Repo) -> dict:
    """{mode: {full class name: the number of tests a run of it has at least}}."""
    return {m: {n: c["least"] for n, c in test_classes(repo, m).items()} for m in TEST_MODES}


def own_tests(repo: Repo, cfg: dict, task: dict, changed: list) -> dict | None:
    """{mode: [classes]} a task has to run, or None = both whole suites (tests.perTask full): the boot smoke, the task's
    own classes, the test files it changed, what a regression task has to turn green (must_run {mode: names}; None = all
    of the mode). A mode whose own test files cannot be read for sure is None = its whole suite. Nothing is guessed: what
    the change breaks elsewhere is found by the compile check and by the controller's whole suite."""
    if C.get_path(cfg, "tests.perTask") != "own":
        return None
    touched, must, out = set(changed), task.get("must_run") or {}, {}
    mine = lambda f: f in touched or f.rsplit("/", 1)[-1].startswith(f"{task.get('id')}_")
    for mode in TEST_MODES:
        classes, odd = _test_index(repo, mode)
        if must.get(mode, "") is None or any(mine(f) and (repo.root / f).is_file() for f in odd):
            out[mode] = None
            continue
        out[mode] = sorted(set(must.get(mode) or []) | {n for n, c in classes.items() for f in c["files"]
                                                         if mine(f) or f.endswith("/" + SMOKE_FILE)})
    return out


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


def test_changes(repo: Repo, path: str) -> tuple:
    """([names of the tests the change took out of an existing test file], whether it added a way to skip tests)."""
    old, new = repo.git("show", f"HEAD:{path}").stdout or "", _text(repo.root / path)
    names = TEST_NAME_RE.findall(new)
    return ([n for n in TEST_NAME_RE.findall(old) if n not in names],
            len(TEST_SKIP_RE.findall(new)) > len(TEST_SKIP_RE.findall(old)))


def removed_test_problems(repo: Repo, task: dict, entries: list) -> list:
    """Tests of an older task may only disappear when the reason names a req of THIS task that replaces them; a healed
    task that repairs a baseline test (any GDD place as reason) changes the wrong assert and keeps the test."""
    tags, why = list(task.get("covers") or []) + list(task.get("covers_data") or []), task.get("test_updates_why") or {}
    out = []
    for code, path in entries:
        m = TASK_TEST_RE.match(path.rsplit("/", 1)[-1])
        if code != "M" or not m or m.group(1) == task.get("id") or m.group(1) not in why or \
                not path.startswith(repo.tests_rel() + "/") or not tags or _names(why[m.group(1)], tags):
            continue
        gone = test_changes(repo, path)[0]
        if gone:
            out.append(f"{path}: tests of {m.group(1)} were removed ({', '.join(gone[:6])}) and the reason names no req of this "
                       "task -- put them back and change only the assert that is wrong")
    return out


def regression_task(repo: Repo, tasks: list, plan: dict | None, verdict: str, detail: str, red: list,
                    green: str | None, n: int, modes: dict | None = None) -> dict:
    """The task that turns the whole suite green again. It covers no req: its criteria are the failed tests, and it runs
    them by name (modes {test: mode}); without names it runs everything."""
    must, files, modes, classes = {}, [], modes or {}, {m: test_classes(repo, m) for m in TEST_MODES}
    for x in red:  # X(2).Test: a parametrised fixture
        at, hit = next(((m, c) for m in TEST_MODES for c in classes[m] if modes.get(x, m) == m
                        and x.startswith((c + ".", c + "("))), (modes.get(x), None))
        if at is None:
            must = {}
            break
        must.setdefault(at, []).append(hit or x)
        if hit:
            files.append(classes[at][hit]["file"])
    must = {m: sorted(set(v)) if len(set(v)) <= 60 else None for m, v in must.items()} or dict.fromkeys(TEST_MODES)
    span = f"`git log --oneline {green}..HEAD`" if green else "any task commit: no whole suite was green yet"
    what = "the project does not compile" if verdict == "errors" else f"{len(red) or 'some'} test(s) of earlier tasks fail"
    return {"id": f"T{first_task_number(tasks, repo):03d}", "title": "Regressions found by the whole test suite", "tier": "L",
            "workflow": "none", "status": "pending", "attempts": 0, "round": int((plan or {}).get("rounds") or 0),
            "regression": True, "must_run": must,
            "goal": f"The whole suite is red after {n} task(s): {what}, also when run alone. Find the commit that broke each "
                    f"one ({span}) and fix the game code: both the older behaviour and the newer task's reqs must hold.",
            "criteria": [f"`{x}` passes." for x in red[:40]] or ["The whole EditMode and PlayMode suites pass."],
            "context": list(dict.fromkeys(files))[:8],
            "depends_on": [], "covers": [], "covers_data": [], "tests": [], "updates_tests": [],
            "suite_detail": C.short(detail, 1500)}


_CONFLICT_MARKS_RE = re.compile(rb"^<{7} [^\n]*\n(?:.*\n)??={7}\r?\n(?:.*\n)??>{7} ", re.M | re.S)


def conflict_marks(repo: Repo, entries: list) -> list:
    """Changed files that still hold the marks of a merge or a stash pop."""
    out = []
    for code, p in entries:
        f = repo.root / p
        try:
            if code != "D" and f.is_file() and f.stat().st_size < 20_000_000 and _CONFLICT_MARKS_RE.search(f.read_bytes()):
                out.append(p)
        except OSError:
            continue
    return out


def static_problems(repo: Repo, cfg: dict, task: dict, entries: list, tests_on: bool) -> list:
    """The gates that need neither Unity nor the session's report: [(gate, text)]. `check` runs them before the suites,
    so a rule broken in the source no longer costs a second round of tests. Polish is none of them: it is asked once, and
    the result line may answer it."""
    changed = [p for _, p in entries]
    out = [("CONFLICT_MARKS", f"{p}: unresolved conflict marks (<<<<<<< ======= >>>>>>>)") for p in conflict_marks(repo, entries)]
    if tests_on and changed:
        out += [("TESTS_BLOCKED", f"test files: {x}") for x in test_file_problems(repo, task, entries)]
    if task.get("workflow") != "new-ui":
        return out
    mock = task.get("mockup") or {}
    if mock.get("status") in ("approved", "validated") and mock.get("spec"):
        out += [("UI_TEMPLATE", x) for x in template_problems(repo, mock["spec"], changed)]
    if cheat_items(task) and cheats_active(repo, cfg):
        out += [("CHEAT_MISSING", x) for x in cheat_problems(repo, task, changed)]
    return out


def test_file_problems(repo: Repo, task: dict, entries: list) -> list:
    """Deterministic checks on the test files of the change: the task's own test file asserts every spec (its
    expected literal and the name it calls are in the file); no earlier task's test, scaffold asmdef or the
    boot smoke was edited or deleted (unless the task's updates_tests names that task)."""
    pre = repo.tests_rel() + "/"
    tid = task.get("id")
    allowed = set(task.get("updates_tests") or [])
    reported = set(task.get("test_updates_why") or {})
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
            problems.append(f"{path}: the tests of {m.group(1)} pin that task's criteria -- put the file back and fix "
                            "your code. Only when the text of one of this task's own reqs replaces what the test pins: "
                            "change just those asserts and report it in the result line as `\"updated_tests\": "
                            f"{{\"{m.group(1)}\": \"[R…] <the GDD text that sets the new value>\"}}`")
        elif m and m.group(1) != tid and code == "D" and m.group(1) in reported:
            problems.append(f"{path}: a reported test update changes the asserts the GDD replaces, it never deletes the "
                            f"test file of {m.group(1)} -- put the file back")
        elif m and m.group(1) != tid and code == "M" and m.group(1) in allowed and test_changes(repo, path)[1]:
            problems.append(f"{path}: the change skips tests of {m.group(1)} ([Ignore] / [Explicit] / Assert.Ignore …) -- "
                            "assert the new value instead")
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


def _screen_names(screen) -> list:
    """The names a summary gives a task's screen: `Profile/ProfileScreen` -> the path, `ProfileScreen`, and the GDD
    screen ids `SCR_PROFILE` (feature or bare screen name) / `SCR_PROFILE_SCREEN`."""
    s = str(screen or "").strip().strip("/")
    if not s:
        return []
    base, feature = s.rsplit("/", 1)[-1], s.split("/", 1)[0]
    bare = re.sub(r"(Screen|Popup|Panel|Dialog)$", "", base) or base

    def snake(x: str) -> str:
        return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", x).upper()

    return list(dict.fromkeys([s, base, *(f"SCR_{snake(x)}" for x in (feature, bare, base))]))


def _names(text: str, names) -> list:
    """Which of `names` the text holds as whole words."""
    return [n for n in names if n and re.search(rf"(?<![A-Za-z0-9_]){re.escape(str(n))}(?![A-Za-z0-9_])", text)]


def planned_elsewhere(task: dict, tasks: list) -> list:
    """Ids and screens of the plan's other unfinished tasks: work a summary leaves to one of them is ordered by the
    plan, not deferred by the executor ("Events/EventsScreen is a later task", "SCR_PROFILE not built
    yet"). A name this task's own screen shares is no excuse."""
    own = set(_screen_names(task.get("screen")))
    out = [m for t in tasks if t.get("id") != task.get("id") and t.get("status") not in ("done", SUPERSEDED)
           for m in (t.get("id"), *_screen_names(t.get("screen"))) if m and m not in own]
    return list(dict.fromkeys(out))


_CODE_NAME_RE = re.compile(r"\b(?:[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+|[a-z][a-z0-9]*[A-Z][A-Za-z0-9]*)\b")


def own_contract_hits(repo: Repo, task: dict, ledger: dict | None, text: str) -> list:
    """What `text` names of the task's own contract: its req tags and code names out of the text of its reqs
    (`price_per_item`). Such work is never out of scope."""
    tagged = by_tag(ledger)
    tags = list(task.get("covers") or []) + list(task.get("covers_data") or [])
    out = [f"[{t}]" for t in _names(text, tags)]
    for t in task.get("covers") or []:
        req = str((tagged.get(t) or {}).get("text") or "")
        out += [f"`{n}` of [{t}]" for n in _names(req, dict.fromkeys(_CODE_NAME_RE.findall(text)))]
    return list(dict.fromkeys(out))


def scope_claims(result: dict) -> list:
    """The result line's `out_of_scope`: [{item, owner, why}] -- what the session saw missing and says is not this
    task's work."""
    rows = result.get("out_of_scope")
    out = []
    for r in rows if isinstance(rows, list) else []:
        r = r if isinstance(r, dict) else {"item": r}
        c = {k: C.short(str(r.get(k) or "").strip(), 300) for k in ("item", "owner", "why")}
        if c["item"]:
            out.append(c)
    return out


_WORD_RE = re.compile(r"[A-Za-z0-9_À-ỹ]{4,}")


def deferral_check(repo: Repo, task: dict, tasks: list, result: dict, report: dict, ledger: dict | None) -> tuple:
    """(refused `out_of_scope` claims, undeclared deferrals). The words "not built" alone prove nothing: of 31 rejected
    sessions 20 had left out work of their own reqs and 11 had only named what other tasks own. So a claim is
    refused when it names the task's own contract or a task that cannot own it, and a sentence of the summary / notes
    that defers work counts unless a claim covers it or it names another unfinished task or its screen."""
    by_id = {t.get("id"): t for t in tasks}
    claims, refused = scope_claims(result), []
    for c in claims:
        hits = own_contract_hits(repo, task, ledger, f"{c['item']} {c['why']}")
        owner = re.match(r"T\d{3,4}\b", c["owner"])
        if hits:
            refused.append(f"`{c['item']}` is this task's own work: {', '.join(hits[:3])}")
        elif not c["owner"] or not c["why"]:
            refused.append(f"`{c['item']}`: name its `owner` (a task id, or `none` when no GDD text of this task asks for "
                           "it) and the `why`")
        elif owner and (owner.group(0) == task.get("id") or owner.group(0) not in by_id):
            refused.append(f"`{c['item']}`: {owner.group(0)} is not another task of the plan")
        elif owner and by_id[owner.group(0)].get("status") == "done":
            refused.append(f"`{c['item']}`: {owner.group(0)} is done and will not build it")
    if not report or not all(v[0] == "built" for v in report.values()):
        return refused, []  # the report itself declares what is missing
    said = [set(w.lower() for w in _WORD_RE.findall(f"{c['item']} {c['why']}")) for c in claims]
    elsewhere = planned_elsewhere(task, tasks)
    text = DESIGNER_NOTE_RE.sub(" ", f"{result.get('summary') or ''} {result.get('notes') or ''}")
    left = []
    for s in re.split(r"(?<=[.;])\s+", text):
        if not DEFERRAL_RE.search(s) or ART_RE.search(s) or _names(s, elsewhere):
            continue
        words = set(w.lower() for w in _WORD_RE.findall(DEFERRAL_RE.sub(" ", s)))
        if any(len(words & x) >= min(2, len(words)) for x in said):
            continue
        left.append(s.strip())
    return refused, left


def deferral_doubts(repo: Repo, task: dict, tasks: list, result: dict, report: dict, ledger: dict | None) -> str:
    refused, left = deferral_check(repo, task, tasks, result, report, ledger)
    return "; ".join(C.short(x, 160) for x in (refused + left)[:4])


def requirement_report(repo: Repo, task: dict, result: dict, ledger: dict, changed: list) -> tuple:
    """({tag: (state, evidence, cause)}, problems). The executor reports every req of the task:
    done + an existing `path:line` -> built; partial / deferred / no evidence / not reported -> partial;
    needs_owner + a `need <kind>: <what>` line -> blocked (everything this session can build is built, the rest
    needs a tool or a person it does not have: the req waits for that follow-up instead of being planned again).
    No report at all -> the attempt is rejected. Work the summary defers without a word about whose it is
    (deferral_check) rejects the attempt ONCE per task (`deferral_asked`): asked again, the same words send the task's
    reqs to the conformance session instead of burning its budget (apply_task_ledger)."""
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
    if not task.get("deferral_asked"):
        refused, left = deferral_check(repo, task, load_tasks(repo), result, report, ledger)
        if refused:
            problems.append(("DEFERRAL_UNDECLARED", "`out_of_scope` cannot hold these -- " + "; ".join(refused[:4])
                             + " -- build it, or report the req it belongs to as `partial` / `deferred` with the reason"))
        if left:
            problems.append(("DEFERRAL_UNDECLARED", "the summary / notes defer work ("
                             + "; ".join(C.short(x, 160) for x in left[:4]) + ") while every req is reported done. For "
                             "each: one of this task's reqs asks for it -> build it, or report that req `partial` / "
                             "`deferred` with the reason; no req of this task asks for it -> declare it in `out_of_scope` "
                             "({\"item\", \"owner\", \"why\"}). When nothing has to be built, change no file and send the "
                             "corrected result line"))
    return report, problems


def followups_of(result: dict, task_id: str) -> list:
    items = [str(x) for x in result.get("followups") or [] if str(x).strip()] if isinstance(result.get("followups"), list) else []
    items += [m.group(0) for m in FOLLOWUP_RE.finditer(str(result.get("notes") or ""))]
    return list(dict.fromkeys(C.short(x, 300) for x in items))


def add_followups(ledger: dict, items: list, task_id: str, reopen: bool = False) -> int:
    """reopen: an item the owner closed is listed again when it comes back."""
    fus = ledger.setdefault("followups", [])
    known = {(f.get("task"), f.get("text")) for f in fus if not reopen or f.get("status") != "closed"}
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


SUITE_ROW = 12  # red whole suites in a row that get a regression task, whatever fails in them
FINAL_HEALS = 5  # rounds of conformance.maxCycles final passes the self-heal opens before a person has to look
PARTIAL_LIMIT = 4  # a req planned again this many times and still partial stops the run (no endless loop)


def mark_partial(q: dict, cause: str) -> None:
    q.update(status="partial", cause=C.short(cause, 400))
    q["partial_count"] = int(q.get("partial_count") or 0) + 1
    q.pop("conform", None)


def set_aside(q: dict) -> None:
    """A req no session could meet becomes an owner item instead of stopping the run."""
    q.update(status="external_dependency", set_aside=True,
             owner_input=f"not met after {q.get('partial_count')} tries, look at it by hand: "
                         f"{C.short(q.get('cause'), 250)}")
    q.pop("conform", None)


PARK_NOTE = "own paths only; also changed by the dev: "  # line of a parked commit's message, then a JSON list


def parked_shared(repo: Repo, ref: str) -> list | None:
    """The files on a parked ref that hold the dev's work too: they never left the tree. None = a ref without PARK_NOTE."""
    note = re.search(rf"^{re.escape(PARK_NOTE)}(\[.*\])$", repo.git("log", "-1", "--format=%B", ref).stdout or "", re.M)
    return None if note is None else json.loads(note.group(1))


def clean_merge(repo: Repo, ref: str, n: str) -> bytes | None:
    """The text of a file that HEAD changed too since the save, both changes in it; None = no clean merge."""
    shas = [repo.git_out("rev-parse", "-q", "--verify", f"{rev}:{n}") for rev in ("HEAD", f"{ref}^", ref)]
    if not all(shas):
        return None
    with tempfile.TemporaryDirectory() as td:
        files = []
        for label, sha in zip(("head", "base", "mine"), shas):
            f = Path(td) / label
            f.write_bytes(subprocess.run(["git", "cat-file", "blob", sha], cwd=str(repo.root), capture_output=True).stdout)
            files.append(str(f))
        r = subprocess.run(["git", "merge-file", "-p", *files], cwd=str(repo.root), capture_output=True)
    return r.stdout if r.returncode == 0 and not r.stdout.startswith(b"version https://git-lfs") else None


def restore_parked(repo: Repo, ref: str, pre: dict, failed: list | None = None, only: set | None = None) -> tuple:
    """Put the work saved on a parked ref back on top of HEAD: (files restored, [files to port by hand]). A file HEAD
    changed too is merged when that is clean, else it keeps the HEAD version -- never conflict markers in the project.
    A file the dev had changed as well is never restored: the saved copy holds their work too. A ref without PARK_NOTE
    (<= 1.3.x saved the whole tree, the dev's own files included) restores nothing by itself. `failed` collects the files
    git or the file system refused: worth another try, with `only` those."""
    if not ref or not repo.git_out("rev-parse", "--verify", "-q", ref):
        return 0, []
    names = (repo.git("diff", "--name-only", "--no-renames", "-z", f"{ref}^", ref).stdout or "").split("\0")
    names = [n for n in names if n and not is_meta(n) and (only is None or n in only)]
    if not names:
        return 0, []
    noted = parked_shared(repo, ref)
    if noted is None:
        return 0, names
    shared, pre, failed = set(noted), pre or {}, [] if failed is None else failed
    root, clash = str(repo.root), [n for n in names if n in shared or n in pre]
    names = [n for n in names if n not in shared and n not in pre]

    def text(rev, path):
        r = subprocess.run(["git", "rev-parse", "-q", "--verify", f"{rev}:{path}"], cwd=root, capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ""

    done, gone, hung = 0, [], 0
    for n in names:
        base, mine, head = text(f"{ref}^", n), text(ref, n), text("HEAD", n)
        if mine == head:
            continue
        if head != base:  # HEAD moved too: a clean three-way merge of a text file, or port it by hand
            merged = clean_merge(repo, ref, n)
            if merged is None:
                clash.append(n)
                continue
            try:
                (repo.root / n).write_bytes(merged)
            except OSError:  # read-only, open in another program, its folder is a file now
                clash.append(n)
                failed.append(n)
                continue
        elif mine:
            code = repo.git("--literal-pathspecs", "checkout", ref, "--", n).returncode if hung < 3 else 124
            hung += code == 124  # 3 calls that never end: the others would not either
            if code != 0:
                clash.append(n)
                failed.append(n)
                continue
        else:
            try:
                (repo.root / n).unlink()
            except (FileNotFoundError, NotADirectoryError):
                pass
            except OSError:
                clash.append(n)
                failed.append(n)
                continue
            gone.append(n)
        done += 1
    drop_empty_dirs(repo, gone)
    unstage(repo)
    return done, clash


def port_lines(task: dict) -> list:
    """What of a task's saved work is not in the tree, and where it is (the commit: the ref moves with the next park)."""
    ref, out = str(task.get("port_sha") or "")[:12] or task.get("parked_ref") or "", []
    if task.get("port"):
        out.append(f"- These files do not hold this task's earlier part, or only some of it (HEAD or the dev changed them "
                   f"too, or git could not put them back): port what is missing from `git show {ref}:<path>` "
                   f"(`git diff {ref}^ {ref} -- <path>`): "
                   + ", ".join(task["port"][:40]) + (f" +{len(task['port']) - 40} more (`git diff --name-only {ref}^ {ref}`)"
                                                     if len(task["port"]) > 40 else ""))
    if task.get("port_old"):
        old = task["port_old"]
        out.append("- Left over from an earlier round, its part was never ported: "
                   + ", ".join(f"`git show {str(sha)[:10]}:{p}`" for p, sha in list(old.items())[:40])
                   + (f" +{len(old) - 40} more" if len(old) > 40 else ""))
    return out


def heal_lines(task: dict) -> list:
    """What a healed task may do beyond a normal attempt -- the gates stay the same."""
    if task.get("regression"):
        return ["", "## Regression task", f"The suite said: {task.get('suite_detail') or '-'}",
                "- The failing tests are this task's work: never answer `blocked: baseline`, never weaken, skip or delete a "
                "test. Only when the GDD text of a newer task replaces what a test pins: change that assert and report "
                'it as `"updated_tests": {"T0xx": "<GDD text and place that sets the value>"}`.',
                "- A test that fails only now and then: make the test or the code deterministic (wait for the state, not "
                "for a number of frames), keep what it asserts.", *port_lines(task)]
    if not task.get("heals"):
        rows = port_lines(task)
        return ["", "## Work of this task that is not in the tree", *rows] if rows else []
    out = ["", f"## Heal round {task['heals']} — this task failed its whole budget before",
           "Find the root cause first (the rejection below; earlier logs: "
           f"`logs/campaign-simple/task-{task['id']}-a*.jsonl`), then finish the task."]
    if task.get("restored"):
        out.append(f"- Its earlier work is back in the working tree ({task['restored']} file(s)): check it against the "
                   "current code, keep what is right.")
    out += port_lines(task)
    out += ["- A baseline failure (compile error or failing test in code you did not touch) is yours to fix now: fix the "
            "code, do not answer `blocked: baseline`.",
            "- A test that is wrong against the GDD, also outside this task's reqs: change only that assert and report "
            'it in the result line as `"updated_tests": {"T0xx": "<GDD text and place that sets the value>"}`. Never '
            "weaken, skip or delete a test for any other reason."]
    return out


def reported_test_updates(repo: Repo, task: dict, result: dict) -> dict:
    """{older task id: reason} the session reported for asserts its GDD text replaces -- from the first attempt on: a
    planner that missed `updates_tests` parked tasks on correct work. The reason names the req of
    THIS task that sets the new value; a healed task may also repair a baseline test, with the GDD place."""
    known = {t.get("id") for t in load_tasks(repo)} - {task.get("id")}
    rows = result.get("updated_tests")
    tags = list(task.get("covers") or []) + list(task.get("covers_data") or [])
    return {k: C.short(str(v), 300) for k, v in rows.items() if k in known and len(str(v).strip()) >= 15
            and (task.get("heals") or not tags or _names(str(v), tags))} if isinstance(rows, dict) else {}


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
            msg = o.get("message") if isinstance(o.get("message"), dict) else {}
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
    asst = [o for o in objs if o.get("type") == "assistant" and isinstance(o.get("message"), dict)
            and o["message"].get("id") is not None]
    idcat, msgcats, usage = {}, {}, {}
    for o in asst:
        msg = o["message"]
        cats = []
        for c in C.content_blocks(o):
            if c.get("type") == "tool_use" and c.get("name") is not None:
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
            cats = [idcat[c["tool_use_id"]] for c in C.content_blocks(o)
                    if c.get("type") == "tool_result" and c.get("tool_use_id") in idcat]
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


# --------------------------------------------------------------------------- the controller's own Unity check
class Bridge:
    """The HTTP side of the Unity MCP plugin in this checkout's Editor: lets the controller compile and run the
    suite itself, so a gate never depends on how a session ordered or worded its tool calls."""
    PORTS = range(7890, 7900)

    def __init__(self, port: int):
        self.port = port

    @classmethod
    def find(cls, repo: Repo, patience: float = 0):
        """The bridge of this checkout's Editor, or None. A port that accepts but does not answer is an Editor whose
        main thread is busy (an EditMode suite blocks it for minutes): asked again for `patience` seconds."""
        end = time.monotonic() + patience
        while True:
            busy = False
            for port in cls.PORTS:
                try:
                    info = cls(port).call("ping", None, 3)
                    if os.path.realpath(str(info.get("projectPath") or "")) == os.path.realpath(str(repo.root)):
                        return cls(port)
                except (OSError, ValueError, AttributeError) as exc:
                    busy = busy or "timed out" in str(exc)
            up = editor_running(repo) if time.monotonic() < end else False  # running, port closed: still booting
            if not (busy if up is None else up):  # a busy Editor of another project is not worth waiting for
                return None
            time.sleep(5)

    def call(self, route: str, body: dict | None = None, timeout: float = 30) -> dict:
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/{route}",
                                     data=None if body is None else json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout) as r:
            obj = json.loads(r.read().decode("utf-8", "replace"))
        if isinstance(obj, dict) and isinstance(obj.get("data"), dict):
            obj = obj["data"]
        if not isinstance(obj, dict):
            raise ValueError(f"{route}: not a JSON object")
        return obj


def editor_verdict(jobs: dict, need_smoke: bool) -> tuple:
    """('ok' | 'failed', detail, summary) of the finished whole-suite jobs {mode: job}."""
    parts, failed = [], []
    for mode, job in jobs.items():
        summ = job.get("summary") if isinstance(job.get("summary"), dict) else {}
        total, passed, nfail = (int(summ.get(k) or 0) for k in ("total", "passed", "failed"))
        parts.append(f"{mode} {passed}/{total}")
        if str(job.get("status")).lower() != "succeeded" or nfail:
            rows = _job_failures(job)
            failed.append(f"{mode}: {nfail} of {total} test(s) failed" + (f" -- {'; '.join(rows[:4])}" if rows else "")
                          + (f" (run error: {C.short(str(job.get('error')), 200)})" if job.get("error") else ""))
        elif total == 0 and mode == "PlayMode" and need_smoke:  # EditMode: a first task may have nothing to pin
            failed.append(f"{mode} ran 0 tests")
    return ("failed" if failed else "ok"), "; ".join(failed), " · ".join(parts)


# --------------------------------------------------------------------------- controller
class Controller(C.Controller):
    # what the newest verify_in_editor() saw fail; last_modes {test: mode it ran in}
    last_failed, last_flaky, last_unnamed, last_modes = (), (), False, {}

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
        if ev and kind in HEAL_KINDS:
            self.notify(ev, message, title="🛠️ Self-Heal", description="Campaign-simple hit a state that used to stop it "
                                                                       "and went on by itself. It has NOT stopped.")
        elif ev:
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
        if C.test_override_warning():   # before configure_session_env sets CAMPAIGN_CLAUDE_CMD itself
            self.say(f"WARNING: {C.test_override_warning()}")
        ctx = configure_session_env(self.repo, self.cfg)
        self.state.set(status="running", run_id=self.run_id, started_at=C.iso(), pid=os.getpid(), last_error=None,
                       stuck_reason=None, plan_attempts=0, editor_recoveries=0, ram_skip_notified=False,
                       final_strict=False, final_heals=0, editor_unreached=0, plan_heals=0, conform_split=0)
        p, e = self.cfg["plan"], self.cfg["execute"]
        self.repo.home_branch = home_branch(self.repo, self.state)
        self.state.set(home_branch=self.repo.home_branch)
        self.tests_on = tests_active(self.repo, self.cfg)
        gates = "compile · " + (f"tests (EditMode + PlayMode{' + boot smoke' if self.cfg['tests']['smoke'] else ''}"
                                f"{', own tests per task, whole suite every ' + str(self.cfg['tests']['fullEvery']) if self.cfg['tests']['perTask'] == 'own' else ''}, "
                                f"{self.repo.tests_rel()})" if self.tests_on else
                                "tests OFF" + ("" if self.cfg["tests"]["enabled"] else " (tests.enabled=false)") +
                                ("" if self.repo.has_test_framework() else f" ({TEST_FRAMEWORK} not in Packages/manifest.json)")) \
            + " · preflight · ledger (P20 checks" \
            + (f" + conformance {self.cfg['conformance']['model']}/{self.cfg['conformance']['effort']})"
               if self.cfg["conformance"]["enabled"] else ", conformance OFF)") \
            + (f" · new-ui: mockup ({self.cfg['mockup']['model']}/{self.cfg['mockup']['effort']}) + screen_template gate"
               if self.cfg["mockup"]["enabled"] else "")
        ui_bits = [x for x, on in ((f"approved mockups reused (mockup.source={mockup_source(self.cfg)})",
                                    mockup_source(self.cfg) != "draft"),
                                   ("cheats", cheats_active(self.repo, self.cfg)),
                                   ("polish", polish_active(self.cfg))) if on]
        if ui_bits:
            gates += " · new-ui " + " + ".join(ui_bits)
        self.say(f"Campaign-simple {VERSION} -- {self.repo.root.name} ({self.repo.root})")
        self.say(f"plan: {p['model']} / effort {p['effort']} · execute: {exec_routes_text(e)} · {ctx}")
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
                              f"Plan {p['model']}/{p['effort']} · execute {exec_routes_text(e)} · {ctx}\n"
                              f"Gates: {gates}\n"
                              f"Progress: {c['done']}/{len(tasks)} task(s) done, {c['parked']} parked, "
                              f"{(plan or {}).get('rounds', 0)} planning round(s)"
                              + (f", ledger {lc.get('verified', 0)} verified / {lc.get('pending', 0) + lc.get('partial', 0)} "
                                 f"open of {sum(v for k, v in lc.items() if k != 'removed')} req(s)" if ledger else "")
                              + f"\nNext: {kind} -- {reason}\nCost so far: {self.cost_line()}",
                   "CAMPAIGN_STARTED")
        code = EXIT_ERROR
        try:
            if self.tests_on:
                self.drop_orphan_suite()
            code = self.supervised_loop() if self.cfg["heal"]["enabled"] else self.loop()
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
                      EXIT_OWNER: "waiting-owner", EXIT_STOPPED: "stopped"}.get(code, "error")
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
                numbered = number_decisions(plan.get("notes") or [], L.reserved_decision_ids(ledger, self.cfg))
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

    # -- self-heal ---------------------------------------------------------
    def supervised_loop(self) -> int:
        """loop() that survives a crash and a lost login: back off, then go on from the state on disk."""
        crashes = logins = 0
        mark = None
        while True:
            done = counts(load_tasks(self.repo))["done"]
            if done != mark:
                mark, crashes, logins = done, 0, 0
            try:
                return self.loop()
            except C.AuthFailure:
                logins += 1
                delay = min(900 * 2 ** (logins - 1), 3600)
                what = f"claude is not logged in -- trying again in {delay // 60} min (run `claude` + /login on this machine)"
            except Exception as exc:  # noqa: BLE001
                crashes += 1
                self.say(traceback.format_exc())
                self.state.set(last_error=f"{type(exc).__name__}: {exc}")
                if crashes > 6:
                    raise
                delay = min(60 * 2 ** (crashes - 1), 1800)
                what = f"{type(exc).__name__}: {exc} -- the controller goes on in {delay // 60} min ({crashes}/6)"
            self.kill_child()
            self.set_context(self.title(), "campaign")
            self.event("HEAL_RESTART", what, "TASK_RECOVERING")
            if not self.sleep(delay):
                self.event("STOPPED", "stopped on request", "CAMPAIGN_STOPPED")
                return EXIT_STOPPED

    def heal_stuck(self, reason: str) -> bool:
        """The run has no next step: open one. True = the state changed, decide again. Every branch is bounded: a
        parked task gets heal.maxRounds more rounds, then its reqs are planned again; a req that keeps failing is
        set aside as an owner item, and the rest of the GDD goes on."""
        if not self.cfg["heal"]["enabled"]:
            return False
        tasks = load_tasks(self.repo)
        parked = [t for t in tasks if t.get("status") == "parked"]
        if parked:
            row = int(self.state.get("parks_in_a_row") or 0)
            if row >= 4:  # not one bad task but a broken environment: wait it out instead of burning the budget
                delay = min(3600 * 2 ** min(row - 4, 3), 21600)
                self.event("HEAL", f"{row} parks in a row without a finished task -- something shared looks broken (Editor, "
                                   f"machine, project); next try in {delay // 3600} h. Last: "
                                   f"{C.short(parked[-1].get('last_error'), 300)}", "TASK_RECOVERING")
                if not self.sleep(delay):
                    return True  # the loop sees the stop request
            t = min(parked, key=lambda x: int(x.get("heals") or 0))
            if int(t.get("heals") or 0) < int(self.cfg["heal"]["maxRounds"]):
                busy = self.git_free(t)
                if busy:
                    return False
                if busy is None:
                    return True
                self.unpark(t["id"])
            else:
                self.supersede(t["id"])
            return True
        blocked = [t for t in tasks if t.get("status") == "pending"]
        if blocked:  # a dependency that does not exist (or a cycle): plan their reqs again
            for t in blocked:
                self.supersede(t["id"])
            return True
        ledger = load_ledger(self.repo)
        if ledger is None:
            return False
        stubborn = [q for q in L.contract_reqs(ledger) if q.get("status") == "partial"
                    and int(q.get("partial_count") or 0) >= PARTIAL_LIMIT]
        if stubborn:
            for q in stubborn:
                set_aside(q)
            save_ledger(self.repo, ledger)
            self.event("SET_ASIDE", f"{len(stubborn)} req(s) not met after {PARTIAL_LIMIT} tries -- set aside for the "
                       "owner (GDD-Coverage.md; `retry --set-aside` opens them again), the campaign goes on: "
                       + "; ".join(f"{q['tag']} ({C.short(q.get('cause'), 120)})" for q in stubborn[:5]), "TASK_RECOVERING")
            return True
        n = int(self.state.get("final_heals") or 0) + 1
        if "final conformance pass" in reason and n <= FINAL_HEALS:
            # from here a req the final pass rejects is set aside at once: each cycle leaves fewer reqs open
            ledger["final_cycles"] = 0
            save_ledger(self.repo, ledger)
            self.state.set(final_strict=True, final_heals=n)
            self.event("HEAL", reason + " -- one more round; a req that still fails goes to the owner list",
                       "TASK_RECOVERING")
            return True
        return False

    def before_step(self, tasks: list, ledger: dict | None) -> None:
        """Repair what decide() cannot see: planned reqs no live task will build, the strict final pass."""
        if ledger is None or not self.cfg["heal"]["enabled"]:
            return
        live = {t["id"] for t in tasks if t.get("status") in ("pending", "running", "parked")}
        strict, changed = bool(self.state.get("final_strict")), 0
        for q in L.contract_reqs(ledger):
            if q.get("status") == "planned" and not live & set(q.get("tasks") or []):
                q["status"] = "pending"
                changed += 1
            if strict and q.get("status") == "partial" and int(q.get("partial_count") or 0) < PARTIAL_LIMIT:
                q["partial_count"] = PARTIAL_LIMIT
                changed += 1
        if changed:
            save_ledger(self.repo, ledger)

    def unpark(self, task_id: str) -> None:
        """A parked task runs again with a fresh budget on top of its own saved work."""
        tasks = load_tasks(self.repo)
        task = next(t for t in tasks if t.get("id") == task_id)
        task.pop("editor_lost", None)
        left = task.pop("parked_left", None) or {}  # its own files that could not be put back when it was parked
        pre = {p: h for p, h in dirty_snapshot(self.repo).items() if left.get(p) != h}
        both, ref, shared = set(), task.get("parked_ref") or "", task.pop("parked_shared", None) or {}
        on_ref = set((self.repo.git("diff", "--name-only", "--no-renames", "-z", f"{ref}^", ref).stdout or "").split("\0")) if ref else set()
        noted = bool(ref) and PARK_NOTE in (self.repo.git("log", "-1", "--format=%B", ref).stdout or "")
        for p in [p for p in pre if noted and p in on_ref and p not in shared and unity_folder_meta(self.repo, ref, p)]:
            pre.pop(p)
        for p in [p for p in pre if p in on_ref and p not in shared and (self.repo.root / p).is_file()]:
            if self.repo.git_out("hash-object", "--", p) == self.repo.git_out("rev-parse", "--verify", "-q", f"{ref}:{p}"):
                both.add(p)  # exactly what was saved: nothing to port
                if noted:
                    pre.pop(p)  # only the task's own files are on such a ref: Unity wrote this one again
        for p, (before, parked) in shared.items():
            if pre.get(p) == parked:  # a file of the dev the task had changed too, untouched since: still both's
                pre[p] = before
                both.add(p)
        n = int(task.get("heals") or 0) + 1
        task.update(status="running", attempts=0, heals=n, pre_dirty=pre)
        if ref and noted:
            task["aside"] = {"ref": ref, "was": "", "heal": True}  # a controller that dies in the middle goes on at the next start
        save_tasks(self.repo, tasks)  # first: files restored before a crash are the task's, not pre-dirty
        restored, clash = restore_parked(self.repo, ref, pre)
        task.pop("aside", None)
        clash = [p for p in clash if p not in both]
        # what an earlier round was told to port and never touched is not on the newest save: keep where it is
        last = lambda p: task.get("port_sha") or (self.save_of(ref, p) if ref else "")  # <= 1.4.0: no sha
        older = dict(task.get("port_old") or {}, **{p: last(p) for p in task.get("port") or [] if last(p)})
        task.update(restored=restored, port=clash, port_sha=self.repo.git_out("rev-parse", "--verify", "-q", ref) if ref else None,
                    port_old={p: sha for p, sha in older.items() if p not in on_ref})
        save_tasks(self.repo, tasks)
        self.event("HEAL", f"{task_id} back from parked (heal round {n}/{self.cfg['heal']['maxRounds']}): "
                           + (f"{restored} file(s) of its work restored" if restored else "no work restored")
                           + (f", {len(clash)} to port by hand" if clash else ""), "TASK_RECOVERING")

    def save_of(self, ref: str, path: str) -> str:
        """The newest older save on a parked ref (its second parents) that holds a change of `path`, "" = none."""
        sha = self.repo.git_out("rev-parse", "--verify", "-q", f"{ref}^2") or ""
        while sha and self.repo.git("--literal-pathspecs", "diff", "--quiet", f"{sha}^", sha, "--", path).returncode == 0:
            sha = self.repo.git_out("rev-parse", "--verify", "-q", f"{sha}^2") or ""
        return sha

    def supersede(self, task_id: str) -> None:
        """Give a task up: its reqs, and those of the tasks waiting on it, go back to the planner."""
        tasks, ledger = load_tasks(self.repo), load_ledger(self.repo)
        gone = {task_id}
        while True:
            more = {t["id"] for t in tasks if t.get("status") == "pending" and gone & set(t.get("depends_on") or [])}
            if more <= gone:
                break
            gone |= more
        tagged = by_tag(ledger)
        for t in tasks:
            if t["id"] not in gone:
                continue
            t["status"] = SUPERSEDED
            for tg in (t.get("covers") or []) + (t.get("covers_data") or []):
                q = tagged.get(tg)
                if q is None or q.get("status") not in ("planned", "partial"):
                    continue
                if t["id"] == task_id:
                    mark_partial(q, f"{task_id} failed every attempt: {C.short(t.get('last_error'), 250)}")
                    q["partial_count"] = int(q["partial_count"]) + 1  # a whole task budget: two of them set it aside
                else:
                    q["status"] = "pending"
        save_tasks(self.repo, tasks)
        if ledger is not None:
            ledger["final_clean"] = ""
            save_ledger(self.repo, ledger)
        self.event("SUPERSEDED", f"{task_id} given up after {self.cfg['heal']['maxRounds']} heal round(s): its reqs are "
                                 "planned again" + (f", with {', '.join(sorted(gone - {task_id}))} that waited on it"
                                                    if len(gone) > 1 else ""), "TASK_RECOVERING")

    def verify_in_editor(self, need: dict | None = None, why: str = "the session log lacks gate evidence") -> tuple:
        """The controller compiles and runs the tests itself: ('ok' | 'errors' | 'failed' | 'unavailable', detail,
        summary). need {mode: None = whole suite | [classes]}; default: the whole suite of both modes.
        A few failed tests run once more on their own: one that passes then is flaky, not a regression."""
        need = {m: None for m in TEST_MODES} if need is None else need
        need_smoke = bool(self.cfg["tests"]["smoke"])
        self.last_failed, self.last_flaky, self.last_unnamed, self.last_modes = [], [], False, {}  # unnamed: no test's name
        self.ram_guard()  # the suites a session ran leave a bloated Editor: 67 GB and 4-minute reloads were seen
        bridge = Bridge.find(self.repo, 1200)
        if bridge is None:
            return "unavailable", "no Unity Editor answers for this checkout", ""
        self.say(f"  {why} -- the controller compiles and runs the tests itself ("
                 + (", ".join(f"{m} {'whole suite' if c is None else str(len(c)) + ' class(es)'}" for m, c in need.items())
                    or "compile only") + ")")

        def ask(route: str, body: dict) -> dict:
            """A read-only call, asked again while the Editor is busy or reloading. A suite may block it for long: its port
            still takes calls then, a closed one for 15 min is an Editor that is gone."""
            start = gone = time.monotonic()
            most = 7200 if route == "testing/get-job" else 900
            while True:
                try:
                    return bridge.call(route, body, 60)
                except (OSError, ValueError) as exc:
                    now = time.monotonic()
                    if not isinstance(getattr(exc, "reason", exc), ConnectionRefusedError):
                        gone = now
                    if self.stop_request() or now - start > most or now - gone > 900:
                        raise RuntimeError(f"{route}: {exc}")
                    time.sleep(3)

        def settle(minutes: int) -> None:
            end, calm = time.monotonic() + minutes * 60, 0
            while calm < 3:
                if self.stop_request():
                    raise RuntimeError("stop requested")
                if time.monotonic() > end:
                    raise RuntimeError(f"the Editor did not settle in {minutes} min")
                time.sleep(2)
                try:
                    st = bridge.call("editor/state", {})
                    calm = calm + 1 if not st.get("isCompiling") and not st.get("isPlaying") else 0
                except (OSError, ValueError):
                    calm = 0  # the bridge restarts with every domain reload

        def reload_domain() -> None:
            try:  # static state of the last run must not reach the next one; the answer is lost in the reload
                bridge.call("editor/execute-code", {"code": "UnityEditor.EditorUtility.RequestScriptReload(); return 1;"})
            except (OSError, ValueError):
                pass
            time.sleep(5)
            settle(10)

        def suite(mode: str, names: list | None = None) -> dict:
            end = time.monotonic() + 900
            while True:  # a run the session left behind ends first
                cur = _find_job(ask("testing/get-job", {})) or {}
                if str(cur.get("status") or "").lower() not in ("running", "queued") or time.monotonic() > end:
                    break
                if self.stop_request():
                    raise RuntimeError("stop requested")
                time.sleep(5)
            last, job = cur.get("jobId"), None
            end, cleared = time.monotonic() + 600, False
            while job is None:
                try:
                    got = bridge.call("testing/run-tests", dict({"mode": mode}, **({"testNames": names} if names else {})), 120)
                except (OSError, ValueError) as exc:
                    if not isinstance(getattr(exc, "reason", exc), ConnectionRefusedError):
                        job = {"jobId": None}  # started, but the suite blocks the Editor's main thread: the newest job is ours
                        break
                    got = {"error": "the bridge is restarting"}  # nothing received the call
                job = _find_job(got)
                if job is None:  # refused: compiling, a run still cleaning up, or a stuck job -- cleared once
                    why = str(got.get("error") or got.get("message") or "no job id")
                    if self.stop_request():
                        raise RuntimeError("stop requested")
                    if time.monotonic() > end:
                        raise RuntimeError(f"{mode} does not start: {why}")
                    if "already in progress" in why and not cleared:
                        cleared = True
                        try:  # clears only: whether the same call also starts a run depends on the plugin version
                            bridge.call("testing/run-tests", {"mode": mode, "clearStuck": True}, 120)
                        except (OSError, ValueError):
                            pass
                    time.sleep(5)
            seen, moved = None, time.monotonic()
            while str(job.get("status") or "").lower() not in ("succeeded", "failed"):
                if self.stop_request():
                    raise RuntimeError("stop requested")
                if time.monotonic() - moved > 900:
                    raise RuntimeError(f"{mode}: no progress for 15 min")
                time.sleep(5)
                body, asked = {"jobId": job["jobId"]} if job["jobId"] else {}, time.monotonic()
                got = _find_job(ask("testing/get-job", dict(body, includeFailedOnly=True)))
                if time.monotonic() - asked > 60:  # the suite blocked the Editor all that time: it was busy, not stuck
                    moved = time.monotonic()
                if not got or (not job["jobId"] and (got.get("jobId") == last or _test_mode(got.get("mode")) != mode)):
                    continue
                job = got
                now = json.dumps(job.get("progress"), sort_keys=True)
                if now != seen:
                    seen, moved = now, time.monotonic()
            return job

        def not_loaded(mode: str, names: list) -> list | None:
            """Of these classes the ones on disk that Unity holds no test of; None = the Editor cannot tell, or not for sure."""
            classes, out, sure = test_classes(self.repo, mode), [], True
            for name in names:
                simple = re.split(r"[.+]", name)[-1]
                try:
                    settle(5)
                    got = bridge.call("testing/list-tests", {"mode": mode, "nameFilter": simple}, 120)
                except (OSError, ValueError):
                    return None
                if not isinstance(got.get("tests"), list):
                    return None
                full = [str(t.get("fullName") or "") for t in got["tests"] if isinstance(t, dict)]
                if any(_filter_covers({"testNames": [name]}, x) for x in full):
                    continue
                if name not in classes or any(re.search(rf"(?:^|[.+]){re.escape(simple)}(?:[.(+<]|$)", x) for x in full) \
                        or any(_CS_IF_RE.search(_text(self.repo.root / f)) for f in classes[name]["files"]):
                    sure = False  # gone from disk, known under another full name, or behind an #if
                else:
                    out.append(name)
            return out if out or sure else None

        try:
            settle(10)
            try:
                bridge.call("editor/execute-menu-item", {"menuPath": "Assets/Refresh"}, 300)
            except (OSError, ValueError):
                pass  # a long import or the reload cut the answer: settle() waits for the end of it
            time.sleep(3)
            settle(20)
            errors = ask("compilation/errors", {"severity": "error"})
            if int(errors.get("count") or 0) > 0:
                rows = [str(x.get("message") or x) if isinstance(x, dict) else str(x) for x in errors.get("entries") or []]
                return "errors", "; ".join(C.short(x, 200) for x in rows[:6]) or f"{errors['count']} error(s)", ""
            if not self.tests_on:
                return "ok", "", ""
            jobs = {}
            for mode in (m for m in TEST_MODES if m in need):
                names = need[mode]
                reload_domain()
                jobs[mode] = suite(mode, names)
                least = sum(least_tests(self.repo)[mode].get(n, 1) for n in set(names or []))
                short = names and not _ran_all(jobs[mode], {"testNames": names}, least) and not jobs[mode].get("error")
                lost = not_loaded(mode, names) if short else []
                if lost:  # the whole suite would be green without them too
                    self.last_unnamed = True
                    classes = test_classes(self.repo, mode)
                    where = ", ".join(f"{n} ({classes[n]['file']})" for n in lost[:4])
                    return "failed", (f"{mode}: Unity holds no test of {where} -- the file is "
                                      "not compiled into this mode's test assembly: look at its folder, its .asmdef and the Editor "
                                      "console"), f"{mode} {_job_counts(jobs[mode])[1]}/{_job_counts(jobs[mode])[0]}"
                if short and (lost is None or not _ran_all(jobs[mode], {"testNames": names})):
                    self.say(f"  {mode}: the runner found only {_job_counts(jobs[mode])[0]} test(s) for {len(names)} name(s) with "
                             f"at least {least} -- the whole suite of this mode runs instead")
                    names = None
                    reload_domain()
                    jobs[mode] = suite(mode)
                if editor_verdict({mode: jobs[mode]}, need_smoke)[0] != "failed":
                    continue
                bad = _failed_names(jobs[mode]) if not jobs[mode].get("error") else []
                reload_domain()
                if not bad or len(bad) > 30:
                    jobs[mode] = suite(mode, names)  # no usable list of failures: once more, all of it
                    bad = _failed_names(jobs[mode])
                    if editor_verdict({mode: jobs[mode]}, need_smoke)[0] == "failed":
                        self.last_modes.update(dict.fromkeys(bad, mode))
                        self.last_failed += bad
                        self.last_unnamed = self.last_unnamed or not bad or bool(jobs[mode].get("error"))
                    continue
                self.last_modes.update(dict.fromkeys(bad, mode))
                again = suite(mode, bad)
                still = _failed_names(again) if _job_failed(again) else []
                if not again.get("error") and _job_counts(again)[0] >= len(bad) and (still or not _job_failed(again)):
                    self.last_flaky += [n for n in bad if n not in still]
                    total = _job_counts(jobs[mode])[0]
                    jobs[mode] = dict(again, summary={"total": total, "passed": total - len(still), "failed": len(still)})
                    self.last_failed += still
                else:
                    self.last_failed += bad
            try:  # a PlayMode run is reported before the Editor left Play Mode and deleted its test scene
                settle(5)
            except RuntimeError:
                pass
            verdict = editor_verdict(jobs, need_smoke)
            return verdict if not self.last_flaky else (verdict[0], verdict[1], verdict[2] + (
                f" · {len(self.last_flaky)} flaky, passed when run again"))
        except (OSError, ValueError, RuntimeError) as exc:
            return "unavailable", f"{type(exc).__name__}: {exc}", ""

    def loop(self) -> int:
        refreshed = False
        mockups_checked = False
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
                if ledger is None and self.cfg["heal"]["enabled"] and load_ledger(self.repo) is not None:
                    ledger = load_ledger(self.repo)
                    self.event("HEAL", "the GDD cannot be extracted -- going on with the last good ledger: "
                               + "; ".join(C.short(e, 200) for e in (self.state.get("extract_errors") or [])[:6]),
                               "TASK_RECOVERING")
                if ledger is None:
                    errs = self.state.get("extract_errors") or []
                    return self.stuck(f"the GDD cannot be extracted ({len(errs)} problem(s)): "
                                      + "; ".join(C.short(e, 200) for e in errs[:6])
                                      + " -- fix the GDD or the config (`campaign-simple.py extract --dry-run` lists "
                                        "them), then /campaign-simple")
            if not mockups_checked:
                mockups_checked = True
                bad = inventory_blockers(self.repo, self.cfg, tasks, planned=True)
                if bad and self.cfg["heal"]["enabled"]:
                    self.event("HEAL", mockups_stuck_reason(self.repo, bad) + " Until then those screens build without "
                                                                              "a mockup.", "TASK_RECOVERING")
                elif bad:
                    return self.stuck(mockups_stuck_reason(self.repo, bad))
            self.before_step(tasks, ledger)
            kind, task, reason = decide(tasks, plan, ledger, self.conf())
            if self.suite_due(kind, task):
                kind, task, reason = "REGRESS", None, (f"the whole test suite: {int(self.state.get('since_full') or 0)} task(s) "
                                                       f"since the last one, next {kind.lower()}")
            self.lease.update(step=kind, task=(task or {}).get("id"), reason=reason, at=C.iso())
            self.state.set(step=kind, step_reason=reason)
            self.say(f"STEP  {kind} -- {reason}")
            if kind in ("PLAN", "DONE", "OWNER"):
                self.round_done(tasks, plan, ledger)
            if kind == "EXECUTE":
                code = self.execute(task["id"])
            elif kind == "REGRESS":
                code = self.regress(tasks, plan)
            elif kind == "PLAN":
                fresh = self.ledger_now(plan, tasks)  # the GDD may have changed since the last round
                if fresh is None and self.cfg["heal"]["enabled"]:
                    fresh = load_ledger(self.repo)
                if fresh is None:
                    refreshed = False
                    continue
                code = self.plan(plan, tasks, fresh)
            elif kind == "CONFORM":
                code = self.conform(ledger, tasks, plan)
            elif kind == "OWNER":
                return self.wait_owner(ledger)
            elif kind == "STUCK":
                if self.heal_stuck(reason):
                    continue
                hint = (" -- `/campaign-simple` again retries the parked tasks with a fresh budget (`status` shows why "
                        "each was parked)") if "parked" in reason or "blocked" in reason else \
                    " -- read GDD-Coverage.md (Still open), fix the cause, then /campaign-simple"
                return self.stuck(reason + hint)
            else:
                return self.finish(tasks, plan, ledger, reason)
            if code is not None:
                return code

    def suite_due(self, kind: str, task: dict | None) -> bool:
        """The controller's whole suite: every tests.fullEvery tasks that proved only their own part, and before a round
        is judged, planned on or finished. Never in the middle of a task."""
        n = int(self.state.get("since_full") or 0)
        if n <= 0 or not getattr(self, "tests_on", False):
            return False
        if kind == "EXECUTE":
            return (task or {}).get("status") == "pending" and not (task or {}).get("regression") \
                and n >= int(self.cfg["tests"]["fullEvery"])
        return kind in ("CONFORM", "PLAN", "DONE", "OWNER")

    def regress(self, tasks: list, plan: dict | None) -> int | None:
        """One whole suite without a model. Green: the counters start again. Red: a regression task goes to the head of
        the queue; the suite is due again before the round can end. The tries are counted per test: one that is still red
        after 3 regression tasks of its own is listed for the owner. SUITE_ROW red suites in a row, whatever fails (names
        that change with every run, fixes that break the next test), list everything red: a run always ends. The boot smoke is
        never listed: every task needs it, so a game that does not boot stops the run."""
        n = int(self.state.get("since_full") or 0)
        head = self.repo.head()
        verdict, detail, summary = self.verify_in_editor(None, f"{n} task(s) ran only their own tests")
        if self.stop_request():
            return None
        if verdict == "unavailable":
            tries = int(self.state.get("suite_tries") or 0) + 1
            self.state.set(suite_tries=tries)
            if tries < 3:
                self.event("REGRESSION", f"the whole suite did not run ({C.short(detail, 200)}) -- trying again ({tries}/3)")
                self.editor_recovery(tries + 1)
                return None
            if tries == 3 and self.cfg["heal"]["enabled"] and Bridge.find(self.repo) is None and self.wait_for_editor(tries + 1):
                return None  # it was only gone: one more try
            self.state.set(suite_tries=0)
            return self.stuck(f"the whole test suite did not run 3 times: {C.short(detail, 300)} -- check the Unity Editor "
                              "of this project, then /campaign-simple")
        self.state.set(suite_tries=0)
        flaky = f"\nFlaky (failed in the suite, passed alone): {', '.join(self.last_flaky[:8])}" if self.last_flaky else ""
        if verdict != "errors":
            self.suite_flaky(list(self.last_flaky))
        if verdict == "ok":
            self.state.set(since_full=0, suite_green=head, suite_tried={}, suite_row=0, suite_known=[])
            self.event("REGRESSION", f"whole suite green after {n} task(s): {summary}{flaky}")
            return None
        known = set(self.state.get("suite_known") or [])
        nameless = verdict == "errors" or self.last_unnamed or not self.last_failed  # no compile, 0 tests, a run error
        if not nameless:
            known &= set(self.last_failed)  # a listed test that passes again is nobody's excuse any more
        red = [x for x in self.last_failed if x not in known]
        if not red and not nameless:
            self.state.set(since_full=0, suite_tried={}, suite_row=0, suite_known=sorted(known))
            self.event("REGRESSION", f"whole suite: only tests already listed for the owner fail: {summary}{flaky}")
            return None
        tried = dict(self.state.get("suite_tried") or {})  # {test: regression tasks it had}; "" = a failure without a name
        row = int(self.state.get("suite_row") or 0) + 1
        many = row > SUITE_ROW
        if not nameless:
            tried.pop("", None)
        elif int(tried.get("") or 0) >= 3 or many:
            tried.pop("", None)
            self.state.set(suite_tried=tried, suite_row=0)
            return self.stuck(f"the whole suite is still red after {SUITE_ROW if many else 3} regression tasks: {C.short(detail, 400)}")
        self.state.set(suite_row=row, suite_known=sorted(known))
        given_up = [x for x in red if many or int(tried.get(x) or 0) >= 3]
        smoke = [x for x in given_up if SMOKE_FILE[:-3] in re.split(r"[.+(]", x)]
        if smoke:
            self.state.set(suite_tried={k: v for k, v in tried.items() if k not in smoke}, suite_row=0)
            return self.stuck(f"the boot smoke is still red after {SUITE_ROW if many else 3} regression tasks ({', '.join(smoke[:3])}): "
                              f"{C.short(detail, 400)} -- fix what stops the game from booting (or `config set tests.smoke=false` "
                              f"and delete {scaffold_paths(self.repo)['smoke']}), then /campaign-simple")
        if given_up:
            red = [x for x in red if x not in given_up]
            why = f"after {SUITE_ROW} regression tasks in a row" if many else "after 3 regression tasks"
            ledger = load_ledger(self.repo)
            if ledger is not None:
                rest = given_up[30:]
                add_followups(ledger, [f"need owner: test {x} still fails {why}" for x in given_up[:30]]
                              + ([f"need owner: {len(rest)} more tests still fail {why}: {C.short(', '.join(rest), 1500)}"] if rest else []),
                              "suite", reopen=True)
                save_ledger(self.repo, ledger)
            self.state.set(suite_known=sorted(known | set(given_up)))  # after the list: a crash in between lists them again
            self.event("REGRESSION", f"{len(given_up)} test(s) still fail {why} -- listed as follow-ups for "
                       f"the owner, the campaign goes on: {', '.join(given_up[:8])}", "TASK_RECOVERING")
            if not red and not nameless:  # the next red suite starts a new row; after a cut-off one it gets 3 tasks
                self.state.set(since_full=0, suite_row=SUITE_ROW - 3 if many else 0)
                return None
        t = regression_task(self.repo, tasks, plan, verdict, detail, red, self.state.get("suite_green"), n, self.last_modes)
        if nameless:
            t["must_run"] = dict.fromkeys(TEST_MODES)
        at = next((i for i, x in enumerate(tasks) if x.get("status") == "pending"), len(tasks))
        tasks.insert(at, t)
        save_tasks(self.repo, tasks)
        for x in red + ([""] if nameless else []):
            tried[x] = int(tried.get(x) or 0) + 1
        self.state.set(since_full=1, suite_tried=tried)
        self.event("REGRESSION", f"whole suite red after {n} task(s): {summary or 'no run'} -- {t['id']} fixes it next: "
                                 f"{C.short(detail, 400)}{flaky}", "TASK_RECOVERING")
        return None

    def suite_flaky(self, names: list) -> None:
        """A test that fails in 3 whole suites in a row and passes alone each time is no accident: state another test leaves
        behind, or timing. It blocks nothing, but the owner gets to know."""
        old = self.state.get("suite_flaky") or {}
        if not names and not old:
            return
        now = {x: int(old.get(x) or 0) + 1 for x in names}
        ledger = load_ledger(self.repo) if 3 in now.values() else None
        if ledger is not None:
            add_followups(ledger, [f"need owner: test {x} fails in the whole suite and passes alone, 3 suites in a row -- state "
                                   "left by another test, or timing" for x, k in now.items() if k == 3][:30], "suite", reopen=True)
            save_ledger(self.repo, ledger)
        self.state.set(suite_flaky=now)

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
        unused = unused_mockups(self.repo, self.cfg, tasks)
        if unused:
            lines.append(f"Approved mockups no task built ({MOCKUPS_DIR}): {', '.join(unused[:8])}"
                         + (f" +{len(unused) - 8}" if len(unused) > 8 else "")
                         + " -- the GDD names those screens differently, or does not need them")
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
        errors = []
        stage_paths(self.repo, paths, errors)  # a reset that failed would take what the dev has staged along
        r = None if errors else self.repo.git("commit", "-m", report_commit_message(label), timeout=1800)
        if r is None or r.returncode != 0:
            self.say(f"  coverage report not committed: {C.short(errors[0] if errors else r.stdout + r.stderr, 300)}")
            unstage(self.repo)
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
        doubts = deferral_doubts(self.repo, task, load_tasks(self.repo), result, report, ledger)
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
            if doubts and on:  # the session says something is missing: a name found in the code does not settle that
                said = f"the session that built it wrote: \"{doubts}\" -- is that part of this req?"
                verdict, pcause = ("model" if verdict == "verified" else verdict), f"{pcause}; {said}" if pcause else said
            n[apply_p20(q, verdict, pev, pcause, self.repo, on)] += 1
        planned = {t.get("id") for t in load_tasks(self.repo) if t.get("status") != "done"}
        fus = list(dict.fromkeys(needs + followups_of(result, task["id"]) + [
            C.short(f"left out as not this task's work: {c['item']} (owner: {c['owner'] or '?'}; {c['why']})", 300)
            for c in scope_claims(result) if c["owner"][:5].rstrip(":, ") not in planned]))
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
        split = int(self.state.get("conform_split") or 0)
        batch = conform_batches(due, max(5, int(cc["batchReqs"]) >> split))[0]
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
        head = self.head_now()
        run = self.claude(prompt, cc["model"], cc["effort"], f"conform-{int(run_state['n']):03d}",
                          int(cc["inactivityMinutes"]) * 60, int(cc["hardTimeoutMinutes"]) * 60)
        if run is None or run.stopped:
            self.take_back_commits(run.log if run else None, head)
            return None
        self.add_cost("conformance", run)
        self.undo_readonly(run.log, pre, head)
        ledger = load_ledger(self.repo) or ledger
        data = C.read_json(out, None)
        errs = validate_conform(self.repo, data, tags, mode) if data is not None else \
            [f"{self.repo.rel(out)} was not written or is not valid JSON"]
        if errs:
            run_state["attempts"] = int(run_state.get("attempts") or 0) + 1
            run_state["errors"] = errs
            ledger["conform_run"] = dict(run_state, mode=mode, out=self.repo.rel(out))
            save_ledger(self.repo, ledger)
            if run_state["attempts"] >= int(cc["maxAttempts"]) and self.cfg["heal"]["enabled"]:
                if len(tags) > 5:
                    self.state.set(conform_split=split + 1)
                    what = "judging smaller batches"
                else:
                    for q in L.contract_reqs(ledger):
                        if q["tag"] in tags:
                            mark_partial(q, "no conformance session could judge it")
                    what = f"{len(tags)} req(s) go back to the planner"
                ledger["conform_run"] = {"n": run_state["n"]}
                save_ledger(self.repo, ledger)
                self.event("HEAL", f"conformance batch {run_state['n']} output rejected {run_state['attempts']} time(s) -- "
                                   + what, "TASK_RECOVERING")
                return None
            if run_state["attempts"] >= int(cc["maxAttempts"]):
                return self.stuck(f"conformance batch {run_state['n']} output rejected {run_state['attempts']} time(s): "
                                  f"{C.short('; '.join(errs), 400)} (log {self.repo.rel(run.log)})")
            self.event("CONFORM_RETRY", f"conformance batch {run_state['n']} output rejected ({len(errs)} problem(s)) -- "
                                        "running it again", errors=errs[:20])
            return None
        self.apply_conformance(ledger, batch, data, mode)
        self.state.set(conform_split=0)
        ledger["conform_run"] = {"n": run_state["n"]}
        save_ledger(self.repo, ledger)
        left = [q for q in L.contract_reqs(ledger) if q.get("conform") in ("due", "adopt")]
        if not left and ledger.get("final_run"):
            return self.close_final(ledger)
        return None

    def decision_notes(self, plan: dict | None) -> list:
        return [n for n in (plan or {}).get("notes") or [] if L.parse_decision(n)]

    def undo_readonly(self, log: Path, pre: dict, head: list) -> None:
        """A read-only session is over: what its own log says it changed goes back, saved on a ref first. Everything else
        that changed meanwhile (hours, sometimes) is the dev's: commits, edits, an agent-system update stay."""
        did = session_calls(log)
        self.take_back_commits(log, head)
        if head[0] and self.repo.head() != head[0]:
            self.say("  HEAD moved during the conformance session, not by it -- left as it is")
        stray = [p for p in task_scope(self.repo, pre)["paths"] if not p.startswith("logs/")]
        mine = [p for p in stray if p not in pre and session_wrote(did, p)]  # in pre: the dev's own unsaved work is in it
        if mine:
            ref = f"refs/campaign-simple/stray/{C.stamp()}"
            try:
                saved = save_paths(self.repo, mine, ref, "campaign-simple: changed by a read-only conformance session")
                left = revert_paths(self.repo, saved)
                self.say(f"  conformance session changed {len(mine)} file(s) -- put back (copy: {ref}): {', '.join(mine[:5])}"
                         + (f"; {len(left)} could not be put back" if left else ""))
            except Exception as exc:  # nothing is thrown away that could not be saved
                self.say(f"  conformance session changed {len(mine)} file(s), left as they are ({exc}): {', '.join(mine[:5])}")
        other = [p for p in stray if p not in mine]
        if other:
            self.say(f"  {len(other)} file(s) changed during the conformance session, not by it -- left as they are: "
                     f"{', '.join(other[:5])}")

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
                if q is not None and q.get("status") not in ("awaiting_owner",) + L.OWNER_FINAL:  # the owner's already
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

    def wait_owner(self, ledger: dict) -> int:
        """A gate only the owner opens: report it and end the run (no session is spent on asking again)."""
        gate = L.gate_waiting(ledger) or {}
        self.set_context(self.title(), "campaign")
        self.commit_report(ledger, "waiting for the owner")
        self.event("OWNER_GATE", f"{gate.get('ask')}\nGDD: \"{C.short(gate.get('quote'), 300)}\"\n"
                                 "Answer: `campaign-simple.py gate pass --note \"…\"` (go on) or `gate reject --note \"…\"` "
                                 "(what to change first), then /campaign-simple\n"
                                 f"Progress: {self.progress()} task(s) done · {len(open_reqs(ledger))} req(s) wait behind it · "
                                 f"{self.cost_line()}", "CAMPAIGN_OWNER_GATE")
        return EXIT_OWNER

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
        heals = int(self.state.get("plan_heals") or 0)
        p = dict(self.cfg["plan"], batchSize=max(2, int(self.cfg["plan"]["batchSize"]) >> heals))
        cfg = dict(self.cfg, plan=p)
        round_no = int((plan or {}).get("rounds") or 0) + 1
        self.set_context(f"Planning round {round_no}", "plan")
        out = self.repo.logs / "plan" / f"round-{round_no:02d}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        lim = plan_limits(self.cfg)
        if plan is not None:
            numbered = number_decisions(plan.get("notes") or [], L.reserved_decision_ids(ledger, self.cfg))
            if numbered != (plan.get("notes") or []):
                plan["notes"] = numbered
                save_plan(self.repo, plan)
        first = first_task_number(tasks, self.repo)
        budget = int(p["batchSize"]) * lim["weight"] * 0.8
        sl = L.plan_slice(ledger, budget, partial_limit=PARTIAL_LIMIT)
        slice_tags = [q["tag"] for q in sl["build"] + sl["data"]]
        C.write_json(slice_path(self.repo), {"round": round_no, "first": first, "tags": slice_tags, "at": C.iso()})
        tests_on = tests_active(self.repo, self.cfg)
        env = ui_env(self.repo, self.cfg)
        repair = self.state.get("plan_errors")
        if not repair and out.exists():
            # the controller died between a planner run and the merge: a valid output is used as it is
            data = C.read_json(out, None)
            if data is not None and not validate_batch(data, plan, tasks, int(p["batchSize"]), tests_on, ledger,
                                                       self.cfg, first, slice_tags, env):
                return self.accept_plan(data, round_no, "recovered output", None, ledger, slice_tags)
            out.rename(out.with_name(f"{out.stem}-stale-{C.stamp()}.json"))
        prompt = build_plan_prompt_ledger(self.repo, cfg, round_no, out, plan, tasks, ledger, sl, first, repair)
        head = self.head_now()
        run = self.claude(prompt, p["model"], p["effort"], f"plan-r{round_no:02d}", int(p["inactivityMinutes"]) * 60,
                          int(p["hardTimeoutMinutes"]) * 60)
        self.take_back_commits(run.log if run else None, head)
        if run is None or run.stopped:
            return None
        self.add_cost("plan", run)
        ledger = load_ledger(self.repo) or ledger
        data = C.read_json(out, None)
        errs = validate_batch(data, plan, tasks, int(p["batchSize"]), tests_on, ledger, self.cfg, first, slice_tags,
                              ui_env(self.repo, self.cfg)) \
            if data is not None else [f"{self.repo.rel(out)} was not written or is not valid JSON"]
        if errs:
            attempts = int(self.state.get("plan_attempts") or 0) + 1
            self.state.set(plan_attempts=attempts, plan_errors=errs)
            if attempts >= int(p["maxAttempts"]) and self.cfg["heal"]["enabled"]:
                return self.heal_plan(round_no, errs, slice_tags, heals)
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

    def heal_plan(self, round_no: int, errs: list, slice_tags: list, heals: int) -> int | None:
        """A round no session could plan: half the batch each time, then its reqs are set aside (the ones the errors
        name, else the slice) so the rest of the GDD goes on. Once: when the next slice cannot be planned either, the
        cause is not in the reqs -- those stay open and the run stops instead of emptying the ledger."""
        self.state.set(plan_attempts=0, plan_errors=None, plan_heals=heals + 1)
        if heals < 3:
            self.event("HEAL", f"planning round {round_no} failed validation -- planning a smaller batch: "
                               f"{C.short('; '.join(errs), 300)}", "TASK_RECOVERING")
            return None
        if int(self.state.get("plan_set_asides") or 0) >= 1:
            self.state.set(plan_heals=0)
            return self.stuck(f"planning round {round_no}: two slices in a row that no session could plan -- the cause is "
                              f"shared, not one req: {C.short('; '.join(errs), 400)} (read the last plan-*.jsonl; "
                              "`retry --set-aside` opens the reqs set aside before)")
        ledger = load_ledger(self.repo)
        named = [t for t in slice_tags if t in " ".join(errs)] or slice_tags
        for tg in named:
            q = by_tag(ledger).get(tg)
            if q is not None and q.get("status") in ("pending", "partial"):
                mark_partial(q, f"no valid plan: {C.short('; '.join(errs), 200)}")
                set_aside(q)
        save_ledger(self.repo, ledger)
        self.state.set(plan_heals=0, plan_set_asides=int(self.state.get("plan_set_asides") or 0) + 1)
        self.event("SET_ASIDE", f"{len(named)} req(s) no planning session could plan -- set aside for the owner",
                   "TASK_RECOVERING")
        return None

    def accept_plan(self, data: dict, round_no: int, how: str, run=None, ledger: dict | None = None,
                    slice_tags: list | None = None) -> None:
        added = merge_ledger_batch(self.repo, data, round_no, ledger, slice_tags or [])
        self.state.set(plan_attempts=0, plan_errors=None, plan_heals=0, plan_set_asides=0)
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
        busy = self.git_free(task)
        if busy is None:
            return None
        if busy:
            return self.stuck(f"{task_id}: {busy}, then /campaign-simple")
        if task.get("session_from"):  # the controller died, or was stopped, during its last session
            self.take_back_commits(None, task.pop("session_from"))  # its own commits only: the dev may have moved HEAD since
            save_tasks(self.repo, tasks)
        if "pre_dirty" not in task:  # P19: what was dirty before the task stays out of its commit
            left = task.pop("parked_left", None) or {}  # its own files a park could not put back (heal off: `retry`)
            task["pre_dirty"] = {p: h for p, h in dirty_snapshot(self.repo).items() if left.get(p) != h}
            save_tasks(self.repo, tasks)
        if task.get("aside"):  # the controller died, or was stopped, while its work was off the tree
            missing = self.bring_back(tasks, task)
            if missing is None:
                return None if self.stop_request() else self.stuck(
                    f"{task_id}: {git_operation(self.repo) or 'git status fails'}, then /campaign-simple")
            self.say(f"  {task_id}: its work is back in the tree after an interruption"
                     + (f"; still on the ref only: {', '.join(missing[:8])}" if missing else ""))
        if mockup_wanted(self.cfg, task):
            why = self.reuse_mockup(task_id)
            if why not in ("", "reused", "skipped") and not self.cfg["heal"]["enabled"]:
                return self.stuck(why)
            tasks = load_tasks(self.repo)
            task = next(t for t in tasks if t.get("id") == task_id)
            if why not in ("", "reused", "skipped"):  # an unapproved mockup is never used nor approved here
                task["mockup"] = {"status": "skipped", "last_error": C.short(why, 400)}
                save_tasks(self.repo, tasks)
                self.event("MOCKUP_SKIPPED", f"{why} -- until then it builds without the mockup", "TASK_RECOVERING")
        if mockup_wanted(self.cfg, task) and not mockup_settled(self.repo, task):
            if not self.draft_mockup(task_id):
                return None  # stop requested mid-draft: the next controller drafts again
            tasks = load_tasks(self.repo)
            task = next(t for t in tasks if t.get("id") == task_id)
            self.set_context(label, "task")
        attempt = int(task.get("attempts") or 0) + 1
        model, effort = exec_route(e, task.get("tier"), attempt)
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
        head_before = self.head_now()
        task["session_from"] = head_before  # on disk: a controller that is killed takes the commits back at the next start
        save_tasks(self.repo, tasks)
        self.say(f"  {task_id} attempt {attempt}/{e['maxAttempts']} · tier {task.get('tier')} · {model}/{effort}")
        run = None
        try:
            run = self.claude(prompt, model, effort, f"task-{task_id}-a{attempt}", int(e["inactivityMinutes"]) * 60,
                              int(e["hardTimeoutMinutes"]) * 60)
        finally:  # also when the login was lost
            self.take_back_commits(run.log if run else None, head_before)
        if run is None or run.stopped:
            return None  # the task stays running: the next controller resumes it on the same attempt
        tasks = load_tasks(self.repo)
        task = next(t for t in tasks if t.get("id") == task_id)
        self.add_cost("execute", run, task)
        save_tasks(self.repo, tasks)
        result = parse_exec_result(run)
        status = str(result.get("status") or "")

        if status == "editor_required" and Bridge.find(self.repo) is not None:
            # the Editor answers here, so no restart helps: the session's own `unity` server did not reach it
            n = int(self.state.get("editor_unreached") or 0) + 1
            self.state.set(editor_unreached=0 if n >= 3 else n)
            if n >= 3:
                return self.stuck(f"{task_id}: the Unity Editor of this project answers the controller, but {n} sessions in a "
                                  "row could not reach it -- the `unity` server of .mcp.json does not start or talks to "
                                  "another Editor (run `claude` in this folder and look at /mcp), then /campaign-simple")
            self.event("EDITOR_WAIT", f"{task_id}: the session found no Unity Editor, the controller does -- trying again in "
                                      f"{n} min ({n}/3)", "EDITOR_RECOVERY")
            self.sleep(60 * n)
            return None
        if status != "editor_required":
            task.pop("editor_lost", None)
            if self.state.get("editor_unreached") or self.state.get("editor_lost_by"):
                self.state.set(editor_unreached=0, editor_lost_by=None)
        lost = 0
        if status == "editor_required":
            n = int(self.state.get("editor_recoveries") or 0) + 1
            self.state.set(editor_recoveries=n)
            lost = task["editor_lost"] = int(task.get("editor_lost") or 0) + 1
            save_tasks(self.repo, tasks)
            if n > 3 and not (self.cfg["heal"]["enabled"] and self.wait_for_editor(n)):
                return self.stuck(f"{task_id}: no Unity Editor answered for this checkout after {n} recoveries -- open "
                                  "the project in Unity (with the Unity MCP plugin), then /campaign-simple")
            if n <= 3:
                self.editor_recovery(n)
            if lost < 5 or not self.cfg["heal"]["enabled"] or self.stop_request():
                return None  # not counted as an attempt
            # it came back every time and was gone again in the next session: this task, or the machine if a second one does it
            if self.state.get("editor_lost_by") not in (None, task_id):
                return self.stuck(f"{task_id}: the Unity Editor starts, but it was gone in every session of two tasks in a row "
                                  f"({self.state.get('editor_lost_by')}, {task_id}) -- not the tasks: look at the Editor (license, "
                                  "memory, Editor.log, a crash in committed code), then /campaign-simple")
            self.state.set(editor_lost_by=task_id)
        busy = git_operation(self.repo)
        did, said = (_GIT_CONFLICTING_RE, _GIT_UNMERGED_RE) if "conflicts nobody resolved" in busy else (_GIT_JOIN_RE, _GIT_CONFLICT_RE)
        if busy and any(did.search(x) for x in session_commands(session_calls(run.log))) \
                and any(said.search(x) for x in session_outputs(run.log)):
            self.repo.git("reset", "-q")  # the session's own merge / cherry-pick, left half done (none was open before it)
            busy = git_operation(self.repo)
            if busy:
                return self.stuck(f"{task_id}: the session left a rebase half done -- {busy}, then /campaign-simple")
        busy = self.git_free(task)
        if busy is None:
            return None
        if busy:
            return self.stuck(f"{task_id}: {busy}, then /campaign-simple")
        self.take_back_commits(run.log, head_before)  # git refuses it while a merge is open
        task.pop("session_from", None)
        save_tasks(self.repo, tasks)

        if status == "blocked" and str(result.get("reason") or "").lower().startswith("baseline") \
                and self.cfg["heal"]["enabled"]:
            # a healed task may repair older tests: that needs a baseline that really fails, without the task's own change
            own = task_scope(self.repo, task.get("pre_dirty") or {}, bool(task.get("allow_meta")))["paths"]
            seen, lost_files = ("unavailable", "", ""), []
            if tests_on and self.cfg["heal"]["verify"]:
                seen, lost_files = self.baseline_check(tasks, task, own, f"{result.get('reason')} {result.get('notes') or ''}")
            if self.stop_request():
                return None
            if lost_files is None:
                return self.stuck(f"{task_id}: {git_operation(self.repo) or 'git status fails'} -- its work waits on "
                                  f"refs/campaign-simple/parked/{task_id}, then /campaign-simple")
            said = C.short(result.get("reason"), 200)
            mine = f"{len(own)} file(s) of this task are changed ({', '.join(own[:4])})"
            if seen[0] == "ok" and not own:
                result["reason"] = (f"{said} -- but the controller compiled and ran those tests itself and they are green "
                                    f"({seen[2]}): nothing blocks this task, build it")
            elif seen[0] == "ok":
                result["reason"] = (f"{said} -- but {mine}, and without them those tests are green ({seen[2]}): the failure is "
                                    "this task's own. Find which change causes it and fix that")
            elif own and tests_on and seen[0] not in ("errors", "failed"):
                result["reason"] = (f"{said} -- but {mine} and the project could not be checked without them: the failure counts "
                                    "as this task's own. Find which change causes it and fix that")
            else:
                task["heals"] = max(1, int(task.get("heals") or 0))  # the next attempt owns the baseline fix (heal_lines)
            if lost_files:
                result["reason"] += (f". Not back in the tree after that check: {', '.join(lost_files[:8])} -- take them from "
                                     f"`git show refs/campaign-simple/parked/{task_id}:<path>`")
        elif status == "blocked" and str(result.get("reason") or "").lower().startswith("baseline"):
            return self.stuck(f"{task_id}: the project fails without this task's changes (baseline: compile errors or "
                              f"failing tests in code it did not touch) -- "
                              f"{C.short(result.get('notes') or result.get('reason'), 400)} -- fix the project, then "
                              "/campaign-simple" + (f" (a boot smoke that fails at baseline: fix the boot exception, or "
                                                    f"delete {scaffold_paths(self.repo)['smoke']} and `config set "
                                                    "tests.smoke=false`)" if tests_on else ""))

        problems, tests_summary, late = [], "", []  # problems: (gate event, text); late: observe-only mtime check
        mockup_checked, ui_checked = False, []
        if status != "done":
            if not result:
                problems.append(("SILENT_FAIL", f"the session ended without a CAMPAIGN_SIMPLE_RESULT line "
                                                f"({C.failure_kind(run) if run.failed else 'no result line'}: "
                                                f"{C.short(run.result_text or ' '.join(run.texts), 300)})"))
            else:
                problems.append(("TASK_BLOCKED", f"the agent reported {status or 'no status'}: "
                                                 f"{C.short(result.get('reason'), 400)}"))
            if lost:
                problems.append(("EDITOR_LOST", f"the Unity Editor was gone in {lost} sessions of this task in a row although it "
                                                "ran before each one -- the task's own code probably hangs or crashes it (an "
                                                "endless loop in Awake / OnValidate / an editor script, a reload that never "
                                                "ends): find that by reading the diff first, before anything runs in the Editor"))
        else:
            scope, entries, git_err = self.stage_scope(task)
            if git_err is None:
                return None  # stop requested while git was broken: the work stays in the tree, the task stays running
            if git_err and COMMIT_ENV_RE.search(git_err):
                return self.stuck(f"{task_id} is built, but git cannot stage it on this computer: {git_err} -- repair git "
                                  "(lock file, disk, git-lfs), then /campaign-simple")
            changed = [p for _, p in entries]
            if git_err:
                problems.append(("COMMIT_FAILED", f"git cannot stage the change: {git_err}"))
            elif not changed and not result.get("nochange"):
                problems.append(("NO_CHANGE", "nothing changed in the working tree (report nochange: true only when "
                                              "the task was already fully implemented)"))
            problems += [("CONFLICT_MARKS", f"{p}: unresolved conflict marks (<<<<<<< ======= >>>>>>>)")
                         for p in conflict_marks(self.repo, entries)]
            code_changed = any(f.lower().endswith(CODE_EXT) for f in changed)
            disk = code_disk_time(self.repo) if changed else None
            late = code_touched_after_compile(self.repo.root, run.log, changed, disk) if code_changed else []
            verified = None  # the controller's own check, only when the log lacks evidence or the disk contradicts it
            has_assets = any(f.startswith("Assets/") for f in changed)
            own = own_tests(self.repo, self.cfg, task, changed) if tests_on and has_assets else None
            known = set(self.state.get("suite_known") or [])  # failing tests the owner has already: not this task's
            suite_ev = suite_evidence(run.log, bool(self.cfg["tests"]["smoke"]), disk, own, known, least_tests(self.repo)) if tests_on and has_assets else {}
            stale = bool(late) or (code_changed and compile_evidence(run.log, disk)[0] == "missing")
            early = static_problems(self.repo, self.cfg, task, entries, False)  # rejected anyway: run no suite for it
            if polish_active(self.cfg) and not task.get("polish_asked") and attempt < int(e["maxAttempts"]):
                early = early or polish_problems(self.repo, task, changed, result)
            if self.cfg["heal"]["enabled"] and self.cfg["heal"]["verify"] and changed and not early and (
                    stale or suite_ev.get("status") == "missing"):
                need = ({} if not suite_ev else {m: c for m, c in (own or dict.fromkeys(TEST_MODES)).items() if c is None or c}
                        if stale else suite_ev["gaps"])
                if late:
                    self.say(f"  {len(late)} code file(s) changed on disk after the session's last compile check: "
                             + ", ".join(p for p, _ in late[:4]))
                verified = self.verify_in_editor(need)
                if self.stop_request():
                    return None  # the task stays running: the next controller resumes it
                verified = self.known_only(verified)
                self.event("VERIFIED", f"{task_id}: the controller's own check: {verified[0]} "
                                       f"{verified[2] or C.short(verified[1], 300)}")
                if verified[0] == "unavailable":
                    verified = None
                scope, entries, git_err = self.stage_scope(task)  # the refresh may have written .meta files
                if git_err is None:
                    return None
                if git_err and COMMIT_ENV_RE.search(git_err):
                    return self.stuck(f"{task_id} is built, but git cannot stage it on this computer: {git_err} -- repair "
                                      "git (lock file, disk, git-lfs), then /campaign-simple")
                changed = [p for _, p in entries]
            if verified is not None:
                tests_summary, late = " · ".join(x for x in ("" if stale else suite_ev.get("summary"), verified[2]) if x), []
                if verified[0] == "errors":
                    problems.append(("COMPILE_BLOCKED", f"compile gate: the project does not compile: {verified[1]}"))
                elif verified[0] == "failed":
                    problems.append(("TESTS_BLOCKED", f"test gate: {verified[1]} -- fix the code (not the test) and run "
                                                      "the tests again"))
            elif code_changed:
                ev, detail = compile_evidence(run.log, disk)
                if ev != "ok":
                    problems.append(("COMPILE_BLOCKED", f"compile gate: {detail} -- run the compile check "
                                                        "(Assets/Refresh, wait, unity_get_compilation_errors severity "
                                                        "error) after the last C# edit and fix every error"))
                elif late:  # the controller could not check by itself (heal.verify off, no Editor): warn, reject nothing
                    self.event("COMPILE_MTIME_WARN", f"{task_id}: {len(late)} code file(s) changed on disk after "
                               "the accepted compile check: " + ", ".join(f"{p} (+{s}s)" for p, s in late[:6]),
                               files=[p for p, _ in late[:20]])
            if tests_on and changed:
                if verified is None and any(f.startswith("Assets/") for f in changed):
                    ev, detail, tests_summary = suite_ev["status"], suite_ev["detail"], suite_ev["summary"]
                    if ev != "ok":
                        problems.append(("TESTS_BLOCKED", f"test gate: {detail}" + (
                            " -- fix the code (not the test) and run the tests again" if ev == "failed" else "")))
                moved = reported_test_updates(self.repo, task, result)
                if moved:
                    task["updates_tests"] = list(dict.fromkeys((task.get("updates_tests") or []) + sorted(moved)))
                    task["test_updates_why"] = dict(task.get("test_updates_why") or {}, **moved)
                    gone = [n for c, p in entries if c == "M" and (TASK_TEST_RE.match(p.rsplit("/", 1)[-1]) or [None, ""])[1]
                            in moved for n in test_changes(self.repo, p)[0]]
                    self.event("TESTS_UPDATED", f"{task_id} changed asserts of older tasks: "
                               + "; ".join(f"{k}: {v}" for k, v in moved.items())
                               + (f" -- tests it removed: {', '.join(gone[:8])}" if gone else ""), "TASK_RECOVERING")
                problems += [("TESTS_BLOCKED", f"test files: {x}") for x in test_file_problems(self.repo, task, entries)]
                problems += [("TESTS_BLOCKED", f"test files: {x}") for x in removed_test_problems(self.repo, task, entries)]
            req_report = None
            if ledger is not None and (task.get("covers") or task.get("covers_data")):
                req_report, rproblems = requirement_report(self.repo, task, result, ledger, changed)
                problems += rproblems
                if any(g == "DEFERRAL_UNDECLARED" for g, _ in rproblems):
                    task["deferral_asked"] = True  # asked once; what stays unclear goes to conformance
            mock = task.get("mockup") or {}
            if task.get("workflow") == "new-ui" and mock.get("status") in ("approved", "validated") and mock.get("spec"):
                mockup_checked = True
                if mock.get("specSha") and _sha256(self.repo.root / mock["spec"]) != mock["specSha"] and \
                        self.newer_mockup(task, mock, run.log):
                    problems.append(("MOCKUP_DRIFT", f"a newer version of the mockup {mock['spec']} was approved while this "
                                                     "session ran -- read it again and build the screen to it"))
                elif mock.get("specSha") and _sha256(self.repo.root / mock["spec"]) != mock["specSha"]:
                    restored = self.restore_mockup(task_id, mock)
                    problems.append(("MOCKUP_DRIFT", f"the approved mockup {mock['spec']} was edited or deleted"
                                     + (" (the controller put it back)" if restored else "")
                                     + " -- never touch the mockup files; build the prefab to match the spec"))
                if not mockup_evidence(run.log, mock["spec"]):
                    problems.append(("MOCKUP_UNUSED", f"the session never read the mockup spec {mock['spec']} -- Read it "
                                                      "whole and build the screen from it"))
                problems += [("UI_TEMPLATE", x) for x in template_problems(self.repo, mock["spec"], changed)]
            ui_checked = []
            if task.get("workflow") == "new-ui" and cheat_items(task) and cheats_active(self.repo, self.cfg):
                ui_checked.append(f"cheats ok ({len(cheat_items(task))})")
                problems += [("CHEAT_MISSING", x) for x in cheat_problems(self.repo, task, changed)]
            if task.get("workflow") == "new-ui" and polish_active(self.cfg):
                rough = polish_problems(self.repo, task, changed, result)
                # asked once, never at the last attempt: like Phase D itself, polish alone does not park a task
                if rough and not task.get("polish_asked") and attempt < int(e["maxAttempts"]):
                    task["polish_asked"] = True
                    problems += [("POLISH_MISSING", x) for x in rough]
                elif rough:
                    self.event("POLISH_WARN", f"{task_id}: " + "; ".join(C.short(x, 200) for x in rough[:4]))
                ui_checked.append("polish: see log" if rough else "polish ok")
            if changed:
                ok, findings = preflight(self.repo)
                if not ok:
                    problems.append(("PREFLIGHT_BLOCKED", "preflight found definite critical rule violations:\n"
                                     + findings))

        if not problems:
            sha, push, err = self.commit_when_git_can(task, scope["paths"] if status == "done" else [])
            if err is None:
                return None  # stop requested while git was broken: the work stays in the tree, the task stays running
            if err and COMMIT_ENV_RE.search(err):
                return self.stuck(f"{task_id} is built and passed every gate, but git cannot commit on this computer: {err} "
                                  "-- repair git (hooks, lock file, disk, identity), then /campaign-simple")
            if err:
                problems.append(("COMMIT_FAILED", f"git commit failed: {err}"))
            else:
                earlier = task.get("last_error")
                task.update(status="done", attempts=attempt, last_error=None, finished_at=C.iso(), commit=sha,
                            summary=C.short(result.get("summary") or "", 600),
                            files=[str(f) for f in (result.get("files") or [])][:12],
                            notes=C.short(result.get("notes") or "", 2000) or None, tests_result=tests_summary or None)
                save_tasks(self.repo, tasks)
                self.state.set(editor_recoveries=0, parks_in_a_row=0)
                if tests_on and any(f.startswith(("Assets/", "Packages/", "ProjectSettings/")) for f in changed):
                    # what this commit left unproven waits for the controller's suite
                    whole = has_assets and (own is None or (verified is None and suite_ev["full"]))
                    self.state.set(since_full=0 if whole else int(self.state.get("since_full") or 0) + 1,
                                   **({"suite_green": sha or self.repo.head()} if whole else {}))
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
                    mk = task.get("mockup") or {}
                    gate_bits.append(f"mockup ok ({mk.get('spec')})" + (" · reused" if mk.get("reused") else ""))
                gate_bits += ui_checked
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
        task["last_error"] = brief
        if attempt >= int(e["maxAttempts"]):
            save_tasks(self.repo, tasks)  # a stop during the wait: the next start does this attempt again, with this brief
            busy = self.git_free(task)  # a merge the dev opened since: its files are not the task's
            if busy is None:
                return None
            if busy:
                return self.stuck(f"{task_id}: {busy}, then /campaign-simple")
            task["attempts"] = attempt
            ref = self.park(task_id, brief, task.get("pre_dirty") or {}, task)
            if not ref and not task.get("parked_left"):
                ref = task.get("parked_ref") or ""  # this round changed nothing: the save of the round before still counts
            # a regression task is not healed: the next whole suite says what is still red and opens a new one (3 per test)
            regression = bool(task.get("regression")) and not task.get("parked_left")
            task.update(status=SUPERSEDED if regression else "parked", parked_ref=ref, parked_at=C.iso())
            task.pop("pre_dirty", None)
            save_tasks(self.repo, tasks)
            if not regression:
                self.state.set(parks_in_a_row=int(self.state.get("parks_in_a_row") or 0) + 1)
            self.event("PARKED", f"{task_id} parked after {attempt} attempt(s): {C.short(brief, 300)}"
                                 f"{' · work saved in ' + ref if ref else ''}")
            blocked = [t["id"] for t in tasks if task_id in (t.get("depends_on") or []) and t.get("status") == "pending"]
            self.notify("TASK_PARKED", f"{gates}:\n{brief}\nBudget spent after {attempt} attempt(s): task parked"
                        + (f" (work saved under {ref})" if ref else " (its work could not be saved and stays in the tree)"
                           if task.get("parked_left") else " (nothing to save)")
                        + (f"; waiting on it: {', '.join(blocked[:8])}" if blocked else "")
                        + ". Campaign-simple goes on with the tasks that do not depend on it.", run, label=label)
        else:
            task["attempts"] = attempt
            save_tasks(self.repo, tasks)  # stays running: the next turn retries it on the large model
            self.event("RETRY", f"{task_id} attempt {attempt} rejected: {C.short(brief, 300)}")
            self.notify("TASK_RECOVERING", f"{gates}:\n{brief}\nAttempt {attempt + 1}/{e['maxAttempts']} starts next "
                                           f"on {e['largeModel']}/{e['largeEffort']} with this brief. "
                                           f"Campaign-simple has NOT stopped.",
                        run, label=label)
        return None

    # -- MOCKUP (new-ui tasks) ----------------------------------------------
    def reuse_mockup(self, task_id: str) -> str:
        """The screen's mockup made before the campaign (mockup.source auto / existing), checked at every attempt.
        '' = none: draft as before · 'reused' = its approved mockup is the task's (no session; refreshed when the dev
        approved a newer version) · 'skipped' = source existing and no mockup: builds without one · any other text =
        the stuck reason (a mockup edited since its approval is approved first, never redrawn)."""
        src = mockup_source(self.cfg)
        if src == "draft":
            return ""
        tasks = load_tasks(self.repo)
        task = next(t for t in tasks if t.get("id") == task_id)
        m = dict(task.get("mockup") or {})
        if drafted_here(m):
            return ""  # this campaign drafted the screen itself (its own approval loop)
        base = mockup_base(task)
        e = inventory_entry(self.repo, base) if base else None
        if e is None:
            if m.get("reused"):
                task["mockup"] = {}
                save_tasks(self.repo, tasks)
                m = {}
            if src != "existing" or m.get("status") == "skipped":
                return "skipped" if m.get("status") == "skipped" else ""
            task["mockup"] = {"status": "skipped", "last_error": f"no mockup at {base or MOCKUPS_DIR + '/<Feature>/<Screen>'}"
                                                                 " and mockup.source=existing"}
            save_tasks(self.repo, tasks)
            self.event("MOCKUP_SKIPPED", f"{task_id}: no mockup at {base or '?'} (mockup.source=existing) -- it builds "
                                         "without one")
            return "skipped"
        if e["status"] != "approved":
            if any(t.get("id") != task_id and t.get("screen") == task.get("screen") and t.get("status") != "done"
                   and drafted_here(t.get("mockup") or {}) for t in tasks):
                return ""  # a draft an earlier, superseded task of this campaign left behind: drafted again
            return (f"{task_id}: the mockup {base} is not approved -- {e['why']}. Look at it (or ask an AI to fix it), "
                    f"approve it: `{approve_hint(self.repo, e)}`, then /campaign-simple")
        if m.get("reused") and m.get("status") == "approved" and m.get("specSha") == e["specSha"] and \
                mockup_ready(self.repo, task):
            return "reused"
        fresh = {k: e.get(k) or "" for k in MOCKUP_KEYS}
        fresh.update(status="approved", reused=True, approvedAt=e.get("approvedAt") or "", last_error=None, cost_usd=0,
                     attempts=0)
        self.keep_mockup(task_id, fresh)
        task["mockup"] = fresh
        save_tasks(self.repo, tasks)
        self.event("MOCKUP_REUSED", f"{task_id}: {'re-approved' if m.get('reused') else 'approved'} mockup reused, no draft "
                                    f"-- {e['spec']} · PNG {e['png']}")
        return "reused"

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
            if not m.get("drafted"):  # before the session: a draft it leaves half done is this campaign's to finish
                task["mockup"] = dict(m, drafted=True)
                save_tasks(self.repo, tasks)
            self.set_context(f"{task_id} mockup", "task")
            prompt = build_mockup_prompt(self.repo, task, tasks, load_plan(self.repo), n, load_ledger(self.repo),
                                         self.cfg)
            self.say(f"  {task_id} mockup draft {n}/{mc['maxAttempts']} · {mc['model']}")
            head = self.head_now()
            run = self.claude(prompt, mc["model"], mc["effort"], f"mockup-{task_id}-a{n}",
                              int(mc["inactivityMinutes"]) * 60, int(mc["hardTimeoutMinutes"]) * 60)
            self.take_back_commits(run.log if run else None, head)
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
                m.update({k: info.get(k) or "" for k in MOCKUP_KEYS},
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
        for k in MOCKUP_FILE_KEYS:
            if m.get(k) and (self.repo.root / m[k]).exists():
                shutil.copy2(self.repo.root / m[k], d / Path(m[k]).name)

    def newer_mockup(self, task: dict, m: dict, log) -> bool:
        """The dev approved a new version of a reused mockup while the build ran (reuse_mockup takes it at the next
        attempt). A session that touched the files or ran the approval itself does not count."""
        base = mockup_base(task)
        e = inventory_entry(self.repo, base) if m.get("reused") and base else None
        if e is None or e["status"] != "approved" or e["specSha"] == m.get("specSha"):
            return False
        did = session_calls(log)
        return not (any(re.search(r"ui-review\.py\b[^\n;|&]*\bapprove\b|--mode[= ]+approve\b", c) for c in session_commands(did))
                    or any(session_wrote(did, e[k]) for k in ("spec", "html", "approval")))

    def restore_mockup(self, task_id: str, m: dict) -> bool:
        """Put the approved files back; what they replace is kept in <copies>/replaced (it may be the dev's)."""
        d = self.mockup_copy_dir(task_id)
        ok = True
        for k in MOCKUP_FILE_KEYS:
            cur = self.repo.root / m[k] if m.get(k) else None
            if cur is not None and cur.exists() and _sha256(cur) != _sha256(d / cur.name):
                (d / "replaced").mkdir(parents=True, exist_ok=True)
                shutil.copy2(cur, d / "replaced" / f"{C.stamp()}-{cur.name}")
        for k in MOCKUP_FILE_KEYS:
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
    def run_claude_once(self, *a, **k):
        """Every session commits under a name of its own (before_own_commits)."""
        names = ("GIT_COMMITTER_NAME", "GIT_AUTHOR_NAME")
        old = {n: os.environ.get(n) for n in names}
        os.environ.update(dict.fromkeys(names, SESSION_COMMITTER))
        try:
            return super().run_claude_once(*a, **k)
        finally:
            for n, v in old.items():
                if v is None:
                    os.environ.pop(n, None)
                else:
                    os.environ[n] = v

    def head_now(self) -> list:
        """[HEAD, the branch it is on] -- what take_back_commits compares with after a session."""
        return [self.repo.head(), self.repo.git_out("symbolic-ref", "-q", "HEAD") or ""]

    def take_back_commits(self, log, start: list) -> None:
        """A session never commits (the gates come first): what it committed goes back to the working tree."""
        before, branch = start
        back = before_own_commits(self.repo, log, before, branch != (self.repo.git_out("symbolic-ref", "-q", "HEAD") or ""))
        if back and self.repo.git("reset", "--soft", back).returncode == 0:
            self.say(f"  the session moved HEAD itself -- back to {back[:8]}, its changes are in the working tree")

    def git_free(self, task: dict) -> str | None:
        """Wait for a merge / rebase somebody has open in this checkout: nothing is staged, saved or put back before it is
        finished. "" = none is open, None = a stop was requested, else what is still open after about 4 hours."""
        self.back_on_branch()
        for n in range(COMMIT_ENV_TRIES + 1):
            busy = git_operation(self.repo)
            if not busy and home_branch(self.repo, self.state) != getattr(self.repo, "home_branch", None):
                self.repo.home_branch = home_branch(self.repo, self.state)  # the dev switched to another branch: the run follows
                self.state.set(home_branch=self.repo.home_branch)
            if not busy or n == COMMIT_ENV_TRIES:
                return busy
            if not self.git_wait(task, busy, n, "has to wait"):
                return None

    def back_on_branch(self) -> None:
        """A session left HEAD on no branch, at the very commit of the run's branch: the same files, only the name is back."""
        home = getattr(self.repo, "home_branch", None)
        d = Path(self.repo.git_out("rev-parse", "--absolute-git-dir") or self.repo.common_dir)
        if home and "HEAD is on no branch" in git_operation(self.repo) and not (d / "BISECT_LOG").exists() \
                and self.repo.git_out("rev-parse", "--verify", "-q", f"refs/heads/{home}") == self.repo.head():
            self.repo.git("symbolic-ref", "HEAD", f"refs/heads/{home}")

    def git_wait(self, task: dict, err: str, n: int, what: str = "is built, but git cannot commit") -> bool:
        """Wait before try n + 1 of a git call this computer could not make; False = a stop was requested."""
        delay = min(900, 30 * 2 ** n)
        self.event("COMMIT_WAIT", f"{task['id']} {what}: {C.short(err, 300)} -- trying again in "
                                  f"{delay}s ({n + 1}/{COMMIT_ENV_TRIES}); this costs the task no attempt",
                   "TASK_RECOVERING" if n in (2, 10) else None)
        return self.sleep(delay)

    def stage_scope(self, task: dict) -> tuple:
        """(scope, staged entries, error) of what the task changed, for the gates. A git that cannot stage (a lock file,
        a full disk) is waited for like at the commit: it is not a task that changed nothing. error None = a stop was
        requested."""
        slow = 0
        for n in range(COMMIT_ENV_TRIES + 1):
            errors, entries = [], []
            try:
                scope = task_scope(self.repo, task.get("pre_dirty") or {}, bool(task.get("allow_meta")))
                entries = stage_paths(self.repo, scope["paths"], errors)
            except RuntimeError as exc:  # git status itself fails (a missing filter)
                scope, errors = {"paths": [], "watch": [], "meta": [], "untouched": []}, [str(exc)]
            env = next((x for x in errors if COMMIT_ENV_RE.search(x)), "")
            slow += "timed out after" in env
            if not env or n == COMMIT_ENV_TRIES or slow == 3:
                break
            if not self.git_wait(task, env, n):
                return scope, entries, None
        return scope, entries, env or "; ".join(errors[:3])

    def commit_when_git_can(self, task: dict, paths: list) -> tuple:
        """commit_task, tried again while git itself is broken (COMMIT_ENV_RE): finished work is not built again for a
        lock file, a full disk or a replaced hook. (sha, push outcome, error) -- error None = a stop was requested."""
        slow = 0
        for n in range(COMMIT_ENV_TRIES + 1):
            sha, push, err = self.commit_task(task, paths)
            slow += "timed out after" in err  # a hook that always hangs: 3 tries, not 20
            if not err or not COMMIT_ENV_RE.search(err) or n == COMMIT_ENV_TRIES or slow == 3:
                break
            if not self.git_wait(task, err, n):
                return "", "", None
        return sha, push, err

    def commit_task(self, task: dict, paths: list | None = None) -> tuple:
        """(sha or '' when nothing to commit, push outcome, error or ''). P19: only the task's own paths are
        staged (task_scope), never `git add -A`. A path git could not stage is an error, never left out silently."""
        if paths is None:
            paths = task_scope(self.repo, task.get("pre_dirty") or {}, bool(task.get("allow_meta")))["paths"]
        errors = []
        staged = stage_paths(self.repo, paths, errors)
        if errors:
            unstage(self.repo)
            return "", "", next((x for x in errors if COMMIT_ENV_RE.search(x)), errors[0])
        if not staged:
            try:
                now = dirty_snapshot(self.repo) if paths else {}
            except RuntimeError as exc:
                return "", "", str(exc)
            still = [p for p in paths if p in now and not (self.repo.root / p).is_dir()]  # a directory: a submodule
            if still:
                return "", "", f"git staged nothing although {len(still)} file(s) of the task changed: {', '.join(still[:4])}"
            return "", "nothing to push", ""
        message = commit_message(task)
        head = self.repo.head()
        r = self.repo.git("commit", "-m", message, timeout=1800)  # hooks and LFS filters included
        if r.returncode != 0:  # our own commit on top: made, only a later hook failed. Any other new HEAD is the dev's
            parent, _, subject = self.repo.git("log", "-1", "--format=%P|%s").stdout.strip().partition("|")
            if parent != (head or "") or not f"{subject} ".startswith(message[:message.index(task["id"])] + task["id"] + " "):
                return "", "", C.short(r.stdout + r.stderr, 600) or f"git commit: exit {r.returncode}"
        sha = self.repo.git_out("rev-parse", "--short", "HEAD") or ""
        return sha, self.push(), ""

    def push(self) -> str:
        if not self.cfg.get("push", True):
            return "not pushed (push=false)"
        if not self.repo.git_out("remote", "get-url", "origin"):
            return "not pushed (no remote)"
        push = self.repo.git("push", "origin", "HEAD", timeout=900)
        if push.returncode != 0:
            self.say(f"  git push failed (the next commit pushes it): {C.short(push.stderr, 300)}")
            return "PUSH FAILED (the next task pushes it)"
        return "pushed"

    def known_only(self, seen: tuple) -> tuple:
        """verify_in_editor()'s answer, "ok" when all that fails are tests the owner has already (suite_known)."""
        known = set(self.state.get("suite_known") or [])
        if seen[0] == "failed" and self.last_failed and not self.last_unnamed and set(self.last_failed) <= known:
            return "ok", "", f"{seen[2]} · {len(self.last_failed)} failing test(s) already with the owner"
        return seen

    def baseline_need(self, task: dict, own: list, claim: str) -> dict | None:
        """The tests a baseline claim is about: those the task runs itself and those the claim names (a class, or the id
        of the task that wrote them). None = both whole suites: the claim names no test, or tests.perTask is full."""
        ids, words = set(re.findall(r"\bT\d{3,4}(?=\b|_)", claim)), set(re.findall(r"\w+", claim))
        classes = {m: test_classes(self.repo, m) for m in TEST_MODES}
        simple = {re.split(r"[.+]", n)[-1] for c in classes.values() for n in c}
        named = {m: [n for n, c in classes[m].items() if re.split(r"[.+]", n)[-1] in words
                     or (TASK_TEST_RE.match(c["file"].rsplit("/", 1)[-1]) or [None, ""])[1] in ids] for m in TEST_MODES}
        # a test name nothing here answers to: which tests are meant is unknown
        lost = [x for x in re.findall(r"[A-Za-z_]\w*(?:[.+]\w+)*", claim)
                if re.search(r"\w[._]\w*Tests?\b|Tests?[._]\w|[a-z0-9]Tests\b", x) and not simple & set(re.split(r"[.+]", x))]
        if not any(named.values()) or lost:
            return None
        must = {m: [*((task.get("must_run") or {}).get(m) or []), *named[m]] for m in TEST_MODES
                if (task.get("must_run") or {}).get(m, "") is not None}
        need = own_tests(self.repo, self.cfg, dict(task, must_run=dict(task.get("must_run") or {}, **must)), own)
        return need and {m: c for m, c in need.items() if c is None or c}

    def baseline_check(self, tasks: list, task: dict, own: list, claim: str = "") -> tuple:
        """(verify_in_editor() of the project WITHOUT the task's own work, files that did not come back: bring_back). A session
        claims a broken baseline at the end of its build, so a red suite alone does not say who broke it: the work is saved
        on the parked ref, set aside for the check, and put back."""
        if not own:
            return self.known_only(self.verify_in_editor(self.baseline_need(task, own, claim), "a broken baseline is claimed")), []
        pre, ref = task.get("pre_dirty") or {}, f"refs/campaign-simple/parked/{task['id']}"
        task["aside"] = {"ref": ref, "was": self.repo.git_out("rev-parse", "--verify", "-q", ref) or ""}
        save_tasks(self.repo, tasks)  # first: a controller that dies during the check puts the work back at the next start
        probe, seen, missing = dict(task), ("unavailable", "", ""), []
        raw = {p: (self.repo.root / p).read_bytes() for p in own
               if _sha256(self.repo.root / p) and (self.repo.root / p).stat().st_size < 5_000_000}
        try:
            saved = self.park(task["id"], "set aside for the baseline check", pre, probe, record=False)
            if saved and not probe.get("parked_left") and not probe.get("parked_shared"):
                seen = self.known_only(self.verify_in_editor(self.baseline_need(task, own, claim), "a broken baseline is claimed"))
        finally:
            missing = self.bring_back(tasks, task)
            for p, data in raw.items():  # core.autocrlf: the same text with other line endings breaks a mockup's approval
                f = self.repo.root / p
                now = f.read_bytes() if f.is_file() else data
                if now != data and now.replace(b"\r\n", b"\n") == data.replace(b"\r\n", b"\n"):
                    f.write_bytes(data)
        return seen, missing

    def bring_back(self, tasks: list, task: dict) -> list | None:
        """The work set aside (task["aside"]) returns to the tree -> files that did not: they stay on the ref, and a file the
        dev has written meanwhile is theirs from now on. None = not finished, a stop or an open merge: the marker stays and
        the next start goes on."""
        a, pre = task.get("aside") or {}, task.get("pre_dirty") or {}
        ref = a.get("ref") or ""
        sha = self.repo.git_out("rev-parse", "--verify", "-q", ref) if ref else ""
        if not sha or sha == a.get("was"):  # nothing was saved, so nothing left the tree
            task.pop("aside", None)
            save_tasks(self.repo, tasks)
            return []
        if self.git_free(task) != "":
            return None
        shared = parked_shared(self.repo, ref) or []

        def back(p: str) -> bool:  # an earlier start, or an earlier try, put it back
            f, saved = self.repo.root / p, self.repo.git_out("rev-parse", "--verify", "-q", f"{ref}:{p}") or ""
            if not f.is_file():
                return not saved  # deleted by the task, and gone
            return (self.repo.git_out("hash-object", "--", p) or "?") == saved or (
                saved and _sha256(f) == hashlib.sha256(clean_merge(self.repo, ref, p) or b"\0").hexdigest())

        theirs, missing, todo = {}, [], None  # todo: what is left to try, None = all of it
        for n in range(7):  # a lock file or a program that holds a file: about 10 min
            failed = []
            try:
                theirs.update({p: h for p, h in dirty_snapshot(self.repo).items()
                               if p not in pre and (todo is None or (p in todo and h != DELETED))  # a checkout that failed deleted it
                               and not unity_folder_meta(self.repo, ref, p) and not back(p)})
                rest = restore_parked(self.repo, ref, {**pre, **theirs}, failed, todo)[1]
                missing += [p for p in rest if p not in shared and p not in failed and not back(p)]
                todo = set(failed)
            except RuntimeError:  # git status fails: nothing is put over a file nobody could look at
                failed = None
            if failed == [] or n == 6:
                break
            if not self.sleep(30 * (n + 1)):
                return None
        if todo is None:
            return None
        missing += sorted(todo)
        task.pop("aside", None)
        if not a.get("heal"):
            gone = [p for p in missing if p not in theirs and not (self.repo.root / p).exists() and self.repo.git_out(
                "rev-parse", "--verify", "-q", f"HEAD:{p}") and self.repo.git_out("rev-parse", "--verify", "-q", f"{sha}:{p}")]
            task["pre_dirty"] = {**pre, **{p: theirs[p] for p in missing if p in theirs}, **dict.fromkeys(gone, DELETED)}
        if missing:  # a heal round finds them, also when nothing is left to park
            older = dict(task.get("port_old") or {}, **{p: task["port_sha"] for p in task.get("port") or [] if task.get("port_sha")})
            task.update(parked_ref=ref, port=missing, port_sha=sha, port_old={p: x for p, x in older.items() if p not in missing})
        save_tasks(self.repo, tasks)
        return missing

    def park(self, task_id: str, reason: str, pre: dict | None = None, task: dict | None = None, record: bool = True) -> str:
        """Save the task's own paths on refs/campaign-simple/parked/<id>, then put them back (P19: files dirty before the
        task are left alone). Only what is really on the ref is reverted; what could not be saved or put back stays in
        the tree, and `task["parked_left"]` remembers it as the task's for the next heal round. record=False: only set
        aside (baseline_check), tasks.json does not say parked."""
        scope = task_scope(self.repo, pre or {})
        if not scope["paths"]:
            return ""
        ref = f"refs/campaign-simple/parked/{task_id}"
        look = lambda p: _sha256(self.repo.root / p)[:16] if (self.repo.root / p).is_file() else DELETED
        here = {p: look(p) for p in scope["paths"]}
        try:
            saved = save_paths(self.repo, scope["paths"], ref, f"campaign-simple parked {task_id}\n\n{PARK_NOTE}"
                               f"{json.dumps(scope['watch'], ensure_ascii=False)}\n\n{reason[:2000]}")
        except Exception as exc:  # never throw the work away when it could not be saved
            self.say(f"  could not save the parked work ({exc}) -- leaving the tree as it is")
            saved = []
        if saved and task is not None and record:  # on disk before anything is put back: a kill during the wait below loses nothing
            rows = load_tasks(self.repo)
            for t in rows:
                if t.get("id") == task_id:
                    t.update(status="parked", parked_ref=ref, last_error=reason, parked_at=C.iso(),
                             parked_left={p: h for p, h in here.items() if p not in scope["watch"]},
                             parked_shared={p: [(pre or {})[p], here[p]] for p in scope["watch"]})
            save_tasks(self.repo, rows)
        same = lambda paths: [p for p in paths if look(p) == here[p]]  # written since the save: the dev is at work on it
        left = revert_paths(self.repo, same(p for p in saved if p not in scope["watch"]))
        for n in range(6):  # a lock file or a program that holds a file: about 10 min
            if not left or not self.sleep(30 * (n + 1)) or git_operation(self.repo):
                break
            left = revert_paths(self.repo, same(left))
        try:
            now = dirty_snapshot(self.repo)
        except RuntimeError:  # the save is made: the task must learn its ref whatever git says now
            now = {p: _sha256(self.repo.root / p)[:16] for p in scope["paths"]
                   if (p in left or p not in saved or p in scope["watch"]) and (self.repo.root / p).is_file()}
        stay = {p: now[p] for p in scope["paths"] if p in now and p not in scope["watch"] and (p not in saved or now[p] == here[p])}
        if task is not None:
            task.pop("parked_left", None)
            task.pop("parked_shared", None)
            if stay:
                task["parked_left"] = stay
            shared = {p: [(pre or {})[p], now[p]] for p in scope["watch"] if p in now}
            if shared:
                task["parked_shared"] = shared
        if stay:
            self.say(f"  parked: {len(stay)} file(s) of the task could not be "
                     f"{'put back' if saved else 'saved'} and stay in the tree: {', '.join(list(stay)[:8])}")
        if scope["watch"]:
            self.say(f"  parked: left as they are (dirty before the task, also edited by it): {', '.join(scope['watch'][:8])}")
        return ref if saved else ""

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

    def drop_orphan_suite(self) -> None:
        """A test run that outlived its session (`stop --now`, a crash) holds the Editor for up to an hour and proves
        nothing: restart the Editor. Cancelling a PlayMode run in place leaves it half in play mode."""
        try:
            bridge = Bridge.find(self.repo)
            job = _find_job(bridge.call("testing/get-job", {})) if bridge else None
        except (OSError, ValueError):
            return
        if str((job or {}).get("status") or "").lower() != "running":
            return
        cmd = restart_unity_cmd(self.repo, False)
        if cmd is None:
            return
        self.say("  the Editor still runs the test suite of a stopped session -- restarting it")
        try:
            subprocess.run(cmd, cwd=str(self.repo.root), capture_output=True, timeout=300)
        except (OSError, subprocess.SubprocessError) as exc:
            self.say(f"  restart-unity: {exc}")
            return
        time.sleep(5)
        Bridge.find(self.repo, 600)

    def wait_for_editor(self, n: int) -> bool:
        """No session is spent while no Editor answers: it is restarted, then looked for during 30 min, 1, 2, 4 and 8 h
        (one restart each). True = it answers, or a stop was requested; False = it needs a person."""
        for k in range(5):
            if self.stop_request():
                return True
            self.editor_recovery(n + k)
            end = time.monotonic() + 1500 * 2 ** k * C.sleep_scale()
            while True:
                if Bridge.find(self.repo) is not None:
                    self.state.set(editor_recoveries=0)
                    return True
                if time.monotonic() >= end or not self.sleep(30):
                    break
        return bool(self.stop_request())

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
                                         f"(try {n}), then 5 min to boot", "EDITOR_RECOVERY")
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


def mockups_stuck_reason(repo: Repo, bad: list) -> str:
    return (f"{len(bad)} UI mockup(s) in {MOCKUPS_DIR} are not approved (edited after their approval, or never "
            "approved): " + "; ".join(f"{e['key']} -- {e['why']} -- `{approve_hint(repo, e)}`" for e in bad[:6])
            + (f" (+{len(bad) - 6} more: `campaign-simple.py doctor`)" if len(bad) > 6 else "")
            + ". Review each one (or ask an AI to fix it), approve it and commit it, then /campaign-simple. One "
              "that is not for this game: delete it (or `config set mockup.source=draft` to reuse none).")


def unused_mockups(repo: Repo, cfg: dict, tasks: list) -> list:
    """Approved mockups of TechSpec/Mockups no new-ui task names (the GDD screen got another name, or none)."""
    if mockup_source(cfg) == "draft":
        return []
    used = {t.get("screen") for t in tasks if t.get("workflow") == "new-ui"}
    return [k for k, e in sorted(mockup_inventory(repo).items()) if e["status"] == "approved" and k not in used]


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
        for f in ("backup.index", "backup.index.lock"):  # the lock of a killed call would block every later backup
            try:
                (repo.state_dir / f).unlink()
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
    elif C.terminal_launch(repo.root, args):
        return None, "a new Terminal window"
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
        src = mockup_source(cfg)
        if src != "draft":
            inv = mockup_inventory(repo)
            good = [e for e in inv.values() if e["status"] == "approved"]
            add("OK", f"mockup.source={src}: {len(good)} approved mockup(s) in {MOCKUPS_DIR} reused as they are"
                      + (" -- a screen without one builds without a mockup" if src == "existing" else
                         " -- the other screens are drafted"))
            bad = inventory_blockers(repo, cfg, load_tasks(repo), inv)
            for e in bad[:8]:
                add("WARN", f"mockup {e['key']} is not approved ({e['why']}) -- its screen builds without it until you "
                            f"approve it (`{approve_hint(repo, e)}`) and commit it")
            if len(bad) > 8:
                add("WARN", f"+{len(bad) - 8} more mockup(s) not approved in {MOCKUPS_DIR}")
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
    if C.get_path(cfg, "cheats.enabled"):
        add("OK" if cheats_active(repo, cfg) else "WARN",
            "cheats: new-ui tasks list the feature's dev cheats (Cheat_* + buttons under a CheatMenu, gate CHEAT_MISSING)"
            if cheats_active(repo, cfg) else "cheats.enabled but no GameCheat feature (CheatMenuController) -- the "
                                             "cheat step is off (skill feature-cheat says how to add it)")
    add("OK" if polish_active(cfg) else "WARN",
        "polish: new-ui builds run the designer pass or say why not, and open without a hitch (POLISH_MISSING, asked once)"
        if polish_active(cfg) else "polish.enabled=false -- new-ui builds are not checked for motion / a hitch-free open")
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
    dirty = [l for l in repo.dirty() if not is_meta(l[3:].strip().strip('"'))
             and not (l.startswith("??") and TEST_SCENE_RE.match(l[3:].strip().strip('"')))]
    # what a park could not put back is not the dev's to commit: the task takes it over again
    left = {p: h for t in tasks if t.get("status") == "parked" for p, h in (t.get("parked_left") or {}).items()}
    own = {p for p, h in left.items() if (_sha256(repo.root / p)[:16] if (repo.root / p).is_file() else DELETED) == h}
    if own and dirty:  # one by one: `git status` names a new folder as a whole and quotes a non-ASCII path
        dirty = [f"   {p}" for p in dirty_snapshot(repo) if p not in own and not is_meta(p)]
    # a watchdog relaunch goes on: what is dirty now is snapshotted per task and stays out of its commit (P19)
    if dirty and not in_flight and not getattr(ns, "relaunch", False):
        print(f"campaign-simple: the working tree has {len(dirty)} uncommitted path(s) -- commit or stash them first "
              "(a clean start keeps every task commit to that task's own files):", file=sys.stderr)
        for line in dirty[:15]:
            print(f"  {line}", file=sys.stderr)
        return EXIT_CONFIG
    if not tasks and not load_ledger(repo) and git_task_numbers(repo):
        print("campaign-simple: this clone has no campaign-simple state, but the history has CampaignSimple commits "
              "(up to T%03d) -- `campaign-simple.py backup restore` brings the state of another machine back; "
              "without it the ledger is adopted from the code (every req checked once)." % git_task_numbers(repo))
    home = home_branch(repo, C.State(repo))
    if home and not repo.git_out("symbolic-ref", "-q", "HEAD") and not getattr(ns, "relaunch", False) \
            and repo.git_out("rev-parse", "--verify", "-q", f"refs/heads/{home}") != repo.head():
        print(f"campaign-simple: HEAD is on no branch, the last run was on `{home}` -- `git switch {home}` first, or "
              "`git switch -c <name>` to go on from here", file=sys.stderr)
        return EXIT_CONFIG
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
            if heals(cfg):
                if getattr(ns, "relaunch", False):
                    continue  # after a crash the heal rounds count on
                t["heals"] = 0  # the controller restores its work and runs it again (heal_stuck)
            else:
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
    due = int(C.State(repo).get("since_full") or 0) > 0 and tests_active(repo, cfg)  # stopped before the last whole suite
    if kind == "DONE" and not ns.force and not due:
        print(f"campaign-simple: nothing to do -- {reason}.")
        return 0
    if kind == "OWNER":
        print(f"campaign-simple: waiting for the owner -- {reason}")
        print("  answer: `campaign-simple.py gate pass --note \"…\"` or `gate reject --note \"…\"`, then start again")
        return 0
    if retried:
        save_tasks(repo, tasks)
    if not getattr(ns, "relaunch", False):
        # started by hand: the cause was looked at, no wait before the first heal
        C.State(repo).set(parks_in_a_row=0, plan_set_asides=0, editor_lost_by=None, suite_tries=0, suite_row=0)
        if [t for t in tasks if t.pop("editor_lost", None)]:
            save_tasks(repo, tasks)
    try:
        (repo.state_dir / "stop.json").unlink()
    except OSError:
        pass
    if C.test_override_warning():
        print(f"campaign-simple: WARNING: {C.test_override_warning()}")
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
    if kind == "STUCK" and cfg["heal"]["enabled"]:
        kind = "HEAL"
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
                   "cheats": cheats_active(repo, cfg), "polish": polish_active(cfg),
                   "problems": problems},
        "mockups": None if mockup_source(cfg) == "draft" else {
            "approved": sum(1 for e in mockup_inventory(repo).values() if e["status"] == "approved"),
            "reused": sum(1 for t in tasks if (t.get("mockup") or {}).get("reused")),
            "blocking": [f"{e['key']}: {e['why']}" for e in inventory_blockers(repo, cfg, tasks, planned=True)]},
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
    conf_c = c.get("conformance") or {}
    lines.append(f"  models     : plan {c['plan']['model']}/{c['plan']['effort']} · execute "
                 f"{exec_routes_text(c['execute'])} · "
                 + (f"conformance {conf_c['model']}/{conf_c['effort']} · " if conf_c.get("enabled")
                    else "conformance OFF · ")
                 + (f"new-ui mockup {c['mockup']['model']}/{c['mockup']['effort']} · "
                    if (c.get("mockup") or {}).get("enabled") else "no mockup · ")
                 + f"{'lean' if c['leanContext'] else 'full'} context")
    ui = [x for x in ("cheats", "polish") if c.get(x)]
    d = s.get("mockups")
    if d or ui:
        lines.append("  new-ui     : " + " · ".join(
            ([f"mockups {d['approved']} approved, {d['reused']} reused (mockup.source={c['mockup'].get('source')})"]
             if d else []) + ui))
    for b in (d or {}).get("blocking") or []:
        lines.append(f"  mockup     : NOT approved {b}")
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
        if C.State(repo).get("status") in ("running", "error", "auth-failed"):  # it died: the watchdog must not bring it back
            C.State(repo).set(status="stopped", pid=None)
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


def heals(cfg: dict) -> bool:
    """A parked task is healed (its saved work restored) rather than queued again."""
    return bool(cfg["heal"]["enabled"]) and int(cfg["heal"].get("maxRounds", 1)) > 0


def cmd_retry(repo: Repo, ns) -> int:
    if C.Lease.alive(C.Lease(repo).read()):
        print("campaign-simple: the controller is running -- stop it first.", file=sys.stderr)
        return EXIT_ERROR
    tasks = load_tasks(repo)
    want = set(ns.ids or [])
    changed = []
    heal = heals(repo.load_config()[0])
    for t in tasks:
        if t.get("status") == "parked" and (ns.all or t.get("id") in want):
            # with the self-heal on it stays parked: the controller restores its saved work and runs it (heal_stuck)
            t.update(heals=0) if heal else t.update(status="pending", attempts=0)
            changed.append(t["id"])
    save_tasks(repo, tasks)
    ledger = load_ledger(repo) if getattr(ns, "set_aside", False) else None
    if ledger is not None:
        n = 0
        for q in ledger["reqs"].values():
            if q.pop("set_aside", None):
                q.update(status="pending", partial_count=0)
                q.pop("owner_input", None)
                if str(q.get("cause") or "").startswith("no valid plan:"):
                    q.pop("cause")
                n += 1
        ledger["final_clean"] = ""
        save_ledger(repo, ledger)
        C.State(repo).set(final_strict=False)
        print(f"campaign-simple: {n} set-aside req(s) open again")
    print(f"campaign-simple: back in the queue: {', '.join(changed) or 'nothing (no matching parked task)'}")
    return 0


def watchdog_due(state: dict, alive: bool, mark: dict, done: int, now: float) -> tuple:
    """(relaunch?, new mark). Only a controller that died is relaunched: never one the user stopped, one that finished,
    or one that stopped because a person has to act (stuck, waiting-owner: every relaunch would spend a session on
    the same answer). Without a finished task in between the wait doubles (10 min .. 6 h)."""
    if alive or state.get("status") not in ("running", "error", "auth-failed"):
        return False, mark
    if mark.get("done") != done:
        mark = {"done": done, "n": 0, "at": 0}
    if now - float(mark.get("at") or 0) < min(600 * 2 ** int(mark.get("n") or 0), 21600) - 60 and mark.get("n"):
        return False, mark
    return True, {"done": done, "n": int(mark.get("n") or 0) + 1, "at": now}


def cmd_watchdog(repo: Repo, ns) -> int:
    import plistlib
    label = "com.ezg.campaign-simple." + re.sub(r"[^A-Za-z0-9-]+", "-", repo.root.name) + "-" + \
        hashlib.sha256(str(repo.root).encode("utf-8")).hexdigest()[:6]  # two clones may share the folder name
    plist = Path.home() / "Library" / "LaunchAgents" / f"{label}.plist"
    if ns.action == "check":
        if (repo.state_dir / "stop.json").exists():  # asked to stop, then the process died: still a stop
            return 0
        path = repo.state_dir / "watchdog.json"
        mark = C.read_json(path, {}) or {}
        due, new = watchdog_due(C.State(repo).data, C.Lease.alive(C.Lease(repo).read()), mark,
                                counts(load_tasks(repo))["done"], time.time())
        if new != mark:
            C.write_json(path, new)
        if not due:
            return 0
        print(f"{C.iso()} the controller is gone -- starting it again ({new['n']})")
        os.environ["CAMPAIGN_NO_TERMINAL"] = "1"
        return cmd_start(repo, argparse.Namespace(force=False, relaunch=True))
    if sys.platform != "darwin":
        print("campaign-simple: the watchdog needs macOS launchd; elsewhere schedule `watchdog check` every 10 min.")
        return EXIT_CONFIG
    target = f"gui/{os.getuid()}"
    if ns.action == "status":
        r = subprocess.run(["launchctl", "print", f"{target}/{label}"], capture_output=True)
        print(f"campaign-simple: watchdog {'on' if r.returncode == 0 else 'off'} ({plist})")
        return 0
    subprocess.run(["launchctl", "bootout", f"{target}/{label}"], capture_output=True)
    if ns.action == "remove":
        if plist.exists():
            plist.unlink()
        print("campaign-simple: watchdog removed")
        return 0
    repo.logs.mkdir(parents=True, exist_ok=True)
    plist.parent.mkdir(parents=True, exist_ok=True)
    log = str(repo.logs / "watchdog.log")
    plist.write_bytes(plistlib.dumps({
        "Label": label, "StartInterval": 600, "RunAtLoad": True, "AbandonProcessGroup": True,
        "WorkingDirectory": str(repo.root), "StandardOutPath": log, "StandardErrorPath": log,
        "EnvironmentVariables": {"PATH": os.environ.get("PATH", ""), "LANG": "en_US.UTF-8"},
        "ProgramArguments": [*C.python_cmd(), str(SCRIPT_PATH), "--repo", str(repo.root), "watchdog", "check"]}))
    r = subprocess.run(["launchctl", "bootstrap", target, str(plist)], capture_output=True, text=True)
    print(f"campaign-simple: watchdog {'on, every 10 min' if r.returncode == 0 else 'FAILED: ' + r.stderr.strip()} ({plist})")
    return 0 if r.returncode == 0 else EXIT_ERROR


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
                          first, sl.get("tags") or [], ui_env(repo, cfg)) \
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


def cmd_check(repo: Repo, ns) -> int:
    """For the executor, right before the test runs: the source gates of the running task + what to run."""
    cfg, code = config_or_exit(repo)
    if code is not None:
        return code
    task = next((t for t in load_tasks(repo) if t.get("status") == "running"), None)
    if task is None:
        print("campaign-simple: no task is running.", file=sys.stderr)
        return EXIT_ERROR
    git_errors = []
    try:
        scope = task_scope(repo, task.get("pre_dirty") or {}, bool(task.get("allow_meta")))
    except RuntimeError as exc:
        print(f"campaign-simple: {exc} -- run this check again.", file=sys.stderr)
        return EXIT_ERROR
    entries = stage_paths(repo, scope["paths"], git_errors)
    changed, tests_on = [p for _, p in entries], tests_active(repo, cfg)
    older = sorted({m.group(1) for c, p in entries if c == "M" and p.startswith(repo.tests_rel() + "/")
                    for m in [TASK_TEST_RE.match(p.rsplit("/", 1)[-1])] if m and m.group(1) != task.get("id")}
                   - set(task.get("updates_tests") or []))
    probe = dict(task, updates_tests=(task.get("updates_tests") or []) + older)
    rows = static_problems(repo, cfg, probe, entries, tests_on)
    ok, findings = preflight(repo) if changed else (True, "")
    if not ok:
        rows.append(("PREFLIGHT_BLOCKED", findings))
    for gate, text in rows:
        print(f"FIX  {gate}: {text}")
    for err in git_errors[:3]:
        print(f"NOTE git cannot stage part of the change (no work for you, the controller tries again): {C.short(err, 300)}")
    for text in polish_problems(repo, task, changed, {}) if polish_active(cfg) and not rows else []:
        print(f"NOTE polish: {text}")
    if older:
        print(f"NOTE you changed tests of {', '.join(older)}: only allowed with a reason in `updated_tests` of the result line")
    print(f"{'NOT READY: fix the lines above, compile, run this check again.' if rows else 'OK: the source gates pass.'} "
          f"({len(changed)} file(s) of {task.get('id')} staged)")
    if tests_on and not rows:
        own = own_tests(repo, cfg, task, changed)
        for mode in TEST_MODES:
            names = own and own[mode]
            if names or names is None:
                print("RUN  unity_testing_run_tests " + json.dumps(dict({"mode": mode}, **({"testNames": names} if names else {}))))
        if own is not None:
            print("     (only these; the controller runs the whole suite every "
                  f"{cfg['tests']['fullEvery']} tasks and at the end of the round)")
        known = [x for x in C.State(repo).get("suite_known") or []
                 if own is None or any(c is None or x.startswith((c + ".", c + "("))
                                       for m in TEST_MODES for c in ([None] if own[m] is None else own[m]))]
        if known:
            print(f"NOTE these fail already and are listed for the owner -- not this task's work: {', '.join(known[:12])}"
                  + (f" +{len(known) - 12} more" if len(known) > 12 else ""))
        most, mine = int(cfg["tests"]["playPerTask"]), sum(
            c["tests"] for c in test_classes(repo, "PlayMode").values()
            if any(f.rsplit("/", 1)[-1].startswith(f"{task.get('id')}_") for f in c["files"]))
        if mine > most:
            print(f"NOTE {mine} PlayMode tests in this task, {most} are enough: keep the main flows (one boot can show "
                  "several things), move numbers, rules and texts to EditMode")
    return 1 if rows else 0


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


def cmd_gate(repo: Repo, ns) -> int:
    """Show the gate the campaign waits at, or record the owner's answer (never answered by an agent on its own)."""
    ledger = load_ledger(repo)
    gate = L.gate_waiting(ledger)
    if ns.action == "show":
        print(f"campaign-simple: waiting for the owner -- {gate['ask']}\n  GDD ({', '.join(gate['reqs'])}): "
              f"\"{gate['quote']}\"" if gate else "campaign-simple: no gate is waiting for the owner.")
        for a in (ledger or {}).get("gate_answers") or []:
            print(f"  {a['at']} {a['answer']}: {C.short(a['quote'], 120)}" + (f" -- {a['note']}" if a.get("note") else ""))
        return 0
    if C.Lease.alive(C.Lease(repo).read()):
        print("campaign-simple: the controller is running -- stop it first.", file=sys.stderr)
        return EXIT_ERROR
    if gate is None:
        print("campaign-simple: no gate is waiting for the owner.", file=sys.stderr)
        return EXIT_ERROR
    if ns.action == "reject" and len(L.norm_text(ns.note)) < 8:
        print("campaign-simple: `gate reject` needs --note: what has to change first.", file=sys.stderr)
        return EXIT_CONFIG
    L.answer_gate(ledger, ns.action == "pass", ns.note or "", C.iso())
    save_ledger(repo, ledger)
    print(f"campaign-simple: gate {'passed' if ns.action == 'pass' else 'rejected'} -- /campaign-simple goes on from here.")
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
    p_retry.add_argument("--set-aside", action="store_true", help="open the reqs the self-heal set aside again")
    p_watch = sub.add_parser("watchdog", help="relaunch a controller that died (macOS launchd, every 10 min)")
    p_watch.add_argument("action", nargs="?", default="status", choices=("install", "remove", "status", "check"))
    p_cfg = sub.add_parser("config", help="show / change .claude/project/campaign-simple.json")
    p_cfg.add_argument("action", nargs="?", default="show")
    p_cfg.add_argument("items", nargs="*")
    p_val = sub.add_parser("validate-plan", help="check a planner output file (JSON verdict)")
    p_val.add_argument("file")
    sub.add_parser("check", help="executor: source gates of the running task + the test runs it has to do")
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
    p_gate = sub.add_parser("gate", help="the gate of the GDD that waits for the owner: show / pass / reject")
    p_gate.add_argument("action", nargs="?", default="show", choices=("show", "pass", "reject"))
    p_gate.add_argument("--note", default="", help="the owner's words (reject: what has to change first)")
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
    handlers = {"start": cmd_start, "run": cmd_run, "status": cmd_status, "stop": cmd_stop, "retry": cmd_retry, "watchdog": cmd_watchdog,
                "config": cmd_config, "validate-plan": cmd_validate_plan, "check": cmd_check, "doctor": cmd_doctor,
                "validate-conform": cmd_validate_conform, "extract": cmd_extract, "adopt": cmd_adopt, "gdd": cmd_gdd,
                "followups": cmd_followups, "gate": cmd_gate, "backup": cmd_backup}
    return handlers[command](repo, ns)


if __name__ == "__main__":
    sys.exit(main())
