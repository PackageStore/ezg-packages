# Unity RAM guard (Windows) - twin of unity-ram-guard.sh, keep the two in lockstep.
#
# The backlog loop (run-backlog-loop-core.ps1, Current mode) runs this before EVERY agent session, and a
# hand-run /run-backlog runs it once after `pick` (run-backlog SKILL.md STEP 1). It measures the memory this
# project's Unity Editor holds and, at or above the limit, restarts the Editor in two steps with the
# /restart-unity skill's script (.claude/skills/restart-unity/scripts/restart-unity.ps1): `-NoLaunch -Project
# <repo>` (forced kill, NO save), then `-OpenOnly -Project <repo>` (reopen the Unity version of
# ProjectVersion.txt with -ignoreCompilerErrors, so a project that does not compile cannot hold the new Editor at
# the Safe Mode dialog), then waits until the new Editor's Unity MCP bridge is up, so the task starts on a fresh
# Editor.
#
#   powershell -ExecutionPolicy Bypass -File .claude/scripts/unity-ram-guard.ps1 [-DryRun] [-Config] [-BootWaitSec 600] [-MinEditorAgeSec 1200]
#
# Limit: env BACKLOG_UNITY_RAM_LIMIT_GB, in GB (1 GB = 1024^3 bytes, as Task Manager counts), decimals allowed
# ("12", "8.5", "8,5", "12GB"). Unset or empty = 10. 0 = guard off. Anything else = a warning and 10.
#
# Measured: PRIVATE BYTES (Task Manager > Details > "Commit size") of the main Editor - the Unity.exe without
# -batchmode whose -projectPath is this repo, matched like restart-unity.ps1 - plus the Editor's own
# processes under it: every descendant whose executable lives in the Editor's install folder (this project's
# AssetImportWorkers, shader compilers, package manager, licensing client...). Anything else under it (Unity
# Hub, an IDE opened from Unity, another project's Unity) is neither counted nor walked into. Private bytes,
# not the working set: Windows trims an idle Editor's working set to a few hundred MB while it still holds
# every allocation (paged out), and that bloated Editor is exactly the one worth restarting.
#
# restart-unity.ps1 kills the Editor's WHOLE process tree (taskkill /T), so the guard does not restart when:
#   - this script itself (the backlog loop) runs inside that tree - the kill would take the loop down;
#   - another project's Unity runs inside that tree (opened from a Hub or a tool the Editor launched);
#   - an IDE, a terminal or a Claude session runs inside that tree (e.g. an IDE opened by "Open C# Project");
#   - the Editor started less than -MinEditorAgeSec ago (default 20 min): it may still be importing, and a
#     forced kill mid-import only makes the next start longer;
#   - the Editor is the one a previous restart brought up already over the limit (the limit is too low for
#     this project, restarting again cannot help) - until it grows 50% past that fresh size;
#   - restart-unity.ps1 -Status does not list the measured Editor as this project's (the two would disagree on
#     what to kill, and a reopen next to a live Editor would put two Editors on one project);
#   - restart-unity.ps1 -Status also lists a process that is not a Unity.exe of exactly this project (its match
#     is exact today; checked anyway, as unity-ram-guard.sh does, so a looser match never kills another Editor);
#   - the Unity.exe -OpenOnly would start is missing or is not the one the Editor runs now: with no Editor left
#     it starts the m_EditorVersion of ProjectVersion.txt from the Unity Hub folders only (resolved here the
#     same way), so an Editor installed elsewhere could leave the project closed, or bring it back in another
#     Unity version.
# Other processes in the tree (Unity Hub, adb, a build daemon) are named in the output before they are closed.
#
# Exit: 0 = nothing to do (under the limit / no Editor open for this project / guard off / -DryRun / -Config)
#       3 = restarted; the new Editor is up (its Unity MCP bridge registered - or, in a project without the
#           com.anklebreaker.unity-mcp plugin, a fixed 300s boot wait) or -BootWaitSec 0 (not awaited)
#       4 = restarted, but the new Editor was not confirmed up within -BootWaitSec (still booting, or it exited)
#       2 = restart failed: the kill step (-NoLaunch) failed and the old Editor still runs, or the Editor was
#           killed but the reopen step (-OpenOnly) reported an error and no new Editor came up
#       5 = at or above the limit, restart skipped (one of the cases above)
#       1 = could not measure / restart-unity.ps1 missing - nothing was killed
# The caller never stops on any of them: the task starts anyway (the run-backlog Editor probes handle a
# missing Editor exactly as they always did).
param(
    [switch]$DryRun,
    [switch]$Config,
    [int]$BootWaitSec = 600,
    [int]$MinEditorAgeSec = 1200
)
$ErrorActionPreference = 'Continue'

$ENV_NAME = 'BACKLOG_UNITY_RAM_LIMIT_GB'
$DEFAULT_LIMIT_GB = 10
$BYTES_PER_GB = 1073741824.0
$POLL_SECONDS = 5
# The bridge unregisters during every domain reload, so it must be seen on consecutive polls.
$READY_POLLS = 2
# No Editor process for this project on this many consecutive polls = it died while booting.
$GONE_POLLS = 3
# Same boot allowance the loop's EDITOR_REQUIRED recovery gives, for a project without the MCP plugin.
$NO_PLUGIN_WAIT_SECONDS = 300
# A broken WMI service must not hang the backlog loop.
$CIM_TIMEOUT_SECONDS = 60
# An Editor that came up over the limit is restarted again only once it holds this much more than then.
$REGROW_FACTOR = 1.5
$MCP_PLUGIN = 'com.anklebreaker.unity-mcp'
$STATE_FILE_NAME = 'unity-ram-guard.state'
# Interactive apps a tree kill must never take down (an IDE Unity opened, a terminal, a Claude session).
$INTERACTIVE_APPS = @('code.exe', 'code - insiders.exe', 'cursor.exe', 'windsurf.exe', 'antigravity.exe', 'rider64.exe', 'rider.exe',
    'devenv.exe', 'idea64.exe', 'idea.exe', 'pycharm64.exe', 'sublime_text.exe', 'notepad++.exe', 'windowsterminal.exe', 'claude.exe')
# Claude Code run by node from its npm package (node ...\@anthropic-ai\claude-code\cli.js).
$CLAUDE_PACKAGE_PATTERN = '(?i)[\\/]@anthropic-ai[\\/]claude-code[\\/]'
$INVARIANT = [Globalization.CultureInfo]::InvariantCulture

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = (& git -C $scriptDir rev-parse --show-toplevel 2>$null)
if (-not $repoRoot) { $repoRoot = (Resolve-Path (Join-Path $scriptDir '..\..')).Path }
$repoRoot = ([string]$repoRoot -replace '/', '\').TrimEnd('\')
$rootNorm = $repoRoot.ToLowerInvariant()
# The /restart-unity skill's own script: the only one that takes -Project and -Status.
$restartScript = Join-Path $scriptDir '..\skills\restart-unity\scripts\restart-unity.ps1'

# Straight to this process's stdout: the loop captures it, and nothing here can leak into a return value.
function Say([string]$Message) { [Console]::Out.WriteLine("unity-ram-guard: $Message") }

function Format-Gb([double]$Bytes) { return ($Bytes / $BYTES_PER_GB).ToString('0.00', $INVARIANT) }

function Resolve-RamLimit {
    $raw = [string][Environment]::GetEnvironmentVariable($ENV_NAME)
    $trimmed = $raw.Trim()
    if (-not $trimmed) {
        return [pscustomobject]@{ Gb = [double]$DEFAULT_LIMIT_GB; Source = "default, $ENV_NAME unset"; Warning = '' }
    }
    $norm = (($trimmed -replace '(?i)\s*gi?b?$', '') -replace ',', '.').Trim()
    if ($norm -match '^[0-9]{1,6}(\.[0-9]{1,6})?$') {
        return [pscustomobject]@{ Gb = [double]::Parse($norm, $INVARIANT); Source = "$ENV_NAME=$trimmed"; Warning = '' }
    }
    return [pscustomobject]@{
        Gb      = [double]$DEFAULT_LIMIT_GB
        Source  = "default, $ENV_NAME invalid"
        Warning = "$ENV_NAME='$raw' is not a number of GB (e.g. 10 or 8.5) - using the default $DEFAULT_LIMIT_GB GB"
    }
}

# Same -projectPath match as Find-EditorProcesses in restart-unity.ps1, minus the batchmode processes: the
# guard and the restart must agree on which Editor is "this project's".
function Test-ProjectMainEditor($Proc) {
    if ($Proc.Name -ne 'Unity.exe' -or -not $Proc.CommandLine) { return $false }
    $cmd = [string]$Proc.CommandLine
    $m = [regex]::Match($cmd, '(?i)-projectpath\s+(?:"([^"]+)"|(\S+))')
    if (-not $m.Success) { return $false }
    $path = if ($m.Groups[1].Success) { $m.Groups[1].Value } else { $m.Groups[2].Value }
    $path = ($path -replace '/', '\').TrimEnd('\').ToLowerInvariant()
    if ($path -ne $rootNorm) { return $false }
    return -not ($cmd -match '(?i)-batchmode')
}

# Project of ANY Unity command line - also the workers' quoted form "-projectPath" "D:/x" - normalized;
# '' when there is none.
function Get-UnityProjectArg([string]$Cmd) {
    $m = [regex]::Match([string]$Cmd, '(?i)"?-projectpath"?\s+(?:"([^"]+)"|(\S+))')
    if (-not $m.Success) { return '' }
    $path = if ($m.Groups[1].Success) { $m.Groups[1].Value } else { $m.Groups[2].Value }
    return ($path -replace '/', '\').TrimEnd('\').ToLowerInvariant()
}

# A child created before its parent is a recycled parent PID, not a real child.
function Test-RealChild($Child, $Parent) {
    if (-not $Child.CreationDate -or -not $Parent.CreationDate) { return $true }
    return ($Child.CreationDate -ge $Parent.CreationDate)
}

function Measure-EditorTree($Table) {
    $byPid = @{}
    $children = @{}
    foreach ($p in $Table) {
        $byPid[[int]$p.ProcessId] = $p
        $parentId = [int]$p.ParentProcessId
        if (-not $children.ContainsKey($parentId)) { $children[$parentId] = New-Object System.Collections.ArrayList }
        [void]$children[$parentId].Add($p)
    }
    $mains = @($Table | Where-Object { Test-ProjectMainEditor $_ })

    # What taskkill /T may take down: every descendant by parent PID, no creation-time check (conservative),
    # and the true process tree (creation-time checked) inside it.
    $killTree = @{}
    $realTree = @{}
    $queue = New-Object System.Collections.Queue
    foreach ($m in $mains) { $killTree[[int]$m.ProcessId] = $true; $realTree[[int]$m.ProcessId] = $true; $queue.Enqueue($m) }
    while ($queue.Count -gt 0) {
        $parent = $queue.Dequeue()
        $kids = $children[[int]$parent.ProcessId]
        if (-not $kids) { continue }
        foreach ($k in $kids) {
            if ($killTree.ContainsKey([int]$k.ProcessId)) { continue }
            $killTree[[int]$k.ProcessId] = $true
            if ($realTree.ContainsKey([int]$parent.ProcessId) -and (Test-RealChild $k $parent)) { $realTree[[int]$k.ProcessId] = $true }
            $queue.Enqueue($k)
        }
    }

    # What is counted: the Editor's own processes, i.e. executables inside its install folder (a Unity.exe
    # only when it works for THIS project). Nothing else is counted or walked into.
    $installDirs = @($mains | Where-Object { $_.ExecutablePath } |
        ForEach-Object { (Split-Path -Parent ([string]$_.ExecutablePath)).TrimEnd('\').ToLowerInvariant() + '\' } | Select-Object -Unique)
    $counted = @{}
    $editorBytes = [double]0
    $childBytes = [double]0
    $childCount = 0
    foreach ($m in $mains) { $counted[[int]$m.ProcessId] = $true; $editorBytes += [double]$m.PrivatePageCount; $queue.Enqueue($m) }
    $outsiders = New-Object System.Collections.ArrayList
    $foreignUnity = New-Object System.Collections.ArrayList
    while ($queue.Count -gt 0) {
        $parent = $queue.Dequeue()
        $kids = $children[[int]$parent.ProcessId]
        if (-not $kids) { continue }
        foreach ($k in $kids) {
            $kidId = [int]$k.ProcessId
            if ($counted.ContainsKey($kidId) -or -not (Test-RealChild $k $parent)) { continue }
            $exe = ([string]$k.ExecutablePath).ToLowerInvariant()
            $owned = $false
            foreach ($dir in $installDirs) { if ($exe -and $exe.StartsWith($dir, [StringComparison]::Ordinal)) { $owned = $true } }
            if ($owned -and $k.Name -eq 'Unity.exe' -and (Get-UnityProjectArg $k.CommandLine) -ne $rootNorm) { $owned = $false }
            if (-not $owned) {
                if ($k.Name -ne 'conhost.exe') { [void]$outsiders.Add("$($k.Name) (pid $kidId)") }
                continue
            }
            $counted[$kidId] = $true
            $childBytes += [double]$k.PrivatePageCount
            $childCount++
            $queue.Enqueue($k)
        }
    }
    # Another project's Unity anywhere a tree kill reaches; its own workers are not listed when its Editor is.
    $foreignWorkers = New-Object System.Collections.ArrayList
    foreach ($id in $killTree.Keys) {
        $p = $byPid[$id]
        if ($p -and $p.Name -eq 'Unity.exe' -and (Get-UnityProjectArg $p.CommandLine) -ne $rootNorm) {
            $project = Get-UnityProjectArg $p.CommandLine
            if (-not $project) { $project = '<no project>' }
            if ([string]$p.CommandLine -match '(?i)-batchmode') { [void]$foreignWorkers.Add("pid $id, $project") }
            else { [void]$foreignUnity.Add("pid $id, $project") }
        }
    }
    if ($foreignUnity.Count -eq 0) { $foreignUnity = $foreignWorkers }
    $interactive = New-Object System.Collections.ArrayList
    foreach ($id in $killTree.Keys) {
        $p = $byPid[$id]
        if ($p -and ($INTERACTIVE_APPS -contains ([string]$p.Name).ToLowerInvariant() -or [string]$p.CommandLine -match $CLAUDE_PACKAGE_PATTERN)) {
            [void]$interactive.Add("$($p.Name) (pid $id)")
        }
    }
    return [pscustomobject]@{
        Mains        = $mains
        ById         = $byPid
        KillTree     = $killTree
        RealTree     = $realTree
        EditorBytes  = $editorBytes
        ChildBytes   = $childBytes
        ChildCount   = $childCount
        TotalBytes   = $editorBytes + $childBytes
        Outsiders    = @($outsiders)
        ForeignUnity = @($foreignUnity)
        Interactive  = @($interactive)
    }
}

# '' when a tree kill of the Editor cannot reach this script; 'real' when this script (or a process above it:
# the loop controller, its shell) really runs under the Editor; 'stale' when the only link is a recycled
# parent PID (a dead parent whose PID an Editor process now holds) - taskkill /T may still follow it, so
# that counts as inside too: when in doubt, do not restart.
function Get-InsideEditorTree($Measure) {
    if ($Measure.RealTree.ContainsKey([int]$PID)) { return 'real' }
    if ($Measure.KillTree.ContainsKey([int]$PID)) { return 'stale' }
    return ''
}

function Get-ProcessTable {
    return @(Get-CimInstance Win32_Process -OperationTimeoutSec $CIM_TIMEOUT_SECONDS -ErrorAction Stop |
        Select-Object ProcessId, ParentProcessId, Name, ExecutablePath, CommandLine, PrivatePageCount, CreationDate)
}

function Get-MainEditorIds {
    $procs = @(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" -OperationTimeoutSec $CIM_TIMEOUT_SECONDS -ErrorAction SilentlyContinue)
    return @($procs | Where-Object { Test-ProjectMainEditor $_ } | ForEach-Object { [int]$_.ProcessId })
}

# The Unity.exe restart-unity.ps1 -OpenOnly starts when no Editor is left: the m_EditorVersion of
# ProjectVersion.txt in the Unity Hub folders. Same lookup as its Resolve-EditorFromVersion - keep the two in
# step. Returns the path and the folders searched (Path = '' when none has it).
function Resolve-ReopenEditor([string]$ver) {
    $bases = @()
    if ($env:APPDATA) {
        $sipFile = Join-Path $env:APPDATA "UnityHub\secondaryInstallPath.json"
        if (Test-Path $sipFile) {
            $sip = ([string](Get-Content $sipFile -Raw)).Trim().Trim('"')
            if ($sip) { $bases += $sip }
        }
    }
    $bases += "$env:ProgramFiles\Unity\Hub\Editor", "$env:ProgramFiles\Unity"
    foreach ($b in $bases) {
        $cand = Join-Path $b "$ver\Editor\Unity.exe"
        if (Test-Path $cand) { return [pscustomobject]@{ Path = $cand; Searched = $bases } }
    }
    return [pscustomobject]@{ Path = ''; Searched = $bases }
}

# Full path, separators and case normalized (Windows paths are case-insensitive); '' when it cannot be read.
function Get-ComparablePath([string]$Path) {
    if (-not $Path) { return '' }
    try { $full = [IO.Path]::GetFullPath($Path) } catch { return '' }
    return ($full -replace '/', '\').TrimEnd('\').ToLowerInvariant()
}

# Runs restart-unity.ps1 with the given switches (+ -Project); returns its exit code and output lines. Its last
# non-empty stdout line is always the status (RESTARTED pid=<n> / RUNNING ... / DRY_RUN ... / ERROR ...).
function Invoke-RestartUnity([string[]]$Switches) {
    $lines = @(& powershell -NoProfile -ExecutionPolicy Bypass -File $restartScript @Switches -Project $repoRoot 2>&1 |
        ForEach-Object { [string]$_ })
    $code = $LASTEXITCODE
    $status = [string](@($lines | Where-Object { $_.Trim() }) | Select-Object -Last 1)
    return [pscustomobject]@{ Code = $code; Lines = $lines; Status = $status.Trim() }
}

# --- "came up over the limit" memory: <pid> <start epoch> <bytes> of the Editor a restart produced -------------
function Get-StatePath {
    $dir = [string](& git -C $scriptDir rev-parse --path-format=absolute --git-common-dir 2>$null)
    if ($LASTEXITCODE -ne 0 -or -not $dir.Trim()) { return '' }
    return Join-Path ($dir.Trim() -replace '/', '\') $STATE_FILE_NAME
}
function Get-StartEpoch($Proc) {
    if (-not $Proc.CreationDate) { return 0 }
    return [int64]([DateTimeOffset]$Proc.CreationDate).ToUnixTimeSeconds()
}
function Read-OverAtBoot([string]$Path) {
    if (-not $Path -or -not (Test-Path -LiteralPath $Path)) { return $null }
    $parts = ([string](Get-Content -LiteralPath $Path -Raw -ErrorAction SilentlyContinue)).Trim() -split '\s+'
    if ($parts.Count -lt 3) { return $null }
    $id = 0; $start = [int64]0; $bytes = [double]0
    if (-not [int]::TryParse($parts[0], [ref]$id) -or -not [int64]::TryParse($parts[1], [ref]$start) -or
        -not [double]::TryParse($parts[2], [Globalization.NumberStyles]::Float, $INVARIANT, [ref]$bytes)) { return $null }
    return [pscustomobject]@{ Pid = $id; Start = $start; Bytes = $bytes }
}
function Test-SameEditor($State, $Main) {
    return ($State -and $Main -and $State.Pid -eq [int]$Main.ProcessId -and [Math]::Abs($State.Start - (Get-StartEpoch $Main)) -le 2)
}

# up | up-fixed | not-awaited | gone | timeout
function Wait-EditorUp {
    if ($BootWaitSec -le 0) { return 'not-awaited' }
    $manifest = Join-Path $repoRoot 'Packages\manifest.json'
    $hasBridge = $false
    if (Test-Path -LiteralPath $manifest) {
        $hasBridge = [bool]((Get-Content -LiteralPath $manifest -Raw -ErrorAction SilentlyContinue) -match ('"' + [regex]::Escape($MCP_PLUGIN) + '"'))
    }
    # The bridge's instance registry (MCPInstanceRegistry.cs): one entry per Editor, written once its
    # HTTP server is listening. Reading it is not a bridge call.
    $registry = Join-Path $env:LOCALAPPDATA 'UnityMCP\instances.json'
    $start = Get-Date
    $deadline = $start.AddSeconds($BootWaitSec)
    $fixedUntil = $start.AddSeconds([Math]::Min($NO_PLUGIN_WAIT_SECONDS, $BootWaitSec))
    $ready = 0
    $gone = 0
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Seconds $POLL_SECONDS
        $ids = @(Get-MainEditorIds)
        if ($ids.Count -eq 0) {
            $ready = 0
            $gone++
            if ($gone -ge $GONE_POLLS) { return 'gone' }
            continue
        }
        $gone = 0
        if (-not $hasBridge) {
            if ((Get-Date) -ge $fixedUntil) { return 'up-fixed' }
            continue
        }
        $text = [string](Get-Content -LiteralPath $registry -Raw -ErrorAction SilentlyContinue)
        $registered = $false
        foreach ($id in $ids) {
            if ($text -match ('"processId"\s*:\s*' + $id + '(?!\d)')) { $registered = $true }
        }
        if ($registered) {
            $ready++
            if ($ready -ge $READY_POLLS) { return 'up' }
        } else {
            $ready = 0
        }
    }
    return 'timeout'
}

# --- limit -------------------------------------------------------------------------------------------------
$limit = Resolve-RamLimit
if ($limit.Warning) { Say "WARNING: $($limit.Warning)" }
$limitText = "$($limit.Gb.ToString('0.##', $INVARIANT)) GB ($($limit.Source))"
$limitBytes = $limit.Gb * $BYTES_PER_GB

if ($Config) {
    if ($limit.Gb -le 0) {
        Say "off ($ENV_NAME=0) - the Editor is never restarted for its memory"
    } else {
        Say "limit $limitText - before each task, restart this project's Unity Editor (/restart-unity) when its own processes hold at least that much private memory"
    }
    exit 0
}
if ($limit.Gb -le 0) {
    Say "off ($ENV_NAME=0) - not measured"
    exit 0
}

# --- measure -----------------------------------------------------------------------------------------------
try {
    $table = Get-ProcessTable
} catch {
    Say "could not read the process list ($($_.Exception.Message)) - nothing restarted"
    exit 1
}
if ($table.Count -eq 0) {
    Say "the process list came back empty - nothing restarted"
    exit 1
}
$measure = Measure-EditorTree $table
if ($measure.Mains.Count -eq 0) {
    Say "no Unity Editor has this project open - nothing to measure"
    exit 0
}
$usage = "Unity Editor (pid $(@($measure.Mains | ForEach-Object { $_.ProcessId }) -join ', ')) holds $(Format-Gb $measure.TotalBytes) GB private memory " +
    "(Editor $(Format-Gb $measure.EditorBytes) GB + $($measure.ChildCount) of its own child process(es) $(Format-Gb $measure.ChildBytes) GB); limit $limitText"
if ($measure.TotalBytes -lt $limitBytes) {
    Say "$usage - OK, no restart"
    exit 0
}
Say "$usage - at or above the limit"

$inside = Get-InsideEditorTree $measure
if ($inside -eq 'real') {
    Say "SKIPPED - this runner is itself inside that Editor's process tree, so restarting it would kill the backlog loop too (start the loop outside Unity)"
    exit 5
}
if ($inside -eq 'stale') {
    Say "SKIPPED - a recycled parent PID links this runner into that Editor's process tree, so a tree kill could take the backlog loop down too; skipped this time"
    exit 5
}
if ($measure.ForeignUnity.Count -gt 0) {
    Say "SKIPPED - another project's Unity runs inside that Editor's process tree ($($measure.ForeignUnity -join '; ')) and the restart would kill it too"
    exit 5
}
if ($measure.Interactive.Count -gt 0) {
    Say "SKIPPED - $(@($measure.Interactive | Select-Object -Unique) -join ', ') runs inside that Editor's process tree (opened from Unity) and the restart would kill it too - close it, or open it outside Unity"
    exit 5
}
$youngestStart = @($measure.Mains | Where-Object { $_.CreationDate } | ForEach-Object { $_.CreationDate } | Sort-Object -Descending | Select-Object -First 1)
if ($MinEditorAgeSec -gt 0 -and $youngestStart.Count -gt 0) {
    $ageSec = [int]((Get-Date) - $youngestStart[0]).TotalSeconds
    if ($ageSec -lt $MinEditorAgeSec) {
        Say "SKIPPED - the Editor started $([int][Math]::Floor($ageSec / 60)) min ago and may still be importing; it is restarted only once it has run $([int]($MinEditorAgeSec / 60)) min"
        exit 5
    }
}
$statePath = Get-StatePath
$overAtBoot = Read-OverAtBoot $statePath
if ($measure.Mains.Count -eq 1 -and (Test-SameEditor $overAtBoot $measure.Mains[0]) -and $overAtBoot.Bytes -ge $limitBytes -and
    $measure.TotalBytes -lt ($overAtBoot.Bytes * $REGROW_FACTOR)) {
    Say "SKIPPED - this Editor already held $(Format-Gb $overAtBoot.Bytes) GB right after its restart, so restarting again cannot bring it under the limit (raise $ENV_NAME); it is restarted again once it holds $(Format-Gb ($overAtBoot.Bytes * $REGROW_FACTOR)) GB"
    exit 5
}

# --- restart -----------------------------------------------------------------------------------------------
if (-not (Test-Path -LiteralPath $restartScript)) {
    Say "restart-unity.ps1 not found (.claude\skills\restart-unity\scripts\) - nothing restarted"
    exit 1
}
# restart-unity.ps1 decides on its own which processes are this project's: it must see every Editor measured
# here, or it would kill a different set and could open a second Editor next to one it does not see.
$statusRun = Invoke-RestartUnity @('-Status')
$statusPids = @()
$pidsMatch = [regex]::Match($statusRun.Status, '^RUNNING .*pids=\[([^\]]*)\]')
if ($pidsMatch.Success) { $statusPids = @($pidsMatch.Groups[1].Value -split '\s+' | Where-Object { $_ }) }
foreach ($main in $measure.Mains) {
    if ($statusPids -notcontains [string]$main.ProcessId) {
        $statusText = if ($statusRun.Status) { $statusRun.Status } else { 'no status' }
        Say "SKIPPED - restart-unity.ps1 does not list Editor pid $($main.ProcessId) as this project's ($statusText), so it would not restart that Editor"
        exit 5
    }
}
# ...and it must list nothing else: every pid it lists must be a Unity.exe of exactly this project, matched as
# the measurement does (unity-ram-guard.sh needs this against a prefix match; kept here so the twins agree).
$unityById = @{}
foreach ($p in @(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" -OperationTimeoutSec $CIM_TIMEOUT_SECONDS -ErrorAction SilentlyContinue)) {
    if ($p.Name -eq 'Unity.exe') { $unityById[[string]$p.ProcessId] = $p }
}
$extraPids = @($statusPids | Where-Object { -not $unityById.ContainsKey($_) -or (Get-UnityProjectArg $unityById[$_].CommandLine) -ne $rootNorm })
if ($extraPids.Count -gt 0) {
    $extraText = @($extraPids | ForEach-Object {
            if ($unityById.ContainsKey($_)) {
                $project = Get-UnityProjectArg $unityById[$_].CommandLine
                if (-not $project) { $project = '<no project>' }
                "pid $_ ($project)"
            } else { "pid $_ (no longer running)" }
        }) -join ', '
    Say "SKIPPED - restart-unity.ps1 also lists $extraText as this project's, so its forced kill would take that process down too; not restarted"
    exit 5
}
# The reopen (-OpenOnly) does not start the Unity.exe that runs now: with no Editor left, restart-unity.ps1
# starts the m_EditorVersion of ProjectVersion.txt, looked up in the Unity Hub folders only. Resolve it the same
# way (Resolve-ReopenEditor) and restart only an Editor that runs exactly that Unity.exe, so the project is never
# left closed (an Editor installed elsewhere), nor reopened in another Unity version (an upgrade / downgrade).
$projectVersion = ''
$versionLine = Select-String -LiteralPath (Join-Path $repoRoot 'ProjectSettings\ProjectVersion.txt') -Pattern '^m_EditorVersion:\s*(\S+)' -ErrorAction SilentlyContinue |
    Select-Object -First 1
if ($versionLine) { $projectVersion = $versionLine.Matches[0].Groups[1].Value }
if (-not $projectVersion) {
    Say "SKIPPED - no m_EditorVersion in ProjectSettings/ProjectVersion.txt, so restart-unity.ps1 -OpenOnly could not reopen the Editor"
    exit 5
}
$reopen = Resolve-ReopenEditor $projectVersion
if (-not $reopen.Path) {
    Say "SKIPPED - restart-unity.ps1 -OpenOnly would find no Unity $projectVersion (ProjectVersion.txt) to reopen the project with: it looks only in $(@($reopen.Searched) -join ', '); not restarted, so the project is never left closed"
    exit 5
}
$reopenExe = $reopen.Path
foreach ($main in $measure.Mains) {
    $mainExe = [string]$main.ExecutablePath
    $mainCmp = Get-ComparablePath $mainExe
    if (-not $mainCmp -or $mainCmp -ne (Get-ComparablePath $reopenExe)) {
        $exeText = if ($mainExe) { $mainExe } else { 'an unreadable path' }
        Say "SKIPPED - the Editor runs $exeText, but the reopen (restart-unity.ps1 -OpenOnly) starts $reopenExe (Unity $projectVersion of ProjectVersion.txt, from the Unity Hub folders); not restarted, so the project is never left closed or reopened in another Unity version"
        exit 5
    }
}
if ($measure.Outsiders.Count -gt 0) {
    Say "the restart also closes what runs under the Editor: $(@($measure.Outsiders | Select-Object -Unique) -join ', ')"
}
if ($DryRun) {
    Say "dry run - would kill it with restart-unity.ps1 -NoLaunch:"
    foreach ($line in (Invoke-RestartUnity @('-DryRun', '-NoLaunch')).Lines) {
        if ($line.Trim()) { [Console]::Out.WriteLine("  $line") }
    }
    Say "dry run - then reopen it with restart-unity.ps1 -OpenOnly (Unity $projectVersion, -ignoreCompilerErrors): $reopenExe"
    exit 0
}

# Two steps: -NoLaunch kills (no reopen), -OpenOnly reopens with -ignoreCompilerErrors, so a project that does
# not compile cannot hold the new Editor at the Safe Mode dialog.
Say "restarting it with /restart-unity: forced kill (unsaved Editor changes are lost), then reopen with -ignoreCompilerErrors"
$killRun = Invoke-RestartUnity @('-NoLaunch')
$killStatus = if ($killRun.Status) { $killRun.Status } else { 'no status' }
foreach ($line in $killRun.Lines) {
    if ($line.Trim()) { [Console]::Out.WriteLine("  $line") }
}
if ($killRun.Code -ne 0 -or $killRun.Status -ne 'KILLED') {
    $stillAlive = @($measure.Mains | Where-Object { Get-Process -Id ([int]$_.ProcessId) -ErrorAction SilentlyContinue } |
        ForEach-Object { [string]$_.ProcessId })
    if ($stillAlive.Count -gt 0) {
        Say "RESTART FAILED - restart-unity.ps1 -NoLaunch exited $($killRun.Code) ($killStatus) and the Editor still runs (pid $($stillAlive -join ' ')); nothing reopened"
        exit 2
    }
    Say "WARNING: restart-unity.ps1 -NoLaunch exited $($killRun.Code) ($killStatus), but the Editor is gone - reopening it"
}
$restartRun = Invoke-RestartUnity @('-OpenOnly')
$restartCode = $restartRun.Code
$restartStatus = if ($restartRun.Status) { $restartRun.Status } else { 'no status' }
foreach ($line in $restartRun.Lines) {
    if ($line.Trim()) { [Console]::Out.WriteLine("  $line") }
}
if ($restartCode -ne 0) {
    # Killed, but the reopen reported an error (e.g. no new process within its 10s): it may still come up.
    Say "WARNING: restart-unity.ps1 -OpenOnly exited $restartCode ($restartStatus) after the kill - waiting to see whether a new Editor comes up"
}

$waitStart = Get-Date
$state = Wait-EditorUp
$took = [int]((Get-Date) - $waitStart).TotalSeconds

# A fresh Editor that is ALREADY over the limit would be restarted before every task for nothing: remember it.
if ($state -eq 'up' -or $state -eq 'up-fixed') {
    try {
        $fresh = Measure-EditorTree (Get-ProcessTable)
        if ($statePath -and $fresh.Mains.Count -eq 1 -and $fresh.TotalBytes -ge $limitBytes) {
            Set-Content -LiteralPath $statePath -Encoding ascii -Value ("{0} {1} {2}" -f $fresh.Mains[0].ProcessId, (Get-StartEpoch $fresh.Mains[0]), $fresh.TotalBytes.ToString('0', $INVARIANT))
            Say "WARNING - the fresh Editor already holds $(Format-Gb $fresh.TotalBytes) GB, at or above the limit: $ENV_NAME is too low for this project, so it is not restarted again until it holds 50% more"
        } elseif ($statePath -and (Test-Path -LiteralPath $statePath)) {
            Remove-Item -LiteralPath $statePath -Force -ErrorAction SilentlyContinue
        }
    } catch { }
}

switch ($state) {
    'up' {
        Say "OK - the new Editor is up (Unity MCP bridge registered) after ${took}s"
        exit 3
    }
    'up-fixed' {
        Say "OK - gave the new Editor ${took}s to boot (no $MCP_PLUGIN in Packages/manifest.json to confirm it)"
        exit 3
    }
    'not-awaited' {
        if ($restartCode -ne 0) {
            Say "RESTART FAILED - the Editor was killed and restart-unity.ps1 -OpenOnly reported an error ($restartStatus); boot not awaited (-BootWaitSec 0)"
            exit 2
        }
        Say "restarted - boot not awaited (-BootWaitSec 0)"
        exit 3
    }
    'gone' {
        if ($restartCode -ne 0) {
            Say "RESTART FAILED - the Editor was killed but no new Editor came up for this project after ${took}s (restart-unity.ps1 -OpenOnly: $restartStatus)"
            exit 2
        }
        Say "WARNING - the new Editor exited while booting (no Unity process for this project after ${took}s)"
        exit 4
    }
    default {
        Say "WARNING - the new Editor did not register its Unity MCP bridge within ${BootWaitSec}s (still booting, or held by a dialog) - the task starts anyway"
        exit 4
    }
}
