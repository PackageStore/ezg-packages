---
name: campaign
description: Build the WHOLE game from the GDD on autopilot. A bare `/campaign` runs everything with no questions - designs the full GDD through /planning-system (every module, coverage map, phases of <=20 work items), grounds ONLY the next phase into tasks, promotes them, runs the backlog loop until that phase is done, then plans the next phase, and so on until every coverage row has a task and the queue is empty. Unattended (owner-delegated decisions by default, no confirmations); survives power cuts, closed windows, crashes and usage limits - calling /campaign again resumes exactly where the work is. Core = .claude/scripts/campaign.py (Windows, macOS, Linux). Also `/campaign status | stop [--now] | config key=value ... | ask | auto | doctor`. Use when the user says "/campaign", "build the whole game from the GDD", "run the full GDD automatically", "plan and run every phase", "continue / resume the campaign", "campaign status", "chạy campaign", "build cả game từ GDD", "chạy hết GDD tự động" (or the same request in any language). Not for the game's own `Campaign` player-data module (PlayerDataManager.Campaign) — that is game code.
---

# /campaign — the whole GDD on autopilot

One controller process (`.claude/scripts/campaign.py run`) repeats four steps until the game the GDD
describes is built. It reads its position from disk every turn, so any stop is resumable:

```
        ┌──────────────────────────────────────────────────────────────────────┐
        ▼                                                                      │
  PLAN   claude -p "/planning-system GDD/ ..."  opus · effort xhigh · owner-delegated
         design every missing stage (all modules) + coverage map + phase split,
         ground EXACTLY ONE phase (<=20 work items) into backlog/planning/
        │
  PROMOTE planning-audit.py (+ coverage) → backlog-ops.py promote --check → promote
         → commit TechSpec/ + GDD/Final/ ("+ Feat: Campaign plan <Feature> batch <ts>")
        │
  EXECUTE backlog loop (run-backlog-loop-claude.ps1 | run-backlog-loop.sh --inline)
         opus · effort xhigh · current mode — until the queue is empty ──────────┘
        │
  DONE   every coverage row has a task, nothing queued
```

The design is planned for the WHOLE GDD in the first PLAN run; tasks exist only for the phase being
built. Each later phase is grounded against the code as the previous phases left it.

## Zero-prompt rule

**A bare `/campaign` starts (or resumes) the campaign immediately — ask NOTHING.** No mode question,
no model question, no "shall I proceed?". Arguments that parse cleanly are applied without echoing
them back for approval. The only reasons to ask the user anything:

1. `campaign.py start` exits **5** — the owner switched to ask mode and a planning run left questions
   (STEP 2b). These are the owner's own decisions; collect them, never answer them yourself.
2. An argument is invalid (unknown config key, bad value) — ask about that one knob only.

## STEP 0 — Map the request to one command

Python: `py -3` on Windows (`python3` there is often the Store stub; no `py` launcher → `python`),
`python3` elsewhere. Run every command from the repo root.

| User says | Command |
|---|---|
| `/campaign`, "run / continue / resume the campaign", "build the whole game" | `campaign.py start` |
| "campaign status", "how far is it", "what is it doing" | `campaign.py status` |
| "stop the campaign" (after the task in flight) | `campaign.py stop` |
| "stop it now", "kill the campaign" | `campaign.py stop --now` |
| "use sonnet for the tasks", "planning effort high", "worktree mode", "plan from Docs/GDD.md" | `campaign.py config set <key>=<value> ...` then `start` if the user also wants it running |
| `/campaign ask` — "ask me the economy / save / IAP / UX decisions" | `campaign.py config set planning.decisions=ask` |
| `/campaign auto` — "decide everything yourself" (the default) | `campaign.py config set planning.decisions=owner-delegated` |
| "show the campaign config" | `campaign.py config show` |
| "check the setup" | `campaign.py doctor` |

Config keys (`.claude/project/campaign.json` — project-owned, every key optional — `config show` prints the effective values):

| Key | Default | Meaning |
|---|---|---|
| `gdd` | `GDD` | design input: a folder (its `README.md` = read order) or one file |
| `feature` | detected | FeatureName of `TechSpec/<feature>-*.md` (set it when several systems share TechSpec/) |
| `planning.model` / `planning.effort` | `opus` / `xhigh` | planning runs (`opus` = the newest Opus) |
| `planning.decisions` | `owner-delegated` | `ask` = stop and collect the owner's answers to the four forbidden-to-invent groups |
| `planning.skill` | `planning-system` | `planning-task` dispatches to the same pipeline for a whole GDD |
| `planning.maxAttempts` | `3` | planning runs in a row without progress before the campaign stops |
| `planning.inactivityMinutes` / `hardTimeoutMinutes` | `90` / `720` | watchdog of one planning run (killed + retried) |
| `execute.model` / `execute.effort` | `opus` / `xhigh` | every task of the loop (flat; recoveries use the same) |
| `execute.mode` | `current` | `worktree` = sibling checkout, but no compile check / runtime smoke |
| `execute.loopRelaunches` | `2` | loop runs in a row without a finished task before the phase counts as stuck |
| `execute.extraArgs` | `[]` | passed through to the loop runner (e.g. `--max-recoveries 5`) |
| `onStuck` | `stop` | `continue` = leave parked tasks queued and plan the next phase anyway |
| `commitDesign` / `push` | `true` / `true` | commit (and push) TechSpec/ + GDD/Final/ after each promote |
| `notify` | `true` | Discord notices through `notify.ps1` / `notify.sh` (needs `DISCORD_BOT_TOKEN` + `DISCORD_DEVELOPERS` and/or `DISCORD_CHANNELS` in `.env` — `.claude/docs/discord-notification.md`) |
| `quietMinutes` | `10` | wait while another session is still writing TechSpec/ or backlog/planning/ |
| `maxUsageWaitMinutes` / `usageProbeMinutes` | `720` / `30` | longest single wait for a usage-limit reset · how often a planning run's wait checks whether the limit opened earlier (`0` = never) |
| `maxPhases` | `0` | `N` > 0 = stop after planning N phases in one run (budget guard) |

## STEP 1 — Start (or resume)

```bash
python3 .claude/scripts/campaign.py start        # Windows: py -3 .claude/scripts/campaign.py start
```

`start` checks the setup, refuses a second controller, and launches `campaign.py run` **outside this
session**: its own console window on Windows, a new Terminal window on macOS, a detached background
process with a log on Linux. It waits until the controller holds its lease, prints the pid, the log
and the next step, and returns.

**Never run `campaign.py run` from this session** — not in the foreground, not with
`run_in_background`. The Bash tool kills its children at its timeout (2 h max) and when the session
ends or is cleared; a campaign runs for days.

## STEP 2 — Read the exit code

| Exit | Meaning | Do |
|---|---|---|
| 0 | started, already running, or nothing left to do | STEP 3 |
| 2 | setup problem (no GDD, missing backlog scripts — `/update-ai`, claude CLI not found, bad config) | report the printed reason; fix what the user asks you to fix |
| 5 | ask mode: questions are waiting for the owner | STEP 2b |
| 1 | the controller did not come up | read the newest `logs/campaign/` file and report |

### STEP 2b — Ask mode only

`start` printed the questions (also in `<git-common-dir>/campaign/questions.md`). Ask the user with
AskUserQuestion — one question per item, the planner's options as choices, its recommendation first.
Then store the answers and start again:

```bash
python3 .claude/scripts/campaign.py answers --text "1. Starting gold: 500 (b)
2. ..."
python3 .claude/scripts/campaign.py start
```

The next planning run receives them as binding owner decisions.

## STEP 3 — Report (one short message)

Where the controller runs and its log, the next step `start` printed, the effective models
(plan / execute), and how to stop it (close its window, Ctrl+C there, or `/campaign stop`). In
`current` mode add: do not edit files in this checkout while it runs — the loop stages with
`git add -A`. For `/campaign status` relay the status block as it is.

## What stops a campaign (everything else it waits out or retries)

| Stop | Status | Next run |
|---|---|---|
| every phase planned and built | `done` | `start` says "nothing to do" |
| a phase cannot finish: the loop ran `1 + loopRelaunches` times without finishing a task (parked tasks) | `stuck` | look at the parked tasks (`backlog-ops.py lock status`, the task files' `## Parked` note), then `/campaign` — a new run gets a fresh budget |
| planning made no progress `maxAttempts` runs in a row | `stuck` | read the planning log under `logs/campaign/plan-*.jsonl` |
| claude is not logged in | `auth-failed` | `claude` → `/login`, then `/campaign` |
| ask mode questions | `waiting-answers` | STEP 2b |
| `maxPhases` reached | `budget-reached` | `/campaign` continues |
| `/campaign stop`, closed window, Ctrl+C, power cut | `stopped` / stale lease | `/campaign` resumes; a task cut mid-way resumes from its claim |

Waited out, never a stop: usage limits (until the reset), org-quota 403s and API blips (backoff),
another session planning (quiet window), another loop holding the backlog. A planning run that dies
or hangs is retried and resumes from its own artifacts; a batch that fails `planning-audit` or
`promote --check` goes back to planning with the findings for repair. A batch whose mockups stay
pending gets one `ui-review.py auto-approve` and up to two owner-delegated `/ui-mockup` passes first.

## Notes

- State lives in `<git-common-dir>/campaign/` (per developer, never committed): `state.json`
  (history, counters), `lease.json`, ask-mode questions/answers. Logs: `logs/campaign/`.
- The controller never trusts that state for "where it is": it derives the next step from
  `backlog-ops.py pick` / `lock status`, the coverage map and `backlog/planning/` every turn.
- The design is made once (first PLAN run); later runs ground phases from it. A GDD change after
  that is not re-designed by itself: plan the change with `/planning-task` (or mark the affected
  `TechSpec/<Feature>-*.md` with a `<!-- STALE ... -->` banner) — new `pending` coverage rows are
  then picked up by the next campaign turn.
- The GDD is read from the repo (`gdd`, default `GDD/`). A design kept only in Google Sheets (skill
  `game-docs`) is invisible to the headless sessions: export it into `GDD/` (Markdown) first.
- Commits follow the EZG format (`+ Feat: Campaign …` for the design artifacts); task commits are the
  loop's own. Do not run it on an AutoBuild branch (`IOS/AutoBuild`, `Android/AutoBuild`).
- Claude Code only: the controller always runs headless `claude` sessions and the Claude loop runner (the
  Codex / Gemini loop runners are not used by the campaign).
- Full mechanics, decision table and recovery rules: `.claude/docs/backlog-system.md` § Campaign.
