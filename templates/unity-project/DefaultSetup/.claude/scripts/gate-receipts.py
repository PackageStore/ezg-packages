#!/usr/bin/env python3
"""gate-receipts.py — evidence that a run-backlog gate subagent really ran.

A gate counts only when its subagent was really spawned; the orchestrator's own summary
of a verdict is not evidence. Claude Code runs `hook` from .claude/settings.json on
SessionStart, SubagentStart and SubagentStop, and every event becomes a receipt file next
to the backlog. run-backlog STEP 8.0 runs `verify` before `backlog-ops.py done`.

  hook                          one hook JSON object on stdin -> one receipt file. Silent,
                                always exit 0; writes nothing unless this checkout has a
                                backlog (<git-common-dir>/backlog/BACKLOG.md)
  receipts [--session SID] [--since EPOCH]
                                the receipts as a JSON list, oldest first
  verify --tier XS|S|M|L [--gates a,b] [--task NNN] [--no-diff]
         [--session SID] [--since EPOCH] [--provider auto|claude|codex|gemini]
                                exit 0 = every required gate has a receipt in this attempt,
                                         or the session is not Claude Code (not enforced)
                                exit 5 = a required gate has no receipt
                                exit 6 = the receipt hooks did not run in this session
                                         (legacy rule: run-backlog STEP 8.0)

Required gates per tier (run-backlog SKILL.md STEP 6d / 7): XS none, S code-reviewer,
M / L code-reviewer + qa-verifier. The conditional reviewers (performance-reviewer,
security-auditor, ui-visual-reviewer) are added with --gates by the orchestrator that
spawned them. --no-diff (closed as already satisfied, STEP 6a exit 2) requires the
qa-verifier only. A gate `resume` let this attempt reuse (`backlog-ops.py checkpoint
--reused`) counts with the receipts of the attempt that really ran it
(`backlog-ops.py receipts <NNN>`). With --task, only receipts written since the current
attempt started count, so a session that runs two tasks never lends one task's gates to
the other.

Only Claude Code sessions are checked: Codex / Gemini have no receipt hooks, so their
gates keep counting on the subagent verdicts (exit 0, `enforced: false`). Whatever keeps
a receipt from existing in a Claude Code session — hooks not in the settings, a session
that started before they were added, no Python found by the hook command, a CLI that does
not report the subagent type — is exit 6, never exit 5.

Receipts live in <git-common-dir>/backlog/runs/receipts/<session>/, one file per event
(parallel subagents never write to the same file). Session folders untouched for 30 days
are pruned at SessionStart. Nothing there is ever committed.
Python 3.8+, standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

EXIT_MISSING, EXIT_HOOKS = 5, 6
REQUIRED_GATES = {"XS": [], "S": ["code-reviewer"], "M": ["code-reviewer", "qa-verifier"],
                  "L": ["code-reviewer", "qa-verifier"]}
NO_DIFF_GATES = ["qa-verifier"]
# The backlog-ops checkpoint step each reviewer's verdict belongs to: a step `resume` let
# this attempt reuse brings the receipts of the attempt that really ran its reviewers.
GATE_STEP = {"code-reviewer": "review", "performance-reviewer": "review",
             "security-auditor": "review", "qa-verifier": "qa"}
HOOK_EVENTS = ("SessionStart", "SubagentStart", "SubagentStop")
HOOK_SCRIPT = "gate-receipts.py"
RETAIN_DAYS = 30
SINCE_SLACK_S = 2            # backlog-ops records attempt starts to the second
GIT_TIMEOUT_S = 5
OPS_TIMEOUT_S = 120
AGENT_NAMES = ("claude", "codex", "gemini")
PROVIDER_ENV = "BACKLOG_AGENT_PROVIDER"     # set by the loop controllers for their iterations
# Agent CLI process names: `claude`, `codex`, `codex-x86_64-pc-windows-msvc` (npm's native
# Codex binary), `gemini`. A node / bun / deno process is identified by its arguments.
AGENT_NAME_RE = re.compile(r"^(claude|codex|gemini)\b")
AGENT_ARG_RE = re.compile(r"(?:^|[\\/\s@])(claude(?:-code)?|codex|gemini(?:-cli)?)(?:[\\/.\s]|$)",
                          re.IGNORECASE)
VERDICT_RE = re.compile(r'"(verdict|status|result)"\s*:\s*"(pass|warn|block|fail|ok|blocked)"',
                        re.IGNORECASE)


# --------------------------------------------------------------------------- locations
def git(args, cwd=None):
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                           timeout=GIT_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError):
        return None
    out = r.stdout.strip()
    return out if r.returncode == 0 and out else None


def backlog_root(cwd=None):
    """<git-common-dir>/backlog when this checkout has an initialised backlog, else None.
    The common dir is shared by every linked worktree, like the backlog itself."""
    out = git(["rev-parse", "--git-common-dir"], cwd)
    if not out:
        return None
    common = Path(out)
    if not common.is_absolute():
        common = Path(cwd or os.getcwd()) / common
    root = common.resolve() / "backlog"
    return root if (root / "BACKLOG.md").is_file() else None


def receipts_dir(root):
    return root / "runs" / "receipts"


def safe_name(value):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", str(value))[:128] or "unknown"


# --------------------------------------------------------------------------- hook
def extract_verdict(msg):
    m = VERDICT_RE.search(msg or "")
    return m.group(2).lower() if m else None


def write_receipt(root, rec):
    """One file per event: an append to a shared file is not atomic across processes on
    Windows, and parallel reviewers stop at the same moment."""
    d = receipts_dir(root) / safe_name(rec["session_id"])
    d.mkdir(parents=True, exist_ok=True)
    name = "%d-%d-%s.json" % (int(rec["t"] * 1000), os.getpid(), rec["event"])
    tmp = d / ("." + name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(rec) + "\n")
    os.replace(str(tmp), str(d / name))


def prune(root, keep):
    cutoff = time.time() - RETAIN_DAYS * 86400
    try:
        entries = list(os.scandir(str(receipts_dir(root))))
    except OSError:
        return
    for e in entries:
        if e.name == keep:
            continue
        try:
            if e.stat().st_mtime >= cutoff:
                continue
            if e.is_dir():
                shutil.rmtree(e.path, ignore_errors=True)
            else:
                os.remove(e.path)
        except OSError:
            pass


def hook():
    """Runs in EVERY Claude Code session of every project: stay silent (SessionStart stdout
    would land in the model's context), cheap, and never fail the turn."""
    try:
        raw = sys.stdin.buffer.read().decode("utf-8", "replace")
        data = json.loads(raw) if raw.strip() else {}
        if not isinstance(data, dict):
            return 0
        ev = data.get("hook_event_name")
        if ev not in HOOK_EVENTS:
            return 0
        cwd = None
        for cand in (os.environ.get("CLAUDE_PROJECT_DIR"), data.get("cwd")):
            if isinstance(cand, str) and cand and os.path.isdir(cand):
                cwd = cand
                break
        root = backlog_root(cwd)
        if root is None:
            return 0
        sid = str(data.get("session_id") or "unknown")
        rec = {"t": round(time.time(), 3), "event": ev, "session_id": sid}
        if ev == "SessionStart":
            rec["source"] = data.get("source")
        else:
            rec["agent_id"] = data.get("agent_id")
            rec["agent_type"] = data.get("agent_type")
            if ev == "SubagentStop":
                msg = data.get("last_assistant_message") or ""
                if not isinstance(msg, str):
                    msg = json.dumps(msg)
                rec["verdict"] = extract_verdict(msg)
                rec["message_sha"] = hashlib.sha256(msg.encode("utf-8", "replace")).hexdigest()[:16]
        write_receipt(root, rec)
        if ev == "SessionStart":
            prune(root, safe_name(sid))
    except Exception:            # noqa: BLE001 — a receipt failure must never break the turn
        pass                     # (verify reports the hooks as not active instead)
    return 0


# --------------------------------------------------------------------------- receipts
def load_receipts(root, session=None, since=None):
    d = receipts_dir(root)
    if session:
        dirs = [d / safe_name(session)]
    else:
        try:
            dirs = sorted(p for p in d.iterdir() if p.is_dir()) if d.is_dir() else []
        except OSError:
            dirs = []
    recs = []
    for sd in dirs:
        try:
            files = sorted(sd.glob("*.json"))
        except OSError:
            continue
        for f in files:
            try:
                r = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(r, dict):
                continue
            if session and r.get("session_id") != session:
                continue
            if since is not None and _num(r.get("t")) < since:
                continue
            recs.append(r)
    recs.sort(key=lambda r: _num(r.get("t")))
    return recs


def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def parse_iso(value):
    try:
        return datetime.strptime(str(value), "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc).timestamp()
    except (TypeError, ValueError):
        return None


def log_session_id(log):
    """Session id of a loop iteration log (Claude stream-json): the last line carrying one."""
    sid = None
    if not log:
        return None
    try:
        with open(log, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if '"session_id"' not in line:
                    continue
                try:
                    v = json.loads(line).get("session_id")
                except (ValueError, AttributeError):
                    continue
                sid = v or sid
    except OSError:
        return None
    return sid


def task_info(task, cwd=None):
    """`backlog-ops.py receipts <NNN>`: when the current attempt started, and for each
    reused gate the attempt that really ran it. {} when it cannot answer."""
    ops = Path(__file__).resolve().parent / "backlog-ops.py"
    try:
        r = subprocess.run([sys.executable, str(ops), "receipts", str(task)], cwd=cwd,
                           capture_output=True, text=True, timeout=OPS_TIMEOUT_S)
        info = json.loads(r.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}
    return info if isinstance(info, dict) and info.get("ok") else {}


# --------------------------------------------------------------------------- provider
def _base(cmd):
    name = re.split(r"[\\/]", (cmd or "").strip().strip('"'))[-1].lower()
    return name[:-4] if name.endswith(".exe") else name


def _agent_of(name, args=""):
    m = AGENT_NAME_RE.match(name or "")
    if m:
        return m.group(1)
    if name in ("node", "bun", "deno") and args:
        m = AGENT_ARG_RE.search(args)
        if m:
            return m.group(1).lower().split("-")[0]
    return None


def _posix_table():
    env = dict(os.environ, LC_ALL="C")
    meta = subprocess.run(["ps", "-Ao", "pid=,ppid=,comm="], capture_output=True, text=True,
                          errors="replace", env=env, timeout=30)
    args = subprocess.run(["ps", "-Ao", "pid=,args="], capture_output=True, text=True,
                          errors="replace", env=env, timeout=30)
    table = {}
    for line in meta.stdout.splitlines():
        parts = line.split(None, 2)
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            table[int(parts[0])] = [int(parts[1]), _base(parts[2] if len(parts) > 2 else ""), ""]
    for line in args.stdout.splitlines():
        parts = line.strip().split(None, 1)
        if parts and parts[0].isdigit() and int(parts[0]) in table:
            table[int(parts[0])][2] = parts[1] if len(parts) > 1 else ""
    return table


def _windows_table():
    """pid -> [ppid, exe name, ""] from a toolhelp snapshot (no command lines)."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)          # TH32CS_SNAPPROCESS
    if not snap or snap == wintypes.HANDLE(-1).value:
        raise OSError(ctypes.get_last_error(), "CreateToolhelp32Snapshot failed")
    table = {}
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        ok = k32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            table[int(entry.th32ProcessID)] = [int(entry.th32ParentProcessID), _base(entry.szExeFile), ""]
            ok = k32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k32.CloseHandle(snap)
    return table


def ancestor_agent(table=None, pid=None):
    """The nearest claude / codex / gemini process above this one, or None. Nearest wins:
    a Codex run started from inside a Claude Code session is Codex."""
    try:
        if table is None:
            table = _windows_table() if os.name == "nt" else _posix_table()
    except Exception:            # noqa: BLE001 — no process table: fall back to env markers
        return None
    start = os.getpid() if pid is None else pid
    cur, seen = table.get(start, [None])[0], {start}
    while cur in table and cur not in seen and len(seen) < 64:
        seen.add(cur)
        ppid, name, args = table[cur]
        agent = _agent_of(name, args)
        if agent:
            return agent
        cur = ppid
    return None


def env_provider(env):
    found = set()
    if env.get("CLAUDECODE") == "1" or env.get("CLAUDE_CODE_SESSION_ID"):
        found.add("claude")
    if any(env.get(k) for k in ("CODEX_THREAD_ID", "CODEX_SESSION_ID", "CODEX_SANDBOX",
                                "CODEX_SANDBOX_NETWORK_DISABLED")):
        found.add("codex")
    if env.get("GEMINI_CLI"):
        found.add("gemini")
    return found.pop() if len(found) == 1 else None


def detect_provider(env=None, table=None):
    env = os.environ if env is None else env
    forced = (env.get(PROVIDER_ENV) or "").strip().lower()
    if forced in AGENT_NAMES:
        return forced, "env:" + PROVIDER_ENV
    agent = ancestor_agent(table)
    if agent:
        return agent, "ancestor"
    marker = env_provider(env)
    if marker:
        return marker, "env-marker"
    return None, "unknown"


# --------------------------------------------------------------------------- verify
def hooks_configured(cwd=None):
    """True when a Claude Code settings file this checkout loads runs `gate-receipts.py hook`
    on SubagentStop."""
    roots = []
    for cand in (git(["rev-parse", "--show-toplevel"], cwd), os.environ.get("CLAUDE_PROJECT_DIR")):
        if cand and Path(cand) not in roots:
            roots.append(Path(cand))
    files = [r / ".claude" / n for r in roots for n in ("settings.json", "settings.local.json")]
    files.append(Path.home() / ".claude" / "settings.json")
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        hooks = data.get("hooks") if isinstance(data, dict) else None
        groups = hooks.get("SubagentStop") if isinstance(hooks, dict) else None
        for g in groups if isinstance(groups, list) else []:
            for e in (g.get("hooks") or []) if isinstance(g, dict) else []:
                cmd = str(e.get("command", "")) if isinstance(e, dict) else ""
                if HOOK_SCRIPT in cmd and " hook" in cmd:
                    return True
    return False


def _stops(recs, name):
    return [r for r in recs if r.get("event") == "SubagentStop" and r.get("agent_type") == name]


def verify(tier, gates=None, task=None, no_diff=False, session=None, since=None,
           provider="auto", cwd=None, env=None):
    env = os.environ if env is None else env
    tier = (tier or "").strip().upper()
    required = list(NO_DIFF_GATES) if no_diff else list(REQUIRED_GATES.get(tier, []))
    for g in gates or []:
        g = g.strip()
        if g and g not in required:
            required.append(g)
    res = {"ok": True, "tier": tier, "required": required, "missing": [], "receipts": []}
    if not required:
        return res, 0
    if provider in (None, "", "auto"):
        prov, source = detect_provider(env)
    else:
        prov, source = provider, "argument"
    res.update(provider=prov, provider_source=source)
    if prov != "claude":
        res.update(enforced=False,
                   note="receipts are written by Claude Code hooks only; this session is "
                        + ("%s" % prov if prov else "not identified as Claude Code")
                        + ", so receipts are not checked: its gates count as they always did")
        return res, 0
    res["enforced"] = True
    session = session or env.get("CLAUDE_CODE_SESSION_ID") or None
    res["session"] = session
    root = backlog_root(cwd)
    own = load_receipts(root, session) if (root is not None and session) else []
    reason = None
    if root is None:
        reason = "this checkout has no backlog, so no receipt is ever written"
    elif not session:
        reason = "no session id (this Claude Code version does not set CLAUDE_CODE_SESSION_ID)"
    elif not any(r.get("event") == "SessionStart" for r in own):
        reason = ("they are configured but did not run in this session (it started before they "
                  "were added, or the hook command found no Python)" if hooks_configured(cwd) else
                  "they are not in .claude/settings.json (a settings.json that predates them)")
    elif any(r.get("event") in ("SubagentStart", "SubagentStop") and not r.get("agent_type")
             for r in own):
        reason = "the subagent events carry no agent type (this Claude Code version does not report it)"
    if reason:
        res.update(ok=False, legacy=True, error="RECEIPT_HOOKS_INACTIVE", reason=reason,
                   unverified=required,
                   hint="receipt hooks inactive: " + reason + ". They ship in .claude/settings.json "
                        "(SessionStart / SubagentStart / SubagentStop -> gate-receipts.py hook): "
                        "/update-ai brings them (a pinned settings.json needs those three entries "
                        "merged by hand); they take effect from the next session")
        return res, EXIT_HOOKS

    info = task_info(task, cwd) if task else {}
    if since is None:
        started = parse_iso((info.get("attempt") or {}).get("started_at"))
        if started is not None:
            since = started - SINCE_SLACK_S
    res["since"] = since
    current = [r for r in own if since is None or _num(r.get("t")) >= since]
    gate_info = info.get("gates") or {}
    missing = []
    for name in required:
        cands, reused = _stops(current, name), None
        if not cands:
            g = gate_info.get(GATE_STEP.get(name, ""))
            if isinstance(g, dict) and g.get("reused"):
                src = g.get("session") or log_session_id(g.get("log"))
                if src:
                    src_start = parse_iso(g.get("started_at"))
                    src_since = None if src_start is None else src_start - SINCE_SLACK_S
                    cands = _stops(load_receipts(root, src, src_since), name)
                    reused = {"step": GATE_STEP[name], "source_attempt": g.get("source_attempt"),
                              "session": src}
        if not cands:
            missing.append(name)
            continue
        last = cands[-1]
        entry = {k: last.get(k) for k in ("agent_type", "agent_id", "verdict", "session_id", "t")}
        if reused:
            entry["reused"] = reused
        res["receipts"].append(entry)
    res.update(ok=not missing, missing=missing)
    if missing:
        res["hint"] = ("no receipt for: " + ", ".join(missing) + " in this attempt - spawn that gate "
                       "now (a gate counts only when its subagent really ran); still missing after "
                       "that -> REVIEW_BLOCKED")
        return res, EXIT_MISSING
    return res, 0


# --------------------------------------------------------------------------- cli
def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["hook"]:
        return hook()
    ap = argparse.ArgumentParser(prog="gate-receipts.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    sub.required = True
    sub.add_parser("hook")
    p = sub.add_parser("receipts")
    p.add_argument("--session")
    p.add_argument("--since", type=float)
    p = sub.add_parser("verify")
    p.add_argument("--tier", required=True, type=str.upper, choices=sorted(REQUIRED_GATES))
    p.add_argument("--gates", default="", help="comma-separated conditional reviewers spawned")
    p.add_argument("--task", help="NNN: count this attempt's receipts (+ the reused gates' ones)")
    p.add_argument("--no-diff", action="store_true",
                   help="closed as already satisfied: only the qa-verifier is required")
    p.add_argument("--session")
    p.add_argument("--since", type=float)
    p.add_argument("--provider", default="auto", choices=["auto", *AGENT_NAMES])
    a = ap.parse_args(argv)
    if a.cmd == "receipts":
        root = backlog_root()
        print(json.dumps(load_receipts(root, a.session, a.since) if root else []))
        return 0
    try:
        res, rc = verify(a.tier, a.gates.split(","), a.task, a.no_diff, a.session, a.since, a.provider)
    except Exception as e:       # noqa: BLE001 — a broken check falls back to the legacy rule, never a block
        res, rc = {"ok": False, "legacy": True, "error": "RECEIPT_CHECK_FAILED",
                   "reason": "%s: %s" % (e.__class__.__name__, e),
                   "hint": "the receipt check itself failed: apply the legacy rule (STEP 8.0)"}, EXIT_HOOKS
    print(json.dumps(res))
    return rc


if __name__ == "__main__":
    sys.exit(main())
