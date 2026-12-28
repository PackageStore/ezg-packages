#!/usr/bin/env python3
"""campaign -- build a whole GDD on autopilot: plan one phase, run it, plan the next.

The skill /campaign (.claude/skills/campaign/SKILL.md) is the entry point; this script is the
deterministic core behind it. One controller process repeats four steps until the game the GDD
describes is built, and asks nobody anything on the way:

    PLAN     headless `claude -p "/planning-system <GDD> ..."` (default opus, effort xhigh,
             owner-delegated): finish any missing design stage, keep the coverage map and the
             phase split (<= 20 work items per phase), ground EXACTLY ONE phase into
             backlog/planning/
    PROMOTE  planning-audit.py + backlog-ops.py promote --check, then promote; commit
             TechSpec/ + GDD/Final/ so the loop's `git add -A` never sweeps them into a task
    EXECUTE  the backlog loop (run-backlog-loop-claude.ps1 on Windows, run-backlog-loop.sh
             --inline elsewhere; default opus, effort xhigh) until the queue is empty
    DONE     every coverage row has a task and the queue is empty

WHY THE STATE IS READ FROM DISK
-------------------------------
A campaign runs for days. Power cuts, closed windows, usage limits and reboots are normal, so
the controller never trusts a memory of "where it was": every turn it re-reads the backlog
(backlog-ops.py pick / lock status), the coverage map and backlog/planning/ and derives the next
step from them. Each step is safe to repeat -- planning-system resumes from its own artifacts,
promote is all-or-nothing per call, the loop resumes a half-done task from its claim. Calling
/campaign again after any stop therefore continues exactly where the work is.

The small amount of real state (relaunch counters, history, the owner's answers in ask mode)
lives in <git-common-dir>/campaign/ -- per developer, never committed, shared by worktrees.

USAGE
-----
    campaign.py start            launch the controller in its own window (what /campaign runs)
    campaign.py run              the controller itself, in the foreground
    campaign.py status [--json]  what the campaign is doing and what comes next
    campaign.py next [--json]    the step the controller would take now (read-only)
    campaign.py stop [--now]     stop after the current task / planning run (--now: at once)
    campaign.py config [show | set key=value ... | unset key ... | path]
    campaign.py answers (--text T | --file F)   ask mode: the owner's answers to open questions
    campaign.py doctor           check the machine and the project before a long run

Config: .claude/project/campaign.json (optional, project-owned; every key has a default, see DEFAULTS).
Logs:   logs/campaign/ (controller transcript, planning stream logs, loop logs).

EXIT CODES (run)
----------------
    0 done        3 stuck (on_stuck=stop)   5 waiting for the owner's answers   7 maxPhases reached
    1 error       4 authentication failure  6 stopped on request                2 bad config / env

Python 3.9+ (stock macOS), standard library only.
"""

from __future__ import annotations

import argparse
import collections
import copy
import datetime as dt
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

VERSION = "1.1.0"
SCRIPT_PATH = Path(__file__).resolve()
SCRIPT_DIR = SCRIPT_PATH.parent
IS_WINDOWS = os.name == "nt"
IS_MAC = sys.platform == "darwin"

EFFORTS = ("low", "medium", "high", "xhigh", "max")
DECISIONS = ("owner-delegated", "ask")
MODES = ("current", "worktree")
ON_STUCK = ("stop", "continue")
PLANNING_SKILLS = ("planning-system", "planning-task")

DEFAULTS = {
    # The design input: a folder (README.md = read order) or one file.
    "gdd": "GDD",
    # FeatureName of the planning-system artifacts (TechSpec/<feature>-*.md). Empty = detected.
    "feature": "",
    "planning": {
        "skill": "planning-system",       # /planning-task dispatches there for a whole GDD anyway
        "model": "opus",                  # alias = the newest Opus
        "effort": "xhigh",
        "decisions": "owner-delegated",   # "ask": stop and collect the owner's answers instead
        "maxAttempts": 3,                 # planning runs in a row without progress before stuck
        "inactivityMinutes": 90,          # watchdog: no output this long -> kill + retry
        "hardTimeoutMinutes": 720,        # watchdog: one planning run longer than this -> kill + retry
    },
    "execute": {
        "model": "opus",
        "effort": "xhigh",
        "mode": "current",                # current | worktree (see backlog-system.md)
        "loopRelaunches": 2,              # extra loop runs without a finished task before stuck
        "extraArgs": [],                  # passed through to the loop runner as-is
    },
    "onStuck": "stop",                    # stop | continue (plan the next phase anyway)
    "commitDesign": True,                 # commit TechSpec/ + GDD/Final/ after each promote
    "push": True,                         # push that commit when an origin remote exists
    "notify": True,                       # Discord notices through notify.ps1 / notify.sh
    "quietMinutes": 10,                   # wait while another session edits TechSpec/ or planning/
    "maxUsageWaitMinutes": 720,           # longest single wait for a usage-limit reset
    "usageProbeMinutes": 30,              # during that wait, one tiny request this often: the limit may open early (0 = off)
    "maxPhases": 0,                       # 0 = unlimited; N = stop after planning N phases per run
}

SCHEMA = {
    "gdd": ("str", None),
    "feature": ("str", None),
    "planning.skill": ("enum", PLANNING_SKILLS),
    "planning.model": ("model", None),
    "planning.effort": ("enum", EFFORTS),
    "planning.decisions": ("enum", DECISIONS),
    "planning.maxAttempts": ("int", (1, 50)),
    "planning.inactivityMinutes": ("int", (5, 1440)),
    "planning.hardTimeoutMinutes": ("int", (10, 10080)),
    "execute.model": ("model", None),
    "execute.effort": ("enum", EFFORTS),
    "execute.mode": ("enum", MODES),
    "execute.loopRelaunches": ("int", (0, 20)),
    "execute.extraArgs": ("list", None),
    "onStuck": ("enum", ON_STUCK),
    "commitDesign": ("bool", None),
    "push": ("bool", None),
    "notify": ("bool", None),
    "quietMinutes": ("int", (0, 1440)),
    "maxUsageWaitMinutes": ("int", (5, 10080)),
    "usageProbeMinutes": ("int", (0, 1440)),
    "maxPhases": ("int", (0, 100000)),
}

EXIT_DONE, EXIT_ERROR, EXIT_CONFIG, EXIT_STUCK, EXIT_AUTH, EXIT_ANSWERS, EXIT_STOPPED, EXIT_BUDGET = 0, 1, 2, 3, 4, 5, 6, 7

PLANNING_RE = re.compile(r"^(?P<ts>\d{8}T\d{6,9})(?:-(?P<idx>\d+))?-(?P<tier>XS|S|M|L)-(?P<slug>.+)\.md$")
QUEUE_RE = re.compile(r"^(?P<nnn>\d{3,})-(?:(?:XS|S|M|L)-)?(?P<slug>.+)\.md$")
RESULT_LINE_RE = re.compile(r"CAMPAIGN_(?:PLAN|MOCKUP)_RESULT:\s*(?P<body>.+)")
PARKED_MARK = "\n## Parked"
# EZG commit format `<prefix> Tag: <subject>` (skill push-in-session): the design artifacts are new feature docs.
DESIGN_COMMIT_PREFIX = "+ Feat:"

# Failure classes of a headless claude run -- the same words the backlog loop matches
# (claude_failure_kind in run-backlog-loop.sh / Get-ClaudeFailureClass in the .ps1 core).
# "You've hit your 5-hour limit · resets 3:20pm" / "... your weekly limit" carry terminal_reason=api_error too: without
# their own words here the wall is retried 6 times as a transient error and the attempt is lost instead of slept out.
# The wording changes with the CLI, the result line's api_error "usage_limit_reached" does not.
USAGE_RE = re.compile(r"out of extra usage|usage limit|usage_limit_reached|session limit|"
                      r"hit your (?:[\w-]+ ){0,3}limit|credit balance|Insufficient credit", re.I)
QUOTA_RE = re.compile(r"organization has disabled|oauth_not_allowed_for_organization|oauth_org_not_allowed", re.I)
AUTH_REFRESH_RE = re.compile(r"OAuth session expired|OAuth token has expired", re.I)
AUTH_RE = re.compile(r"Invalid authentication credentials|Failed to authenticate", re.I)
TRANSIENT_RE = re.compile(r'"terminal_reason"\s*:\s*"api_error"|Overloaded|overloaded_error', re.I)

# What the loop printed when it stopped ("Loop stopped: ..." in bash, "Stop reason: ..." in PS).
LOOP_STOP_RE = re.compile(r"(?:Loop stopped|Stop reason):\s*(?P<reason>.+?)\s*$")


# --------------------------------------------------------------------------- small helpers
def now() -> float:
    return time.time()


def stamp() -> str:
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S")


def iso(ts: float | None = None) -> str:
    return dt.datetime.fromtimestamp(ts if ts is not None else now()).strftime("%Y-%m-%d %H:%M:%S")


def sleep_scale() -> float:
    try:
        return max(0.0, float(os.environ.get("CAMPAIGN_SLEEP_SCALE", "1")))
    except ValueError:
        return 1.0


def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path: Path, data) -> None:
    """Atomic write. On Windows a replace fails while another process has the target open (a
    `campaign.py status` reading it at that instant), so it retries instead of failing the controller."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for attempt in range(50):
        try:
            os.replace(str(tmp), str(path))
            return
        except PermissionError:
            if attempt == 49:
                raise
            time.sleep(0.1)


def first_json(text: str):
    """The JSON object a script printed (it may print a line or two around it)."""
    text = (text or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except ValueError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except ValueError:
            return None
    return None


def short(text: str, limit: int = 160) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def parse_result_line(text: str) -> dict:
    """`CAMPAIGN_PLAN_RESULT: status=grounded batch=2026... tasks=20 reason=free text` -> dict."""
    found = None
    for m in RESULT_LINE_RE.finditer(text or ""):
        found = m.group("body")
    if not found:
        return {}
    out, key = {}, None
    for token in found.strip().split():
        if "=" in token and re.match(r"^[a-z_]+=", token):
            key, _, value = token.partition("=")
            out[key] = value
        elif key:
            out[key] += " " + token
    return out


# --------------------------------------------------------------------------- processes
def boot_time() -> float | None:
    try:
        if IS_WINDOWS:
            import ctypes
            ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_ulonglong
            return now() - ctypes.windll.kernel32.GetTickCount64() / 1000.0
        if Path("/proc/uptime").exists():
            return now() - float(Path("/proc/uptime").read_text().split()[0])
        out = subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True, text=True, timeout=10).stdout
        m = re.search(r"sec\s*=\s*(\d+)", out)
        return float(m.group(1)) if m else None
    except Exception:
        return None


def pid_alive(pid) -> bool:
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if IS_WINDOWS:
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.windll.kernel32
        kernel32.OpenProcess.restype = wintypes.HANDLE
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def process_start_time(pid) -> float | None:
    """Epoch seconds the process started (None when unknown) -- guards a lease against pid reuse."""
    try:
        pid = int(pid)
        if IS_WINDOWS:
            import ctypes
            from ctypes import wintypes
            kernel32 = ctypes.windll.kernel32
            kernel32.OpenProcess.restype = wintypes.HANDLE
            handle = kernel32.OpenProcess(0x1000, False, pid)
            if not handle:
                return None
            try:
                ct, et, kt, ut = (wintypes.FILETIME() for _ in range(4))
                if not kernel32.GetProcessTimes(handle, ctypes.byref(ct), ctypes.byref(et), ctypes.byref(kt), ctypes.byref(ut)):
                    return None
                ticks = (ct.dwHighDateTime << 32) | ct.dwLowDateTime
                return (ticks - 116444736000000000) / 1e7
            finally:
                kernel32.CloseHandle(handle)
        stat = Path(f"/proc/{pid}/stat")
        if stat.exists():
            fields = stat.read_text().rsplit(")", 1)[1].split()
            ticks = float(fields[19])
            bt = boot_time()
            return None if bt is None else bt + ticks / os.sysconf("SC_CLK_TCK")
        out = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=10).stdout.strip()
        if out:
            return time.mktime(time.strptime(" ".join(out.split()), "%a %b %d %H:%M:%S %Y"))
    except Exception:
        return None
    return None


def _win_processes() -> list:
    """[(pid, parent pid)] of every process (Toolhelp32 snapshot)."""
    import ctypes
    from ctypes import wintypes

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)  # TH32CS_SNAPPROCESS
    if not snap or snap == wintypes.HANDLE(-1).value:
        return []
    out = []
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            out.append((int(entry.th32ProcessID), int(entry.th32ParentProcessID)))
            ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snap)
    return out


def descendants(pid: int) -> list:
    """Every live descendant of pid, deepest first. Windows keeps a dead parent's pid in its orphans and
    reuses pids, so a parent link only counts when the child started AFTER its parent -- otherwise
    `taskkill /T` on a reused pid also kills unrelated processes whose original parent had that pid."""
    if not IS_WINDOWS:
        return []
    children = collections.defaultdict(list)
    for p, pp in _win_processes():
        if p != pp:
            children[pp].append(p)
    started = {}

    def start(x):
        if x not in started:
            started[x] = process_start_time(x)
        return started[x]

    found, stack, seen = [], [pid], {pid}
    while stack:
        cur = stack.pop()
        cur_start = start(cur)
        for child in children.get(cur, []):
            if child in seen:
                continue
            child_start = start(child)
            if cur_start is not None and child_start is not None and child_start + 1 < cur_start:
                continue  # an orphan of an earlier process that had this pid
            seen.add(child)
            found.append(child)
            stack.append(child)
    return list(reversed(found))


def _win_terminate(pid: int) -> None:
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.restype = wintypes.HANDLE
    handle = kernel32.OpenProcess(0x0001, False, int(pid))  # PROCESS_TERMINATE
    if not handle:
        return
    try:
        kernel32.TerminateProcess(handle, 1)
    finally:
        kernel32.CloseHandle(handle)


def kill_tree(pid) -> None:
    """Kill a process and everything it started (claude, task windows, Unity guards...)."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return
    if IS_WINDOWS:
        try:
            victims = descendants(pid) + [pid]
            for victim in victims:
                _win_terminate(victim)
        except Exception:
            # no ctypes view of the process table: plain kill of the process itself (never /T --
            # a /T walk follows stale parent pids into unrelated processes)
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=60)
        return
    try:
        pgid = os.getpgid(pid)
    except OSError:
        pgid = None
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            if pgid and pgid != os.getpgid(0):
                os.killpg(pgid, sig)
            else:
                os.kill(pid, sig)
        except OSError:
            return
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and pid_alive(pid):
            time.sleep(0.2)
        if not pid_alive(pid):
            return


def child_popen_kwargs() -> dict:
    """Children get their own process group on POSIX so kill_tree() reaches their children too."""
    if IS_WINDOWS:
        return {}
    return {"preexec_fn": os.setpgrp}


def python_cmd() -> list:
    return [sys.executable]


def resolve_cmd(env_key: str, default: list) -> list:
    """A command prefix, overridable for tests: JSON list or a shell-style string."""
    raw = os.environ.get(env_key, "").strip()
    if not raw:
        return default
    if raw.startswith("["):
        return list(json.loads(raw))
    return shlex.split(raw, posix=not IS_WINDOWS)


# --------------------------------------------------------------------------- config
def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def get_path(data: dict, key: str):
    cur = data
    for part in key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            raise KeyError(key)
        cur = cur[part]
    return cur


def canonical_key(key: str) -> str:
    """Accept `planning.Effort`, `execute.loop_relaunches` ...: case- and underscore-insensitive."""
    norm = key.strip().replace("_", "").replace("-", "").lower()
    for k in SCHEMA:
        if k.replace("_", "").lower() == norm:
            return k
    raise KeyError(f"unknown config key {key!r} (known: {', '.join(sorted(SCHEMA))})")


def coerce(key: str, raw):
    kind, rule = SCHEMA[key]
    if kind == "bool":
        if isinstance(raw, bool):
            return raw
        s = str(raw).strip().lower()
        if s in ("1", "true", "yes", "on"):
            return True
        if s in ("0", "false", "no", "off"):
            return False
        raise ValueError(f"{key}: expected true/false, got {raw!r}")
    if kind == "int":
        try:
            val = int(str(raw).strip())
        except ValueError:
            raise ValueError(f"{key}: expected a whole number, got {raw!r}")
        lo, hi = rule
        if not lo <= val <= hi:
            raise ValueError(f"{key}: {val} is outside {lo}..{hi}")
        return val
    if kind == "enum":
        s = str(raw).strip().lower()
        if s not in rule:
            raise ValueError(f"{key}: {raw!r} is not one of {', '.join(rule)}")
        return s
    if kind == "model":
        s = str(raw).strip()
        if not s or not re.fullmatch(r"[A-Za-z0-9._:\[\]-]+", s):
            raise ValueError(f"{key}: {raw!r} is not a model alias or id (e.g. opus, sonnet, claude-opus-5-5)")
        return s
    if kind == "list":
        if isinstance(raw, list):
            return [str(x) for x in raw]
        s = str(raw).strip()
        if s.startswith("["):
            return [str(x) for x in json.loads(s)]
        return shlex.split(s)
    s = str(raw).strip()
    return s


def validate_config(cfg: dict) -> list:
    errors = []
    for key in SCHEMA:
        try:
            coerce(key, get_path(cfg, key))
        except KeyError:
            errors.append(f"{key}: missing")
        except ValueError as e:
            errors.append(str(e))
    return errors


def unknown_keys(over: dict, prefix: str = "") -> list:
    out = []
    for k, v in (over or {}).items():
        if k.startswith("$"):
            continue
        full = f"{prefix}{k}"
        if isinstance(v, dict) and any(s.startswith(full + ".") for s in SCHEMA):
            out += unknown_keys(v, full + ".")
        elif full not in SCHEMA:
            out.append(full)
    return out


# --------------------------------------------------------------------------- repo
class Repo:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.claude_dir = self.root / ".claude"
        self.scripts = self.claude_dir / "scripts"
        common = self.git_out("rev-parse", "--git-common-dir")
        self.common_dir = ((self.root / common).resolve() if common else (self.root / ".git"))
        self.backlog = self.common_dir / "backlog"
        self.state_dir = self.common_dir / "campaign"
        self.logs = self.root / "logs" / "campaign"
        # .claude/project/ is project-owned (rule base-ownership): /update-ai never touches it.
        self.config_path = self.claude_dir / "project" / "campaign.json"
        self.techspec = self.root / "TechSpec"

    @staticmethod
    def find(start: Path | None = None) -> "Repo":
        base = (start or SCRIPT_DIR).resolve()
        try:
            out = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=str(base if base.is_dir() else base.parent),
                                 capture_output=True, text=True, timeout=30).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            out = ""
        if out:
            return Repo(Path(out))
        for p in (base, *base.parents):
            if (p / ".claude").is_dir():
                return Repo(p)
        return Repo(base)

    def git(self, *args, timeout: int = 180) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=str(self.root), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)

    def git_out(self, *args) -> str | None:
        try:
            r = self.git(*args, timeout=60)
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None

    def rel(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.root).as_posix()
        except ValueError:
            return str(path)

    # -- config ------------------------------------------------------------
    def load_config(self) -> tuple:
        """(effective config, overrides as stored, problems)."""
        over = read_json(self.config_path, {}) if self.config_path.exists() else {}
        problems = []
        if self.config_path.exists() and not isinstance(over, dict):
            problems.append(f"{self.rel(self.config_path)} is not a JSON object -- using the defaults")
            over = {}
        for k in unknown_keys(over):
            problems.append(f"{self.rel(self.config_path)}: unknown key {k!r} (ignored)")
        cfg = deep_merge(DEFAULTS, {k: v for k, v in over.items() if not k.startswith("$")})
        problems += validate_config(cfg)
        return cfg, over, problems

    # -- scripts -----------------------------------------------------------
    def run_script(self, name: str, *args, timeout: int = 600) -> tuple:
        """(exit code, parsed JSON or None, combined text) of a sibling Python script."""
        path = self.scripts / name
        try:
            r = subprocess.run([*python_cmd(), str(path), *args], cwd=str(self.root), capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            return 124, None, f"{name} timed out after {timeout}s"
        except OSError as e:
            return 127, None, f"{name}: {e}"
        text = (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
        return r.returncode, first_json(r.stdout), text.strip()

    def backlog_ops(self, *args, timeout: int = 600) -> tuple:
        return self.run_script("backlog-ops.py", *args, timeout=timeout)


# --------------------------------------------------------------------------- coverage
def parse_coverage(path: Path | None) -> dict | None:
    """Same reading as planning-audit.py check_coverage: a row is pending while its Task cell is
    empty, '-', 'pending...' or 'phase...'; N/A rows are out of scope."""
    if not path or not path.exists():
        return None
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    rows, header = [], None
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if header is None:
            if any("work item" in c.lower() for c in cells):
                header = [c.lower() for c in cells]
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        rows.append(cells)
    if header is None:
        return {"ok": False, "path": path, "rows": 0, "pending": 0, "na": 0, "grounded": [], "batches": [],
                "pending_phases": [], "error": "no table with a `Work item` column"}

    def col(*keys):
        return next((i for i, h in enumerate(header) if any(k in h for k in keys)), None)

    c_wi, c_task, c_phase = col("work item"), col("task"), col("phase")
    if c_wi is None or c_task is None:
        return {"ok": False, "path": path, "rows": len(rows), "pending": 0, "na": 0, "grounded": [],
                "batches": [], "pending_phases": [], "error": "needs `Work item` and `Task` columns"}
    pending, na, grounded, phases = 0, 0, [], []
    pending_items = set()
    for cells in rows:
        cells = cells + [""] * (len(header) - len(cells))
        wi = cells[c_wi].strip("` ")
        task = cells[c_task].strip("` ")
        if wi.lower().startswith("n/a"):
            na += 1
            continue
        if not task or task == "-" or task.lower().startswith(("pending", "phase")):
            pending += 1
            pending_items.add(wi)
            phase = cells[c_phase].strip("` ") if c_phase is not None else ""
            if phase and phase not in phases:
                phases.append(phase)
            continue
        name = task if task.endswith(".md") else task + ".md"
        if name not in grounded:
            grounded.append(name)
    batches = sorted({m.group("ts") for m in (PLANNING_RE.match(n) for n in grounded) if m})
    return {"ok": True, "path": path, "rows": len(rows), "pending": pending, "pending_items": len(pending_items),
            "na": na, "grounded": grounded, "batches": batches, "pending_phases": phases, "error": None}


# --------------------------------------------------------------------------- notifications
# Optional notify fields -> (notify.sh flag, notify.ps1 parameter). The same report the backlog loop
# sends per iteration: tokens, per-model cost, per-tool time, running total, position, duration.
NOTIFY_FIELDS = {
    "url": ("--url", "-Url"),
    "tokens": ("--tokens", "-Tokens"),
    "per_model": ("--per-model", "-PerModel"),
    "breakdown": ("--breakdown", "-Breakdown"),
    "cumulative": ("--cumulative", "-Cumulative"),
    "progress": ("--progress", "-Progress"),
    "duration": ("--duration", "-Duration"),
    "title": ("--title", "-TitleOverride"),
    "description": ("--description", "-DescriptionOverride"),
}


def notify_command(repo: Repo, event: str, task: str = "", details: str = "", **fields) -> list | None:
    """The notify twin's command line (None when the script is missing). Empty fields are left out."""
    unknown = [k for k in fields if k not in NOTIFY_FIELDS]
    if unknown:
        raise KeyError(f"notify: unknown field(s) {', '.join(unknown)}")
    details = str(details or "")
    details = details if len(details) <= 900 else details[:899] + "…"  # keeps the line breaks (short() folds them)
    win = IS_WINDOWS
    script = repo.scripts / ("notify.ps1" if win else "notify.sh")
    if not script.exists():
        return None
    if win:
        cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
               "-Event", event, "-Task", task or "Campaign", "-Details", details or "-"]
    else:
        cmd = ["bash", str(script), "--event", event, "--task", task or "Campaign", "--details", details or "-"]
    for key, value in fields.items():
        if value not in (None, ""):
            cmd += [NOTIFY_FIELDS[key][1 if win else 0], str(value)]
    return cmd


def notify(repo: Repo, cfg: dict, event: str, task: str = "", details: str = "", **fields) -> None:
    """Best effort Discord notice through the backlog's notify twins (Discord not configured in .env ->
    nothing sent). `fields`:
    see NOTIFY_FIELDS (url, tokens, per_model, breakdown, cumulative, progress, duration, title, description)."""
    if not cfg.get("notify", True) or os.environ.get("CAMPAIGN_NO_NOTIFY") == "1":
        return
    try:
        cmd = notify_command(repo, event, task, details, **fields)
        if cmd:
            subprocess.run(cmd, cwd=str(repo.root), capture_output=True, timeout=90)
    except (OSError, subprocess.SubprocessError):
        pass


DISCORD_ENV_KEYS = ("DISCORD_BOT_TOKEN", "DISCORD_DEVELOPERS", "DISCORD_CHANNELS")
DISCORD_TOKEN_PLACEHOLDER = "YOUR_DISCORD_BOT_TOKEN_HERE"


def discord_config(repo: Repo) -> dict:
    """The DISCORD_* keys exactly as discord-send.sh / notify.ps1 read them: a key in <repo>/.env wins
    over the process environment (an empty value turns it off); `export `, quotes, inline ` # comment`,
    CRLF and a UTF-8 BOM are handled. Only these three keys are ever read."""
    cfg = {k: os.environ.get(k, "") for k in DISCORD_ENV_KEYS}
    env_file = repo.root / ".env"
    try:
        text = env_file.read_text(encoding="utf-8-sig", errors="replace") if env_file.exists() else ""
    except OSError:
        text = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        if key not in DISCORD_ENV_KEYS:
            continue
        val = val.strip()
        if val[:1] in ('"', "'"):
            q = val[0]
            val = val[1:].split(q, 1)[0]
        else:
            val = re.split(r"\s#", val, 1)[0].strip()
        cfg[key] = val
    return cfg


def discord_status(repo: Repo) -> tuple:
    """(configured?, human-readable reason) -- the same test discord-send.sh runs before it sends."""
    cfg = discord_config(repo)
    token = cfg["DISCORD_BOT_TOKEN"].strip()
    if not token or token == DISCORD_TOKEN_PLACEHOLDER:
        return False, "no DISCORD_BOT_TOKEN in .env -- notices are skipped (.claude/docs/discord-notification.md)"

    def ids(value: str) -> list:
        return [t for t in re.split(r"[,;\s]+", value or "") if t and t.isdigit()]

    dms, channels = ids(cfg["DISCORD_DEVELOPERS"]), ids(cfg["DISCORD_CHANNELS"])
    if not dms and not channels:
        return False, ("DISCORD_BOT_TOKEN set but neither DISCORD_DEVELOPERS nor DISCORD_CHANNELS holds a valid ID "
                       "-- notices are skipped")
    return True, f"Discord configured ({len(dms)} DM(s), {len(channels)} channel(s))"


# --------------------------------------------------------------------------- state + lease
class State:
    """<git-common-dir>/campaign/state.json -- counters and history, never the source of truth."""

    def __init__(self, repo: Repo):
        self.repo = repo
        self.path = repo.state_dir / "state.json"
        self.data = read_json(self.path, {}) or {}
        self.data.setdefault("history", [])

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, **kw) -> None:
        self.data.update(kw)
        self.save()

    def save(self) -> None:
        write_json(self.path, self.data)

    def event(self, kind: str, message: str, **data) -> None:
        entry = {"at": iso(), "kind": kind, "message": message}
        if data:
            entry["data"] = data
        self.data["history"] = (self.data.get("history") or [])[-199:] + [entry]
        self.save()


class Lease:
    """One controller per clone: <git-common-dir>/campaign/lease.json, valid while its pid lives
    (same process start time, same boot) -- a crash or a power cut frees it by itself."""

    def __init__(self, repo: Repo):
        self.path = repo.state_dir / "lease.json"
        self.lock_path = repo.state_dir / "lease.lock"

    def read(self) -> dict | None:
        return read_json(self.path, None)

    @staticmethod
    def alive(lease: dict | None) -> bool:
        if not lease or not pid_alive(lease.get("pid")):
            return False
        started = lease.get("process_started")
        actual = process_start_time(lease.get("pid"))
        if started and actual and abs(float(started) - actual) > 5:
            return False  # the pid was reused by another process
        bt, lbt = boot_time(), lease.get("boot_time")
        if bt and lbt and abs(bt - float(lbt)) > 300:
            return False  # written before a reboot
        return True

    def acquire(self, extra: dict | None = None) -> tuple:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(3):
            try:
                fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            except FileExistsError:
                current = self.read()
                if self.alive(current):
                    return False, current
                # stale: remove both and try again
                for p in (self.lock_path, self.path):
                    try:
                        p.unlink()
                    except OSError:
                        pass
                continue
            with os.fdopen(fd, "w") as fh:
                fh.write(str(os.getpid()))
            lease = {"pid": os.getpid(), "process_started": process_start_time(os.getpid()),
                     "boot_time": boot_time(), "host": socket.gethostname(), "started_at": iso(),
                     "token": uuid.uuid4().hex, **(extra or {})}
            write_json(self.path, lease)
            return True, lease
        return False, self.read()

    def update(self, **kw) -> None:
        lease = self.read()
        if lease and lease.get("pid") == os.getpid():
            lease.update(kw)
            write_json(self.path, lease)

    def release(self) -> None:
        lease = self.read()
        if lease and lease.get("pid") != os.getpid():
            return
        for p in (self.path, self.lock_path):
            try:
                p.unlink()
            except OSError:
                pass


# --------------------------------------------------------------------------- snapshot
def queue_files(repo: Repo) -> dict:
    out = {}
    for state in ("planning", "todo", "in-progress", "done"):
        d = repo.backlog / state
        out[state] = sorted(f.name for f in d.glob("*.md")) if d.is_dir() else []
    return out


def nnn_of(name: str) -> str | None:
    m = QUEUE_RE.match(name)
    return m.group("nnn") if m else None


def parked_tasks(repo: Repo, names) -> list:
    out = []
    for n in names:
        try:
            if PARKED_MARK in (repo.backlog / "todo" / n).read_text(encoding="utf-8", errors="replace"):
                out.append(n)
        except OSError:
            pass
    return out


def detect_feature(repo: Repo, cfg: dict, state: State | None) -> tuple:
    """(feature, how). Config wins, then the remembered one, then the coverage map / TechSpec names."""
    if cfg.get("feature"):
        return cfg["feature"], "config"
    ts = repo.techspec
    remembered = state.get("feature") if state else None
    if remembered and ts.is_dir() and any(ts.glob(f"{remembered}-*.md")):
        return remembered, "remembered"
    if not ts.is_dir():
        return "", "none"
    covs = sorted(ts.glob("*-Coverage.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    if covs:
        name = covs[0].name[: -len("-Coverage.md")]
        return name, ("coverage" if len(covs) == 1 else f"newest of {len(covs)} coverage maps")
    prefixes = collections.Counter()
    for pattern in ("*-Implementation.md", "*-Architecture.md", "*-TechSpec.md"):
        for p in ts.glob(pattern):
            prefixes[p.name.split("-", 1)[0]] += 1
    if prefixes:
        return prefixes.most_common(1)[0][0], "techspec"
    return "", "none"


def feature_planning_files(repo: Repo, feature: str, coverage: dict | None) -> list:
    """Planning files of THIS system: named by the coverage map, or pointing at its TechSpec."""
    if not feature:
        return []
    d = repo.backlog / "planning"
    if not d.is_dir():
        return []
    named = set((coverage or {}).get("grounded") or [])
    needle = f"TechSpec/{feature}-"
    out = []
    for f in sorted(d.glob("*.md")):
        if not PLANNING_RE.match(f.name):
            continue
        if f.name in named:
            out.append(f)
            continue
        try:
            head = f.read_text(encoding="utf-8", errors="replace")[:8000]
        except OSError:
            continue
        if needle in head:
            out.append(f)
    return out


def files_fingerprint(paths) -> str:
    h = hashlib.sha256()
    for p in sorted(paths, key=lambda x: str(x)):
        try:
            st = p.stat()
            h.update(f"{p.name}|{st.st_size}|{st.st_mtime_ns}\n".encode())
        except OSError:
            h.update(f"{p.name}|gone\n".encode())
    return h.hexdigest()[:16]


def tree_fingerprint(roots) -> str:
    h = hashlib.sha256()
    for root in roots:
        if not root.exists():
            continue
        if root.is_file():
            st = root.stat()
            h.update(f"{root}|{st.st_size}|{st.st_mtime_ns}\n".encode())
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in (".git", "__pycache__"))
            for fn in sorted(filenames):
                p = Path(dirpath) / fn
                try:
                    st = p.stat()
                except OSError:
                    continue
                h.update(f"{p}|{st.st_size}|{st.st_mtime_ns}\n".encode())
    return h.hexdigest()[:16]


def newest_change(roots, since: float) -> tuple:
    """(path, mtime) of the newest file changed after `since` under roots, else (None, 0)."""
    best, best_t = None, 0.0
    for root in roots:
        if not root.exists():
            continue
        walker = [(str(root.parent), [], [root.name])] if root.is_file() else os.walk(root)
        for dirpath, dirnames, filenames in walker:
            if dirnames:
                dirnames[:] = [d for d in dirnames if d not in (".git", "__pycache__")]
            for fn in filenames:
                p = Path(dirpath) / fn
                try:
                    t = p.stat().st_mtime
                except OSError:
                    continue
                if t > since and t > best_t:
                    best, best_t = p, t
    return best, best_t


def gdd_path(repo: Repo, cfg: dict) -> Path:
    p = Path(cfg.get("gdd") or "GDD")
    return p if p.is_absolute() else repo.root / p


def design_roots(repo: Repo, cfg: dict) -> list:
    """What planning writes: TechSpec/, backlog/planning/, <gdd>/Final/ (stage 03)."""
    roots = [repo.techspec, repo.backlog / "planning", repo.root / "GDD" / "Final"]
    g = gdd_path(repo, cfg)
    if g.is_dir() and (g / "Final") not in roots:
        roots.append(g / "Final")
    return roots


def design_marks(repo: Repo, cfg: dict, state: State | None) -> dict:
    """What a planning run can move: TechSpec docs, planning files, pending coverage rows."""
    feature, _ = detect_feature(repo, cfg, state)
    cov = parse_coverage(repo.techspec / f"{feature}-Coverage.md") if feature else None
    specs = set(p.name for p in repo.techspec.glob("*.md")) if repo.techspec.is_dir() else set()
    return {"fp": tree_fingerprint(design_roots(repo, cfg)), "techspec": specs,
            "planning": set(queue_files(repo)["planning"]),
            "pending": cov["pending"] if cov and cov.get("ok") else None, "coverage": bool(cov and cov.get("ok"))}


def planning_progress(before: dict, after: dict, result: dict, repairing: bool) -> bool:
    """Did a planning run move the campaign? New planning files, new TechSpec docs, fewer pending
    rows or a first coverage map count on their own; mere file edits count only when the run says it
    worked on the design (or it was repairing a batch) -- a run that only re-touches files is no progress."""
    strong = bool(after["planning"] - before["planning"] or after["techspec"] - before["techspec"]
                  or (after["coverage"] and not before["coverage"])
                  or (before["pending"] is not None and after["pending"] is not None
                      and after["pending"] < before["pending"]))
    weak = after["fp"] != before["fp"]
    claimed = result.get("status") in ("grounded", "design-only")
    return strong or (weak and (claimed or repairing))


def snapshot(repo: Repo, cfg: dict, state: State) -> dict:
    feature, how = detect_feature(repo, cfg, state)
    cov_path = repo.techspec / f"{feature}-Coverage.md" if feature else None
    coverage = parse_coverage(cov_path)
    files = feature_planning_files(repo, feature, coverage)
    q = queue_files(repo)
    pick_rc, pick, pick_text = (3, None, "")
    lock_rc, lock, lock_text = (0, None, "")
    lint_rc, lint, lint_text = (0, None, "")
    if (repo.backlog / "BACKLOG.md").exists():
        pick_rc, pick, pick_text = repo.backlog_ops("pick", "--probe", timeout=180)
        lock_rc, lock, lock_text = repo.backlog_ops("lock", "status", timeout=180)
        lint_rc, lint, lint_text = repo.backlog_ops("lint", timeout=180)
    own_until = float(state.get("own_until") or 0)
    quiet_s = int(cfg.get("quietMinutes", 10)) * 60
    changed, changed_t = (None, 0.0)
    if quiet_s > 0:
        changed, changed_t = newest_change(design_roots(repo, cfg), max(own_until, now() - quiet_s))
    return {
        "feature": feature, "feature_how": how, "coverage_path": cov_path, "coverage": coverage,
        "planning_files": files, "planning_fp": files_fingerprint(files), "queue": q,
        "pick_rc": pick_rc, "pick": pick, "pick_text": pick_text,
        "lock_rc": lock_rc, "lock": lock, "lock_text": lock_text,
        "lint_ok": lint_rc == 0, "lint_errors": ((lint or {}).get("errors") or [short(lint_text, 300)]) if lint_rc else [],
        "foreign_change": changed, "foreign_change_t": changed_t,
        "gdd": gdd_path(repo, cfg),
    }


def live_claims(lock: dict | None) -> list:
    return [c for c in ((lock or {}).get("claims") or []) if c.get("status") == "live"]


def lock_busy(snap: dict) -> str:
    """Why someone else holds the backlog right now ('' when it is free)."""
    lock = snap.get("lock") or {}
    if snap.get("lock_rc") != 4 and lock.get("state") != "busy":
        return ""
    lease = lock.get("lease") or {}
    if lease and lease.get("liveness") != "dead":
        holder = lease.get("holder") or {}
        return f"a backlog loop holds the lease (pid {holder.get('pid', '?')})"
    claims = live_claims(lock)
    if claims:
        return "a live session works task " + ", ".join(str(c.get("nnn")) for c in claims)
    if lock.get("legacy_loop_processes"):
        return "a loop started by an older script copy is running"
    return "the backlog is busy"


# --------------------------------------------------------------------------- decision
class Action:
    def __init__(self, kind: str, reason: str, **data):
        self.kind, self.reason, self.data = kind, reason, data

    def __repr__(self):
        return f"Action({self.kind}: {self.reason})"


def decide(snap: dict, state: State, cfg: dict) -> Action:
    """The next step, from what is on disk. Order matters: never plan while work is queued."""
    if state.get("status") == "waiting-answers":
        return Action("WAIT_ANSWERS", "the planning run asked the owner questions (ask mode)")
    if snap["pick_rc"] == 3 or not (state.repo.backlog / "BACKLOG.md").exists():
        return Action("INIT", "the backlog of this clone is not initialised yet")
    busy = lock_busy(snap)
    if busy:
        return Action("WAIT_BUSY", busy)
    if not snap.get("lint_ok", True):
        return Action("WAIT_LINT", "backlog-ops.py lint reports an inconsistent backlog index: "
                                   + short("; ".join(snap.get("lint_errors") or []), 400))
    if snap.get("foreign_change"):
        age = int(now() - snap["foreign_change_t"])
        return Action("WAIT_QUIET", f"{state.repo.rel(snap['foreign_change'])} changed {age}s ago -- another session "
                                    f"seems to be planning; waiting until {cfg['quietMinutes']} min pass without changes")
    q = snap["queue"]
    queued = [n for n in q["todo"] + q["in-progress"]]
    stuck = set(state.get("stuck_tasks") or []) if cfg.get("onStuck") == "continue" else set()
    live = [n for n in queued if n not in stuck]
    pick = snap.get("pick") or {}
    if snap["pick_rc"] == 0 and (live or pick.get("state") == "ship-pending"):
        return Action("EXECUTE", f"{len(live)} task(s) queued (TODO {len(q['todo'])} · IN PROGRESS {len(q['in-progress'])})")
    if snap["pick_rc"] not in (0, 2):
        return Action("WAIT_BUSY", f"backlog-ops.py pick answered exit {snap['pick_rc']}: {short(snap['pick_text'], 200)}")
    files = snap["planning_files"]
    if files:
        repair = state.get("needs_repair") or {}
        if repair.get("fp") == snap["planning_fp"]:
            return Action("PLAN", f"the batch in backlog/planning fails its gate -- repair it ({repair.get('why', '')})",
                          repair=repair)
        batches = sorted({PLANNING_RE.match(f.name).group("ts") for f in files})
        mock = state.get("mockup_block") or {}
        if mock.get("key") == ",".join(batches) and mock.get("exhausted"):
            return Action("STUCK", "mockups of the batch stay pending after auto-approve and the owner-delegated "
                                   "/ui-mockup passes: " + short(mock.get("why", ""), 300),
                          files=[f.name for f in files], final=True)
        return Action("PROMOTE", f"{len(files)} planning task(s) of {snap['feature']} wait in backlog/planning "
                                 f"(batch {', '.join(batches)})", files=files, batches=batches)
    cov = snap["coverage"]
    budget = int(cfg.get("maxPhases") or 0)
    if cov is None or not cov.get("ok") or cov["pending"] > 0:
        if budget and int(state.get("phases_this_run") or 0) >= budget:
            return Action("BUDGET", f"maxPhases={budget} phase(s) planned in this run")
        if cov is None:
            why = "no coverage map yet -- design the whole GDD and ground phase 1"
        elif not cov.get("ok"):
            why = f"coverage map unreadable ({cov.get('error')}) -- let planning repair it"
        else:
            why = f"{cov['pending']} coverage row(s) still pending -- ground the next phase"
        return Action("PLAN", why)
    if stuck and any(n in stuck for n in queued):
        return Action("STUCK", "every phase is planned but parked task(s) remain: " + ", ".join(sorted(stuck)),
                      final=True)
    return Action("DONE", f"all {len(cov['grounded'])} grounded task(s) planned, coverage complete, queue empty")


# --------------------------------------------------------------------------- prompts
def gdd_reference(repo: Repo, cfg: dict) -> tuple:
    """(argument for the skill, sentence describing the input)."""
    g = gdd_path(repo, cfg)
    rel = repo.rel(g)
    if g.is_dir():
        readme = next((p for p in (g / "README.md", g / "readme.md", g / "Readme.md") if p.exists()), None)
        desc = f"the folder `{rel}/` -- the whole folder is the design input"
        if readme:
            desc += f"; read `{repo.rel(readme)}` first (read order)"
        return f"{rel}/", desc
    if g.exists():
        return rel, f"the file `{rel}`"
    return rel, f"`{rel}` (missing on disk -- resume from the TechSpec artifacts)"


def build_plan_prompt(repo: Repo, cfg: dict, snap: dict, run_id: str, repair: dict | None = None,
                      answers: str = "") -> str:
    p = cfg["planning"]
    skill = p["skill"]
    arg, desc = gdd_reference(repo, cfg)
    feature = snap.get("feature") or ""
    delegated = p["decisions"] == "owner-delegated"
    state_rel = repo.rel(repo.state_dir)
    py = "py -3" if IS_WINDOWS else "python3"
    lines = [f"/{skill} {arg}", ""]
    lines.append(f"campaign: {run_id} -- started by /campaign (.claude/scripts/campaign.py), a headless automation. "
                 "No human watches this session and nobody can answer a question.")
    if delegated:
        lines.append("decisions: owner-delegated -- the owner delegated EVERY decision, the four forbidden-to-invent "
                     "groups (economy/reward values, save-migration, backend/IAP/security, core UX flow) included. "
                     "Never ask and never wait for an answer: decide each open point yourself and record it as "
                     "`Assumption (owner-delegated): <value> - <rationale>` in the task (and TechSpec) it shapes.")
    else:
        lines.append("decisions: ask -- the owner answers decisions in the four forbidden-to-invent groups (economy/reward "
                     "values, save-migration, backend/IAP/security, core UX flow) personally. Nobody is live here: when such "
                     f"a decision is open, write every open question (at most 10, each with 2-4 options and your "
                     f"recommendation) to `{state_rel}/questions.md`, do not ground a batch, and end with the result line "
                     "status=questions. Decide everything outside those four groups yourself and record it as an assumption.")
    if answers.strip():
        lines += ["", "OWNER ANSWERS to the questions planning asked so far (binding decisions, every round kept):",
                  answers.strip()]
    lines += ["", f"GDD input: {desc}."]
    if feature:
        lines.append(f"FeatureName: {feature} -- `TechSpec/{feature}-*.md` already exist, so RESUME (never restart the "
                     "design from scratch).")
    else:
        lines.append("FeatureName: derive it from the GDD as the skill says (PascalCase); it names every TechSpec artifact.")
    cov = f"TechSpec/{feature or '<FeatureName>'}-Coverage.md"
    audit_flags = f"--coverage {cov}" + (" --owner-delegated" if delegated else "")
    lines += [
        "",
        "Scope of THIS run (campaign mode: one phase per run):",
        "1. Finish every missing design stage first, resuming from the first missing one (EPIC: every module gets its "
        f"TechSpec and Implementation mapping). Keep the coverage map `{cov}` complete -- one row per GDD section.",
        "2. Phase split: more than 20 work items in total -> phases of at most 20 work items in dependency order. "
        "The owner already decided: yes, split; do not ask.",
        "3. Ground EXACTLY ONE batch: the first phase whose coverage rows are still `pending`. Every later phase stays "
        "`pending` in the coverage map. Do NOT ground a second phase in this run -- the campaign promotes this batch, "
        "runs it to the end, then starts a fresh planning run for the next phase.",
        "4. Earlier phases may already be promoted or even done: their coverage rows name planning files whose queue "
        "twins (`NNN-<TIER>-<slug>.md`) now live in backlog/todo, in-progress or done. Leave those rows as they are, and "
        "name such an upstream task in `**Depends on:**` by its planning filename (promote and planning-audit resolve the "
        "twin by slug). Plan against the code as it is NOW: earlier phases have changed it.",
        "5. A batch of this system that is already in backlog/planning/ (unfinished, or failing its gate) -> finish and "
        "repair THAT batch instead of starting a new one.",
        f"6. Gates before you stop: `{py} .claude/scripts/planning-audit.py <batchTS> {audit_flags}` and "
        f"`{py} .claude/scripts/backlog-ops.py lint` both clean. When no phase is pending any more after this batch, "
        "also run the cross-batch `--final` audit over the batches still in backlog/planning/.",
        "7. Do NOT promote, do NOT touch BACKLOG.md, do NOT commit -- only `git add TechSpec/ GDD/` as the skill says. "
        "The campaign promotes, commits and runs the batch.",
        "8. Work in foreground steps only: never end the turn to wait for background work -- this headless session ends "
        "the moment you stop.",
        "9. Every player-facing /new-ui task -- one with an approved mockup included -- keeps the `[POLISH]` criterion of "
        "`.claude/backlog-templates/_TEMPLATE_WF.md` and its designer pass (Phase D; no `polish=off` because a mockup "
        "exists): the mockup fixes the layout, the build still polishes it.",
    ]
    if repair:
        lines += ["", "THE LAST GATE FAILED on the batch now in backlog/planning/ -- repair it (redraft from research where "
                      "the skill says so, never pad), then re-run the gates:", short(repair.get("findings", ""), 6000)]
    lines += ["", "End your final message with exactly one line:",
              "CAMPAIGN_PLAN_RESULT: status=<grounded|design-only|nothing-pending|questions|blocked> batch=<batchTS|none> "
              "tasks=<n> pending_rows=<n> reason=<short>"]
    return "\n".join(lines) + "\n"


def build_mockup_prompt(repo: Repo, cfg: dict, run_id: str, pending: list) -> str:
    delegated = cfg["planning"]["decisions"] == "owner-delegated"
    lines = ["/ui-mockup", "",
             f"campaign: {run_id} -- headless automation, no human is watching.",
             ("decisions: owner-delegated -- answer every open forbidden-to-invent question and `[?]` placeholder of the "
              "pending screens yourself, from the TechSpec and the tasks' `Assumption (owner-delegated)` lines; record each "
              "answer in the task as such an assumption, re-draft where needed, then run the auto-approve step. Never wait "
              "for the review dashboard or a human." if delegated else
              "decisions: ask -- draft and auto-approve what validates; leave screens with open owner questions pending."),
             "", "Screens still pending (planning tasks):"]
    lines += [f"- {w}" for w in pending[:40]]
    lines += ["", "Do NOT promote, do NOT commit.", "End your final message with exactly one line:",
              "CAMPAIGN_MOCKUP_RESULT: approved=<n> pending=<n> reason=<short>"]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- claude runner
class ClaudeRun:
    def __init__(self, log: Path):
        self.log = log
        self.exit_code = None
        self.result = None
        self.result_line = ""
        self.texts = collections.deque(maxlen=6)
        self.reset_at = 0
        self.timeout = ""
        self.stopped = False
        self.lines = 0
        self.started = now()

    @property
    def failed(self) -> bool:
        if self.timeout or self.stopped:
            return True
        if self.exit_code not in (0, None):
            return True
        if not self.result:
            return True
        return bool(self.result.get("is_error")) or self.result.get("subtype") not in (None, "success")

    @property
    def result_text(self) -> str:
        return str((self.result or {}).get("result") or "")


def failure_kind(run: ClaudeRun) -> str:
    """usage | quota | auth_refresh | auth | transient | watchdog | unknown."""
    if run.timeout:
        return "watchdog"
    line = run.result_line or ""
    if not line:
        return "unknown"
    if USAGE_RE.search(line):
        return "usage"
    if QUOTA_RE.search(line):
        return "quota"
    if AUTH_REFRESH_RE.search(line):
        return "auth_refresh"
    if AUTH_RE.search(line):
        return "auth"
    if TRANSIENT_RE.search(line):
        return "transient"
    return "unknown"


def limit_reset_delay(reset_at: float, result_text: str, clock: dt.datetime | None = None) -> int:
    """Seconds until a usage limit resets (+2 min slack), or -1 when unknown. Same rules as the loop."""
    t = now()
    if reset_at and reset_at > t:
        return int(reset_at - t) + 120
    m = re.search(r"(?i)resets\s+(?:at\s+)?(?:(?P<mon>[a-z]{3,9})\.?\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?,?\s+(?:at\s+)?)?"
                  r"(?P<h>\d{1,2})(?::(?P<min>\d{2}))?\s*(?P<ap>am|pm)", result_text or "")
    if not m:
        return -1
    current = clock or dt.datetime.now()
    hour = int(m.group("h")) % 12 + (12 if m.group("ap").lower() == "pm" else 0)
    target = current.replace(hour=hour, minute=int(m.group("min") or 0), second=0, microsecond=0)
    if m.group("mon"):
        try:
            month = dt.datetime.strptime(m.group("mon")[:3].title(), "%b").month
            target = target.replace(month=month, day=int(m.group("day")))
            if target < current - dt.timedelta(days=1):
                target = target.replace(year=target.year + 1)
        except ValueError:
            pass
    elif target <= current:
        target += dt.timedelta(days=1)
    return int((target - current).total_seconds()) + 120


def classify_loop_stop(reason: str) -> str:
    """empty | usage | quota | auth | busy | parked | editor | other -- from the loop's final stop line."""
    r = reason or ""
    if re.search(r"Backlog empty", r):
        return "empty"
    if re.search(r"usage/credit exhausted|usage limit|session limit", r, re.I):
        return "usage"
    if QUOTA_RE.search(r) or re.search(r"org quota", r, re.I):
        return "quota"
    if re.search(r"login itself is gone|authentication failure|Invalid authentication|Failed to authenticate|/login", r, re.I):
        return "auth"
    if re.search(r"LOOP_BUSY|TASK_BUSY|holds the lease|loop-active|task-claimed|older copy of the scripts", r):
        return "busy"
    if re.search(r"Only parked tasks remain", r):
        return "parked"
    if re.search(r"EDITOR_REQUIRED", r):
        return "editor"
    return "other"


def content_blocks(obj) -> list:
    """The content blocks of a stream-json event ([] when it has none). `message` is an object on assistant / user
    events and plain TEXT on others (system / permission_denied): a reader that assumed an object crashed the gate
    on a finished session."""
    msg = obj.get("message") if isinstance(obj, dict) else None
    content = msg.get("content") if isinstance(msg, dict) else None
    return [c for c in content if isinstance(c, dict)] if isinstance(content, list) else []


def render_stream_line(obj: dict) -> str | None:
    """One readable console line for a stream-json event (None = nothing worth showing)."""
    t = obj.get("type")
    if t == "system" and obj.get("subtype") == "init":
        return f"  session {str(obj.get('session_id', ''))[:8]} · model {obj.get('model', '?')}"
    if t == "assistant" and not obj.get("parent_tool_use_id"):
        parts = []
        for c in content_blocks(obj):
            if c.get("type") == "text" and c.get("text", "").strip():
                parts.append("  ▸ " + short(c["text"].strip().splitlines()[0], 170))
            elif c.get("type") == "tool_use":
                inp = c.get("input") or {}
                what = inp.get("description") or inp.get("command") or inp.get("file_path") or inp.get("pattern") \
                    or inp.get("prompt") or inp.get("skill") or ""
                parts.append(f"  → {c.get('name')} {short(what, 140)}")
        return "\n".join(parts) if parts else None
    if t == "result":
        cost = obj.get("total_cost_usd")
        dur = obj.get("duration_ms")
        bits = [f"result: {obj.get('subtype')}"]
        if dur:
            bits.append(f"{int(dur) // 60000} min")
        if cost:
            bits.append(f"~${float(cost):.2f}")
        return "  " + " · ".join(bits)
    return None


# --------------------------------------------------------------------------- controller
class Controller:
    def __init__(self, repo: Repo, cfg: dict, args=None):
        self.repo = repo
        self.cfg = cfg
        self.args = args
        self.state = State(repo)
        self.lease = Lease(repo)
        self.run_id = f"{stamp()}-{uuid.uuid4().hex[:6]}"
        self.child = None  # the Popen currently running (claude or the loop)
        self.log_file = None
        self._last_wait = ("", 0.0)
        self._stop_signal = False

    # -- output ------------------------------------------------------------
    def open_log(self) -> None:
        self.repo.logs.mkdir(parents=True, exist_ok=True)
        self.log_path = self.repo.logs / f"campaign-{stamp()}.log"
        self.log_file = open(self.log_path, "a", encoding="utf-8")

    def say(self, message: str) -> None:
        line = f"[{dt.datetime.now().strftime('%H:%M:%S')}] {message}"
        try:
            print(line, flush=True)
        except (UnicodeEncodeError, OSError):
            print(line.encode("ascii", "replace").decode(), flush=True)
        if self.log_file:
            try:
                self.log_file.write(line + "\n")
                self.log_file.flush()
            except OSError:
                pass

    def raw(self, text: str) -> None:
        try:
            sys.stdout.write(text)
            sys.stdout.flush()
        except (UnicodeEncodeError, OSError):
            pass

    def event(self, kind: str, message: str, notify_event: str | None = None, **data) -> None:
        self.state.event(kind, message, **data)
        self.say(f"{kind}  {message}")
        if notify_event:
            notify(self.repo, self.cfg, notify_event, task=self.title(), details=message)
        if os.environ.get("CAMPAIGN_TEST_CRASH_AFTER") == kind:
            os._exit(97)  # tests: a power cut right after this event was recorded

    def mark_own_writes(self) -> None:
        """Everything on disk up to now is the campaign's own doing -- not another planning session."""
        self.state.set(own_until=now() + 2, own_running=None)

    def own_run_starts(self, what: str) -> None:
        """A planning run / loop run of ours is about to write files. Should the controller die before
        mark_own_writes(), the next controller still knows those writes were the campaign's."""
        self.state.set(own_running={"what": what, "since": now()})

    def title(self) -> str:
        feature = self.state.get("feature") or ""
        return f"Campaign{(' ' + feature) if feature else ''}"

    # -- stop requests -----------------------------------------------------
    def stop_request(self) -> str:
        req = read_json(self.repo.state_dir / "stop.json", None)
        if self._stop_signal:
            return "now"
        return (req or {}).get("mode", "")

    def sleep(self, seconds: float, reason: str = "") -> bool:
        """Sleep in small steps; False when a stop was requested meanwhile."""
        end = time.monotonic() + max(0.0, seconds) * sleep_scale()
        while True:
            if self.stop_request():
                return False
            left = end - time.monotonic()
            if left <= 0:
                return True
            time.sleep(min(5.0, left))

    def wait_note(self, reason: str) -> None:
        last, at = self._last_wait
        if reason != last or now() - at > 900:
            self.say(f"WAIT  {reason}")
            self._last_wait = (reason, now())

    # -- main loop ---------------------------------------------------------
    def run(self) -> int:
        ok, lease = self.lease.acquire({"run_id": self.run_id, "log": None})
        if not ok:
            print(f"campaign: another controller runs already (pid {lease.get('pid')}, since {lease.get('started_at')}). "
                  f"`campaign.py status` shows it; `campaign.py stop` stops it.", file=sys.stderr)
            return EXIT_ERROR
        self.open_log()
        self.lease.update(log=self.repo.rel(self.log_path))
        try:
            (self.repo.state_dir / "stop.json").unlink()
        except OSError:
            pass
        self.install_signal_handlers()
        set_console_title(f"Campaign - {self.repo.root.name}")
        if test_override_warning():
            self.say(f"WARNING: {test_override_warning()}")
        if self.state.get("own_running"):
            # the previous controller died inside its own planning/loop run: what that run wrote is ours
            self.mark_own_writes()
        # A fresh controller run is a fresh budget: the owner relaunched after looking at the stop
        # (parked tasks get retried, an exhausted mockup pass runs again, planning gets new attempts).
        self.state.set(status="running", run_id=self.run_id, started_at=iso(), relaunches=0, plan_no_progress=0,
                       plan_runs_without_batch=0, phases_this_run=0, pid=os.getpid(), last_error=None,
                       stuck_reason=None, stuck_tasks=[], mockup_block=None)
        p, e = self.cfg["planning"], self.cfg["execute"]
        self.say(f"Campaign {VERSION} -- {self.repo.root.name} ({self.repo.root})")
        self.say(f"plan: {p['model']} / effort {p['effort']} / {p['decisions']} · execute: {e['model']} / effort "
                 f"{e['effort']} / {e['mode']} mode · on stuck: {self.cfg['onStuck']}")
        self.say(f"log: {self.repo.rel(self.log_path)} · stop: close this window, Ctrl+C, or `campaign.py stop`")
        self.event("STARTED", f"controller {self.run_id} started (pid {os.getpid()})", "CAMPAIGN_STARTED")
        code = EXIT_ERROR
        try:
            code = self.loop()
        except KeyboardInterrupt:
            self.event("STOPPED", "interrupted (Ctrl+C)")
            code = EXIT_STOPPED
        except AuthFailure:
            code = EXIT_AUTH
        except Exception as exc:  # keep the reason on disk, then fail loudly
            import traceback
            self.state.set(last_error=f"{type(exc).__name__}: {exc}")
            self.event("ERROR", f"{type(exc).__name__}: {exc}", "CAMPAIGN_STOPPED")
            self.say(traceback.format_exc())
            code = EXIT_ERROR
        finally:
            self.kill_child()
            status = {EXIT_DONE: "done", EXIT_STUCK: "stuck", EXIT_AUTH: "auth-failed", EXIT_ANSWERS: "waiting-answers",
                      EXIT_STOPPED: "stopped", EXIT_BUDGET: "budget-reached"}.get(code, "error")
            self.state.set(status=status, ended_at=iso(), pid=None)
            self.lease.release()
            if self.log_file:
                self.log_file.close()
        return code

    def loop(self) -> int:
        while True:
            mode = self.stop_request()
            if mode:
                self.event("STOPPED", f"stopped on request ({mode})", "CAMPAIGN_STOPPED")
                return EXIT_STOPPED
            snap = snapshot(self.repo, self.cfg, self.state)
            if snap["feature"] and snap["feature"] != self.state.get("feature"):
                self.state.set(feature=snap["feature"])
            action = decide(snap, self.state, self.cfg)
            self.lease.update(step=action.kind, reason=action.reason, at=iso())
            self.state.set(step=action.kind, step_reason=action.reason)
            if action.kind == "WAIT_LINT":
                waits = int(self.state.get("lint_waits") or 0) + 1
                self.state.set(lint_waits=waits)
                if waits >= 3:  # not a mutation in flight: a broken index -- never plan around it
                    code = self.stuck(action.reason + " -- fix it (`backlog-ops.py lint`), then /campaign", snap,
                                      final=True)
                    if code is not None:
                        return code
                    continue
            elif self.state.get("lint_waits"):
                self.state.set(lint_waits=0)
            if action.kind.startswith("WAIT_") and action.kind != "WAIT_ANSWERS":
                self.wait_note(action.reason)
                if not self.sleep(60):
                    continue
                continue
            self._last_wait = ("", 0.0)
            self.say(f"STEP  {action.kind} -- {action.reason}")
            if action.kind == "WAIT_ANSWERS":
                return self.waiting_answers()
            if action.kind == "INIT":
                rc, js, text = self.repo.backlog_ops("init")
                if rc != 0:
                    raise RuntimeError(f"backlog-ops.py init failed: {short(text, 400)}")
                continue
            if action.kind == "EXECUTE":
                code = self.execute(snap)
            elif action.kind == "PROMOTE":
                code = self.promote(snap, action)
            elif action.kind == "PLAN":
                code = self.plan(snap, action)
            elif action.kind == "STUCK":
                code = self.stuck(action.reason, snap, final=bool(action.data.get("final")))
            elif action.kind == "BUDGET":
                self.event("BUDGET", action.reason, "CAMPAIGN_STOPPED")
                return EXIT_BUDGET
            elif action.kind == "DONE":
                self.commit_design("final design artifacts")
                done = len(snap["queue"]["done"])
                self.event("DONE", f"{action.reason}; {done} task(s) in backlog/done", "CAMPAIGN_DONE")
                return EXIT_DONE
            else:
                raise RuntimeError(f"unknown action {action.kind}")
            if code is not None:
                return code

    # -- WAIT_ANSWERS ------------------------------------------------------
    def waiting_answers(self) -> int:
        q = self.repo.state_dir / "questions.md"
        self.event("WAITING", f"the planning run needs the owner's answers: {self.repo.rel(q) if q.exists() else q} "
                              "-- run /campaign to answer them", "CAMPAIGN_WAITING")
        self.state.set(status="waiting-answers")
        return EXIT_ANSWERS

    # -- STUCK ---------------------------------------------------------------
    def stuck(self, reason: str, snap: dict, final: bool = False) -> int | None:
        """Stop (onStuck=stop, or nothing is left to plan around it), or park the stuck tasks and plan on.
        `final`: every phase is planned already, or the batch itself cannot be promoted -- no way around."""
        q = snap["queue"]
        parked = parked_tasks(self.repo, q["todo"])
        details = reason + (f" · parked: {', '.join(parked)}" if parked else "")
        if self.cfg.get("onStuck") == "continue" and not final:
            names = q["todo"] + q["in-progress"]
            self.state.set(stuck_tasks=sorted(set((self.state.get("stuck_tasks") or []) + names)), relaunches=0)
            self.event("STUCK", details + " -- onStuck=continue: leaving them queued and planning on", "CAMPAIGN_STUCK")
            return None
        self.state.set(stuck_reason=details)
        self.event("STUCK", details + " -- fix it, then run /campaign again (a new run gets a fresh budget)",
                   "CAMPAIGN_STUCK")
        return EXIT_STUCK

    # -- PLAN ----------------------------------------------------------------
    def plan(self, snap: dict, action: Action) -> int | None:
        repair = action.data.get("repair")
        answers_path = self.repo.state_dir / "answers.md"
        answers = answers_path.read_text(encoding="utf-8") if answers_path.exists() else ""
        questions_path = self.repo.state_dir / "questions.md"
        prompt = build_plan_prompt(self.repo, self.cfg, snap, self.run_id, repair=repair, answers=answers)
        p = self.cfg["planning"]
        before = design_marks(self.repo, self.cfg, self.state)
        started = now()
        run = self.claude(prompt, p["model"], p["effort"], "plan", int(p["inactivityMinutes"]) * 60,
                          int(p["hardTimeoutMinutes"]) * 60)
        if run is None:
            return None
        self.mark_own_writes()
        if run.stopped:
            return None
        result = parse_result_line(run.result_text or "\n".join(run.texts))
        after = design_marks(self.repo, self.cfg, self.state)
        new_files = sorted(after["planning"] - before["planning"])
        progress = planning_progress(before, after, result, bool(repair))
        if p["decisions"] == "ask" and (result.get("status") == "questions" or
                                       (questions_path.exists() and questions_path.stat().st_mtime >= started)):
            self.state.set(status="waiting-answers")
            return self.waiting_answers()
        if new_files:
            self.state.set(plan_runs_without_batch=0)
        else:
            idle = int(self.state.get("plan_runs_without_batch") or 0) + 1
            self.state.set(plan_runs_without_batch=idle)
            cap = int(p["maxAttempts"]) * 4
            if idle > cap:
                self.state.set(stuck_reason=f"{idle} planning runs in a row grounded no batch")
                self.event("STUCK", f"{idle} planning runs in a row grounded no batch (cap {cap}) -- last: "
                                    f"{result.get('reason') or short(run.result_text, 200)} (log {self.repo.rel(run.log)})",
                           "CAMPAIGN_STUCK")
                return EXIT_STUCK
        if progress:
            self.state.set(plan_no_progress=0, needs_repair=None)
            if new_files:
                self.state.set(phases_this_run=int(self.state.get("phases_this_run") or 0) + 1)
            self.event("PLANNED", f"planning run finished ({result.get('status', 'no result line')}"
                                  f"{', batch ' + result['batch'] if result.get('batch') not in (None, 'none') else ''}"
                                  f"{', ' + str(len(new_files)) + ' new planning file(s)' if new_files else ''}"
                                  f"{', ' + str(after['pending']) + ' coverage row(s) pending' if after['pending'] is not None else ''})",
                       result=result, log=self.repo.rel(run.log))
            return None
        misses = int(self.state.get("plan_no_progress") or 0) + 1
        self.state.set(plan_no_progress=misses)
        why = result.get("reason") or short(run.result_text or "\n".join(run.texts), 300) or "no result"
        if misses >= int(p["maxAttempts"]):
            self.state.set(stuck_reason=f"planning made no progress {misses} run(s) in a row: {why}")
            self.event("STUCK", f"planning made no progress in {misses} run(s) in a row -- last: {why} "
                                f"(log {self.repo.rel(run.log)})", "CAMPAIGN_STUCK")
            return EXIT_STUCK
        self.event("PLAN_RETRY", f"planning run {misses}/{p['maxAttempts']} changed nothing ({why}) -- trying again")
        return None

    def claude(self, prompt: str, model: str, effort: str, label: str, inactivity_s: int, hard_s: int) -> ClaudeRun | None:
        """One headless claude run, retried through usage limits and API blips. None = stop requested."""
        transient = quota = refresh = 0
        while True:
            run = self.run_claude_once(prompt, model, effort, label, inactivity_s, hard_s)
            if run.stopped or not run.failed:
                return run
            kind = failure_kind(run)
            text = short(run.result_text or "\n".join(run.texts), 300)
            if kind == "usage":
                delay = limit_reset_delay(run.reset_at, run.result_text)
                delay = delay if delay > 0 else 1800
                delay = min(delay, int(self.cfg["maxUsageWaitMinutes"]) * 60)
                step = self.usage_probe_step()
                self.event("LIMIT_WAIT", f"usage limit -- sleeping {delay // 60} min"
                           + (f" (checked every {step // 60} min in case it opens earlier)" if 0 < step < delay else "")
                           + ", then the same planning run again", "CAMPAIGN_WAITING")
                if not self.wait_for_usage(delay, model):
                    return None
                continue
            if kind == "quota":
                quota += 1
                delay = 30 * (2 ** min(quota - 1, 5)) if quota <= 6 else 1800
                self.event("API_RETRY", f"org quota exhausted (403) -- retry {quota} in {delay}s")
                if not self.sleep(delay):
                    return None
                continue
            if kind == "auth_refresh" and refresh < 2:
                refresh += 1
                self.event("API_RETRY", f"OAuth refresh race -- fresh claude process in {30 * refresh}s")
                if not self.sleep(30 * refresh):
                    return None
                continue
            if kind in ("auth", "auth_refresh"):
                self.state.set(stuck_reason="claude is not logged in")
                self.event("AUTH", f"authentication failed: {text} -- run `claude` once and /login, then /campaign",
                           "CAMPAIGN_STUCK")
                raise AuthFailure(text)
            if kind == "transient" and transient < 6:
                transient += 1
                delay = 60 * (2 ** (transient - 1))
                self.event("API_RETRY", f"transient API error ({text}) -- retry {transient}/6 in {delay}s")
                if not self.sleep(delay):
                    return None
                continue
            self.event("RUN_FAILED", f"{label} run ended without success ({kind}: {text or 'no result'}; "
                                     f"log {self.repo.rel(run.log)})")
            return run

    def usage_probe_step(self) -> int:
        """Seconds between two looks at a closed usage limit (0 = sleep through it)."""
        return int(self.cfg.get("usageProbeMinutes") or 0) * 60

    def wait_for_usage(self, delay: float, model: str) -> bool:
        """Sleep out a usage limit, asking every usageProbeMinutes with a one-word request on the same model whether it
        opened already: extra usage was bought, the limit was lifted, or the printed reset was wrong (runs slept up to
        12 h and had to be restarted by hand). A refused request costs nothing. The wall clock counts too: a computer
        that slept does not add its sleep to the wait. False = a stop was requested."""
        step, end, left = self.usage_probe_step(), now() + delay, float(delay)
        while left > 0:
            nap = min(left, step) if step else left
            if not self.sleep(nap):
                return False
            left = min(left - nap, end - now())
            if left <= 0:
                break
            probe = self.run_claude_once("Reply with the single word OK. Use no tools.", model, "low", "usage-probe", 180, 300)
            try:
                probe.log.unlink()
            except OSError:
                pass
            if probe.stopped:
                return False
            if not probe.failed:
                self.event("LIMIT_OPEN", f"the usage limit opened {int(left // 60)} min before its reset -- going on")
                return True
            sooner = limit_reset_delay(probe.reset_at, probe.result_text) if failure_kind(probe) == "usage" else -1
            if sooner > 0:
                left = min(left, sooner)
        return True

    def run_claude_once(self, prompt: str, model: str, effort: str, label: str, inactivity_s: int, hard_s: int) -> ClaudeRun:
        self.repo.logs.mkdir(parents=True, exist_ok=True)
        run = ClaudeRun(self.repo.logs / f"{label}-{stamp()}.jsonl")
        cmd = resolve_cmd("CAMPAIGN_CLAUDE_CMD", [claude_executable()])
        cmd = cmd + ["-p", "--output-format", "stream-json", "--verbose", "--forward-subagent-text",
                     "--dangerously-skip-permissions"]
        if model:
            cmd += ["--model", model]
        if effort:
            cmd += ["--effort", effort]
        env = dict(os.environ)
        env.pop("MAX_THINKING_TOKENS", None)  # the effort level decides the thinking budget
        env["CAMPAIGN_RUN_ID"] = self.run_id
        env["CAMPAIGN_STATE_DIR"] = str(self.repo.state_dir)
        self.say(f"  claude {label}: {model or 'default'} / effort {effort or 'default'} · log {self.repo.rel(run.log)}")
        self.own_run_starts(label)
        try:
            proc = subprocess.Popen(cmd, cwd=str(self.repo.root), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, env=env, **child_popen_kwargs())
        except OSError as e:
            run.exit_code = 127
            run.texts.append(f"could not start claude: {e}")
            return run
        self.child = proc
        self.lease.update(child=proc.pid)
        last = [time.monotonic()]

        def reader():
            with open(run.log, "w", encoding="utf-8") as fh:
                for raw in iter(proc.stdout.readline, b""):
                    line = raw.decode("utf-8", "replace")
                    fh.write(line)
                    fh.flush()
                    last[0] = time.monotonic()
                    run.lines += 1
                    s = line.strip()
                    if not s.startswith("{"):
                        if s:
                            self.say("  " + short(s, 200))
                        continue
                    try:
                        obj = json.loads(s)
                    except ValueError:
                        continue
                    t = obj.get("type")
                    if t == "result":
                        run.result, run.result_line = obj, s
                    elif t == "rate_limit_event":
                        info = obj.get("rate_limit_info") or {}
                        if not str(info.get("status") or "").startswith("allowed") and info.get("resetsAt"):
                            try:
                                run.reset_at = max(run.reset_at, float(info["resetsAt"]))
                            except (TypeError, ValueError):
                                pass
                    elif t == "assistant" and not obj.get("parent_tool_use_id"):
                        for c in content_blocks(obj):
                            if c.get("type") == "text" and c.get("text"):
                                run.texts.append(c["text"])
                    shown = render_stream_line(obj)
                    if shown:
                        self.say(shown)

        thread = threading.Thread(target=reader, daemon=True)
        thread.start()
        try:
            proc.stdin.write(prompt.encode("utf-8"))
            proc.stdin.close()
        except OSError:
            pass
        start = time.monotonic()
        while proc.poll() is None:
            time.sleep(1)
            if self.stop_request() == "now":
                run.stopped = True
                kill_tree(proc.pid)
                break
            idle = time.monotonic() - last[0]
            if idle > inactivity_s:
                run.timeout = f"no output for {int(idle // 60)} min"
            elif time.monotonic() - start > hard_s:
                run.timeout = f"ran past {hard_s // 60} min"
            if run.timeout:
                self.say(f"  WATCHDOG {run.timeout} -- killing the {label} run")
                kill_tree(proc.pid)
                break
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            kill_tree(proc.pid)
        thread.join(timeout=30)
        run.exit_code = proc.returncode
        self.child = None
        self.lease.update(child=None)
        return run

    # -- PROMOTE -------------------------------------------------------------
    def promote(self, snap: dict, action: Action) -> int | None:
        files = action.data["files"]
        batches = action.data["batches"]
        fp = snap["planning_fp"]
        delegated = self.cfg["planning"]["decisions"] == "owner-delegated"
        cov = snap["coverage"]
        args = list(batches)
        if snap["coverage_path"] and snap["coverage_path"].exists():
            args += ["--coverage", self.repo.rel(snap["coverage_path"])]
            if cov and cov.get("ok") and cov["pending"] == 0:
                args.append("--final")
        if delegated:
            args.append("--owner-delegated")
        rc, js, text = self.repo.run_script("planning-audit.py", *args, timeout=900)
        if rc != 0:
            self.state.set(needs_repair={"fp": fp, "why": f"planning-audit exit {rc}", "findings": text})
            self.event("GATE_FAILED", f"planning-audit found problems in batch {', '.join(batches)} -- planning repairs it",
                       findings=short(text, 1500))
            return None
        self.say(f"  planning-audit: clean ({len(files)} task(s))")
        names = [str(f) for f in files]
        rc, js, text = self.repo.backlog_ops("promote", "--check", *names)
        js = js or {}
        blockers_dep = js.get("dependency_warnings") or []
        blockers_tier = js.get("tier_errors") or []
        mockups = js.get("mockup_warnings") or []
        if blockers_dep or blockers_tier or (rc != 0 and not mockups):
            findings = "\n".join(blockers_tier + blockers_dep) or text
            self.state.set(needs_repair={"fp": fp, "why": "promote --check blocked", "findings": findings})
            self.event("GATE_FAILED", "promote --check blocked the batch -- planning repairs it",
                       findings=short(findings, 1500))
            return None
        if mockups:
            return self.resolve_mockups(snap, files, mockups)
        rc, js, text = self.repo.backlog_ops("promote", *names)
        js = js or {}
        if rc != 0 or not js.get("ok"):
            raise RuntimeError(f"backlog-ops.py promote failed (exit {rc}): {short(text, 600)}")
        moved = js.get("moved") or []
        first, last = (moved[0]["nnn"], moved[-1]["nnn"]) if moved else ("-", "-")
        sha = self.commit_design(f"plan {snap['feature']} batch {', '.join(batches)} ({len(moved)} task(s))")
        self.mark_own_writes()
        self.state.set(needs_repair=None, mockup_block=None, relaunches=0)
        phases = self.state.get("phases") or []
        phases.append({"batches": batches, "tasks": len(moved), "nnn": f"{first}-{last}", "promoted_at": iso(),
                       "commit": sha})
        self.state.set(phases=phases[-500:])
        pending = (cov or {}).get("pending", "?")
        self.event("PROMOTED", f"batch {', '.join(batches)}: {len(moved)} task(s) queued as {first}..{last}"
                               f"{' · design committed ' + sha if sha else ''} · {pending} coverage row(s) still pending",
                   "CAMPAIGN_PHASE_PLANNED")
        return None

    def resolve_mockups(self, snap: dict, files: list, warnings: list) -> int | None:
        """Pending mockups block promote: one ui-review.py auto-approve, then up to two owner-delegated
        /ui-mockup passes (each followed by auto-approve), then the batch counts as stuck."""
        key = ",".join(sorted({PLANNING_RE.match(f.name).group("ts") for f in files}))
        block = self.state.get("mockup_block") or {}
        if block.get("key") != key:
            block = {"key": key, "approve": 0, "agent": 0}
        approve = self.repo.scripts / "ui-review.py"
        if block["approve"] < 1 and approve.exists():
            block["approve"] += 1
            self.state.set(mockup_block=block)
            rc, _, text = self.repo.run_script("ui-review.py", "auto-approve", timeout=1800)
            self.mark_own_writes()
            self.say(f"  ui-review.py auto-approve: exit {rc} -- {short(text, 200)}")
            return None
        if block["agent"] < 2:
            block["agent"] += 1
            self.state.set(mockup_block=block)
            prompt = build_mockup_prompt(self.repo, self.cfg, self.run_id, warnings)
            p = self.cfg["planning"]
            run = self.claude(prompt, p["model"], p["effort"], "mockup", int(p["inactivityMinutes"]) * 60,
                              int(p["hardTimeoutMinutes"]) * 60)
            if approve.exists():
                self.repo.run_script("ui-review.py", "auto-approve", timeout=1800)
            self.mark_own_writes()
            if run is not None and not run.stopped:
                # groundTruth flipped -> PROMOTE re-runs the gates next turn
                self.event("MOCKUPS", f"owner-delegated /ui-mockup pass {block['agent']}/2 finished "
                                      f"({short(run.result_text, 200)})")
            return None
        block["exhausted"] = True
        block["why"] = "; ".join(warnings[:5])
        self.state.set(mockup_block=block)
        return None

    # -- EXECUTE -------------------------------------------------------------
    def execute(self, snap: dict) -> int | None:
        done_before = len(snap["queue"]["done"])
        cmd = build_loop_cmd(self.repo, self.cfg)
        reason, rc = self.run_loop(cmd)
        self.mark_own_writes()
        if reason == "__stopped__":
            return None
        post = snapshot(self.repo, self.cfg, self.state)
        done_after = len(post["queue"]["done"])
        shipped = done_after - done_before
        if post["pick_rc"] == 2:
            self.state.set(relaunches=0)
            self.event("PHASE_DONE", f"queue empty -- {shipped} task(s) finished in this loop run", "CAMPAIGN_PHASE_DONE")
            return None
        if self.cfg.get("onStuck") == "continue":
            stuck = set(self.state.get("stuck_tasks") or [])
            remaining = [n for n in post["queue"]["todo"] + post["queue"]["in-progress"] if n not in stuck]
            if not remaining and post["pick_rc"] == 0 and (post.get("pick") or {}).get("state") != "ship-pending":
                self.event("PHASE_DONE", f"only parked task(s) left in the queue -- {shipped} task(s) finished")
                return None
        kind = classify_loop_stop(reason)
        streak = int(self.state.get("usage_streak") or 0) + 1 if kind == "usage" else 0
        self.state.set(usage_streak=streak)
        if kind == "usage":
            delay = min(3600, int(self.cfg["maxUsageWaitMinutes"]) * 60)
            loud = streak == 1 or streak % 6 == 0
            self.event("LIMIT_WAIT", f"loop stopped on a usage limit (wait {streak}) -- relaunching in {delay // 60} min",
                       "CAMPAIGN_WAITING" if loud else None)
            self.sleep(delay)
            return None
        if kind == "quota":
            self.event("API_RETRY", "loop stopped on the org quota (403) -- relaunching in 30 min")
            self.sleep(1800)
            return None
        if kind == "auth":
            self.state.set(stuck_reason=f"loop: {reason}")
            self.event("AUTH", f"the loop lost the claude login: {reason} -- /login, then /campaign", "CAMPAIGN_STUCK")
            return EXIT_AUTH
        if kind == "busy":
            self.event("WAIT", f"the loop found the backlog busy ({reason}) -- waiting")
            self.sleep(120)
            return None
        relaunches = 0 if shipped > 0 else int(self.state.get("relaunches") or 0) + 1
        self.state.set(relaunches=relaunches)
        limit = int(self.cfg["execute"]["loopRelaunches"])
        if relaunches > limit:
            return self.stuck(f"the loop stopped {relaunches} time(s) in a row without finishing a task "
                              f"(last: {short(reason or f'exit {rc}', 300)})", post)
        self.event("RELAUNCH", f"loop stopped ({kind}: {short(reason or f'exit {rc}', 240)}) after {shipped} finished "
                               f"task(s) -- relaunching ({relaunches}/{limit} without progress)")
        return None

    def run_loop(self, cmd: list) -> tuple:
        """Run the backlog loop in this console, tee its output, return (stop reason, exit code)."""
        log = self.repo.logs / f"loop-{stamp()}.log"
        self.say(f"  loop: {' '.join(shlex.quote(c) for c in cmd[-12:])}")
        self.say(f"  loop log: {self.repo.rel(log)}")
        env = dict(os.environ)
        env["CAMPAIGN_RUN_ID"] = self.run_id
        self.own_run_starts("loop")
        try:
            proc = subprocess.Popen(cmd, cwd=str(self.repo.root), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, env=env, **child_popen_kwargs())
        except OSError as e:
            return f"could not start the loop: {e}", 127
        self.child = proc
        self.lease.update(child=proc.pid)
        tail = collections.deque(maxlen=400)

        def reader():
            with open(log, "w", encoding="utf-8") as fh:
                for raw in iter(proc.stdout.readline, b""):
                    line = raw.decode("utf-8", "replace")
                    fh.write(line)
                    fh.flush()
                    tail.append(line.rstrip("\r\n"))
                    self.raw(line if line.endswith("\n") else line + "\n")

        thread = threading.Thread(target=reader, daemon=True)
        thread.start()
        stopped = False
        last_check = 0.0
        while proc.poll() is None:
            time.sleep(2)
            mode = self.stop_request()
            if mode == "now":
                stopped = True
                kill_tree(proc.pid)
                break
            if mode == "graceful" and time.monotonic() - last_check > 15:
                last_check = time.monotonic()
                _, lock, _ = self.repo.backlog_ops("lock", "status", timeout=120)
                if not live_claims(lock):
                    self.say("  graceful stop: no task in flight -- stopping the loop")
                    stopped = True
                    kill_tree(proc.pid)
                    break
        try:
            proc.wait(timeout=120)
        except subprocess.TimeoutExpired:
            kill_tree(proc.pid)
        thread.join(timeout=30)
        self.child = None
        self.lease.update(child=None)
        if stopped:
            return "__stopped__", proc.returncode
        reason = ""
        for line in reversed(tail):
            m = LOOP_STOP_RE.search(line)
            if m:
                reason = m.group("reason")
                break
        self.say(f"  loop exited ({proc.returncode}): {reason or 'no stop line'}")
        return reason, proc.returncode

    # -- git -------------------------------------------------------------------
    def commit_design(self, what: str) -> str:
        """Commit TechSpec/ + GDD/Final/ (what planning wrote) on the current branch; '' when nothing to commit."""
        if not self.cfg.get("commitDesign", True):
            return ""
        paths = [p for p in ("TechSpec", "GDD/Final") if (self.repo.root / p).exists()]
        g = gdd_path(self.repo, self.cfg)
        extra = g / "Final"
        if extra.is_dir() and self.repo.rel(extra) not in paths:
            paths.append(self.repo.rel(extra))
        if not paths:
            return ""
        status = self.repo.git("status", "--porcelain", "--", *paths)
        if status.returncode != 0 or not status.stdout.strip():
            return ""
        add = self.repo.git("add", "-A", "--", *paths)
        if add.returncode != 0:
            self.say(f"  git add failed: {short(add.stderr, 300)}")
            return ""
        commit = self.repo.git("commit", "-m", f"{DESIGN_COMMIT_PREFIX} Campaign {what}", "--", *paths)
        if commit.returncode != 0:
            self.say(f"  git commit failed (left staged for the loop): {short(commit.stdout + commit.stderr, 300)}")
            return ""
        sha = self.repo.git_out("rev-parse", "--short", "HEAD") or ""
        if self.cfg.get("push", True) and self.repo.git_out("remote", "get-url", "origin"):
            push = self.repo.git("push", "origin", "HEAD", timeout=300)
            if push.returncode != 0:
                self.say(f"  git push failed (the loop pushes it with the next task): {short(push.stderr, 300)}")
        return sha

    # -- process control -------------------------------------------------------
    def kill_child(self) -> None:
        proc = self.child
        if proc and proc.poll() is None:
            kill_tree(proc.pid)

    def install_signal_handlers(self) -> None:
        def handler(signum, frame):
            self._stop_signal = True
            self.kill_child()
            raise KeyboardInterrupt()
        for name in ("SIGTERM", "SIGHUP"):
            sig = getattr(signal, name, None)
            if sig is not None:
                try:
                    signal.signal(sig, handler)
                except (ValueError, OSError):
                    pass


class AuthFailure(RuntimeError):
    pass


# --------------------------------------------------------------------------- commands
def claude_executable() -> str:
    found = shutil.which("claude")
    if found:
        return found
    for cand in (Path.home() / ".claude" / "local" / "claude", Path.home() / ".local" / "bin" / "claude",
                 Path("/opt/homebrew/bin/claude"), Path("/usr/local/bin/claude")):
        if cand.exists():
            return str(cand)
    return "claude"


def build_loop_cmd(repo: Repo, cfg: dict, windows: bool | None = None) -> list:
    """The backlog loop runner for this OS with the campaign's model / effort / mode."""
    e = cfg["execute"]
    windows = IS_WINDOWS if windows is None else windows
    override = os.environ.get("CAMPAIGN_LOOP_CMD", "").strip()
    if windows:
        script = repo.scripts / "run-backlog-loop-claude.ps1"
        args = ["-NoAutoModelByTier", "-Model", e["model"], "-Effort", e["effort"], "-NoAutoThinkingByTier",
                "-ThinkingTokens", "0", "-Mode", "Worktree" if e["mode"] == "worktree" else "Current"]
        base = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)]
    else:
        script = repo.scripts / "run-backlog-loop.sh"
        args = ["--inline", "--model", e["model"], "--effort", e["effort"], "--thinking-tokens", "0",
                "--mode", e["mode"]]
        base = ["bash", str(script)]
    args += [str(a) for a in (e.get("extraArgs") or [])]
    if override:
        base = resolve_cmd("CAMPAIGN_LOOP_CMD", base)
    return base + args


def set_console_title(title: str) -> None:
    try:
        if IS_WINDOWS:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW(title)
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        elif sys.stdout.isatty():
            sys.stdout.write(f"\33]0;{title}\a")
            sys.stdout.flush()
    except Exception:
        pass


# Environment overrides the regression tests use (fake claude / loop, no waits, no notices). A real run never
# has them: a window the launcher opens never inherits them, and doctor / start / run warn when they are set.
TEST_OVERRIDES = ("CAMPAIGN_CLAUDE_CMD", "CAMPAIGN_SIMPLE_CLAUDE_CMD", "CAMPAIGN_LOOP_CMD", "CAMPAIGN_SLEEP_SCALE",
                  "CAMPAIGN_NO_NOTIFY", "CAMPAIGN_TEST_CRASH_AFTER")
SCRUB_ENV = TEST_OVERRIDES + ("CAMPAIGN_NO_TERMINAL", "CAMPAIGN_RUN_ID", "CAMPAIGN_STATE_DIR", "CAMPAIGN_SCRIPTS_DIR",
                              "FAKE_SCENARIO")


def test_overrides(env=None) -> list:
    """The test overrides set in `env` (default: this process): sessions, waits or notices are not real."""
    env = os.environ if env is None else env
    return [k for k in TEST_OVERRIDES if str(env.get(k) or "").strip()
            and not (k == "CAMPAIGN_SLEEP_SCALE" and str(env.get(k)).strip() in ("1", "1.0"))]


def test_override_warning(env=None) -> str:
    keys = test_overrides(env)
    if not keys:
        return ""
    return (f"test override(s) in the environment: {', '.join(keys)} -- sessions, usage-limit waits or notices "
            "are not the real ones (a shell or Terminal.app opened by a test keeps them): unset them or open a "
            "fresh terminal")


def terminal_launch(root: Path, args: list) -> bool:
    """macOS: run `args` in a new Terminal window. Never from a process that carries test overrides (the test
    gets a background process instead), osascript runs with a scrubbed environment (a Terminal.app it starts
    inherits nothing of the caller's), and the command unsets every override (an already polluted Terminal.app
    cannot hand a fake claude, no waits or no notices to a real run)."""
    if not IS_MAC or not shutil.which("osascript") or os.environ.get("CAMPAIGN_NO_TERMINAL") == "1" \
            or test_overrides():
        return False
    cmd = ("cd " + shlex.quote(str(root)) + " && env " + " ".join(f"-u {k}" for k in SCRUB_ENV) + " "
           + " ".join(shlex.quote(a) for a in args))
    script = 'on run argv\n tell application "Terminal" to do script (item 1 of argv)\nend run\n'
    env = {k: v for k, v in os.environ.items() if k not in SCRUB_ENV and not k.startswith("CAMPAIGN_")}
    try:
        r = subprocess.run(["osascript", "-", cmd], input=script, text=True, capture_output=True, timeout=60,
                           env=env)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def launch_detached(repo: Repo) -> tuple:
    """Start `campaign.py run` outside this process tree: its own console window (Windows), a Terminal
    window (macOS), or a detached background process with a log (Linux / fallback). (pid|None, how)."""
    args = [*python_cmd(), str(SCRIPT_PATH), "--repo", str(repo.root), "run", "--launched"]
    repo.logs.mkdir(parents=True, exist_ok=True)
    if IS_WINDOWS:
        new_console, breakaway = 0x00000010, 0x01000000
        for flags in (new_console | breakaway, new_console):
            try:
                # No stdin/stdout/stderr arguments on purpose: passing any of them makes Popen hand over
                # THIS process's standard handles (STARTF_USESTDHANDLES), so the controller would write
                # into the caller's pipe instead of its own window -- and keep that pipe open for days.
                p = subprocess.Popen(args, cwd=str(repo.root), creationflags=flags, close_fds=True)
                return p.pid, "its own console window"
            except OSError:
                continue
    elif terminal_launch(repo.root, args):
        return None, "a new Terminal window"
    out_path = repo.logs / f"controller-{stamp()}.log"
    with open(out_path, "ab") as out:
        p = subprocess.Popen(args, cwd=str(repo.root), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                             start_new_session=True, close_fds=True)
    return p.pid, f"the background (output: {repo.rel(out_path)})"


def cmd_start(repo: Repo, ns) -> int:
    cfg, over, problems = repo.load_config()
    hard = [p for p in problems if "unknown key" not in p and "using the defaults" not in p]
    for p in problems:
        print(f"config: {p}", file=sys.stderr)
    if hard:
        return EXIT_CONFIG
    lease = Lease(repo).read()
    if Lease.alive(lease):
        print(f"campaign: already running (pid {lease.get('pid')}, since {lease.get('started_at')}, step "
              f"{lease.get('step', '?')}). Log: {lease.get('log')}")
        return 0
    errors = doctor_checks(repo, cfg, quick=True)
    fatal = [m for lvl, m in errors if lvl == "FAIL"]
    if fatal:
        for m in fatal:
            print(f"campaign: {m}", file=sys.stderr)
        return EXIT_CONFIG
    state = State(repo)
    if state.get("status") == "waiting-answers":
        q = repo.state_dir / "questions.md"
        print("campaign: waiting for the owner's answers (ask mode).")
        if q.exists():
            print(f"questions: {q}\n")
            print(q.read_text(encoding="utf-8"))
        print("Answer with: campaign.py answers --text \"...\"   (or --file <path>), then campaign.py start")
        return EXIT_ANSWERS
    snap = snapshot(repo, cfg, state)
    action = decide(snap, state, cfg)
    if action.kind == "DONE" and not ns.force:
        print(f"campaign: nothing to do -- {action.reason}.")
        return 0
    try:
        (repo.state_dir / "stop.json").unlink()
    except OSError:
        pass
    if test_override_warning():
        print(f"campaign: WARNING: {test_override_warning()}")
    pid, how = launch_detached(repo)
    deadline = time.monotonic() + (60 if IS_MAC else 30)
    lease = None
    while time.monotonic() < deadline:
        lease = Lease(repo).read()
        if Lease.alive(lease):
            break
        if pid and not pid_alive(pid):
            break
        time.sleep(0.5)
    if not Lease.alive(lease):
        print(f"campaign: the controller did not start ({how}). Check logs/campaign/ for its output.", file=sys.stderr)
        return EXIT_ERROR
    print(f"campaign: started in {how} -- pid {lease.get('pid')}, log {lease.get('log')}")
    print(f"next step: {action.kind} -- {action.reason}")
    return 0


def cmd_run(repo: Repo, ns) -> int:
    cfg, over, problems = repo.load_config()
    for p in problems:
        print(f"config: {p}", file=sys.stderr)
    if [p for p in problems if "unknown key" not in p and "using the defaults" not in p]:
        return EXIT_CONFIG
    if ns.dry_run:
        return cmd_next(repo, ns)
    ctl = Controller(repo, cfg, ns)
    try:
        code = ctl.run()
    except AuthFailure:
        code = EXIT_AUTH
    if getattr(ns, "launched", False) and IS_WINDOWS and code not in (EXIT_STOPPED,):
        # keep the window readable after the end (closed by a key press or after 10 min)
        print("\nCampaign controller ended (exit %d). This window closes in 10 minutes." % code)
        try:
            import msvcrt
            end = time.monotonic() + 600
            while time.monotonic() < end and not msvcrt.kbhit():
                time.sleep(0.5)
        except Exception:
            pass
    return code


def status_payload(repo: Repo) -> dict:
    cfg, over, problems = repo.load_config()
    state = State(repo)
    lease = Lease(repo).read()
    running = Lease.alive(lease)
    snap = snapshot(repo, cfg, state)
    action = decide(snap, state, cfg)
    cov = snap["coverage"]
    q = snap["queue"]
    return {
        "running": running,
        "lease": lease if running else None,
        "status": state.get("status") if not running else "running",
        "step": (lease or {}).get("step") if running else None,
        "next": {"kind": action.kind, "reason": action.reason},
        "feature": snap["feature"], "feature_how": snap["feature_how"],
        "gdd": repo.rel(snap["gdd"]),
        "coverage": None if not cov else {
            "path": repo.rel(cov["path"]), "ok": cov["ok"], "rows": cov["rows"], "pending": cov["pending"],
            "pending_items": cov.get("pending_items"), "grounded": len(cov["grounded"]), "batches": cov["batches"],
            "pending_phases": cov.get("pending_phases", [])[:20], "error": cov.get("error")},
        "planning_files": [f.name for f in snap["planning_files"]],
        "queue": {"todo": len(q["todo"]), "in_progress": len(q["in-progress"]), "done": len(q["done"]),
                  "planning_other": len(q["planning"]) - len(snap["planning_files"]),
                  "parked": parked_tasks(repo, q["todo"])},
        "config": {"planning": cfg["planning"], "execute": cfg["execute"], "onStuck": cfg["onStuck"],
                   "file": repo.rel(repo.config_path) if repo.config_path.exists() else None, "problems": problems},
        "stuck_reason": state.get("stuck_reason"),
        "last_error": state.get("last_error"),
        "phases": (state.get("phases") or [])[-10:],
        "history": (state.get("history") or [])[-12:],
        "questions": str(repo.state_dir / "questions.md") if (repo.state_dir / "questions.md").exists() else None,
        "logs": repo.rel(repo.logs),
    }


def cmd_status(repo: Repo, ns) -> int:
    s = status_payload(repo)
    if ns.json:
        print(json.dumps(s, indent=2, ensure_ascii=False, default=str))
        return 0
    lines = [f"Campaign -- {repo.root.name}"]
    if s["running"]:
        lz = s["lease"]
        lines.append(f"  controller : running · pid {lz.get('pid')} · since {lz.get('started_at')} · step "
                     f"{lz.get('step', '?')} · log {lz.get('log')}")
    else:
        lines.append(f"  controller : not running (last status: {s['status'] or 'never run'})")
    lines.append(f"  feature    : {s['feature'] or '(not yet known)'}  [{s['feature_how']}] · GDD: {s['gdd']}")
    cov = s["coverage"]
    if cov:
        lines.append(f"  coverage   : {cov['path']} -- {cov['grounded']} task(s) grounded in {len(cov['batches'])} batch(es), "
                     f"{cov.get('pending_items') or 0} work item(s) still pending ({cov['pending']} GDD row(s))"
                     f"{'' if cov['ok'] else ' · ' + str(cov['error'])}")
    else:
        lines.append("  coverage   : none yet (the first planning run designs the whole GDD and grounds phase 1)")
    q = s["queue"]
    lines.append(f"  planning   : {len(s['planning_files'])} task(s) of this system waiting to be promoted"
                 f"{' · ' + str(q['planning_other']) + ' other planning file(s)' if q['planning_other'] else ''}")
    lines.append(f"  queue      : TODO {q['todo']} · IN PROGRESS {q['in_progress']} · DONE {q['done']}"
                 f"{' · parked: ' + ', '.join(q['parked']) if q['parked'] else ''}")
    c = s["config"]
    lines.append(f"  models     : plan {c['planning']['model']}/{c['planning']['effort']} ({c['planning']['decisions']}) · "
                 f"execute {c['execute']['model']}/{c['execute']['effort']} ({c['execute']['mode']} mode) · on stuck: "
                 f"{c['onStuck']}")
    if s["running"]:
        lz = s["lease"] or {}
        lines.append(f"  doing now  : {lz.get('step', '?')} -- {short(lz.get('reason', ''), 200)}")
    else:
        lines.append(f"  next step  : {s['next']['kind']} -- {s['next']['reason']}")
    if s["stuck_reason"] and not s["running"]:
        lines.append(f"  stuck      : {s['stuck_reason']}")
    if s["questions"] and s["status"] == "waiting-answers":
        lines.append(f"  questions  : {s['questions']}")
    for p in c["problems"]:
        lines.append(f"  config     : {p}")
    if s["history"]:
        lines.append("  recent     :")
        for h in s["history"][-8:]:
            lines.append(f"    {h['at']}  {h['kind']:<12} {short(h['message'], 150)}")
    print("\n".join(lines))
    return 0


def cmd_next(repo: Repo, ns) -> int:
    cfg, _, problems = repo.load_config()
    state = State(repo)
    snap = snapshot(repo, cfg, state)
    action = decide(snap, state, cfg)
    payload = {"kind": action.kind, "reason": action.reason, "feature": snap["feature"],
               "planning_files": [f.name for f in snap["planning_files"]],
               "pending_rows": (snap["coverage"] or {}).get("pending"), "problems": problems}
    if getattr(ns, "json", False):
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"{action.kind}: {action.reason}")
    return 0


def cmd_stop(repo: Repo, ns) -> int:
    lease = Lease(repo).read()
    if not Lease.alive(lease):
        print("campaign: no controller is running.")
        return 0
    mode = "now" if ns.now else "graceful"
    write_json(repo.state_dir / "stop.json", {"mode": mode, "at": iso(), "by": os.getpid()})
    if ns.now:
        pid = lease["pid"]
        if IS_WINDOWS:
            kill_tree(pid)  # taskkill /T walks the tree: controller -> loop -> claude
        else:
            # The controller's children run in their own process groups: let its SIGTERM handler take
            # them down, and do it here when the controller does not answer.
            try:
                os.kill(int(pid), signal.SIGTERM)
            except OSError:
                pass
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline and pid_alive(pid):
                time.sleep(0.5)
            if lease.get("child"):
                kill_tree(lease["child"])
            if pid_alive(pid):
                kill_tree(pid)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and pid_alive(pid):
            time.sleep(0.5)
        if not pid_alive(pid):
            for p in (repo.state_dir / "lease.json", repo.state_dir / "lease.lock"):
                try:
                    p.unlink()
                except OSError:
                    pass
        st = State(repo)
        st.set(status="stopped", pid=None)
        st.event("STOPPED", "stopped at once (campaign.py stop --now)")
        print("campaign: stopped (the task in flight resumes from its claim on the next run).")
    else:
        print("campaign: stop requested -- the controller stops after the current task / planning run.")
    return 0


def cmd_config(repo: Repo, ns) -> int:
    action = ns.action or "show"
    cfg, over, problems = repo.load_config()
    if action == "path":
        print(repo.config_path)
        return 0
    if action == "show":
        print(json.dumps(cfg, indent=2, ensure_ascii=False))
        print(f"# file: {repo.rel(repo.config_path)} ({'exists' if repo.config_path.exists() else 'not created -- defaults'})")
        for p in problems:
            print(f"# problem: {p}")
        return 0 if not problems else EXIT_CONFIG
    if action not in ("set", "unset", "reset"):
        print(f"config: unknown action {action!r} (show | set k=v ... | unset k ... | reset | path)", file=sys.stderr)
        return EXIT_CONFIG
    over = {k: v for k, v in (over or {}).items()}
    if action == "reset":
        if repo.config_path.exists():
            repo.config_path.unlink()
        print("config: back to the defaults")
        return 0
    if not ns.items:
        print(f"config {action}: nothing given", file=sys.stderr)
        return EXIT_CONFIG
    for item in ns.items:
        try:
            if action == "set":
                if "=" not in item:
                    raise ValueError(f"{item!r}: use key=value")
                k, _, v = item.partition("=")
                key = canonical_key(k)
                value = coerce(key, v)
                cur = over
                parts = key.split(".")
                for part in parts[:-1]:
                    cur = cur.setdefault(part, {})
                cur[parts[-1]] = value
                print(f"config: {key} = {json.dumps(value)}")
            else:
                key = canonical_key(item)
                parts = key.split(".")
                cur = over
                for part in parts[:-1]:
                    cur = cur.get(part, {})
                cur.pop(parts[-1], None)
                print(f"config: {key} back to the default ({json.dumps(get_path(DEFAULTS, key))})")
        except (KeyError, ValueError) as e:
            print(f"config: {e}", file=sys.stderr)
            return EXIT_CONFIG
    over = prune_empty(over)
    if over:
        over.setdefault("$comment", "campaign.py config -- every key not set here takes the default "
                                    "(campaign.py config show prints the effective values)")
        write_json(repo.config_path, over)
    elif repo.config_path.exists():
        repo.config_path.unlink()
    return 0


def prune_empty(d: dict) -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            v = prune_empty(v)
            if not v:
                continue
        out[k] = v
    return out


def cmd_answers(repo: Repo, ns) -> int:
    text = ns.text or ""
    if ns.file:
        text = Path(ns.file).read_text(encoding="utf-8")
    if not text.strip():
        print("answers: empty", file=sys.stderr)
        return EXIT_CONFIG
    repo.state_dir.mkdir(parents=True, exist_ok=True)
    answers = repo.state_dir / "answers.md"
    # Rounds accumulate until a planning run has used them: a second round of questions must not
    # make the first round's answers disappear.
    previous = answers.read_text(encoding="utf-8").rstrip() + "\n\n" if answers.exists() else ""
    answers.write_text(f"{previous}## Answers {iso()}\n{text.strip()}\n", encoding="utf-8")
    q = repo.state_dir / "questions.md"
    if q.exists():
        try:
            q.rename(repo.state_dir / f"questions-answered-{stamp()}.md")
        except OSError:
            pass
    st = State(repo)
    st.set(status="answers-ready")
    st.event("ANSWERS", "the owner answered the open questions")
    print(f"answers: saved to {repo.state_dir / 'answers.md'} -- the next planning run reads them")
    return 0


def doctor_checks(repo: Repo, cfg: dict, quick: bool = False) -> list:
    out = []

    def add(level, msg):
        out.append((level, msg))

    if sys.version_info < (3, 9):
        add("FAIL", f"Python {sys.version.split()[0]} is too old (3.9+ needed)")
    if not (repo.root / ".git").exists() and not repo.git_out("rev-parse", "--git-dir"):
        add("FAIL", f"{repo.root} is not a git repository")
    if test_override_warning():
        add("WARN", test_override_warning())
    for name in ("backlog-ops.py", "planning-audit.py"):
        if not (repo.scripts / name).exists():
            add("FAIL", f".claude/scripts/{name} is missing -- update the agent system with /update-ai")
    loop = repo.scripts / ("run-backlog-loop-claude.ps1" if IS_WINDOWS else "run-backlog-loop.sh")
    if not loop.exists() and not os.environ.get("CAMPAIGN_LOOP_CMD"):
        add("FAIL", f"{repo.rel(loop)} is missing -- update the agent system with /update-ai")
    skill = repo.claude_dir / "skills" / cfg["planning"]["skill"] / "SKILL.md"
    if not skill.exists():
        add("FAIL", f"{repo.rel(skill)} is missing -- the planning skill is not installed")
    claude = resolve_cmd("CAMPAIGN_CLAUDE_CMD", [claude_executable()])
    if not os.environ.get("CAMPAIGN_CLAUDE_CMD") and not shutil.which(claude[0]) and not Path(claude[0]).exists():
        add("FAIL", "the claude CLI is not on PATH")
    g = gdd_path(repo, cfg)
    has_design = repo.techspec.is_dir() and any(repo.techspec.glob("*-Coverage.md"))
    if not g.exists() and not has_design:
        add("FAIL", f"no GDD at {repo.rel(g)} and no TechSpec coverage map -- set it: campaign.py config set gdd=<path>")
    elif not g.exists():
        add("WARN", f"no GDD at {repo.rel(g)} -- planning resumes from the TechSpec artifacts only")
    else:
        add("OK", f"GDD: {repo.rel(g)}")
    if not quick:
        if not os.environ.get("CAMPAIGN_CLAUDE_CMD"):
            try:
                v = subprocess.run([*claude, "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
                add("OK", f"claude CLI: {v}")
            except (OSError, subprocess.SubprocessError) as e:
                add("FAIL", f"claude --version failed: {e}")
        configured, why = discord_status(repo)
        add("OK" if configured else "WARN", "Discord notices: " + why)
        if cfg["execute"]["mode"] == "current":
            dirty = repo.git("status", "--porcelain").stdout.strip().splitlines()
            add("WARN" if dirty else "OK", f"current mode: {len(dirty)} uncommitted path(s) -- the loop stages "
                                            "everything with `git add -A`; do not edit files while it runs"
                if dirty else "current mode: working tree clean")
        add("OK", f"state: {repo.state_dir} · logs: {repo.rel(repo.logs)}")
    return out


def cmd_doctor(repo: Repo, ns) -> int:
    cfg, _, problems = repo.load_config()
    checks = doctor_checks(repo, cfg)
    for p in problems:
        checks.append(("WARN", f"config: {p}"))
    for level, msg in checks:
        print(f"[{level:4}] {msg}")
    return EXIT_CONFIG if any(level == "FAIL" for level, _ in checks) else 0


def configure_output() -> None:
    """UTF-8 out, whatever the console code page (a Windows console defaults to an OEM page)."""
    if IS_WINDOWS:
        try:
            import ctypes
            if sys.stdout.isatty():
                ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        except Exception:
            pass
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main(argv=None) -> int:
    configure_output()
    ap = argparse.ArgumentParser(prog="campaign.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", help="project root (default: the repo this script lives in)")
    ap.add_argument("--version", action="version", version=f"campaign.py {VERSION}")
    sub = ap.add_subparsers(dest="command")
    p_start = sub.add_parser("start", help="launch the controller in its own window (default)")
    p_start.add_argument("--force", action="store_true", help="launch even when nothing seems left to do")
    p_run = sub.add_parser("run", help="the controller itself, in the foreground")
    p_run.add_argument("--launched", action="store_true", help=argparse.SUPPRESS)
    p_run.add_argument("--dry-run", action="store_true", help="print the next step and exit")
    p_status = sub.add_parser("status", help="what the campaign is doing")
    p_status.add_argument("--json", action="store_true")
    p_next = sub.add_parser("next", help="the step the controller would take now (read-only)")
    p_next.add_argument("--json", action="store_true")
    p_stop = sub.add_parser("stop", help="stop the controller")
    p_stop.add_argument("--now", action="store_true", help="kill it now instead of after the current task")
    p_cfg = sub.add_parser("config", help="show / change .claude/campaign.json")
    p_cfg.add_argument("action", nargs="?", default="show")
    p_cfg.add_argument("items", nargs="*")
    p_ans = sub.add_parser("answers", help="ask mode: store the owner's answers")
    p_ans.add_argument("--text")
    p_ans.add_argument("--file")
    sub.add_parser("doctor", help="check the machine and the project")
    ns = ap.parse_args(argv)
    repo = Repo(Path(ns.repo)) if ns.repo else Repo.find()
    command = ns.command or "start"
    if command == "start" and not hasattr(ns, "force"):
        ns.force = False
    handlers = {"start": cmd_start, "run": cmd_run, "status": cmd_status, "next": cmd_next, "stop": cmd_stop,
                "config": cmd_config, "answers": cmd_answers, "doctor": cmd_doctor}
    return handlers[command](repo, ns)


if __name__ == "__main__":
    sys.exit(main())
