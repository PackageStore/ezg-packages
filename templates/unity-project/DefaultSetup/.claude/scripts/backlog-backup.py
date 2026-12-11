#!/usr/bin/env python3
"""backlog-backup -- off-machine copy of this clone's backlog, one branch per developer.

WHY THIS EXISTS
---------------
The backlog lives in `$(git rev-parse --git-common-dir)/backlog/` (see backlog-ops.py): per-developer
bookkeeping that is never committed, so two developers never conflict on BACKLOG.md or on NNN numbers.
The price is that it exists on one disk only. A dead machine or a deleted clone loses every planned
task spec, the queue order and the DONE summaries, and a TechSpec alone does not rebuild them.

This script pushes a snapshot of that folder to a branch of its own, `backlog/<dev>` on the project's
remote. The commit is built through a private index file (`<git-common-dir>/backlog-backup/index`) with
the backlog folder as its work tree, so the checkout, the real index, HEAD and every code branch stay
untouched. Each developer pushes only their own branch and nothing is ever merged or checked out: the
per-developer isolation that moved the backlog out of the tree is kept. Every worktree of the clone (the
loop's worktree mode, a `/fix-bug --watch` bot worktree) shares the common dir, so all of them back up
the one backlog, through one state file and one lock.

WHAT IS IN A SNAPSHOT
---------------------
The whole folder except what is machine-local: `runs/` (loop lease, task claims + journal, the backlog
mutex, the park scratch index), `state` (the loop's PAUSED / EDITOR_REQUIRED marker), `*.tmp` left by an
interrupted atomic write, and Finder's `.DS_Store`. Partial work of a parked task lives in
`refs/backlog/parked/<NNN>`, not in the folder, and is not part of the backup. A backlog that holds no
task yet (the BACKLOG.md skeleton bootstrap creates) is never pushed: no branch for a developer who never
queued anything, and never an empty snapshot on top of a real one.

WHEN IT RUNS
------------
A Stop hook in `.claude/settings.json` (shipped with the base settings; `/update-ai` merges it into a
project) runs `hook` at the end of every Claude Code turn -- dev sessions, `/fix-bug --watch` sessions,
every headless loop iteration. It compares the folder's git tree with the last one pushed: unchanged ->
done in a fraction of a second; changed -> commit + push. One comparison covers every stage of a task --
planning/ before /add-to-backlog, todo/ + BACKLOG.md after it, in-progress/ and done/ while /run-backlog
works -- so no backlog skill or script has to call this one. Codex/Gemini loop runs fire no Claude hook:
their changes go out at the next Claude turn, or with `push`.

The hook never blocks or fails a turn. It always exits 0; nothing it runs can prompt (no terminal, no
askpass, ssh in batch mode, no commit signing, no pre-push hooks); its network calls share a time budget
below the hook timeout; after a failure it waits before trying again (RETRY_AFTER_S, doubling with
every further failure up to MAX_RETRY_AFTER_S). No remote is a
supported mode: the hook then does nothing at all and `status` says so. A failure (no access, a branch
that holds someone else's backlog) is recorded in `<git-common-dir>/backlog-backup/state.json` and shown
once as a system message.

The push carries `-o ci.skip`: the snapshot holds no CI config, but a project with an external CI config
path or Auto DevOps would otherwise run a pipeline for every snapshot. A server that does not take push
options gets the same push again without it (remembered per remote URL).

COMMANDS
--------
  hook                         Stop-hook entry (reads stdin, prints at most a systemMessage, exits 0).
  push                         Snapshot + push now (before reinstalling a machine, after a manual edit,
                               after a Codex/Gemini loop run).
  status [--json]              Branch, remote, last push, pending changes, last error, hook state.
  list                         backlog/* branches on the remote + the history of yours.
  restore [--name N] [--commit C] [--force]
                               Write a snapshot into the backlog folder (fresh clone, new machine,
                               handover of a colleague's queue with --name). Refuses while a loop or a
                               session holds the backlog, and refuses a backlog that already holds tasks
                               unless --force, which first moves it to <git-common-dir>/backlog.before-restore-<time>/.
  install [--check] [--offline]
                               The hook ships in the base `.claude/settings.json` and is found by its
                               marker (the script name in a Stop hook command). --check only reports
                               (exit 1 = no hook) -- bootstrap runs this one and never writes settings.
                               Without --check the hook is added when it is missing (a project whose
                               settings.json does not carry it, e.g. a pinned one); an existing entry is
                               never rewritten. Both print a restore hint when the local backlog holds no
                               task and the remote has your branch (--offline skips that lookup).
  uninstall                    Remove the hook from `.claude/settings.json` -- for the whole team. One
                               clone opts out with `git config backlog.backup false` instead.

CONFIG (git config, all optional)
---------------------------------
  backlog.backupName     branch suffix; default: slug of user.name, else of user.email's local part
  backlog.backupRemote   remote; default origin (a missing default remote is silent, a missing
                         configured one is reported)
  backlog.backup false   turns hook and push off for this clone (env BACKLOG_BACKUP=0 does too)

EXIT CODES
----------
  0  ok / nothing to do      1  error      2  refused (branch owned elsewhere, non-empty backlog, busy)
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

SCRIPT = Path(__file__).resolve()
# The hook is recognised by this marker anywhere in a Stop hook's command, whatever its exact wording.
HOOK_MARK = "backlog-backup.py"
# Same shape as the other hooks of the base settings.json. `py` last: on a Windows box with only the
# python.org launcher, `python3` / `python` are the Microsoft Store stubs, which exist but run nothing.
HOOK_COMMAND = ('python3 "$CLAUDE_PROJECT_DIR/.claude/scripts/backlog-backup.py" hook 2>/dev/null'
                ' || python "$CLAUDE_PROJECT_DIR/.claude/scripts/backlog-backup.py" hook 2>/dev/null'
                ' || py "$CLAUDE_PROJECT_DIR/.claude/scripts/backlog-backup.py" hook 2>/dev/null'
                ' || true')
# Synchronous on purpose: an async hook is killed when a headless `claude -p` run (the backlog loop)
# exits right after its last turn, and the loop's last change would wait for the next session.
HOOK_TIMEOUT = 60
HOOK_BUDGET_S = 45      # every network call of one hook run fits in this, well below HOOK_TIMEOUT
MIN_NET_S = 3           # less budget than this left -> do not start another network call
NET_TIMEOUT = 30        # per network call
RETRY_AFTER_S = 300     # after a failure the hook waits this long before trying again ...
MAX_RETRY_AFTER_S = 3600   # ... doubled per consecutive failure, up to this
LOCK_STALE_S = 180
BRANCH_PREFIX = "backlog/"
TRAILER_HOST = "Backlog-Host"
TRAILER_CLONE = "Backlog-Clone"
STAGES = ("planning", "todo", "in-progress", "done")
QUEUE_STAGES = ("todo", "in-progress", "done")
# Machine-local parts of the folder (see the docstring). Changing this list changes what an existing
# private index holds only for new paths: rename the index file (Ctx.index) along with it.
EXCLUDE_SPECS = (":(exclude)runs", ":(exclude)state",
                 ":(exclude,glob)**/*.tmp", ":(exclude,glob)**/.DS_Store")
# Private-index git calls: byte-exact content (no CRLF folding, so a restore gives back exactly what
# backlog-ops wrote), and none of the repo's index accelerators -- an fsmonitor daemon or a split index
# set up for the code checkout must not be started / shared for the backlog folder.
SNAPSHOT_CFG = ("-c", "core.autocrlf=false", "-c", "core.safecrlf=false", "-c", "core.fsmonitor=",
                "-c", "core.untrackedCache=false", "-c", "core.splitIndex=false")
# Inherited git location variables would point our calls at another repository or index.
GIT_LOCATION_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_PREFIX",
                     "GIT_NAMESPACE")
GIT_IDENTITY_VARS = ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_AUTHOR_DATE",
                     "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL", "GIT_COMMITTER_DATE")
TASK_BULLET_RE = re.compile(r"^- \[(?:HIGH|MEDIUM|LOW)\]", re.MULTILINE)
URL_CREDENTIALS_RE = re.compile(r"(://)[^/@\s]+@")


class Refused(Exception):
    """A decision the developer has to make (exit 2)."""


class Failed(Exception):
    """Something did not work (exit 1)."""


class Busy(Failed):
    """backlog-ops is in the middle of a transition: the hook skips this turn, a command reports it."""


# ───────────────────────────── processes ─────────────────────────────

def git_env(extra: dict | None = None) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in GIT_LOCATION_VARS}
    # Nothing may wait for an answer: the hook has no one to give it. No terminal prompt, no askpass
    # program (an IDE terminal exports its own GIT_ASKPASS, which would pop a dialog), no credential
    # manager dialog, no ssh passphrase prompt. English messages: some outcomes are told apart by text.
    env.update({"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_ASKPASS": "",
                "SSH_ASKPASS_REQUIRE": "never", "LC_ALL": "C", "LANGUAGE": "C"})
    if extra:
        env.update(extra)
    return env


def kill_tree(proc: subprocess.Popen) -> None:
    """A timed-out git leaves helpers behind (ssh, git-remote-https) that hold its pipes open."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True,
                           timeout=10, creationflags=0x08000000)
        else:
            os.killpg(proc.pid, signal.SIGKILL)   # its own session: the whole group goes
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        proc.kill()
    except OSError:
        pass


def run(args: list, *, cwd: Path, env: dict | None = None, timeout: float | None = None,
        check: bool = True, input_text: str | None = None, base_env: dict | None = None
        ) -> subprocess.CompletedProcess:
    full_env = dict(base_env) if base_env is not None else git_env()
    if env:
        full_env.update(env)
    kwargs: dict = {}
    if os.name == "nt":
        kwargs["creationflags"] = 0x08000000   # CREATE_NO_WINDOW: no console flashing up per git call
    else:
        kwargs["start_new_session"] = True     # no controlling terminal: nothing can prompt on it
    try:
        proc = subprocess.Popen([str(a) for a in args], cwd=str(cwd), env=full_env,
                                stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kwargs)
    except FileNotFoundError:
        raise Failed(f"{args[0]} not found on PATH")
    except OSError as exc:
        raise Failed(f"cannot run {args[0]}: {exc}")
    data = input_text.encode("utf-8") if input_text is not None else None
    try:
        out, err = proc.communicate(input=data, timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        try:
            proc.communicate(timeout=5)
        except (subprocess.SubprocessError, OSError, ValueError):
            pass
        raise Failed(f"`{' '.join(str(a) for a in args[:3])}` timed out after {timeout:.0f}s")
    result = subprocess.CompletedProcess(args, proc.returncode, out.decode("utf-8", "replace"),
                                         err.decode("utf-8", "replace"))
    if check and result.returncode != 0:
        raise Failed(f"`{' '.join(str(a) for a in args[:4])}` failed: {last_line(result)}")
    return result


def last_line(proc: subprocess.CompletedProcess) -> str:
    lines = [ln.strip() for ln in (proc.stderr or proc.stdout or "").splitlines() if ln.strip()]
    return redact(lines[-1]) if lines else f"exit {proc.returncode}"


def redact(text: str) -> str:
    return URL_CREDENTIALS_RE.sub(r"\1***@", text)


def slug(raw: str) -> str:
    text = (raw or "").replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()
    text = re.sub(r"[^a-z0-9._-]+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-.")
    return text[:60].rstrip("-.")


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def excluded_name(name: str) -> bool:
    return name == ".DS_Store" or name.endswith(".tmp")


class Ctx:
    """Where everything is, resolved once per run."""

    def __init__(self, repo: Path | None = None):
        start = (repo or SCRIPT.parents[2]).resolve()
        if not start.is_dir():
            raise Failed(f"not a directory: {start}")
        proc = run(["git", "rev-parse", "--show-toplevel", "--git-common-dir"], cwd=start, check=False)
        lines = proc.stdout.strip().splitlines()
        if proc.returncode != 0 or len(lines) < 2:
            raise Failed(f"not a git work tree: {start}")
        self.root = Path(lines[0])
        common_path = Path(lines[1])
        # Older git prints the common dir relative to the cwd, newer git absolute.
        self.common = (common_path if common_path.is_absolute() else start / common_path).resolve()
        self.backlog = self.common / "backlog"
        self.state_dir = self.common / "backlog-backup"
        self.index = self.state_dir / "index"
        self.state_file = self.state_dir / "state.json"
        self.lock_file = self.state_dir / "lock"
        self.settings = self.root / ".claude" / "settings.json"
        self.local_settings = self.root / ".claude" / "settings.local.json"
        self.deadline: float | None = None   # the hook's network budget (monotonic clock)
        self._config: dict | None = None
        self._dev: str | None = None
        self._env: dict | None = None

    # -- config ---------------------------------------------------------------
    def config(self, key: str) -> str:
        if self._config is None:
            proc = run(["git", "config", "--get-regexp", r"^(backlog|user)\.|^core\.sshcommand$"],
                       cwd=self.root, check=False, base_env=git_env())
            self._config = {}
            for line in proc.stdout.splitlines():
                k, _, v = line.partition(" ")
                self._config[k.lower()] = v.strip()   # system -> global -> local: the last one wins
        return self._config.get(key.lower(), "")

    def env(self) -> dict:
        """Environment of every git call: git_env() + ssh in batch mode unless ssh is configured."""
        if self._env is None:
            extra = {}
            if not (os.environ.get("GIT_SSH_COMMAND") or os.environ.get("GIT_SSH")
                    or self.config("core.sshCommand")):
                extra["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes -o ConnectTimeout=15"
            self._env = git_env(extra)
        return self._env

    def run(self, args: list, **kw) -> subprocess.CompletedProcess:
        kw.setdefault("cwd", self.root)
        return run(args, base_env=self.env(), **kw)

    def git(self, *args: str, env: dict | None = None, timeout: float | None = None) -> str:
        return self.run(["git", *args], env=env, timeout=timeout).stdout.strip()

    def disabled(self) -> bool:
        if os.environ.get("BACKLOG_BACKUP", "").strip().lower() in ("0", "false", "off", "no"):
            return True
        return self.config("backlog.backup").strip().lower() in ("false", "0", "off", "no")

    def dev_name(self) -> str:
        if self._dev:
            return self._dev
        email_local = self.config("user.email").split("@")[0]
        for raw in (self.config("backlog.backupName"), self.config("user.name"), email_local,
                    socket.gethostname()):
            name = slug(raw)
            if name and self.run(["git", "check-ref-format", f"refs/heads/{BRANCH_PREFIX}{name}"],
                                 check=False).returncode == 0:
                self._dev = name
                return name
        raise Failed("no usable branch name: set one with `git config backlog.backupName <name>`")

    def my_email(self) -> str:
        """The author e-mail of this clone's snapshots (make_commit falls back the same way)."""
        return self.config("user.email") or f"{self.dev_name()}@backlog-backup.invalid"

    def remote(self) -> str:
        return self.config("backlog.backupRemote") or "origin"

    def remote_url(self, remote: str) -> str:
        """The remote's URL, "" when there is no such remote."""
        proc = self.run(["git", "remote", "get-url", remote], check=False)
        return proc.stdout.strip() if proc.returncode == 0 else ""

    def net_timeout(self) -> float:
        if self.deadline is None:
            return NET_TIMEOUT
        left = self.deadline - time.monotonic()
        if left < MIN_NET_S:
            raise Failed("the remote is too slow for the end of a turn; the next turn tries again")
        return min(NET_TIMEOUT, left)

    def time_left(self) -> float:
        return float("inf") if self.deadline is None else self.deadline - time.monotonic()

    def clone_id(self) -> str:
        return hashlib.sha1(str(self.common).lower().encode("utf-8")).hexdigest()[:12]

    # -- snapshot -------------------------------------------------------------
    def snapshot_env(self, index: Path | None = None) -> dict:
        return {"GIT_DIR": str(self.common), "GIT_WORK_TREE": str(self.backlog),
                "GIT_INDEX_FILE": str(index or self.index)}

    def snapshot_tree(self) -> str:
        """The backlog folder (minus the machine-local parts) as a git tree, written to the object store.
        Callers hold the Lock, so an index.lock found here was left by a killed run."""
        self.state_dir.mkdir(parents=True, exist_ok=True)
        with OpsMutex(self.backlog / "runs" / ".mutex", wait_s=2 if self.deadline is not None else 15):
            return self._snapshot_tree()

    def _snapshot_tree(self) -> str:
        env = self.snapshot_env()
        for attempt in range(2):
            try:
                self.index.with_name(self.index.name + ".lock").unlink()
            except OSError:
                pass
            try:
                self.run(["git", *SNAPSHOT_CFG, "add", "-A", "--", ".", *EXCLUDE_SPECS],
                         cwd=self.backlog, env=env)
                return self.run(["git", *SNAPSHOT_CFG, "write-tree"], cwd=self.backlog, env=env).stdout.strip()
            except Failed:
                if attempt:
                    raise
                # gc does not know this index: a blob it lists that was never pushed can be pruned after
                # a while, and write-tree then refuses. Start the index over (every file hashed again).
                try:
                    self.index.unlink()
                except OSError:
                    pass
        raise Failed("unreachable")

    def holds_tasks(self) -> bool:
        """True when the folder holds a task: a file in a stage folder, or a task bullet in BACKLOG.md.
        The BACKLOG.md skeleton, `runs/` and the loop's `state` marker alone are not worth keeping."""
        for stage in STAGES:
            folder = self.backlog / stage
            if folder.is_dir():
                for path in folder.rglob("*"):
                    if path.is_file() and not excluded_name(path.name):
                        return True
        try:
            text = (self.backlog / "BACKLOG.md").read_text(encoding="utf-8", errors="replace")
        except OSError:
            return False
        return bool(TASK_BULLET_RE.search(text))

    def tree_files(self, tree: str) -> list:
        out = self.git("ls-tree", "-r", "-z", "--name-only", tree)
        return [n for n in out.split("\0") if n]

    def counts(self, tree: str) -> dict:
        counts = {stage: 0 for stage in STAGES}
        for name in self.tree_files(tree):
            top = name.split("/", 1)[0]
            if top in counts and "/" in name:
                counts[top] += 1
        return counts

    def queue_tasks(self, tree: str) -> set:
        """Task file names of the queue (todo / in-progress / done), whatever stage they are in."""
        return {name.rsplit("/", 1)[-1] for name in self.tree_files(tree)
                if name.split("/", 1)[0] in QUEUE_STAGES and "/" in name}

    # -- state ----------------------------------------------------------------
    def load_state(self) -> dict:
        try:
            data = json.loads(self.state_file.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def save_state(self, state: dict) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.state_file.with_name(f".state.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, self.state_file)

    def commit_exists(self, sha: str | None) -> bool:
        if not sha:
            return False
        return self.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], check=False).returncode == 0


class OpsMutex:
    """backlog-ops.py's own lock (runs/.mutex: flock on POSIX, msvcrt.locking on Windows), held while the
    folder is read, so a snapshot never catches a transition half done (task moved, index not yet
    rewritten). Held for the few milliseconds of `git add`; like backlog-ops, never deletes the file."""

    def __init__(self, path: Path, wait_s: float):
        self.path, self.wait_s, self.fd = path, wait_s, None

    def __enter__(self) -> "OpsMutex":
        if not self.path.parent.is_dir():
            return self   # no runs/ yet: no backlog-ops call has ever run, nothing to wait for
        try:
            self.fd = os.open(str(self.path), os.O_RDWR | os.O_CREAT, 0o644)
        except OSError:
            return self
        deadline = time.monotonic() + self.wait_s
        while True:
            try:
                self._lock(True)
                return self
            except OSError:
                if time.monotonic() >= deadline:
                    os.close(self.fd)
                    self.fd = None
                    raise Busy(f"a backlog-ops.py transition holds {self.path}; try again in a moment")
                time.sleep(0.05)

    def _lock(self, on: bool) -> None:
        if os.name == "nt":
            import msvcrt
            os.lseek(self.fd, 0, os.SEEK_SET)
            msvcrt.locking(self.fd, msvcrt.LK_NBLCK if on else msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(self.fd, (fcntl.LOCK_EX | fcntl.LOCK_NB) if on else fcntl.LOCK_UN)

    def __exit__(self, *exc) -> None:
        if self.fd is not None:
            try:
                self._lock(False)
            except OSError:
                pass
            os.close(self.fd)
            self.fd = None


class Lock:
    """One snapshot/push at a time per clone (parallel sessions end their turns together)."""

    def __init__(self, path: Path, wait_s: float):
        self.path, self.wait_s, self.held = path, wait_s, False

    def __enter__(self) -> "Lock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + self.wait_s
        while True:
            try:
                fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                with os.fdopen(fd, "w") as f:
                    f.write(f"{os.getpid()} {now_iso()}\n")
                self.held = True
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > LOCK_STALE_S:
                        self.path.unlink()
                        continue
                except OSError:
                    continue
                if time.monotonic() >= deadline:
                    return self
                time.sleep(0.25)

    def __exit__(self, *exc) -> None:
        if self.held:
            try:
                self.path.unlink()
            except OSError:
                pass


# ───────────────────────────── push ─────────────────────────────

def make_commit(ctx: Ctx, tree: str, parent: str | None) -> str:
    counts = ctx.counts(tree)
    summary = ", ".join(f"{n} {stage}" for stage, n in counts.items())
    message = (f"backlog snapshot: {summary}\n\n"
               f"{TRAILER_HOST}: {socket.gethostname()}\n{TRAILER_CLONE}: {ctx.clone_id()}\n")
    # The identity is always the clone's git config (an exported GIT_AUTHOR_* of some tool would make the
    # developer's own branch look like someone else's). A clone without one still gets its backup.
    env = {k: v for k, v in ctx.env().items() if k not in GIT_IDENTITY_VARS}
    if not ctx.config("user.name"):
        env.update(GIT_AUTHOR_NAME=ctx.dev_name(), GIT_COMMITTER_NAME=ctx.dev_name())
    if not ctx.config("user.email"):
        env.update(GIT_AUTHOR_EMAIL=ctx.my_email(), GIT_COMMITTER_EMAIL=ctx.my_email())
    args = ["git", "commit-tree", "--no-gpg-sign", tree]   # a signing setup could ask for a passphrase
    if parent:
        args += ["-p", parent]
    args += ["-F", "-"]
    return run(args, cwd=ctx.root, base_env=env, input_text=message).stdout.strip()


def git_push(ctx: Ctx, remote: str, commit: str, ref: str, expect: str,
             push_options: bool) -> subprocess.CompletedProcess:
    # --no-verify: a pre-push hook (git-lfs, a project's release check) is meant for code pushes.
    args = ["git", "push", "--porcelain", "--no-verify", "--no-signed", f"--force-with-lease={ref}:{expect}"]
    if push_options:
        args += ["-o", "ci.skip"]
    return ctx.run(args + [remote, f"{commit}:{ref}"], timeout=ctx.net_timeout(), check=False)


def push_options_refused(proc: subprocess.CompletedProcess) -> bool:
    return "does not support push options" in f"{proc.stdout}\n{proc.stderr}".lower()


def lease_rejected(proc: subprocess.CompletedProcess) -> bool:
    text = f"{proc.stdout}\n{proc.stderr}".lower()
    return "stale info" in text or "fetch first" in text or "non-fast-forward" in text


def push_error(proc: subprocess.CompletedProcess) -> str:
    """The most telling line of a failed push: the server's reason, else git's last word."""
    for line in proc.stdout.splitlines():   # --porcelain: "!\t<src>:<dst>\t[remote rejected] (reason)"
        parts = line.split("\t")
        if line.startswith("!") and len(parts) >= 3:
            return redact(parts[2].strip())
    remote_lines = [ln[len("remote:"):].strip() for ln in proc.stderr.splitlines()
                    if ln.startswith("remote:") and ln[len("remote:"):].strip()]
    return redact(remote_lines[0]) if remote_lines else last_line(proc)


def fetch_branch(ctx: Ctx, remote: str, branch: str) -> str | None:
    """The remote tip of `branch` (also kept as refs/remotes/<remote>/<branch>), None when absent."""
    tracking = f"refs/remotes/{remote}/{branch}"
    # No auto-gc / maintenance from inside a hook, and FETCH_HEAD stays the developer's own.
    base = ["git", "-c", "gc.auto=0", "-c", "maintenance.auto=false", "fetch", "--no-tags", "--quiet"]
    tail = [remote, f"+refs/heads/{branch}:{tracking}"]
    proc = ctx.run(base + ["--no-write-fetch-head"] + tail, timeout=ctx.net_timeout(), check=False)
    if proc.returncode != 0 and "no-write-fetch-head" in proc.stderr:   # git older than 2.29
        proc = ctx.run(base + tail, timeout=ctx.net_timeout(), check=False)
    if proc.returncode != 0:
        if "couldn't find remote ref" in proc.stderr.lower():
            return None
        raise Failed(f"git fetch {remote} {branch}: {last_line(proc)}")
    return ctx.git("rev-parse", tracking)


def remote_has_branch(ctx: Ctx, remote: str, branch: str) -> bool:
    proc = ctx.run(["git", "ls-remote", "--heads", remote, f"refs/heads/{branch}"],
                   timeout=min(15.0, ctx.net_timeout()), check=False)
    return proc.returncode == 0 and bool(proc.stdout.strip())


def trailer(ctx: Ctx, commit: str, key: str) -> str:
    body = ctx.git("log", "-1", "--format=%B", commit)
    match = re.search(rf"^{re.escape(key)}:\s*(.+)$", body, re.MULTILINE)
    return match.group(1).strip() if match else ""


def push_snapshot(ctx: Ctx, tree: str | None = None) -> dict:
    """Snapshot + push. Returns {"action": unchanged|empty|pushed|adopted, ...}; raises Refused/Failed.
    The caller holds the Lock."""
    name, remote = ctx.dev_name(), ctx.remote()
    branch, ref = f"{BRANCH_PREFIX}{name}", f"refs/heads/{BRANCH_PREFIX}{name}"
    state = ctx.load_state()
    if state.get("name") != name or state.get("remote") != remote:
        state = {"name": name, "remote": remote, "announced": state.get("announced", False)}
    tree = tree or ctx.snapshot_tree()
    result = {"branch": branch, "remote": remote, "tree": tree}
    if tree == state.get("tree") and ctx.commit_exists(state.get("commit")):
        clear_error(state)
        ctx.save_state(state)
        return {**result, "action": "unchanged", "commit": state["commit"]}
    parent = state.get("commit") if ctx.commit_exists(state.get("commit")) else None
    if parent is None and not ctx.holds_tasks():
        return {**result, "action": "empty", "commit": None}   # nothing queued yet: no branch for it
    url = ctx.remote_url(remote)
    if not url:
        raise Failed(f"no '{remote}' remote: the backlog stays on this disk only "
                     f"(add the remote, or pick another one with `git config backlog.backupRemote <name>`)")
    push_options = state.get("no_push_options") != url

    for _attempt in range(3):
        commit = make_commit(ctx, tree, parent)
        proc = git_push(ctx, remote, commit, ref, parent or "", push_options)
        if proc.returncode != 0 and push_options and push_options_refused(proc):
            push_options = False   # not GitLab (or an old one): ci.skip means nothing there anyway
            state["no_push_options"] = url
            proc = git_push(ctx, remote, commit, ref, parent or "", push_options)
        if proc.returncode == 0:
            state.update(commit=commit, tree=tree, pushed_at=now_iso())
            clear_error(state)
            ctx.save_state(state)
            return {**result, "action": "pushed", "commit": commit}
        if not lease_rejected(proc):
            raise Failed(f"push to {remote} {branch} failed: {push_error(proc)} "
                         f"(no backup for this clone: git config backlog.backup false)")
        # The remote branch is not where this clone left it: whose is it?
        tip = fetch_branch(ctx, remote, branch)
        if tip is None:
            parent = None
            continue
        if ctx.git("rev-parse", f"{tip}^{{tree}}") == tree:
            state.update(commit=tip, tree=tree, pushed_at=now_iso())
            clear_error(state)
            ctx.save_state(state)
            return {**result, "action": "adopted", "commit": tip}
        owner = ctx.git("log", "-1", "--format=%ae", tip)
        when = ctx.git("log", "-1", "--format=%ci", tip)
        host = trailer(ctx, tip, TRAILER_HOST) or "?"
        if owner.lower() != ctx.my_email().lower():
            raise Refused(f"{remote}/{branch} holds the backlog of {owner} ({host}, {when}). Give this clone "
                          f"its own branch: git config backlog.backupName <your-name>")
        if trailer(ctx, tip, TRAILER_CLONE) == ctx.clone_id():
            # This clone's own chain, but its state file is gone. Continue on top of it -- unless the
            # folder lacks tasks the branch has: then this is a new clone at the same path, and pushing
            # would bury the real backlog under a near-empty one.
            missing = sorted(ctx.queue_tasks(tip) - ctx.queue_tasks(tree))
            if not missing:
                parent = tip
                continue
            raise Refused(f"{remote}/{branch} holds {len(missing)} task(s) this backlog lacks (e.g. {missing[0]}). "
                          f"Bring them back: python3 .claude/scripts/backlog-backup.py restore --force "
                          f"(the current folder is moved aside first)")
        raise Refused(f"{remote}/{branch} holds the backlog of another clone of yours ({host}, {when}). "
                      f"Either restore it here (backlog-backup.py restore --force replaces this clone's backlog), "
                      f"or back this clone up separately: git config backlog.backupName {name}-{slug(socket.gethostname())}")
    raise Failed(f"push to {remote} {branch}: the remote branch kept moving; try again")


def clear_error(state: dict) -> None:
    if state.get("error"):
        state["recovered"] = True
    for key in ("error", "error_at", "error_tree", "error_notified", "failures"):
        state.pop(key, None)


def record_error(ctx: Ctx, message: str, tree: str | None) -> dict:
    state = ctx.load_state()
    message = redact(message)
    if state.get("error") != message:
        state["error_notified"] = False
    state.update(error=message, error_at=time.time(), error_tree=tree,
                 failures=int(state.get("failures") or 0) + 1)
    ctx.save_state(state)
    return state


def retry_after(state: dict) -> float:
    """Seconds the hook waits after the last failure: a long outage (VPN down, remote gone) must not
    cost a network timeout at the end of a turn every few minutes."""
    failures = max(int(state.get("failures") or 1), 1)
    return min(RETRY_AFTER_S * 2 ** min(failures - 1, 10), MAX_RETRY_AFTER_S)


# ───────────────────────────── commands ─────────────────────────────

def cmd_hook(ctx: Ctx) -> int:
    try:
        if not sys.stdin.isatty():
            sys.stdin.read()
    except (OSError, ValueError):
        pass
    if ctx.disabled() or not ctx.backlog.is_dir():
        return 0
    if not ctx.config("backlog.backupRemote") and not ctx.remote_url(ctx.remote()):
        return 0   # no remote is a supported mode: nothing to do, nothing to say (`status` tells)
    ctx.deadline = time.monotonic() + HOOK_BUDGET_S
    notice = ""
    with Lock(ctx.lock_file, wait_s=0) as lock:
        if not lock.held:
            return 0   # another session is pushing right now; the next turn picks up anything newer
        state = ctx.load_state()
        if state.get("error") and time.time() - float(state.get("error_at") or 0) < retry_after(state):
            return 0   # failed a moment ago: do not pay a network timeout at the end of every turn
        if not state.get("commit") and not ctx.holds_tasks():
            # Nothing queued and nothing pushed from this clone yet. Once per clone: say so when the
            # remote already holds this developer's backlog (new machine, re-created clone).
            if not state.get("restore_hint_checked"):
                state["restore_hint_checked"] = True
                ctx.save_state(state)
                try:
                    branch = f"{BRANCH_PREFIX}{ctx.dev_name()}"
                    if remote_has_branch(ctx, ctx.remote(), branch):
                        notice = (f"This clone's backlog is empty, but {ctx.remote()}/{branch} holds a backed-up "
                                  f"one -- bring it back with: python3 .claude/scripts/backlog-backup.py restore")
                except Failed:
                    pass
            if notice:
                print(json.dumps({"systemMessage": notice}))
            return 0
        tree = None
        try:
            tree = ctx.snapshot_tree()
            pushed = res = None
            # Settle: another session may change the folder while this one pushes.
            for attempt in range(3):
                try:
                    res = push_snapshot(ctx, tree if attempt == 0 else None)
                except Busy:
                    break   # a transition is under way: the next turn takes it
                if res["action"] in ("unchanged", "empty"):
                    break
                pushed = res
                if ctx.time_left() < NET_TIMEOUT / 2:
                    break   # the next turn picks up anything newer
            state = ctx.load_state()
            recovered = state.pop("recovered", False)
            if pushed and not state.get("announced"):
                notice = (f"Backlog backed up to {pushed['remote']}/{pushed['branch']} (automatic after every "
                          f"turn; restore on a new machine: python3 .claude/scripts/backlog-backup.py restore).")
                state["announced"] = True
            elif recovered and res:
                notice = f"Backlog backup works again ({res['remote']}/{res['branch']})."
            ctx.save_state(state)
        except Busy:
            pass   # backlog-ops is mid-transition: nothing to report, the next turn snapshots again
        except (Refused, Failed) as exc:
            record_error(ctx, str(exc), tree)
        except Exception as exc:  # the hook must never break a turn
            record_error(ctx, f"{type(exc).__name__}: {exc}", tree)
        state = ctx.load_state()
        if state.get("error") and not state.get("error_notified"):
            notice = f"Backlog backup failed: {state['error']}"
            state["error_notified"] = True
            ctx.save_state(state)
    if notice:
        # ASCII JSON: a console code page must not turn a path with accents into a lost message.
        print(json.dumps({"systemMessage": notice}))
    return 0


def cmd_push(ctx: Ctx) -> int:
    if not ctx.backlog.is_dir():
        print(f"no backlog at {ctx.backlog} -- nothing to back up")
        return 0
    with Lock(ctx.lock_file, wait_s=60) as lock:
        if not lock.held:
            raise Failed(f"another backup holds {ctx.lock_file} -- try again in a minute")
        tree = None
        try:
            tree = ctx.snapshot_tree()
            res = push_snapshot(ctx, tree)
        except (Refused, Failed) as exc:
            record_error(ctx, str(exc), tree)
            raise
    if res["action"] == "empty":
        print(f"nothing to back up yet: {ctx.backlog} holds no task")
        return 0
    word = {"pushed": "pushed", "adopted": "already on the remote", "unchanged": "unchanged"}[res["action"]]
    print(f"{word}: {res['remote']}/{res['branch']} @ {res['commit'][:10]}")
    return 0


def cmd_status(ctx: Ctx, as_json: bool) -> int:
    state = ctx.load_state()
    remote = ctx.remote()
    try:
        branch = f"{BRANCH_PREFIX}{ctx.dev_name()}"
    except Failed as exc:
        branch = f"? ({exc})"
    where = hook_locations(ctx)
    info = {
        "backlog": str(ctx.backlog),
        "enabled": not ctx.disabled(),
        "branch": branch,
        "remote": remote,
        "remote_configured": bool(ctx.remote_url(remote)),
        "hook_installed": bool(where),
        "hook_in": where,
        "last_commit": state.get("commit"),
        "last_push": state.get("pushed_at"),
        "error": state.get("error"),
    }
    if ctx.backlog.is_dir():
        with Lock(ctx.lock_file, wait_s=10) as lock:
            if lock.held:
                if state.get("commit"):
                    info["pending"] = ctx.snapshot_tree() != state.get("tree")
                else:
                    info["pending"] = ctx.holds_tasks()
    notes = []
    if not info["remote_configured"]:
        notes.append(f"no '{remote}' remote: nothing is backed up until one exists")
    elif not state.get("commit") and info.get("pending") is False:
        notes.append("nothing to back up yet: the backlog holds no task")
    if not where:
        notes.append("no Stop hook runs this script: /update-ai brings the base settings.json, "
                     "or: python3 .claude/scripts/backlog-backup.py install")
    info["notes"] = notes
    if as_json:
        print(json.dumps(info, indent=2))
    else:
        for key, value in info.items():
            if key == "notes":
                for note in value:
                    print(f"note: {note}")
            else:
                print(f"{key:18} {value}")
    return 0


def cmd_list(ctx: Ctx) -> int:
    remote = ctx.remote()
    if not ctx.remote_url(remote):
        raise Failed(f"no '{remote}' remote")
    mine = f"{BRANCH_PREFIX}{ctx.dev_name()}"
    out = ctx.git("ls-remote", "--heads", remote, f"refs/heads/{BRANCH_PREFIX}*", timeout=NET_TIMEOUT)
    branches = []
    for line in out.splitlines():
        sha, _, ref = line.partition("\t")
        branches.append((ref.replace("refs/heads/", "", 1), sha))
    print(f"backlog backups on {remote}:")
    for branch, sha in branches or [("(none)", "")]:
        print(f"  {branch:40} {sha[:10]}{'   <- you' if branch == mine else ''}")
    if any(b == mine for b, _ in branches):
        tip = fetch_branch(ctx, remote, mine)
        if tip:
            print(f"\nhistory of {mine} (restore one with --commit <sha>):")
            print(ctx.git("log", "-n", "15", "--format=  %h  %ci  %s", tip))
    return 0


def backlog_busy(ctx: Ctx) -> str:
    """Why a loop or a session holds this backlog right now ("" = free), from `backlog-ops.py lock status`."""
    ops = SCRIPT.parent / "backlog-ops.py"
    if not ops.is_file() or not ctx.backlog.is_dir():
        return ""
    proc = run([sys.executable, str(ops), "lock", "status"], cwd=ctx.root, check=False, timeout=60)
    if proc.returncode != 4:
        return ""
    try:
        data = json.loads(proc.stdout)
    except ValueError:
        return "lock status says busy"
    if data.get("lease"):
        return f"a loop controller holds it (pid {(data['lease'].get('holder') or {}).get('pid')})"
    live = [c.get("nnn") for c in data.get("claims") or [] if c.get("status") == "live"]
    if live:
        return f"a session is working task {', '.join(str(n) for n in live)}"
    return "a loop from an older copy of the scripts is running"


def cmd_restore(ctx: Ctx, name: str | None, commit: str | None, force: bool) -> int:
    remote = ctx.remote()
    if not ctx.remote_url(remote):
        raise Failed(f"no '{remote}' remote")
    own = ctx.dev_name()
    target = slug(name) if name else own
    branch = f"{BRANCH_PREFIX}{target}"
    tip = fetch_branch(ctx, remote, branch)
    if tip is None:
        raise Refused(f"{remote} has no {branch} (see: backlog-backup.py list)")
    if commit:
        chosen = ctx.git("rev-parse", "--verify", f"{commit}^{{commit}}")
        if ctx.run(["git", "merge-base", "--is-ancestor", chosen, tip], check=False).returncode != 0:
            raise Refused(f"{commit} is not a snapshot of {branch}")
    else:
        chosen = tip
    tree = ctx.git("rev-parse", f"{chosen}^{{tree}}")
    busy = backlog_busy(ctx)
    if busy:
        raise Refused(f"the backlog is in use: {busy}. Let it finish or stop it, then restore "
                      f"(python3 .claude/scripts/backlog-ops.py lock status)")

    with Lock(ctx.lock_file, wait_s=60) as lock:
        if not lock.held:
            raise Failed(f"a backup is running ({ctx.lock_file}) -- try again in a minute")
        aside = None
        if ctx.backlog.is_dir() and ctx.holds_tasks():
            current = ctx.snapshot_tree()
            if current == tree:
                print(f"the backlog already matches {branch} @ {chosen[:10]}")
                if target == own:
                    adopt(ctx, own, remote, chosen, tree)
                return 0
            if not force:
                held = ", ".join(f"{n} {s}" for s, n in ctx.counts(current).items())
                raise Refused(f"{ctx.backlog} already holds tasks ({held}). Re-run with --force to replace it "
                              f"(the current folder is moved aside first, nothing is deleted).")
            aside = ctx.common / f"backlog.before-restore-{time.strftime('%Y%m%d-%H%M%S')}"
            shutil.move(str(ctx.backlog), str(aside))
        ctx.backlog.mkdir(parents=True, exist_ok=True)
        tmp_index = ctx.state_dir / "restore-index"
        env = ctx.snapshot_env(tmp_index)
        try:
            ctx.run(["git", *SNAPSHOT_CFG, "read-tree", tree], cwd=ctx.backlog, env=env)
            ctx.run(["git", *SNAPSHOT_CFG, "checkout-index", "-a", "-f"], cwd=ctx.backlog, env=env)
        finally:
            try:
                tmp_index.unlink()
            except OSError:
                pass
        if target == own:
            adopt(ctx, own, remote, chosen, tree)
        try:
            ctx.snapshot_tree()   # warm the snapshot index, so the next hook is a no-op
        except Busy:
            pass

    ops = SCRIPT.parent / "backlog-ops.py"
    lint = ""
    if ops.is_file():
        run([sys.executable, str(ops), "init"], cwd=ctx.root, check=False, timeout=60)   # empty stage dirs + runs/
        proc = run([sys.executable, str(ops), "lint"], cwd=ctx.root, check=False, timeout=60)
        lint = "clean" if proc.returncode == 0 else "PROBLEMS -- run backlog-ops.py lint"
    print(f"restored {remote}/{branch} @ {chosen[:10]} into {ctx.backlog}")
    print("  " + ", ".join(f"{n} {s}" for s, n in ctx.counts(tree).items()))
    if aside:
        print(f"  previous backlog kept at {aside}")
    if lint:
        print(f"  backlog-ops lint: {lint}")
    in_progress = sorted(p.name for p in (ctx.backlog / "in-progress").glob("*.md"))
    if in_progress:
        print("  in progress when the snapshot was taken (their run belonged to the old clone):")
        for task in in_progress:
            print(f"    {task}")
        print("  -> `backlog-ops.py resume <NNN>` when that work was pushed, else `backlog-ops.py demote <NNN>`.")
    if target != own:
        print(f"  note: from now on this clone backs up to {BRANCH_PREFIX}{own}, not {branch}.")
    return 0


def adopt(ctx: Ctx, name: str, remote: str, commit: str, tree: str) -> None:
    state = ctx.load_state()
    if state.get("name") != name or state.get("remote") != remote:
        state = {"name": name, "remote": remote, "announced": state.get("announced", False)}
    state.update(commit=commit, tree=tree, pushed_at=now_iso())
    clear_error(state)
    state.pop("recovered", None)
    ctx.save_state(state)


# ───────────────────────────── settings.json hook ─────────────────────────────

def desired_group() -> dict:
    """The Stop hook group exactly as the base settings.json ships it (so /update-ai's merge sees one)."""
    return {"hooks": [{"type": "command", "command": HOOK_COMMAND, "timeout": HOOK_TIMEOUT}]}


def read_settings(path: Path) -> dict:
    if not path.is_file():
        return {}
    text = path.read_text(encoding="utf-8-sig")
    if not text.strip():
        return {}
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise Failed(f"{path} is not valid JSON ({exc}) -- fix it first")
    if not isinstance(data, dict):
        raise Failed(f"{path} is not a JSON object")
    return data


def stop_groups(data: dict) -> list:
    hooks = data.get("hooks")
    if hooks is None:
        return []
    if not isinstance(hooks, dict):
        raise Failed("settings: hooks is not an object")
    stop = hooks.get("Stop")
    if stop is None:
        return []
    if not isinstance(stop, list):
        raise Failed("settings: hooks.Stop is not a list")
    return stop


def is_backup_hook(entry) -> bool:
    return isinstance(entry, dict) and HOOK_MARK in str(entry.get("command", ""))


def has_hook(data: dict) -> bool:
    return any(is_backup_hook(entry)
               for group in stop_groups(data) if isinstance(group, dict)
               for entry in (group.get("hooks") if isinstance(group.get("hooks"), list) else []))


def remove_hook(data: dict) -> bool:
    stop, changed = stop_groups(data), False
    for group in stop:
        entries = group.get("hooks") if isinstance(group, dict) else None
        if isinstance(entries, list) and any(is_backup_hook(e) for e in entries):
            group["hooks"] = [e for e in entries if not is_backup_hook(e)]
            changed = True
    if changed:
        stop[:] = [g for g in stop if not (isinstance(g, dict) and g.get("hooks") == [])]
        if not stop:
            del data["hooks"]["Stop"]
        if not data["hooks"]:
            del data["hooks"]
    return changed


def hook_locations(ctx: Ctx) -> list:
    """The settings files whose Stop hooks run this script (unreadable ones count as without)."""
    found = []
    for path in (ctx.settings, ctx.local_settings):
        try:
            if has_hook(read_settings(path)):
                found.append(path.relative_to(ctx.root).as_posix())
        except (Failed, OSError):
            pass
    return found


def write_settings(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")   # the base's own JSON style
    os.replace(tmp, path)


def cmd_install(ctx: Ctx, check: bool, offline: bool) -> int:
    rel = ctx.settings.relative_to(ctx.root).as_posix()
    data = read_settings(ctx.settings)
    where = hook_locations(ctx)
    missing = False
    if where:
        print(f"OK  backlog backup Stop hook in {', '.join(where)}")
    elif check:
        missing = True
        print(f"MISSING  no Stop hook runs backlog-backup.py: /update-ai brings the base {rel}, "
              f"or add it with: python3 .claude/scripts/backlog-backup.py install")
    else:
        stop_groups(data)   # refuses a hooks / hooks.Stop of the wrong shape before anything changes
        data.setdefault("hooks", {}).setdefault("Stop", []).append(desired_group())
        write_settings(ctx.settings, data)
        print(f"INSTALLED  backlog backup Stop hook in {rel} -- commit it so the whole team has it")
    if ctx.disabled():
        print("  (disabled for this clone: backlog.backup=false / BACKLOG_BACKUP=0)")
        return 1 if missing else 0
    remote = ctx.remote()
    if not ctx.remote_url(remote):
        print(f"  no '{remote}' remote yet: backups start once one exists")
        return 1 if missing else 0
    branch = f"{BRANCH_PREFIX}{ctx.dev_name()}"
    print(f"  backups go to {remote}/{branch}")
    if not offline and not ctx.holds_tasks():
        try:
            ctx.deadline = time.monotonic() + 20
            found = remote_has_branch(ctx, remote, branch)
        except Failed:
            found = False   # offline / slow remote: the hint is a convenience, never a reason to fail
        if found:
            print(f"  [ACTION] the local backlog is empty but {remote}/{branch} has one -- bring it back with:")
            print("           python3 .claude/scripts/backlog-backup.py restore   (Windows: py ...)")
    return 1 if missing else 0


def cmd_uninstall(ctx: Ctx) -> int:
    data = read_settings(ctx.settings)
    if remove_hook(data):
        write_settings(ctx.settings, data)
        print(f"REMOVED  backlog backup Stop hook from {ctx.settings} -- for everyone who pulls it. "
              f"To turn backups off for this clone only: git config backlog.backup false")
    else:
        print(f"NOT INSTALLED in {ctx.settings}")
    others = [w for w in hook_locations(ctx) if w != ctx.settings.relative_to(ctx.root).as_posix()]
    if others:
        print(f"  still run by: {', '.join(others)}")
    return 0


# ───────────────────────────── main ─────────────────────────────

def main(argv: list | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Back up this clone's backlog to backlog/<dev> on the remote.")
    ap.add_argument("--repo", type=Path, help="repository to act on (default: the one holding this script)")
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("hook")
    sub.add_parser("push")
    p_status = sub.add_parser("status")
    p_status.add_argument("--json", action="store_true")
    sub.add_parser("list")
    p_restore = sub.add_parser("restore")
    p_restore.add_argument("--name", help="restore another developer's branch (handover)")
    p_restore.add_argument("--commit", help="an older snapshot of the branch (see `list`)")
    p_restore.add_argument("--force", action="store_true", help="replace a backlog that already holds tasks")
    p_install = sub.add_parser("install")
    p_install.add_argument("--check", action="store_true", help="only report; never writes settings")
    p_install.add_argument("--offline", action="store_true", help="skip the remote lookup for a restore hint")
    sub.add_parser("uninstall")
    ns = ap.parse_args(argv)

    if ns.command == "hook":
        try:
            return cmd_hook(Ctx(ns.repo))
        except Exception:
            return 0   # not a repo, no git, ... -- never the turn's problem
    try:
        ctx = Ctx(ns.repo)
        if ns.command == "push":
            return cmd_push(ctx)
        if ns.command == "status":
            return cmd_status(ctx, ns.json)
        if ns.command == "list":
            return cmd_list(ctx)
        if ns.command == "restore":
            return cmd_restore(ctx, ns.name, ns.commit, ns.force)
        if ns.command == "install":
            return cmd_install(ctx, ns.check, ns.offline)
        if ns.command == "uninstall":
            return cmd_uninstall(ctx)
    except Refused as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    except Failed as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
