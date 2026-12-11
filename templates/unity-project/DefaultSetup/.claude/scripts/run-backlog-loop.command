#!/bin/bash
# Double-clickable launcher (macOS Finder) for the backlog loop.
# Finder opens .command files in Terminal and runs them. We resolve our own
# location so it works no matter what the current directory is.
#
# Edit the defaults below, or run run-backlog-loop.sh directly for full flags.

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# --- defaults (change these to taste) -------------------------------------------
# Auto mode picks the next task's [XS]/[S]/[M]/[L] tier from BACKLOG.md before
# opening each task window (quality-first map):
#   XS/S/M/L -> opus
AUTO_MODEL_BY_TIER=1

# Used only when AUTO_MODEL_BY_TIER=0.
MODEL="opus"                # "" = CLI default; e.g. opus / fable
EFFORT="xhigh"              # low | medium | high | xhigh; "" = CLI default
# Where the agent works.
#   current  - THIS checkout, commits onto the branch already checked out. Keeps the
#              compile check and the runtime smoke gate, but do not edit files while
#              the loop runs (the agent stages with `git add -A`).
#   worktree - a sibling checkout on agent/dev-<base>, so you keep working. Costs BOTH
#              Unity gates (no .sln, no Editor there) - merge and run /compile-check.
MODE="current"

MAX_ITERATIONS=100
# Unity RAM guard (current mode): restart this project's Unity Editor before a task when it holds
# at least this many GB (exported as BACKLOG_UNITY_RAM_LIMIT_GB; 0 = off). "" keeps whatever your
# shell profile exports (unset = 10).
UNITY_RAM_LIMIT_GB=""
THINKING_TOKENS=10000
XS_THINKING_TOKENS=3000
S_THINKING_TOKENS=6000
M_THINKING_TOKENS=10000
L_THINKING_TOKENS=10000
# --------------------------------------------------------------------------------

[ -n "$UNITY_RAM_LIMIT_GB" ] && export BACKLOG_UNITY_RAM_LIMIT_GB="$UNITY_RAM_LIMIT_GB"

echo "Starting backlog loop..."
echo "  unity RAM limit=${BACKLOG_UNITY_RAM_LIMIT_GB:-10} GB (restart the Editor before a task at or above it; 0 = off)"
if [ "$AUTO_MODEL_BY_TIER" -eq 1 ]; then
    echo "  model=<auto by task tier>  max-iterations=$MAX_ITERATIONS"
    echo "  thinking: XS=$XS_THINKING_TOKENS S=$S_THINKING_TOKENS M=$M_THINKING_TOKENS L=$L_THINKING_TOKENS"
else
    echo "  model=${MODEL:-<default>}  effort=${EFFORT:-<default>}  max-iterations=$MAX_ITERATIONS  thinking=$THINKING_TOKENS"
fi
echo ""

ARGS=(--max-iterations "$MAX_ITERATIONS" --mode "$MODE")
if [ "$AUTO_MODEL_BY_TIER" -eq 1 ]; then
    ARGS+=(--auto-model-by-tier)
    ARGS+=(--xs-thinking-tokens "$XS_THINKING_TOKENS")
    ARGS+=(--s-thinking-tokens "$S_THINKING_TOKENS")
    ARGS+=(--m-thinking-tokens "$M_THINKING_TOKENS")
    ARGS+=(--l-thinking-tokens "$L_THINKING_TOKENS")
else
    ARGS+=(--thinking-tokens "$THINKING_TOKENS")
    [ -n "$MODEL" ] && ARGS+=(--model "$MODEL")
    [ -n "$EFFORT" ] && ARGS+=(--effort "$EFFORT")
fi

bash "$DIR/run-backlog-loop.sh" "${ARGS[@]}"
status=$?

echo ""
if [ $status -eq 0 ]; then
    echo "✅ Loop finished. You can close this window."
else
    echo "❌ Loop exited with status $status. See messages above."
fi
echo ""
read -n 1 -s -r -p "Press any key to close..."
echo ""
exit $status
