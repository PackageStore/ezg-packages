# run-backlog — STEP 1c · 1d · 1f — ship recovery, resume, recovery iteration

Conditional part of [`SKILL.md`](SKILL.md) (see its *Conditional sections* table). Applies when `pick` returns `ship-pending` or `in-progress`, or the prompt carries `AGENT_RECOVERY_BRIEF`. (1e, the checkpointed exit, stays in SKILL.md — it applies to every iteration.) Every rule here is as binding as SKILL.md itself.

### 1c. Ship recovery (`state: "ship-pending"`)

The task is already in `$BACKLOG_ROOT/done/` with its summary, but `shipped` was never
recorded — the run died somewhere in STEP 8–9. Its code is either still uncommitted, or
committed but not pushed, or fully shipped with only the record missing.

1. `python3 .claude/scripts/backlog-ops.py resume <NNN>` — takes over the dead run's claim
   (exit 4/5 → busy rule).
2. Decide from `task_commits` — the commits since the task started whose tree matches the
   tree STEP 9e recorded right before its commit (`checkpoint --step commit --tree`; the
   message itself carries no trailer). Never from `partial_work`: after a commit it only
   holds dirt that arrived later (Unity auto-dirt, the dev's edits), and committing that
   would be wrong.
   - `task_commits` empty → the code was never committed: run **STEP 9** for this task now,
     exactly as written (9a reset → 9b list → 9c scoped stage → 9d message for THIS task,
     from its done-file title → 9e tree checkpoint + commit + push). This run has no
     transcript of the implementation, so 9b's list comes from `partial_work`, cross-checked
     against the done file's summary — leave out what is plainly auto-dirt and name it in
     STEP 10. Do not start any other task first — its `git add -A` would otherwise swallow
     this code.
   - `task_commits` non-empty → already committed. `unpushed_commits` > 0 (HAS_REMOTE=1) →
     `git push` only; otherwise nothing to do in git. **Do not commit again.**
3. `python3 .claude/scripts/backlog-ops.py shipped <NNN> --commit <sha from task_commits, or the one just made> --push <pushed|no-remote|failed> --note recovered`
4. **A push that fails here is the same stop as in 9e**: record `shipped … --push failed`
   (step 3), then output the 9e `manual intervention required — push of <WORK_BRANCH> to
   origin failed; …` line and stop — do NOT go on to `pick`, or the next task stacks one
   more unpushed commit onto the diverged branch.
5. Otherwise mention the recovery in STEP 10, then go back to STEP 1 and `pick` again.

### 1d. Resume protocol (`state: "in-progress"`)

Never resume blind — the previous attempt usually left real work behind.

1. `python3 .claude/scripts/backlog-ops.py resume <NNN>` — exit 4 (`TASK_BUSY`: its owner
   is alive) or exit 5 (`RESUME_CONFLICT`: it started in another checkout/branch) → print
   the token and stop without touching anything.
2. Read the JSON:
   - `partial_work` — files changed since the task started (staged, unstaged, untracked):
     this attempt's inheritance. `note: unverified (no baseline)` (`legacy: true`, the task
     predates claims) means pre-existing dirt cannot be told apart — judge each file by content.
   - `preexisting_dirty_unchanged` — dirt that was already there at `start` and is untouched:
     NOT this task's work. Never edit or revert it; name it in the DONE summary if STEP 9's
     `git add -A` will carry it.
   - `commits_since_start` — commits that landed after `start` (a STEP 2b merge, the dev's
     own commits). Read them before assuming the base is unchanged.
   - `checkpoints` / `last_checkpoint` + `guidance` — how far the dead attempt got.
3. First `git stash list --format='%gd %gs' | grep -F 'run-backlog-baseline-<NNN>-'`: an entry
   means an attempt stopped inside the STEP 5b compile baseline with the work set aside —
   restore it exactly as 5b steps 4–5 do, without judging what the work tree holds now: park
   all of it in a `run-backlog-baseline-leftover-<NNN>-<time>` entry (when 5b step 4's status
   command prints anything), then pop the task's entry, found by its message, with
   `--index`; name the leftover entry in the DONE summary + manual verify steps (5b step 5).
   Then run `resume` again so `partial_work` shows the work.
   Inspect the partial work BEFORE writing anything: `git diff -- <paths>`,
   `git diff --cached -- <paths>`, and read each untracked file. Then follow `guidance`:
   - nothing survived → a fresh start from STEP 4;
   - no `implemented` checkpoint → **continue** the implementation from the partial diff
     against the task's completion criteria — keep what is correct, finish what is missing;
     never revert it or re-implement from scratch;
   - `implemented` or later → the implementation was complete: re-check it against the
     completion criteria, then continue at STEP 5a.
4. **Gates: reuse what `resume` proved, re-run the rest.** Every `checkpoint` entry carries
   the staged tree, its HEAD and a hash of the gate inputs it was judged against (the
   reviewer agents + their project overrides, `_GUARDRAILS.md`, PolishRules, the project
   profile, `.claude/rules/*.md`, the preflight, and this task's spec — its file without the
   `## Block report` / `## Resume notes` / `## Autonomous decisions` / `## Parked` sections a
   run appends). `resume` compares them
   with the tree as it is now and returns `reusable_gates` (a subset of `compile`, `preflight`,
   `review`, `qa`; `smoke` is never in it — it observes the live Editor — and neither is a
   `compile` that was only skipped). Nothing is reusable while the work tree holds unstaged
   edits or untracked files beyond the dirt the task started with (`reuse_blocked` names
   them): the staged diff the gates judged is then not what STEP 9 would commit. In a loop
   iteration, a `review` / `qa` whose attempt left no iteration log is not listed either (the
   loop's receipt check reads that log):
   - **Record each listed gate immediately**, before any `git add` or edit:
     `python3 .claude/scripts/backlog-ops.py checkpoint <NNN> --step <gate> --reused`. The
     script re-checks the tree and refuses (exit 1) if anything moved — then that gate
     simply runs again. Never argue with a refusal and never pass `--reused` for a gate the
     list did not name.
   - A reused `review` / `qa` keeps its fix-round count (the verdict carried over is the one
     that passed) and its subagents are not spawned again; the receipt checks (STEP 8.0, the
     loop runner) follow it back to the attempt that really spawned them
     (`backlog-ops.py receipts`), so nothing is "claimed".
   - Only one of the two reused (M/L): `review` reused, `qa` not → at 6d spawn the
     **qa-verifier on its own** (no reviewer — their verdict carried over); 7b reads it.
     `qa` reused, `review` not → 6d spawns the reviewers only, **not** the qa-verifier: the
     carried-over qa verdict stands unless a review fix round changes the diff, which voids it
     (next bullet) — then 7a re-spawns it on the final diff, as after any 6e fix round.
   - Everything NOT listed — and always `smoke` — runs again from STEP 5b onward in order; a
     dead attempt's unlisted verdicts are not trusted (the diff may have changed after them).
     Checkpoints are re-recorded as you go.
   - Reuse holds only for the work `resume` saw. When you edit it afterwards (a 1f fix, a fix
     round of a gate that runs again), every reused gate after that point in the order
     compile → preflight → review → qa runs again: a 1f fix made before the gates voids them
     all, and a reused `qa` is void exactly like a 6d qa verdict whose diff changed (STEP 6e).
5. The DONE summary records `**Attempts:** <attempt> (resumed from <last checkpoint or "start">)`.
6. A dead attempt may have left the Editor busy: before any Unity work, poll `unity_editor_state`
   and stop play mode if it is still playing (a run that died mid-smoke leaves it on).

### 1f. Recovery iteration (prompt carries `AGENT_RECOVERY_BRIEF`)

The previous iteration on this task ended without finishing it, and the controller sent you
back in instead of stopping. The prompt names the brief (`AGENT_RECOVERY_BRIEF=<path>`) and
the attempt (`AGENT_RECOVERY_ATTEMPT=<n>/<max>`).

1. **Read the brief first.** It names what happened (`<TOKEN>` / `WATCHDOG_KILL` /
   `ITERATION_FAILED` / `SILENT_END` / `MANUAL_INTERVENTION`) and carries the failed
   iteration's final report (or its last messages when it died). Then `pick` as usual — it
   returns the same task — and take it over through **1d** (`resume`), or STEP 3 if it never
   started. Read the task file's `## Block report` / `## Resume notes` sections too.
2. **Diagnose before you edit.** Name the root cause in one sentence, from evidence, before
   touching code. Repeating the previous attempt's fix is the one thing guaranteed to fail.

   | What happened | Do |
   |---|---|
   | `COMPILE_BLOCKED` | Re-run 5b and read every error in full. Errors outside the task's files (another session mid-edit, pre-existing breakage): wait ~2 min in the foreground and re-check once; still broken → make the minimal fix that restores a green build and name it in the DONE summary. |
   | `PREFLIGHT_BLOCKED` | Each `definite` finding is a hard rule — restructure the code so the rule holds (a coroutine becomes UniTask, `DateTime.Now` becomes `TimeManager`, a secret moves out of source…). Never edit the preflight rules. |
   | `REVIEW_BLOCKED` / `VERIFY_BLOCKED` | Take the remaining findings from the brief and fix their cause, not the symptom. A finding you believe is wrong (contradicts the spec, targets code outside the diff, already fixed) is settled only by re-spawning that reviewer with your counter-evidence and getting its verdict — never by your own say-so. A criterion that truly cannot be met in code (needs an asset the task does not own, a decision) goes through the decision policy below. |
   | `RUNTIME_BLOCKED` | Reproduce in play mode, read the stack head, fix, re-run 7.5. |
   | `NO_CHANGES` | Decide which case it is (STEP 6a, exit 2): already satisfied → close it that way; skipped/lost implementation → implement it now. |
   | `MANUAL_INTERVENTION` (a question or a decision) | Apply the *Autonomous decision policy* (Notes) and continue. |
   | `WATCHDOG_KILL` / `SILENT_END` / `ITERATION_FAILED` | The run hung or ended its turn early. Same task, smaller steps: no background waits, foreground polls only, checkpoint (1e) before `AGENT_ITERATION_DEADLINE`. If a single step (a bake, a bot session, a bundle build) cannot fit, run it in slices across checkpoints. |
   | `BASE_MERGE_CONFLICT` (worktree) | Resolve the conflicts on the agent branch (keep both sides' intent; the base wins on files the task does not touch), commit the merge, continue. |
3. **Every gate gets a fresh budget** in this iteration (2 fix rounds each) and runs again in
   full — the dead attempt's verdicts are not trusted, except those `resume` proved still hold
   (1d step 4: same diff, HEAD and gate inputs, nothing unstaged beside it — void once you edit
   the work before them).
4. **Never weaken a gate to get past it.** No deleting or loosening completion criteria,
   tests, preflight rules or reviewer definitions; no skipping a mandatory reviewer; no
   `--no-verify`; no `#pragma warning disable` to silence a finding. A recovery that
   "passes" this way is worse than a parked task.
5. **Still blocked after your fix rounds?** Write the block report (Notes), then print the
   block token exactly as STEP 5b–7.5 define. The controller either sends a further recovery
   or parks the task; you never `demote` or park it yourself.
6. DONE summary: add `**Self-heal:** recovered on attempt <n> after <what happened> — root
   cause: <one line>`.
