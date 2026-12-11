---
name: execute-backlog-tasks
description: Automatically execute backlog tasks by launching the run-backlog loop runner. Runs with defaults immediately — no questions asked — unless the user passes explicit parameters. On macOS/Linux it opens run-backlog-loop.sh in its own Terminal window (the controller then spawns one Terminal window per task); on Windows it falls back to the PowerShell runner. Triggers on requests like "execute backlog tasks", "run backlog loop", "execute tasks in backlog", "run backlog".
---

# Execute Backlog Tasks

Launch the backlog loop runner so it processes queued tasks one at a time. Pick the launcher by OS — **do not run the PowerShell/.bat path on macOS** (it will fail), and do not run the `.sh` path on Windows.

The runner is the **controller**: it captures the currently checked-out branch once at startup, spawns one new task window per iteration, and waits for it to finish before the next. It commits + pushes each DONE task to the work branch; it never creates a PR.

## STEP 0 — Resolve parameters (NEVER ask the user)

**Bare invocation runs immediately with the defaults below.** Do not ask which mode, which model,
how many iterations, or whether to proceed — launch it. The user asked to run the backlog; the
defaults are the answer.

| Parameter | Default on a bare run | Override only when the user says so |
|---|---|---|
| Mode | `current` — commits onto the branch already checked out | `worktree` |
| Model / effort | `--auto-model-by-tier` (every tier → opus, effort XS=medium → L=xhigh) | `--model <id> --effort <level>` |
| Iterations | runner default (100) | `--max-iterations <n>` |
| Window | new Terminal window per task | `--inline` |
| Permissions | `--dangerously-skip-permissions` (runner default) | `--no-skip-permissions` |
| Self-heal | on — a blocked / crashed / hung iteration gets a recovery iteration, then the task is parked after 3 | `--no-self-heal` (bash) / `-NoSelfHeal` (PowerShell) |
| Unity RAM limit (current mode) | `BACKLOG_UNITY_RAM_LIMIT_GB` from the environment, else `10` (GB) | env prefix `BACKLOG_UNITY_RAM_LIMIT_GB=<gb>` (bash) / `$env:BACKLOG_UNITY_RAM_LIMIT_GB = "<gb>";` before `Start-Process` (PowerShell) — `0` = off |

**Read overrides off the user's own words** — they are custom only when explicitly asked for:

- `worktree` / "chạy worktree" / "để tôi làm tiếp trong lúc chạy" / "đừng đụng branch hiện tại" → `--mode worktree`
- "chạy N task" / "chỉ 1 task" / "one task" → `--max-iterations N`
- "chạy trong cửa sổ này" / "đừng mở cửa sổ mới" / "inline" → `--inline`
- names a model/effort ("chạy fable", "effort xhigh") → `--model` / `--effort` (drops `--auto-model-by-tier`)
- "dừng khi gặp lỗi" / "đừng tự sửa" / "stop on first block" → `--no-self-heal`
- "restart Unity khi quá 12 GB" / "RAM limit 8 GB" / "tắt kiểm RAM" / "turn off the RAM check" → `BACKLOG_UNITY_RAM_LIMIT_GB=12` / `8` / `0`

Anything the user did not mention keeps its default. Pass through any raw flag they typed verbatim.

`BACKLOG_UNITY_RAM_LIMIT_GB` drives the **Unity RAM guard** (current mode only): before every agent session the controller runs `.claude/scripts/unity-ram-guard.ps1` (Windows) / `.claude/scripts/unity-ram-guard.sh` (macOS/Linux), which restarts this project's Unity Editor through the `restart-unity` skill's script — `--no-launch` (forced kill, no save), then `--open-only` (reopen with `-ignoreCompilerErrors`, so a project that does not compile cannot stall at the Safe Mode dialog) — when the Editor and its own processes hold at least that many GB, then waits for the new Editor's MCP bridge. Unset or empty = `10`, `0` = off, decimals allowed, anything else = a warning and `10`. Worktree mode never touches the dev's Editor. Pass it only when the user names a limit — it is an environment variable, not a flag: without one, pass nothing (a value exported by the user's shell profile still reaches the runner).

The **only** reason not to launch: STEP 0.5 finds the backlog busy — report it; do not ask, do not launch.

### Mode trade-off (reference — decide from the rules above, don't ask)

| | `current` (default) | `worktree` |
|---|---|---|
| Where | this checkout | sibling `<repo>-agent-<base>` |
| Commits to | the branch already checked out | `agent/dev-<base>`, merged by the user |
| Dev can keep working | **no** — the agent stages with `git add -A` | yes |
| Compile check + runtime smoke | **yes** | **no** (no `.sln`, no Editor) |

Worktree mode ships code that was never compiled, so when the user picks it, its DONE report must
lead with `/compile-check` after merging. Flag: `--mode worktree` (bash) / `-Mode Worktree`
(PowerShell).

## STEP 0.5 — Refuse to start a second consumer

One backlog, one consumer: every loop and every hand-run `/run-backlog` on this clone reads the same `.git/backlog` queue, and two of them would work the same task in one checkout (one git index, one Unity Editor). The controller enforces this itself with a lease, but it would only say so inside a freshly opened window — check first:

```bash
python3 .claude/scripts/backlog-ops.py lock status      # Windows: py .claude/scripts/backlog-ops.py lock status
```

- exit **0** (`state: "free"`) → launch (STEP 0.6).
- exit **4** (`state: "busy"`) → **do not launch.** Report what holds the queue and stop:
  - `lease` — another loop controller (`holder.pid`, `mode`, `work_dir`, `acquired_at`);
  - `claims[]` with `status: "live"` — a session working task `nnn` right now (another hand-run `/run-backlog`, or the still-running task window of a controller that was stopped);
  - `legacy_loop_processes[]` — a loop started by an older copy of the scripts (no lease).
  Tell the user to let it finish or stop it. `backlog-ops.py lock break --yes [--task NNN]` exists only for a holder they know is dead but that cannot be proven dead (e.g. another host) — never run it yourself.
- `ship_pending` non-empty is **not** busy: a previous run finished a task but died before its commit; the loop's first iteration commits it before anything else.

A task whose run died mid-way (usage limit, crash, watchdog) is resumed, not restarted: the next iteration takes over its claim and continues from the partial diff + the checkpoint journal (run-backlog STEP 1d). The runner does this itself (it sleeps out a usage limit and sends a recovery iteration after a crash or watchdog kill), so a relaunch is only needed after a real stop — and it gives parked tasks a fresh budget.

## STEP 0.6 — Detect OS

Route on the environment platform:
- **macOS / Linux (`darwin`, `linux`)** → use `.claude/scripts/run-backlog-loop.sh` (STEP 1A).
- **Windows** → use the PowerShell runner (STEP 1B).

If unsure, prefer the `.sh` path on a `darwin`/`linux` host.

## STEP 1A — macOS / Linux

1. Get the absolute repo root dynamically (do not hardcode): the directory containing `.claude/`.
2. The `.sh` runner is the controller: it spawns one new Terminal window per task (via `osascript`) and waits for each to finish before spawning the next. You launch it once; it does the looping. Each task window is titled **`<projectName> - <task name>`** (project name from `.claude/project-profile.json`), so a stack of windows stays readable; with `--inline` the controller's own window is retitled per task instead. Every task window closes by itself when its iteration ends — finished or failed alike; a failure is still handled and notified by the controller, and its error stays in `logs/backlog-loop/iter-*.log`.
3. **Never run the controller as a child of this Claude session** — not with the Bash tool's `run_in_background`, not in the foreground. The Bash tool kills a background command at its timeout (2 h max) and when the session ends or is `/clear`ed: the loop dies after a task or two, the task window it already spawned finishes alone, and nothing picks the next task. Open the controller in its own Terminal window. The bare-run command line is exactly `bash .claude/scripts/run-backlog-loop.sh --auto-model-by-tier` — `--mode current` is the runner's own default, so it needs no flag. Its output also goes to `logs/backlog-loop/controller-<timestamp>.log`, so you (or a later session) can read why it stopped:

   ```bash
   REPO_ROOT="<REPO_ROOT>"
   CONTROLLER_LOG="$REPO_ROOT/logs/backlog-loop/controller-$(date +%Y%m%d-%H%M%S).log"
   mkdir -p "$REPO_ROOT/logs/backlog-loop"
   LOOP_CMD="cd $(printf '%q' "$REPO_ROOT") && script -q -t 0 $(printf '%q' "$CONTROLLER_LOG") bash .claude/scripts/run-backlog-loop.sh --auto-model-by-tier"
   osascript - "$LOOP_CMD" <<'OSA'
   on run argv
     tell application "Terminal" to do script (item 1 of argv)
   end run
   OSA
   echo "CONTROLLER_LOG=$CONTROLLER_LOG"
   ```

   `script` (rather than `| tee`) records the log while the controller keeps a real terminal, so its window title and the `--inline` per-task titles still work.
   Append only the overrides STEP 0 resolved to the `run-backlog-loop.sh` call inside `LOOP_CMD`, e.g. `--mode worktree`, `--max-iterations 5`,
   `--inline`, `--no-self-heal`, or `--model <id> --effort <level>` (which replaces `--auto-model-by-tier`).
   A requested RAM limit is an environment prefix inside `LOOP_CMD`, not a flag:
   `cd … && BACKLOG_UNITY_RAM_LIMIT_GB=12 script -q -t 0 … bash .claude/scripts/run-backlog-loop.sh --auto-model-by-tier`.
   `--inline` ("run in this window") means the controller's window runs each task itself instead of opening one per task — never that the loop runs inside this Claude session.

   **No Terminal.app** (Linux, or `osascript` refused Automation permission) → detach the controller from this session with `nohup` and run tasks inline (opening task windows needs that same permission). `nohup` alone leaves it in the Bash tool's process group and session (macOS has no `setsid` command): the small Python step below moves it into a session of its own (when it already leads its own process group, `setsid` fails and it simply goes on), then becomes the controller (`exec`, same pid) — the same command on macOS and Linux, in one Bash call:

   ```bash
   REPO_ROOT="<REPO_ROOT>"
   CONTROLLER_LOG="$REPO_ROOT/logs/backlog-loop/controller-$(date +%Y%m%d-%H%M%S).log"
   mkdir -p "$REPO_ROOT/logs/backlog-loop"
   cd "$REPO_ROOT" || exit 1
   nohup python3 -c $'import os, sys\ntry: os.setsid()\nexcept OSError: pass\nos.execvp(sys.argv[1], sys.argv[1:])' \
     bash .claude/scripts/run-backlog-loop.sh --auto-model-by-tier --inline > "$CONTROLLER_LOG" 2>&1 < /dev/null &
   CONTROLLER_PID=$!                     # the controller itself (python execs into it)
   disown
   echo "CONTROLLER_LOG=$CONTROLLER_LOG CONTROLLER_PID=$CONTROLLER_PID"
   ```

   Overrides go after `run-backlog-loop.sh` as usual; the environment prefix goes before `nohup` (`BACKLOG_UNITY_RAM_LIMIT_GB=12 nohup python3 …`).
4. Confirm it started. Every Bash tool call is a fresh shell, so `$CONTROLLER_LOG` / `$CONTROLLER_PID` no longer exist when you poll: write the values the launch call printed **literally** into each poll command (never the bare variables — `kill -0 ""` always fails and `pgrep -f ""` matches every process). Poll `python3 .claude/scripts/backlog-ops.py lock status` a few seconds apart until `lease` is non-null and its `liveness` is not `dead` (exit 4 = busy, which is now the expected answer; `lease.holder.pid` is the controller). The controller takes the lease only after its setup, and in **worktree mode** that setup first creates or reuses the sibling worktree (`git worktree add` of a whole Unity project can take minutes): poll for up to ~30 s in current mode, up to ~5 min in worktree mode, and keep polling while the controller log still grows. Report a failed start only when there is no live lease **and** either the controller is gone (osascript launch: `pgrep -f "<the printed CONTROLLER_LOG>"` — the `script` process carries the log path — finds nothing; nohup launch: `kill -0 <the printed CONTROLLER_PID>` fails) or the controller log ends in an error (`ERROR …`, `WORKTREE_FAILED …`, `LOOP_BUSY …`, a usage message) — quote that error; do not claim the loop launched. Out of time with the controller still alive and no error in its log → report it as started but not holding the lease yet, with the log's last lines, not as a failure.
5. The runner self-heals by default: a blocker (`COMPILE_BLOCKED` / `PREFLIGHT_BLOCKED` / `REVIEW_BLOCKED` / `VERIFY_BLOCKED` / `RUNTIME_BLOCKED` / `NO_CHANGES` / "manual intervention required"), a crash, a watchdog kill or a silent end is followed by a recovery iteration on the same task (run-backlog §1f); after `--max-recoveries` (3) the task is parked (`refs/backlog/parked/<NNN>`, tail of TODO) and the loop moves on. Usage limits are slept out until their reset; transient API errors and an org-quota 403 are retried with backoff; a lost OAuth refresh race ("OAuth session expired and could not be refreshed" — another claude process refreshed the shared login first) is retried with a fresh process (twice, 30s / 60s). It stops only when the backlog is empty (`PAUSED`), only parked tasks remain, credentials are bad, a limit wait exceeds its budget, or a push fails (a diverged branch is the dev's call). `--no-self-heal` / `-NoSelfHeal` restores stop-on-first-block. Logs (and the `recovery-*.md` briefs) land in `logs/backlog-loop/`; the controller's own verdict (`Loop stopped: …`) is the tail of `controller-<timestamp>.log`. Stop it with Ctrl-C in its window or `kill <lease.holder.pid>` — it releases the lease, and a task window still running finishes its task and keeps its claim until then.
6. Notify the user that the loop is running — in its own Terminal window (closing that window stops the loop) or detached with `nohup` — in which mode, which model map is in effect, where the logs are (the controller log included), and that it holds this clone's lease (a hand-run `/run-backlog` gets `LOOP_BUSY` until it stops).

> Double-clicking `.claude/scripts/run-backlog-loop.command` in Finder also starts the loop with sensible defaults.
>
> Granting **Automation permission to Terminal** is required the first time so `osascript` can open the controller window and the task windows. If that is denied, use the `nohup` fallback above (it runs tasks `--inline`).
>
> First-time setup on a fresh clone: run `bash .claude/scripts/sync-to-agents.sh` once so Claude Code sees the project skills/agents/commands (the `.claude/` link views are gitignored).

## STEP 1B — Windows (fallback)

1. Identify the absolute workspace path dynamically.
2. Use the PowerShell tool to spawn a new detached window (no `-Verb RunAs`). Call
   **`run-backlog-loop.ps1`**, not the `.bat` — the `.bat` prompts interactively for provider and
   mode, which defeats the no-questions default:
   ```powershell
   Start-Process powershell -ArgumentList "-NoExit", "-Command", "& { Set-Location '<WorkspacePath>'; & '<WorkspacePath>\.claude\scripts\run-backlog-loop.ps1' -Mode Current -AutoModelByTier }"
   ```
   Append only the overrides STEP 0 resolved (`-Mode Worktree`, `-MaxIterations <n>`,
   `-Model <id>`, `-NoSkipPermissions`, `-NoSelfHeal`). A requested RAM limit is set in the same PowerShell
   session before `Start-Process`, which the new window inherits:
   `$env:BACKLOG_UNITY_RAM_LIMIT_GB = "12"; Start-Process powershell -ArgumentList ...`.
   Use `run-backlog-loop.bat` **only** when the user explicitly asks to pick provider/mode interactively.
3. The new window runs independently — do NOT wait for it to finish.
4. Each per-task console window is titled **`<projectName> - <task name>`** (same wording as the `.sh` path), so a stack of task windows stays readable, and closes by itself when its iteration ends — finished or failed, as in STEP 1A.
5. Notify the user that the loop is running in the background, in which mode and with which model map, and that it holds this clone's lease (a hand-run `/run-backlog` gets `LOOP_BUSY` until it stops). Self-heal behaves exactly as in STEP 1A item 5.
