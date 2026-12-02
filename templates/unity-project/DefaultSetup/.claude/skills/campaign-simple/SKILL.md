---
name: campaign-simple
description: Lean /campaign - build the whole game from the GDD on autopilot at minimum token cost. A planner turns the GDD into a chain of self-contained task prompts with test specs (no TechSpec, no /planning-system), then one fresh session per task builds it and writes its tests; the gates are objective only - Unity compile check, the whole EditMode + PlayMode test suite (regression of every earlier task + a boot smoke) and the deterministic preflight, checked by the controller from the session log, then committed. Discord report as full as /campaign. Resumable, no questions. Also `/campaign-simple status | stop [--now] | retry | config key=value | doctor`. Use when the user says "/campaign-simple", "campaign simple", "lean campaign", "cheap campaign", "chạy campaign simple", "campaign tiết kiệm" (or the same request in any language).
---

# /campaign-simple — the whole GDD, lean

One controller process (`.claude/scripts/campaign-simple.py run`) repeats until the GDD is built. It
reads its position from disk every turn, so any stop is resumable:

```
        ┌───────────────────────────────────────────────────────────────────────┐
        ▼                                                                       │
  PLAN     claude -p (opus · xhigh) → next ≤20 task prompts (+ test specs)    │
           + GDD section map + shared notes; gate = validate-plan (no model)    │
        │                                                                       │
  EXECUTE  per task, in order: fresh claude -p (opus · high, every tier)        │
           implement + tests → Unity compile → WHOLE test suite → preflight     │
           controller checks the log + test files + preflight → commit (+push) │
           rejected → 1 retry on opus with the error brief → else park ─────────┘
        │
  DONE     no GDD section pending, every task committed
```

What it drops vs `/campaign`: TechSpec / design stages, `/planning-system`, task-planner and
mockup-drafter subagents, planning-audit, code / perf / security / QA reviewers. What it keeps: only
objective gates — no model judges its own work: the Unity compile gate, the **test gate** (below) and
`backlog-preflight.py`; resume after any stop, usage-limit waits, the full Discord report (below). Every session runs in lean context:
only the `unity` + `codegraph` servers of `.mcp.json` (copied into `<state>/mcp-lean.json`; gitlab and the
company http servers stay off), no claude.ai connectors, no skill listing, no subagents.
Prompts: [prompts/plan.md](prompts/plan.md), [prompts/execute.md](prompts/execute.md) — their fixed part
comes first so the prompt cache serves it across tasks.

## Test gate (`tests.enabled`, default on)

- **Specs, not trust.** The planner turns every criterion that names a value into a spec
  `{"call": "WaveBudget(10, 1.5f)", "expect": "63"}` (`validate-plan` checks the literal is in the
  criteria). The executor writes them as `<sourceRoot>/Tests/<Mode>/T012_<Name>Tests.cs`; the controller
  checks the file holds every expected literal and the name it calls.
- **Whole suite, every task.** After the compile check the executor runs EditMode and PlayMode in the live
  Editor (Unity MCP `unity_testing_run_tests` / `unity_testing_get_job`, no filter). The controller reads
  the runs from the session log: finished, unfiltered, after the last C# edit and its compile check,
  0 failures. Every earlier task's tests run again, so a regression is caught by the task that causes it.
  A `run_tests` answer that is already `succeeded` / `failed` (the MCP server polls once inside it) counts
  as finished.
- **What counts as a C# edit.** Edit / Write tools, `unity_script_create|update`, a Bash or PowerShell
  command that writes a code file (redirect / `tee` into it or into a `$variable`, `sed -i`, `mv` / `cp` /
  `rm`, `git checkout|restore|apply|stash|reset`, Python `open(..., 'w')`, PowerShell `Set-Content` /
  `Out-File` / `*-Item`, .NET `File.Write*`), and `unity_execute_code` that writes one. A command that only
  names a code file (`grep … *.cs 2>/dev/null`, `find -newer X.cs`) does not. Observe-only cross-check:
  a code file of the change whose mtime is later than the accepted compile check → event
  `COMPILE_MTIME_WARN` + a "Watch" line in the task notice; it rejects nothing.
- **Locked tests.** A task may not edit or delete another task's `T0xx_*` tests (unless the planner set
  `updates_tests`), the scaffold asmdefs or the boot smoke — it fixes its code instead.
- **Scaffold.** When missing, the controller writes `<sourceRoot>/Tests/EditMode|PlayMode/` asmdefs
  (referencing every runtime asmdef of the source root — in the EZG template `Ezg.Features` and
  `UnityScreenNavigator.Runtime`) and the PlayMode **boot smoke**
  `CampaignBootSmokeTests.cs` (from `tests/CampaignBootSmokeTests.cs.txt`): build scene 0 boots for
  `tests.smokeSeconds` without an exception from project code. It lands in the next task's commit.
- **Baseline.** Tests that fail without the task's change → `stuck`: fix the project (a boot smoke that
  fails at baseline: fix the boot exception, or delete the smoke and `config set tests.smoke=false`).
  No `com.unity.test-framework` in `Packages/manifest.json` → the gate is off (`doctor` warns).
- **First run on a project.** Build scene 0 is `SplashScene` (internet check, bundle download, online time):
  run the boot smoke once by hand in the Editor's Test Runner (PlayMode) before the first campaign — a
  boot that throws without network makes the first task stuck at baseline.

## Discord report (same as `/campaign` + the backlog loop)

Event names are the ones `/campaign` and the loop send (`notify.sh` / `notify.ps1` pick colour and layout
from them); titles and sentences say what campaign-simple does (`notify.sh --title / --description`,
`notify.ps1 -TitleOverride / -DescriptionOverride`). Sent to the DMs / channels of `DISCORD_*` in `.env`
(`.claude/docs/discord-notification.md`); nothing configured → nothing sent, the run goes on.

| Notice | When | Carries |
|---|---|---|
| `CAMPAIGN_STARTED` / `STOPPED` / `STUCK` / `DONE` | controller start, stop or error, stuck, all built | models, gates, progress, parked tasks + why, cost |
| `CAMPAIGN_PHASE_PLANNED` / `CAMPAIGN_PHASE_DONE` | a planning round merged / all its tasks finished | task list with tiers + test specs, sections, round cost, commits |
| `TASK_COMPLETED` | a task committed | commit + branch + push, next task, gate results (test counts), summary, task cost |
| `TASK_RECOVERING` / `TASK_PARKED` | a gate rejected an attempt / the budget is spent | gate names + error brief, next attempt or parked ref + tasks waiting on it |
| `LIMIT_WAIT` / `CAMPAIGN_WAITING`, `API_RETRY`, `CLI_ERROR` | usage limit (task / planning), API retry, failed session | the runtime's reason |
| `EDITOR_RECOVERY` | Editor wait / (re)start through the `restart-unity` skill's script | the reason |

Every session notice also carries the loop's report: tokens (in / out / cache / turns), per-model cost,
per-tool time + tokens, duration, the session log, position (`Task 5/40`) and the running total.

## Zero-prompt rule

A bare `/campaign-simple` starts (or resumes) immediately — ask NOTHING. Arguments that parse are
applied without echoing them back. Ask only when an argument is invalid (unknown key, bad value).

## STEP 0 — Map the request to one command

Python: `py -3` on Windows, `python3` elsewhere. Run from the repo root.

| User says | Command |
|---|---|
| `/campaign-simple`, "run / continue / resume it" | `campaign-simple.py start` |
| "status", "how far", "how much did it cost" | `campaign-simple.py status` |
| "stop" (after the session in flight) / "stop now" | `campaign-simple.py stop` / `stop --now` |
| "retry T012", "retry the parked tasks" | `campaign-simple.py retry T012` / `retry --all` |
| "use opus for every task", "plan from Docs/GDD.md", ... | `campaign-simple.py config set <key>=<value> ...` (then `start` if asked) |
| "show the config" / "check the setup" | `campaign-simple.py config show` / `campaign-simple.py doctor` |

Config keys (`.claude/project/campaign-simple.json` — project-owned, all optional):

| Key | Default | Meaning |
|---|---|---|
| `gdd` | `GDD` | design input: a folder (its `README.md` = read order) or one file |
| `plan.model` / `plan.effort` | `opus` / `xhigh` | planning sessions |
| `plan.batchSize` | `20` | tasks per planning round |
| `plan.maxAttempts` | `3` | rejected planner outputs in a row before stuck |
| `execute.smallModel` / `execute.largeModel` | `opus` / `opus` | XS/S first attempt / M/L and every retry (EZG: opus is the floor; `smallModel=sonnet` only to trade accuracy for cost) |
| `execute.effort` | `high` | every task session |
| `execute.maxAttempts` | `2` | sessions per task before it is parked |
| `tests.enabled` / `tests.smoke` / `tests.smokeSeconds` | `true` / `true` / `8` | the test gate · the PlayMode boot smoke · its boot time |
| `plan.*` / `execute.*` `inactivityMinutes`, `hardTimeoutMinutes` | `60`/`240`, `45`/`240` | watchdog of one session |
| `leanContext` | `true` | `false` = full MCP / skill context in every session (costs more) |
| `push` / `notify` | `true` / `true` | push each task commit · Discord notices (`DISCORD_*` in `.env`) |
| `maxUsageWaitMinutes` | `720` | longest single wait for a usage-limit reset |

## STEP 1 — Start (or resume)

```bash
python3 .claude/scripts/campaign-simple.py start      # Windows: py -3 .claude/scripts/campaign-simple.py start
```

`start` checks the setup, puts parked tasks back in the queue (a new run is a fresh budget), refuses a
dirty working tree (every task is committed with `git add -A`) and launches the controller **outside
this session** (own console on Windows, a Terminal window on macOS, background + log on Linux).
**Never run `campaign-simple.py run` from this session** — the Bash tool kills it at its timeout.

## STEP 2 — Read the exit code

| Exit | Meaning | Do |
|---|---|---|
| 0 | started, already running, or nothing left to do | STEP 3 |
| 2 | setup problem (no GDD, no commit yet, dirty tree, `.mcp.json` without unity, `/campaign` running) | report the printed reason; fix what the user asks |
| 1 | the controller did not come up | read the newest `logs/campaign-simple/` file and report |

## STEP 3 — Report (one short message)

Where the controller runs and its log, the next step, the models, how to stop it (close its window,
Ctrl+C, `/campaign-simple stop`), and: do not edit files in this checkout while it runs. For
`status`, relay the status block as it is (it includes the cost so far).

## What stops it

| Stop | Next run |
|---|---|
| every section planned, every task done → `done` | `start` says nothing to do |
| parked task(s) block everything left → `stuck` | `/campaign-simple` retries them (fresh budget); `status` shows why each was parked, its work is in `refs/campaign-simple/parked/<id>` |
| the project does not compile, or its tests fail, without the task's change (baseline) → `stuck` | fix the project, then `/campaign-simple` |
| no Unity Editor after 3 recoveries → `stuck` | open the project in Unity (Unity MCP plugin), then `/campaign-simple` |
| planner output rejected `plan.maxAttempts` times → `stuck` | read `logs/campaign-simple/plan-*.jsonl` |
| not logged in → `auth-failed` | `claude` → `/login`, then `/campaign-simple` |
| `stop`, closed window, power cut | `/campaign-simple` resumes; the task in flight continues from the working tree |

Waited out, never a stop: usage limits, org-quota 403s, API blips, a busy / restarting Unity Editor
(`.claude/skills/restart-unity/scripts/restart-unity.*` — `--open-only` when no Editor runs, kill + reopen
when it runs but does not answer — before giving up).

## Notes

- State: `<git-common-dir>/campaign-simple/` (`tasks.json`, `plan.json`, `state.json` — per developer,
  never committed). Logs: `logs/campaign-simple/` (controller transcript, one stream log per session,
  planner outputs in `plan/`).
- One task = one commit `+ Feat: T012 <title>` (`+ UI:` for a `new-ui` task, `+ Mon:` for `new-package`) on the
  current branch, its tests included — the EZG `<prefix> Tag: <subject>` format. Not on an AutoBuild branch.
- Test code lives in `<sourceRoot>/Tests/EditMode|PlayMode/` (assemblies `CampaignTests.*`), outside the
  `Features/` buckets (rule `project-structure`).
- Localization keys: a lean session has no `ezg` MCP, so `/add-localize` is off — the task writes
  `need localize: <key> = <English> / <Vietnamese>` into its result `notes` (likewise `need art:` /
  `need model:`); `status` lists them under `follow-ups` — add them afterwards (`/add-localize` …).
- Cost: `status` sums `total_cost_usd` and tokens per bucket (plan / execute) — compare with
  `/campaign` on the same GDD before switching for good.
- Not with `/campaign` or the backlog loop on the same clone at the same time.
- Claude Code only (no Codex provider).
