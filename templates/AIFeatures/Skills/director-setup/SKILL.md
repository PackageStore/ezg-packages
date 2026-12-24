---
name: director-setup
description: >-
  Give a repo the 3D director system: write `.claude/directors.mjs` (one row
  per 3D agent with its brief, ledger and trigger regexes) and one brief skill
  per agent in `.claude/skills/<brief>/` that adapts the generic 3D agents to
  this repo. Use when a 3D agent reports `BRIEF: none` (run it at once for
  that agent, it asks nothing then), when `director-review` finds no
  `.claude/directors.mjs`, when the user says "set up the directors", "add a
  3D artist to this repo", "add an animator to this repo", "bring the
  director system here", "director setup", or types `/director-setup`. Also
  use to add one 3D agent to a repo that has the other, and to re-check the
  trigger rows of a repo that has them.
---

# Director setup

The generic 3D agents live at user level (`.claude/agents/`, `.claude/skills/game-mesh-craft/`, `.claude/skills/game-animation-craft/`, `.claude/skills/director-review/`, `.claude/hooks/director-review.mjs`). A repo only adds data: one config file and one brief per agent. Never copy an agent or a craft skill into a repo; a repo agent with the same name would shadow the generic one.

## Agents

| director | role | craft skill | default brief | default ledger |
| --- | --- | --- | --- | --- |
| `three-d-artist` | every 3D mesh, rig and bake script; BUILD + REVIEW | `game-mesh-craft` | `mesh-craft` | `.claude/mesh-ledger.md` |
| `animator` | key poses, clips, contact keys, clip choice; BUILD + REVIEW | `game-animation-craft` | `animation` | `.claude/anim-ledger.md` |
| `ui-director` | screens, HUD, text, focus, prompts; REVIEW + BLOCKOUT | `game-ui-craft` | `ui-direction` | `.claude/ui-ledger.md` |
| `ui-artist` | builds screens, components and UI art; BUILD + BLOCKOUT | `game-ui-art-craft` | `ui-artist` | `.claude/ui-art-ledger.md` |
| `vfx-director` | VFX material craft, shader/particle motion, zero-stall, layering, edge hygiene + built-in mobile VFX production core (recipes, shaders, capture/measure) | `game-vfx-craft` | `vfx-direction` | `.claude/vfx-ledger.md` |

Pick the agents the repo needs: a repo with meshes and no clips takes only `three-d-artist`.

## Three ways in

- **A row or a brief is missing** (an agent printed `BRIEF: none`; a skill needs a brief section that is not there; `director-review` found no `.claude/directors.mjs` for an agent the owner's words name). Run now, for that agent only, and ask nothing: the row, the brief and its ledger come from what the repo shows (step 1). A fact the repo does not show is written `none yet`. List the `none yet` lines in your reply and spawn the same pass again. The owner's words in later tasks fill them.
- **The owner asks for setup** (a new repo, a new agent). Pick the agents with the owner, then ask one batch for what the repo does not show (step 2).
- **The repo already has its rows.** Run §Re-check: when the owner asks, after an agent is added, and when a change that a 3D agent should have seen ended with no review asked.

## Steps

1. Read the repo: `CLAUDE.md`, folder layout, model, rig and clip folders, bake and export scripts, scripts in `package.json` (or the build tool), existing review skills, gates, ledgers, decision logs and round rules.
2. Facts, from the repo first. When the owner asked for setup, ask one batch for what it does not show: which agents; the game's look and reference bar; platforms and screen sizes; how a player-view frame or number is captured; the measure commands and the scale anchor per family; where the decision logs live; locked decisions to write as pillars; the repo's own round rules, when it has them; the build pipeline (source files, the bake or clip build command per family, the budget per family). Unknown → write `none yet` in the brief, never guess. The game profile is not asked for (step 5).
3. Write `.claude/directors.mjs` from `templates/directors.mjs`, one row per agent.
   - `paths` match the repo-relative files that carry the agent's lens: for `three-d-artist` the meshes, rigs, bake scripts, mesh data rows and the mesh runtime code; for `animator` the clips, the clip source and the code that picks or plays a clip. Not only one data file. They fire on Edit and Write only.
   - A file that a tool, an import or a script writes (a baked mesh, an exported clip, an engine-written asset) never fires through `paths`: give the row a `commands` regex (the Bash command that writes it, for example the headless Blender run) or a `tools` regex (the MCP call that writes it).
   - A tool that also reads (an eval or run tool of an engine bridge) gets `field` and `match` for its writing calls: a name-only entry for it marks a review on every read.
   - A row with empty arrays never fires the hook.
4. Write each brief from `templates/brief.md`, one dir per brief, `SKILL.md` plus a `references/lessons.md` that holds only its title and the inbox line (`director-review` §Lessons). Every section filled, `none yet`, or dropped where the template says so.
5. Create each ledger with a one-line title. Write `.claude/game-profile.md` (`game-profile` §The repo file) from what the repo and the owner's words already show: each value with its source, every other axis `unknown`. Ask nothing for it; it grows as passes run. A repo that has its rows and no profile file: run this step alone.
6. Check:
   - `node -e "import('./.claude/directors.mjs').then(m=>console.log(m.DIRECTORS.map(r=>r.director)))"` prints the rows, and every `brief` has a `SKILL.md`.
   - No repo agent has the `name:` of a user-level agent (a repo agent hides the generic one). This lists the hits in every `.claude/agents` folder of the repo; no output is the pass:
     ```bash
     names=$(sed -n 's/^name: *//p' .claude/agents/*.md | paste -sd'|' -)
     find . -type d -path '*/.claude/agents' -not -path '*/node_modules/*' -print0 | xargs -0 grep -rlE --include='*.md' "^name: *($names) *$"
     ```
     On a hit, move its repo facts into the brief and delete the repo agent.
7. The hook is already global. Nothing to add to repo settings. A repo that had its own copy of the director hook drops it from its settings.

## Re-check

Rows drift: files are added, and the code that carries a mesh or a clip sits outside every row's `paths`, so the hook never asks. The ledger shows it: it cites the files that past findings changed.

```bash
node .claude/skills/director-setup/scripts/recheck.mjs [repo]
```

It prints, per row, the tracked files its ledger cites that no `paths` regex of that row matches (exit 1 when there are any; a row with no triggers is skipped). Sort each line, and change the row at once, without asking:

- The file carries the agent's lens (it builds, bakes, rigs, poses or plays what the agent judges) → add a `paths` regex for its folder or name pattern, wide enough for the files that will come next.
- A tool, an import or a script writes it → a `commands` or `tools` regex (step 3), not a path.
- It is the other row's file, or only the place where a fix landed (shared code, a doc, a test) → leave it out.

Then run the step 6 check, and say in your reply which regexes you added. Tests: `node --test .claude/skills/director-setup/scripts/recheck.test.mjs`.

## Rules

- Setup writes only into the repo. Lessons follow `director-review` §Lessons: a rule goes into its brief lens, a method into brief §Evidence, and `references/lessons.md` is only the inbox. Research and reference studies go to the brief too.
- User-level craft files take nothing from a repo session; a lesson stays in its repo (`director-review` §Lessons). A craft file changes only in a session opened in `~/.claude`, or when the owner says in that message that a rule is for every repo, and then it goes into a craft `SKILL.md` lens, an agent or `director-review`. The one tool fact that leaves a repo is a Blender one: `game-mesh-craft` `references/blender-5.2.md`.
- A reference game is named only where a source is cited: the brief's reference list and the file names in the reference image folder (`director-review` §References).
- The brief wins over craft. Pillars are the owner's locked decisions: only the owner's words change one, and the ledger logs it. A request that breaks a pillar is reported as breaking it, also when the owner asked for it; his next line decides (`director-review` §Decision log).
- Keep the repo's own house rules (comments, tone, naming) in what you write.
