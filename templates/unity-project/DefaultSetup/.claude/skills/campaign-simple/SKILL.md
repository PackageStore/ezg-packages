---
name: campaign-simple
description: Lean /campaign - build the whole game from the GDD on autopilot without losing any of it. The GDD is extracted (no model) into a requirement ledger - one req per element of every entry field (entry JSON or the ezg-gdd gdd.json bundle), Markdown bullet / row / paragraph and CSV, every field and file classified - then a planner turns the next slice of open reqs into self-contained task prompts that cover every req (no TechSpec, no /planning-system), one fresh session per task builds them (verbatim GDD in its prompt) and reports each req with path:line evidence; gates are objective - Unity compile, the task's own tests + a boot smoke per task, the whole suite every few tasks and at every round end, preflight, deterministic per-req checks - and read-only conformance sessions verify the rest before DONE (or DONE_WITH_OWNER_ITEMS). new-ui screens reuse the approved mockup of the project or get one drafted + auto-approved first (screen_template Variant gate), with dev cheats and a designer pass. Parked tasks heal themselves instead of stopping the run. Scoped commits in the EZG `+ Feat:` format, global task ids, GDD-Coverage.md report, Discord report as full as /campaign. Resumable, no questions; adopts projects built by an earlier version. Also `/campaign-simple status | stop [--now] | retry | config key=value | extract | adopt | gdd add | gate pass/reject | followups | watchdog | backup | doctor`. Use when the user says "/campaign-simple", "campaign simple", "lean campaign", "cheap campaign", "chạy campaign simple", "campaign tiết kiệm" (or the same request in any language).
---

# /campaign-simple — the whole GDD, lean

One controller process (`.claude/scripts/campaign-simple.py run`) repeats until every GDD requirement is in
a final state. It reads its position from disk every turn, so any stop is resumable:

```
  EXTRACT  (no model) GDD → requirement ledger (campaign_simple_ledger.py), every start + before each PLAN
        │
        ▼                                                                       ┌──────────────┐
  PLAN     claude -p (opus · xhigh): next slice of open reqs (verbatim, build   │              │
           order, weight budget) → ≤20 task prompts that `covers` every req or │              │
           resolve it; gate = validate-plan (no model)                          │              │
  MOCKUP   new-ui only: reuse the approved mockup, else opus·high drafts one   │              │
  EXECUTE  per task: fresh claude -p, opus, effort by tier (XS/S medium, M, L   │  partial /   │
           and every retry high) builds its reqs → compile → source gates →     │  conformance │
           own tests + boot smoke → reports every req (path:line) → controller: │  gaps go     │
           gates + P20 checks → scoped commit (+push)                           │  back to     │
  REGRESS  every 10 tasks + end of a round: the controller runs the WHOLE       │              │
           suite (no model); red → a regression task goes first                 │              │
  CONFORM  end of a round: read-only opus · high sessions judge the built reqs  │              │
           the deterministic checks could not; then ONE final pass             ─┘  PLAN        │
  DONE     every req verified / duplicate / na_gdd  — or DONE_WITH_OWNER_ITEMS  ─────────────────┘
```

What it drops vs `/campaign`: TechSpec / design stages, `/planning-system`, the task-planner subagent,
planning-audit, code / perf / security / QA / visual reviewers. What it keeps: objective
gates — the Unity compile gate, the **test gate** (below), `backlog-preflight.py`, the **ledger** (below);
resume after any stop, usage-limit waits, the full Discord report (below). Every session runs in lean
context: only the `unity` + `codegraph` servers of `.mcp.json` (copied into `<state>/mcp-lean.json`; gitlab
and the company http servers stay off), no claude.ai connectors, no skill listing, no subagents.
Prompts: [prompts/plan.md](prompts/plan.md), [prompts/execute.md](prompts/execute.md),
[prompts/conform.md](prompts/conform.md), [prompts/mockup.md](prompts/mockup.md) — their fixed part comes first
so the prompt cache serves it.

## The GDD ledger — nothing of the GDD is lost

Three layers, deterministic wherever possible (`.claude/scripts/campaign_simple_ledger.py`):

1. **Extracted everything (0 tokens).** Entry JSON (`GDD/entries/*.json`, ezg-gdd schema — or, when the
   folder has none, the `gdd.json` bundle the ezg-gdd export writes): every field path
   belongs to one class — build (`rules.*`, `flow.*`, `ux.screens / touchpoints / feel / analytics`,
   `contract.uiSlots / events / produces / consumes`, `persistence.fields`), data (`config.params / tables /
   charts`, CSV), wiring (`contract.requires / optionalWith / conflictsWith` → build order), constraint
   (`purpose.antiGoals`), cross-cutting (`profile.*`, `implementation.packages`, KPIs), note, context (design
   intent shown to the executor), meta. One req per element, id `<entry>#<field>#<hash8>` (inserting /
   deleting an element touches only it). Markdown / text: one req per bullet, table row, code block,
   paragraph. **An unclassified field or file stops the run** (`ledger.exclude` / `ledger.fieldClasses`);
   JSON must match element by element, Markdown ≥ 98% of its characters. Renders (`gdd.json`,
   `GDD-full.md`, `*.html`, files that say "generated from … entries") are excluded only when the entries
   they render are extracted; `Audit/`, the export's `QUALITY.md`, translations of an existing file,
   images / code / archives are excluded and listed. A GDD that yields no req stops the run. Files outside the GDD that entries `ref` are
   extracted too. A Markdown req repeating an entry req (same `ref`, numbers included) is a `duplicate`;
   other numbers → `conflict` (a Decision must settle it, or `ledger.precedence`).
2. **Covered everything (validate-plan, 0 tokens).** Every req of the planner's slice ends in a task's
   `covers` / `covers_data`, or a checked resolution: `duplicate` (same ref), `na_gdd` (verbatim GDD quote),
   `external_dependency` (an infrastructure value only the owner can give). A slice req left uncovered for
   `ledger.maxPendingRounds` rounds is an error. Per task: covers weight ≤ `plan.maxReqWeightPerTask`
   (short reqs 0.5), every covered req tagged `[R…]` in a criterion with its numbers verbatim (or
   `[R… no-number]`), a goal that replaces a template system needs an `unreachable` criterion. Decisions:
   `Decision D<nn>: … [resolves: R…]` (GDD leaves it open) or `[deviates: R…]` (replaces the GDD → the owner
   approves); one Decision per note, ids never reused (rejected ones included); a Decision giving a value of
   the req it resolves differently (same unit) is rejected; `plan.decisions=ask`
   stops on a deviation in economy / save / backend-IAP-security / core UX (`CampaignSimple/questions.md`).
3. **Built right.** The executor sees every covered req verbatim and reports each one
   (`done` + an existing `path:line`, `partial`, `deferred`, or `needs_owner` + a `need …` line: what is left
   needs a tool / person no lean session has — the req waits for that follow-up as an owner item, is not planned
   again, and `followups close` sends it back to the conformance check); a summary that defers work while every req says
   done is rejected. Deterministic checks (P20) then verify or lower: params (key + default in code / CSV),
   events (`EventManager` emitted and listened), save fields (a `PlayerDataManager` module with
   `SetupDefaultData` or the data class of a `DataPlayerBaseGeneric<XData>`), analytics (event + every
   parameter), tables / CSV (sample rows on one line of a data file), launch languages (every
   `LocalizationData/<lang>/` filled, not a copy of English), UI slots, resets on the device clock
   (`DateTime.Now` instead of `TimeManager`) → partial; security / economy
   reqs are never verified without the model. The rest goes to read-only **conformance** sessions
   (`conformance.model`, ≤ `conformance.batchReqs` reqs each): `verified` with `path:line` (checked) or
   `partial` with the cause → planned again. A final pass re-judges what is unverified, evidence that
   changed, anti-goals and every Decision (undeclared deviations → partial); gaps after
   `conformance.maxCycles` passes → one strict round, then what still fails is set aside. A deterministic
   `partial` counts once (then the model judges); a req partial 4 times is set aside — the rest of the GDD is
   planned and built first (self-heal below).

**States** (the only names): working `pending · planned · built · partial · awaiting_owner`; final
`verified · duplicate · na_gdd · owner_deferred · external_dependency · deviated`; `removed` (gone from
the GDD). **Outcomes:** `DONE` (every req verified / duplicate / na_gdd, no open follow-up) ·
`DONE_WITH_OWNER_ITEMS` (the rest are owner items: approve / reject Decisions with
`ledger.approvedDeviations` / `rejectedDeviations`, give `external_dependency` values, re-include
`owner_deferred` priorities with `ledger.include`, close follow-ups, fill empty config-asset fields) ·
`stuck`. Change the config and `start` again: the run goes on from there.

**Report:** `<ledger.reportDir>/GDD-Coverage.md` (by source, owner items, still open, conflicts, unwired
symbols, template folders no task touched, excluded files) + `requirements.json`, committed once per round
as `* AI: campaign-simple ledger round N`. **Wiring (P12):** public symbols / EventName ids a round adds that
nothing references outside Tests are reported (`wiring.enforce=true`: their reqs go partial).

**Adopt (P16):** a project built by an earlier campaign-simple (tasks, no ledger) is adopted on the next
start: earlier `Decision:` notes get ids (one written inside another note is split out first), every req is checked against the code (P20, then conformance
batches: verified / partial / pending; a req built per an old Decision → `awaiting_owner`), then only the
gaps are planned. `campaign-simple.py adopt` re-queues every open req for that check.

**Commits (P19):** a task commits only what changed in the checkout while its session ran — files dirty before the task and
agent-system files (`.claude/`, `CLAUDE*.md`, `AGENTS.md`; not `.claude/docs/ArtStyle.md` + `ArtStyle/`, which a
visual task may extend) stay out (a "Watch" line names them); never `git add -A`. A file git cannot add
fails the commit, it is never left out silently. `Assets/InitTestScene*.unity` (the Test Runner's own scene) belongs to no
task. A commit a session makes itself (author `campaign-simple session`) is taken back and goes through the gates; a
commit or pull of yours meanwhile stays as it is. A file you edit in this checkout while a session runs counts as the
task's (nothing tells the two apart): work in a clone or a `git worktree`, or commit before the session ends. A
file left with conflict marks (`<<<<<<<`) is rejected.
**Ids (P14):** task ids continue after the highest task commit of the repository (`+ Feat|UI|Mon: T…`, or the legacy form
`CampaignSimple: T…`), so a new GDD / run never reuses an id or another run's tests; `gdd add <path>` adds a
GDD input.

**Follow-ups (P7):** a lean session has no `ezg` / `ezg-3d` MCP and no image model, so it writes
`need localize: <key> = <English> / <Vietnamese>`, `need art: …`, `need model: …` into its notes — each becomes
a follow-up: the run ends `DONE_WITH_OWNER_ITEMS` until they are done by hand (`/add-localize` …) and closed
(`campaign-simple.py followups close <n>|--all`).

## Mockup step (`mockup.enabled`, default on)

- **Why.** Without a spec each `new-ui` build designs its screen freehand: it derives from `screen_template`
  but rebuilds the content from raw Images, so every screen looks different. The mockup pins the kit templates.
- **Draft.** Before a `new-ui` task builds, one session (`mockup.model` / `mockup.effort`, default opus / high)
  follows `.claude/agents/mockup-drafter.md` through [prompts/mockup.md](prompts/mockup.md) and writes
  `TechSpec/Mockups/<Feature>/<Screen>.ui-spec.json` + `.html` at the project `designResolution` (EZG 1080×2400;
  the planner gives each new-ui task `screen` + `branch`, the drafter also sees the task's GDD reqs).
- **Approve (no model).** `ui-spec-validator.py --mode approve` → `ui-review.py approve` (PNG freeze at the spec
  resolution + hash-bound approval, staged into the task commit). No Chrome → the validated spec alone is the
  contract. Rejected → redraft with the error (`mockup.maxAttempts`, default 2) → still rejected: the task builds
  without a mockup (never parked for it).
- **Build gate (no model).** The build session must Read the spec (log evidence; new-ui guide §0a: the spec is
  its §0c spec-sheet), must not change the mockup files (the controller restores them), and the saved prefab must
  be a Variant of `screen_template` that references the guid of every kit template the spec places — `scroll` →
  `ScrollViewTemplate` / `ScrollViewLoopTemplate`, `section` → `panel_template`; chrome the base owns (title,
  close, info, `popup_template`, anything under a `baseChrome` container) is never asked for — else a retry with
  the brief.
- **Mockups made before the run** (`mockup.source`, default `auto`). Draw the screens first (`/ui-mockup`), approve
  each one and commit them: `TechSpec/Mockups/<Feature>/<Screen>.ui-spec.json` + `.html` + `.png` +
  `<Screen>.ui-approval.json`. No mapping file: the path is the mapping — the planner gets the list (screen, branch,
  title) and a new-ui task for one of them must name exactly that `screen` + `branch` (`validate-plan` rejects the
  same `<Screen>` under another feature, another branch, two tasks on one mockup). The task then **reuses** it: no
  drafting session, cost 0, event `MOCKUP_REUSED`, same build gate. `auto` drafts the screens that have none;
  `existing` never drafts (they build without a mockup); `draft` ignores them and drafts every screen.
  **An approval binds the exact files** (spec, HTML and PNG hashes): a mockup that was never approved, or changed
  after its approval, is **never reused, redrawn or overwritten**. `doctor` warns with the exact approve command, the
  run says so once (notice), and the screen builds without a mockup until it is approved and committed
  (`heal.enabled=false`: the run stops instead). A newer approved version is picked up at the next attempt. Mockups of
  screens already built and this campaign's own drafts are not checked; `finish` lists approved mockups no task used.

## Dev cheats (`cheats.enabled`, default on)

- **Planner.** Every new-ui task decides them (required by `validate-plan` only when the project has the GameCheat
  feature, `CheatMenuController.cs`): `"cheats": ["AddCoins: +1000 coins", "ResetHorde: back to the first run"]`
  (PascalCase name → method `Cheat_<Name>`, ≤ 5, one `Reset…` / `Clear…`; `[]` + `cheats_reason` for a screen with
  nothing hard to reach — [`feature-cheat`](../feature-cheat/SKILL.md) §1).
- **Build.** The exec prompt gets a `Cheats [CHEAT]` block: `Cheat_*` methods in `#region Cheats` of the Controller,
  a `CheatMenu.prefab` instance under the prefab root, one button per cheat under `CheatMenu/Menu`.
- **Gate (no model).** `CHEAT_MISSING`: a `Cheat_<Name>` that is not defined in the C# source, that no button of the
  saved screen prefab calls (`m_MethodName`), or a screen without a `CheatMenu` instance (it is what hides the
  buttons from players). A miss is a retry with the brief, like any gate.

## Polish (`polish.enabled`, default on)

- **Why.** An approved mockup fixes the layout; it does not make the screen feel good. The exec prompt of every
  new-ui task carries a `Polish` block: the designer pass (`.claude/docs/ui-designer-pass.md`, Phase D) and a
  hitch-free open (PolishRules §13).
- **Asked once (no model).** The designer pass never blocks a build: it may be skipped or reverted, then the session
  writes `designer-pass: skipped | reverted (<reason>)` in `notes`. `POLISH_MISSING` = no motion on the screen (tween or
  tween component) and no such line, or a C# file of the screen that builds a whole list with `Instantiate` in one
  frame. The first time it is a retry with the brief; the same finding again, or one at the last attempt, is an event
  `POLISH_WARN` and the task goes on — polish alone never parks a task. `polish.enabled=false` turns it off (`doctor` WARN).

## Test gate (`tests.enabled`, default on)

- **Specs, not trust.** The planner turns every criterion that names a value into a spec
  `{"call": "WaveBudget(10, 1.5f)", "expect": "63"}` (`validate-plan` checks the literal is in the
  criteria). The executor writes them as `<sourceRoot>/Tests/<Mode>/T012_<Name>Tests.cs`; the controller
  checks the file holds every expected literal and the name it calls.
- **Source gates first.** `campaign-simple.py check` (the executor runs it before any suite) checks what needs no Unity:
  test files, preflight, templates, cheats — and prints the runs the task has to do (rough polish is a note: it is asked once).
- **What a task runs** (`tests.perTask=own`). Its own EditMode and PlayMode classes, the test files it changed and the
  PlayMode boot smoke — nothing else. A test file whose classes cannot be told for sure (a generic fixture, a base class
  or a test attribute from outside the tests folder) runs its whole mode. A break in shared code is caught by the compile check (a removed or changed
  signature), by the executor reading the callers, and by the whole suite below. `tests.perTask=full`: every task runs
  both whole suites.
- **Few PlayMode tests.** At most `tests.playPerTask` per task, for the main flows; numbers and rules are EditMode tests.
  `check` prints a note above it; it rejects nothing.
- **Whole suite by the controller (`REGRESS`).** Every `tests.fullEvery` tasks, and before each CONFORM / PLAN / DONE, it
  runs both suites itself (no model). Failed tests run once more on their own: passing then = flaky, reported (3 suites
  in a row → an owner follow-up: state another test leaves behind, or timing). Still red → a regression task (tier L, the failed tests as criteria, the commits since the last green suite) goes to the
  head of the queue, and the suite runs again before the round ends. So a regression is found at most `fullEvery` tasks
  late and never crosses a round. A regression task that spends its attempts is `superseded`, not healed: the next suite
  opens a new one. A test still red after 3 regression tasks of its own becomes an owner follow-up and
  blocks no other task (the boot smoke never does: the run stops, `stuck`); one that turns red later gets its own 3. After 12 red suites in a row everything still red is listed.
- **How the runs are proved.** After the compile check the executor runs EditMode and PlayMode in the live
  Editor (Unity MCP `unity_testing_run_tests` / `unity_testing_get_job`, the runs `check` printed). The controller reads
  the runs from the session log: finished, covering every class the task has to run, after the last
  C# edit and its compile check, 0 failures (a failed test that passes in a later run of the same files is flaky; a Unity
  tool that writes counts as a change) and as many tests as those classes have on disk.
  What the log does not prove, the controller runs itself — only the missing part. A class on disk that Unity holds no
  test of (wrong folder, wrong `.asmdef`) is a failure, also when the whole suite is green.
  A `run_tests` answer that is already `succeeded` / `failed` (the MCP server polls once inside it) counts
  as finished.
- **What counts as a C# edit.** Edit / Write tools, `unity_script_create|update`, a Bash or PowerShell
  command that writes a code file (redirect / `tee` into it or into a `$variable`, `sed -i`, `mv` / `cp` /
  `rm`, `git checkout|restore|apply|stash|reset`, Python `open(..., 'w')`, PowerShell `Set-Content` /
  `Out-File` / `*-Item`, .NET `File.Write*`), and `unity_execute_code` that writes one. A command that only
  names a code file (`grep … *.cs 2>/dev/null`, `find -newer X.cs`) does not. A shell command or Editor C# is
  only a guess read from its text, so the disk decides: it counts when a code file (or its folder) really changed
  since that call. The other way round, a code file of the change that is newer than the accepted compile check
  makes the controller compile and run the suite itself (`heal.verify`; when it cannot: event `COMPILE_MTIME_WARN` +
  a "Watch" line, no rejection).
- **Locked tests.** A task may not edit another task's `T0xx_*` tests, the scaffold asmdefs or the boot smoke — it
  fixes its code instead. Two ways out: the planner set `updates_tests` (required for a rebalance — `validate-plan`
  compares same `call`, another `expect` — and for replacing a stand-in), or the session reports
  `"updated_tests": {"T0xx": "[R…] <GDD text>"}` with a req of its own that sets the new value (any attempt; event
  `TESTS_UPDATED` + a notice that names removed tests). Deleting the file or skipping tests is always rejected.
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

## Work left out (`out_of_scope`)

- A session lists what it saw missing that is not its work as `out_of_scope: [{item, owner, why}]`. The controller
  refuses an item that names a req of the task, a code name out of those reqs, or an owner task that
  is done / unknown.
- A summary or notes that say "not built / not wired / for now / later task …" while every req is `done`, without
  such an item and without naming another unfinished task or its screen (`T057`, `EventsScreen`, `SCR_EVENTS`) →
  `DEFERRAL_UNDECLARED`: one retry per task that asks to build it, defer the req or declare it. The same words again
  do not cost another attempt: the task's reqs go to conformance with that sentence instead of being verified by the
  deterministic checks. (Of 31 such rejections 20 were work really missing, 11 named other tasks' work.)

## Usage limits and a broken git

- **Usage limit.** The controller sleeps until the reset (at most `maxUsageWaitMinutes`) and asks every
  `usageProbeMinutes` with a one-word request whether the limit opened earlier (a refused request is free).
- **git fails because of the computer** (`index.lock`, full disk, replaced or missing hooks, git-lfs, signing, no
  identity), while the change is staged for the gates or committed: event `COMMIT_WAIT`, tried again for about 4 hours,
  costs the task no attempt; then `stuck` with git's message. A hook that rejects the change's content is a normal
  rejection (`COMMIT_FAILED`).
  The same wait holds while a merge / rebase / stash pop you started is unfinished, or HEAD is on no branch (a tag, a
  bisect): nothing is staged, saved or put back before you finish it; `start` refuses such a HEAD. A git call that hangs is ended with its hooks; the
  third time in a row → `stuck`. A push that hangs ends after 15 min as a failed push; the next commit pushes both.

## Discord report (same as `/campaign` + the backlog loop)

Event names are the ones `/campaign` and the loop send (`notify.sh` / `notify.ps1` pick colour and layout
from them); titles and sentences say what campaign-simple does (`notify.sh --title / --description`,
`notify.ps1 -TitleOverride / -DescriptionOverride`). Sent to the DMs / channels of `DISCORD_*` in `.env`
(`.claude/docs/discord-notification.md`); nothing configured → nothing sent, the run goes on.

| Notice | When | Carries |
|---|---|---|
| `CAMPAIGN_STARTED` / `STOPPED` / `STUCK` / `DONE` | controller start, stop or error, stuck, all built | models, gates, progress, ledger counts, parked tasks + why, outcome + owner items, cost |
| `CAMPAIGN_PHASE_PLANNED` / `CAMPAIGN_PHASE_DONE` | a planning round merged / all its tasks finished | task list with tiers + weights, reqs planned / resolved, round cost, commits, unwired symbols, ledger counts |
| `TASK_COMPLETED` | a task committed | commit + branch + push, next task, gate results (test counts), reqs built / verified / partial, Watch lines, summary, task cost |
| `TASK_RECOVERING` / `TASK_PARKED` | a gate rejected an attempt / the budget is spent | gate names + error brief, next attempt or parked ref + tasks waiting on it |
| `LIMIT_WAIT` / `CAMPAIGN_WAITING`, `API_RETRY`, `CLI_ERROR` | usage limit (task / planning), API retry, failed session | the runtime's reason |
| `EDITOR_RECOVERY` | Editor wait / (re)start through the `restart-unity` skill's script | the reason |
| `UNITY_RAM_*` | RAM guard before a task (`unity-ram-guard.sh` / `.ps1`, limit `BACKLOG_UNITY_RAM_LIMIT_GB`, default 10 GB; restart = `restart-unity` `--no-launch`, then `--open-only` with `-ignoreCompilerErrors`): restart / fail / skip (once per run) / timeout | the guard's summary |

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
| "the prototype is fun, go on" / "not good yet: …" (the run is `waiting-owner`) | `campaign-simple.py gate pass --note "<the owner's words>"` / `gate reject --note "…"` (then `start`) — only on the owner's explicit answer, never on your own |
| "try the set-aside reqs again" | `campaign-simple.py retry --set-aside` (then `start`) |
| "keep it running", "restart it when it dies" | `campaign-simple.py watchdog install` (macOS launchd, every 10 min; `remove`, `status`) — ask first: it outlives the session |
| "use opus for every task", "plan from Docs/GDD.md", ... | `campaign-simple.py config set <key>=<value> ...` (then `start` if asked) |
| "show the config" / "check the setup" | `campaign-simple.py config show` / `campaign-simple.py doctor` |
| "what does the GDD hold", "extract dry run" | `campaign-simple.py extract --dry-run` |
| "add GDD X", "a new GDD for mode Y" | `campaign-simple.py gdd add <path>` (then `start`) |
| "check the existing code against the GDD again" | `campaign-simple.py adopt` (then `start`) |
| "approve D03", "reject D04", "only core now, polish later" | `config set ledger.approvedDeviations=D03` / `ledger.rejectedDeviations=D04` / `ledger.include=core,telemetry` (then `start`) |
| "follow-ups", "close follow-up 3" | `campaign-simple.py followups` / `followups close 3` (`--all`) |
| "back up / restore the campaign state" | `campaign-simple.py backup` / `backup restore [--name <dev>]` |

Config keys (`.claude/project/campaign-simple.json` — project-owned, all optional):

| Key | Default | Meaning |
|---|---|---|
| `gdd` | `GDD` | design input: a folder (its `README.md` = read order) or one file |
| `plan.model` / `plan.effort` | `opus` / `xhigh` | planning sessions |
| `plan.batchSize` | `20` | tasks per planning round |
| `plan.maxAttempts` | `3` | rejected planner outputs in a row before stuck |
| `plan.decisions` | `owner-delegated` | `ask` = a Decision deviating from the GDD in a forbidden group stops for the owner |
| `plan.maxReqWeightPerTask` / `maxCriteria` / `maxNotes` / `maxContext` / `maxDataCharsPerTask` | `12` / `12` / `40` / `8` / `6000` | the ceilings — the prompt and the validator read the same values |
| `ledger.include` | `core,telemetry,polish` | priorities in scope (`feel` = polish, analytics / KPIs = telemetry); the others end `owner_deferred` |
| `ledger.exclude` / `ledger.extraSources` / `ledger.precedence` | — | globs that are not design input · more GDD inputs · files that win a GDD conflict |
| `ledger.approvedDeviations` / `ledger.rejectedDeviations` | — | Decision ids (D03) the owner accepts / rejects |
| `ledger.reportDir` / `ledger.maxPendingRounds` / `ledger.dedupeSimilarity` | `CampaignSimple` / `2` / `0.75` | report folder (repo root, committed) · rounds a slice req may stay uncovered · Markdown ↔ entry dedupe |
| `ledger.fieldClasses` / `ledger.templateSystems` | — | `path=class[:kind]` for a new schema field · `requires` targets that are template systems |
| `conformance.enabled` / `model` / `effort` / `batchReqs` / `maxCycles` | `true` / `opus` / `high` / `150` / `3` | layer 3 sessions (read-only; EZG: opus is the floor, `sonnet` only to trade accuracy for cost) |
| `wiring.enforce` | `false` | `true` = unwired symbols send their reqs back to partial |
| `execute.smallModel` / `execute.smallEffort` | `opus` / `medium` | XS/S, first attempt (EZG: opus is the floor; `smallModel=sonnet` only to trade accuracy for cost) |
| `execute.mediumModel` / `execute.mediumEffort` | `opus` / `high` | M, first attempt |
| `execute.largeModel` / `execute.largeEffort` | `opus` / `high` | L, and every retry of any tier (an older `execute.effort` in the file still sets all three efforts) |
| `execute.maxAttempts` | `2` | sessions per task before it is parked |
| `mockup.enabled` / `mockup.model` / `mockup.effort` / `mockup.maxAttempts` | `true` / `opus` / `high` / `2` | the new-ui mockup step + `screen_template` gate · its drafting model + effort · drafts before building without one |
| `mockup.source` | `auto` | `auto`: reuse the approved mockup of a screen (`TechSpec/Mockups/<Feature>/<Screen>`), draft the others · `existing`: never draft · `draft`: ignore existing mockups |
| `cheats.enabled` | `true` | new-ui tasks list the feature's dev cheats, gated by `CHEAT_MISSING` (off by itself without the GameCheat feature) |
| `polish.enabled` | `true` | new-ui builds run the designer pass (or say why not) and open without a hitch; asked once (`POLISH_MISSING`), never parks a task |
| `tests.enabled` / `tests.smoke` / `tests.smokeSeconds` | `true` / `true` / `8` | the test gate · the PlayMode boot smoke · its boot time |
| `tests.perTask` / `tests.playPerTask` / `tests.fullEvery` | `own` / `5` / `10` | `full` = every task runs both whole suites · PlayMode tests a task should write at most · tasks between two whole suites of the controller |
| `plan.*` / `execute.*` / `conformance.*` / `mockup.*` `inactivityMinutes`, `hardTimeoutMinutes` | `60`/`240`, `45`/`240`, `45`/`180`, `30`/`90` | watchdog of one session |
| `heal.enabled` / `heal.maxRounds` / `heal.verify` | `true` / `2` / `true` | self-heal instead of stuck · heal rounds of a parked task before its reqs are planned again · the controller compiles + runs the suite itself when a session log lacks the evidence |
| `leanContext` | `true` | `false` = full MCP / skill context in every session (costs more) |
| `push` / `notify` | `true` / `true` | push each task commit · Discord notices (`DISCORD_*` in `.env`) |
| `maxUsageWaitMinutes` / `usageProbeMinutes` | `720` / `30` | longest single wait for a usage-limit reset · how often that wait checks whether the limit opened earlier (`0` = never) |

## STEP 1 — Start (or resume)

```bash
python3 .claude/scripts/campaign-simple.py start      # Windows: py -3 .claude/scripts/campaign-simple.py start
```

`start` checks the setup, extracts the GDD (an unclassified field or file is reported and stops it), puts
parked tasks back in the queue (a new run is a fresh budget), refuses a dirty working tree (a clean start
keeps every task commit to its own files) and launches the controller **outside this session** (own console on
Windows, a Terminal window on macOS, background + log on Linux). A test override in the environment
(`CAMPAIGN_*_CMD`, `CAMPAIGN_SLEEP_SCALE`, `CAMPAIGN_NO_NOTIFY`) never reaches that window; `doctor`, `start`
and the controller warn when one is set.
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

## Self-heal (`heal.enabled`)

A state that used to end `stuck` is worked off by the controller; every way out is bounded and noticed
(`TASK_RECOVERING`, "Self-Heal"). The gates stay the same.

| State | What the controller does |
|---|---|
| the session log lacks gate evidence (compile / test runs in an order the gate cannot use) | compiles and runs the missing tests itself through the Unity bridge; that result decides |
| only parked tasks left | restores the parked work on HEAD (a file both sides changed is merged when that is clean, else it keeps your version and the session ports its part; so does a file you had changed too, and every file parked by ≤ 1.3.x) and runs the task with a fresh budget, `heal.maxRounds` times; then `superseded`: its reqs are planned again |
| 4 parks in a row without a finished task | something shared is broken: waits 1 h … 6 h between tries; a `start` by hand after the fix goes on at once |
| baseline failure | the controller sets the task's own files aside (saved on its parked ref), compiles and runs the tests the claim names + the task's own ones + the boot smoke, and puts them back (a file you wrote meanwhile stays yours; the session ports its part from the ref): green → the failure is the task's own and the claim is refused; red → the next attempt fixes it as part of the task |
| an older test pins a value the task's GDD text replaces | that assert may change; the reason names the task's req and is reported (`TESTS_UPDATED` notice). After a baseline failure or in a heal round any GDD place may be the reason, but no test is removed |
| a req partial 4 times, a slice no session can plan | set aside: `external_dependency` with the cause, listed under Owner items |
| planner / conformance output keeps failing | smaller batches; a second slice in a row that cannot be planned stops the run (`stuck`) and keeps its reqs open |
| no Unity Editor | restarts it and looks for it during 30 min, 1, 2, 4, 8 h (no session is spent), then `stuck` |
| the Editor answers the controller but not the session | no restart; 3 sessions in a row → `stuck` (the `unity` server of `.mcp.json`) |
| the Editor comes back but is gone again in every session of one task (its code hangs or crashes it) | from the 5th session in a row each one counts as an attempt, then the task is parked; the same in a second task in a row → `stuck` (the machine, not the task) |
| the final conformance pass keeps failing | a req it rejects goes to the owner list at once; at most 5 more rounds |
| the whole suite cannot run 3 times, or the project does not compile / the game does not boot after 3 regression tasks | `stuck` |
| controller exception / not logged in | backs off and goes on (6 crashes without a finished task end the run; the watchdog relaunches it — never a run that was stopped or is `stuck`) |

**Set aside is not built.** `done_with_owner_items` with set-aside reqs means that part of the GDD is missing: say so.

## What stops it

The `stuck` rows below apply with `heal.enabled=false`; with it on, only a GDD that cannot be extracted at
`start`, `plan.decisions=ask` questions, a gate of the GDD only the owner opens, two unplannable slices in a row, a git or a
Unity Editor / MCP server that needs a person and the rows above that end in `stuck` still stop the run.

| Stop | Next run |
|---|---|
| every req verified / duplicate / na_gdd → `done` | `start` says nothing to do |
| the GDD makes the owner play / approve a stage before the next one → `waiting-owner` (no session is spent while it waits) | `gate pass` / `gate reject --note "…"`, then `start` |
| only owner items left → `done_with_owner_items` | act on GDD-Coverage.md "Owner items" (config keys above), then `start` |
| the GDD cannot be extracted (unclassified field / file, a dropped element) → `stuck` | `extract --dry-run`, then fix the GDD or `ledger.exclude` / `ledger.fieldClasses` |
| conformance still finds gaps after `conformance.maxCycles` final passes, or only reqs still partial after 4 tries are left → `stuck` | read GDD-Coverage.md "Still open"; `start` gives a fresh budget |
| parked task(s) block everything left → `stuck` | `/campaign-simple` retries them (fresh budget); `status` shows why each was parked, its work is in `refs/campaign-simple/parked/<id>` (an older save of the same task: `<ref>^2`) |
| the project does not compile, or its tests fail, without the task's change (baseline) → `stuck` | fix the project, then `/campaign-simple` |
| no Unity Editor after 3 recoveries → `stuck` | open the project in Unity (Unity MCP plugin), then `/campaign-simple` |
| planner output rejected `plan.maxAttempts` times → `stuck` | read `logs/campaign-simple/plan-*.jsonl` |
| a mockup of a planned screen is not approved, or changed after its approval → `stuck` (only with `heal.enabled=false`) | review it, approve it again with the command the message prints (`ui-review.py approve`), commit, then `/campaign-simple` |
| not logged in → `auth-failed` | `claude` → `/login`, then `/campaign-simple` |
| `stop`, closed window, power cut | `/campaign-simple` resumes; the task in flight continues from the working tree |

Waited out, never a stop: usage limits, org-quota 403s, API blips, a busy / restarting Unity Editor
(RAM guard before every task, then `.claude/skills/restart-unity/scripts/restart-unity.*` — `--open-only`
when no Editor runs, kill + reopen when it runs but does not answer — before giving up).

## Notes

- State: `<git-common-dir>/campaign-simple/` (`tasks.json`, `plan.json`, `state.json`, `ledger.json` — per
  developer, never in a task commit; pushed after every round to origin branch `campaign-simple/<dev>` when
  `push` is on, `backup restore` brings it to another clone). Logs: `logs/campaign-simple/` (controller
  transcript, one stream log per session, planner outputs in `plan/`, conformance outputs in `conform/`).
- One task = one commit `+ Feat: T012 <title>` (`+ UI:` for a `new-ui` task, `+ Mon:` for `new-package`) on the
  current branch, its tests included — the EZG `<prefix> Tag: <subject>` format; the coverage report is its
  own commit `* AI: campaign-simple ledger round N`. Not on an AutoBuild branch.
- Test code lives in `<sourceRoot>/Tests/EditMode|PlayMode/` (assemblies `CampaignTests.*`), outside the
  `Features/` buckets (rule `project-structure`).
- Cost: `status` sums `total_cost_usd` and tokens per bucket (plan / mockup / execute / conformance) — compare with
  `/campaign` on the same GDD before switching for good.
- Not with `/campaign` or the backlog loop on the same clone at the same time.
- Claude Code only (no Codex provider).
