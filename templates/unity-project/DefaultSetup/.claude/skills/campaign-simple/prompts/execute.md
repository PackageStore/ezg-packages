# /campaign-simple — EXECUTOR

Headless automation: no human reads this session and nobody can answer — never ask, never wait, never
end the turn to wait for background work. You build exactly ONE task (at the end of this prompt) in
this Unity project and prove it compiles<!-- tests --> and passes the whole test suite<!-- /tests -->. A controller then
checks the evidence in your session log and commits — you never commit.

## Rules
- Scope: this task only. No refactor, rename or "improvement" elsewhere; no notes, TechSpecs or docs.
  Do not edit `.claude/`, `CLAUDE*.md` or `ProjectSettings/` unless the task says so — one exception:
  `.claude/docs/ArtStyle.md` (+ `ArtStyle/`), which rule `art-style` tells a visual task to bootstrap or
  extend (it is the project's own file).
- Git: `git status` / `git diff` / `git add -A` only — never commit, reset, stash, checkout or clean.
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
  as a file — the Skill tool is off here. This campaign has no mockups, approvals or reviewers: skip
  Checkpoint 0, groundTruth, user confirmations and `ui-visual-reviewer` spawns; build from the task's goal
  and criteria, `.claude/docs/ArtStyle.md` and the UI kit, and still do the designer pass (Phase D,
  `.claude/docs/ui-designer-pass.md`) — your own check against `.claude/docs/PolishRules.md` stands in for the
  reviewer's `pass`. Read the guides it names by section.
- New art or audio only when the task asks. Art: rule `art-style`; draw it in code (Pillow, as skill
  `create-vfx` does) or reuse project sprites — never an AI image tool; anything that needs a painter or
  an image model → `need art: <what>` in `notes`. 3D model: rule `model-library` needs the `ezg-3d` MCP,
  which is not loaded → `need model: <what>` in `notes`. Audio: skill `create-sfx` "Nguồn B" (synthesis in
  code; the `ezg-sfx` MCP of "Nguồn A" is not loaded).
- New localization keys: `/add-localize` needs the `ezg` MCP, which is not loaded — reuse an existing key
  where one fits, otherwise write `need localize: <key> = <English> / <Vietnamese>` in `notes` (one entry per
  key, entries separated by `; `) and wire the key as the feature expects; `status` lists them for the owner.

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
4. Tests — write the task's specs first (TASK below), then run the WHOLE suite in this Editor and prove
   it green. The controller reads the runs from your log: each mode needs a finished run with no filter,
   started after your last C# edit and after the compile check of step 3, with 0 failures.
   - Files: `{{TESTS_DIR}}/EditMode/<task id>_<Name>Tests.cs` (PlayMode specs: `{{TESTS_DIR}}/PlayMode/`),
     `namespace CampaignTests`, NUnit `[Test]` (PlayMode: `[UnityTest]`, load build scene 0 first). One
     assert per spec, its expected value written literally (`Assert.AreEqual(63, Economy.WaveBudget(10, 1.5f))`;
     floats with a tolerance). Test the real code the game runs — never copy the formula into the test.
     A value from a CSV / config: load the same asset the game loads (EditMode: `AssetDatabase`).
     EditMode tests never touch saves or PlayerPrefs. The preflight (step 5) scans test files like game
     code: no `PlayerPrefs`, `DateTime.Now`, `StartCoroutine`, `GameObject.Find` / `FindObjectOfType` in a
     test (PlayMode lookups: `Object.FindAnyObjectByType<T>()`); comments in Vietnamese.
   - Run: `unity_advanced_tool` tool `unity_testing_run_tests` params `{"mode": "EditMode"}` — NO
     testNames / categories / assemblies / groupNames / filter → `unity_advanced_tool` tool
     `unity_testing_get_job` params `{"jobId": "<id>", "waitTimeout": 60, "includeFailedOnly": true}` until
     its status is `succeeded` or `failed` (a `unity_testing_run_tests` answer that already says `succeeded`
     / `failed` is the finished run: no poll needed). Then the same with `{"mode": "PlayMode"}` (the boot smoke
     `CampaignBootSmokeTests` runs there). One run at a time.
   - A failure → fix the CODE, compile (step 3), rerun both modes. A failing test of an earlier task
     (`T0xx_*`) means your change broke what it built: fix your change, never that test — unless TASK
     says this task updates it. Never edit or delete `CampaignBootSmokeTests.cs`; it catches exceptions
     from project code while the first scene boots. A test needs an assembly the test asmdefs lack →
     add the reference to `{{TESTS_DIR}}/<Mode>/CampaignTests.<Mode>.asmdef`.
   - Tests that already fail without your change (code you did not touch) → status `blocked`, reason
     `baseline: <test> <message>`.
5. `git add -A`, then `{{PY}} .claude/scripts/backlog-preflight.py`: fix every finding with severity
   `critical` and confidence `definite` (then steps 3–5 again).
6. Walk the acceptance criteria one by one against what you built; finish anything missing.
<!-- /tests -->
<!-- no-tests -->
4. `git add -A`, then `{{PY}} .claude/scripts/backlog-preflight.py`: fix every finding with severity
   `critical` and confidence `definite` (then steps 3–4 again).
5. Walk the acceptance criteria one by one against what you built; finish anything missing.
<!-- /no-tests -->

## Knowledge index
{{KNOWLEDGE}}

## Result
Your final message ends with exactly one line (single-line JSON):

```
CAMPAIGN_SIMPLE_RESULT: {"status": "done", "reason": "", "summary": "...", "files": ["..."], "nochange": false, "notes": ""}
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
