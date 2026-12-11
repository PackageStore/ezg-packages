# bootstrap.ps1 - make a checkout usable by the agent system. Run it ONCE after
# cloning this repo, or after generating a project from the base template.
# Windows twin of bootstrap.sh - keep the two in lockstep (same steps, same order,
# same exit codes).
#
# WHY THIS EXISTS
# ---------------
# Three things the agent system needs cannot be shipped as files in git:
#
#   1. The link view (.claude\ <-> .agents\). Junctions are gitignored on purpose -
#      a tracked link breaks `git switch` on Windows, and a link that survives a
#      tarball extraction becomes a stale COPY rather than a link.
#   2. The backlog. It lives in the git common dir (.git\backlog\), which by
#      construction is not trackable, so a fresh clone always starts without one.
#   3. The UI kit. It is extracted from THIS project's screen-template prefabs and
#      carries a hash of them, so a kit shipped from anywhere else describes the
#      wrong game and every mockup run rejects it as stale.
#
# So all three are created here instead. Everything this script does is idempotent -
# re-running it is the supported way to repair a half-broken checkout.
#
# ONE FILE, BOTH DIRECTIONS
# -------------------------
# This repo keeps the real files in .agents\ and links .claude\ at them; the base
# template inverts that. The script globs for whichever sync-to-*.ps1 sits next to
# it rather than naming a direction, so the same source works in both places and
# the template's port step has no name to rewrite.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File .agents/scripts/bootstrap.ps1
#   powershell -ExecutionPolicy Bypass -File .claude/scripts/bootstrap.ps1   # template layout

[CmdletBinding()]
param()

# Deliberately NOT "Stop": a failing step must be reported and the remaining steps
# still attempted, so one run tells the developer everything that is wrong.
$ErrorActionPreference = "Continue"

$ScriptDir = $PSScriptRoot
$RepoRoot = Split-Path -Parent (Split-Path -Parent $ScriptDir)
Set-Location $RepoRoot

$stepFailed = $false
function Write-Fail($msg) {
    Write-Host "  ERROR: $msg" -ForegroundColor Red
    $script:stepFailed = $true
}

Write-Host "=== bootstrap ===" -ForegroundColor Cyan
Write-Host "Repo: $RepoRoot" -ForegroundColor Gray
Write-Host ""

# --- python -----------------------------------------------------------------
# Every deterministic script in the toolchain is Python. `py` (the Windows launcher)
# comes first on purpose: a stock Windows box resolves `python3` to the Microsoft
# Store stub, which EXISTS on PATH but exits 9009 without running anything. So a
# candidate only counts once it has actually printed a version.
$py = $null
foreach ($candidate in @("py", "python3", "python")) {
    if (-not (Get-Command $candidate -ErrorAction SilentlyContinue)) { continue }
    & $candidate --version 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) { $py = $candidate; break }
}
if (-not $py) { Write-Fail "no working Python on PATH - install Python 3.9+ (or disable the Store alias) and re-run." }

# --- 1. link view -----------------------------------------------------------
Write-Host "[1/8] Link view" -ForegroundColor Cyan
$syncScript = Get-ChildItem -Path $ScriptDir -Filter "sync-to-*.ps1" -File -ErrorAction SilentlyContinue |
              Select-Object -First 1
if ($syncScript) {
    & powershell -ExecutionPolicy Bypass -File $syncScript.FullName
    if ($LASTEXITCODE -ne 0) { Write-Fail "$($syncScript.Name) failed" }
} else {
    Write-Fail "no sync-to-*.ps1 next to this script - cannot create the link view"
}
Write-Host ""

# --- 2. git repository ------------------------------------------------------
# The backlog is stored inside the git common dir, so a project that has not been
# `git init`-ed yet cannot have one. A project generated from the base template is
# exactly that case, and initialising is the only sensible answer - an empty repo
# with no commits and no remote is trivially undone (remove the .git folder).
Write-Host "[2/8] Git repository" -ForegroundColor Cyan
git rev-parse --git-dir 2>&1 | Out-Null
$isRepo = ($LASTEXITCODE -eq 0)
if ($isRepo) {
    Write-Host "  OK  already a git repository" -ForegroundColor Green
} else {
    Write-Host "  NEW running 'git init' (the backlog lives in .git\ and needs one)" -ForegroundColor Yellow
    git init 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { Write-Fail "git init failed" } else { $isRepo = $true }
}
Write-Host ""

# --- 3. backlog -------------------------------------------------------------
Write-Host "[3/8] Backlog" -ForegroundColor Cyan
if ($py -and $isRepo) {
    & $py (Join-Path $ScriptDir "backlog-ops.py") init | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Fail "backlog-ops.py init failed"
    } else {
        $commonDir = (git rev-parse --git-common-dir).Trim()
        Write-Host "  OK  $commonDir\backlog" -ForegroundColor Green
        # Off-machine copy: the backlog is never committed, so a dead disk would take it along. The Stop
        # hook shipped in .claude/settings.json runs backlog-backup.py after every Claude Code turn and
        # pushes a changed backlog to backlog/<dev> on origin. Check only - settings.json belongs to the
        # base and is never written here; on an empty backlog it also says when the remote already holds
        # this developer's one (new machine -> backlog-backup.py restore). Never fatal.
        $backup = Join-Path $ScriptDir "backlog-backup.py"
        if (Test-Path -LiteralPath $backup) {
            & $py $backup install --check 2>&1 | ForEach-Object { Write-Host "  $_" }
        }
    }
} else {
    Write-Fail "skipped (needs python3 + a git repository)"
}
Write-Host ""

# --- 4. UI kit --------------------------------------------------------------
# Generate only when there is nothing there: a MISSING kit blocks /ui-mockup
# outright, while a STALE one is a real diff over tracked, generated files that
# the developer should produce and review deliberately. Neither case is fatal -
# a project without UI prefabs is a perfectly good state, and bootstrap that
# reports INCOMPLETE for it would train everyone to ignore the exit code.
Write-Host "[4/8] UI kit" -ForegroundColor Cyan
$kitSync = Join-Path $ScriptDir "ui-kit-sync.py"
$kitState = ""
if ($py) {
    # --check exits 1 when the kit is stale, so the exit code is not an error
    # signal here — the JSON body is what carries the state.
    $raw = (& $py $kitSync --check 2>$null) -join "`n"
    if ($raw) {
        try { $kitState = [string]((ConvertFrom-Json $raw).state) } catch { $kitState = "" }
    }
}
switch ($kitState) {
    "fresh"        { Write-Host "  OK  kit matches the screen templates" -ForegroundColor Green }
    "no-templates" { Write-Host "  --  no screen templates in this project yet - nothing to extract" }
    "missing"      {
        Write-Host "  NEW generating the UI kit from this project's templates" -ForegroundColor Yellow
        & $py $kitSync 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { Write-Host "  WARN ui-kit-sync.py failed - run it by hand to see why" -ForegroundColor Yellow }
    }
    "stale"        { Write-Host "  WARN kit is out of date (see next steps)" -ForegroundColor Yellow }
    ""             { Write-Host "  WARN could not read the kit state (needs python3)" -ForegroundColor Yellow }
    default        { Write-Host "  WARN kit state: $kitState (see next steps)" -ForegroundColor Yellow }
}
Write-Host ""

# --- 5. Art style -----------------------------------------------------------
# ArtStyle.md is OWNED BY THE PROJECT (its palette, kit, rejected directions) and is
# never shipped by the template - only ArtStyle.template.md is, so a template update
# can never overwrite a filled-in style guide. Copy the frame when the project has
# none; an unfilled one is a next-step note, not a failure.
Write-Host "[5/8] Art style" -ForegroundColor Cyan
$docsDir = Join-Path (Split-Path -Parent $ScriptDir) "docs"
$artDoc = Join-Path $docsDir "ArtStyle.md"
$artTemplate = Join-Path $docsDir "ArtStyle.template.md"
$artState = ""
if (Test-Path $artDoc) {
    if (Select-String -Path $artDoc -Pattern '^\*\*Status:\*\* template' -Quiet) {
        $artState = "template"
        Write-Host "  WARN ArtStyle.md is still the empty frame (see next steps)" -ForegroundColor Yellow
    } else {
        Write-Host "  OK  ArtStyle.md present" -ForegroundColor Green
    }
} elseif (Test-Path $artTemplate) {
    try {
        Copy-Item $artTemplate $artDoc -ErrorAction Stop
        $artState = "template"
        Write-Host "  NEW ArtStyle.md created from the template" -ForegroundColor Yellow
    } catch {
        Write-Fail "could not create ArtStyle.md"
    }
} else {
    Write-Host "  --  no ArtStyle.template.md in this setup - skipped"
}
Write-Host ""

# --- 6. QA profile ----------------------------------------------------------
# QaProfile.md (+ docs/qa/charters/) is OWNED BY THE PROJECT: the conventions, live/dead
# screens, verified cheats and test charters that /auto-test-device reads. The template
# ships only QaProfile.template.md, so a template update can never overwrite it. Copy the
# frame when the project has none; the real values come from
# `qadevice.py profile init` (it scans the repo), which is a next-step note, not a failure.
Write-Host "[6/8] QA profile" -ForegroundColor Cyan
$qaDoc = Join-Path $docsDir "QaProfile.md"
$qaTemplate = Join-Path $docsDir "QaProfile.template.md"
$qaChartersDir = Join-Path (Join-Path $docsDir "qa") "charters"
$qaState = ""
if (Test-Path $qaDoc) {
    if (Select-String -Path $qaDoc -Pattern '^\*\*Status:\*\* template' -Quiet) {
        $qaState = "template"
        Write-Host "  WARN QaProfile.md is still the empty frame (see next steps)" -ForegroundColor Yellow
    } else {
        Write-Host "  OK  QaProfile.md present" -ForegroundColor Green
    }
} elseif (Test-Path $qaTemplate) {
    try {
        Copy-Item $qaTemplate $qaDoc -ErrorAction Stop
        $qaState = "template"
        Write-Host "  NEW QaProfile.md created from the template" -ForegroundColor Yellow
    } catch {
        Write-Fail "could not create QaProfile.md"
    }
} else {
    Write-Host "  --  no QaProfile.template.md in this setup - skipped"
}
if ((Test-Path $qaDoc) -and -not (Test-Path $qaChartersDir)) {
    try {
        New-Item -ItemType Directory -Path $qaChartersDir -Force -ErrorAction Stop | Out-Null
        Write-Host "  NEW docs/qa/charters/ created (test charters live here, committed with the repo)" -ForegroundColor Yellow
    } catch {
        Write-Fail "could not create docs/qa/charters"
    }
}
Write-Host ""

# --- 7. Project instructions ------------------------------------------------
# CLAUDE.md is OWNED BY THE TEMPLATE (Feature Hub / agents-update overwrite it) and
# imports CLAUDE_PROJECT.md, which is OWNED BY THE PROJECT and never shipped - only
# docs/CLAUDE_PROJECT.template.md is. Copy the frame to the repo root when there is
# none, so the import always resolves; an unfilled one is a next-step note, not a
# failure. An existing file is never touched.
Write-Host "[7/8] Project instructions" -ForegroundColor Cyan
$projDoc = Join-Path $RepoRoot "CLAUDE_PROJECT.md"
$projTemplate = Join-Path $docsDir "CLAUDE_PROJECT.template.md"
$projState = ""
if (Test-Path $projDoc) {
    if (Select-String -Path $projDoc -Pattern '^\*\*Status:\*\* template' -Quiet) {
        $projState = "template"
        Write-Host "  WARN CLAUDE_PROJECT.md is still the empty frame (see next steps)" -ForegroundColor Yellow
    } else {
        Write-Host "  OK  CLAUDE_PROJECT.md present" -ForegroundColor Green
    }
} elseif (Test-Path $projTemplate) {
    try {
        Copy-Item $projTemplate $projDoc -ErrorAction Stop
        $projState = "template"
        Write-Host "  NEW CLAUDE_PROJECT.md created from the template" -ForegroundColor Yellow
    } catch {
        Write-Fail "could not create CLAUDE_PROJECT.md"
    }
} else {
    Write-Host "  --  no CLAUDE_PROJECT.template.md in this setup - skipped"
}
Write-Host ""

# --- 8. Code index ----------------------------------------------------------
# CodeGraph is optional-but-load-bearing: agents query it first and fall back to
# Grep/Read without it, so a missing index costs tokens and precision, never
# correctness. Its db (.codegraph\) is gitignored, so every machine builds its own:
# `init` the first time, `sync` after that. Never fatal, and never able to stall
# bootstrap - this also runs unattended inside the template build (no terminal):
# the CLI gets no stdin, and its whole process tree is stopped after
# $codegraphTimeoutS. Installing the CLI is left to the developer (npm, see below).
Write-Host "[8/8] Code index (CodeGraph)" -ForegroundColor Cyan
$codegraphTimeoutS = 300
# The runner is the same Python in bootstrap.sh: exit code of the command, 124 = stopped.
# (No double quote inside it: Windows PowerShell would mangle one in a native argument.)
$boundedRunner = @'
import os, signal, subprocess, sys
limit, cmd = float(sys.argv[1]), sys.argv[2:]
nt = os.name == 'nt'
try:
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=not nt)
except OSError:
    sys.exit(127)
try:
    sys.exit(p.wait(timeout=limit))
except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
    if nt:
        subprocess.call(['taskkill', '/F', '/T', '/PID', str(p.pid)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        os.killpg(p.pid, signal.SIGKILL)
    p.wait()
    sys.exit(124 if isinstance(exc, subprocess.TimeoutExpired) else 130)
'@
# -CommandType Application: the npm shim codegraph.cmd (or an .exe), never the .ps1 twin.
$codegraph = Get-Command codegraph -CommandType Application -ErrorAction SilentlyContinue |
             Select-Object -First 1
if (-not $codegraph) {
    Write-Host "  --  codegraph not on PATH - agents run in Grep/Read fallback (install: npm install -g @colbymchenry/codegraph)"
} elseif (-not $py) {
    Write-Host "  --  skipped (needs Python to run codegraph with a time limit)"
} else {
    if (Test-Path -LiteralPath (Join-Path $RepoRoot ".codegraph\codegraph.db")) {
        $cgVerb = "sync"
        Write-Host "  OK  index present - refreshing it (codegraph sync)" -ForegroundColor Green
    } else {
        $cgVerb = "init"
        Write-Host "  NEW building the index (codegraph init, one-off)" -ForegroundColor Yellow
    }
    & $py -c $boundedRunner $codegraphTimeoutS $codegraph.Source $cgVerb
    switch ($LASTEXITCODE) {
        0       { }
        124     { Write-Host "  WARN codegraph $cgVerb still running after ${codegraphTimeoutS}s - stopped; run it by hand" -ForegroundColor Yellow }
        default { Write-Host "  WARN codegraph $cgVerb failed - run it by hand to see why" -ForegroundColor Yellow }
    }
}
Write-Host ""

# --- what the project still owes --------------------------------------------
# Two things bootstrap deliberately does NOT decide for the developer: the
# per-project profile values, and whether this repo has a remote at all.
Write-Host "=== next steps ===" -ForegroundColor Cyan

$profileFile = @(
    (Join-Path $RepoRoot ".agents\project-profile.json"),
    (Join-Path $RepoRoot ".claude\project-profile.json")
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $profileFile) {
    Write-Host "  - No project-profile.json - the built-in defaults in project_profile.py apply."
    Write-Host "    Add one when a path, branch or threat surface differs from the defaults."
} elseif (Select-String -Path $profileFile -Pattern '__PROJECT_NAME__|__PROJECT_SLUG__' -Quiet) {
    Write-Host "  - [ACTION] $profileFile still has __PROJECT_NAME__ placeholders - fill them in." -ForegroundColor Yellow
} else {
    Write-Host "  - Profile: $profileFile"
}

git remote get-url origin 2>&1 | Out-Null
if ($LASTEXITCODE -eq 0) {
    Write-Host "  - Remote: origin is configured; the backlog loop will push each done task."
} else {
    Write-Host "  - No 'origin' remote: the backlog loop commits locally and skips every push."
    Write-Host "    That is a supported mode - add a remote whenever you are ready."
}

if ($kitState -and $kitState -notin @("fresh", "no-templates", "missing")) {
    Write-Host "  - [ACTION] UI kit needs regenerating: python3 .agents/scripts/ui-kit-sync.py" -ForegroundColor Yellow
    Write-Host "    (it is generated from the screen templates - see .agents/skills/ui-kit/SKILL.md)"
}

if ($artState -eq "template") {
    Write-Host "  - [ACTION] Fill in .claude/docs/ArtStyle.md (palette, UI kit, layout, fonts) - every visual" -ForegroundColor Yellow
    Write-Host "    skill reads it. Its § Bootstrap says how to draft it from the project's own art."
}

if ($qaState -eq "template") {
    Write-Host "  - [ACTION] Draft the QA profile: python3 .claude/skills/auto-test-device/scripts/qadevice.py profile init" -ForegroundColor Yellow
    Write-Host "    (scans the repo, fills .claude/project-profile.json[`"qa`"] + .claude/docs/QaProfile.md - review, then commit)."
}

if ($projState -eq "template") {
    Write-Host "  - [ACTION] Fill in CLAUDE_PROJECT.md (game, gameplay buckets, project-only rules) - Claude loads it" -ForegroundColor Yellow
    Write-Host "    in every session through CLAUDE.md. Never edit CLAUDE.md itself: template updates overwrite it."
}

Write-Host "  - [ACTION] Open the project in Unity, then run /setup-project in Claude Code - it opens the" -ForegroundColor Yellow
Write-Host "    Ezg > EzgKit window (identity, marketing sheet, ads & privacy, IAP list, ArtStyle, localization)." -ForegroundColor Yellow
Write-Host "  - Queue work with /planning-task then /add-to-backlog, and run it with /run-backlog."
Write-Host ""

if ($stepFailed) {
    Write-Host "=== bootstrap INCOMPLETE - fix the errors above and re-run ===" -ForegroundColor Red
    exit 1
}
Write-Host "=== bootstrap done ===" -ForegroundColor Cyan
exit 0
