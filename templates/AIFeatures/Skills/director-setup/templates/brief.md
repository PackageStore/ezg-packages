---
name: <brief>
description: >-
  <Game>'s brief for the <director>: this repo's pillars, lens checks, build
  pipeline, evidence commands, gates, crew, routing and limits. Loaded by the
  <director> agent after its craft skill. Also load before any <area> change
  here, or when the user says "<triggers>".
---

# <Area> brief

## Project

Game, look, reference bar, reference games (named only here and in the file names of the reference image folder), platforms and screen sizes, the game camera.

## Pillars

Owner's locked decisions, one line each, as plain rule text ending with `(owner <date>: <decision log path>)` when he said it in a session (his words, word for word, live only in that decision log line), or `(repo: <file and section>)` when it is copied from the repo's own rule file. Only a later owner line in the decision log changes one; the later line replaces the earlier. Whether a build needs an approved concept first is a pillar too.

## Lenses

Per craft lens name: the repo checks (files, data rows, where numbers live) and the rules this game set for the lens, one line per part and problem, edited in place (`director-review` §Lessons). A line the owner set ends with `(owner <date>: <decision log path>)`, never a copy of his words.

## Severity

Optional. Where this repo ranks a finding differently from the agent's §Severity: say "overrides the agent's §Severity" and list the repo's own lines. No difference → drop this section.

## Rounds

Optional. The repo's own round rules, when it has them: the number of passes, whether a fix is reviewed again, whether a confirm read runs. They win over the `director-review` pass counts (§How many passes); the owner's words in a task win over both. A line the owner set ends with `(owner <date>: <decision log path>)`, never a copy of his words. No own rules → drop this section.

## Report

Optional. Where this repo uses other verdict words or another note format than the agent's §Report: say "overrides the agent's §Report" and list them. No difference → drop this section.

## Build

The source files (for clips, the clip source), the one bake or clip build command per family, the pipeline reference with its family rows, the budget per family, the staging for key sheets and proof.

## Evidence

How to get player-view frames or numbers here: commands, capture rows, dev server rules, profiles, what to reset after (keys the capture seeds included).

- Decision logs: the path of the log per subject (`director-review` §Decision log; default `.claude/decisions/<subject>.md`).
- Scale anchors: per family of things under review, the approved thing a new one is measured against (`director-review` §Measure before the eye).
- Measures: each check a script runs before the eye, with its command and its limit; they fill the `measures:` line of the pass prompt.
- References: the folder for reference images (`director-review` §References).

Methods learned here (how to capture, measure or prove a thing) live in this section too, edited in place.

## Gates

Read-only commands the agent runs and pastes.

## Crew

Repo skills and agents the agent loads or asks for (`CREW <agent>` line).

## Routing

| Finding | Owner |
| --- | --- |

## Writes

Repo files the agent may write: `references/sources.md`, notes, extras. The lessons inbox, the ledger and `.claude/game-profile.md` are the main loop's (`director-review` §Lessons).

## Never

Repo commands and files the agent must never run or touch.
