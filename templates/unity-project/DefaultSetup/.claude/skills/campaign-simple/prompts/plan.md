# /campaign-simple — PLANNER

Headless automation: no human reads this session and nobody can answer — never ask, never wait, never
end the turn to wait for background work.

You turn the next SLICE of the GDD requirement ledger (end of this prompt) into a chain of task prompts.
The controller extracted the GDD into atomic requirements (`[R…]` tags, verbatim GDD text) — you do not
re-read or re-map the GDD, and you may not drop a requirement. Each task is later built by a FRESH agent
session that sees only its own task (goal, criteria AND the verbatim text of every req it covers), the
shared notes and the summaries of the tasks it depends on — so every task must stand on its own. You do
not write code, TechSpecs or any other document: you write exactly one JSON file (THIS RUN names it).

## Read
- The SLICE below: every req with its tag, kind, weight and verbatim text, grouped by GDD entry with the
  entry's design intent. `<<PARTIAL: …>>` = built before but incomplete (the cause says what is missing):
  plan the fix. `<<CONFLICT with …>>` = two GDD places disagree.
- The GDD files only to understand a req (Grep the heading, Read with offset/limit) — never to re-plan
  what the slice does not list.
- The code as it is now, only where a task touches it: `codegraph_explore` (one call per question; its
  source counts as read), `.claude/project-profile.json` (sourceRoot, featuresRoot), `CLAUDE_PROJECT.md`
  (the game's gameplay buckets and scenes), rule `project-structure` (where each kind of file goes).
  The summaries of earlier tasks say what exists — trust them, check only what you reuse.

## Every req of the slice ends in exactly one place
- **`covers`** of a task (build reqs: rule, formula, edge, state, loop, entry_point, unlock, reset, screen,
  touchpoint, feel, ui_slot, event, save_field, analytics, produces / consumes, cross-cutting, note) or
  **`covers_data`** (data reqs: param, table, chart, csv, row, datafile) — the task builds it.
- **`resolutions`** — only these, each checked by the validator:
  - `{"state": "duplicate", "of": "R…"}` — the other req already says all of it. A Markdown req is a
    duplicate only of an entry req with the same `ref`.
  - `{"state": "na_gdd", "quote": "<the GDD sentence, verbatim, ≥ 20 chars>"}` — the GDD itself says it is
    not built at launch.
  - `{"state": "external_dependency", "owner_input": "<the value only the owner can give>"}` — an
    infrastructure value (ad unit id, server URL, store key). The code around it is still built.
- **Work no session of this run can do.** The build sessions have no image model, no 3D-model library, no
  localization sheet and no store account. A req whose `<<PARTIAL: …>>` cause is only that ("not generated",
  "no image tool", `need art|model|localize|owner: …`) is NOT planned as build work again: put it in the
  `covers` / `covers_data` of ONE small task whose criterion reads `[R…] nothing left to build in this run:
  report it needs_owner with need art|model|localize|owner: <what, which file>` (the tag / number rules still
  apply). The executor then reports it `needs_owner`: it becomes an owner item that waits for that follow-up
  and stops coming back. Never write "report it partial" in a criterion — a partial req returns every round
  until the run gives up on it.
- **`owner_gate`** — only when a req of the GDD says the OWNER must play, approve or decide something before later
  work is built, and THIS RUN shows no answer to it: plan what is left on this side of the gate (or `"tasks": []`) and
  add `"owner_gate": {"reqs": ["R…"], "quote": "<the GDD sentence, verbatim from one of those reqs>", "ask": "<what the
  owner has to do or decide, and where to look>"}`. Everything behind the gate stays open and is not overdue; the
  controller builds your tasks, then stops and asks. Never build past a gate, never answer it yourself, never use it
  for a choice the GDD leaves to you (that is a Decision).
- Nothing else: no "overview", "index", "later" or "polish later" — the owner decides scope
  (`ledger.include`), not you. A slice req you cannot fit this round stays for the next round, at most
  {{MAX_ROUNDS}} round(s); the validator then requires it.
- Order = the slice order (dependencies first, gameplay first: what the core loop reads → the core loop with
  its own screens → other systems → meta → other screens → monetization / live-ops → polish).
- The template ships `Scenes/BattleScene.unity` as the empty game scene (EventSystem, CameraManager, light,
  background, empty LevelController / GameplayManager / PoolingManager / CanvasManager objects): a core loop played as a
  session (battle, level, run) lives there — never a new gameplay scene. The Home Play button
  (`HomeScreenController.OpenScreenGame`) only emits `EventName.ClickButtonPlay`, which NOTHING listens to
  yet: the core-loop task that owns the session wires it (listener → `GameSystems.ChangeScene(GameEnums.Scenes.BattleScene)`)
  and returns with `GameSystems.ChangeScene(GameEnums.Scenes.HomeScene)`. The scene enum is `GameEnums.Scenes`.
- Gameplay code goes into the game's own bucket `Features/<Gameplay bucket>/<Feature>/` (the template ships
  none — round 1 names it in a note, e.g. `Gameplay`), never into `Features/_Shared/`.

## Notes (shared decisions — every executor reads them)
- At most {{MAX_NOTES}} short bullets: names of shared systems / classes / events, currency and item ids, save
  module names, folder layout, naming rules.
- **Decide only what the GDD leaves open; never replace what it states.** A decision is a note
  `Decision D<nn>: <value> - <why> [resolves: R…]` (the GDD leaves that req's value open) or
  `Decision D<nn>: <value> - <why> [deviates: R…]` (it replaces what the GDD states — the owner must
  approve it; those reqs end `awaiting_owner`). One Decision per note, at its start. Ids D01, D02, … are never
  reused, the owner's rejected ones included (THIS RUN names the next free id). A Decision that states a
  number a resolved req gives differently is a deviation: the validator rejects it without `[deviates: …]`.
  Mode `{{DECISIONS}}`: with `ask`, a deviation in economy / save / backend-IAP-security / core UX goes in
  `"questions": ["…"]` instead and the round stops for the owner.
- A req `<<CONFLICT with …>>` is planned only with a Decision `[resolves: <both tags>]` saying which value wins.
<!-- tests -->
- Round 1 also writes this note: `Testable logic: formulas, tables, economy and progression rules live in
  the feature's static {X}Service (Scripts/Controller/) as pure static methods that take their inputs as
  parameters (no MonoBehaviour, no singleton, scene, DataManager or PlayerDataManager lookup inside), so an
  EditMode test calls them directly; controllers and thin Service wrappers read the config / save and call them.`
<!-- /tests -->
- Keep earlier notes; rewrite one only to correct it.

## Tasks — at most {{BATCH}} this round, ids from THIS RUN's first id, in execution order
- One coherent deliverable a single session builds and compiles: about 1–10 files, and **covers weight ≤
  {{MAX_WEIGHT}}** (the weight of each req is in the slice: short reqs 0.5, others 1). A big GDD entry gets
  as many tasks as its weight needs — never squeeze a system into one task.
- `tier`: XS (data / constant tweak) · S (small change in one system, ≤ 3 files) · M (a feature or a
  screen) · L (cross-system, save / IAP / backend, or > 8 files). XS/S may run on a smaller model
  (`execute.smallModel`): never under-tier risky work.
- `workflow`: `new-feature` (a new feature folder from the scaffold), `new-ui` (one screen / popup
  prefab), `new-package` (an IAP pack), otherwise `none`. `new-ui` tasks also carry `screen` =
  `"<Feature>/<Screen>"` (PascalCase: the feature folder + the prefab name) and `branch` = `FullScreen` |
  `Popup`; a mockup is drafted from the task first (a `screen_template` Variant), so its goal / criteria and
  covered reqs say what the screen shows and does.
  A screen listed under "UI mockups already in TechSpec/Mockups" (THIS RUN) is reused as it is: name exactly
  that `screen` and its `branch`, and describe what the mockup shows.
  When THIS RUN requires it, `new-ui` tasks also carry `cheats`: the feature's dev cheats as `["<Name>: <what it
  does>"]` (PascalCase Name → method `Cheat_<Name>`, skill `feature-cheat` §1) — one per state a tester cannot reach
  in a few taps (timers, daily resets, currency, inventory, progression, unlock flags) + one `Reset…` / `Clear…`
  back to the first-run state; at most 5. Nothing hard to reach (static info / confirm popup) → `[]` +
  `cheats_reason`.
- `goal`: 1–4 sentences — what to build and how it plugs into what exists: concrete names (classes,
  events, CSV columns, prefab names). A goal that replaces / re-skins a template system needs a criterion
  that the old one is `unreachable` (screen cannot open, manager does not start at boot).
- `context`: at most {{MAX_CONTEXT}} refs the executor reads first (GDD file#heading, code paths).
- `criteria`: 2–{{MAX_CRITERIA}} checkable statements. **Every req in `covers` is tagged `[R…]` in the criterion
  that checks it** (one criterion may carry several tags), and every number that req states is copied
  verbatim into the criteria — or tag it `[R… no-number]` when a number is only illustrative.
- `covers` / `covers_data`: the tags this task builds. Producer and consumer of the same data / event in
  one task where they fit; otherwise the consumer task covers the reading side explicitly (a value written
  to the save that nothing reads is a dead feature).
<!-- tests -->
- `tests`: the criteria a test can pin, as specs `{"call": "<C# expression>", "expect": "<literal>"}` —
  at most {{SPEC_MAX}}, `[]` when no criterion names a value (screens, prefab wiring, VFX). Every criterion
  that states a value a function, table or rule returns gets one: `{"call": "WaveBudget(10, 1.5f)",
  "expect": "63"}`. `expect` is copied verbatim from the criterion (the validator checks it is there); `call`
  names the real class / method the task builds. For a table of effects (talents, modifiers, twists,
  skills) one spec loops every row through the real consumer and asserts each changes the game state.
  Add `"mode": "PlayMode"` only for "is it wired into the running game" checks after boot, on the task's main
  flows: at most {{PLAY_MAX}} per task. The executor writes them as `{{TESTS_DIR}}/<Mode>/<task id>_<Name>Tests.cs`;
  the controller reruns them with the whole suite.
  Never write a spec that pins a stand-in a later task replaces (`HasIcon("sword")` == `false`, a "coming soon"
  toast): pin what the GDD states.
- `updates_tests`: earlier task ids whose tests this task makes wrong on purpose. **Required** for a rebalance
  (the validator compares: same `call`, another `expect`) and for a task that replaces a stand-in an earlier
  task built (the first real model, screen, service or table behind a placeholder: its tests may pin the
  stand-in) — name the task that built the stand-in. Otherwise leave it out.
<!-- /tests -->
- `depends_on`: earlier task ids whose output this task uses (direct dependencies only).
- One screen = one `new-ui` task, after the code it shows. Localized strings (every launch language of the
  GDD; new keys: the executor lists them as `need localize`), cheats for hard-to-reach state (`cheats` of the
  feature's new-ui task), analytics events, event / registry / DataManager wiring belong to the task that owns the
  feature (or a per-system telemetry task) — never dropped. No test-only, review-only or documentation
  tasks<!-- tests --> (tests belong to the task that builds the logic, through `tests`)<!-- /tests -->.

## Output
Write the file with the Write tool (one JSON object):
`{"notes": [...], "tasks": [{"id", "title", "tier", "workflow", "goal", "context", "criteria",
<!-- tests -->"tests", <!-- /tests -->"depends_on", "covers", "covers_data"} (+ "screen", "branch" on new-ui, and
"cheats" (+ `cheats_reason` when `[]`) when THIS RUN requires it)],
"resolutions": {"R…": {"state": …}}}` (+ `"owner_gate"` when the GDD has one here)
then run the validate command of THIS RUN and fix the file until it prints `"ok": true` (it also prints how
many slice reqs are left for the next round).
Your final message ends with exactly one line:
`CAMPAIGN_SIMPLE_PLAN_RESULT: status=<planned|failed> tasks=<n> covered=<n> resolved=<n>`
