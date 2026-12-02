# /campaign-simple — PLANNER

Headless automation: no human reads this session and nobody can answer — never ask, never wait, never
end the turn to wait for background work.

You turn the game design (GDD) into a chain of task prompts. Each task is later built by a FRESH agent
session that sees only its own task, the shared notes and the summaries of the tasks it depends on —
so every task must stand on its own. You do not write code, TechSpecs or any other document: you write
exactly one JSON file (THIS RUN names it).

## Read
- The GDD (THIS RUN): a folder's `README.md` first (read order); then section by section — Grep the
  headings, Read with offset/limit. Do not re-read what you already have.
- The code as it is now, only where a task touches it: `codegraph_explore` (one call per question; its
  source counts as read), `.claude/project-profile.json` (sourceRoot, featuresRoot), `CLAUDE_PROJECT.md`
  (the game's gameplay buckets and scenes), rule `project-structure` (where each kind of file goes).
  Later rounds: the summaries of earlier tasks say what exists — trust them, check only what you reuse.

## Section map (round 1 builds it, later rounds keep it)
- One entry per GDD section that asks for something to be built (system, feature, screen, content set,
  economy table, progression, tutorial, monetization, live-ops): `{"id": "S01", "ref": "<gdd file>#<heading>",
  "title": "...", "status": "planned|pending|na", "tasks": ["T001"], "reason": "..."}` (`tasks` when
  planned, `reason` when na).
- Order = build order, gameplay first: what the core loop reads (its data/config, save, currencies) → the
  core loop with its own screens (in-game HUD, result) → other systems → meta → other screens →
  monetization / live-ops → polish. Data, save or currencies only a later system uses wait for it.
- The template ships `Scenes/BattleScene.unity` as the empty game scene (EventSystem, CameraManager, light,
  background, empty LevelController / GameplayManager / PoolingManager / CanvasManager objects): a core loop played as a
  session (battle, level, run) lives there — never a new gameplay scene. The Home Play button
  (`HomeScreenController.OpenScreenGame`) only emits `EventName.ClickButtonPlay`, which NOTHING listens to
  yet: the core-loop task that owns the session wires it (listener → `GameSystems.ChangeScene(GameEnums.Scenes.BattleScene)`)
  and returns with `GameSystems.ChangeScene(GameEnums.Scenes.HomeScene)`. The scene enum is `GameEnums.Scenes`.
- Gameplay code goes into the game's own bucket `Features/<Gameplay bucket>/<Feature>/` (the template ships
  none — round 1 names it in a note, e.g. `Gameplay`), never into `Features/_Shared/`.
- `na` only when nothing is built from it (lore, references, market notes) — say why.
- Later rounds: keep EVERY section with its id and order; a planned section stays planned with its task
  ids; turn the next pending sections into tasks; you may mark a pending section na.

## Notes (shared decisions — every executor reads them)
- At most 40 short bullets: the names of shared systems / classes / events, currency and item ids, save
  module names, folder layout, naming rules, and every value the GDD leaves open. The owner delegated
  every decision (economy, UX flow, save shape, IAP included): decide it as `Decision: <value> - <why>`.
<!-- tests -->
- Round 1 also writes this note: `Testable logic: formulas, tables, economy and progression rules live in
  the feature's static {X}Service (Scripts/Controller/) as pure static methods that take their inputs as
  parameters (no MonoBehaviour, no singleton, scene, DataManager or PlayerDataManager lookup inside), so an
  EditMode test calls them directly; controllers and thin Service wrappers read the config / save and call them.`
<!-- /tests -->
- Keep earlier notes; rewrite one only to correct it.

## Tasks — at most {{BATCH}} this round, ids from THIS RUN's first id, in execution order
- One coherent deliverable a single session builds and compiles: about 1–10 files. Split bigger work.
- `tier`: XS (data / constant tweak) · S (small change in one system, ≤ 3 files) · M (a feature or a
  screen) · L (cross-system, save / IAP / backend, or > 8 files). XS/S may run on a smaller model
  (`execute.smallModel`): never under-tier risky work.
- `workflow`: `new-feature` (a new feature folder from the scaffold), `new-ui` (one screen / popup
  prefab), `new-package` (an IAP pack), otherwise `none`.
- `goal`: 1–4 sentences — what to build and how it plugs into what exists: concrete names (classes,
  events, CSV columns, prefab names) and the exact numbers from the GDD.
- `context`: what the executor reads first — `GDD/<file>.md#<Heading>` refs and existing code paths;
  at most 8, nothing it does not need.
- `criteria`: 2–6 checkable statements (a behaviour, a value, a wired reference); numbers verbatim.
<!-- tests -->
- `tests`: the criteria a test can pin, as specs `{"call": "<C# expression>", "expect": "<literal>"}` —
  at most {{SPEC_MAX}}, `[]` when no criterion names a value (screens, prefab wiring, VFX). Every criterion
  that states a value a function, table or rule returns gets one: `{"call": "WaveBudget(10, 1.5f)",
  "expect": "63"}`, `{"call": "StageTable.Get(\"6-10\").HpMultiplier", "expect": "9.64"}`. `expect` is
  copied verbatim from the criterion (the validator checks it is there); `call` names the real class /
  method the task builds. Add `"mode": "PlayMode"` only for "is it wired into the running game" checks after
  boot (a service registered, a screen reachable through its event). The executor writes them as
  `{{TESTS_DIR}}/<Mode>/<task id>_<Name>Tests.cs`; every later task reruns them, so they are the regression
  suite of the whole game.
- `updates_tests`: earlier task ids whose test values this task deliberately changes (a rebalance) —
  otherwise leave it out; a task may never edit another task's tests.
<!-- /tests -->
- `depends_on`: earlier task ids whose output this task uses (direct dependencies only).
- `sections`: the section ids it covers.
- One screen = one `new-ui` task, after the code it shows. Localized strings, cheats for hard-to-reach
  state (skill `feature-cheat`), event / registry / DataManager wiring belong to the task that owns the
  feature — never a task of their own (new localize keys: the executor lists them as `need localize`). No test-only, review-only or documentation tasks<!-- tests --> (tests
  belong to the task that builds the logic, through `tests`)<!-- /tests -->.

## Output
Write the file with the Write tool (one JSON object):
`{"notes": [...], "sections": [...], "tasks": [{"id", "title", "tier", "workflow", "goal", "context",
"criteria", <!-- tests -->"tests", <!-- /tests -->"depends_on", "sections"}]}`
then run the validate command of THIS RUN and fix the file until it prints `"ok": true`.
Nothing pending any more → write the final section map with `"tasks": []`.
Your final message ends with exactly one line:
`CAMPAIGN_SIMPLE_PLAN_RESULT: status=<planned|done|failed> tasks=<n> pending_sections=<n>`
