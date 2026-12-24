---
name: game-profile
description: >-
  The game profile shared by the 3D agents in any game repo: the axes
  (monetization, meta power, structure, gate, control, acquisition, PvP,
  audience, platform, render, density, feel core, art pipeline, style
  source), the repo file
  `.claude/game-profile.md` that holds the game's value per axis with its
  source, and the rule tags
  that decide whether a craft rule applies, is unproven or is excluded for
  this game. Loaded by `three-d-artist` and `animator`, which sort craft
  rules by the profile, and by `director-setup`. Load when a craft rule carries a `[when … · n repos]`
  tag, when a repo has no `.claude/game-profile.md`, or when the user says
  "game profile", "hồ sơ game", "which rules apply to this game", "genre".
---

# Game profile

A genre name does not decide which rule applies: "RPG" can be idle, gacha, action or premium, and each needs other rules. The game profile does. Craft rules carry tags; the profile decides each tag.

## Axes

| Axis | Values |
| --- | --- |
| `monet` | `iap-first` · `ad-first` · `hybrid` (IAP and ads both carry revenue) · `premium` · `none` (not monetized yet) |
| `power` | `meta-sold` (meta power that upgrades, gacha or packs sell) · `meta-cosmetic` (meta, no power for sale) · `none` (pure skill) |
| `structure` | `run-build` (a build grows inside each run: roguelite, TD, auto-battler) · `level` (fixed levels or stages) · `continuous` (one running economy: idle, tycoon, sim) · `sandbox` |
| `gate` | `chapter-wall` (chapters with power walls) · `currency-milestone` (unlocks bought with a currency) · `skill-level` · `none` |
| `control` | `auto` (the player does not steer the fight) · `realtime` (direct real-time control) · `turn` (turn-based, puzzle) |
| `acquire` | `gacha` (random rolls with rarities) · `loot` (random drops, no roll for sale) · `fixed` (fixed unlocks) · `craft` (merge, fusion, recipes) |
| `pvp` | `none` · `async-meta` (PvP where meta power counts) · `fair` (competitive, equal footing) |
| `audience` | `casual` (mass market) · `older` (mass market skewing older: calmer motion, larger text) · `midcore` · `hardcore` |
| `platform` | `mobile` · `web` · `pc` |
| `render` | `2d-frames` (flipbook or generated frames) · `2d-skeletal` · `3d` |
| `density` | `crowd` (many units or effects on screen at once) · `few` |
| `feel-core` | `hit` (the joy is in the hits) · `count` (numbers, counters, rewards flying: idle, tycoon, merge) · `input` (the answer to each input: puzzle, skill) · `physics` (impact, collapse, flying debris) |
| `art-pipeline` | `ai-gen` (art made with image generators) · `hand` (hand-made art) · `mixed` |
| `style-source` | `owner-ref` (the owner's reference images set the look) · `owned-game` (a game the studio already owns sets the look) · `lead-art` (a lead artist keeps a style guide) |

A genre is a preset of values. Gacha RPG: `iap-first`, `meta-sold`, `chapter-wall`, `gacha`. Tycoon: `continuous`, `currency-milestone`, `count`. Premium RPG: `premium`, `meta-cosmetic` or `none`, `loot`. A game with two parts (an action core, an idle shop) sets both values: `structure: run-build/continuous`.

## The repo file

The profile lives in `.claude/game-profile.md` at the repo root, one line per axis, each value with its source. It exists from the first setup and grows: an axis is filled when the owner's words or the repo settle it.

```
# Game profile
platform: mobile  (repo: <the build settings file>)
render: 2d-frames  (repo: <the art folder>)
structure: continuous  (repo: <the design doc and its section>)
audience: older  (owner: "<the owner's words>")
style-source: owner-ref  (owner: "<the owner's words>")
monet: unknown
power: unknown
x-<name>: <value>  (owner: "<the owner's words>")
```

- Sources: `(owner: "<the words>")` for the owner's own words, `(repo: <path>)` for a fact in the repo (build settings, SDKs, asset folders, the design doc). A value with neither is not written.
- `unknown` = not settled yet. A missing line, or a value with no source, reads as `unknown`. `other` = settled, and no listed value fits.
- `x-<name>` lines hold facts of this game that no axis covers and that keep deciding findings.
- The main loop writes the file, at once and without asking: when the owner's words settle an axis, when `director-setup` reads the repo, and when an agent prints `PROFILE <axis>=<value> source: <the words | the path>`. A later owner line replaces the value. An agent never edits the file.
- No file → the agent reports `PROFILE none` and judges with the rules that name no axis; the main loop creates the file from the repo facts in the same task. This never fails a pass.

## Rule tags

A craft rule line may end with a tag:

```
[when <axis>=<v>/<v>, <axis>=<v> · maybe <axis>=<v> · not <axis>=<v> · <n> repos | owner rule]
```

- `when`: the axis values the rule held on. Several values in one axis mean any of them; several axes mean all of them. An axis not named matches any value.
- `maybe`: values where the rule likely holds but has no proof yet.
- `not`: values where the rule is wrong.
- `<n> repos` (`1 repo`): how many games proved it (a count, never names).
- `owner rule`: the owner set it for every repo; no repo count yet. It applies like a proven rule.
- No tag, or a tag that names no axis (`[<n> repos]`, `[owner rule]`): the rule holds for every game, with or without a profile file.

Every part of a tag is optional, and the parts are joined by ` · `:

- No `when` (`[not structure=continuous · 2 repos]`): every profile matches, except the `not` values.
- No count and no `owner rule` (`[when structure=continuous]`): the tag says where the rule holds, and no proof count is on record. It sorts like any other tag. A count is written only from games that were counted; an unknown count is left out, never guessed.
- A tag at the end of a bullet covers the whole bullet and its sub-bullets. A tag on the line under a lens heading (alone on that line, or at the end of the lens sentence) covers every bullet of the lens; a bullet there that has its own tag must match both.
- A limit written in words inside a rule ("Not for a game where …") names a case no axis covers. The agent reads it against the brief's pillars and the `x-<name>` lines of the repo file; when neither settles it, the rule is unproven for this game.

For one game each rule is in one state:

- **Applies**: the game matches `when` on every named axis and is not in `not`. Judge it at full severity.
- **Unproven**: the game reaches a match only through a `maybe` value, or a limit in words is not settled. Raise it as `PROPOSAL` with the words "unproven for this profile", never as `BLOCK` or `MAJOR`. The agent that owns the lens decides it (`director-review` §Acting on findings).
- **Excluded**: no match, or a `not` value. Skip it in silence.

A profile axis with two values (a game with two parts, `structure: run-build/continuous`): each part is judged with its own value. A rule applies to the part whose value matches and is excluded for the part whose value does not match or is in `not`; the finding names the part.

`other` on an axis a rule names excludes the rule. An `unknown` axis skips the rule too; when that axis would decide a finding of the pass, the agent prints `PROFILE? <axis>: <what it would decide>`, and the main loop fills the axis when the owner's words or the repo settle it.

A severity example in an agent that names an axis value (`BLOCK … (density=crowd)`) counts only when the profile has that value.

Numbers inside a rule are studio defaults proven in the counted games. The repo brief overrides them; a new game measures its own.

## Learn

- Tags stand only in craft files. A rule in a repo brief is already that game's rule and carries none.
- In a repo the profile grows and the tags do not. An axis that the owner's words or the repo settle goes into `.claude/game-profile.md` (§The repo file). A craft rule the profile sorts as unproven is decided in that repo as a `PROPOSAL`, and a `YES` becomes a rule of that repo's brief. A craft rule that proved wrong for the game is overruled in its brief, which wins over the craft.
- This file and the tags in the crafts take nothing from a repo session (`director-review` §Lessons). An axis, a value, a `when`, `maybe` or `not` entry or a count changes only in a session opened in `~/.claude`, or when the owner says in that message that it is for every repo. A count is history: it records the games counted when the rule was written, and no session raises it from what one repo showed. One more game's proof stays in that game's brief.
- An axis or a value that keeps deciding findings in one game and is missing here is an `x-<name>` line in that repo's file.
- A choice that differs per game or per moment (a taste: how wide a bevel reads, how long an idle holds, which clip winds up, which bake look) is never a craft rule, not even a tagged one. The craft says it is the game's choice and the brief sets it.
