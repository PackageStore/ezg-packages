"""Tests for backlog-backup.py -- the off-machine copy of a clone's backlog.

Every test builds throw-away repositories: a bare one as "origin", a clone with a backlog
(`backlog-ops.py init`), sometimes a second clone. The script is run as the Stop hook runs it
(`hook`, stdin = the hook JSON) or as a developer runs it (`push`, `status`, `restore`, ...).
Invariants checked throughout: the hook always exits 0, never touches HEAD, the real index or
the work tree, says nothing when there is nothing to say, and never buries a remote backlog
under an emptier one.

Run from the repo root:
    python3 -m unittest discover -s .claude/scripts/tests -p "test_backlog_backup.py" -v
"""

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / ".claude" / "scripts" / "backlog-backup.py"
OPS = REPO / ".claude" / "scripts" / "backlog-ops.py"
DEV = "test-dev"
BRANCH = f"backlog/{DEV}"


def git(cwd, *args, check=True):
    return subprocess.run(["git", *args], cwd=str(cwd), check=check, capture_output=True,
                          text=True).stdout.strip()


def load_module():
    spec = importlib.util.spec_from_file_location("backlog_backup", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def clean_env(**extra):
    env = {k: v for k, v in os.environ.items()
           if k not in ("BACKLOG_BACKUP", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
    env["PYTHONUTF8"] = "1"
    env.update(extra)
    return env


class BackupTestBase(unittest.TestCase):

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="backlog-backup-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.origin = self.dir / "origin.git"
        git(self.dir, "init", "-q", "--bare", str(self.origin))
        self.work = self.make_clone("work")

    def make_clone(self, name, email="dev@test.local", user="Test Dev", remote=True):
        path = self.dir / name
        git(self.dir, "init", "-q", "-b", "main", str(path))
        git(path, "config", "user.name", user)
        git(path, "config", "user.email", email)
        git(path, "config", "core.autocrlf", "false")
        (path / "README.md").write_text("repo\n", encoding="utf-8")
        git(path, "add", "-A")
        git(path, "commit", "-qm", "init")
        if remote:
            git(path, "remote", "add", "origin", str(self.origin))
        subprocess.run([sys.executable, str(OPS), "init"], cwd=str(path), check=True,
                       capture_output=True, env=clean_env())
        return path

    # -- helpers ------------------------------------------------------------
    def bb(self, *args, repo=None, stdin="{}", env=None, expect_rc=0):
        proc = subprocess.run([sys.executable, str(SCRIPT), "--repo", str(repo or self.work), *args],
                              input=stdin, capture_output=True, text=True, env=env or clean_env(),
                              timeout=120)
        if expect_rc is not None:
            self.assertEqual(proc.returncode, expect_rc, f"{args}: {proc.stdout}\n{proc.stderr}")
        return proc

    def hook(self, repo=None, env=None):
        proc = self.bb("hook", repo=repo, env=env)
        self.assertEqual(proc.stderr, "")
        out = proc.stdout.strip()
        return json.loads(out)["systemMessage"] if out else ""

    def backlog(self, repo=None):
        return (repo or self.work) / ".git" / "backlog"

    def add_task(self, rel, text="# task\n", repo=None):
        path = self.backlog(repo) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def promote(self, slug, tier="S", repo=None):
        """A real queued task (planning file + `backlog-ops.py promote`): a lint-clean backlog."""
        repo = repo or self.work
        name = f"20260101T000000001-{tier}-{slug}.md"
        self.add_task(f"planning/{name}", f"### [HIGH] {slug}\n\n**Tier:** {tier}\n\nBody.\n", repo=repo)
        subprocess.run([sys.executable, str(OPS), "promote", f"backlog/planning/{name}"], cwd=str(repo),
                       check=True, capture_output=True, env=clean_env())

    def remote_tip(self, branch=BRANCH):
        out = git(self.origin, "rev-parse", "--verify", "-q", f"refs/heads/{branch}", check=False)
        return out or None

    def remote_files(self, branch=BRANCH):
        return sorted(git(self.origin, "ls-tree", "-r", "--name-only", f"refs/heads/{branch}").splitlines())

    def state(self, repo=None):
        path = (repo or self.work) / ".git" / "backlog-backup" / "state.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def checkout_fingerprint(self, repo=None):
        repo = repo or self.work
        index = hashlib.sha1((repo / ".git" / "index").read_bytes()).hexdigest()
        return (git(repo, "rev-parse", "HEAD"), git(repo, "symbolic-ref", "HEAD"), index,
                git(repo, "status", "--porcelain"), git(repo, "for-each-ref", "refs/heads"))


class HookTests(BackupTestBase):

    def test_no_remote_is_a_silent_no_op(self):
        work = self.make_clone("solo", remote=False)
        self.add_task("todo/001-S-a.md", repo=work)
        self.assertEqual(self.hook(repo=work), "")
        self.assertFalse((work / ".git" / "backlog-backup").exists(), "no remote: nothing is even snapshotted")
        status = json.loads(self.bb("status", "--json", repo=work).stdout)
        self.assertFalse(status["remote_configured"])
        self.assertTrue(any("no 'origin' remote" in n for n in status["notes"]))

    def test_configured_remote_that_is_missing_is_reported_once(self):
        git(self.work, "config", "backlog.backupRemote", "backup")
        self.add_task("todo/001-S-a.md")
        self.assertIn("no 'backup' remote", self.hook())
        self.assertEqual(self.hook(), "", "the same failure is not repeated")

    def test_empty_backlog_creates_no_branch(self):
        self.assertEqual(self.hook(), "")
        self.assertIsNone(self.remote_tip())
        self.assertTrue(self.state().get("restore_hint_checked"))
        self.assertEqual(self.hook(), "")

    def test_changed_backlog_is_pushed_once_and_checkout_untouched(self):
        before = self.checkout_fingerprint()
        self.add_task("planning/20261204T000000-S-a.md")
        msg = self.hook()
        self.assertIn(f"origin/{BRANCH}", msg)
        tip = self.remote_tip()
        self.assertIsNotNone(tip)
        self.assertEqual(self.remote_files(), ["BACKLOG.md", "planning/20261204T000000-S-a.md"])
        self.assertEqual(self.hook(), "", "unchanged: nothing pushed, nothing said")
        self.assertEqual(self.remote_tip(), tip)
        self.add_task("todo/001-S-b.md")
        self.assertEqual(self.hook(), "", "the announcement is shown once")
        self.assertNotEqual(self.remote_tip(), tip)
        self.assertEqual(git(self.origin, "rev-parse", f"{BRANCH}~1"), tip, "snapshots form a chain")
        self.assertEqual(self.checkout_fingerprint(), before, "HEAD, index, work tree and branches untouched")

    def test_machine_local_parts_are_excluded(self):
        self.add_task("todo/001-S-a.md")
        for rel in ("runs/loop.json", "runs/001.json", "state", "BACKLOG.md.tmp", "todo/.DS_Store",
                    "done/.x.123.tmp"):
            self.add_task(rel, "x\n")
        self.hook()
        self.assertEqual(self.remote_files(), ["BACKLOG.md", "todo/001-S-a.md"])
        (self.backlog() / "state").write_text("EDITOR_REQUIRED\n", encoding="utf-8")
        (self.backlog() / "runs" / "loop.json").write_text("{}\n", encoding="utf-8")
        tip = self.remote_tip()
        self.hook()
        self.assertEqual(self.remote_tip(), tip, "loop state alone is not a change")

    def test_commit_carries_identity_trailers_and_counts(self):
        self.add_task("todo/001-S-a.md")
        self.add_task("done/002-S-b.md")
        self.hook(env=clean_env(GIT_AUTHOR_EMAIL="bot@elsewhere.local", GIT_AUTHOR_NAME="bot"))
        body = git(self.origin, "log", "-1", "--format=%ae|%B", BRANCH)
        self.assertTrue(body.startswith("dev@test.local|"), "the clone's identity, not an exported one")
        self.assertIn("1 todo", body)
        self.assertIn("1 done", body)
        self.assertIn("Backlog-Clone: ", body)
        self.assertIn("Backlog-Host: ", body)

    def test_ci_skip_push_option_when_the_server_takes_it(self):
        git(self.origin, "config", "receive.advertisePushOptions", "true")
        log = self.dir / "push-options.log"
        hook = self.origin / "hooks" / "pre-receive"
        hook.write_text(f'#!/bin/sh\necho "${{GIT_PUSH_OPTION_COUNT:-0}} ${{GIT_PUSH_OPTION_0:-}}" >> "{log}"\n',
                        encoding="utf-8")
        hook.chmod(0o755)
        self.add_task("todo/001-S-a.md")
        self.hook()
        if os.name != "nt":
            self.assertEqual(log.read_text(encoding="utf-8").split(), ["1", "ci.skip"])
        self.assertNotIn("no_push_options", self.state())

    def test_push_without_options_when_the_server_refuses_them(self):
        git(self.origin, "config", "receive.advertisePushOptions", "false")
        self.add_task("todo/001-S-a.md")
        self.assertIn("backed up", self.hook())
        self.assertIsNotNone(self.remote_tip())
        self.assertEqual(self.state()["no_push_options"], str(self.origin))
        self.add_task("todo/002-S-b.md")
        self.hook()
        self.assertEqual(len(self.remote_files()), 3, "later pushes skip the option straight away")

    def test_failure_is_reported_once_then_backs_off(self):
        git(self.work, "remote", "set-url", "origin", str(self.dir / "missing.git"))
        self.add_task("todo/001-S-a.md")
        msg = self.hook()
        self.assertTrue(msg.startswith("Backlog backup failed:"), msg)
        self.assertEqual(self.hook(), "")
        git(self.work, "remote", "set-url", "origin", str(self.origin))
        self.add_task("todo/002-S-b.md")
        self.assertEqual(self.hook(), "", "within the back-off window nothing is tried")
        self.assertIsNone(self.remote_tip())
        state = self.state()
        state["error_at"] = time.time() - 3600
        (self.work / ".git" / "backlog-backup" / "state.json").write_text(json.dumps(state), encoding="utf-8")
        msg = self.hook()
        self.assertIsNotNone(self.remote_tip())
        self.assertIn("backed up", msg)
        self.assertNotIn("error", self.state())

    def test_branch_of_someone_else_is_never_overwritten(self):
        other = self.make_clone("other", email="someone@test.local", user="Test Dev")
        self.add_task("todo/009-S-theirs.md", repo=other)
        self.hook(repo=other)
        theirs = self.remote_tip()
        self.add_task("todo/001-S-mine.md")
        msg = self.hook()
        self.assertIn("someone@test.local", msg)
        self.assertIn("backlog.backupName", msg)
        self.assertEqual(self.remote_tip(), theirs)
        git(self.work, "config", "backlog.backupName", "test-dev-2")
        state = self.state()
        state["error_at"] = 0
        (self.work / ".git" / "backlog-backup" / "state.json").write_text(json.dumps(state), encoding="utf-8")
        self.hook()
        self.assertIsNotNone(self.remote_tip("backlog/test-dev-2"))

    def test_another_clone_of_mine_is_refused(self):
        self.add_task("todo/001-S-a.md")
        self.hook()
        tip = self.remote_tip()
        second = self.make_clone("second")
        self.add_task("todo/005-S-x.md", repo=second)
        msg = self.hook(repo=second)
        self.assertIn("another clone of yours", msg)
        self.assertEqual(self.remote_tip(), tip)

    def test_lost_state_continues_its_own_chain(self):
        self.add_task("todo/001-S-a.md")
        self.hook()
        tip = self.remote_tip()
        shutil.rmtree(self.work / ".git" / "backlog-backup")
        self.add_task("todo/002-S-b.md")
        self.assertNotIn("failed", self.hook())
        self.assertEqual(git(self.origin, "rev-parse", f"{BRANCH}~1"), tip)

    def test_recreated_clone_at_the_same_path_never_buries_the_backup(self):
        self.add_task("todo/001-S-a.md")
        self.add_task("done/000-S-z.md")
        self.hook()
        tip = self.remote_tip()
        # The clone is deleted and cloned again at the same path: state gone, backlog fresh.
        shutil.rmtree(self.work / ".git" / "backlog-backup")
        shutil.rmtree(self.backlog())
        subprocess.run([sys.executable, str(OPS), "init"], cwd=str(self.work), check=True,
                       capture_output=True, env=clean_env())
        msg = self.hook()
        self.assertIn("restore", msg, "an empty clone is told about its backup")
        self.assertEqual(self.remote_tip(), tip)
        self.add_task("planning/20261204T000000-S-new.md")
        msg = self.hook()
        self.assertIn("restore --force", msg)
        self.assertEqual(self.remote_tip(), tip, "never pushed over the real backlog")

    def test_disabled_by_config_or_env(self):
        self.add_task("todo/001-S-a.md")
        self.hook(env=clean_env(BACKLOG_BACKUP="0"))
        self.assertIsNone(self.remote_tip())
        git(self.work, "config", "backlog.backup", "false")
        self.hook()
        self.assertIsNone(self.remote_tip())
        git(self.work, "config", "--unset", "backlog.backup")
        self.hook()
        self.assertIsNotNone(self.remote_tip())

    def test_never_fails_outside_a_repository(self):
        plain = self.dir / "plain"
        plain.mkdir()
        self.assertEqual(self.hook(repo=plain), "")
        self.assertEqual(self.hook(repo=self.dir / "does-not-exist"), "")

    def test_worktree_shares_the_clone_backup(self):
        self.add_task("todo/001-S-a.md")
        self.hook()
        tip = self.remote_tip()
        wt = self.dir / "work-agent"
        git(self.work, "worktree", "add", "-q", "-b", "agent/dev-main", str(wt))
        self.assertEqual(self.hook(repo=wt), "", "same common dir: same backlog, same state")
        self.assertEqual(self.remote_tip(), tip)
        self.add_task("todo/002-S-b.md")
        self.hook(repo=wt)
        self.assertEqual(git(self.origin, "rev-parse", f"{BRANCH}~1"), tip)
        private = Path(git(wt, "rev-parse", "--absolute-git-dir"))
        self.assertFalse((private / "backlog-backup").exists(), "state lives in the common dir only")
        self.assertEqual(git(wt, "status", "--porcelain"), "")

    def test_stale_index_lock_and_pruned_index_recover(self):
        self.add_task("todo/001-S-a.md")
        self.hook()
        state_dir = self.work / ".git" / "backlog-backup"
        (state_dir / "index.lock").write_text("", encoding="utf-8")
        (state_dir / "index").write_bytes(b"garbage")
        self.add_task("todo/002-S-b.md")
        self.assertEqual(self.hook(), "")
        self.assertIn("todo/002-S-b.md", self.remote_files())

    def test_a_transition_in_progress_is_waited_out_not_snapshotted(self):
        """While backlog-ops holds runs/.mutex the hook takes no snapshot and says nothing."""
        self.add_task("todo/001-S-a.md")
        holder = subprocess.Popen([sys.executable, "-c", (
            "import os, sys, time\n"
            "fd = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT, 0o644)\n"
            "if os.name == 'nt':\n"
            "    import msvcrt; msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)\n"
            "else:\n"
            "    import fcntl; fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
            "print('locked', flush=True)\n"
            "time.sleep(60)\n"), str(self.backlog() / "runs" / ".mutex")], stdout=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (holder.kill(), holder.wait(), holder.stdout.close()))
        self.assertEqual(holder.stdout.readline().strip(), "locked")
        self.assertEqual(self.hook(), "")
        self.assertIsNone(self.remote_tip())
        self.assertNotIn("error", self.state())
        holder.kill()
        holder.wait()
        self.assertIn("backed up", self.hook())
        self.assertTrue((self.backlog() / "runs" / ".mutex").exists(), "the mutex file is never deleted")

    def test_concurrent_hooks_take_turns(self):
        self.add_task("todo/001-S-a.md")
        procs = [subprocess.Popen([sys.executable, str(SCRIPT), "--repo", str(self.work), "hook"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, env=clean_env()) for _ in range(6)]
        outs = [p.communicate("{}", timeout=120) for p in procs]
        self.assertEqual([p.returncode for p in procs], [0] * 6)
        self.assertEqual([err for _, err in outs], [""] * 6)
        self.assertIsNotNone(self.remote_tip())
        self.assertNotIn("error", self.state())
        self.assertFalse((self.work / ".git" / "backlog-backup" / "lock").exists())
        self.assertEqual(self.hook(), "")

    def test_unchanged_hook_is_fast(self):
        self.add_task("todo/001-S-a.md")
        self.hook()
        times = []
        for _ in range(3):
            start = time.monotonic()
            self.hook()
            times.append(time.monotonic() - start)
        self.assertLess(min(times), 1.5, f"unchanged hook took {times}")


class CommandTests(BackupTestBase):

    def test_push_status_and_list(self):
        out = self.bb("push").stdout
        self.assertIn("nothing to back up yet", out)
        self.add_task("todo/001-S-a.md")
        self.assertIn("pushed:", self.bb("push").stdout)
        self.assertIn("unchanged:", self.bb("push").stdout)
        status = json.loads(self.bb("status", "--json").stdout)
        self.assertEqual(status["branch"], BRANCH)
        self.assertTrue(status["remote_configured"])
        self.assertFalse(status["pending"])
        self.assertEqual(status["last_commit"], self.remote_tip())
        self.add_task("todo/002-S-b.md")
        self.assertTrue(json.loads(self.bb("status", "--json").stdout)["pending"])
        listing = self.bb("list").stdout
        self.assertIn(f"{BRANCH}", listing)
        self.assertIn("<- you", listing)
        self.assertIn("backlog snapshot:", listing)

    def test_restore_into_an_empty_backlog(self):
        self.promote("alpha")
        self.promote("beta", tier="M")
        self.hook()
        fresh = self.make_clone("fresh")
        out = self.bb("restore", repo=fresh).stdout
        self.assertIn(f"restored origin/{BRANCH}", out)
        self.assertIn("0 planning, 2 todo", out)
        self.assertIn("lint: clean", out)
        self.assertEqual((self.backlog(fresh) / "todo" / "001-S-alpha.md").read_bytes(),
                         (self.backlog() / "todo" / "001-S-alpha.md").read_bytes())
        self.assertEqual((self.backlog(fresh) / "BACKLOG.md").read_bytes(),
                         (self.backlog() / "BACKLOG.md").read_bytes(), "byte-exact")
        self.assertTrue((self.backlog(fresh) / "in-progress").is_dir(), "backlog-ops init ran")
        self.assertTrue((self.backlog(fresh) / "runs").is_dir())
        tip = self.remote_tip()
        self.assertEqual(self.hook(repo=fresh), "", "the restored clone adopts the branch")
        self.add_task("todo/003-S-c.md", repo=fresh)
        self.hook(repo=fresh)
        self.assertEqual(git(self.origin, "rev-parse", f"{BRANCH}~1"), tip, "and continues it")

    def test_restore_refuses_a_backlog_with_tasks_unless_forced(self):
        self.add_task("todo/001-S-a.md")
        self.hook()
        fresh = self.make_clone("fresh")
        self.add_task("todo/007-S-local.md", repo=fresh)
        proc = self.bb("restore", repo=fresh, expect_rc=2)
        self.assertIn("already holds tasks", proc.stderr)
        out = self.bb("restore", "--force", repo=fresh).stdout
        self.assertIn("previous backlog kept at", out)
        asides = list((fresh / ".git").glob("backlog.before-restore-*"))
        self.assertEqual(len(asides), 1)
        self.assertTrue((asides[0] / "todo" / "007-S-local.md").exists())
        self.assertTrue((self.backlog(fresh) / "todo" / "001-S-a.md").exists())
        self.assertFalse((self.backlog(fresh) / "todo" / "007-S-local.md").exists())

    def test_restore_by_name_is_a_handover(self):
        colleague = self.make_clone("colleague", email="mate@test.local", user="Team Mate")
        self.add_task("todo/011-S-handed.md", repo=colleague)
        self.hook(repo=colleague)
        out = self.bb("restore", "--name", "Team Mate").stdout
        self.assertIn("restored origin/backlog/team-mate", out)
        self.assertIn(f"backs up to {BRANCH}", out)
        self.hook()
        self.assertEqual(self.remote_files(), ["BACKLOG.md", "todo/011-S-handed.md"])
        self.assertEqual(self.remote_files("backlog/team-mate"), ["BACKLOG.md", "todo/011-S-handed.md"])

    def test_restore_an_older_snapshot(self):
        self.add_task("todo/001-S-a.md")
        self.hook()
        first = self.remote_tip()
        self.add_task("todo/002-S-b.md")
        self.hook()
        fresh = self.make_clone("fresh")
        self.bb("restore", "--commit", first[:10], repo=fresh)
        self.assertFalse((self.backlog(fresh) / "todo" / "002-S-b.md").exists())
        self.assertTrue((self.backlog(fresh) / "todo" / "001-S-a.md").exists())
        proc = self.bb("restore", "--commit", git(fresh, "rev-parse", "HEAD"), repo=fresh, expect_rc=2)
        self.assertIn("is not a snapshot", proc.stderr)

    def test_restore_refuses_while_the_backlog_is_in_use(self):
        self.add_task("todo/001-S-a.md")
        self.hook()
        fresh = self.make_clone("fresh")
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        self.addCleanup(lambda: (sleeper.kill(), sleeper.wait()))
        time.sleep(0.3)
        subprocess.run([sys.executable, str(OPS), "lock", "acquire", "--pid", str(sleeper.pid), "--mode", "current"],
                       cwd=str(fresh), check=True, capture_output=True, env=clean_env())
        proc = self.bb("restore", repo=fresh, expect_rc=2)
        self.assertIn("in use", proc.stderr)
        self.assertFalse((self.backlog(fresh) / "todo" / "001-S-a.md").exists())

    def test_restore_without_a_branch(self):
        proc = self.bb("restore", expect_rc=2)
        self.assertIn(f"origin has no {BRANCH}", proc.stderr)


class SettingsTests(BackupTestBase):

    def settings(self, data=None):
        path = self.work / ".claude" / "settings.json"
        if data is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def test_check_never_writes(self):
        proc = self.bb("install", "--check", "--offline", expect_rc=1)
        self.assertIn("MISSING", proc.stdout)
        self.assertIsNone(self.settings())

    def test_install_adds_the_base_entry_once_and_check_finds_it_by_marker(self):
        mod = load_module()
        self.settings({"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "x"}]}]}})
        self.assertIn("INSTALLED", self.bb("install", "--offline").stdout)
        data = self.settings()
        self.assertEqual(data["hooks"]["Stop"], [mod.desired_group()])
        self.assertEqual(data["hooks"]["SessionStart"][0]["hooks"][0]["command"], "x")
        self.assertIn("OK", self.bb("install", "--offline").stdout)
        self.assertEqual(self.settings(), data, "idempotent")
        # A project wording of the hook is recognised and never rewritten.
        custom = {"hooks": {"Stop": [{"hooks": [{"type": "command", "timeout": 30,
                                                 "command": "py .claude/scripts/backlog-backup.py hook"}]}]}}
        self.settings(custom)
        self.assertIn("OK", self.bb("install", "--check", "--offline").stdout)
        self.bb("install", "--offline")
        self.assertEqual(self.settings(), custom)

    def test_uninstall_keeps_everything_else(self):
        mod = load_module()
        other = {"hooks": [{"type": "command", "command": "other-stop-hook"}]}
        self.settings({"env": {"A": "1"}, "hooks": {"Stop": [other, mod.desired_group()]}})
        self.assertIn("REMOVED", self.bb("uninstall").stdout)
        self.assertEqual(self.settings(), {"env": {"A": "1"}, "hooks": {"Stop": [other]}})
        self.settings({"hooks": {"Stop": [mod.desired_group()]}})
        self.bb("uninstall")
        self.assertEqual(self.settings(), {})
        self.assertIn("NOT INSTALLED", self.bb("uninstall").stdout)

    def test_invalid_settings_are_reported_not_rewritten(self):
        path = self.work / ".claude" / "settings.json"
        path.parent.mkdir(parents=True)
        path.write_text("{ not json", encoding="utf-8")
        proc = self.bb("install", "--offline", expect_rc=1)
        self.assertIn("not valid JSON", proc.stderr)
        self.assertEqual(path.read_text(encoding="utf-8"), "{ not json")
        self.settings({"hooks": []})
        self.bb("install", "--offline", expect_rc=1)
        self.assertEqual(self.settings(), {"hooks": []})

    def test_check_prints_a_restore_hint_for_an_empty_clone(self):
        self.add_task("todo/001-S-a.md")
        self.hook()
        fresh = self.make_clone("fresh")
        out = self.bb("install", "--check", repo=fresh, expect_rc=1).stdout
        self.assertIn("[ACTION]", out)
        self.assertIn("restore", out)
        self.assertNotIn("[ACTION]", self.bb("install", "--check", "--offline", repo=fresh, expect_rc=1).stdout)

    def test_shipped_settings_carry_the_hook(self):
        """The base settings.json runs this script at the end of every turn, in the shape install writes."""
        mod = load_module()
        shipped = json.loads((REPO / ".claude" / "settings.json").read_text(encoding="utf-8"))
        if not mod.has_hook(shipped):
            self.skipTest("the base settings.json does not carry the backlog backup hook yet")
        self.assertIn(mod.desired_group(), shipped["hooks"]["Stop"])


class UnitTests(unittest.TestCase):

    def test_slug(self):
        mod = load_module()
        self.assertEqual(mod.slug("Nguyễn Đức Anh"), "nguyen-duc-anh")
        self.assertEqual(mod.slug("  a//b..c  "), "a-b..c")
        self.assertEqual(mod.slug(""), "")

    def test_redact(self):
        mod = load_module()
        self.assertEqual(mod.redact("failed for 'https://oauth2:tok3n@gitlab.com/g/p.git'"),
                         "failed for 'https://***@gitlab.com/g/p.git'")

    def test_push_error_prefers_the_server_reason(self):
        mod = load_module()
        proc = subprocess.CompletedProcess([], 1, "To x\n!\trefs/a:refs/b\t[remote rejected] (pre-receive hook declined)\nDone\n",
                                           "remote: GitLab: denied\nerror: failed to push some refs to 'x'\n")
        self.assertEqual(mod.push_error(proc), "[remote rejected] (pre-receive hook declined)")
        proc = subprocess.CompletedProcess([], 1, "", "remote: GitLab: denied\nerror: failed to push\n")
        self.assertEqual(mod.push_error(proc), "GitLab: denied")

    def test_retry_after_doubles_up_to_an_hour(self):
        mod = load_module()
        self.assertEqual([mod.retry_after({"failures": n}) for n in (0, 1, 2, 3, 4, 5, 50)],
                         [300, 300, 600, 1200, 2400, 3600, 3600])

    def test_hook_command_matches_the_base_hook_style(self):
        mod = load_module()
        self.assertIn(mod.HOOK_MARK, mod.HOOK_COMMAND)
        self.assertTrue(mod.HOOK_COMMAND.startswith('python3 "$CLAUDE_PROJECT_DIR/.claude/scripts/backlog-backup.py" hook'))
        self.assertTrue(mod.HOOK_COMMAND.endswith("|| true"))
        self.assertLess(mod.HOOK_BUDGET_S, mod.HOOK_TIMEOUT)


if __name__ == "__main__":
    unittest.main()
