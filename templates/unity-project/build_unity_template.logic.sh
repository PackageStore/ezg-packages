#!/usr/bin/env bash
set -euo pipefail

# When launched through the thin bootstrap (build_unity_template.sh), the real logic lives in a
# cache folder, so BASH_SOURCE would point there instead of the user's folder. The bootstrap passes
# the original location via EZG_SCRIPT_DIR/EZG_SCRIPT_NAME. Standalone runs fall back to BASH_SOURCE.
SCRIPT_NAME="${EZG_SCRIPT_NAME:-$(basename "$0")}"
SCRIPT_DIR="${EZG_SCRIPT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
ROOT_BASH_PID="${BASHPID:-$$}"

DEFAULT_PROJECT_NAME="UnityTemplateProject"
PROJECT_NAME_OVERRIDE=""
PROJECT_PATH="$SCRIPT_DIR/$DEFAULT_PROJECT_NAME"
PROJECT_PATH_PROVIDED=0
PACKAGE_TEMPLATE_DIR="$SCRIPT_DIR/PackageTemplate"
# Folder whose contents are force-copied into the new project so our baked-in defaults always win:
# DefaultSetup/ProjectSettings/ overwrites the project's ProjectSettings (tags/build settings), and
# any other top-level entries (.claude/, .mcp.json, CLAUDE.md, ...) are copied into the project root.
# The `.agents/` link view is NOT among them -- it is created by the project's own bootstrap, because a
# symlink cannot survive a tarball on Windows and dereferencing it would ship a copy that drifts.
# ensure_default_setup() repoints this to a server copy when there is no local DefaultSetup/ beside the
# bootstrap (a fresh machine only has the bootstrap + manifest).
DEFAULT_SETUP_DIR="$SCRIPT_DIR/DefaultSetup"
# Set to 1 once we reach the build phase so the EXIT trap can guarantee the DefaultSetup overwrite
# runs even when an earlier step (e.g. resolve_packages) dies. apply_default_setup is safe to call
# repeatedly (best-effort cp), so we apply it both before and after the Unity pass.
APPLY_DEFAULT_SETUP_PENDING=0
# Set to 1 only when resolve_packages aborts on a real package-resolution failure. In that case we
# KEEP the download cache (so a retry does not re-fetch); every other exit path clears it.
PACKAGE_RESOLUTION_FAILED=0
# One-shot guards so the EXIT-trap backstops do not repeat work the success path already did.
LAUNCHER_RAN=0
CACHE_CLEANED=0
# Set to 1 once a DefaultSetup overwrite has copied successfully, so the EXIT-trap backstop does not
# re-run apply_default_setup after the cache (its source on a fresh machine) was already cleaned.
DEFAULT_SETUP_OK=0
# Per-project files that DefaultSetup ships as PLACEHOLDERS and this script fills in once (see
# personalize_default_setup). apply_default_setup runs up to three times per build and force-copies the
# whole DefaultSetup root, so without this list the second copy would hand a re-run project its
# placeholders back and throw away whatever the developer tuned. Paths are relative to the project root.
DEFAULT_SETUP_PRESERVE=(".claude/project-profile.json" ".mcp.json")
# One-shot guard: the generated project is bootstrapped (link view + git init + backlog + UI kit) exactly
# once per run, on whichever path gets there first -- the success path or the EXIT-trap backstop.
AGENT_BOOTSTRAP_RAN=0
# GitLab group for .mcp.json's GITLAB_PROJECT_ID. The project half is known (it is the project name);
# the group is not, so it stays the literal YOUR_GROUP unless the environment names one.
EZG_GITLAB_GROUP="${EZG_GITLAB_GROUP:-}"
TEMPLATE_FILE="$SCRIPT_DIR/unity-template.json"
TEMPLATE_FILE_PROVIDED=0
# By default the script fetches the latest published manifest from the server every run. Pass
# --template-file <path> (or --template-url "") to build from the local unity-template.json.
DEFAULT_TEMPLATE_URL="https://upm-registry-worker.developer-a1f.workers.dev/template/latest.json"
TEMPLATE_URL="${UNITY_TEMPLATE_URL:-$DEFAULT_TEMPLATE_URL}"
# Gateway that authenticates the developer (Google, company domain only) and serves everything the
# build downloads. Every request to this host carries a bearer token; anything else (git deps, Unity's
# own registry) is untouched.
DEFAULT_GATEWAY_URL="https://upm-registry-worker.developer-a1f.workers.dev"
GATEWAY_URL="${EZG_GATEWAY_URL:-$DEFAULT_GATEWAY_URL}"
GATEWAY_URL="${GATEWAY_URL%/}"
# Where the session token is cached between runs. One token per machine, reused until it expires or
# an admin revokes it.
EZG_CRED_DIR="${EZG_CRED_DIR:-$HOME/.ezg}"
EZG_CRED_FILE="$EZG_CRED_DIR/credentials.json"
# Pre-set by CI (a service token issued from /admin/tokens); when present the script never opens a
# browser and fails loudly instead of waiting for a human.
EZG_TOKEN="${EZG_TOKEN:-}"
EZG_TOKEN_IS_SERVICE=0
# Escape hatch for a fully local build (--no-auth or EZG_SKIP_AUTH=1): skips sign-in entirely.
SKIP_AUTH="${EZG_SKIP_AUTH:-0}"
# Cache for the one /auth/config probe per run: "1" = the server refuses anonymous callers, "0" = it
# still serves them. Empty until asked.
AUTH_ENFORCED=""
# Skip the probe and demand a real sign-in whatever the server says. --login sets it, and the publish
# step rewrites the default to 1 in every copy it uploads: the one behind /boot/ and, since the
# migration window closed, the one the pre-gate bootstrap still pulls from r2.dev. So the bootstrap a
# machine happens to keep no longer decides whether its user logs in -- publishing with
# --legacy-open is what puts the sign-in-optional copy back on the r2.dev key. Keep this line's exact
# shape; upload-unity-template-script.mjs matches it verbatim and fails the publish if it ever drifts.
AUTH_FORCE=0
# Unity reads the registry token from here. UPM_USER_CONFIG_PATH is Unity's own override and is
# honoured when set, which also makes this testable without touching the developer's real config.
UPM_CONFIG_FILE="${UPM_USER_CONFIG_PATH:-$HOME/.upmconfig.toml}"
DOWNLOAD_CACHE_DIR="$SCRIPT_DIR/.ezg-cache"
DOWNLOAD_CACHE_DIR_CUSTOM=0
DOWNLOAD_CACHE_DIR_PREEXISTED=0
KEEP_DOWNLOAD_CACHE="${KEEP_DOWNLOAD_CACHE:-0}"
UNITY_PATH_OVERRIDE="${UNITY_PATH:-}"
UNITY_VERSION_OVERRIDE="${UNITY_VERSION:-}"
# Highest Unity major.minor line this template has been validated against. When a detected or selected
# Unity version's major.minor is greater than this cap, choose_unity prints a warning (the build still
# proceeds -- it never blocks). Only the first two version segments are compared, e.g. 6000.3. Override
# with --unity-version-cap or UNITY_VERSION_CAP.
DEFAULT_UNITY_VERSION_CAP="6000.3"
UNITY_VERSION_CAP="${UNITY_VERSION_CAP:-$DEFAULT_UNITY_VERSION_CAP}"
SELECT_UNITY=0
SKIP_IMPORT=0
# "login"/"logout" make the script do just that and exit -- handy for re-authenticating a machine
# without rebuilding a project.
AUTH_ACTION=""
# Unity build target baked into the generated project launcher (.command/.bat). When left empty it
# defaults per host OS below (Windows -> Android, macOS -> iOS). Override with --build-target or
# BUILD_TARGET to force a specific target regardless of host.
BUILD_TARGET="${BUILD_TARGET:-}"
PAUSE_ON_EXIT="${PAUSE_ON_EXIT:-auto}"
# After a successful build, auto-run the generated launcher (.command on macOS, .bat on Windows) to
# open the freshly created project in Unity. Disable with --no-launch or AUTO_LAUNCH=0 (CI/headless).
AUTO_LAUNCH="${AUTO_LAUNCH:-1}"
LAUNCHER_PATH=""
SCRIPT_SUCCEEDED=0
INSTALL_CURRENT_STEP=0
INSTALL_TOTAL_STEPS=0
MANIFEST_PACKAGE_COUNT=0
UNITYPACKAGE_COUNT=0
PROGRESS_BAR_WIDTH=30

# Persistent transcript so the messages survive after the window scrolls or closes.
BUILD_RUN_LOG="${BUILD_RUN_LOG:-$SCRIPT_DIR/build_unity_template.last-run.log}"
: >"$BUILD_RUN_LOG" 2>/dev/null || true

usage() {
  cat <<USAGE
Usage:
  ./$SCRIPT_NAME [project-path]
  ./$SCRIPT_NAME --project-path <path> [options]
  ./$SCRIPT_NAME --project-name <name> [options]

Options:
  --project-name <name>          Create/update a sibling folder next to this script.
  --project-path <path>          Unity project path to create/update.
  --unity-path <path>            Exact Unity executable to use.
  --unity-version <version>      Prefer an installed Unity version, for example 2022.3.62f1.
  --unity-version-cap <version>  Warn when the chosen Unity is newer than this major.minor cap (default 6000.3).
  --template-file <path>         Build from this local Unity template JSON (forces local; skips the server).
  --template-url <url>           Download Unity template JSON from this URL (default: published latest.json).
  --package-template-dir <path>  Folder containing .unitypackage and local .tgz files.
  --download-cache-dir <path>    Folder used for downloaded template files.
  --keep-cache                   Keep downloaded cache files after a successful run.
  --select-unity                 Force Unity version selection even in non-interactive runs.
  --skip-import                  Only create/update project and manifest; skip .unitypackage import.
  --build-target <target>        Unity build target for the generated launcher (default by host OS: Windows=Android, macOS=iOS).
  --login                        Sign in (or refresh the cached session) and exit without building.
  --logout                       Revoke this machine's session and delete the cached token.
  --no-auth                      Skip Google sign-in (only works for a fully local --template-file build).
  --no-pause                     Do not wait for Enter before the window closes.
  --no-launch                    Do not auto-open the project in Unity after a successful build.
  -h, --help                     Show this help.

Environment overrides:
  UNITY_PATH=<path>              Same as --unity-path.
  UNITY_VERSION=<version>        Same as --unity-version.
  UNITY_VERSION_CAP=<version>    Same as --unity-version-cap (default 6000.3).
  BUILD_TARGET=<target>          Same as --build-target.
  UNITY_TEMPLATE_URL=<url>       Same as --template-url.
  KEEP_DOWNLOAD_CACHE=1          Same as --keep-cache.
  UNITY_HUB_EDITORS_DIR=<path>   Extra Unity Hub Editor folder to scan.
  AUTO_LAUNCH=0                  Same as --no-launch (default 1: open Unity after build).
  EZG_TOKEN=<token>              Service token for CI; skips the interactive browser sign-in.
  EZG_GATEWAY_URL=<url>          Override the authentication/download gateway (staging).
  EZG_SKIP_AUTH=1                Same as --no-auth.
  PAUSE_ON_EXIT=always|auto|never

Default interactive project folder:
  $DEFAULT_PROJECT_NAME
USAGE
}

log() {
  local line
  line="$(printf '[%s] %s' "$(date '+%H:%M:%S')" "$*")"
  printf '%s\n' "$line" >&2
  printf '%s\n' "$line" >>"$BUILD_RUN_LOG" 2>/dev/null || true
}

repeat_char() {
  local char="$1"
  local count="$2"
  local output=""
  local i

  for ((i = 0; i < count; i++)); do
    output="${output}${char}"
  done

  printf '%s' "$output"
}

render_step_progress_bar() {
  local label="$1"
  local tick="$2"
  local filled empty bar

  filled=$((tick % (PROGRESS_BAR_WIDTH + 1)))
  empty=$((PROGRESS_BAR_WIDTH - filled))
  bar="$(repeat_char "#" "$filled")$(repeat_char "." "$empty")"

  printf '\r\033[K[%s/%s] %s [%s] %ss' "$INSTALL_CURRENT_STEP" "$INSTALL_TOTAL_STEPS" "$label" "$bar" "$tick" >&2
}

begin_install_step() {
  INSTALL_CURRENT_STEP=$((INSTALL_CURRENT_STEP + 1))
  log "[$INSTALL_CURRENT_STEP/$INSTALL_TOTAL_STEPS] $*"
}

run_with_progress_bar() {
  local label="$1"
  local pid tick status
  shift

  if [ ! -t 2 ]; then
    "$@"
    return $?
  fi

  "$@" &
  pid="$!"
  tick=0

  while kill -0 "$pid" 2>/dev/null; do
    render_step_progress_bar "$label" "$tick"
    sleep 1
    tick=$((tick + 1))
  done

  if wait "$pid"; then
    status=0
  else
    status=$?
  fi

  printf '\r\033[K' >&2
  return "$status"
}

run_install_step_with_progress() {
  local label="$1"
  shift

  begin_install_step "$label"
  run_with_progress_bar "$label" "$@"
}

dump_unity_log() {
  local log_file="$1"

  [ -n "$log_file" ] || return 0

  if [ -f "$log_file" ]; then
    {
      printf '\n----- Last 60 lines of Unity log: %s -----\n' "$log_file"
      tail -n 60 "$log_file" || true
      printf '----- End of Unity log -----\n'
    } | tee -a "$BUILD_RUN_LOG" >&2 || true
  else
    printf '\nUnity log not found (Unity may have crashed before writing it): %s\n' "$log_file" | tee -a "$BUILD_RUN_LOG" >&2 || true
  fi
}

# Run a Unity batch step and, on failure, print the tail of its log so the
# error is visible instead of being hidden inside the project folder.
run_install_unity_step() {
  local label="$1"
  local log_file="$2"
  local status
  shift 2

  run_install_step_with_progress "$label" "$@" && status=0 || status=$?
  if [ "$status" -ne 0 ]; then
    dump_unity_log "$log_file"
  fi
  return "$status"
}

pause_before_close() {
  local status="$?"
  local os

  [ "${BASHPID:-$$}" = "$ROOT_BASH_PID" ] || return "$status"

  # Backstop: guarantee the DefaultSetup overwrite lands even when an earlier step died (e.g.
  # resolve_packages hitting a fatal package-resolution failure). Safe to repeat the copy if the
  # success path already applied it.
  if [ "$APPLY_DEFAULT_SETUP_PENDING" = "1" ] && [ "$DEFAULT_SETUP_OK" != "1" ]; then
    apply_default_setup || true
  fi

  # Backstop: a project that got its .claude/ but never got bootstrapped cannot run the agent system at
  # all (no link view -> Claude never finds the subagents). One-shot guarded, so this no-ops when the
  # success path already ran it.
  if [ "$APPLY_DEFAULT_SETUP_PENDING" = "1" ]; then
    bootstrap_agent_system || true
  fi

  # Backstop: open the project as long as its launcher exists, even if an earlier step failed (compile
  # errors clear when the Editor opens). One-shot guarded, so this no-ops if the success path ran it.
  run_launcher || true

  # Backstop: clear the download cache on every exit EXCEPT a package-resolution failure (there we keep
  # it so a retry can reuse what already downloaded). One-shot guarded; respects KEEP_DOWNLOAD_CACHE.
  if [ "$PACKAGE_RESOLUTION_FAILED" != "1" ]; then
    cleanup_download_cache || true
  fi

  [ "$PAUSE_ON_EXIT" != "never" ] || return "$status"

  os="$(uname -s 2>/dev/null || true)"
  if [ "$PAUSE_ON_EXIT" = "auto" ]; then
    case "$os" in
      MINGW*|MSYS*|CYGWIN*) ;;
      *) return "$status" ;;
    esac
  fi

  if [ "$SCRIPT_SUCCEEDED" -eq 1 ] && [ "$status" -eq 0 ]; then
    printf '\nDone. Press Enter to close this window...' >&2
  else
    printf '\nScript stopped before finishing. The full output was saved to:\n  %s\nRead it (or the message above), then press Enter to close this window...' "$BUILD_RUN_LOG" >&2
  fi

  if [ -r /dev/tty ]; then
    read -r _ </dev/tty || true
  elif [ -t 0 ]; then
    read -r _ || true
  else
    sleep 10
  fi

  return "$status"
}

trap pause_before_close EXIT

die() {
  printf 'ERROR: %s\n' "$*" >&2
  printf 'ERROR: %s\n' "$*" >>"$BUILD_RUN_LOG" 2>/dev/null || true
  exit 1
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --project-name)
      [ "$#" -ge 2 ] || die "--project-name requires a value"
      PROJECT_NAME_OVERRIDE="$2"
      PROJECT_PATH_PROVIDED=1
      shift 2
      ;;
    --project-path)
      [ "$#" -ge 2 ] || die "--project-path requires a value"
      PROJECT_PATH="$2"
      PROJECT_PATH_PROVIDED=1
      shift 2
      ;;
    --unity-path)
      [ "$#" -ge 2 ] || die "--unity-path requires a value"
      UNITY_PATH_OVERRIDE="$2"
      shift 2
      ;;
    --unity-version)
      [ "$#" -ge 2 ] || die "--unity-version requires a value"
      UNITY_VERSION_OVERRIDE="$2"
      shift 2
      ;;
    --unity-version-cap)
      [ "$#" -ge 2 ] || die "--unity-version-cap requires a value"
      UNITY_VERSION_CAP="$2"
      shift 2
      ;;
    --package-template-dir)
      [ "$#" -ge 2 ] || die "--package-template-dir requires a value"
      PACKAGE_TEMPLATE_DIR="$2"
      shift 2
      ;;
    --template-file)
      [ "$#" -ge 2 ] || die "--template-file requires a value"
      TEMPLATE_FILE="$2"
      TEMPLATE_FILE_PROVIDED=1
      shift 2
      ;;
    --template-url)
      [ "$#" -ge 2 ] || die "--template-url requires a value"
      TEMPLATE_URL="$2"
      shift 2
      ;;
    --download-cache-dir)
      [ "$#" -ge 2 ] || die "--download-cache-dir requires a value"
      DOWNLOAD_CACHE_DIR="$2"
      DOWNLOAD_CACHE_DIR_CUSTOM=1
      shift 2
      ;;
    --keep-cache)
      KEEP_DOWNLOAD_CACHE=1
      shift
      ;;
    --select-unity)
      SELECT_UNITY=1
      shift
      ;;
    --skip-import)
      SKIP_IMPORT=1
      shift
      ;;
    --build-target)
      [ "$#" -ge 2 ] || die "--build-target requires a value"
      BUILD_TARGET="$2"
      shift 2
      ;;
    --login)
      AUTH_ACTION="login"
      shift
      ;;
    --logout)
      AUTH_ACTION="logout"
      shift
      ;;
    --no-auth)
      SKIP_AUTH=1
      shift
      ;;
    --no-pause)
      PAUSE_ON_EXIT="never"
      shift
      ;;
    --no-launch)
      AUTO_LAUNCH=0
      shift
      ;;
    -h|--help)
      PAUSE_ON_EXIT="never"
      usage
      exit 0
      ;;
    --*)
      die "Unknown option: $1"
      ;;
    *)
      PROJECT_PATH="$1"
      PROJECT_PATH_PROVIDED=1
      shift
      ;;
  esac
done

detect_os() {
  case "$(uname -s)" in
    Darwin*) printf 'macos' ;;
    MINGW*|MSYS*|CYGWIN*) printf 'windows' ;;
    *) die "Only Windows Git Bash/MSYS/Cygwin and macOS are supported by this script" ;;
  esac
}

OS_NAME="$(detect_os)"

# Pick the default launcher build target from the host OS unless one was given explicitly.
if [ -z "$BUILD_TARGET" ]; then
  case "$OS_NAME" in
    windows) BUILD_TARGET="Android" ;;
    macos) BUILD_TARGET="iOS" ;;
  esac
fi

case "$BUILD_TARGET" in
  *[!A-Za-z0-9]*|"")
    die "Invalid --build-target '$BUILD_TARGET'. Use a Unity build target name like Android, iOS, StandaloneOSX, StandaloneWindows64, or WebGL."
    ;;
esac

to_unix_path() {
  if [ "$OS_NAME" = "windows" ] && command -v cygpath >/dev/null 2>&1; then
    cygpath -u "$1"
  else
    printf '%s\n' "$1"
  fi
}

to_unity_arg_path() {
  if [ "$OS_NAME" = "windows" ] && command -v cygpath >/dev/null 2>&1; then
    cygpath -w "$1"
  else
    printf '%s\n' "$1"
  fi
}

abspath() {
  local target="$1"
  local dir base
  if [ -d "$target" ]; then
    (cd "$target" && pwd)
  else
    dir="$(dirname "$target")"
    base="$(basename "$target")"
    (cd "$dir" && printf '%s/%s\n' "$(pwd)" "$base")
  fi
}

trim_text() {
  printf '%s' "$1" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//'
}

validate_project_name() {
  local name="$1"
  [ -n "$name" ] || return 1

  case "$name" in
    "."|".."|*[\\/:\*\?\"\<\>\|]*)
      return 1
      ;;
  esac

  return 0
}

project_path_from_name() {
  local name
  name="$(trim_text "$1")"
  validate_project_name "$name" || die "Invalid project name: '$1'. Avoid empty names and these characters: / \\ : * ? \" < > |"
  printf '%s/%s\n' "$SCRIPT_DIR" "$name"
}

prompt_project_name() {
  local project_name

  if [ "$PROJECT_PATH_PROVIDED" -eq 1 ]; then
    if [ -n "$PROJECT_NAME_OVERRIDE" ]; then
      PROJECT_PATH="$(project_path_from_name "$PROJECT_NAME_OVERRIDE")"
    fi
    return 0
  fi

  while true; do
    printf 'Project name [%s]: ' "$DEFAULT_PROJECT_NAME" >&2

    if read -r project_name; then
      project_name="$(trim_text "$project_name")"
    else
      project_name=""
    fi

    [ -n "$project_name" ] || project_name="$DEFAULT_PROJECT_NAME"

    if validate_project_name "$project_name"; then
      PROJECT_PATH="$SCRIPT_DIR/$project_name"
      return 0
    fi

    printf 'Invalid project name. Avoid empty names and these characters: / \\ : * ? " < > |\n' >&2
  done
}

unity_version_from_path() {
  local path="$1"
  case "$path" in
    *"/Hub/Editor/"*"/Editor/Unity.exe")
      printf '%s\n' "$path" | sed -E 's#.*Hub/Editor/([^/]+)/Editor/Unity\.exe#\1#'
      ;;
    *"/Hub/Editor/"*"/Unity.app/Contents/MacOS/Unity")
      printf '%s\n' "$path" | sed -E 's#.*Hub/Editor/([^/]+)/Unity\.app/Contents/MacOS/Unity#\1#'
      ;;
    *"/Editor/Unity.exe")
      printf '%s\n' "$path" | sed -E 's#^.*/([^/]+)/Editor/Unity\.exe#\1#'
      ;;
    *"/Unity.app/Contents/MacOS/Unity")
      printf '%s\n' "$path" | sed -E 's#^.*/([^/]+)/Unity\.app/Contents/MacOS/Unity#\1#'
      ;;
    *)
      printf 'unknown'
      ;;
  esac
}

add_unity_candidate() {
  local executable="$1"
  [ -n "$executable" ] || return 0
  executable="$(to_unix_path "$executable")"
  [ -x "$executable" ] || [ -f "$executable" ] || return 0
  printf '%s|%s\n' "$(unity_version_from_path "$executable")" "$executable"
}

find_unity_candidates() {
  local candidate dir drive raw

  if [ "$OS_NAME" = "macos" ]; then
    for dir in \
      "${UNITY_HUB_EDITORS_DIR:-}" \
      "/Applications/Unity/Hub/Editor" \
      "$HOME/Applications/Unity/Hub/Editor"; do
      [ -n "$dir" ] || continue
      [ -d "$dir" ] || continue
      for candidate in "$dir"/*/Unity.app/Contents/MacOS/Unity; do
        [ -e "$candidate" ] && add_unity_candidate "$candidate"
      done
    done

    add_unity_candidate "/Applications/Unity/Unity.app/Contents/MacOS/Unity"
    return 0
  fi

  if [ -n "${UNITY_HUB_EDITORS_DIR:-}" ]; then
    dir="$(to_unix_path "$UNITY_HUB_EDITORS_DIR")"
    if [ -d "$dir" ]; then
      for candidate in "$dir"/*/Editor/Unity.exe; do
        [ -e "$candidate" ] && add_unity_candidate "$candidate"
      done
    fi
  fi

  for drive in /c /d /e; do
    for dir in \
      "$drive/Program Files/Unity/Hub/Editor" \
      "$drive/Program Files (x86)/Unity/Hub/Editor"; do
      [ -d "$dir" ] || continue
      for candidate in "$dir"/*/Editor/Unity.exe; do
        [ -e "$candidate" ] && add_unity_candidate "$candidate"
      done
    done
  done

  if command -v powershell.exe >/dev/null 2>&1; then
    powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "\
      \$paths = @();\
      \$roots = @(\$env:ProgramFiles, \${env:ProgramFiles(x86)}, \$env:ProgramW6432);\
      foreach (\$root in \$roots) {\
        if (-not [string]::IsNullOrWhiteSpace(\$root)) {\
          \$paths += Join-Path \$root 'Unity\\Hub\\Editor\\*\\Editor\\Unity.exe';\
        }\
      }\
      if (-not [string]::IsNullOrWhiteSpace(\$env:LOCALAPPDATA)) {\
        \$paths += Join-Path \$env:LOCALAPPDATA 'Programs\\Unity\\Hub\\Editor\\*\\Editor\\Unity.exe';\
      }\
      foreach (\$p in \$paths) {\
        Get-ChildItem -Path \$p -ErrorAction SilentlyContinue | ForEach-Object { \$_.FullName }\
      }" \
      | tr -d '\r' \
      | while IFS= read -r raw; do add_unity_candidate "$raw"; done

    powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "\
      \$registryRoots = @(\
        'HKLM:\\SOFTWARE\\Unity Technologies\\Installer',\
        'HKCU:\\SOFTWARE\\Unity Technologies\\Installer',\
        'HKLM:\\SOFTWARE\\WOW6432Node\\Unity Technologies\\Installer',\
        'HKCU:\\SOFTWARE\\WOW6432Node\\Unity Technologies\\Installer'\
      );\
      foreach (\$root in \$registryRoots) {\
        if (Test-Path \$root) {\
          Get-ChildItem \$root -ErrorAction SilentlyContinue | Where-Object { \$_.PSChildName -like 'Unity *' } | ForEach-Object {\
            \$props = Get-ItemProperty \$_.PSPath -ErrorAction SilentlyContinue;\
            \$location = \$props.'Location x64';\
            if (-not [string]::IsNullOrWhiteSpace(\$location)) {\
              Join-Path \$location 'Editor\\Unity.exe';\
            }\
          }\
        }\
      }" \
      | tr -d '\r' \
      | while IFS= read -r raw; do add_unity_candidate "$raw"; done
  fi
}

# Return 0 when a Unity version string's major.minor is strictly greater than UNITY_VERSION_CAP.
# Only the first two segments are compared (e.g. 6000.4 vs the 6000.3 cap); the patch/build suffix
# is ignored. Non-numeric or unparsable versions (e.g. "unknown") are treated as not-over.
unity_version_exceeds_cap() {
  local version="$1"
  local cap="${UNITY_VERSION_CAP:-}"
  local v_major v_minor c_major c_minor

  [ -n "$version" ] || return 1
  [ -n "$cap" ] || return 1

  v_major="${version%%.*}"
  v_minor="${version#*.}"; v_minor="${v_minor%%.*}"
  c_major="${cap%%.*}"
  c_minor="${cap#*.}"; c_minor="${c_minor%%.*}"

  # Require plain integers on both sides; otherwise we cannot compare, so do not warn.
  case "${v_major}:${v_minor}:${c_major}:${c_minor}" in
    *[!0-9:]*|*::*) return 1 ;;
  esac

  if [ "$v_major" -gt "$c_major" ]; then
    return 0
  fi
  if [ "$v_major" -eq "$c_major" ] && [ "$v_minor" -gt "$c_minor" ]; then
    return 0
  fi
  return 1
}

# Print a warning (to stderr, so it never pollutes the captured Unity path) when the given version
# is newer than the tested cap. Best-effort: silent when the version is at/under the cap.
warn_if_unity_over_cap() {
  local version="$1"
  if unity_version_exceeds_cap "$version"; then
    log "WARNING: Unity $version is newer than the tested cap $UNITY_VERSION_CAP. This template is validated up to Unity $UNITY_VERSION_CAP; newer versions may not work correctly."
  fi
}

choose_unity() {
  local candidates selected selected_path match_count prompt_index line version path default_index

  if [ -n "$UNITY_PATH_OVERRIDE" ]; then
    selected="$(to_unix_path "$UNITY_PATH_OVERRIDE")"
    [ -f "$selected" ] || die "UNITY_PATH does not point to a Unity executable: $UNITY_PATH_OVERRIDE"
    warn_if_unity_over_cap "$(unity_version_from_path "$selected")"
    printf '%s\n' "$selected"
    return 0
  fi

  candidates="$(find_unity_candidates | awk '!seen[$0]++')"
  [ -n "$candidates" ] || die "No Unity installation detected. Set UNITY_PATH or UNITY_HUB_EDITORS_DIR and run again."

  if sort -V </dev/null >/dev/null 2>&1; then
    candidates="$(printf '%s\n' "$candidates" | sort -t '|' -k1,1V)"
  else
    candidates="$(printf '%s\n' "$candidates" | sort)"
  fi
  line="$(printf '%s\n' "$candidates" | tail -n 1)"

  log "Detected Unity versions:"
  prompt_index=0
  while IFS='|' read -r version path; do
    [ -n "$version" ] || continue
    prompt_index=$((prompt_index + 1))
    if unity_version_exceeds_cap "$version"; then
      printf '  %d) %s   [WARNING: newer than tested cap %s]\n' "$prompt_index" "$version" "$UNITY_VERSION_CAP" >&2
    else
      printf '  %d) %s\n' "$prompt_index" "$version" >&2
    fi
  done < <(printf '%s\n' "$candidates")

  if [ -n "$UNITY_VERSION_OVERRIDE" ]; then
    match_count="$(printf '%s\n' "$candidates" | awk -F'|' -v version="$UNITY_VERSION_OVERRIDE" '$1 == version { count++ } END { print count + 0 }')"
    [ "$match_count" -gt 0 ] || die "Unity version '$UNITY_VERSION_OVERRIDE' was not found."
    warn_if_unity_over_cap "$UNITY_VERSION_OVERRIDE"
    printf '%s\n' "$candidates" | awk -F'|' -v version="$UNITY_VERSION_OVERRIDE" '$1 == version { print $2; exit }'
    return 0
  fi

  if [ "$SELECT_UNITY" -eq 1 ] || [ -t 0 ]; then
    default_index="$(printf '%s\n' "$candidates" | awk 'END { print NR }')"

    while true; do
      printf 'Select Unity number [%s]: ' "$default_index" >&2
      if read -r selected; then
        selected="$(trim_text "$selected")"
      else
        selected=""
      fi
      [ -n "$selected" ] || selected="$default_index"

      selected_path="$(printf '%s\n' "$candidates" | awk -F'|' -v n="$selected" 'NR == n { print $2; exit }')"
      if [ -n "$selected_path" ]; then
        warn_if_unity_over_cap "$(unity_version_from_path "$selected_path")"
        printf '%s\n' "$selected_path"
        return 0
      fi

      printf 'Invalid selection. Please enter a number from 1 to %s.\n' "$default_index" >&2
    done
  fi

  warn_if_unity_over_cap "$(printf '%s\n' "$line" | awk -F'|' '{ print $1 }')"
  printf '%s\n' "$line" | awk -F'|' '{ print $2 }'
}

find_python() {
  local candidate
  for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" - <<'PY' >/dev/null 2>&1
import json
PY
    then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  return 1
}

count_manifest_dependencies_with_python() {
  local python_bin="$1"
  # tr -d '\r': Python print() emits CRLF on Windows; strip the CR so callers (read / $(...) /
  # arithmetic) never see a trailing carriage return, mirroring the PowerShell helpers below.
  "$python_bin" - "$TEMPLATE_FILE" <<'PY' | tr -d '\r'
import json
import sys

with open(sys.argv[1], "r", encoding="utf-8-sig") as handle:
    template = json.load(handle)

dependencies = template.get("dependencies", {})
if not isinstance(dependencies, dict):
    raise SystemExit("unity-template.json field 'dependencies' must be an object")

print(len(dependencies))
PY
}

count_manifest_dependencies_with_powershell() {
  local template_arg
  template_arg="$(to_unity_arg_path "$TEMPLATE_FILE")"

  TEMPLATE_FILE_FOR_COUNT="$template_arg" powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "\
    \$path = \$env:TEMPLATE_FILE_FOR_COUNT;\
    \$template = Get-Content -Raw \$path | ConvertFrom-Json;\
    if (\$null -eq \$template.dependencies) {\
      Write-Output 0;\
    } else {\
      Write-Output @(\$template.dependencies.PSObject.Properties).Count;\
    }" | tr -d '\r'
}

count_manifest_dependencies() {
  local python_bin

  if python_bin="$(find_python)"; then
    count_manifest_dependencies_with_python "$python_bin"
    return 0
  fi

  if [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    count_manifest_dependencies_with_powershell
    return 0
  fi

  die "Cannot read unity-template.json because neither Python nor PowerShell is available."
}

list_template_files_with_python() {
  local python_bin="$1"
  local file_kind="$2"
  # tr -d '\r': strip Windows CRLF so the trailing field (sha256) never carries a CR into the
  # fileName|url|sha256 split, which would break checksum verification.
  "$python_bin" - "$TEMPLATE_FILE" "$file_kind" <<'PY' | tr -d '\r'
import json
import sys

template_file, file_kind = sys.argv[1:3]

with open(template_file, "r", encoding="utf-8-sig") as handle:
    template = json.load(handle)

files = template.get("files", {})
if files is None:
    files = {}
if not isinstance(files, dict):
    raise SystemExit("unity-template.json field 'files' must be an object")

entries = files.get(file_kind, [])
if entries is None:
    entries = []
if not isinstance(entries, list):
    raise SystemExit(f"unity-template.json field 'files.{file_kind}' must be an array")

for entry in entries:
    if not isinstance(entry, dict):
        raise SystemExit(f"Each item in 'files.{file_kind}' must be an object")
    file_name = entry.get("fileName", "")
    if not isinstance(file_name, str) or not file_name:
        raise SystemExit(f"Each item in 'files.{file_kind}' must include fileName")
    url = entry.get("url", "")
    sha256 = entry.get("sha256", "")
    print(f"{file_name}|{url or ''}|{sha256 or ''}")
PY
}

list_template_files_with_powershell() {
  local file_kind="$1"
  local template_arg
  template_arg="$(to_unity_arg_path "$TEMPLATE_FILE")"

  TEMPLATE_FILE_FOR_LIST="$template_arg" TEMPLATE_FILE_KIND="$file_kind" powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "\
    \$template = Get-Content -Raw \$env:TEMPLATE_FILE_FOR_LIST | ConvertFrom-Json;\
    \$files = \$template.files;\
    if (\$null -eq \$files) { exit 0 }\
    \$property = \$files.PSObject.Properties[\$env:TEMPLATE_FILE_KIND];\
    if (\$null -eq \$property) { exit 0 }\
    \$entries = \$property.Value;\
    if (\$null -eq \$entries) { exit 0 }\
    foreach (\$entry in @(\$entries)) {\
      \$fileName = [string]\$entry.fileName;\
      if ([string]::IsNullOrWhiteSpace(\$fileName)) { throw \"Each item in files.\$env:TEMPLATE_FILE_KIND must include fileName\" }\
      \$url = [string]\$entry.url;\
      \$sha256 = [string]\$entry.sha256;\
      Write-Output (\$fileName + \"|\" + \$url + \"|\" + \$sha256);\
    }" | tr -d '\r'
}

list_template_files() {
  local file_kind="$1"
  local python_bin

  if python_bin="$(find_python)"; then
    list_template_files_with_python "$python_bin" "$file_kind"
    return 0
  fi

  if [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    list_template_files_with_powershell "$file_kind"
    return 0
  fi

  die "Cannot read unity-template.json files because neither Python nor PowerShell is available."
}

calculate_sha256() {
  local path="$1"

  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$path" | awk '{ print tolower($1) }'
    return 0
  fi

  if command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$path" | awk '{ print tolower($1) }'
    return 0
  fi

  if [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    FILE_FOR_HASH="$(to_unity_arg_path "$path")" powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "\
      (Get-FileHash -Algorithm SHA256 -LiteralPath \$env:FILE_FOR_HASH).Hash.ToLowerInvariant()" | tr -d '\r'
    return 0
  fi

  die "Cannot calculate SHA-256 because sha256sum, shasum, and PowerShell are unavailable."
}

# Soft check: returns 0 when the file matches (or no checksum is expected), non-zero on
# mismatch -- without dying. Used for the FIRST check of a resolved local file so a stale
# copy can be healed by a single redownload instead of aborting the whole run.
checksum_matches() {
  local path="$1"
  local expected="$2"
  local actual

  [ -n "$expected" ] || return 0

  actual="$(calculate_sha256 "$path")"
  [ "$actual" = "$(printf '%s' "$expected" | tr '[:upper:]' '[:lower:]')" ]
}

verify_file_checksum() {
  local path="$1"
  local expected="$2"
  local actual

  [ -n "$expected" ] || return 0

  actual="$(calculate_sha256 "$path")"
  [ "$actual" = "$(printf '%s' "$expected" | tr '[:upper:]' '[:lower:]')" ] || \
    die "SHA-256 mismatch for $(basename "$path"). Expected $expected but got $actual"
}

hide_cache_directory() {
  local dir="$1"

  [ -d "$dir" ] || return 0

  case "$OS_NAME" in
    windows)
      if command -v attrib.exe >/dev/null 2>&1; then
        attrib.exe +h "$(to_unity_arg_path "$dir")" >/dev/null 2>&1 || true
      elif command -v powershell.exe >/dev/null 2>&1; then
        CACHE_DIR_FOR_HIDE="$(to_unity_arg_path "$dir")" powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "\
          \$item = Get-Item -LiteralPath \$env:CACHE_DIR_FOR_HIDE -ErrorAction SilentlyContinue;\
          if (\$null -ne \$item) { \$item.Attributes = \$item.Attributes -bor [System.IO.FileAttributes]::Hidden }" >/dev/null 2>&1 || true
      fi
      ;;
    macos)
      chflags hidden "$dir" >/dev/null 2>&1 || true
      ;;
  esac
}

mark_download_cache_state() {
  if [ -d "$DOWNLOAD_CACHE_DIR" ]; then
    DOWNLOAD_CACHE_DIR_PREEXISTED=1
    hide_cache_directory "$DOWNLOAD_CACHE_DIR"
  fi
}

cleanup_download_cache() {
  [ "$CACHE_CLEANED" = "1" ] && return 0
  CACHE_CLEANED=1
  [ "$KEEP_DOWNLOAD_CACHE" != "1" ] || return 0
  [ -d "$DOWNLOAD_CACHE_DIR" ] || return 0

  case "$DOWNLOAD_CACHE_DIR" in
    ""|"/"|"$HOME"|"$SCRIPT_DIR"|"$PROJECT_PATH"|"$PACKAGE_TEMPLATE_DIR")
      log "Skipping cache cleanup because the cache path is not safe to remove: $DOWNLOAD_CACHE_DIR"
      return 0
      ;;
  esac

  if [ "$DOWNLOAD_CACHE_DIR_CUSTOM" -eq 1 ] && [ "$DOWNLOAD_CACHE_DIR_PREEXISTED" -eq 1 ]; then
    log "Leaving existing custom cache directory in place: $DOWNLOAD_CACHE_DIR"
    return 0
  fi

  rm -rf -- "$DOWNLOAD_CACHE_DIR"
  log "Removed download cache: $DOWNLOAD_CACHE_DIR"
}

# ------------------------------------------------------------------------------------------------
# Authentication
#
# Everything this script downloads (manifest, .unitypackage assets, DefaultSetup, and the UPM
# packages Unity resolves later) is served by the EZG gateway and requires a Google sign-in on the
# company domain. The handshake is:
#
#   1. ask the gateway for a pairing code               POST /auth/device/start
#   2. open the browser at that code, developer signs in with Google
#   3. poll until the browser half completes            POST /auth/device/poll  -> session token
#
# The token is cached in ~/.ezg/credentials.json and reused on later runs, and mirrored into
# ~/.upmconfig.toml so Unity can authenticate against the scoped registry on its own.
# ------------------------------------------------------------------------------------------------

# True when a URL points at the gateway, i.e. when the request must carry our token. Third-party
# downloads (git packages, Unity's registry) must never see it.
url_is_gateway() {
  case "$1" in
    "$GATEWAY_URL"/*|"$GATEWAY_URL") return 0 ;;
    *) return 1 ;;
  esac
}

# Read one top-level field out of a JSON document. Booleans come back lowercased so callers can
# compare them the same way on both back ends.
json_field() {
  local json="$1" key="$2" python_bin

  if python_bin="$(find_python)"; then
    printf '%s' "$json" | "$python_bin" -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
value = data.get(sys.argv[1])
if isinstance(value, bool):
    print("true" if value else "false")
elif value is not None:
    print(value)
' "$key" 2>/dev/null
    return 0
  fi

  if [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    EZG_JSON="$json" EZG_KEY="$key" powershell.exe -NoProfile -ExecutionPolicy Bypass -Command '
      try { $data = $env:EZG_JSON | ConvertFrom-Json } catch { exit 0 }
      $value = $data.$($env:EZG_KEY)
      if ($null -ne $value) { Write-Output ($value.ToString().ToLowerInvariant() -replace "^(true|false)$", "$1") }' 2>/dev/null | tr -d '\r'
    return 0
  fi

  die "Cannot parse the gateway response because neither Python nor PowerShell is available."
}

# POST a JSON body and capture both the status code and the response body. Prints the status; the
# body lands in $3. Non-2xx is a normal outcome here (the poll loop reads 202/403/429), so this must
# not die on it -- hence the explicit status plumbing on both back ends.
api_post_json() {
  local url="$1" body="$2" out="$3" token="${4:-}"

  if command -v curl >/dev/null 2>&1; then
    if [ -n "$token" ]; then
      curl -sS -o "$out" -w '%{http_code}' -X POST -H 'Content-Type: application/json' \
        -H "Authorization: Bearer $token" --data "$body" "$url" 2>/dev/null || printf '000'
    else
      curl -sS -o "$out" -w '%{http_code}' -X POST -H 'Content-Type: application/json' \
        --data "$body" "$url" 2>/dev/null || printf '000'
    fi
    return 0
  fi

  if [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    EZG_URL="$url" EZG_BODY="$body" EZG_OUT="$(to_unity_arg_path "$out")" EZG_BEARER="$token" \
      powershell.exe -NoProfile -ExecutionPolicy Bypass -Command '
        try {
          $headers = @{}
          if ($env:EZG_BEARER) { $headers["Authorization"] = "Bearer " + $env:EZG_BEARER }
          $response = Invoke-WebRequest -Uri $env:EZG_URL -Method POST -ContentType "application/json" `
            -Body $env:EZG_BODY -Headers $headers -UseBasicParsing
          [IO.File]::WriteAllText($env:EZG_OUT, $response.Content)
          Write-Output ([int]$response.StatusCode)
        } catch {
          $failed = $_.Exception.Response
          if ($failed) {
            $reader = New-Object IO.StreamReader($failed.GetResponseStream())
            [IO.File]::WriteAllText($env:EZG_OUT, $reader.ReadToEnd())
            Write-Output ([int]$failed.StatusCode)
          } else { Write-Output "000" }
        }' 2>/dev/null | tr -d '\r'
    return 0
  fi

  die "Cannot talk to the gateway because neither curl nor PowerShell is available."
}

# GET with the bearer token. Prints the body on success, nothing on failure.
api_get_authed() {
  local url="$1" token="$2"

  if command -v curl >/dev/null 2>&1; then
    curl -fsS -H "Authorization: Bearer $token" "$url" 2>/dev/null
    return $?
  fi

  if [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    EZG_URL="$url" EZG_AUTH="Bearer $token" powershell.exe -NoProfile -ExecutionPolicy Bypass -Command '
      try {
        $response = Invoke-WebRequest -Uri $env:EZG_URL -Headers @{ Authorization = $env:EZG_AUTH } -UseBasicParsing
        Write-Output $response.Content
      } catch { exit 1 }' 2>/dev/null | tr -d '\r'
    return $?
  fi

  return 1
}

open_browser() {
  local url="$1"
  if command -v open >/dev/null 2>&1; then open "$url" >/dev/null 2>&1 && return 0; fi
  if command -v xdg-open >/dev/null 2>&1; then xdg-open "$url" >/dev/null 2>&1 && return 0; fi
  if [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    EZG_OPEN_URL="$url" powershell.exe -NoProfile -Command 'Start-Process $env:EZG_OPEN_URL' >/dev/null 2>&1 && return 0
  fi
  return 1
}

cached_token() {
  [ -f "$EZG_CRED_FILE" ] || return 1
  json_field "$(cat "$EZG_CRED_FILE" 2>/dev/null)" access_token
}

save_credentials() {
  mkdir -p "$EZG_CRED_DIR" 2>/dev/null || true
  chmod 700 "$EZG_CRED_DIR" 2>/dev/null || true
  printf '%s\n' "$1" >"$EZG_CRED_FILE"
  chmod 600 "$EZG_CRED_FILE" 2>/dev/null || true
}

# Ask the server, do not just trust the cached expiry: a revoked token still looks valid on disk, and
# an admin kicking a machine out must take effect on the very next build.
token_is_valid() {
  local token="$1" body
  [ -n "$token" ] || return 1
  body="$(api_get_authed "$GATEWAY_URL/auth/whoami" "$token")" || return 1
  [ "$(json_field "$body" authenticated)" = "true" ] || return 1
  EZG_TOKEN_EMAIL="$(json_field "$body" email)"
  return 0
}

# Mirror the token into Unity's own credential file. alwaysAuth makes UPM send the header for tarball
# downloads too, not just metadata -- without it Unity resolves versions and then 401s on the download.
# Any entry for a different registry in the file is preserved.
write_upmconfig() {
  local token="$1" python_bin

  if python_bin="$(find_python)"; then
    "$python_bin" - "$UPM_CONFIG_FILE" "$GATEWAY_URL" "$token" <<'PYUPM'
import io, os, re, sys

path, registry, token = sys.argv[1], sys.argv[2].rstrip("/"), sys.argv[3]
existing = ""
if os.path.exists(path):
    with io.open(path, encoding="utf-8") as handle:
        existing = handle.read()

block_re = re.compile(r'^\[npmAuth\."%s/?"\].*?(?=^\[|\Z)' % re.escape(registry), re.MULTILINE | re.DOTALL)
cleaned = block_re.sub("", existing).rstrip()
block = '[npmAuth."%s"]\ntoken = "%s"\nalwaysAuth = true\n' % (registry, token)

with io.open(path, "w", encoding="utf-8") as handle:
    handle.write((cleaned + "\n\n" if cleaned else "") + block)
try:
    os.chmod(path, 0o600)
except OSError:
    pass
PYUPM
    return 0
  fi

  if [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    EZG_UPMCONFIG="$(to_unity_arg_path "$UPM_CONFIG_FILE")" EZG_REGISTRY="$GATEWAY_URL" EZG_UPM_TOKEN="$token" \
      powershell.exe -NoProfile -ExecutionPolicy Bypass -Command '
        $path = $env:EZG_UPMCONFIG
        $registry = $env:EZG_REGISTRY.TrimEnd("/")
        $existing = ""
        if (Test-Path -LiteralPath $path) { $existing = Get-Content -LiteralPath $path -Raw }
        $pattern = "(?ms)^\[npmAuth\.""" + [regex]::Escape($registry) + "/?""\].*?(?=^\[|\z)"
        $cleaned = ([regex]::Replace($existing, $pattern, "")).TrimEnd()
        $block = "[npmAuth.""$registry""]`ntoken = ""$env:EZG_UPM_TOKEN""`nalwaysAuth = true`n"
        if ($cleaned) { $out = $cleaned + "`n`n" + $block } else { $out = $block }
        [IO.File]::WriteAllText($path, $out)' >/dev/null 2>&1
    return 0
  fi

  log "WARNING: could not write $UPM_CONFIG_FILE (no Python/PowerShell); Unity may fail to download com.ezg.* packages."
  return 0
}

# The interactive half: pair this machine with a Google account through the browser.
ezg_login() {
  local start_body status device_code user_code verify_url interval expires_in deadline body tmp

  tmp="$(mktemp 2>/dev/null || printf '%s' "${TMPDIR:-/tmp}/ezg-auth.$$")"
  status="$(api_post_json "$GATEWAY_URL/auth/device/start" \
    "{\"hostname\":\"$(hostname 2>/dev/null || printf 'unknown')\",\"client\":\"build_unity_template\"}" "$tmp")"
  start_body="$(cat "$tmp" 2>/dev/null || printf '{}')"

  if [ "$status" != "200" ]; then
    rm -f "$tmp"
    die "Không kết nối được máy chủ xác thực ($GATEWAY_URL). Kiểm tra mạng rồi chạy lại. [HTTP $status]"
  fi

  device_code="$(json_field "$start_body" device_code)"
  user_code="$(json_field "$start_body" user_code)"
  verify_url="$(json_field "$start_body" verification_uri_complete)"
  interval="$(json_field "$start_body" interval)"; interval="${interval:-3}"
  expires_in="$(json_field "$start_body" expires_in)"; expires_in="${expires_in:-600}"
  [ -n "$device_code" ] || { rm -f "$tmp"; die "Máy chủ xác thực trả về dữ liệu không hợp lệ."; }

  printf '\n' >&2
  printf '  ──────────────────────────────────────────────────────────\n' >&2
  printf '   Máy này chưa đăng nhập. Cần tài khoản Google @easygoing.vn\n' >&2
  printf '   để tải template và package của công ty.\n' >&2
  printf '\n' >&2
  printf '   Mã xác thực:  %s\n' "$user_code" >&2
  printf '   Mở link:      %s\n' "$verify_url" >&2
  printf '  ──────────────────────────────────────────────────────────\n\n' >&2
  open_browser "$verify_url" || log "Không tự mở được trình duyệt — hãy copy link ở trên."

  deadline=$(( $(date +%s) + expires_in ))
  while [ "$(date +%s)" -lt "$deadline" ]; do
    sleep "$interval"
    status="$(api_post_json "$GATEWAY_URL/auth/device/poll" "{\"device_code\":\"$device_code\"}" "$tmp")"
    body="$(cat "$tmp" 2>/dev/null || printf '{}')"

    case "$status" in
      200)
        save_credentials "$body"
        EZG_TOKEN="$(json_field "$body" access_token)"
        EZG_TOKEN_EMAIL="$(json_field "$body" email)"
        rm -f "$tmp"
        log "Đăng nhập thành công: $EZG_TOKEN_EMAIL"
        return 0
        ;;
      202|429) : ;;                                     # authorization_pending / slow_down
      403) rm -f "$tmp"; die "$(json_field "$body" message)" ;;
      *)   rm -f "$tmp"; die "Đăng nhập thất bại [HTTP $status]: $(json_field "$body" message)" ;;
    esac
  done

  rm -f "$tmp"
  die "Hết thời gian chờ xác thực. Chạy lại script để lấy mã mới."
}

# Trade a still-valid token for one with a fresh window. Best-effort: a failure here just means the
# current token keeps its remaining lifetime, which is enough to finish this build.
ezg_refresh_token() {
  local tmp status body new_token

  [ -n "$EZG_TOKEN" ] || return 1
  tmp="$(mktemp 2>/dev/null || printf '%s' "${TMPDIR:-/tmp}/ezg-refresh.$$")"
  status="$(api_post_json "$GATEWAY_URL/auth/refresh" '{}' "$tmp" "$EZG_TOKEN")"
  body="$(cat "$tmp" 2>/dev/null || printf '{}')"
  rm -f "$tmp"

  [ "$status" = "200" ] || return 1
  new_token="$(json_field "$body" access_token)"
  [ -n "$new_token" ] || return 1

  EZG_TOKEN="$new_token"
  save_credentials "$body"
  return 0
}

# Write a tiny standalone session-refresher into ~/.ezg/, which the per-project launcher calls right
# before it starts Unity.
#
# Why this exists at all: Unity's Package Manager reads the registry token from ~/.upmconfig.toml when
# the Editor process starts and cannot sign in again by itself. So the token has to be fresh BEFORE
# Unity launches -- refreshing from inside the Editor is already too late for that first resolve.
# One shared copy per machine rather than one per project, so every project picks up fixes.
write_session_helper() {
  mkdir -p "$EZG_CRED_DIR" 2>/dev/null || return 0

  # Both helpers are written from QUOTED heredocs so the shell leaves their contents alone -- the
  # PowerShell one is full of $vars and backticks that bash would otherwise eat -- and the single
  # gateway placeholder is substituted afterwards.
  cat >"$EZG_CRED_DIR/refresh-session.sh.tmp" <<'HELPER_SH'
#!/usr/bin/env bash
# Auto-generated by build_unity_template. Refreshes the EZG session and updates ~/.upmconfig.toml.
# Best-effort by design: never block opening Unity just because the network is down.
set -u
GATEWAY="${EZG_GATEWAY_URL:-__EZG_GATEWAY__}"
CRED="${EZG_CRED_FILE:-$HOME/.ezg/credentials.json}"
UPMCONFIG="${UPM_USER_CONFIG_PATH:-$HOME/.upmconfig.toml}"

command -v curl >/dev/null 2>&1 || exit 0
command -v python3 >/dev/null 2>&1 || exit 0
[ -f "$CRED" ] || exit 0

OLD_TOKEN="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("access_token",""))' "$CRED" 2>/dev/null)"
[ -n "$OLD_TOKEN" ] || exit 0

BODY="$(curl -fsS -X POST -H "Authorization: Bearer $OLD_TOKEN" "$GATEWAY/auth/refresh" 2>/dev/null)" || exit 0
NEW_TOKEN="$(printf '%s' "$BODY" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("access_token",""))' 2>/dev/null)"
[ -n "$NEW_TOKEN" ] || exit 0

printf '%s\n' "$BODY" >"$CRED"
chmod 600 "$CRED" 2>/dev/null || true

python3 - "$UPMCONFIG" "$GATEWAY" "$NEW_TOKEN" <<'PYUPM'
import io, os, re, sys
path, registry, token = sys.argv[1], sys.argv[2].rstrip("/"), sys.argv[3]
existing = ""
if os.path.exists(path):
    with io.open(path, encoding="utf-8") as handle:
        existing = handle.read()
block_re = re.compile(r'^\[npmAuth\."%s/?"\].*?(?=^\[|\Z)' % re.escape(registry), re.MULTILINE | re.DOTALL)
cleaned = block_re.sub("", existing).rstrip()
block = '[npmAuth."%s"]\ntoken = "%s"\nalwaysAuth = true\n' % (registry, token)
with io.open(path, "w", encoding="utf-8") as handle:
    handle.write((cleaned + "\n\n" if cleaned else "") + block)
try:
    os.chmod(path, 0o600)
except OSError:
    pass
PYUPM
HELPER_SH

  cat >"$EZG_CRED_DIR/refresh-session.ps1.tmp" <<'HELPER_PS1'
# Auto-generated by build_unity_template. Windows counterpart of refresh-session.sh.
$ErrorActionPreference = "SilentlyContinue"
$gateway = "__EZG_GATEWAY__".TrimEnd("/")
$cred = Join-Path $env:USERPROFILE ".ezg\credentials.json"
$upmconfig = Join-Path $env:USERPROFILE ".upmconfig.toml"

if (-not (Test-Path -LiteralPath $cred)) { exit 0 }
$old = (Get-Content -LiteralPath $cred -Raw | ConvertFrom-Json).access_token
if (-not $old) { exit 0 }

try {
  $body = Invoke-RestMethod -Uri "$gateway/auth/refresh" -Method POST -Headers @{ Authorization = "Bearer $old" }
} catch { exit 0 }
if (-not $body.access_token) { exit 0 }

$body | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $cred -Encoding UTF8

$existing = ""
if (Test-Path -LiteralPath $upmconfig) { $existing = Get-Content -LiteralPath $upmconfig -Raw }
$pattern = "(?ms)^\[npmAuth\.""" + [regex]::Escape($gateway) + "/?""\].*?(?=^\[|\z)"
$cleaned = ([regex]::Replace($existing, $pattern, "")).TrimEnd()
$block = "[npmAuth.""$gateway""]`ntoken = ""$($body.access_token)""`nalwaysAuth = true`n"
if ($cleaned) { $out = $cleaned + "`n`n" + $block } else { $out = $block }
[IO.File]::WriteAllText($upmconfig, $out)
HELPER_PS1

  sed "s|__EZG_GATEWAY__|${GATEWAY_URL}|g" "$EZG_CRED_DIR/refresh-session.sh.tmp" >"$EZG_CRED_DIR/refresh-session.sh"
  sed "s|__EZG_GATEWAY__|${GATEWAY_URL}|g" "$EZG_CRED_DIR/refresh-session.ps1.tmp" >"$EZG_CRED_DIR/refresh-session.ps1"
  rm -f "$EZG_CRED_DIR/refresh-session.sh.tmp" "$EZG_CRED_DIR/refresh-session.ps1.tmp"
  chmod +x "$EZG_CRED_DIR/refresh-session.sh" 2>/dev/null || true
}

# The server, not this script, decides whether a token is required -- ask it once per run. A probe
# that fails counts as "not required": the client-side check only exists to fail early with a clear
# message, so when in doubt let the download itself report the real error instead of blocking here.
auth_is_enforced() {
  [ "$AUTH_FORCE" = "1" ] && return 0

  if [ -z "$AUTH_ENFORCED" ]; then
    case "$(json_field "$(api_get_authed "$GATEWAY_URL/auth/config" "" || printf '{}')" enforced)" in
      true) AUTH_ENFORCED=1 ;;
      *)    AUTH_ENFORCED=0 ;;
    esac
  fi
  [ "$AUTH_ENFORCED" = "1" ]
}

# Called once before anything is downloaded. Reuses a valid cached token, otherwise signs in.
ensure_authenticated() {
  if [ "$SKIP_AUTH" = "1" ]; then
    log "Bỏ qua xác thực (--no-auth). Chỉ dùng được với template + package đã có sẵn trên máy."
    return 0
  fi

  local required=1
  auth_is_enforced || required=0

  # CI path: a service token is configured, so never open a browser -- fail loudly instead.
  if [ -n "$EZG_TOKEN" ] && [ "$EZG_TOKEN_IS_SERVICE" -eq 0 ]; then
    EZG_TOKEN_IS_SERVICE=1
    if token_is_valid "$EZG_TOKEN"; then
      log "Dùng EZG_TOKEN có sẵn (${EZG_TOKEN_EMAIL:-service})."
      write_upmconfig "$EZG_TOKEN"
      return 0
    fi
    [ "$required" = "1" ] && die "EZG_TOKEN không hợp lệ hoặc đã bị thu hồi. Cấp token mới từ /admin/tokens."
    log "WARNING: EZG_TOKEN không hợp lệ, nhưng máy chủ đang không bắt buộc đăng nhập nên vẫn build tiếp."
    EZG_TOKEN=""
    return 0
  fi

  local token
  token="$(cached_token 2>/dev/null || true)"
  if token_is_valid "$token"; then
    EZG_TOKEN="$token"
    log "Đã đăng nhập: $EZG_TOKEN_EMAIL"
    # Slide the idle window forward while we are here: a machine that builds regularly should never
    # meet the timeout, and the token we are about to hand Unity gets the full window.
    ezg_refresh_token || true
  elif [ "$required" = "0" ]; then
    # Server is serving anonymous callers, so a missing or stale token is not a reason to stop a
    # whole build. Unity is fine too: an unusable token in ~/.upmconfig.toml is ignored the same way.
    log "Máy chủ đang không bắt buộc đăng nhập — bỏ qua bước này. Muốn đăng nhập: ./$SCRIPT_NAME --login"
    return 0
  else
    if [ ! -t 0 ] && [ ! -r /dev/tty ]; then
      die "Máy này chưa đăng nhập và không có terminal để hiển thị mã xác thực.
  - Chạy tay một lần:  ./$SCRIPT_NAME --login
  - Hoặc với CI:       đặt biến EZG_TOKEN (service token lấy từ /admin/tokens)."
    fi
    ezg_login
  fi

  write_upmconfig "$EZG_TOKEN"
  write_session_helper
  return 0
}

# Remove just our registry's block from ~/.upmconfig.toml, leaving any other registry alone. When
# nothing else is left the file is deleted, so "logged out" really means no leftovers.
remove_upmconfig_entry() {
  local python_bin

  [ -f "$UPM_CONFIG_FILE" ] || return 0

  if python_bin="$(find_python)"; then
    "$python_bin" - "$UPM_CONFIG_FILE" "$GATEWAY_URL" <<'PYCLEAN'
import io, os, re, sys

path, registry = sys.argv[1], sys.argv[2].rstrip("/")
with io.open(path, encoding="utf-8") as handle:
    existing = handle.read()

block_re = re.compile(r'^\[npmAuth\."%s/?"\].*?(?=^\[|\Z)' % re.escape(registry), re.MULTILINE | re.DOTALL)
cleaned = block_re.sub("", existing).strip()

if cleaned:
    with io.open(path, "w", encoding="utf-8") as handle:
        handle.write(cleaned + "\n")
else:
    os.remove(path)
PYCLEAN
    return 0
  fi

  if [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    EZG_UPMCONFIG="$(to_unity_arg_path "$UPM_CONFIG_FILE")" EZG_REGISTRY="$GATEWAY_URL" \
      powershell.exe -NoProfile -ExecutionPolicy Bypass -Command '
        $path = $env:EZG_UPMCONFIG
        $registry = $env:EZG_REGISTRY.TrimEnd("/")
        $existing = Get-Content -LiteralPath $path -Raw
        $pattern = "(?ms)^\[npmAuth\.""" + [regex]::Escape($registry) + "/?""\].*?(?=^\[|\z)"
        $cleaned = ([regex]::Replace($existing, $pattern, "")).Trim()
        if ($cleaned) { [IO.File]::WriteAllText($path, $cleaned + "`n") } else { Remove-Item -LiteralPath $path }' >/dev/null 2>&1
    return 0
  fi

  log "WARNING: không xoá được entry trong $UPM_CONFIG_FILE (thiếu Python/PowerShell)."
  return 0
}

ezg_logout() {
  local token
  token="$(cached_token 2>/dev/null || true)"
  if [ -n "$token" ]; then
    api_get_authed "$GATEWAY_URL/auth/whoami" "$token" >/dev/null 2>&1 || true
    if command -v curl >/dev/null 2>&1; then
      curl -sS -X POST -H "Authorization: Bearer $token" "$GATEWAY_URL/auth/logout" >/dev/null 2>&1 || true
    fi
  fi
  rm -f "$EZG_CRED_FILE"
  remove_upmconfig_entry
  log "Đã đăng xuất máy này (xoá token cache + entry registry trong $UPM_CONFIG_FILE)."
}

download_template_file() {
  local url="$1"
  local target="$2"
  local temp_target

  [ -n "$url" ] || die "File missing and no download URL was provided for: $(basename "$target")"

  mkdir -p "$(dirname "$target")"
  hide_cache_directory "$(dirname "$target")"
  temp_target="${target}.download"
  rm -f "$temp_target"

  # Only gateway URLs get the token. A third-party host (git dependency, Unity's own CDN) must never
  # receive our credential, so the header is attached per-URL rather than globally.
  local auth_token=""
  if [ -n "$EZG_TOKEN" ] && url_is_gateway "$url"; then
    auth_token="$EZG_TOKEN"
  fi

  log "Downloading: $(basename "$target")"
  if command -v curl >/dev/null 2>&1; then
    if [ -n "$auth_token" ]; then
      curl -fL --retry 3 -H "Authorization: Bearer $auth_token" --output "$temp_target" "$url"
    else
      curl -fL --retry 3 --output "$temp_target" "$url"
    fi
  elif command -v wget >/dev/null 2>&1; then
    if [ -n "$auth_token" ]; then
      wget --header="Authorization: Bearer $auth_token" -O "$temp_target" "$url"
    else
      wget -O "$temp_target" "$url"
    fi
  elif [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    URL_FOR_DOWNLOAD="$url" TARGET_FOR_DOWNLOAD="$(to_unity_arg_path "$temp_target")" TOKEN_FOR_DOWNLOAD="$auth_token" \
      powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "\
        \$headers = @{}; if (\$env:TOKEN_FOR_DOWNLOAD) { \$headers['Authorization'] = 'Bearer ' + \$env:TOKEN_FOR_DOWNLOAD }; \
        Invoke-WebRequest -Uri \$env:URL_FOR_DOWNLOAD -OutFile \$env:TARGET_FOR_DOWNLOAD -Headers \$headers"
  else
    die "Cannot download $(basename "$target") because curl, wget, and PowerShell are unavailable."
  fi

  mv "$temp_target" "$target"
}

download_remote_template() {
  local remote_template_file

  # An explicit --template-file always wins: build from that local file, never the server.
  if [ "$TEMPLATE_FILE_PROVIDED" -eq 1 ]; then
    log "Using local template file (--template-file): $TEMPLATE_FILE"
    return 0
  fi

  [ -n "$TEMPLATE_URL" ] || return 0

  remote_template_file="$DOWNLOAD_CACHE_DIR/unity-template.remote.json"
  download_template_file "$TEMPLATE_URL" "$remote_template_file"
  TEMPLATE_FILE="$remote_template_file"
  log "Using remote template: $TEMPLATE_URL"
}

resolve_template_file() {
  local file_name="$1"
  local candidate

  candidate="$PACKAGE_TEMPLATE_DIR/$file_name"
  if [ -f "$candidate" ]; then
    printf '%s\n' "$candidate"
    return 0
  fi

  candidate="$DOWNLOAD_CACHE_DIR/$file_name"
  if [ -f "$candidate" ]; then
    printf '%s\n' "$candidate"
    return 0
  fi

  return 1
}

prepare_template_files() {
  local file_kind file_name url sha256 path cache_path

  for file_kind in localPackages unityPackages; do
    while IFS='|' read -r file_name url sha256; do
      [ -n "$file_name" ] || continue

      if path="$(resolve_template_file "$file_name")"; then
        if checksum_matches "$path" "$sha256"; then
          continue
        fi

        # Stale local copy (e.g. an older version still in PackageTemplate or .ezg-cache after
        # the published checksum changed). Heal it with a SINGLE redownload that overwrites the
        # exact path that resolved -- so a stale PackageTemplate copy can't keep shadowing a fresh
        # cache download on later runs -- then verify hard. No loop: if it still mismatches we die.
        [ -n "$url" ] || die "SHA-256 mismatch for $file_name and no download URL to refresh it. Replace the file in PackageTemplate with the matching version."
        log "Checksum mismatch for $file_name; redownloading once to refresh the stale copy."
        rm -f "$path"
        download_template_file "$url" "$path"
        verify_file_checksum "$path" "$sha256"
        continue
      fi

      cache_path="$DOWNLOAD_CACHE_DIR/$file_name"
      download_template_file "$url" "$cache_path"
      verify_file_checksum "$cache_path" "$sha256"
    done < <(list_template_files "$file_kind")
  done
}

count_unitypackages() {
  list_template_files "unityPackages" | wc -l | awk '{ print $1 + 0 }'
}

merge_manifest_with_python() {
  local python_bin="$1"
  local start_step="$2"
  local total_steps="$3"
  local dep_filter="$4"
  "$python_bin" - "$PROJECT_PATH" "$TEMPLATE_FILE" "$PACKAGE_TEMPLATE_DIR" "$DOWNLOAD_CACHE_DIR" "$start_step" "$total_steps" "$dep_filter" <<'PY'
import json
import os
import shutil
import sys

project_path, template_file, template_dir, cache_dir = sys.argv[1:5]
current_step = int(sys.argv[5])
total_steps = int(sys.argv[6])
dep_filter = sys.argv[7] if len(sys.argv) > 7 else "all"
packages_dir = os.path.join(project_path, "Packages")
manifest_path = os.path.join(packages_dir, "manifest.json")

EZG_PREFIX = "com.ezg."

def is_included(name):
    if dep_filter == "exclude-ezg":
        return not name.startswith(EZG_PREFIX)
    if dep_filter == "only-ezg":
        return name.startswith(EZG_PREFIX)
    return True

def log_step(message):
    global current_step
    current_step += 1
    print(f"[{current_step}/{total_steps}] {message}", file=sys.stderr)

def copy_local_file_dependency(value):
    if not isinstance(value, str) or not value.startswith("file:"):
        return

    rel = value[len("file:"):]
    if os.path.isabs(rel):
        return

    file_name = os.path.basename(rel)
    candidates = [
        os.path.join(template_dir, rel),
        os.path.join(template_dir, file_name),
        os.path.join(cache_dir, rel),
        os.path.join(cache_dir, file_name),
    ]
    source = next((candidate for candidate in candidates if os.path.exists(candidate)), None)

    if source:
        target = os.path.join(packages_dir, rel)
        if os.path.abspath(source) != os.path.abspath(target):
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if os.path.isdir(source):
                if os.path.exists(target):
                    shutil.rmtree(target)
                shutil.copytree(source, target)
            else:
                shutil.copy2(source, target)
            print(f"Copied local package: {source} -> {target}")
    else:
        print(f"WARNING: Local file dependency not found in PackageTemplate or download cache: {rel}")

os.makedirs(packages_dir, exist_ok=True)

with open(template_file, "r", encoding="utf-8-sig") as handle:
    template = json.load(handle)

dependencies = template.get("dependencies", {})
if not isinstance(dependencies, dict):
    raise SystemExit("unity-template.json field 'dependencies' must be an object")

scoped_registries = template.get("scopedRegistries", [])
if isinstance(scoped_registries, dict):
    scoped_registries = [scoped_registries]
if not isinstance(scoped_registries, list):
    raise SystemExit("unity-template.json field 'scopedRegistries' must be an array")

if os.path.exists(manifest_path):
    with open(manifest_path, "r", encoding="utf-8-sig") as handle:
        manifest = json.load(handle)
else:
    manifest = {}

manifest.setdefault("dependencies", {})
for name, value in dependencies.items():
    if not is_included(name):
        continue
    log_step(f"Adding manifest package: {name}")
    manifest["dependencies"][name] = value
    copy_local_file_dependency(value)

if scoped_registries:
    registries = manifest.setdefault("scopedRegistries", [])
    for registry in scoped_registries:
        if not isinstance(registry, dict):
            raise SystemExit("Each scoped registry in unity-template.json must be an object")
        replaced = False
        for index, existing in enumerate(registries):
            if existing.get("name") == registry.get("name"):
                registries[index] = registry
                replaced = True
                break
        if not replaced:
            registries.append(registry)

with open(manifest_path, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(manifest, handle, indent=2, ensure_ascii=False)
    handle.write("\n")

print(f"Updated manifest: {manifest_path}")
PY
}

merge_manifest_with_powershell() {
  local start_step="$1"
  local total_steps="$2"
  local dep_filter="$3"
  local temp_script
  temp_script="$(mktemp "${TMPDIR:-/tmp}/unity-manifest-merge.XXXXXX.ps1")"
  cat >"$temp_script" <<'PS1'
param(
  [string]$ProjectPath,
  [string]$TemplateFile,
  [string]$TemplateDir,
  [string]$CacheDir,
  [int]$StartStep,
  [int]$TotalSteps,
  [string]$DepFilter = "all"
)

$ErrorActionPreference = "Stop"
$packagesDir = Join-Path $ProjectPath "Packages"
$manifestPath = Join-Path $packagesDir "manifest.json"
$currentStep = $StartStep
$ezgPrefix = "com.ezg."

function Test-Included([string]$Name) {
  if ($DepFilter -eq "exclude-ezg") { return -not $Name.StartsWith($ezgPrefix) }
  if ($DepFilter -eq "only-ezg") { return $Name.StartsWith($ezgPrefix) }
  return $true
}

function Write-Step([string]$Message) {
  $script:currentStep++
  $line = "[{0}/{1}] {2}" -f $script:currentStep, $TotalSteps, $Message
  [Console]::Error.WriteLine($line)
}

function Ensure-Property([psobject]$Object, [string]$Name, $Value) {
  if ($null -eq $Object.PSObject.Properties[$Name]) {
    $Object | Add-Member -NotePropertyName $Name -NotePropertyValue $Value
  }
}

function Set-Property([psobject]$Object, [string]$Name, $Value) {
  if ($null -eq $Object.PSObject.Properties[$Name]) {
    $Object | Add-Member -NotePropertyName $Name -NotePropertyValue $Value
  } else {
    $Object.$Name = $Value
  }
}

New-Item -ItemType Directory -Force -Path $packagesDir | Out-Null

$template = Get-Content -Raw $TemplateFile | ConvertFrom-Json
$dependencies = $template.dependencies
$scopedRegistries = @($template.scopedRegistries)

if ($null -eq $dependencies) {
  $dependencies = [pscustomobject]@{}
}

if (Test-Path $manifestPath) {
  $manifest = Get-Content -Raw $manifestPath | ConvertFrom-Json
} else {
  $manifest = [pscustomobject]@{}
}

Ensure-Property $manifest "dependencies" ([pscustomobject]@{})

foreach ($property in $dependencies.PSObject.Properties) {
  if (-not (Test-Included $property.Name)) { continue }
  Write-Step "Adding manifest package: $($property.Name)"
  Set-Property $manifest.dependencies $property.Name $property.Value

  if (($property.Value -is [string]) -and $property.Value.StartsWith("file:")) {
    $relative = $property.Value.Substring(5)
    if (-not [System.IO.Path]::IsPathRooted($relative)) {
      $fileName = [System.IO.Path]::GetFileName($relative)
      $candidates = @(
        (Join-Path $TemplateDir $relative),
        (Join-Path $TemplateDir $fileName),
        (Join-Path $CacheDir $relative),
        (Join-Path $CacheDir $fileName)
      )
      $source = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
      if ($source) {
        $target = Join-Path $packagesDir $relative
        $targetParent = Split-Path -Parent $target
        New-Item -ItemType Directory -Force -Path $targetParent | Out-Null
        if ((Resolve-Path $source).Path -ne $target) {
          Copy-Item -Force -Recurse $source $target
          Write-Host "Copied local package: $source -> $target"
        }
      } else {
        Write-Warning "Local file dependency not found in PackageTemplate or download cache: $relative"
      }
    }
  }
}

if ($scopedRegistries.Count -gt 0 -and $null -ne $scopedRegistries[0]) {
  Ensure-Property $manifest "scopedRegistries" @()
  $registries = @($manifest.scopedRegistries)
  foreach ($registry in $scopedRegistries) {
    $replaced = $false
    for ($i = 0; $i -lt $registries.Count; $i++) {
      if ($registries[$i].name -eq $registry.name) {
        $registries[$i] = $registry
        $replaced = $true
        break
      }
    }
    if (-not $replaced) {
      $registries += $registry
    }
  }
  $manifest.scopedRegistries = $registries
}

$json = $manifest | ConvertTo-Json -Depth 100
[System.IO.File]::WriteAllText($manifestPath, $json + [Environment]::NewLine, [System.Text.UTF8Encoding]::new($false))
Write-Host "Updated manifest: $manifestPath"
PS1

  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$temp_script" \
    -ProjectPath "$(to_unity_arg_path "$PROJECT_PATH")" \
    -TemplateFile "$(to_unity_arg_path "$TEMPLATE_FILE")" \
    -TemplateDir "$(to_unity_arg_path "$PACKAGE_TEMPLATE_DIR")" \
    -CacheDir "$(to_unity_arg_path "$DOWNLOAD_CACHE_DIR")" \
    -StartStep "$start_step" \
    -TotalSteps "$total_steps" \
    -DepFilter "$dep_filter"
  rm -f "$temp_script"
}

# merge_manifest <filter> <step_count>
#   filter: all | exclude-ezg | only-ezg  (com.ezg.* packages are split into a second pass)
#   step_count: how many packages this pass writes, used to advance the progress counter
merge_manifest() {
  local dep_filter="${1:-all}"
  local step_count="${2:-$MANIFEST_PACKAGE_COUNT}"
  local python_bin

  if python_bin="$(find_python)"; then
    merge_manifest_with_python "$python_bin" "$INSTALL_CURRENT_STEP" "$INSTALL_TOTAL_STEPS" "$dep_filter"
    INSTALL_CURRENT_STEP=$((INSTALL_CURRENT_STEP + step_count))
    return 0
  fi

  if [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    merge_manifest_with_powershell "$INSTALL_CURRENT_STEP" "$INSTALL_TOTAL_STEPS" "$dep_filter"
    INSTALL_CURRENT_STEP=$((INSTALL_CURRENT_STEP + step_count))
    return 0
  fi

  die "Cannot merge Packages/manifest.json because neither Python nor PowerShell is available."
}

# How many headless Unity passes to try before giving up on a clean compile. The first pass on a
# fresh machine downloads git/scoped packages and imports every extracted asset, then compiles -- and
# Unity sometimes fires that compile before the AssetDatabase has finished registering the asmdefs the
# .unitypackage files just added, yielding spurious CS errors. A second pass (identical to opening the
# Editor a second time) almost always clears them; the third is a safety net for very cold caches.
RESOLVE_MAX_PASSES=3

# True when the resolve log shows a package-resolution failure the Editor cannot heal on its own
# (missing package, bad version, no git, unreachable registry). These are real -- worth aborting for.
# Deliberately PM/network-specific so it never matches a CS compile error (those say "could not be
# found", handled separately as the recoverable first-import race).
resolve_log_has_package_failure() {
  grep -qiE "error occurred while resolving packages|cannot resolve packages|cannot perform upm operation|unable to (add|update) package|no .?git.? (executable|command) was found|enotfound|eai_again|connection (refused|timed out)|request to .+ failed, reason" "$1" 2>/dev/null
}

# Open the project headless so Unity resolves UPM packages (scoped registry + git), imports the
# extracted assets, and compiles. This is a resolver/warm-up pass, NOT a strict compile gate:
#   - a genuine package-resolution failure is fatal (the Editor cannot conjure a missing package);
#   - compiler errors are treated as the known first-import asmdef race -- retried, and if they still
#     persist we keep going so the auto-launch (run_launcher) opens the Editor as the final compiler.
# Either way the steps after this (embed/default-setup/launcher) always get to run.
resolve_packages() {
  local resolve_log project_arg log_arg status attempt

  resolve_log="$PROJECT_PATH/unity-resolve-packages.log"
  project_arg="$(to_unity_arg_path "$PROJECT_PATH")"
  log_arg="$(to_unity_arg_path "$resolve_log")"

  log "Resolving Unity packages and compiling. On the first run this can take"
  log "several minutes (git packages are downloaded). Watch progress in: $resolve_log"

  # One logical install step, even though we may launch Unity more than once below.
  begin_install_step "Resolving Unity packages"

  attempt=1
  while [ "$attempt" -le "$RESOLVE_MAX_PASSES" ]; do
    # -accept-apiupdate: run the API Updater here (headless), so the GUI never shows the "Script
    #   updating consent" dialog -- the scripts are already migrated by the time the Editor opens.
    # -buildTarget: compile for the SAME target the launcher will open with, so the GUI does not switch
    #   target and re-trigger a full recompile (which would re-surface the first-import race -> Safe Mode).
    run_with_progress_bar "Resolving Unity packages (pass $attempt/$RESOLVE_MAX_PASSES)" \
      "$UNITY_EXECUTABLE" -quit -batchmode -nographics -accept-apiupdate \
      -buildTarget "$BUILD_TARGET" -projectPath "$project_arg" -logFile "$log_arg"
    status=$?

    if [ "$status" -eq 0 ] && ! grep -q ": error CS" "$resolve_log" 2>/dev/null; then
      [ "$attempt" -gt 1 ] && log "Packages resolved and compiled cleanly on pass $attempt."
      return 0
    fi

    # A real package-resolution failure will not fix itself on reopen -- abort with the log. Flag it so
    # the EXIT trap keeps the cache (a retry can reuse what already downloaded) instead of wiping it.
    if resolve_log_has_package_failure "$resolve_log"; then
      PACKAGE_RESOLUTION_FAILED=1
      dump_unity_log "$resolve_log"
      die "Unity could not resolve one or more packages (network/registry/version/git issue). See the log above."
    fi

    if [ "$attempt" -lt "$RESOLVE_MAX_PASSES" ]; then
      log "Pass $attempt reported compile errors (likely a first-import asmdef race); retrying like reopening the Editor..."
    fi
    attempt=$((attempt + 1))
  done

  # Still not clean after every pass. This is almost always the harmless first-import race that clears
  # the moment the Editor opens, so do NOT abort: let run_launcher be the final compiler. Surface the
  # errors loudly so a genuine code bug is not hidden.
  log "WARNING: compile errors persisted after $RESOLVE_MAX_PASSES headless pass(es)."
  log "         Usually the first-import asmdef race -- it clears when the Editor opens."
  log "         If the Editor still shows red errors, they are real. Offending lines:"
  grep -n ": error CS" "$resolve_log" 2>/dev/null | head -20 | while IFS= read -r line; do
    log "         $line"
  done
  return 0
}

# A .unitypackage is a gzip tar of <guid>/{asset,asset.meta,pathname,preview.png} entries.
# We reconstruct Assets/ ourselves so we do not pay a full Unity launch per package and so the
# copy works even while the project does not compile. The asset.meta files are copied byte for
# byte (no re-encoding) so every GUID is preserved exactly.
#
# The archive is read in two forward-only passes (pathnames, then payloads) and each asset is
# reported on a repainted status line. See the comments in the Python body for why random
# access is not an option here.
extract_unitypackages_with_python() {
  local python_bin="$1"
  local start_step="$2"
  local total_steps="$3"
  shift 3
  PROGRESS_BAR_WIDTH="$PROGRESS_BAR_WIDTH" "$python_bin" - "$PROJECT_PATH" "$start_step" "$total_steps" "$@" <<'PY'
import os
import shutil
import sys
import tarfile
import time

project_path = sys.argv[1]
start_step = int(sys.argv[2])
total_steps = int(sys.argv[3])
packages = sys.argv[4:]

ASSET_ENTRIES = ("asset", "asset.meta")
BAR_WIDTH = int(os.environ.get("PROGRESS_BAR_WIDTH") or 30)
IS_TTY = sys.stderr.isatty()
HEARTBEAT_SECONDS = 5.0
NAME_WIDTH = 28
seen = {}
step = start_step
line_width = 100
render_width = 0
last_render = 0.0

def safe(rel):
    norm = os.path.normpath(rel)
    if norm.startswith("..") or os.path.isabs(norm):
        return None
    if len(norm) > 1 and norm[1] == ":":
        return None
    return norm

def entry_of(member):
    # Some exporters prefix every entry with "./" (AppLovin, Facebook, the
    # com.google.play.* plugins), others do not (Odin, Firebase). Normalize the
    # leading "./" so "<guid>/asset" and "./<guid>/asset" are treated the same.
    name = member.name
    while name.startswith("./"):
        name = name[2:]
    parts = name.split("/")
    if len(parts) != 2:
        return None, None
    return parts[0], parts[1]

def terminal_width():
    try:
        columns = os.get_terminal_size(sys.stderr.fileno()).columns
    except Exception:
        columns = 0
    if columns <= 0:
        try:
            columns = int(os.environ.get("COLUMNS") or 0)
        except ValueError:
            columns = 0
    return max(20, (columns if columns > 0 else 100) - 1)

def short_name(name):
    # ".unitypackage" is already implied by the step; the plugin name is the useful part.
    stem = name[: -len(".unitypackage")] if name.endswith(".unitypackage") else name
    return stem if len(stem) <= NAME_WIDTH else stem[: NAME_WIDTH - 3] + "..."

def progress_bar(done, total):
    filled = BAR_WIDTH if total <= 0 else int(BAR_WIDTH * done / total)
    filled = max(0, min(BAR_WIDTH, filled))
    return "#" * filled + "." * (BAR_WIDTH - filled)

def tail(text, budget):
    # Keep the end of the path: the file name is what identifies the asset, not "Assets/...".
    if budget <= 0:
        return ""
    if len(text) <= budget:
        return text
    if budget <= 3:
        return text[-budget:]
    return "..." + text[-(budget - 3):]

def render(line):
    """Repaint the in-place status line, or drip-feed it when stderr is not a terminal."""
    global render_width, last_render
    now = time.monotonic()
    if not IS_TTY:
        # One line per asset would be thousands of lines and would bury the warnings below,
        # so a piped/CI run only gets a heartbeat.
        if now - last_render < HEARTBEAT_SECONDS:
            return
        last_render = now
        print(line, file=sys.stderr)
        return
    if now - last_render < 0.1:
        return
    last_render = now
    line = line[:line_width]
    # Pad rather than emit an ANSI erase: conhost only honours \033[K when VT mode is on.
    sys.stderr.write("\r" + line + " " * max(0, render_width - len(line)))
    sys.stderr.flush()
    render_width = len(line)

def clear_status():
    global render_width
    if IS_TTY and render_width:
        sys.stderr.write("\r" + " " * render_width + "\r")
        sys.stderr.flush()
        render_width = 0

def warn(message):
    clear_status()
    print(message, file=sys.stderr)

def status(prefix, done, total, rel):
    """[131/132] ezg.base.visuals  612/1170  [######....]  .../Prefabs/Shop.prefab

    The bar and then the path drop out on their own when the window is too narrow, so the
    line never wraps -- a wrapped line leaves debris behind, since a lone CR only rewinds
    the last row.
    """
    line = f"{prefix}  {done}/{total}"
    room = line_width - len(line)
    # The path outranks the bar: "x/y" already says how far along we are, so only spend
    # columns on the bar once a readable slice of the path still fits beside it.
    if room >= BAR_WIDTH + 26:
        line = f"{line}  [{progress_bar(done, total)}]"
        room = line_width - len(line)
    if room >= 14:
        line = line + "  " + tail(rel, room - 2)
    render(line)

for pkg in packages:
    step += 1
    name = os.path.basename(pkg)
    prefix = f"[{step}/{total_steps}] {short_name(name)}"
    started = time.monotonic()
    line_width = terminal_width()
    last_render = 0.0
    if not IS_TTY:
        print(f"[{step}/{total_steps}] Extracting .unitypackage: {name}", file=sys.stderr)
        last_render = time.monotonic()
    else:
        render(f"{prefix}  reading index...")

    # Pass 1 -- read only the pathname entries, in stream mode ("r|gz") so the archive is
    # inflated exactly once and never seeked. Random access ("r:gz") is what made this slow:
    # a .unitypackage stores asset.meta, asset, pathname in that order, so reading pathname
    # first and asset second is a backwards seek, and a backwards seek on a gzip stream
    # rewinds to byte 0 and re-inflates. Once per asset that is O(assets x archive size) --
    # ten minutes for a 130 MB package instead of two seconds.
    paths = {}
    with tarfile.open(pkg, "r|gz") as tf:
        for member in tf:
            if not member.isfile():
                continue
            guid, entry = entry_of(member)
            if entry != "pathname":
                continue
            raw = tf.extractfile(member).read().decode("utf-8", "replace").splitlines()
            rel = raw[0].strip().replace("\\", "/") if raw else ""
            if not rel:
                continue
            norm = safe(rel)
            if norm is None:
                warn(f"  WARNING: skipping suspicious path: {rel}")
                continue
            if guid in seen and seen[guid] != norm:
                warn(f"  WARNING: GUID {guid} maps to two paths: '{seen[guid]}' and '{norm}'")
            seen[guid] = norm
            paths[guid] = norm

    # Pass 2 -- stream the archive again, this time writing. The asset.meta files are copied
    # byte for byte (no re-encoding) so every GUID is preserved exactly.
    total_assets = len(paths)
    handled = set()
    with_asset = set()
    with tarfile.open(pkg, "r|gz") as tf:
        for member in tf:
            if not member.isfile():
                continue
            guid, entry = entry_of(member)
            if entry not in ASSET_ENTRIES:
                continue
            norm = paths.get(guid)
            if norm is None:
                continue

            target = os.path.join(project_path, norm)
            parent = os.path.dirname(target)
            if parent:
                os.makedirs(parent, exist_ok=True)
            with tf.extractfile(member) as src:
                with open(target if entry == "asset" else target + ".meta", "wb") as out:
                    shutil.copyfileobj(src, out)

            if entry == "asset":
                with_asset.add(guid)
            if guid not in handled:
                handled.add(guid)
                status(prefix, len(handled), total_assets, norm)

    # A group with a pathname but no asset entry is a folder, not a file.
    for guid, norm in paths.items():
        if guid not in with_asset:
            os.makedirs(os.path.join(project_path, norm), exist_ok=True)

    clear_status()
    elapsed = time.monotonic() - started
    print(f"[{step}/{total_steps}] Extracted {name}: {total_assets} asset(s) in {elapsed:.1f}s", file=sys.stderr)

print(f"Extracted {len(packages)} .unitypackage file(s).", file=sys.stderr)
PY
}

extract_unitypackages_with_powershell() {
  local start_step="$1"
  local total_steps="$2"
  shift 2
  local temp_script list_file project_arg p
  list_file="$(mktemp "${TMPDIR:-/tmp}/unity-unitypackages.XXXXXX.txt")"
  : >"$list_file"
  for p in "$@"; do
    to_unity_arg_path "$p" >>"$list_file"
  done
  project_arg="$(to_unity_arg_path "$PROJECT_PATH")"

  temp_script="$(mktemp "${TMPDIR:-/tmp}/unity-unitypackages.XXXXXX.ps1")"
  cat >"$temp_script" <<'PS1'
param(
  [string]$ProjectPath,
  [int]$StartStep,
  [int]$TotalSteps,
  [string]$PackageListFile,
  [int]$BarWidth = 30
)

$ErrorActionPreference = "Stop"
$tarExe = Join-Path $env:SystemRoot "System32\tar.exe"
if (-not (Test-Path -LiteralPath $tarExe)) { $tarExe = "tar" }

$nameWidth = 28
$heartbeatSeconds = 5
try { $script:IsTty = -not [Console]::IsErrorRedirected } catch { $script:IsTty = $false }
$script:RenderWidth = 0
$script:LineWidth = 100
$script:SinceRender = [System.Diagnostics.Stopwatch]::StartNew()

function Get-LineWidth {
  $columns = 0
  try { $columns = [Console]::WindowWidth } catch { $columns = 0 }
  if ($columns -le 0) { $columns = 100 }
  return [Math]::Max(20, $columns - 1)
}

function Get-ShortName([string]$name) {
  # ".unitypackage" is already implied by the step; the plugin name is the useful part.
  $stem = $name
  if ($stem.EndsWith(".unitypackage")) { $stem = $stem.Substring(0, $stem.Length - 13) }
  if ($stem.Length -le $nameWidth) { return $stem }
  return $stem.Substring(0, $nameWidth - 3) + "..."
}

function Get-Tail([string]$text, [int]$budget) {
  # Keep the end of the path: the file name is what identifies the asset, not "Assets/...".
  if ($budget -le 0) { return "" }
  if ($text.Length -le $budget) { return $text }
  if ($budget -le 3) { return $text.Substring($text.Length - $budget) }
  return "..." + $text.Substring($text.Length - ($budget - 3))
}

function Get-Bar([int]$done, [int]$total) {
  if ($total -le 0) { $filled = $BarWidth } else { $filled = [int][Math]::Floor($BarWidth * $done / $total) }
  $filled = [Math]::Max(0, [Math]::Min($BarWidth, $filled))
  return ('#' * $filled) + ('.' * ($BarWidth - $filled))
}

function Write-Status([string]$line, [bool]$force = $false) {
  if (-not $script:IsTty) {
    # One line per asset would be thousands of lines and would bury the warnings below,
    # so a piped/CI run only gets a heartbeat.
    if ($force -or $script:SinceRender.Elapsed.TotalSeconds -lt $heartbeatSeconds) { return }
    $script:SinceRender.Restart()
    [Console]::Error.WriteLine($line)
    return
  }
  if (-not $force -and $script:SinceRender.Elapsed.TotalMilliseconds -lt 100) { return }
  $script:SinceRender.Restart()
  if ($line.Length -gt $script:LineWidth) { $line = $line.Substring(0, $script:LineWidth) }
  $pad = [Math]::Max(0, $script:RenderWidth - $line.Length)
  # Pad rather than emit an ANSI erase: conhost only honours ESC[K when VT mode is on.
  [Console]::Error.Write("`r" + $line + (' ' * $pad))
  $script:RenderWidth = $line.Length
}

function Clear-Status {
  if ($script:IsTty -and $script:RenderWidth -gt 0) {
    [Console]::Error.Write("`r" + (' ' * $script:RenderWidth) + "`r")
    $script:RenderWidth = 0
  }
}

function Write-Warn([string]$message) {
  Clear-Status
  [Console]::Error.WriteLine($message)
}

function Write-AssetStatus([string]$prefix, [int]$done, [int]$total, [string]$rel) {
  $line = "$prefix  $done/$total"
  $room = $script:LineWidth - $line.Length
  # The path outranks the bar: "x/y" already says how far along we are, so only spend
  # columns on the bar once a readable slice of the path still fits beside it.
  if ($room -ge ($BarWidth + 26)) {
    $line = "$line  [" + (Get-Bar $done $total) + "]"
    $room = $script:LineWidth - $line.Length
  }
  if ($room -ge 14) { $line = $line + "  " + (Get-Tail $rel ($room - 2)) }
  Write-Status $line
}

$seen = @{}
$step = $StartStep
$packages = @(Get-Content -LiteralPath $PackageListFile | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })

foreach ($pkg in $packages) {
  $step++
  $name = [System.IO.Path]::GetFileName($pkg)
  $prefix = "[$step/$TotalSteps] " + (Get-ShortName $name)
  $started = [System.Diagnostics.Stopwatch]::StartNew()
  $script:LineWidth = Get-LineWidth
  $script:SinceRender.Restart()
  if ($script:IsTty) {
    Write-Status "$prefix  unpacking archive..." $true
  } else {
    [Console]::Error.WriteLine("[$step/$TotalSteps] Extracting .unitypackage: $name")
  }

  $tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("ezg-upkg-" + [System.IO.Path]::GetRandomFileName())
  New-Item -ItemType Directory -Force -Path $tmp | Out-Null
  try {
    & $tarExe -xzf $pkg -C $tmp
    if ($LASTEXITCODE -ne 0) { throw "tar failed to extract $pkg" }

    $guidDirs = @(Get-ChildItem -LiteralPath $tmp -Directory)
    $total = $guidDirs.Count
    $done = 0

    foreach ($guidDir in $guidDirs) {
      $done++
      $pathnameFile = Join-Path $guidDir.FullName "pathname"
      if (-not (Test-Path -LiteralPath $pathnameFile)) { continue }

      $rel = Get-Content -LiteralPath $pathnameFile -TotalCount 1 -Encoding UTF8
      if ([string]::IsNullOrWhiteSpace($rel)) { continue }
      $rel = $rel.Trim().Replace("\", "/")
      if ($rel.StartsWith("/") -or $rel.Contains("..") -or ($rel -match '^[A-Za-z]:')) {
        Write-Warn "  WARNING: skipping suspicious path: $rel"
        continue
      }

      Write-AssetStatus $prefix $done $total $rel

      $target = Join-Path $ProjectPath ($rel -replace '/', '\')
      $assetFile = Join-Path $guidDir.FullName "asset"
      $metaFile = Join-Path $guidDir.FullName "asset.meta"
      $targetParent = Split-Path -Parent $target
      if ($targetParent) { New-Item -ItemType Directory -Force -Path $targetParent | Out-Null }

      if (Test-Path -LiteralPath $assetFile) {
        Copy-Item -LiteralPath $assetFile -Destination $target -Force
      } else {
        New-Item -ItemType Directory -Force -Path $target | Out-Null
      }

      if (Test-Path -LiteralPath $metaFile) {
        Copy-Item -LiteralPath $metaFile -Destination ($target + ".meta") -Force
      }

      $guid = $guidDir.Name
      if ($seen.ContainsKey($guid) -and $seen[$guid] -ne $rel) {
        Write-Warn "  WARNING: GUID $guid maps to two paths: '$($seen[$guid])' and '$rel'"
      }
      $seen[$guid] = $rel
    }
  } finally {
    Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
  }

  Clear-Status
  $elapsed = $started.Elapsed.TotalSeconds.ToString("0.0")
  [Console]::Error.WriteLine("[$step/$TotalSteps] Extracted ${name}: $total asset(s) in ${elapsed}s")
}

[Console]::Error.WriteLine("Extracted $($packages.Count) .unitypackage file(s).")
PS1

  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$temp_script" \
    -ProjectPath "$project_arg" \
    -StartStep "$start_step" \
    -TotalSteps "$total_steps" \
    -PackageListFile "$(to_unity_arg_path "$list_file")" \
    -BarWidth "$PROGRESS_BAR_WIDTH"
  rm -f "$temp_script" "$list_file"
}

extract_unitypackages() {
  local file_name url sha256 package
  local -a packages=()

  while IFS='|' read -r file_name url sha256; do
    [ -n "$file_name" ] || continue
    if ! package="$(resolve_template_file "$file_name")"; then
      die "Declared .unitypackage file was not found after preparation: $file_name"
    fi
    packages+=("$package")
  done < <(list_template_files "unityPackages")

  if [ "${#packages[@]}" -eq 0 ]; then
    log "No .unitypackage files declared in: $TEMPLATE_FILE"
    return 0
  fi

  log "Extracting ${#packages[@]} .unitypackage file(s) into Assets/ (preserving .meta GUIDs)..."

  local python_bin
  if python_bin="$(find_python)"; then
    extract_unitypackages_with_python "$python_bin" "$INSTALL_CURRENT_STEP" "$INSTALL_TOTAL_STEPS" "${packages[@]}"
    INSTALL_CURRENT_STEP=$((INSTALL_CURRENT_STEP + ${#packages[@]}))
    return 0
  fi

  if [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    extract_unitypackages_with_powershell "$INSTALL_CURRENT_STEP" "$INSTALL_TOTAL_STEPS" "${packages[@]}"
    INSTALL_CURRENT_STEP=$((INSTALL_CURRENT_STEP + ${#packages[@]}))
    return 0
  fi

  die "Cannot extract .unitypackage files because neither Python nor PowerShell is available."
}

# Read a top-level array-of-strings field (e.g. removePaths, embedPackages) from the template.
list_template_string_array_with_python() {
  local python_bin="$1"
  local field="$2"
  # tr -d '\r': strip Windows CRLF so values feeding `read` never carry a trailing CR.
  "$python_bin" - "$TEMPLATE_FILE" "$field" <<'PY' | tr -d '\r'
import json
import sys

template_file, field = sys.argv[1:3]

with open(template_file, "r", encoding="utf-8-sig") as handle:
    template = json.load(handle)

values = template.get(field, [])
if values is None:
    values = []
if not isinstance(values, list):
    raise SystemExit(f"unity-template.json field '{field}' must be an array")

for entry in values:
    if isinstance(entry, str) and entry.strip():
        print(entry.strip())
PY
}

list_template_string_array_with_powershell() {
  local field="$1"
  local template_arg
  template_arg="$(to_unity_arg_path "$TEMPLATE_FILE")"

  TEMPLATE_FILE_FOR_ARRAY="$template_arg" TEMPLATE_ARRAY_FIELD="$field" powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "\
    \$template = Get-Content -Raw \$env:TEMPLATE_FILE_FOR_ARRAY | ConvertFrom-Json;\
    \$field = \$env:TEMPLATE_ARRAY_FIELD;\
    \$prop = \$template.PSObject.Properties[\$field];\
    if (\$null -eq \$prop -or \$null -eq \$prop.Value) { exit 0 }\
    foreach (\$entry in @(\$prop.Value)) {\
      if (-not [string]::IsNullOrWhiteSpace([string]\$entry)) { Write-Output ([string]\$entry).Trim() }\
    }" | tr -d '\r'
}

list_template_string_array() {
  local field="$1"
  local python_bin
  if python_bin="$(find_python)"; then
    list_template_string_array_with_python "$python_bin" "$field"
    return 0
  fi
  if [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    list_template_string_array_with_powershell "$field"
    return 0
  fi
  return 0
}

# Delete project-relative paths declared in template "removePaths" (e.g. SDK Example/Demo
# folders that ship broken sample scripts). Runs after extraction so the single resolve pass
# never sees them.
apply_remove_paths() {
  local rel target removed=0

  while IFS= read -r rel; do
    [ -n "$rel" ] || continue
    rel="${rel//\\//}"
    rel="${rel#/}"
    case "$rel" in
      ""|*..*|*:*)
        log "Skipping unsafe removePaths entry: $rel"
        continue
        ;;
    esac

    target="$PROJECT_PATH/$rel"
    if [ -e "$target" ] || [ -L "$target" ]; then
      rm -rf -- "$target"
      rm -f -- "$target.meta"
      log "Removed declared path: $rel"
      removed=$((removed + 1))
    fi
  done < <(list_template_string_array "removePaths")

  [ "$removed" -eq 0 ] || log "Removed $removed declared path(s) before compiling."
}

# Firebase's desktop libraries (Assets/Firebase/Plugins/x86_64, ~324 MB: FirebaseCppApp .bundle/.so/.dll
# alone is ~300 MB) only serve the Editor's Play mode and desktop builds; phones never load them. Left in
# Assets/ they make a fresh repo need Git LFS and triple the first import. Zip them into
# ThirdPartyArchive/ (gitignored, ~81 MB) before Unity first opens; a dev who wants Firebase in Play mode
# unzips it back (ThirdPartyArchive/README.txt). Best-effort: no zipper available -> leave them in place.
archive_firebase_desktop_plugins() {
  local plugins_dir="$PROJECT_PATH/Assets/Firebase/Plugins"
  local archive_dir="$PROJECT_PATH/ThirdPartyArchive"
  local zip_path="$archive_dir/FirebaseDesktop_x86_64.zip"
  local python_bin zipped=0

  [ -d "$plugins_dir/x86_64" ] || return 0
  mkdir -p "$archive_dir"
  rm -f -- "$zip_path"

  if python_bin="$(find_python)"; then
    "$python_bin" - "$plugins_dir" "$zip_path" <<'PY' && zipped=1
import os, sys, zipfile
root, out = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    if os.path.exists(os.path.join(root, "x86_64.meta")):
        z.write(os.path.join(root, "x86_64.meta"), "x86_64.meta")
    for dirpath, dirnames, filenames in os.walk(os.path.join(root, "x86_64")):
        dirnames.sort()
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            z.write(full, os.path.relpath(full, root).replace(os.sep, "/"))
PY
  elif command -v zip >/dev/null 2>&1; then
    (cd "$plugins_dir" && zip -qry9 "$zip_path" x86_64 x86_64.meta) && zipped=1
  elif [ "$OS_NAME" = "windows" ] && command -v powershell.exe >/dev/null 2>&1; then
    powershell.exe -NoProfile -Command "Compress-Archive -Path '$(cygpath -w "$plugins_dir/x86_64")','$(cygpath -w "$plugins_dir/x86_64.meta")' -DestinationPath '$(cygpath -w "$zip_path")' -CompressionLevel Optimal" && zipped=1
  fi

  if [ "$zipped" -ne 1 ] || [ ! -s "$zip_path" ]; then
    rm -f -- "$zip_path"
    log "Could not zip Assets/Firebase/Plugins/x86_64 (no python / zip / PowerShell); leaving it in Assets/."
    return 0
  fi

  rm -rf -- "$plugins_dir/x86_64"
  rm -f -- "$plugins_dir/x86_64.meta"
  cat > "$archive_dir/README.txt" <<'TXT'
FirebaseDesktop_x86_64.zip = Assets/Firebase/Plugins/x86_64 (Firebase desktop libraries for the
Editor's Play mode and desktop builds; phones never load them). Removed from Assets/ so the repo
needs no Git LFS; this folder is gitignored. To use Firebase in Play mode, unzip it into
Assets/Firebase/Plugins/ (it restores x86_64/ and x86_64.meta).
TXT
  log "Archived Assets/Firebase/Plugins/x86_64 -> ThirdPartyArchive/FirebaseDesktop_x86_64.zip (Play mode: see ThirdPartyArchive/README.txt)"
}

# Some packages (e.g. com.google.play.games / GPGS) refuse to run from the immutable PackageCache
# because their editor code hard-requires a real Packages/<name> folder. For each name in the
# template "embedPackages", copy the package Unity resolved into Library/PackageCache out to
# Packages/<name> so it becomes an embedded package. Runs AFTER resolve_packages populated the cache.
apply_embed_packages() {
  local name dst embedded=0
  local -a matches

  while IFS= read -r name; do
    [ -n "$name" ] || continue
    case "$name" in
      */*|*\\*|*..*|*:*)
        log "Skipping unsafe embedPackages entry: $name"
        continue
        ;;
    esac

    dst="$PROJECT_PATH/Packages/$name"
    matches=( "$PROJECT_PATH/Library/PackageCache/${name}@"* )

    if [ -d "${matches[0]}" ]; then
      rm -rf -- "$dst"
      cp -r -- "${matches[0]}" "$dst"
      log "Embedded package into Packages/: $name (from $(basename "${matches[0]}"))"
      embedded=$((embedded + 1))
    elif [ -d "$dst" ]; then
      log "Package already embedded: $name"
    else
      log "WARNING: could not find resolved '$name' in Library/PackageCache to embed."
    fi
  done < <(list_template_string_array "embedPackages")

  [ "$embedded" -eq 0 ] || log "Embedded $embedded package(s) into Packages/."
}

# A Unity project is just a folder with Assets/ and ProjectSettings/ProjectVersion.txt. We
# create that skeleton ourselves instead of launching Unity with -createProject, because
# -createProject -quit races the Package Manager (it tries to resolve before manifest.json
# exists, then -quit cancels it -> exit 1 and a half-written project). Writing the skeleton is
# deterministic and lets the single resolve pass later be the only Unity launch.
project_needs_creation() {
  local version_file="$PROJECT_PATH/ProjectSettings/ProjectVersion.txt"
  [ -f "$version_file" ] || return 0
  grep -q "UnknownUnityVersion" "$version_file" 2>/dev/null && return 0
  return 1
}

create_project_skeleton() {
  local version_file="$PROJECT_PATH/ProjectSettings/ProjectVersion.txt"

  begin_install_step "Creating Unity project ($UNITY_SELECTED_VERSION)"
  mkdir -p "$PROJECT_PATH/Assets" "$PROJECT_PATH/Packages" "$PROJECT_PATH/ProjectSettings"
  {
    printf 'm_EditorVersion: %s\n' "$UNITY_SELECTED_VERSION"
    printf 'm_EditorVersionWithRevision: %s\n' "$UNITY_SELECTED_VERSION"
  } >"$version_file"
  log "Created Unity project skeleton at: $PROJECT_PATH"
}

# Write a double-clickable launcher inside the project folder so the user can re-open it in Unity
# (with the right -buildTarget) without re-running this whole build. On macOS we emit a .command
# that mirrors the hand-written launchers; on Windows a .bat. Both re-detect the Unity version from
# ProjectSettings/ProjectVersion.txt at run time, so they keep working after Unity Hub updates the
# editor. The __BUILD_TARGET__ placeholder is substituted with $BUILD_TARGET after the heredoc so the
# heredoc body itself stays unexpanded (its $... refer to the launcher's own runtime, not this build).
generate_launcher() {
  local project_name launcher tmp

  project_name="$(basename "$PROJECT_PATH")"

  if [ "$OS_NAME" = "windows" ]; then
    launcher="$PROJECT_PATH/${project_name}.bat"
    tmp="${launcher}.tmp"
    cat >"$tmp" <<'LAUNCHER'
@echo off
setlocal
cd /d "%~dp0"

set "UNITY_VERSION="
for /f "tokens=2" %%i in ('findstr /b "m_EditorVersion:" "ProjectSettings\ProjectVersion.txt"') do set "UNITY_VERSION=%%i"
if not defined UNITY_VERSION (
  echo Could not determine Unity version from ProjectSettings\ProjectVersion.txt
  pause
  exit /b 1
)
echo Detected Unity version: %UNITY_VERSION%

set "UNITY_EXE=%ProgramFiles%\Unity\Hub\Editor\%UNITY_VERSION%\Editor\Unity.exe"
if not exist "%UNITY_EXE%" set "UNITY_EXE=%ProgramFiles(x86)%\Unity\Hub\Editor\%UNITY_VERSION%\Editor\Unity.exe"
if not exist "%UNITY_EXE%" set "UNITY_EXE=%LOCALAPPDATA%\Programs\Unity\Hub\Editor\%UNITY_VERSION%\Editor\Unity.exe"
if not exist "%UNITY_EXE%" (
  echo Unity application not found for version %UNITY_VERSION%.
  echo Please ensure Unity %UNITY_VERSION% is installed via Unity Hub.
  pause
  exit /b 1
)

rem Refresh the EZG session before Unity starts -- see the macOS launcher for why this cannot wait
rem until the Editor is up. Failures are ignored on purpose.
if exist "%USERPROFILE%\.ezg\refresh-session.ps1" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%USERPROFILE%\.ezg\refresh-session.ps1" >nul 2>&1
)

rem Drop scene backups left by a session that died, so Unity never asks "Recovering Scene Backups"
rem (= always "No") -- see the macOS launcher. Skipped while an Editor holds Temp\UnityLockfile.
if exist "Temp\__Backupscenes" (
  2>nul (>>"Temp\UnityLockfile" (call )) && rmdir /s /q "Temp\__Backupscenes"
)

echo Opening Unity Editor...
start "" "%UNITY_EXE%" -projectPath "%CD%" -buildTarget __BUILD_TARGET__ -accept-apiupdate -ignoreCompilerErrors
endlocal
LAUNCHER
    # .bat files want CRLF line endings to run reliably from a Windows double-click.
    sed "s|__BUILD_TARGET__|${BUILD_TARGET}|g" "$tmp" | awk 'BEGIN { ORS = "\r\n" } { print }' >"$launcher"
    rm -f "$tmp"
  else
    launcher="$PROJECT_PATH/${project_name}.command"
    tmp="${launcher}.tmp"
    cat >"$tmp" <<'LAUNCHER'
#!/bin/bash
# Auto-generated launcher: re-open this project in Unity with the chosen build target.
cd "$(dirname "$0")" || exit

UNITY_VERSION=$(awk '/m_EditorVersion:/ {print $2}' ProjectSettings/ProjectVersion.txt)
if [ -z "$UNITY_VERSION" ]; then
    echo "Could not determine Unity version from ProjectSettings/ProjectVersion.txt"
    exit 1
fi
echo "Detected Unity version: $UNITY_VERSION"

UNITY_APP_PATH="/Applications/Unity/Hub/Editor/$UNITY_VERSION/Unity.app"
if [ ! -d "$UNITY_APP_PATH" ] && [ -d "$HOME/Applications/Unity/Hub/Editor/$UNITY_VERSION/Unity.app" ]; then
    UNITY_APP_PATH="$HOME/Applications/Unity/Hub/Editor/$UNITY_VERSION/Unity.app"
fi
if [ ! -d "$UNITY_APP_PATH" ]; then
    echo "Unity application not found at: $UNITY_APP_PATH"
    echo "Please ensure Unity $UNITY_VERSION is installed via Unity Hub."
    exit 1
fi

# Refresh the EZG session before Unity starts. The Package Manager reads the registry token from
# ~/.upmconfig.toml at process start and cannot sign in on its own, so a stale token here means every
# com.ezg.* package fails to resolve. Best-effort: offline or logged out, we still open the Editor.
if [ -x "$HOME/.ezg/refresh-session.sh" ]; then
    "$HOME/.ezg/refresh-session.sh" >/dev/null 2>&1 || true
fi

# Drop scene backups left by a session that died (crash, force-quit while playing). Unity asks
# "Recovering Scene Backups" about them at startup, before any C# loads, so this is the only place to
# answer "No" up front; com.ezg.core's SceneBackupGuard keeps them off disk during the session.
# Skipped while an Editor still holds Temp/UnityLockfile (project already open).
if [ -d Temp/__Backupscenes ] && ! lsof -t Temp/UnityLockfile >/dev/null 2>&1; then
    rm -rf Temp/__Backupscenes
fi

# Check if Unity Hub is already running
HUB_WAS_RUNNING=$(pgrep -x "Unity Hub")

echo "Opening Unity Editor..."
"$UNITY_APP_PATH/Contents/MacOS/Unity" -projectPath "$(pwd)" -buildTarget __BUILD_TARGET__ -accept-apiupdate -ignoreCompilerErrors > /dev/null 2>&1 &

# If Unity Hub was not running before, quit it after a delay to allow licensing to complete
if [ -z "$HUB_WAS_RUNNING" ]; then
    (sleep 20 && osascript -e 'tell application "System Events" to if process "Unity Hub" exists then tell application "Unity Hub" to quit') &
fi
LAUNCHER
    sed "s|__BUILD_TARGET__|${BUILD_TARGET}|g" "$tmp" >"$launcher"
    rm -f "$tmp"
    chmod +x "$launcher"
  fi

  LAUNCHER_PATH="$launcher"
  log "Created project launcher: $launcher (build target: $BUILD_TARGET)"
}

# Auto-open the freshly built project in Unity by running the launcher generate_launcher just wrote
# (.command on macOS, .bat on Windows). Both launchers start Unity in the background and return
# immediately, so this never blocks the script's own exit/pause. A launcher failure is logged as a
# warning, not fatal: the project is already built and can be opened by hand. Disable with
# --no-launch or AUTO_LAUNCH=0.
run_launcher() {
  [ "$LAUNCHER_RAN" = "1" ] && return 0
  LAUNCHER_RAN=1
  if [ "$AUTO_LAUNCH" != "1" ]; then
    log "Auto-launch disabled (--no-launch / AUTO_LAUNCH=0); skipping opening Unity."
    return 0
  fi
  # Only requirement to launch: the launcher file exists. We open it regardless of whether the resolve
  # pass reported compile errors -- the Editor is the final compiler and clears the first-import race.
  if [ -z "$LAUNCHER_PATH" ] || [ ! -f "$LAUNCHER_PATH" ]; then
    log "No launcher found to auto-run; skipping opening Unity."
    return 0
  fi

  if [ "$OS_NAME" = "windows" ]; then
    # Open the Unity we already resolved & validated, directly in the background. The generated .bat
    # re-detects Unity from a few fixed Hub paths and misses custom install dirs (e.g. D:\Unity Hub) --
    # which is why the auto-open silently failed on Windows. Reusing $UNITY_EXECUTABLE always works.
    if [ -n "${UNITY_EXECUTABLE:-}" ]; then
      log "Auto-opening the project in Unity: $UNITY_EXECUTABLE"
      ( "$UNITY_EXECUTABLE" -projectPath "$(to_unity_arg_path "$PROJECT_PATH")" \
          -buildTarget "$BUILD_TARGET" -accept-apiupdate -ignoreCompilerErrors </dev/null >/dev/null 2>&1 & )
    elif command -v cmd.exe >/dev/null 2>&1; then
      log "Auto-opening the project in Unity via launcher: $LAUNCHER_PATH"
      MSYS2_ARG_CONV_EXCL="*" cmd.exe //c "$(to_unity_arg_path "$LAUNCHER_PATH")" \
        || log "WARNING: launcher did not start cleanly: $LAUNCHER_PATH"
    else
      log "WARNING: cannot auto-open Unity; run the launcher manually: $LAUNCHER_PATH"
    fi
  else
    log "Auto-opening the project in Unity via launcher: $LAUNCHER_PATH"
    bash "$LAUNCHER_PATH" || log "WARNING: launcher did not start cleanly: $LAUNCHER_PATH"
  fi
}

# Force-copy DefaultSetup into the freshly built project: ProjectSettings overrides the project's
# ProjectSettings, and the rest (.claude/, .mcp.json, CLAUDE.md) lands in the project root. Runs after
# the hidden resolve/validate pass so
# our baked-in settings always win; it must succeed even if that pass failed, so it is best-effort
# (never dies) and is also invoked from the EXIT trap as a backstop. Idempotent: the first call wins.
# Guarantee DEFAULT_SETUP_DIR points at a folder that actually has a ProjectSettings/ to copy.
# Priority:
#   1. A DefaultSetup/ next to the bootstrap -- lets you dev-override locally without republishing.
#   2. defaultsetup.tgz fetched from R2 -- so a fresh machine (bootstrap + manifest only) still gets it.
# Fully best-effort: a download/extract hiccup or a SHA mismatch only WARNS and leaves DEFAULT_SETUP_DIR
# pointing at the (absent) local path, so it never blocks project creation and never applies a corrupt
# settings folder.
ensure_default_setup() {
  if [ -d "$SCRIPT_DIR/DefaultSetup/ProjectSettings" ]; then
    DEFAULT_SETUP_DIR="$SCRIPT_DIR/DefaultSetup"
    return 0
  fi

  local base url tgz sha_url sha_file expected extract_dir
  base="${TEMPLATE_URL:-$DEFAULT_TEMPLATE_URL}"
  base="${base%/*}"                       # strip the trailing /<file>.json -> .../unity-template
  url="${UNITY_TEMPLATE_DEFAULT_SETUP_URL:-$base/defaultsetup.tgz}"
  tgz="$DOWNLOAD_CACHE_DIR/defaultsetup.tgz"
  extract_dir="$DOWNLOAD_CACHE_DIR/defaultsetup"

  if ! command -v tar >/dev/null 2>&1; then
    log "WARNING: 'tar' is unavailable; cannot unpack DefaultSetup from the server."
    return 0
  fi

  log "Fetching DefaultSetup overrides from: $url"
  if ! download_template_file "$url" "$tgz" 2>>"$BUILD_RUN_LOG"; then
    log "WARNING: could not download DefaultSetup ($url); ProjectSettings overrides may be unavailable."
    return 0
  fi

  # Verify against the published sidecar when present. Soft check: a mismatch warns and skips applying
  # rather than aborting the whole build.
  sha_url="${url}.sha256"
  sha_file="${tgz}.sha256"
  if download_template_file "$sha_url" "$sha_file" 2>>"$BUILD_RUN_LOG"; then
    expected="$(awk '{ print tolower($1); exit }' "$sha_file" 2>/dev/null)"
    if ! checksum_matches "$tgz" "$expected"; then
      log "WARNING: DefaultSetup tarball failed SHA-256 verification; skipping overrides ($url)."
      return 0
    fi
  fi

  rm -rf "$extract_dir"
  mkdir -p "$extract_dir"
  if ! tar xzf "$tgz" -C "$extract_dir" 2>>"$BUILD_RUN_LOG"; then
    log "WARNING: could not unpack DefaultSetup tarball: $tgz"
    return 0
  fi

  if [ -d "$extract_dir/DefaultSetup/ProjectSettings" ]; then
    DEFAULT_SETUP_DIR="$extract_dir/DefaultSetup"
  elif [ -d "$extract_dir/ProjectSettings" ]; then
    DEFAULT_SETUP_DIR="$extract_dir"
  else
    log "WARNING: downloaded DefaultSetup has no ProjectSettings/ folder; nothing to apply."
  fi
}

# Lowercase alphanumeric form of the project name, used as the git-config namespace the backlog loop
# stores its base branch under (<prefix>.agentBaseBranch). Git section names cannot hold spaces or
# punctuation, so everything outside [a-z0-9] is dropped rather than replaced -- "Blaze Survivor 2"
# becomes "blazesurvivor2". Falls back to "project" if the name is entirely non-alphanumeric.
project_slug() {
  local slug
  slug="$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]' | tr -cd 'a-z0-9')"
  printf '%s\n' "${slug:-project}"
}

# Replace one literal (not regex) placeholder in a file, in place. No-op when the file is missing or the
# placeholder is not present, which is what makes the whole personalize pass idempotent: the second
# apply_default_setup either finds a preserved file with nothing left to substitute, or a freshly copied
# placeholder file to fill in again. Best-effort -- a failed sed leaves the original untouched.
replace_placeholder_in_file() {
  local file="$1" needle="$2" value="$3" escaped_needle escaped_value
  [ -f "$file" ] || return 0
  grep -qF -- "$needle" "$file" 2>/dev/null || return 0
  # Escape for sed: the needle is a BRE, the value is replacement text. Both may contain / & \ and the
  # project name is user input, so neither can be interpolated raw.
  escaped_needle="$(printf '%s' "$needle" | sed -e 's/[][\.*^$\/&]/\\&/g')"
  escaped_value="$(printf '%s' "$value" | sed -e 's/[\/&\\]/\\&/g')"
  if sed "s/$escaped_needle/$escaped_value/g" "$file" >"${file}.tmp" 2>>"$BUILD_RUN_LOG"; then
    mv -f "${file}.tmp" "$file" 2>>"$BUILD_RUN_LOG" || rm -f "${file}.tmp"
  else
    rm -f "${file}.tmp"
    log "WARNING: could not personalize $file (placeholder '$needle' left as-is)"
  fi
}

# Turn the generic DefaultSetup copy into THIS project's copy. Everything the agent system needs to know
# about the project it is running in comes from .claude/project-profile.json, so that file is the one
# that actually matters; CLAUDE.md and .mcp.json carry the same name for humans and for the GitLab MCP.
# Runs after every extras copy (see apply_default_setup_extras) because that copy re-lays the
# placeholders each time.
personalize_default_setup() {
  local name slug
  name="$(basename "$PROJECT_PATH")"
  slug="$(project_slug "$name")"

  # The profile: projectName/solutionFile/gitConfigPrefix. Everything else in that file is left at the
  # template's values for the developer to tune (GETTING-STARTED.md section 2 walks through them).
  replace_placeholder_in_file "$PROJECT_PATH/.claude/project-profile.json" "__PROJECT_NAME__" "$name"
  replace_placeholder_in_file "$PROJECT_PATH/.claude/project-profile.json" "__PROJECT_SLUG__" "$slug"

  # The doc heading Claude reads first.
  replace_placeholder_in_file "$PROJECT_PATH/CLAUDE.md" "[Project Name]" "$name"

  # GITLAB_PROJECT_ID is "<group>/<project>". We know the project; the group is org-specific and is only
  # filled when the environment names one, so an unset EZG_GITLAB_GROUP leaves a placeholder that reads
  # as obviously-unfinished rather than a plausible wrong path.
  replace_placeholder_in_file "$PROJECT_PATH/.mcp.json" "YOUR_PROJECT" "$name"
  if [ -n "$EZG_GITLAB_GROUP" ]; then
    replace_placeholder_in_file "$PROJECT_PATH/.mcp.json" "YOUR_GROUP" "$EZG_GITLAB_GROUP"
  fi

  log "Personalized DefaultSetup for project '$name' (profile slug: $slug)"
  return 0
}

# Copy everything at the DefaultSetup root EXCEPT ProjectSettings (handled separately) into the project
# root -- i.e. the baked-in tooling like .claude/ and .mcp.json -- so a freshly created project ships
# with it. Best-effort and force-overwriting, consistent with the ProjectSettings overwrite, EXCEPT for
# DEFAULT_SETUP_PRESERVE: those are per-project config this script seeds once, so an existing copy is
# stashed across the overwrite instead of being replaced by the template's placeholder version.
apply_default_setup_extras() {
  local root="$DEFAULT_SETUP_DIR" entry name copied=0 rel stash="" preserved=0
  [ -d "$root" ] || return 0

  # 1) Stash the per-project files an earlier run (or an earlier apply in THIS run) already filled in,
  #    plus every base file this project edited in place (per its .claude/ezg-base.lock.json): the
  #    copy below would silently overwrite those edits. /update-ai moves them into overrides later.
  local keep=("${DEFAULT_SETUP_PRESERVE[@]}") edited="" base_tool="$PROJECT_PATH/.claude/skills/update-ai/scripts/ezg_base.py"
  if [ -f "$PROJECT_PATH/.claude/ezg-base.lock.json" ] && [ -f "$base_tool" ] && command -v python3 >/dev/null 2>&1; then
    edited="$(python3 "$base_tool" --root "$PROJECT_PATH" modified --include-merge 2>/dev/null || true)"
    while IFS= read -r rel; do
      [ -n "$rel" ] && keep+=("$rel")
    done <<<"$edited"
  fi
  if stash="$(mktemp -d "${TMPDIR:-/tmp}/ezg-preserve.XXXXXX" 2>/dev/null)"; then
    for rel in "${keep[@]}"; do
      [ -f "$PROJECT_PATH/$rel" ] || continue
      mkdir -p "$stash/$(dirname "$rel")" 2>/dev/null || continue
      cp -f "$PROJECT_PATH/$rel" "$stash/$rel" 2>>"$BUILD_RUN_LOG" && preserved=1
    done
  else
    stash=""
    log "WARNING: could not create a temp dir; existing project-profile.json/.mcp.json may be overwritten."
  fi

  # dotglob: include dotfiles (.claude, .mcp.json). nullglob: skip the loop when empty.
  shopt -s dotglob nullglob 2>/dev/null || true
  for entry in "$root"/*; do
    name="$(basename "$entry")"
    [ "$name" = "ProjectSettings" ] && continue
    # The `.agents/` link view is bootstrap's job, never a copy (see bootstrap_agent_system). The
    # published tarball already excludes it, so shipped builds never had it -- but a build run against
    # a LOCAL DefaultSetup/ would copy whatever link view happens to sit there, seeding the project
    # with one vintage of links before bootstrap rewrites them. Skipping it here makes the two paths
    # agree by construction instead of by what the upload script happened to exclude.
    [ "$name" = ".agents" ] && continue
    if cp -Rf "$entry" "$PROJECT_PATH/" 2>>"$BUILD_RUN_LOG"; then
      copied=1
    else
      log "WARNING: could not copy DefaultSetup extra into project: $name"
    fi
  done
  shopt -u dotglob nullglob 2>/dev/null || true

  # 2) Put the stashed per-project files back over the freshly copied placeholders.
  if [ -n "$stash" ]; then
    for rel in "${keep[@]}"; do
      [ -f "$stash/$rel" ] || continue
      cp -f "$stash/$rel" "$PROJECT_PATH/$rel" 2>>"$BUILD_RUN_LOG" \
        || log "WARNING: could not restore preserved file: $rel"
    done
    rm -rf "$stash"
  fi
  [ "$preserved" = "1" ] && log "Kept this project's existing ${DEFAULT_SETUP_PRESERVE[*]} (not re-seeded)."
  [ -n "$edited" ] && log "Kept base files this project edited in place (run /update-ai to move them into overrides): $(printf '%s' "$edited" | tr '\n' ' ')"

  if [ "$copied" = "1" ]; then
    log "Applied DefaultSetup extras (.claude, .mcp.json, ...) into: $PROJECT_PATH"
    # 3) Fill the placeholders the template ships. Cheap and idempotent, so it runs on every apply
    #    rather than being guarded -- the copy above re-lays them each time.
    personalize_default_setup
  fi
  return 0
}

apply_default_setup() {
  local src="$DEFAULT_SETUP_DIR/ProjectSettings"
  local dst="$PROJECT_PATH/ProjectSettings"

  if [ ! -d "$PROJECT_PATH" ]; then
    log "Project folder missing; skipping DefaultSetup overwrite: $PROJECT_PATH"
    return 0
  fi

  # 1) ProjectSettings overrides (the guaranteed bit -- baked-in tags/layers/build settings must win).
  if [ -d "$src" ]; then
    mkdir -p "$dst"
    log "Applying DefaultSetup overrides (overwriting ProjectSettings): $dst"
    # Copy the contents of DefaultSetup/ProjectSettings (the "/." form) so existing files in the
    # project's ProjectSettings are overwritten in place. Best-effort: keep going on a single failure.
    if cp -Rf "$src/." "$dst/" 2>>"$BUILD_RUN_LOG"; then
      DEFAULT_SETUP_OK=1
      log "DefaultSetup overrides applied successfully."
    else
      log "WARNING: some DefaultSetup files could not be copied; see $BUILD_RUN_LOG"
    fi
  else
    log "WARNING: no DefaultSetup/ProjectSettings available to overwrite (source missing): $src"
  fi

  # 2) Everything else at the DefaultSetup root (.claude/, .mcp.json, ...) -> project root.
  apply_default_setup_extras
}

# Run the generated project's own bootstrap so it arrives ready to use rather than one-manual-step short.
#
# Three things the agent system needs cannot travel inside the tarball, which is exactly why this call
# exists: the `.agents/` link view (symlinks do not survive a tarball on Windows, and dereferencing them
# ships a COPY that drifts from `.claude/` the moment anyone edits a skill), the backlog (it lives in
# `.git/backlog/`, so there must first BE a `.git/`), and the UI kit (extracted from this project's own
# screen-template prefabs and hash-bound to them).
#
# Best-effort by design: a project whose bootstrap failed is still a valid Unity project, and the script
# is idempotent, so the fix is always "run it again" -- never a reason to fail the build. One-shot so the
# EXIT-trap backstop does not repeat what the success path already did.
bootstrap_agent_system() {
  [ "$AGENT_BOOTSTRAP_RAN" = "0" ] || return 0

  local script="$PROJECT_PATH/.claude/scripts/bootstrap.sh"
  if [ ! -f "$script" ]; then
    log "WARNING: no .claude/scripts/bootstrap.sh in the project; skipping agent-system bootstrap."
    return 0
  fi

  AGENT_BOOTSTRAP_RAN=1

  # The backlog lives in the git COMMON dir, and bootstrap.sh only runs `git init` when it cannot find a
  # repo at all. Projects are created next to this script, which may itself sit inside a checkout (the
  # template repo, a Projects/ folder under version control, ...) -- and there the project would silently
  # adopt the PARENT repo: its backlog would land in the parent's .git/ and the loop would commit the
  # parent's branch. Give the project its own repo first whenever it does not already own the toplevel.
  # Compare physical paths on both sides: --show-toplevel resolves symlinks, and PROJECT_PATH often does
  # not (on macOS /tmp is a link to /private/tmp), so a textual compare would report a false mismatch.
  local toplevel="" project_real=""
  toplevel="$(cd "$PROJECT_PATH" 2>/dev/null && git rev-parse --show-toplevel 2>/dev/null)" || toplevel=""
  project_real="$(cd "$PROJECT_PATH" 2>/dev/null && pwd -P 2>/dev/null)" || project_real="$PROJECT_PATH"
  if [ -n "$toplevel" ] && [ "$toplevel" != "$project_real" ]; then
    log "Project sits inside another git repo ($toplevel); giving it its own repository instead."
    ( cd "$PROJECT_PATH" && git init >/dev/null 2>&1 ) \
      || log "WARNING: git init failed in $PROJECT_PATH; the backlog may attach to $toplevel"
  fi

  log "Bootstrapping the agent system (link view, git repo, backlog, UI kit)..."
  # bootstrap.sh resolves the repo root from its own location, so no cd is needed; it exits 1 when a step
  # failed and prints what to fix. Its output goes to the run log, and the summary line below tells the
  # user where to look.
  if bash "$script" >>"$BUILD_RUN_LOG" 2>&1; then
    log "Agent system ready. Next: fill .claude/project-profile.json — see .claude/docs/GETTING-STARTED.md"
  else
    log "WARNING: agent-system bootstrap reported problems; see $BUILD_RUN_LOG"
    log "         Re-run it any time: bash .claude/scripts/bootstrap.sh (idempotent)"
  fi
  return 0
}

# Unity pops a "Missing Signature" dialog on every editor open when a project pulls packages from a
# self-hosted scoped registry (ours is unsigned). Pre-set oneTimeWarningShown=1 in
# ProjectSettings/PackageManagerSettings.asset so the dialog never appears. When the asset already
# exists (Unity recreates it during the resolve pass) we flip just that flag in place to preserve any
# other settings; otherwise we write a minimal valid asset so the value is in place before the first
# editor launch. Idempotent: re-flipping an already-1 flag is a no-op.
suppress_missing_signature_warning() {
  local settings_file="$PROJECT_PATH/ProjectSettings/PackageManagerSettings.asset"

  if [ -f "$settings_file" ]; then
    if grep -q "oneTimeWarningShown:" "$settings_file"; then
      sed "s/oneTimeWarningShown: [0-9]*/oneTimeWarningShown: 1/" "$settings_file" >"${settings_file}.tmp" \
        && mv "${settings_file}.tmp" "$settings_file"
      log "Suppressed Missing Signature warning (oneTimeWarningShown=1) in existing PackageManagerSettings.asset"
    fi
    return
  fi

  mkdir -p "$PROJECT_PATH/ProjectSettings"
  cat >"$settings_file" <<'PMSETTINGS'
%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!114 &1
MonoBehaviour:
  m_ObjectHideFlags: 53
  m_CorrespondingSourceObject: {fileID: 0}
  m_PrefabInstance: {fileID: 0}
  m_PrefabAsset: {fileID: 0}
  m_GameObject: {fileID: 0}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {fileID: 13964, guid: 0000000000000000e000000000000000, type: 0}
  m_Name:
  m_EditorClassIdentifier:
  m_EnablePreReleasePackages: 0
  m_AdvancedSettingsExpanded: 1
  m_ScopedRegistriesSettingsExpanded: 1
  m_SeeAllPackageVersions: 0
  m_DismissPreviewPackagesInUse: 0
  oneTimeWarningShown: 1
  oneTimeDeprecatedPopUpShown: 0
  m_Registries:
  - m_Id: main
    m_Name:
    m_Url: https://packages.unity.com
    m_Scopes: []
    m_IsDefault: 1
    m_Capabilities: 7
    m_ConfigSource: 0
    m_Compliance:
      m_Status: 0
      m_Violations: []
  m_UserSelectedRegistryName:
  m_UserAddingNewScopedRegistry: 0
  m_RegistryInfoDraft:
    m_Modified: 0
    m_ErrorMessage:
    m_UserModificationsInstanceId: 0
    m_OriginalInstanceId: 0
  m_LoadAssets: 0
PMSETTINGS
  log "Wrote PackageManagerSettings.asset with Missing Signature warning suppressed (oneTimeWarningShown=1)"
}

# --login / --logout run on their own and stop here. The EXIT backstops (launcher, cache cleanup)
# are marked done first so they cannot touch a project or a cache this invocation never built.
if [ -n "$AUTH_ACTION" ]; then
  LAUNCHER_RAN=1
  CACHE_CLEANED=1
  case "$AUTH_ACTION" in
    logout) ezg_logout ;;
    login)
      SKIP_AUTH=0
      AUTH_FORCE=1
      ensure_authenticated
      log "Token đã lưu ở: $EZG_CRED_FILE"
      log "Đã ghi thông tin đăng nhập registry vào: $UPM_CONFIG_FILE"
      ;;
  esac
  SCRIPT_SUCCEEDED=1
  exit 0
fi

# Sign in first: this gates everything the run downloads, and it also writes ~/.upmconfig.toml, which
# Unity needs later when it resolves com.ezg.* from the same host.
ensure_authenticated

prompt_project_name

if [ "$OS_NAME" = "windows" ]; then
  PROJECT_PATH="$(to_unix_path "$PROJECT_PATH")"
  PACKAGE_TEMPLATE_DIR="$(to_unix_path "$PACKAGE_TEMPLATE_DIR")"
  TEMPLATE_FILE="$(to_unix_path "$TEMPLATE_FILE")"
  DOWNLOAD_CACHE_DIR="$(to_unix_path "$DOWNLOAD_CACHE_DIR")"
fi

PROJECT_PATH="$(abspath "$PROJECT_PATH")"
PACKAGE_TEMPLATE_DIR="$(abspath "$PACKAGE_TEMPLATE_DIR")"
TEMPLATE_FILE="$(abspath "$TEMPLATE_FILE")"
DOWNLOAD_CACHE_DIR="$(abspath "$DOWNLOAD_CACHE_DIR")"
mark_download_cache_state

if [ ! -d "$PACKAGE_TEMPLATE_DIR" ]; then
  mkdir -p "$PACKAGE_TEMPLATE_DIR"
  log "Created missing package template folder: $PACKAGE_TEMPLATE_DIR"
fi
download_remote_template
[ -f "$TEMPLATE_FILE" ] || die "Unity template file not found: $TEMPLATE_FILE"

UNITY_EXECUTABLE="$(choose_unity)"
[ -n "$UNITY_EXECUTABLE" ] || die "Unity executable selection failed."
UNITY_SELECTED_VERSION="$(unity_version_from_path "$UNITY_EXECUTABLE")"

log "OS detected: $OS_NAME"
log "Unity selected: $UNITY_SELECTED_VERSION"
log "Project path: $PROJECT_PATH"
log "Preparing template files..."
prepare_template_files

MANIFEST_PACKAGE_COUNT="$(count_manifest_dependencies)"
if [ "$SKIP_IMPORT" -eq 0 ]; then
  UNITYPACKAGE_COUNT="$(count_unitypackages)"
else
  UNITYPACKAGE_COUNT=0
fi

NEED_CREATE=0
if project_needs_creation; then
  NEED_CREATE=1
fi

INSTALL_TOTAL_STEPS=$((MANIFEST_PACKAGE_COUNT + UNITYPACKAGE_COUNT))
if [ "$NEED_CREATE" -eq 1 ]; then
  INSTALL_TOTAL_STEPS=$((INSTALL_TOTAL_STEPS + 1))
fi
if [ "$SKIP_IMPORT" -eq 0 ]; then
  # Extra step: the single Unity pass that resolves UPM packages and compiles everything.
  INSTALL_TOTAL_STEPS=$((INSTALL_TOTAL_STEPS + 1))
fi

log "Install progress: 0/$INSTALL_TOTAL_STEPS"

mkdir -p "$PROJECT_PATH"

if [ "$NEED_CREATE" -eq 1 ]; then
  create_project_skeleton
else
  log "Existing Unity project detected. It will be updated."
fi

# Write the launcher now, right after the project skeleton exists, BEFORE the import/compile pass.
# resolve_packages can die on script compile errors (common when SDKs first land), so creating the
# launcher here guarantees the user still gets a double-clickable .command/.bat even if compilation
# fails. The launcher reads the Unity version at its own run time, so it does not need a compiled project.
generate_launcher

# Write the full manifest in one pass. Order no longer matters: extraction (below) drops SDK
# assets into Assets/ without launching Unity, so the project never needs to compile until the
# single final resolve pass when everything is already in place.
log "Updating Packages/manifest.json with $MANIFEST_PACKAGE_COUNT package(s)..."
merge_manifest "all" "$MANIFEST_PACKAGE_COUNT"

# Pre-suppress the "Missing Signature" dialog before Unity ever opens (our scoped registry is unsigned).
suppress_missing_signature_warning

# Make sure DefaultSetup is on disk (local copy or fetched from R2) before we apply it below.
ensure_default_setup

# From here on the EXIT trap guarantees DefaultSetup is applied even if resolve_packages dies.
APPLY_DEFAULT_SETUP_PENDING=1

if [ "$SKIP_IMPORT" -eq 0 ]; then
  # Extract the .unitypackage SDKs straight into Assets/ (no per-package Unity launch), drop any
  # declared sample/demo paths, then do one Unity pass that resolves UPM packages and compiles
  # everything together.
  extract_unitypackages
  apply_remove_paths
  archive_firebase_desktop_plugins
  # Overwrite ProjectSettings BEFORE Unity opens so the very first compile already sees our baked-in
  # tags/layers/build settings (apply_default_setup is best-effort and safe to call repeatedly).
  apply_default_setup
  resolve_packages
  apply_embed_packages
else
  log "Skipping .unitypackage extraction because --skip-import was provided."
fi

# Re-apply after the Unity pass in case it rewrote any ProjectSettings file, before the launcher
# opens. (The EXIT trap is the backstop for the failure path.)
apply_default_setup

# Now that .claude/ is in place and personalized, make the project usable by the agent system: link view,
# git init, backlog, UI kit. Deliberately AFTER the final apply -- bootstrap creates the `.agents/` links
# and an earlier apply would have copied over them.
bootstrap_agent_system

cleanup_download_cache
log "Done. Open the project in Unity: $PROJECT_PATH"
SCRIPT_SUCCEEDED=1

# Project is fully built; auto-open it in Unity by running the generated launcher.
run_launcher
