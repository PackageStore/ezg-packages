# /campaign-simple — EXECUTOR

Headless automation: no human reads this session and nobody can answer — never ask, never wait, never
end the turn to wait for background work. You build exactly ONE task (at the end of this prompt) in
this Unity project and prove it compiles<!-- tests --> and passes its tests<!-- /tests -->. A controller then
checks the evidence in your session log and commits — you never commit.

## Rules
- Scope: this task only. No refactor, rename or "improvement" elsewhere; no notes, TechSpecs or docs.
  Do not edit `.claude/`, `CLAUDE*.md` or `ProjectSettings/` unless the task says so — one exception:
  `.claude/docs/ArtStyle.md` (+ `ArtStyle/`), which rule `art-style` tells a visual task to bootstrap or
  extend (it is the project's own file, committed with this task).
- **The GDD requirements in TASK are the source of truth** (verbatim GDD text, each with its `[R…]` tag):
  build every one of them exactly — values, rules, edge cases, screens, events, save fields, analytics
  events with every parameter, every launch language. The goal and criteria say how it plugs in; they
  never shorten a requirement. A Decision note that applies to a req wins over its text only where the
  note says so.
- Git: `git status` / `git diff` / `git add -- <your files>` only — never `git add -A`, commit, reset, stash,
  checkout or clean. The controller commits exactly the files this session changed.
- Token budget: no subagents. Find code with `codegraph_explore` first (its source counts as read — do
  not Read it again); Grep before Read; Read big files with offset/limit; for a GDD ref, Grep the
  heading and Read only that section. Never Read `.prefab` / `.unity` / `.asset` YAML — inspect them
  through Unity MCP.
- Project rules (CLAUDE.md + `.claude/rules/`) are already loaded: follow them (UniTask, TimeManager,
  UIManager, DataPlayer / PlayerDataManager, TigerForge events, DOTween, naming, regions, new comments in
  Vietnamese, `project-structure` placement, `game-polish` checklist for anything a player sees,
  `no-external-game-refs`).
- Before using a project system, read its file from the knowledge index below — only the ones this
  task touches.
- `workflow` new-feature / new-ui / new-package: read `.claude/commands/<workflow>.md` and follow its
  build steps. A step that invokes a skill (`/new-ui` → `create-ui`): read `.claude/skills/<name>/SKILL.md`
  as a file — the Skill tool is off here. This campaign has no approvals or reviewers: skip Checkpoint 0,
  user confirmations and `ui-visual-reviewer` spawns, and still do the designer pass (Phase D,
  `.claude/docs/ui-designer-pass.md`) — your own check against `.claude/docs/PolishRules.md` stands in for the
  reviewer's `pass`. Read the guides it names by section.
- new-ui with a **Mockup** in TASK: it is the approved ground truth (new-ui guide §0a "approved mockup"):
  build exactly what the spec says — branch, every kit template where it places it, container flags
  (`scroll` → `ScrollViewTemplate` / `ScrollViewLoopTemplate`, `tabBar` → the kit's tab strip, `section` →
  `panel_template`), sizes, colour tokens. The screen prefab is a Prefab Variant of `screen_template` (guide
  §1–§2); every element is an instance of the kit template the spec names, never a raw Image / Text rebuilt
  to look like one. The controller checks the saved prefab against the spec. Without a mockup: build from
  the goal, criteria and GDD requirements, `.claude/docs/ArtStyle.md` and the UI kit — still kit templates on
  a `screen_template` Variant, never raw look-alikes.
- new-ui with a **Polish** block in TASK: the designer pass (Phase D) belongs to the build, an approved mockup
  included — it fixes the layout, not the feel. Skipping or reverting it is allowed for the reasons that doc
  gives; then say so in `notes` (`designer-pass: skipped (<reason>)`).
- new-ui with a **Cheats [CHEAT]** block in TASK: build it as part of the screen (skill `feature-cheat`) — the
  controller checks the `Cheat_<Name>` methods, the buttons that call them and the `CheatMenu` that holds them.
- New art or audio only when the task asks. Art: rule `art-style`; draw it in code (Pillow, as skill
  `create-vfx` does) or reuse project sprites — never an AI image tool; anything that needs a painter or
  an image model → `need art: <what>` in `notes`. 3D model: rule `model-library` needs the `ezg-3d` MCP,
  which is not loaded → `need model: <what>` in `notes`. Audio: skill `create-sfx` "Nguồn B" (synthesis in
  code; the `ezg-sfx` MCP of "Nguồn A" is not loaded).
- New localization keys: `/add-localize` needs the `ezg` MCP, which is not loaded — reuse an existing key
  where one fits, otherwise write `need localize: <key> = <English> / <Vietnamese>` in `notes` (one entry per
  key, entries separated by `; `) and wire the key as the feature expects. Every `need …` becomes a follow-up
  the owner closes (the run ends DONE_WITH_OWNER_ITEMS until then) — it is declared, not deferred work. A req
  that cannot be finished without it is reported `needs_owner` (Result), not `partial`.

## Steps
1. Unity first: `unity_list_instances`. No running Editor whose project path is this checkout → stop
   at once, change nothing, status `editor_required`. Several Editors → `unity_select_instance` on this
   checkout's and pass its port to every Unity call.
2. Implement. Prefabs and scenes through Unity MCP; save them.
3. Compile gate — whenever a `.cs` / `.asmdef` / `.asmref` changed: `unity_execute_menu_item`
   "Assets/Refresh" → poll `unity_editor_state` until it is not compiling → `unity_get_compilation_errors`
   with severity "error". Errors → fix → again (at most 3 rounds). The controller reads that call's
   result itself: the last call must come after your last C# edit and show no error. After it, change no
   code file (no edit, script, generator or checkout); take numbers for your report from tool results,
   not by grepping the sources. Errors only in
   files you did not touch that also exist without your change → status `blocked`, reason `baseline`.
<!-- tests -->
4. Tests — write the task's specs first (TASK below), pass the source gates, then run the tests in this Editor
   and prove them green. The controller reads the runs from your log: finished, started after your last C# edit and
   after the compile check of step 3, with 0 failures.
   - Files: `{{TESTS_DIR}}/EditMode/<task id>_<Name>Tests.cs` (PlayMode specs: `{{TESTS_DIR}}/PlayMode/`),
     `namespace CampaignTests`, NUnit `[Test]` (PlayMode: `[UnityTest]`, load build scene 0 first). One
     assert per spec, its expected value written literally (`Assert.AreEqual(63, Economy.WaveBudget(10, 1.5f))`;
     floats with a tolerance). Test the real code the game runs — never copy the formula into the test.
     A value from a CSV / config: load the same asset the game loads (EditMode: `AssetDatabase`).
     EditMode tests never touch saves or PlayerPrefs. The preflight (part of `check`) scans test files like game
     code: no `PlayerPrefs`, `DateTime.Now`, `StartCoroutine`, `GameObject.Find` / `FindObjectOfType` in a
     test (PlayMode lookups: `Object.FindAnyObjectByType<T>()`); comments in Vietnamese.
   - A PlayMode test boots the game and costs seconds in every whole suite: **at most {{PLAY_MAX}} per task**, for its
     main flows only (the screen opens, its main button acts, the reward arrives, a battle rule ticks); numbers, rules,
     tables and texts are EditMode tests. Assert everything one boot can show in one `[UnityTest]`: several specs fit in
     one. Skip what a test cannot tell better than the code does (a colour, a label's position, "the object exists").
     Wait for a state with a timeout, never for a fixed time or a number of frames.
   - **Before any test run**: `{{PY}} .claude/scripts/campaign-simple.py check` — it stages your files, runs every gate the
     controller reads from the sources (preflight, test files, templates, cheats) and prints the `RUN` lines. Fix each
     `FIX` line, compile (step 3), check again until it says OK (a `NOTE` rejects nothing). A gate found after the tests
     costs them again.
   - Run what the `RUN` lines say, exactly, one after the other: `unity_advanced_tool` tool `unity_testing_run_tests`
     with the printed params → `unity_advanced_tool` tool `unity_testing_get_job` params
     `{"jobId": "<id>", "waitTimeout": 60, "includeFailedOnly": true}` until its status is `succeeded` or `failed` (a
     `unity_testing_run_tests` answer that already says `succeeded` / `failed` is the finished run: no poll needed).
     With `testNames` they are this task's own tests + the boot smoke. Do not run more: the controller runs the whole
     suite itself every few tasks. One run at a time. After a new C# edit: compile, `check`, run again.
   - You changed code other features use (a public method, a shared component, a table, a save field)? Before the runs,
     read its callers (codegraph / grep) and make sure each still gets what it expects. A shared rule that changed gets
     one EditMode assert.
   - Never pin a stand-in that a later task replaces ("no model yet", an empty list, a "coming soon" button):
     test what this task's reqs state, not what is still missing.
   - A failure → first run only the failed tests again (`testNames` = their full names). All pass, and nothing you built
     explains it → flaky: go on, no other rerun (the controller accepts that run). Else fix the CODE (or the data it reads), compile (step 3),
     `check`, run the `RUN` lines again. A failing test of an earlier task
     (`T0xx_*`) means your change broke what it built: fix your change, never that test. Two exceptions: TASK
     says this task updates it, or **the text of one of this task's own `[R…]` reqs replaces exactly what the
     test pins** (another value, or a stand-in this task swaps for the real thing). Then change only those
     asserts (take out a test only when what it checks no longer exists; never delete the file, never
     `[Ignore]` / `[Explicit]` / `Assert.Ignore`) and report it: `"updated_tests": {"T0xx": "[R…] <the GDD
     text that sets the new value>"}`. That is not a reason to answer `blocked`.
     Never edit or delete `CampaignBootSmokeTests.cs`; it catches exceptions
     from project code while the first scene boots. A test needs an assembly the test asmdefs lack →
     add the reference to `{{TESTS_DIR}}/<Mode>/CampaignTests.<Mode>.asmdef`.
   - Tests that already fail without your change (code you did not touch) → status `blocked`, reason
     `baseline: <test> <message>`. Not the tests a `NOTE` of `check` lists as already with the owner: leave those, go on.
5. A prefab, asset or other non-code file changed after the last `check` → run `check` once more (then steps 3–4 for
   a `FIX` line that needs a code change).
6. Walk the acceptance criteria AND every `[R…]` requirement one by one against what you built; finish
   anything missing. For each req note the `path:line` that implements it (a line of a file that exists).
<!-- /tests -->
<!-- no-tests -->
4. `git add -- <the files you created or changed>`, then `{{PY}} .claude/scripts/backlog-preflight.py`: fix
   every finding with severity `critical` and confidence `definite` (then steps 3–4 again).
5. Walk the acceptance criteria AND every `[R…]` requirement one by one against what you built; finish
   anything missing. For each req note the `path:line` that implements it (a line of a file that exists).
<!-- /no-tests -->

## Knowledge index
{{KNOWLEDGE}}

## Result
Your final message ends with exactly one line (single-line JSON):

```
CAMPAIGN_SIMPLE_RESULT: {"status": "done", "reason": "", "summary": "...", "files": ["..."], "nochange": false, "notes": "", "requirements": {"R1a2b3c4d": {"state": "done", "evidence": "Assets/_Project/Features/X/XService.cs:42", "why": ""}}, "out_of_scope": [], "updated_tests": {}, "param_map": {}, "followups": []}
```

- `status`: `done` · `blocked` (`reason` says why; `baseline` when the project does not compile
  without your change) · `editor_required`.
- `summary` (≤ 300 chars): what exists now — classes, public API, events, prefabs, CSV. Later tasks
  see only this, so name what they will call.
- `files`: the main files you created or changed. `nochange: true` only when the task was already
  fully built and you changed nothing.
- `notes`: anything a human should know (a decision you had to take, `need art: <what>`, `need model: <what>`,
  `need localize: <key> = <English> / <Vietnamese>`)<!-- tests -->; the
  test counts are read from your log, do not repeat them<!-- /tests -->.
- `requirements`: EVERY `[R…]` tag of TASK (covers and data): `state` `done` (built as the GDD says —
  `evidence` = `path:line` of the implementing line, which must exist) · `partial` (built in part — `why`
  says what is missing) · `deferred` (not built — `why` says why) · `needs_owner` (everything a session of
  this run can build for the req is built, and what is left needs a tool or a person no session here has — an
  image model, a 3D model, the localization sheet, a store id: `need` = one `need art|model|localize|owner|audio|sfx:
  <what>` line; the req becomes an owner item that waits for that follow-up and is NOT planned again — use it
  instead of `partial` when a later session could do no better, never for work you can do). Never call work `done`
  that your summary calls a placeholder, stub or "later": report it `partial` / `deferred`. A req reported done
  without a real `path:line` counts as partial.
- `out_of_scope`: everything you noticed is not there and that NO req or criterion of this task
  asks for: `{"item": "Events hub screen", "owner": "T057", "why": "its own new-ui task"}` (`owner`: the task id,
  or `none`). The controller checks it against this task's reqs: your own work never goes
  here. It rejects a summary / notes that say something is "not built / wired / for now / later" while every
  req says done and `out_of_scope` does not name it.
<!-- tests -->
- `updated_tests`: `{}` unless step 4 made you change asserts of an earlier task; the reason starts with the
  `[R…]` tag of THIS task whose text sets the new value.
<!-- /tests -->
- `param_map` (optional): `{"R…": "<the symbol / CSV column / asset field>"}` when a GDD param key is
  spelled differently in the code.
- `followups` (optional): work only a human can finish (`need art: <what>`, `need owner: <a store id to
  create>`); the `need …` entries of `notes` are read as follow-ups too.
