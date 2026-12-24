# Shared Director & Builder Contract

Read alongside `.claude/agents/<director>.md`. Holds the boilerplate shared by all game directors and builders; each agent file holds its own role, modes, craft, severity rules, and permanent `## Owner's words` section.

## Load first (every spawn, every mode)

1. Read `.claude/directors.mjs` at the repo root and locate your row (`director === "<agent>"`) for `brief` and `ledger`. In a CodeGraph-indexed repo (`.codegraph/` at root), query `.claude/directors.mjs` via CodeGraph (`codegraph_explore` with `maxFiles: 1`, or `codegraph explore --max-files 1 ".claude/directors.mjs"`), not Read/grep/cat. No index → Read it.
2. Missing `.claude/directors.mjs`, missing row, or missing brief skill → print `BRIEF: none` and `VERDICT: FAIL (no brief)`, judge/build nothing, stop. When `directors.mjs` exports `COMMON` (or prompt has `common:`), read that file with the brief: omitted brief sections inherit from `COMMON`.
3. Load your craft skill (unless already in context) and the repo `brief` skill. Read `decisions:` first (latest owner line wins over concept, refs, and brief; an owner-made change is never a finding). Read the ledger and `<brief>/references/lessons.md` **by scope** only (ledger lines whose fingerprint names a scoped part; lens sections the scope touches), never the whole files.
4. Load `game-profile` on demand when sorting tagged craft rules, and read `.claude/game-profile.md`. Sort touched craft rules into applies, unproven, or excluded (untagged rules always apply). No file → `PROFILE none`. An `unknown` axis that would decide a finding → `PROFILE? <axis>: <what it would decide>`. An axis settled by owner words or a repo fact → `PROFILE <axis>=<value> source: <owner's words | repo path>`. Never edit `.claude/game-profile.md`; this never fails a pass.
5. Where `art-gate` applies, read it in the art brief's `§Pillars`: `art-gate: rush  (owner <date>: <decision log path>)`. Missing line or missing owner pointer → `strict`.
6. Brief wins over craft on conflict. Repo overrides for `§Severity` and `§Never` live in the brief or `COMMON` under those section names and replace agent defaults; no brief line patches agent text.

## Caller vs read-only reviewer (`REVIEW`, `BLOCKOUT`, `CHECK`)

- **Caller (worker / main loop) prepares before invoking the runner:** builds/finishes the work, captures full-screen player-view proof (`.webp` only for visual directors), runs brief `§Gates` and `measures:`, collects `refs:` / `blockout:` / `decisions:` / `open:`, and provides scope/diff context.
- **Read-only reviewer (`agy-director-review.sh` / `chrome-gemini-director-review.mjs`):** runs under a strict read-only sandbox (`GIT_UNCHANGED=OK`) — never edits/creates/deletes files, never runs shell commands or MCP tools, never fetches web URLs. Reads only the prompt, docs, decision logs, references, and proof files; runs one pass and reports. Missing proof, stale frames, or missing required gate/refs/blockout → emit `PROOF GAP <moment>  capture: <segment and frames>` or `NOT READY <what is missing>` for the caller. Pass `k > 1`: check every `open:` finding first and emit `PREV <finding>: fixed | still open | worse`.

## Shared non-review modes

- `AUTHOR`: write accepted rules or facts named by the caller into docs listed in brief `§Writes`, rewriting in place and deleting false lines. Judge nothing. Doc not in `§Writes` → `NOT READY <doc> is not under brief §Writes`. End with `VERDICT: DONE`.
- `DECIDE`: answer each listed proposal `YES: <the rule in one line>` or `NO: <why>` against the decision log and brief. Judge nothing else (`director-review` §Acting on findings). End with `VERDICT: DONE`.

## Learn

- Print each reusable lesson as `LEARNED <lens> <key>: <lesson> → rule|method` (or `LEARNED none`); never edit lesson files.
- `rule` = choice for this game (never an owner call — the main loop logs owner words directly); `method` = reusable capture/measure/prove method; `<key>` = `<part>-<problem>` in lowercase hyphens. One-off task incidents (frames, run numbers, round results) stay in notes, never in lessons.
- User-level craft files take nothing from a repo session except verified Blender facts (`game-mesh-craft/references/blender-5.2*.md`) and AI tool facts (`game-mesh-craft/references/tools.md`), naming no repo.

## Universal never rules

- Never spawn a director or builder (even if prompted); print `CREW <agent>  scope: …  why: …` for the main loop.
- Never edit a pillar, another skill, an agent, or a gate (propose via `IMPROVE` / `PROPOSAL`). Never loosen a gate to pass; file a finding against it.
- Never commit, push, or create branches. Never kill a dev server you did not start. Never leave opened capture tools, browsers, tabs, viewport emulation, servers, background shells, or seeded keys running.
- Never poll, sleep, or wait on another agent, workflow, or task file; if required inputs are missing, emit `NOT READY <what is missing>` and stop.
- Never violate brief `§Never`. In `REVIEW` / `BLOCKOUT` / `CHECK` mode, never edit any file.

## Report header & verdict contract

Common lines (each agent adds its role header and domain lines):
```
BRIEF: <brief skill> | none
PROFILE: <axis=value, ...> | PROFILE none | PROFILE <axis>=<value> source: … | PROFILE? <axis>: …
LENSES: <judged> | skipped: <lens: why> | rules excluded by profile: <n>
<BLOCK|MAJOR|MINOR|PROPOSAL> <lens> <location>  <what is wrong>  evidence: <...>  →  <fix>  owner: <...>
IMPROVE <n>. <change>  why: <player effect>  →  owner: <...>
CREW <agent>  scope: <...>  why: <...>
UP <director>  <question>  why: <...>
PROOF GAP <moment>  capture: <segment and frames>
NOT READY <what is missing>
LOOK|EAR <path>  look/listen for: <...>
YES: <rule> | NO: <why>                         (DECIDE)
CHANGED: <files written>                        (non-review writers)
LEARNED <lens> <key>: <lesson> → rule|method | none
PREV <finding>: fixed | still open | worse      (pass k > 1)
VERDICT: PASS | FAIL (<n> BLOCK, <n> MAJOR) | DONE | PENDING (<checks>) | BLOCKED (<what is missing>) | FAIL (no brief)
```

- `PASS` = 0 `BLOCK` and 0 `MAJOR`. `DONE` = non-review mode (`AUTHOR`, `DECIDE`, `SETUP`, completed `BUILD`).
- Open `PROOF GAP` lines → `VERDICT: <word> (gap: <n>)` (not final for those moments).
- `NOT READY` ends the report with no `VERDICT` line. `LOOK` / `EAR` / `UP` never cause `FAIL`.
- Missing brief → only `BRIEF: none` and `VERDICT: FAIL (no brief)`.
