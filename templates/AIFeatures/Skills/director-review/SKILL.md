---
name: director-review
description: >-
  Run a director or craft agent from the main loop in any repo that has
  `.claude/directors.mjs`: spawn `three-d-artist` (meshes), `animator` (clips),
  `ui-director` / `ui-artist` (UI), or `vfx-director` (VFX) for ONE pass on a
  task, or N passes with a fix between each only when the user or the repo's
  round rules ask for N; spawn the crew it asks for; act on its findings; log
  verdicts in the repo ledger; fold lessons. Use when the director-review hook
  says "<X> review due", when a report has a `CREW`, `ASK owner` or `COST`
  line, when the user says "3D artist", "mesh review", "review the mesh", "make
  the mesh", "animator", "review the animation", "UI director", "UI review",
  "VFX director", "VFX review", "review the VFX", "review N lần", "loop the
  review", or types `/director-review`, `/ui-review`, `/vfx-review`.
---

# Director review

The two 3D agents judge and build; the main loop fixes, spawns and logs. An agent never spawns another agent: it prints `CREW <agent>  scope: …  why: …` and the main loop spawns it. A question only the owner can settle (a whole-frame look, a key pick, a concept approval, a cost decision) comes back as an `ASK owner` or `COST` line.

## Parts

| Part | Where | Holds |
| --- | --- | --- |
| Agent | `.claude/agents/<director>.md` (`three-d-artist`, `animator`, `ui-director`, `ui-artist`, `vfx-director`) | generic role, one-pass flow, report format |
| Craft | `.claude/skills/game-<role>-craft/` (`game-mesh-craft`, `game-animation-craft`, `game-ui-craft`, `game-ui-art-craft`, `game-vfx-craft`) | generic lenses and reference studies |
| Config | `<repo>/.claude/directors.mjs` | `DIRECTORS` rows: `title`, `director`, `brief`, `ledger`, `paths`, `commands`, `tools` |
| Brief | `<repo>/.claude/skills/<brief>/` | the repo's pillars, lens checks, `## Evidence`, `## Gates`, `## Crew`, `## Routing`, `## Writes`, `## Never`, and `## Rounds` when the repo sets its own round rules |
| Ledger | `<repo>/<ledger>` | past verdicts, written by the main loop only |
| Lessons inbox | `<brief>/references/lessons.md` | lessons that wait for their home, written by the main loop only (§Lessons) |
| Profile | `<repo>/.claude/game-profile.md` | the game's value per axis with its source, written by the main loop only (skill `game-profile`) |
| Hook | `.claude/hooks/director-review.mjs` | marks touched scope, asks once per task for each due row (§Hook) |

No `.claude/directors.mjs` → the repo has no 3D agents set up yet. When the owner's words or a due spawn name one, run `director-setup` for that agent now, from what the repo shows, without asking, then spawn the pass. Never spawn an agent that has no brief.

Most spawns come from sessions that never load this skill, so a rule that must run without it lives where it is always read: the pass prompt lines and the blind brief in the hook's ask (§Hook); an agent's side of each rule in its agent file, whose description says when to spawn it; a repo's round rules in its `CLAUDE.md` and briefs. This skill is the detail behind them.

## Modes

The first line of a spawn prompt is `mode: <NAME>`. No mode line = `REVIEW`. Both agents also build, so their pass prompt writes `mode: REVIEW` out as its first line.

| Mode | What the spawn does |
| --- | --- |
| `REVIEW` (default) | one pass (§Pass) |
| `BUILD` | builds; the prompt says what to build, what is wrong or wanted, and the user's words |
| `DECIDE` | the agent that owns the lens answers each open proposal `YES: <the rule in one line>` or `NO: <why>`, ends with `VERDICT: DONE` |

## How many passes

A pass is one review spawn of an agent on finished work and its proof. Default: **one** pass per task per agent. Never add a pass on your own.

A task ends at the owner's next prompt or at a commit made by the main loop. At either, a row that was asked or reviewed starts clean, and a row that was touched and not asked yet stays due. A task notification, a message from another session and a subagent's hand-back are not boundaries. Within a task a row is asked once, and a reviewed row is not asked again. A pass that runs after a boundary on work from before it closes that work: what the row touches after that pass is asked once more.

| Spawn | Is it the one pass? |
| --- | --- |
| The row's review, asked by the hook or spawned before it asks | Yes. |
| A `CREW <agent>` spawn of the other 3D agent | Yes, that agent's (step 6). |
| The same pass again after `BRIEF: none`, `NOT READY` or `PROOF GAP` | No: it finishes a pass that could not judge (step 6). |
| The confirm read | No: one per `PASS`, part of that pass (§Confirm read). |
| A stage review | Yes, one per stage: each stage ends in a commit, so it is a task of its own (§Small steps). |
| `mode: BUILD` | No. One `REVIEW` pass on what it built follows, a new spawn of the same agent, and that is the pass. |
| `mode: DECIDE` | No. |
| A pass the user calls by hand | Every pass they ask for, any scope. |

A key pick or a concept approval is never a spawn: it is the owner's, asked with an `ASK owner` line (step 6).

- More than one pass: N comes from the user's words in this task ("review 3 lần", "loop until clean, max 5", "N passes"), else from the repo's round rules. Never raise it, never carry a user's N to the next task. "Until clean" with no N: cap 3, say so in the first report line.
- Repo round rules win over this section: the repo's `CLAUDE.md` or the brief's `## Rounds` sets the number of passes, whether a fix is reviewed again and whether a confirm read runs. The user's words in the task win over both.
- Stop early on `VERDICT: PASS` with no new `IMPROVE` the user asked you to apply, after the confirm read.
- After the last pass nothing reviews a fix. The main loop proves it with the measures and gates of brief §Evidence, and says in its reply that no agent read the fixed result.

## Pass

1. Row: get `.claude/directors.mjs` (with CodeGraph in a repo that has `.codegraph/`: query `.claude/directors.mjs`, `maxFiles: 1`), take the agent's `brief` and `ledger`. Load the brief skill yourself: its `## Evidence`, `## Crew`, `## Routing` and `## Rounds` drive the scope, the crew spawns, the fix list and the pass count.
2. Scope: what this task touched in that row. Take the full list from the hook: its ask at Stop shows the first 8 entries of a row and ends with the command that prints all of them (`node .claude/hooks/director-review.mjs scope <session id>`). No entry → `git diff --name-only <the commit the task started at>` plus untracked. Both hold before and after a commit, so a pass may run on either side of one. Add what brief §Evidence says reaches those files (shots, moments, clips, units). "Whole game" only when the user said so. A pass on any part of a unit carries the full frame of the scene it stands in at device size, and a defect the agent sees outside the named scope is a finding.
3. Evidence setup per brief §Evidence (dev server, port, capture prereqs, the engine editor). Never kill a dev server you did not start.
4. Spawn only after the work this pass judges is done and its proof exists. Never tell an agent to wait, poll or sleep on other agents, a workflow or a task file: the main loop waits (a workflow returns, a background agent notifies). Each line stands on its own line; a line with nothing to carry is left out:

```
Agent(subagent_type: "<three-d-artist | animator>", description: "<Title> review pass k/N", prompt: "mode: REVIEW
pass k/N
scope: <files, families, units, clips, moments, ids>
ask: <the user's words that set the task, verbatim>
port: <dev server port, if the brief needs one>
frames: <the fixed evidence set, §Same evidence every pass>
measures: <each check from §Measure before the eye: name, number, limit, pass|fail>
decisions: <path of the subject's decision log, §Decision log>
open: <the previous pass's BLOCK and MAJOR lines as printed, or the path of its note; pass k > 1>
refs: <the approved concept, the owner's reference images or clips, §References>")
```

   The prompt follows §Blind brief.
5. Before you wait on an agent that runs in the background, arm a wake-up 15 minutes out (a Monitor or a scheduled wake-up) that looks at the agent's last tool call (the newest entry of its transcript or output file). No tool call for 15 min → it is stuck, not working: stop it (TaskStop) and resume it at once with SendMessage, telling it where it stopped. It is working → arm the next wake-up.
6. Read the report. Paste the `VERDICT` line and every `BLOCK` / `MAJOR` line to the user as printed, then act on each of these lines:

| Report line | Main loop |
| --- | --- |
| `BRIEF: none` with `VERDICT: FAIL (no brief)` | Run `director-setup` for that agent now, from what the repo shows, without asking; then spawn the same pass again. The agent judged nothing. |
| `NOT READY <what is missing>` | Supply it, spawn the same pass again. Not a second pass. |
| `PROOF GAP <moment>  capture: <segment and frames>` | Capture what it names per brief §Evidence, then spawn the same pass on the gap only. Not a second pass. A verdict beside an open gap is written `VERDICT: <word> (gap: <n>)`, after the counts when it has them (`FAIL (<n> BLOCK, <n> MAJOR) (gap: <n>)`), and is not final for those moments. |
| `VERDICT: PENDING (<checks>)` (BUILD) | Run its `ENGINE:` or `EDITOR:` steps and the gates when the editor or tool they need is free, and spawn the `CREW` line it carries. `PENDING (key pick)` or `PENDING (owner pick)` waits for the owner (`ASK owner` row). Then one `REVIEW` pass judges the proof. |
| `VERDICT: BLOCKED (<what is missing>)` (BUILD) | Supply it (the approved concept, the owner reference, the references), then send the same spawn again. What only the owner can give (a concept approval, a reference that does not open) is listed for the owner. |
| `ASK owner <question>` | List it for the owner as printed, with the file it names as a link. The owner's answer goes to the decision log (§Decision log); a key pick or a concept approval then lets the same `BUILD` spawn go on. |
| `COST <numbers>  why: …` | List it for the owner as printed. The cost triggers stay in force: a crowd mesh or a cap near waits for the owner's word before it ships wider. |
| `LEARNED …` | The inbox at once (§Lessons). |
| `PROFILE …` | `.claude/game-profile.md` at once (`game-profile` §The repo file): `PROFILE <axis>=<value> source: …` sets the axis, `PROFILE none` creates the file from the repo facts, `PROFILE? <axis>` is set when the owner's words or the repo settle it and listed in your reply when they do not. |
| `CREW <agent>` | Spawn the other 3D agent on the scope given (`three-d-artist` for a mesh, rig, skin or socket change; `animator` for clips a mesh or rig change reaches), unless that agent already passed in this task: then list the line for the owner with its scope. Repo crew agents per brief §Crew. Their findings join the fix list. |
| `PROPOSAL` | The `DECIDE` spawn (§Acting on findings). |

A report that ends with no verdict of its mode, or with an open gap line, is not the pass.

## Blind brief

The session that built a thing sees what it meant to build, and so does an agent told what was meant. Each review pass is a new spawn, and its prompt carries only:

- the lines of step 4, and the lines `CLAUDE.md` asks of every subagent brief;
- from pass 2 on, what the previous pass left open: its `BLOCK` / `MAJOR` lines as printed (`open:`), or the path of its note when that agent writes one.

It never carries: the builder's intent or plan, what was changed or fixed ("<part> is now longer"), "should pass now", the build log, your own verdict, or a hint at which defect to look for. The agent judges what is in the evidence.

## Decision log

Every subject under review (a mesh, a set of meshes, a rig, a clip) has one decision log: the path brief §Evidence names, or `<repo>/.claude/decisions/<subject>.md` when it names none.

- Each time the owner approves, rejects or corrects anything on that subject, append one line at once: `- <date>  <APPROVE|REJECT|CHANGE>  <part>: "<owner's words, verbatim>"`.
- A later owner line wins over an earlier one and over the concept, the refs and the brief. The agents read the log first, in `BUILD` too: an owner-made change is never a finding.
- Pillars are the one exception. A pillar is the owner's. A request that breaks a pillar is reported as breaking it, also when the owner asked for it; the owner's next line decides, and when he changes the pillar the main loop rewrites it with his words. Never an automatic accept, never a silent reject.
- Every pass prompt carries `decisions: <path>`. No log yet → create it with the owner's words that set the task.

## Same evidence every pass

Passes on one subject compare only when they see the same thing.

- Pass 1 fixes the evidence set: cameras or views, screen sizes, frame numbers, clip segments, seed. Write it at the top of the decision log. Every later pass captures that same set, same names, same sizes. A view is added only when a finding needs it, and then stays.
- The main loop captures the set and hands it over as `frames:`. The agent judges that set and captures only a view the set lacks.
- Each pass gets the current capture beside the previous pass's (or the last owner-approved one) at the same camera, labelled BEFORE / AFTER.
- A mesh, model or look change also gets a clay copy of each view: every material replaced by one flat light grey, no textures. Paint hides parts out of place; the clay shows assembly, alignment and floating parts.
- The agents judge change against the last accepted state: is each `open` finding fixed, and did anything the owner approved get worse. A score alone does not pass or fail anything.

## Small steps

A thing built in one go comes out roughly right everywhere and every part needs another pass. The owner gives the whole brief; the builder splits it into parts itself (mesh: `game-mesh-craft` §Parts first; clip: the key sheet first), builds and checks each part alone, then assembles.

- Before the first `BUILD` spawn, write what "done" means in the decision log: the owner's words, the numbers (size, ratio, count, frames), the views it must pass in.
- Many parts or a set of units: one `BUILD` spawn per stage (shared parts, then one assembled unit, then the rest from the same parts). Each stage is reviewed (§Pass, §Confirm read) and committed before the next. A later stage never reopens an approved part without an owner line in the decision log.
- A note on one part changes that part only. Diff the rest against the last approved build and show it untouched.

## Measure before the eye

What a script can measure is measured, and the numbers go in the pass prompt beside the frames, so the agent does not guess them from pixels.

- Owner rule, every game: nothing is judged without a scale anchor. Size and proportion are always measured against something already in the game, or at least the silhouette of a known thing, chosen for the game's scope: the thing the player controls, or an approved thing of the same family. The anchor stands in the frames beside the new thing at the same camera and scale, and its numbers (height, footprint, on-screen px) go in `measures:` as ratios to it. Brief §Evidence names the anchors per family; none named → pick the nearest approved thing and write it in the decision log, then keep it for every pass.
- Every pass runs the checks the subject allows, from brief §Evidence: silhouette against the approved concept or ref at its camera (overlap score, outline per height band), sizes and ratios against the decision log, part bounds on their axis, floating or intersecting parts, a probe of the player's size through every passage the player must fit, budget numbers against the family budget, and for a clip the contact key against its event frame, foot slide and parts through the body or the floor.
- A brief with no command for a check the subject needs: write the script in the repo, name it in brief §Evidence, then use it.
- A failed measure is a `BLOCK` with no eye needed. A passing measure never passes the pass alone: the agent still judges the frames.

## Confirm read and change of approach

- A review pass (frames, meshes, clips) that returns `PASS` with no gap left open is not shown to the owner yet. Spawn one more new agent of the same type on the same evidence, same blind brief, no mention of the first read. Both clean → show the owner. The second one finds a `BLOCK` or `MAJOR` → the pass is a `FAIL`: fix it (§Acting on findings). One confirm read per `PASS`, never a second one on the same pass; the fix it asks for is read again only by the next pass, when N has one left.
- The same defect (same part, same problem) comes back as `BLOCK` or `MAJOR` in 3 passes in a row → stop patching it. Tell the user, and have the fix owner rebuild that part another way (another method, another shape, another tool). Log it in the ledger with the fingerprint.

## References

A new mesh, a new clip, or a change that adds or reshapes parts or key poses is built and judged from its references.

- Before you spawn a `BUILD` for such work, collect its reference set. The owner's images and clips come first and win over every other reference and every direction doc. Then the approved concept (`game-mesh-craft` §Parts first; for a clip, the owner reference or the approved key sheet), then the brief's reference games when it names them. Your own render, a text description or a stock asset preview is never a reference.
- Save the images in the folder brief §Evidence names for references, each file named after its source. A reference game is named only where a source is cited: those file names and the brief's reference list. Never in game text, in a generator prompt, in a doc that describes the game's own look, or in a user-level file.
- Every `BUILD` and `REVIEW` prompt on such work carries its own line `refs: <image or clip paths or URLs>`; separate paths with commas. No approved concept when brief §Pillars asks for one → nothing is built: list an `ASK owner` line for the concept.
- Work that changes no form (a value, a material swap, a re-bake, a re-import of an approved mesh, a doc) carries no `refs:` line.

## Acting on findings

- One pass: fix every `BLOCK` the task caused. `MAJOR`: fix when inside the task's scope, else list it. `MINOR`, `IMPROVE`: list, never build unasked.
- `PROPOSAL`: the agent that owns the lens decides it, not the owner. After the last pass, spawn that agent once with `mode: DECIDE`, the open proposals as printed and the decision log path. Write each yes into its home in place (§Lessons) and drop each no. Only a proposal that changes a pillar or an owner-set line goes to the owner, listed in your reply.
- A finding that ends with `owner: the owner decides` (a request that breaks a pillar, §Decision log), an `ASK owner` line and a `COST` line are listed for the owner as printed: never settled on your own, never dropped.
- N passes: between passes fix `BLOCK` + `MAJOR` through their owner, then spawn the next pass (§Blind brief). `IMPROVE` only when the user asked to make it better or named it.
- Owner: brief §Routing. A gate too loose or too strict → the gate or its data row, never the code around it.
- `LOOK` lines go to the user as markdown links to the files in your reply (`![<what to check>](<absolute path>)`), after you opened each file. Nothing ships on Claude's eye.
- Close what the pass opened: dev servers you started, browser tabs, viewport emulation, engine editors, Blender, keys you seeded (brief §Evidence lists repo ones).

## After the last pass

Before the final report of a task, in this order. None of it waits for the owner: the owner's words are the approval.

1. The owner's words. Every approval, rejection or correction the owner gave in this task goes to its home: the decision log line with the words, word for word (§Decision log), the only place the words are written; the rule it sets, in place, as plain rule text ending with `(owner <date>: <decision log path>)`, never a copy of the words (§Lessons); the profile axis it settles (`game-profile` §The repo file).
2. Open `PROPOSAL` lines: the `DECIDE` spawn (§Acting on findings).
3. Fold what this task put in the inbox (§Lessons). `lessons.mjs check` shows what is left. A backlog from before this task (`check` prints `FOLD` or `LEGACY`) is folded without asking, a part in each task: after this task's own lines, the oldest 30 lines of the brief whose row this task reviewed. Say in the reply how many lines each brief still holds.
4. Ledger lines (§Ledger).
5. In the reply, one line per thing written: the file and the line. The owner overrules any of them with one sentence; the later owner line wins.

## Ledger

History: one line per finding that changed a file or a rule, in the row's `ledger`.

```
- <date>  <verdict|finding>  <fingerprint>  <what>  →  <file changed>
```

- The fingerprint is `<part>-<problem>` in fixed lowercase words joined by hyphens (`wheel-arch-gap`), with no task name and no round number. A lesson on that defect carries the same key (§Lessons).
- Same fingerprint already there → the old fix failed. Fix the fix, never add a second rule. Third time → §Confirm read and change of approach.
- `<verdict|finding>` is the verdict word the agent printed (its report template lists the words of each mode) or the severity of the finding (`BLOCK`, `MAJOR`, `MINOR`, `PROPOSAL`), never a word of your own.
- The line goes into the ledger of the row whose agent found the defect: a `REVIEW` finding into that agent's row; a `BUILD` defect only when the builder's own check found it (the authoring check, a failed gate). A `BUILD` spawn that changed files with no defect behind it logs nothing.
- A pass reads the ledger by scope: the lines whose fingerprint names a part in its scope, not the whole file.

## Lessons

A lesson is what a later pass would get wrong without it. Each one has one home and is edited in place: rewrite the line that covers the same part and problem, delete what is now false, never add a second line beside it. Three kinds, three homes:

- **Rule** (a choice for this game: a look, a feel, a size, a value): its lens, in the brief `SKILL.md` §Lenses or in the direction doc brief §Writes names. One line per part and problem. A line the owner set ends with `(owner <date>: <decision log path>)`, a pointer to his line in the decision log, never a copy of his words; only a later owner line in that log changes it.
- **Method** (how to capture, measure or prove a thing in this repo): brief §Evidence, as the current how-to.
- **Incident** (what happened in one task: frames, numbers, round results): the review note or the ledger. Never a lesson.

The brief's `references/lessons.md` is the inbox, not a home: lines that wait. One `## <lens>` section per lens, one line per key, the key being the ledger fingerprint of the part and problem:

```
- <key>  <lesson>  → rule|method
```

- **One writer.** The agents print `LEARNED <lens> <key>: <lesson> → rule|method` (or `LEARNED none`) and edit no lesson file. The main loop writes the lines at once: `node .claude/skills/director-review/scripts/lessons.mjs take <brief>/references/lessons.md` with the report on stdin. A key already there is rewritten, not added. It prints each `LEARNED` line it could not read and exits 1: correct the line and run it again.
- **Fold** (§After the last pass): move every inbox line to its home, in place, and delete it from the inbox. A rule that would change a pillar or an owner-set line waits for the owner; every other line needs no approval. An empty inbox is the normal state.
- **Read by lens.** A pass reads the lens sections and the inbox sections its scope touches, never whole files.
- **Check.** `node .claude/skills/director-review/scripts/lessons.mjs check [repo]` lists each inbox (a lens over 12 lines, a line with no key, a key twice, a line over 400 characters) and the profile (axes still `unknown`, values with no source). Exit 1 = a fold or a fix is due. After a merge of two branches: keep both sides of an inbox, then `lessons.mjs dedupe <file>`. Tests: `node --test .claude/skills/director-review/scripts/lessons.test.mjs`.
- An owner rule or correction given in a repo session is a repo rule, also when it reads generic: it goes straight to its home with the owner's words, with no inbox and no approval (§After the last pass).
- A lesson the owner overruled → delete it, log the verdict in the ledger.
- Research (URL + verified Y/N) goes to the brief's `references/sources.md`, its takeaway to the brief's reference or takeaway file. Engine, browser, harness and shell facts are the repo's stack: brief §Evidence.

User-level files (`~/.claude`: agents, craft skills, this skill, hooks) are shared by every repo and never name one: no repo name, folder, game, reference game, worktree or session, in any line, example or commit message. An example there uses placeholders (`<part>`, `<the owner's words>`).

- User-level craft files take nothing from a repo session but a tool fact: a Blender fact goes to `game-mesh-craft` `references/blender-5.2.md` or `blender-5.2-api.md` (probe or docs, with date), an AI tool fact to `game-mesh-craft` `references/tools.md`. A lesson stays in its repo, also when it reads generic: one repo cannot prove it is general.
- Otherwise a craft file changes only in a session opened in `~/.claude`, or when the owner says in that message that a rule is for every repo. Then the rule goes in place into a craft `SKILL.md` lens, an agent or this skill, in the same task, and each repo copy is cut down to its repo facts plus a pointer to that home.

## Hook

`.claude/hooks/director-review.mjs` (user settings: `UserPromptSubmit` reset, `PostToolUse` mark, `Stop` stop). It reads `DIRECTORS` from `<repo>/.claude/directors.mjs`; no file = no-op, and a file that does not load is reported once at Stop, with no review asked until it loads. What each row touched in the task: `node .claude/hooks/director-review.mjs scope <session id>`.

- **Touch.** A row's `paths` (repo-relative regexes, matched on Edit and Write only), `commands` (Bash regexes) and `tools` (`{ name, field?, match? }` regexes on MCP calls) mark the task. A file that a tool, an import, a bake or a script writes needs a `commands` or `tools` regex. Files under `.claude/` never count, except a worktree of the repo under `.claude/worktrees/<name>/`, whose files count as the repo's own. Rows with empty triggers never fire.
- **Ask.** At Stop it blocks once per task for each due row (the task boundary: §How many passes), but not while a subagent or a workflow of the session still runs: the ask then comes at the first Stop after they end. The ask lists what the row touched and carries the prompt lines of step 4, the blind-brief rule and the confirm read, so a session that has not loaded this skill still spawns the pass right. A row touched again after a pass that closed earlier work is asked once more, and the ask says that fixes of that pass's findings need no new pass.
- **Review.** A spawn of the row's agent (bare or `plugin:` prefixed) counts as that row's review, unless the start of its prompt holds `mode: BUILD` or `mode: DECIDE`, or begins with one of those words or `DECISION`, or says `not a review`. A spawn made by a subagent never counts. A `Workflow` call whose script names `agentType: "<agent>"` counts, unless the script holds one of those mode lines; a plan executor that a plan runner starts from a plan's `agent` field does not, because it builds or writes.
