#!/usr/bin/env bash
# Unity RAM guard (macOS / Linux) - twin of unity-ram-guard.ps1, keep the two in lockstep.
#
# The backlog loop (run-backlog-loop.sh, current mode) runs this before EVERY agent session, and a hand-run
# /run-backlog runs it once after `pick` (run-backlog SKILL.md STEP 1). It measures the memory this project's
# Unity Editor holds and, at or above the limit, restarts the Editor in two steps with the /restart-unity
# skill's script (.claude/skills/restart-unity/scripts/restart-unity.sh): `--no-launch --project <repo>` (kill -9,
# NO save), then `--open-only --project <repo>` (reopen the Unity version of ProjectVersion.txt with
# -ignoreCompilerErrors, so a project that does not compile cannot hold the new Editor at the Safe Mode dialog),
# then waits until the new Editor's Unity MCP bridge is up, so the task starts on a fresh Editor.
#
#   bash .claude/scripts/unity-ram-guard.sh [--dry-run] [--config] [--boot-wait <seconds>] [--min-age <seconds>]
#                                                                           (defaults 600 / 1200)
#
# Limit: env BACKLOG_UNITY_RAM_LIMIT_GB, in GB (1 GB = 1024^3 bytes), decimals allowed ("12", "8.5", "8,5",
# "12GB"). Unset or empty = 10. 0 = guard off. Anything else = a warning and 10.
#
# Measured: memory of the main Editor - the Unity binary without -batchmode whose -projectPath is this repo
# (physical path, as restart-unity.sh resolves it) - plus the Editor's own processes under it: every descendant
# whose executable lives in the Editor's install folder (this project's AssetImportWorkers, shader compilers...).
# Anything else under it (an IDE, another project's Unity) is neither counted nor walked into.
# macOS: physical footprint (top MEM = Activity Monitor "Memory": resident + compressed pages), the counterpart
# of the Windows twin's private bytes. ps rss leaves the compressed pages out - an Editor holding 48 GB showed
# 3 GB rss and was never restarted. Linux: ps rss (it can only under-count).
#
# restart-unity.sh kills every Unity process of this project and its children, so the guard does not restart when:
#   - this script itself (the backlog loop) runs inside that process tree - the kill would take the loop down;
#   - another project's Unity runs inside that tree;
#   - an IDE, a terminal or a Claude session runs inside that tree;
#   - the Editor started less than --min-age ago (default 20 min): it may still be importing, and a forced kill
#     mid-import only makes the next start longer;
#   - the Editor is the one a previous restart brought up already over the limit (the limit is too low for
#     this project, restarting again cannot help) - until it grows 50% past that fresh size;
#   - restart-unity.sh --status does not list the measured Editor as this project's (the two would disagree on
#     what to kill, and a reopen next to a live Editor would put two Editors on one project);
#   - restart-unity.sh --status also lists a process that is not a Unity process of exactly this project (an
#     older restart-unity.sh matched -projectPath as a path prefix, so it could take in the Editor of a nested
#     project such as a worktree under .claude/worktrees/), and its kill -9 would take that one too;
#   - the binary --open-only would start is missing or is not the one the Editor runs now: with no Editor left
#     it starts the m_EditorVersion of ProjectVersion.txt from the Unity Hub folders only (resolved here the
#     same way), so an Editor installed elsewhere could leave the project closed, or bring it back in another
#     Unity version.
# Other processes under the Editor are named in the output before the restart.
#
# Exit: 0 = nothing to do (under the limit / no Editor open for this project / guard off / --dry-run / --config)
#       3 = restarted; the new Editor is up (its Unity MCP bridge registered - or, in a project without the
#           com.anklebreaker.unity-mcp plugin, a fixed 300s boot wait) or --boot-wait 0 (not awaited)
#       4 = restarted, but the new Editor was not confirmed up within --boot-wait (still booting, or it exited)
#       2 = restart failed: the kill step (--no-launch) failed and the old Editor still runs, or the Editor was
#           killed but the reopen step (--open-only) reported an error and no new Editor came up
#       5 = at or above the limit, restart skipped (one of the cases above)
#       1 = could not measure / restart-unity.sh missing / bad argument - nothing was killed
# The caller never stops on any of them: the task starts anyway (the run-backlog Editor probes handle a
# missing Editor exactly as they always did).
set -uo pipefail

ENV_NAME="BACKLOG_UNITY_RAM_LIMIT_GB"
DEFAULT_LIMIT_GB=10
POLL_SECONDS=5
# The bridge unregisters during every domain reload, so it must be seen on consecutive polls.
READY_POLLS=2
# No Editor process for this project on this many consecutive polls = it died while booting.
GONE_POLLS=3
# Same boot allowance the loop's EDITOR_REQUIRED recovery gives, for a project without the MCP plugin.
NO_PLUGIN_WAIT_SECONDS=300
# An Editor that came up over the limit is restarted again only once it holds this much more than then.
REGROW_FACTOR=1.5
MCP_PLUGIN="com.anklebreaker.unity-mcp"
STATE_FILE_NAME="unity-ram-guard.state"

say() { printf 'unity-ram-guard: %s\n' "$1"; }

DRY_RUN=0
CONFIG_ONLY=0
BOOT_WAIT=600
MIN_AGE=1200
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --config)  CONFIG_ONLY=1; shift ;;
    --boot-wait|--min-age)
      case "${2:-}" in
        ''|*[!0-9]*|??????????*) say "$1 needs whole seconds (0-999999999) - nothing measured"; exit 1 ;;
      esac
      if [ "$1" = "--boot-wait" ]; then BOOT_WAIT=$((10#$2)); else MIN_AGE=$((10#$2)); fi
      shift 2 ;;
    *) say "ignoring unknown arg '$1'"; shift ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(git -C "$SCRIPT_DIR" rev-parse --show-toplevel 2>/dev/null || (cd "$SCRIPT_DIR/../.." && pwd))"
# restart-unity.sh matches the Editor against `pwd -P` of --project: measure against the same path.
REPO_ROOT="$(cd "$REPO_ROOT" 2>/dev/null && pwd -P || printf '%s' "$REPO_ROOT")"
OS="$(uname -s)"
# The /restart-unity skill's own script: the only one that takes --project and --status.
RESTART_SCRIPT="$SCRIPT_DIR/../skills/restart-unity/scripts/restart-unity.sh"

# --- limit -------------------------------------------------------------------------------------------------
LIMIT_RAW="${BACKLOG_UNITY_RAM_LIMIT_GB-}"
LIMIT_TRIM="$(printf '%s' "$LIMIT_RAW" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')"
LIMIT_WARNING=""
if [ -z "$LIMIT_TRIM" ]; then
  LIMIT_GB="$DEFAULT_LIMIT_GB"; LIMIT_SOURCE="default, $ENV_NAME unset"
else
  LIMIT_NORM="$(printf '%s' "$LIMIT_TRIM" | tr '[:upper:]' '[:lower:]' | sed -E 's/[[:space:]]*g(i)?(b)?$//' | tr ',' '.' \
    | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')"
  LIMIT_RE='^[0-9]{1,6}(\.[0-9]{1,6})?$'
  if [[ "$LIMIT_NORM" =~ $LIMIT_RE ]]; then
    LIMIT_GB="$LIMIT_NORM"; LIMIT_SOURCE="$ENV_NAME=$LIMIT_TRIM"
  else
    LIMIT_GB="$DEFAULT_LIMIT_GB"; LIMIT_SOURCE="default, $ENV_NAME invalid"
    LIMIT_WARNING="$ENV_NAME='$LIMIT_RAW' is not a number of GB (e.g. 10 or 8.5) - using the default $DEFAULT_LIMIT_GB GB"
  fi
fi
[ -n "$LIMIT_WARNING" ] && say "WARNING: $LIMIT_WARNING"
LIMIT_SHOW="$(awk -v g="$LIMIT_GB" 'BEGIN { s = sprintf("%.2f", g + 0); sub(/0+$/, "", s); sub(/\.$/, "", s); print s }')"
LIMIT_TEXT="$LIMIT_SHOW GB ($LIMIT_SOURCE)"
LIMIT_OFF=0
awk -v g="$LIMIT_GB" 'BEGIN { exit !((g + 0) <= 0) }' && LIMIT_OFF=1

if [ "$CONFIG_ONLY" -eq 1 ]; then
  if [ "$LIMIT_OFF" -eq 1 ]; then
    say "off ($ENV_NAME=0) - the Editor is never restarted for its memory"
  else
    say "limit $LIMIT_TEXT - before each task, restart this project's Unity Editor (/restart-unity) when its own processes hold at least that much memory"
  fi
  exit 0
fi
if [ "$LIMIT_OFF" -eq 1 ]; then
  say "off ($ENV_NAME=0) - not measured"
  exit 0
fi

case "$OS" in
  MINGW*|MSYS*|CYGWIN*) say "this is the macOS/Linux twin - on Windows run unity-ram-guard.ps1 (nothing measured)"; exit 1 ;;
esac

# --- measure -----------------------------------------------------------------------------------------------
# One awk pass over `ps -axo pid=,ppid=,rss=,etime=,command=`. The main-Editor match is a strict subset of
# restart-unity.sh's find_editor_pids gui (exact -projectPath, no -batchmode). mode=mains prints the main
# Editor pids (comma list); mode=own prints every Unity process of exactly this project (main Editors and
# their -batchmode workers, same exact match; comma list); mode=who prints "pid <n> (<its -projectPath>)" for
# each pid in `want`; mode=exes prints the main Editors' executables, one per line; mode=measure prints
# "mains|editorKB|childKB|childCount|inside|foreignUnity|outsiders|mainStartEpoch|interactive"
# (mainStartEpoch = start of the youngest main Editor; interactive = IDEs / terminals / Claude in kill).
#   counted  = main Editors + descendants whose binary is inside the Editor's install folder (a Unity binary
#              only when it works for THIS project); a child older than its parent (etime) is a recycled
#              parent PID, not a real child. Nothing else is counted or walked into.
#   kill     = every descendant by parent PID, no age check (conservative): what a tree kill may take down.
#   real     = the same descendants, with the age check (the true process tree).
#   inside   = 1 when pid `self` is in real, 2 when it is only in kill (linked through a recycled parent PID -
#              a tree kill may still follow it); foreignUnity = other projects' Unity in kill (their Editors;
#              their workers only when no Editor is listed).
MEASURE_AWK='
function age(e,   d, k, a, i, s) {
  d = 0
  if (index(e, "-")) { d = substr(e, 1, index(e, "-") - 1) + 0; e = substr(e, index(e, "-") + 1) }
  k = split(e, a, ":"); s = 0
  for (i = 1; i <= k; i++) s = s * 60 + (a[i] + 0)
  return d * 86400 + s
}
function exe_of(cmd,   exe) { exe = cmd; sub(/ .*/, "", exe); return exe }
function base_of(exe) { sub(/.*\//, "", exe); return exe }
function is_unity(cmd) { return (exe_of(cmd) ~ /\/(MacOS|Editor)\/Unity$/) }
function same_project(cmd,   lc, i, rest, r, p, tail) {
  lc = tolower(cmd)
  i = index(lc, "-projectpath ")
  if (!i) return 0
  rest = substr(cmd, i + 13); sub(/^ +/, "", rest); sub(/^"/, "", rest)
  r = root; p = substr(rest, 1, length(r))
  if (ci) { r = tolower(r); p = tolower(p) }
  if (p != r) return 0
  tail = substr(rest, length(root) + 1)
  sub(/^\//, "", tail)
  if (tail != "" && tail !~ /^[ "]/) return 0
  return 1
}
function is_main(cmd) { return is_unity(cmd) && !index(tolower(cmd), "-batchmode") && same_project(cmd) }
function project_text(cmd,   lc, i, rest) {
  lc = tolower(cmd); i = index(lc, "-projectpath ")
  if (!i) return "<no project>"
  rest = substr(cmd, i + 13); sub(/^ +/, "", rest); sub(/ -.*/, "", rest)
  return rest
}
function install_prefix(exe,   i) {
  i = index(exe, "/Unity.app/")
  if (i) return substr(exe, 1, i + 10)
  sub(/[^\/]*$/, "", exe)
  return exe
}
function is_interactive(cmd,   lc, b) {
  lc = tolower(cmd)
  if (lc ~ /\/(visual studio code[^\/]*|cursor|windsurf|antigravity|rider[^\/]*|intellij idea[^\/]*|pycharm[^\/]*|sublime text|iterm[^\/]*|terminal|warp|claude)\.app\//) return 1
  # Claude Code run by node from its npm package (node .../@anthropic-ai/claude-code/cli.js).
  if (index(lc, "/@anthropic-ai/claude-code/")) return 1
  b = base_of(exe_of(lc))
  return (b == "code" || b == "code-insiders" || b == "cursor" || b == "windsurf" || b == "rider" || b == "rider.sh" || b == "idea" || b == "idea.sh" || b == "subl" || b == "claude" || b == "claude.exe" || b == "gnome-terminal" || b == "konsole" || b == "xterm")
}
function owned(c,   e, pf, ok) {
  e = exe_of(cmdof[c]); ok = 0
  for (pf in prefix) if (substr(e, 1, length(pf)) == pf) ok = 1
  if (ok && is_unity(cmdof[c]) && !same_project(cmdof[c])) ok = 0
  return ok
}
NF >= 5 {
  pid = $1; ppid[pid] = $2; rss[pid] = $3 + 0; et[pid] = age($4)
  cmd = $0; sub(/^ *[0-9]+ +[0-9]+ +[0-9]+ +[^ ]+ +/, "", cmd); cmdof[pid] = cmd
  order[++n] = pid
  if (is_main(cmd)) { mains = mains (mains == "" ? "" : ",") pid; main[pid] = 1; prefix[install_prefix(exe_of(cmd))] = 1 }
  if (is_unity(cmd) && same_project(cmd)) own = own (own == "" ? "" : ",") pid
}
END {
  if (mode == "mains") { print mains; exit }
  if (mode == "own") { print own; exit }
  if (mode == "who") {
    k = split(want, w, " "); out = ""
    for (i = 1; i <= k; i++) out = out (out == "" ? "" : ", ") "pid " w[i] " (" ((w[i] in cmdof) ? project_text(cmdof[w[i]]) : "no longer running") ")"
    print out; exit
  }
  if (mode == "exes") { for (p in main) print exe_of(cmdof[p]); exit }
  for (p in main) { kill[p] = 1; real[p] = 1; cnt[p] = 1 }
  changed = 1
  while (changed) {
    changed = 0
    for (i = 1; i <= n; i++) {
      c = order[i]
      if (!(c in kill) && (ppid[c] in kill)) { kill[c] = 1; changed = 1 }
      if (!(c in real) && (ppid[c] in real) && et[c] <= et[ppid[c]] + 1) { real[c] = 1; changed = 1 }
    }
  }
  changed = 1
  while (changed) {
    changed = 0
    for (i = 1; i <= n; i++) {
      c = order[i]
      if (c in cnt) continue
      pp = ppid[c]
      if (!(pp in cnt)) continue
      if (et[c] > et[pp] + 1) continue
      if (!owned(c)) {
        if (!(c in outs)) { outs[c] = 1; outsiders = outsiders (outsiders == "" ? "" : ", ") base_of(exe_of(cmdof[c])) " (pid " c ")" }
        continue
      }
      cnt[c] = 1; changed = 1
    }
  }
  ekb = 0; ckb = 0; cc = 0
  for (p in cnt) { if (p in main) ekb += rss[p]; else { ckb += rss[p]; cc++ } }
  foreign = ""; fworkers = ""
  for (p in kill) {
    if (!is_unity(cmdof[p]) || same_project(cmdof[p])) continue
    if (index(tolower(cmdof[p]), "-batchmode")) fworkers = fworkers (fworkers == "" ? "" : "; ") "pid " p ", " project_text(cmdof[p])
    else foreign = foreign (foreign == "" ? "" : "; ") "pid " p ", " project_text(cmdof[p])
  }
  if (foreign == "") foreign = fworkers
  interactive = ""
  for (p in kill) if (is_interactive(cmdof[p])) interactive = interactive (interactive == "" ? "" : ", ") base_of(exe_of(cmdof[p])) " (pid " p ")"
  inside = ((self "") in real) ? 1 : (((self "") in kill) ? 2 : 0)
  start = 0
  for (p in main) if (now - et[p] > start) start = now - et[p]
  printf "%s|%.0f|%.0f|%d|%d|%s|%s|%.0f|%s\n", mains, ekb, ckb, cc, inside, foreign, outsiders, start, interactive
}'
CASE_INSENSITIVE=0
# APFS is case-insensitive by default. restart-unity.sh compares lowercased paths everywhere, so matching
# case-sensitively elsewhere only ever sees fewer Editors than it does, never more.
[ "$OS" = "Darwin" ] && CASE_INSENSITIVE=1

# macOS: the rss column is replaced by the process's physical footprint from top (max of the two), so
# compressed pages count. top missing or unreadable = plain rss.
FOOTPRINT_AWK='
function kb_of(v,   u, x) {
  sub(/[+-]+$/, "", v)
  u = toupper(substr(v, length(v))); x = substr(v, 1, length(v) - 1) + 0
  if (u == "B") return x / 1024
  if (u == "K") return x
  if (u == "M") return x * 1024
  if (u == "G") return x * 1048576
  if (u == "T") return x * 1073741824
  return -1
}
part == 1 {  # not FNR == NR: an empty top answer would swallow the ps rows
  if (!hdr) { if ($1 == "PID" && $2 == "MEM") hdr = 1; next }
  if ($1 ~ /^[0-9]+$/ && NF >= 2) { k = kb_of($2); if (k >= 0) mem[$1 + 0] = k }
  next
}
{
  p = $1 + 0; kb = $3 + 0
  if ((p in mem) && mem[p] > kb) kb = mem[p]
  if (match($0, /^ *[0-9]+ +[0-9]+ +[0-9]+ +/)) printf "%s %s %.0f %s\n", $1, $2, kb, substr($0, RLENGTH + 1)
  else print
}'
ps_table() {
  if [ "$OS" = "Darwin" ]; then
    awk "$FOOTPRINT_AWK" part=1 <(top -l 1 -s 0 -stats pid,mem 2>/dev/null) part=2 <(ps -axo pid=,ppid=,rss=,etime=,command= 2>/dev/null)
  else
    ps -axo pid=,ppid=,rss=,etime=,command= 2>/dev/null
  fi
}
run_measure() {  # <mode> [<pids for mode=who>]
  ps_table | awk -v root="$REPO_ROOT" -v ci="$CASE_INSENSITIVE" -v self="$$" -v now="$(date +%s)" -v mode="$1" \
    -v want="${2:-}" "$MEASURE_AWK"
}
kb_to_gb() { awk -v k="$1" 'BEGIN { printf "%.2f", k / 1048576 }'; }
# Last non-empty line of a text: restart-unity.sh always ends on its status line.
last_line() { printf '%s\n' "$1" | sed '/^[[:space:]]*$/d' | tail -n 1; }

# "came up over the limit" memory: <pid> <start epoch> <bytes> of the Editor a restart produced.
STATE_PATH=""
STATE_DIR="$(git -C "$SCRIPT_DIR" rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)"
[ -n "$STATE_DIR" ] && [ -d "$STATE_DIR" ] && STATE_PATH="$STATE_DIR/$STATE_FILE_NAME"

TABLE_LINES="$(ps_table | grep -c . || true)"
if [ "${TABLE_LINES:-0}" -eq 0 ]; then
  say "could not read the process list (ps) - nothing restarted"
  exit 1
fi
IFS='|' read -r MAINS EDITOR_KB CHILD_KB CHILD_COUNT INSIDE FOREIGN OUTSIDERS MAIN_START INTERACTIVE <<<"$(run_measure measure)"
if [ -z "${MAINS:-}" ]; then
  say "no Unity Editor has this project open - nothing to measure"
  exit 0
fi
TOTAL_KB="$(awk -v a="$EDITOR_KB" -v b="$CHILD_KB" 'BEGIN { printf "%.0f", a + b }')"
USAGE="Unity Editor (pid $(printf '%s' "$MAINS" | sed 's/,/, /g')) holds $(kb_to_gb "$TOTAL_KB") GB memory (Editor $(kb_to_gb "$EDITOR_KB") GB + $CHILD_COUNT of its own child process(es) $(kb_to_gb "$CHILD_KB") GB); limit $LIMIT_TEXT"
if awk -v t="$TOTAL_KB" -v g="$LIMIT_GB" 'BEGIN { exit !(t < g * 1048576) }'; then
  say "$USAGE - OK, no restart"
  exit 0
fi
say "$USAGE - at or above the limit"

if [ "${INSIDE:-0}" = "1" ]; then
  say "SKIPPED - this runner is itself inside that Editor's process tree, so restarting it would kill the backlog loop too (start the loop outside Unity)"
  exit 5
fi
if [ "${INSIDE:-0}" = "2" ]; then
  say "SKIPPED - a recycled parent PID links this runner into that Editor's process tree, so a tree kill could take the backlog loop down too; skipped this time"
  exit 5
fi
if [ -n "${FOREIGN:-}" ]; then
  say "SKIPPED - another project's Unity runs inside that Editor's process tree ($FOREIGN) and the restart would kill it too"
  exit 5
fi
if [ -n "${INTERACTIVE:-}" ]; then
  say "SKIPPED - $INTERACTIVE runs inside that Editor's process tree (opened from Unity) and the restart would kill it too - close it, or open it outside Unity"
  exit 5
fi
AGE_SEC=$(( $(date +%s) - ${MAIN_START:-0} ))
if [ "$MIN_AGE" -gt 0 ] && [ "${MAIN_START:-0}" -gt 0 ] && [ "$AGE_SEC" -lt "$MIN_AGE" ]; then
  say "SKIPPED - the Editor started $(( AGE_SEC / 60 )) min ago and may still be importing; it is restarted only once it has run $(( MIN_AGE / 60 )) min"
  exit 5
fi
case "$MAINS" in
  *,*) ;;
  *)
    if [ -n "$STATE_PATH" ] && [ -f "$STATE_PATH" ]; then
      read -r S_PID S_START S_BYTES _ < "$STATE_PATH" || true
      if awk -v sp="${S_PID:-x}" -v ss="${S_START:-0}" -v sb="${S_BYTES:-0}" -v p="$MAINS" -v st="${MAIN_START:-0}" -v t="$TOTAL_KB" -v f="$REGROW_FACTOR" -v g="$LIMIT_GB" \
          'BEGIN { d = ss - st; if (d < 0) d = -d; exit !(sp == p && d <= 2 && sb > 0 && sb >= g * 1073741824 && t * 1024 < sb * f) }'; then
        say "SKIPPED - this Editor already held $(awk -v b="$S_BYTES" 'BEGIN { printf "%.2f", b / 1073741824 }') GB right after its restart, so restarting again cannot bring it under the limit (raise $ENV_NAME); it is restarted again once it holds $(awk -v b="$S_BYTES" -v f="$REGROW_FACTOR" 'BEGIN { printf "%.2f", b * f / 1073741824 }') GB"
        exit 5
      fi
    fi ;;
esac

# --- restart -----------------------------------------------------------------------------------------------
if [ ! -f "$RESTART_SCRIPT" ]; then
  say "restart-unity.sh not found (.claude/skills/restart-unity/scripts/) - nothing restarted"
  exit 1
fi
# restart-unity.sh decides on its own which processes are this project's: it must see every Editor measured
# here, or it would kill a different set and could open a second Editor next to one it does not see.
STATUS_LINE="$(last_line "$(bash "$RESTART_SCRIPT" --status --project "$REPO_ROOT" 2>&1)")"
STATUS_PIDS=" $(printf '%s' "$STATUS_LINE" | sed -n 's/^RUNNING .*pids=\[\([^]]*\)\].*/\1/p') "
for MAIN_PID in $(printf '%s' "$MAINS" | tr ',' ' '); do
  case "$STATUS_PIDS" in
    *" $MAIN_PID "*) ;;
    *) say "SKIPPED - restart-unity.sh does not list Editor pid $MAIN_PID as this project's (${STATUS_LINE:-no status}), so it would not restart that Editor"
       exit 5 ;;
  esac
done
# ...and it must list nothing else: every pid it lists must be a Unity process of exactly this project, matched
# as the measurement does (an older restart-unity.sh matched -projectPath as a path prefix and could list the
# Editor of a nested project, e.g. a worktree under .claude/worktrees/).
OWN_PIDS=" $(run_measure own | tr ',' ' ') "
EXTRA_PIDS=""
for STATUS_PID in $STATUS_PIDS; do
  case "$OWN_PIDS" in
    *" $STATUS_PID "*) ;;
    *) EXTRA_PIDS="$EXTRA_PIDS $STATUS_PID" ;;
  esac
done
if [ -n "$EXTRA_PIDS" ]; then
  say "SKIPPED - restart-unity.sh also lists $(run_measure who "$EXTRA_PIDS") as this project's, so its kill -9 would take that process down too; not restarted"
  exit 5
fi
# The reopen (--open-only) does not start the binary that runs now: with no Editor left, restart-unity.sh
# starts the m_EditorVersion of ProjectVersion.txt, looked up in the Unity Hub folders only. Resolve it the same
# way (resolve_reopen_editor = its resolve_editor_from_version - keep the two in step) and restart only an
# Editor that runs exactly that binary, so the project is never left closed (an Editor installed elsewhere),
# nor reopened in another Unity version (an upgrade / downgrade of the project).
PROJECT_VERSION="$(awk -F': *' '/^m_EditorVersion:/ {print $2; exit}' "$REPO_ROOT/ProjectSettings/ProjectVersion.txt" 2>/dev/null | tr -d '\r ')"
if [ -z "$PROJECT_VERSION" ]; then
  say "SKIPPED - no m_EditorVersion in ProjectSettings/ProjectVersion.txt, so restart-unity.sh --open-only could not reopen the Editor"
  exit 5
fi
REOPEN_EXE=""
REOPEN_SEARCHED=""
resolve_reopen_editor() {  # <version> -> REOPEN_EXE = the binary restart-unity.sh --open-only starts
  local ver="$1" sip base cand
  if [ "$OS" = "Darwin" ]; then
    sip="$(tr -d '"\r\n' < "$HOME/Library/Application Support/UnityHub/secondaryInstallPath.json" 2>/dev/null || true)"
    for base in "$sip" "/Applications/Unity/Hub/Editor" "/Applications/Unity"; do
      [ -n "$base" ] || continue
      REOPEN_SEARCHED="${REOPEN_SEARCHED:+$REOPEN_SEARCHED, }$base"
      cand="$base/$ver/Unity.app/Contents/MacOS/Unity"
      [ -x "$cand" ] && { REOPEN_EXE="$cand"; return 0; }
    done
  else
    sip="$(tr -d '"\r\n' < "$HOME/.config/UnityHub/secondaryInstallPath.json" 2>/dev/null || true)"
    for base in "$sip" "$HOME/Unity/Hub/Editor" "/opt/unity/editors"; do
      [ -n "$base" ] || continue
      REOPEN_SEARCHED="${REOPEN_SEARCHED:+$REOPEN_SEARCHED, }$base"
      cand="$base/$ver/Editor/Unity"
      [ -x "$cand" ] && { REOPEN_EXE="$cand"; return 0; }
    done
  fi
  return 1
}
physical_path() {  # <file> -> its path with every symlink resolved (the file and its folders); fails when gone
  local f="$1" t n=0 dir
  while [ -L "$f" ] && [ "$n" -lt 40 ]; do
    t="$(readlink "$f")" || return 1
    case "$t" in /*) f="$t" ;; *) f="$(dirname "$f")/$t" ;; esac
    n=$((n + 1))
  done
  dir="$(cd "$(dirname "$f")" 2>/dev/null && pwd -P)" || return 1
  [ -e "$dir/$(basename "$f")" ] || return 1
  printf '%s/%s' "$dir" "$(basename "$f")"
}
same_binary() {  # <path> <path> -> 0 when both are one file (case-insensitive where the guard matches so)
  local a b
  a="$(physical_path "$1")" && b="$(physical_path "$2")" || return 1
  if [ "$CASE_INSENSITIVE" -eq 1 ]; then
    a="$(printf '%s' "$a" | tr '[:upper:]' '[:lower:]')"; b="$(printf '%s' "$b" | tr '[:upper:]' '[:lower:]')"
  fi
  [ "$a" = "$b" ]
}
if ! resolve_reopen_editor "$PROJECT_VERSION"; then
  say "SKIPPED - restart-unity.sh --open-only would find no Unity $PROJECT_VERSION (ProjectVersion.txt) to reopen the project with: it looks only in ${REOPEN_SEARCHED:-no Unity Hub folder}; not restarted, so the project is never left closed"
  exit 5
fi
while IFS= read -r MAIN_EXE; do
  [ -n "$MAIN_EXE" ] || continue
  if ! same_binary "$MAIN_EXE" "$REOPEN_EXE"; then
    say "SKIPPED - the Editor runs $MAIN_EXE, but the reopen (restart-unity.sh --open-only) starts $REOPEN_EXE (Unity $PROJECT_VERSION of ProjectVersion.txt, from the Unity Hub folders); not restarted, so the project is never left closed or reopened in another Unity version"
    exit 5
  fi
done <<EOF
$(run_measure exes)
EOF
[ -n "${OUTSIDERS:-}" ] && say "the restart also closes what runs under the Editor: $OUTSIDERS"
if [ "$DRY_RUN" -eq 1 ]; then
  say "dry run - would kill it with restart-unity.sh --no-launch:"
  bash "$RESTART_SCRIPT" --dry-run --no-launch --project "$REPO_ROOT" 2>&1 | sed '/^[[:space:]]*$/d; s/^/  /'
  say "dry run - then reopen it with restart-unity.sh --open-only (Unity $PROJECT_VERSION, -ignoreCompilerErrors): $REOPEN_EXE"
  exit 0
fi

# Two steps: --no-launch kills (no reopen), --open-only reopens with -ignoreCompilerErrors, so a project that
# does not compile cannot hold the new Editor at the Safe Mode dialog.
say "restarting it with /restart-unity: kill -9 (unsaved Editor changes are lost), then reopen with -ignoreCompilerErrors"
KILL_OUT="$(bash "$RESTART_SCRIPT" --no-launch --project "$REPO_ROOT" 2>&1)"
KILL_CODE=$?
[ -n "$KILL_OUT" ] && printf '%s\n' "$KILL_OUT" | sed '/^[[:space:]]*$/d; s/^/  /'
KILL_STATUS="$(last_line "$KILL_OUT")"
if [ "$KILL_CODE" -ne 0 ] || [ "$KILL_STATUS" != "KILLED" ]; then
  STILL_ALIVE=""
  for MAIN_PID in $(printf '%s' "$MAINS" | tr ',' ' '); do
    kill -0 "$MAIN_PID" 2>/dev/null && STILL_ALIVE="$STILL_ALIVE $MAIN_PID"
  done
  if [ -n "$STILL_ALIVE" ]; then
    say "RESTART FAILED - restart-unity.sh --no-launch exited $KILL_CODE (${KILL_STATUS:-no status}) and the Editor still runs (pid${STILL_ALIVE}); nothing reopened"
    exit 2
  fi
  say "WARNING: restart-unity.sh --no-launch exited $KILL_CODE (${KILL_STATUS:-no status}), but the Editor is gone - reopening it"
fi
RESTART_OUT="$(bash "$RESTART_SCRIPT" --open-only --project "$REPO_ROOT" 2>&1)"
RESTART_CODE=$?
[ -n "$RESTART_OUT" ] && printf '%s\n' "$RESTART_OUT" | sed '/^[[:space:]]*$/d; s/^/  /'
RESTART_STATUS="$(last_line "$RESTART_OUT")"
if [ "$RESTART_CODE" -ne 0 ]; then
  # Killed, but the reopen reported an error (e.g. no new process within its 10s): it may still come up.
  say "WARNING: restart-unity.sh --open-only exited $RESTART_CODE (${RESTART_STATUS:-no status}) after the kill - waiting to see whether a new Editor comes up"
fi

# up | up-fixed | not-awaited | gone | timeout
wait_editor_up() {
  local has_bridge=0 registry start fixed ready=0 gone=0 ids id registered
  [ "$BOOT_WAIT" -gt 0 ] || { echo "not-awaited"; return; }
  grep -q "\"$MCP_PLUGIN\"" "$REPO_ROOT/Packages/manifest.json" 2>/dev/null && has_bridge=1
  # The bridge's instance registry (MCPInstanceRegistry.cs): one entry per Editor, written once its HTTP
  # server is listening. Reading it is not a bridge call.
  registry="$HOME/.local/share/UnityMCP/instances.json"
  start=$(date +%s)
  fixed=$NO_PLUGIN_WAIT_SECONDS
  [ "$BOOT_WAIT" -lt "$fixed" ] && fixed=$BOOT_WAIT
  while [ $(( $(date +%s) - start )) -lt "$BOOT_WAIT" ]; do
    sleep "$POLL_SECONDS"
    ids="$(run_measure mains | tr ',' ' ')"
    if [ -z "${ids// /}" ]; then
      ready=0
      gone=$((gone + 1))
      [ "$gone" -ge "$GONE_POLLS" ] && { echo "gone"; return; }
      continue
    fi
    gone=0
    if [ "$has_bridge" -eq 0 ]; then
      [ $(( $(date +%s) - start )) -ge "$fixed" ] && { echo "up-fixed"; return; }
      continue
    fi
    registered=0
    for id in $ids; do
      grep -Eq "\"processId\"[[:space:]]*:[[:space:]]*$id([^0-9]|\$)" "$registry" 2>/dev/null && registered=1
    done
    if [ "$registered" -eq 1 ]; then
      ready=$((ready + 1))
      [ "$ready" -ge "$READY_POLLS" ] && { echo "up"; return; }
    else
      ready=0
    fi
  done
  echo "timeout"
}

WAIT_START=$(date +%s)
STATE="$(wait_editor_up)"
TOOK=$(( $(date +%s) - WAIT_START ))

# A fresh Editor that is ALREADY over the limit would be restarted before every task for nothing: remember it.
if [ "$STATE" = "up" ] || [ "$STATE" = "up-fixed" ]; then
  IFS='|' read -r F_MAINS F_EKB F_CKB _ _ _ _ F_START _ <<<"$(run_measure measure)"
  F_TOTAL_KB="$(awk -v a="${F_EKB:-0}" -v b="${F_CKB:-0}" 'BEGIN { printf "%.0f", a + b }')"
  if [ -n "$STATE_PATH" ] && [ -n "${F_MAINS:-}" ] && [ "${F_MAINS#*,}" = "$F_MAINS" ] \
      && awk -v t="$F_TOTAL_KB" -v g="$LIMIT_GB" 'BEGIN { exit !(t >= g * 1048576) }'; then
    printf '%s %s %s\n' "$F_MAINS" "${F_START:-0}" "$(awk -v k="$F_TOTAL_KB" 'BEGIN { printf "%.0f", k * 1024 }')" > "$STATE_PATH"
    say "WARNING - the fresh Editor already holds $(kb_to_gb "$F_TOTAL_KB") GB, at or above the limit: $ENV_NAME is too low for this project, so it is not restarted again until it holds 50% more"
  elif [ -n "$STATE_PATH" ]; then
    rm -f "$STATE_PATH"
  fi
fi

case "$STATE" in
  up)          say "OK - the new Editor is up (Unity MCP bridge registered) after ${TOOK}s"; exit 3 ;;
  up-fixed)    say "OK - gave the new Editor ${TOOK}s to boot (no $MCP_PLUGIN in Packages/manifest.json to confirm it)"; exit 3 ;;
  not-awaited)
    if [ "$RESTART_CODE" -ne 0 ]; then
      say "RESTART FAILED - the Editor was killed and restart-unity.sh --open-only reported an error (${RESTART_STATUS:-no status}); boot not awaited (--boot-wait 0)"
      exit 2
    fi
    say "restarted - boot not awaited (--boot-wait 0)"; exit 3 ;;
  gone)
    if [ "$RESTART_CODE" -ne 0 ]; then
      say "RESTART FAILED - the Editor was killed but no new Editor came up for this project after ${TOOK}s (restart-unity.sh --open-only: ${RESTART_STATUS:-no status})"
      exit 2
    fi
    say "WARNING - the new Editor exited while booting (no Unity process for this project after ${TOOK}s)"; exit 4 ;;
  *)           say "WARNING - the new Editor did not register its Unity MCP bridge within ${BOOT_WAIT}s (still booting, or held by a dialog) - the task starts anyway"; exit 4 ;;
esac
