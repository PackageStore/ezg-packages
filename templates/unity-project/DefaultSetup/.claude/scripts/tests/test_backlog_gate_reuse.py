"""Gate-verdict reuse on resume (backlog-ops.py checkpoint / resume / receipts) and the
loop controllers' receipt check for reused gates.

A resumed attempt may skip a gate only on the script's say-so: the dead attempt's verdict
was recorded against the very staged tree, HEAD and gate inputs (definitions + the task
file) it would judge now, and nothing unstaged or untracked lies beside that staged tree
beyond the dirt the task started with. In a loop iteration a review / qa verdict also needs
the iteration log of the attempt that ran it. Everything else re-runs — and a run record
written before checkpoints carried a tree must resume exactly as it always did. Same harness as test_backlog_concurrency.py: the
REAL CLI in a temp git repo, agent sessions simulated by `sleep` processes.

POSIX-only (the Windows process-table path needs a Windows box).

Run from the repo root:
    python3 -m unittest discover -s .claude/scripts/tests -p "test_backlog_gate_reuse.py" -v
"""

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / ".claude" / "scripts"
OPS = SCRIPTS / "backlog-ops.py"
LOOP_SH = SCRIPTS / "run-backlog-loop.sh"
LOOP_PS = SCRIPTS / "run-backlog-loop-core.ps1"
BASH = shutil.which("bash")

SKELETON = "# Backlog\n\n## TODO\n\n- (none)\n\n## IN PROGRESS\n\n- (none)\n\n## DONE\n\n- (none)\n"
SCRUB = ("BACKLOG_OWNER_PID", "BACKLOG_LOOP_TOKEN", "AGENT_MODE", "BACKLOG_ITER_LOG",
         "CLAUDE_CODE_SESSION_ID")
PASSING = (("implemented", None), ("compile", "pass"), ("preflight", "pass"),
           ("review", "warn"), ("qa", "pass"))


def run_git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True).stdout.strip()


@unittest.skipIf(os.name == "nt", "POSIX process table only")
class ReuseTestCase(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="backlog-reuse-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        run_git(self.dir, "init", "-q", "-b", "main")
        run_git(self.dir, "config", "user.email", "test@test.local")
        run_git(self.dir, "config", "user.name", "test")
        (self.dir / "README.md").write_text("repo\n", encoding="utf-8")
        agents = self.dir / ".claude" / "agents"
        agents.mkdir(parents=True)
        (agents / "code-reviewer.md").write_text("# reviewer v1\n", encoding="utf-8")
        run_git(self.dir, "add", "-A")
        run_git(self.dir, "commit", "-qm", "init")
        self.bl = self.dir / ".git" / "backlog"
        for d in ("planning", "todo", "in-progress", "done"):
            (self.bl / d).mkdir(parents=True)
        (self.bl / "BACKLOG.md").write_text(SKELETON, encoding="utf-8")
        self.procs = []
        self.addCleanup(self._kill_all)
        self.queue()

    def _kill_all(self):
        for p in self.procs:
            if p.poll() is None:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except OSError:
                    p.kill()
            p.wait()

    def spawn(self, argv):
        p = subprocess.Popen(argv, cwd=self.dir, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        self.procs.append(p)
        time.sleep(0.15)                 # let ps see it
        return p

    def agent(self, name=None):
        """A fake agent session; `name` = a symlink to sleep that ps reports under that name."""
        if not name:
            return self.spawn(["sleep", "300"])
        path = self.dir.parent / f"{self.dir.name}-bin" / name
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(shutil.which("sleep"))
            self.addCleanup(shutil.rmtree, path.parent, ignore_errors=True)
        return self.spawn([str(path), "300"])

    def kill(self, p):
        os.killpg(p.pid, signal.SIGKILL)
        p.wait()

    def ops(self, *args, owner=None, expect_rc=0, env_extra=None):
        env = {k: v for k, v in os.environ.items() if k not in SCRUB}
        env.update(env_extra or {})
        if owner is not None:
            env["BACKLOG_OWNER_PID"] = str(owner.pid)
        proc = subprocess.run([sys.executable, str(OPS), *args], cwd=self.dir,
                              capture_output=True, text=True, env=env)
        self.assertEqual(proc.returncode, expect_rc,
                         msg=f"args={args}\nstdout={proc.stdout}\nstderr={proc.stderr}")
        out = proc.stdout.strip()
        return json.loads(out) if out.startswith("{") else out

    def queue(self):
        name = "001-M-alpha.md"
        (self.bl / "todo" / name).write_text("### [HIGH] alpha\n\n**Tier:** M\n\nbody\n", encoding="utf-8")
        text = (self.bl / "BACKLOG.md").read_text(encoding="utf-8")
        text = text.replace("## TODO\n\n- (none)\n",
                            f"## TODO\n\n- [HIGH] [M] [alpha](backlog/todo/{name})\n", 1)
        (self.bl / "BACKLOG.md").write_text(text, encoding="utf-8")

    def run_record(self):
        return json.loads((self.bl / "runs" / "001.json").read_text(encoding="utf-8"))

    def gated_then_dead(self, steps=PASSING, env_extra=None):
        """Start, stage real work, pass `steps`, die. Returns the dead owner."""
        a = self.agent()
        self.ops("start", "001", owner=a, env_extra=env_extra)
        (self.dir / "feature.cs").write_text("class Feature {}\n", encoding="utf-8")
        run_git(self.dir, "add", "-A")
        for step, result in steps:
            self.ops("checkpoint", "001", "--step", step, *(["--result", result] if result else []),
                     owner=a)
        self.kill(a)
        return a


class GateReuseTests(ReuseTestCase):
    def test_checkpoint_records_the_tree_head_and_definitions(self):
        self.gated_then_dead(steps=(("compile", "pass"),))
        cp = self.run_record()["checkpoints"][0]
        self.assertEqual(cp["tree"], run_git(self.dir, "write-tree"))
        self.assertEqual(cp["head"], run_git(self.dir, "rev-parse", "HEAD"))
        self.assertRegex(cp["inputs"], r"^[0-9a-f]{16}$")

    def test_resume_lists_the_gates_that_passed_on_this_very_diff(self):
        self.gated_then_dead()
        res = self.ops("resume", "001", owner=self.agent())
        self.assertEqual(res["reusable_gates"], ["compile", "preflight", "review", "qa"])
        self.assertEqual(res["gate_fingerprint"]["tree"], run_git(self.dir, "write-tree"))
        self.assertIn("--reused", res["guidance"])
        self.assertIn("smoke always re-runs", res["guidance"])

    def test_reused_checkpoint_carries_the_original_verdict(self):
        self.gated_then_dead()
        b = self.agent()
        self.ops("resume", "001", owner=b)
        cp = self.ops("checkpoint", "001", "--step", "review", "--reused", "--result", "pass",
                      owner=b)["checkpoint"]
        self.assertEqual((cp["reused"], cp["result"], cp["source_attempt"], cp["attempt"]),
                         (True, "warn", 1, 2))

    def test_reused_is_refused_for_smoke_commit_and_unlisted_gates(self):
        self.gated_then_dead(steps=PASSING[:3])          # no review / qa verdict
        b = self.agent()
        self.assertEqual(self.ops("resume", "001", owner=b)["reusable_gates"], ["compile", "preflight"])
        for step in ("smoke", "implemented", "commit", "review", "qa"):
            self.ops("checkpoint", "001", "--step", step, "--reused", owner=b, expect_rc=1)

    def test_a_moved_tree_refuses_the_reuse(self):
        self.gated_then_dead()
        b = self.agent()
        self.ops("resume", "001", owner=b)
        (self.dir / "later.cs").write_text("edit after resume\n", encoding="utf-8")
        run_git(self.dir, "add", "-A")
        self.ops("checkpoint", "001", "--step", "review", "--reused", owner=b, expect_rc=1)
        # ...and a later resume sees nothing reusable on the new tree.
        self.assertEqual(self.ops("resume", "001", owner=b)["reusable_gates"], [])

    def test_changed_gate_definitions_void_every_verdict(self):
        for change in (
            lambda: (self.dir / ".claude" / "agents" / "code-reviewer.md").write_text("# v2\n", encoding="utf-8"),
            lambda: self._write(".claude/project/overrides/agents/qa-verifier.md", "# Override\n"),
            lambda: self._write(".claude/rules/local-new-rule.md", "# rule\n"),
            lambda: self._write(".claude/docs/PolishRules.md", "# polish\n"),
        ):
            with self.subTest(change=change):
                self.tearDown_task()
                self.gated_then_dead()
                change()
                res = self.ops("resume", "001", owner=self.agent())
                self.assertEqual(res["reusable_gates"], [])
                self.assertIn("re-run EVERY gate", res["guidance"])

    def _write(self, rel, text):
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def tearDown_task(self):
        """Fresh task 001 for each sub-case."""
        for d in ("in-progress", "todo"):
            for f in (self.bl / d).glob("001-*.md"):
                f.unlink()
        (self.bl / "BACKLOG.md").write_text(SKELETON, encoding="utf-8")
        shutil.rmtree(self.bl / "runs", ignore_errors=True)
        run_git(self.dir, "reset", "-q")
        self.queue()

    def test_a_moved_head_voids_the_reuse(self):
        self.gated_then_dead()
        # A commit landing under the staged work (same tree, index untouched): the diff the
        # reviewers judged is not the diff against the new HEAD.
        new = run_git(self.dir, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "dev commit")
        run_git(self.dir, "update-ref", "HEAD", new)
        self.assertEqual(self.ops("resume", "001", owner=self.agent())["reusable_gates"], [])

    def test_a_skipped_compile_runs_again(self):
        self.gated_then_dead(steps=(("implemented", None), ("compile", "skipped"),
                                    ("preflight", "pass"), ("review", "pass"), ("qa", "skipped")))
        res = self.ops("resume", "001", owner=self.agent())
        self.assertEqual(res["reusable_gates"], ["preflight", "review", "qa"])

    def test_a_verdict_on_an_empty_staged_diff_is_never_reused(self):
        a = self.agent()
        self.ops("start", "001", owner=a)
        (self.dir / "feature.cs").write_text("never staged\n", encoding="utf-8")
        for step, result in PASSING:
            self.ops("checkpoint", "001", "--step", step, *(["--result", result] if result else []), owner=a)
        self.kill(a)
        self.assertEqual(self.ops("resume", "001", owner=self.agent())["reusable_gates"], [])

    def test_a_run_record_from_before_reuse_resumes_as_before(self):
        self.gated_then_dead()
        rec = self.run_record()
        for c in rec["checkpoints"]:                      # what the previous version wrote
            for k in ("tree", "head", "inputs"):
                c.pop(k)
        for a in rec["attempts"]:
            a.pop("log")
            a.pop("session")
        (self.bl / "runs" / "001.json").write_text(json.dumps(rec), encoding="utf-8")
        b = self.agent()
        res = self.ops("resume", "001", owner=b)
        self.assertEqual((res["reusable_gates"], res["gate_fingerprint"]), ([], None))
        self.assertIn("re-run EVERY gate from STEP 5b", res["guidance"])
        self.ops("checkpoint", "001", "--step", "review", "--reused", owner=b, expect_rc=1)
        self.ops("checkpoint", "001", "--step", "compile", "--result", "pass", owner=b)
        out = self.ops("receipts", "001", "--step", "review")
        self.assertEqual((out["reused"], out["source_attempt"], out["log"]), (False, 1, None))

    def test_reuse_chains_back_to_the_attempt_that_really_ran_the_gate(self):
        self.gated_then_dead(env_extra={"BACKLOG_ITER_LOG": "/logs/iter-1.log",
                                        "CLAUDE_CODE_SESSION_ID": "sess-1"})
        b = self.agent()
        self.ops("resume", "001", owner=b, env_extra={"BACKLOG_ITER_LOG": "/logs/iter-2.log",
                                                      "CLAUDE_CODE_SESSION_ID": "sess-2"})
        self.ops("checkpoint", "001", "--step", "review", "--reused", owner=b)
        self.ops("checkpoint", "001", "--step", "qa", "--result", "pass", owner=b)   # qa ran again
        self.kill(b)
        c = self.agent()
        res = self.ops("resume", "001", owner=c, env_extra={"CLAUDE_CODE_SESSION_ID": "sess-3"})
        self.assertIn("review", res["reusable_gates"])
        cp = self.ops("checkpoint", "001", "--step", "review", "--reused", owner=c)["checkpoint"]
        self.assertEqual(cp["source_attempt"], 1)
        out = self.ops("receipts", "001")
        self.assertEqual(out["attempt"]["n"], 3)
        self.assertEqual(out["attempt"]["session"], "sess-3")
        review, qa = out["gates"]["review"], out["gates"]["qa"]
        self.assertEqual((review["reused"], review["source_attempt"], review["log"], review["session"]),
                         (True, 1, "/logs/iter-1.log", "sess-1"))
        self.assertEqual((qa["reused"], qa["source_attempt"], qa["log"], qa["session"]),
                         (False, 2, "/logs/iter-2.log", "sess-2"))
        step = self.ops("receipts", "001", "--step", "review")
        self.assertEqual((step["reviewer"], step["reused"], step["log"]),
                         ("code-reviewer", True, "/logs/iter-1.log"))

    def test_receipts_reads_the_archived_run_and_rejects_a_bad_step(self):
        self.gated_then_dead(env_extra={"BACKLOG_ITER_LOG": "/logs/iter-1.log"})
        b = self.agent()
        self.ops("resume", "001", owner=b)
        self.ops("checkpoint", "001", "--step", "review", "--reused", owner=b)
        self.ops("checkpoint", "001", "--step", "qa", "--reused", owner=b)
        self.ops("done", "001", owner=b)
        head = run_git(self.dir, "rev-parse", "--short", "HEAD")
        self.ops("shipped", "001", "--commit", head, "--push", "no-remote", owner=b)
        self.assertFalse((self.bl / "runs" / "001.json").exists())
        out = self.ops("receipts", "001", "--step", "qa")
        self.assertEqual((out["reused"], out["log"]), (True, "/logs/iter-1.log"))
        self.ops("receipts", "001", "--step", "smoke", expect_rc=1)

    def test_unstaged_or_untracked_work_voids_the_reuse(self):
        """A dead attempt that edited after its gates passed (and never staged it): the
        commit would not be the gated tree."""
        self.gated_then_dead()
        b = self.agent()
        for dirt, path in (
            (lambda: (self.dir / "feature.cs").write_text("class Feature { void Unreviewed() {} }\n",
                                                          encoding="utf-8"), "feature.cs"),
            (lambda: (self.dir / "new_untracked.cs").write_text("class NewOne {}\n", encoding="utf-8"),
             "new_untracked.cs"),
            (lambda: (self.dir / "README.md").unlink(), "README.md"),
        ):
            with self.subTest(path=path):
                dirt()
                res = self.ops("resume", "001", owner=b)
                self.assertEqual(res["reusable_gates"], [])
                self.assertIn(path, res["reuse_blocked"]["paths"])
                self.assertIn("re-run EVERY gate", res["guidance"])
                self.ops("checkpoint", "001", "--step", "review", "--reused", owner=b, expect_rc=1)
                run_git(self.dir, "checkout", "--", ".")
                run_git(self.dir, "clean", "-fdq")
                # Back to exactly the gated tree, nothing beside it: reusable again.
                res = self.ops("resume", "001", owner=b)
                self.assertEqual(res["reusable_gates"], ["compile", "preflight", "review", "qa"])
                self.assertNotIn("reuse_blocked", res)

    def test_dirt_arriving_after_resume_refuses_the_reused_checkpoint(self):
        self.gated_then_dead()
        b = self.agent()
        self.assertEqual(len(self.ops("resume", "001", owner=b)["reusable_gates"]), 4)
        self.ops("checkpoint", "001", "--step", "compile", "--reused", owner=b)
        (self.dir / "feature.cs").write_text("edited, not staged\n", encoding="utf-8")
        proc = subprocess.run([sys.executable, str(OPS), "checkpoint", "001", "--step", "review", "--reused"],
                              cwd=self.dir, capture_output=True, text=True,
                              env=dict({k: v for k, v in os.environ.items() if k not in SCRUB},
                                       BACKLOG_OWNER_PID=str(b.pid)))
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("not staged (feature.cs)", proc.stderr)

    def test_dirt_from_before_the_task_does_not_block_the_reuse(self):
        (self.dir / "README.md").write_text("dev edit, never staged\n", encoding="utf-8")
        (self.dir / "dev-notes.txt").write_text("dev scratch\n", encoding="utf-8")
        a = self.agent()
        self.ops("start", "001", owner=a)
        (self.dir / "feature.cs").write_text("class Feature {}\n", encoding="utf-8")
        run_git(self.dir, "add", "feature.cs")
        for step, result in PASSING:
            self.ops("checkpoint", "001", "--step", step, *(["--result", result] if result else []), owner=a)
        self.kill(a)
        b = self.agent()
        res = self.ops("resume", "001", owner=b)
        self.assertEqual(res["reusable_gates"], ["compile", "preflight", "review", "qa"])
        self.assertEqual(res["preexisting_dirty_unchanged"], ["README.md", "dev-notes.txt"])
        # The same path touched again after the start is no longer the dev's untouched dirt.
        (self.dir / "README.md").write_text("dev edit, then changed again\n", encoding="utf-8")
        res = self.ops("resume", "001", owner=b)
        self.assertEqual((res["reusable_gates"], res["reuse_blocked"]["paths"]), ([], ["README.md"]))

    def test_a_changed_task_file_voids_every_verdict(self):
        self.gated_then_dead()
        task = next((self.bl / "in-progress").glob("001-*.md"))
        task.write_text(task.read_text(encoding="utf-8") + "\n- [ ] one more criterion\n", encoding="utf-8")
        res = self.ops("resume", "001", owner=self.agent())
        self.assertEqual(res["reusable_gates"], [])
        self.assertNotIn("reuse_blocked", res)

    def test_run_notes_in_the_task_file_keep_the_reuse_a_spec_edit_voids_it(self):
        """The skill appends Block report / Resume notes / Autonomous decisions and `park`
        appends Parked to the in-progress task file: run records, not spec."""
        (self.bl / "todo" / "001-M-alpha.md").write_text(
            "### [HIGH] alpha\n\n**Tier:** M\n\n**Description:**\nAdd the feature.\n\n"
            "**Completion criteria:**\n- [ ] Feature works | Verify: play it\n\n**Guardrails:** [SAVE]\n",
            encoding="utf-8")
        self.gated_then_dead()
        task = self.bl / "in-progress" / "001-M-alpha.md"
        b = self.agent()
        all_gates = ["compile", "preflight", "review", "qa"]
        for note in ("\n## Block report — REVIEW_BLOCKED — 2026-12-04\n- Foo.cs:12 missing null check\n",
                     "\n\n## Resume notes — attempt 1 (2026-12-04)\n- done: A\n### next\n- B\n",
                     "\n## Autonomous decisions\n- 3 retries [DECISION-REVIEW]\n",
                     "\n\n## Parked — 2026-12-04T10:00:00Z\n- Reason: budget spent\n"):
            with self.subTest(note=note.strip().split("\n")[0]):
                task.write_text(task.read_text(encoding="utf-8") + note, encoding="utf-8")
                self.assertEqual(self.ops("resume", "001", owner=b)["reusable_gates"], all_gates)
        for edit in (("Feature works", "Feature works offline"),        # a completion criterion
                     ("[SAVE]", "[SAVE] [ASYNC]"),                     # the guardrails line
                     ("### [HIGH] alpha", "### [HIGH] alpha v2")):     # the title
            with self.subTest(edit=edit[1]):
                text = task.read_text(encoding="utf-8")
                task.write_text(text.replace(*edit), encoding="utf-8")
                self.assertEqual(self.ops("resume", "001", owner=b)["reusable_gates"], [])
                task.write_text(text, encoding="utf-8")
                self.assertEqual(self.ops("resume", "001", owner=b)["reusable_gates"], all_gates)

    def test_resume_never_writes_the_real_index(self):
        """`git status` runs with --no-optional-locks and write-tree on a copy, so `resume`
        never takes index.lock (a concurrent `git add` would fail on it)."""
        self.gated_then_dead()
        later = time.time() + 30
        os.utime(self.dir / "README.md", (later, later))   # stat changed, content not: a refresh would write
        index = self.dir / ".git" / "index"
        before = index.read_bytes()
        res = self.ops("resume", "001", owner=self.agent())
        self.assertEqual(res["reusable_gates"], ["compile", "preflight", "review", "qa"])
        self.assertEqual(index.read_bytes(), before)

    def test_the_staged_tree_never_takes_the_index_lock(self):
        self.gated_then_dead()
        index = self.dir / ".git" / "index"
        before = index.read_bytes()
        lock = self.dir / ".git" / "index.lock"           # a concurrent git command holds the index
        lock.write_bytes(b"held by someone else")
        res = self.ops("resume", "001", owner=self.agent())
        self.assertEqual(res["reusable_gates"], ["compile", "preflight", "review", "qa"])
        self.assertEqual(lock.read_bytes(), b"held by someone else")
        self.assertEqual(index.read_bytes(), before)
        lock.unlink()
        self.assertEqual(res["gate_fingerprint"]["tree"], run_git(self.dir, "write-tree"))

    def test_a_loop_iteration_reuses_review_and_qa_only_with_the_source_log(self):
        """The loop's receipt check greps the source attempt's iteration log; a hand-run
        attempt has none (gate-receipts.py falls back to its session, the loop cannot)."""
        self.gated_then_dead()                            # hand-run: no BACKLOG_ITER_LOG
        loop = {"BACKLOG_LOOP_TOKEN": "tok-1", "BACKLOG_ITER_LOG": "/logs/iter-2.log"}
        b = self.agent()
        res = self.ops("resume", "001", owner=b, env_extra=loop)
        self.assertEqual(res["reusable_gates"], ["compile", "preflight"])
        self.ops("checkpoint", "001", "--step", "compile", "--reused", owner=b, env_extra=loop)
        for step in ("review", "qa"):
            self.ops("checkpoint", "001", "--step", step, "--reused", owner=b, env_extra=loop, expect_rc=1)
        # A hand-run resume of the same record still reuses them (STEP 8.0 follows the session).
        self.assertEqual(self.ops("resume", "001", owner=b)["reusable_gates"],
                         ["compile", "preflight", "review", "qa"])
        # --reused re-checks it too: a plan written by a hand-run resume does not let a loop
        # iteration skip the reviewer.
        out = subprocess.run([sys.executable, str(OPS), "checkpoint", "001", "--step", "review", "--reused"],
                             cwd=self.dir, capture_output=True, text=True,
                             env=dict({k: v for k, v in os.environ.items() if k not in SCRUB},
                                      BACKLOG_OWNER_PID=str(b.pid), **loop))
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn("left no iteration log", out.stderr)

    def test_a_loop_iteration_reuses_a_verdict_whose_attempt_had_a_log(self):
        self.gated_then_dead(env_extra={"BACKLOG_ITER_LOG": "/logs/iter-1.log"})
        loop = {"BACKLOG_LOOP_TOKEN": "tok-1", "BACKLOG_ITER_LOG": "/logs/iter-2.log"}
        b = self.agent()
        res = self.ops("resume", "001", owner=b, env_extra=loop)
        self.assertEqual(res["reusable_gates"], ["compile", "preflight", "review", "qa"])
        cp = self.ops("checkpoint", "001", "--step", "review", "--reused", owner=b, env_extra=loop)["checkpoint"]
        self.assertEqual(cp["source_attempt"], 1)

    def test_a_codex_attempt_records_no_claude_session(self):
        a = self.agent("codex")
        self.ops("start", "001", owner=a, env_extra={"CLAUDE_CODE_SESSION_ID": "inherited"})
        attempt = self.run_record()["attempts"][0]
        self.assertEqual((attempt["process"]["name"], attempt["session"]), ("codex", None))


@unittest.skipIf(os.name == "nt" or not BASH, "needs a POSIX bash")
class LoopReusedReceiptTests(unittest.TestCase):
    """run-backlog-loop.sh: a reviewer the log does not show is accepted only when
    `backlog-ops receipts` says the gate was reused AND that attempt's log shows the spawn."""

    SPAWN = '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Agent","input":{"subagent_type":"%s"}}]}}\n'

    def run_missing(self, tier, nnn, this_log, receipts):
        tmp = Path(tempfile.mkdtemp(prefix="loop-receipts-")).resolve()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        log = tmp / "iter.log"
        log.write_text("".join(self.SPAWN % n for n in this_log), encoding="utf-8")
        old = tmp / "old.log"
        old.write_text(self.SPAWN % "qa-verifier", encoding="utf-8")
        stub = tmp / "ops.py"
        stub.write_text(textwrap.dedent("""\
            import json, sys
            table = json.loads(sys.argv[-1])
            step = sys.argv[sys.argv.index("--step") + 1]
            print(json.dumps(table.get(step, {"ok": True, "reused": False, "log": None})))
            """), encoding="utf-8")
        src = LOOP_SH.read_text(encoding="utf-8")
        fns = "".join(self._extract(src, name) for name in
                      ("json_field", "has_agent_spawn", "reused_receipt_ok", "missing_gate_receipts"))
        table = json.dumps({k: dict(v, log=str(old) if v.get("log") == "OLD" else v.get("log"))
                            for k, v in receipts.items()})
        script = (f"set -u\nWORK_DIR={tmp}\nOPS={stub}\n"
                  f"python3() {{ if [ \"$1\" = \"$OPS\" ]; then command python3 \"$@\" '{table}'; "
                  f"else command python3 \"$@\"; fi; }}\n" + fns +
                  f'missing_gate_receipts "{log}" "{tier}" "{nnn}"\n')
        r = subprocess.run([BASH, "-c", script], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    @staticmethod
    def _extract(text, name):
        m = re.search(r"^%s\(\) \{" % re.escape(name), text, re.M)
        assert m, name
        end = text.index("\n}\n", m.start())
        return text[m.start(): end + 3]

    def test_reused_gate_found_in_the_attempt_that_ran_it(self):
        reused = {"qa": {"ok": True, "reused": True, "log": "OLD"}}
        self.assertEqual(self.run_missing("M", "001", ["code-reviewer"], reused), "")

    def test_everything_else_stays_missing(self):
        self.assertEqual(self.run_missing("M", "001", ["code-reviewer"], {}), "qa-verifier")
        not_reused = {"qa": {"ok": True, "reused": False, "log": "OLD"}}
        self.assertEqual(self.run_missing("M", "001", ["code-reviewer"], not_reused), "qa-verifier")
        no_spawn = {"review": {"ok": True, "reused": True, "log": "OLD"}}   # old log has qa only
        self.assertEqual(self.run_missing("M", "001", ["qa-verifier"], no_spawn), "code-reviewer")
        reused = {"qa": {"ok": True, "reused": True, "log": "OLD"}}
        self.assertEqual(self.run_missing("M", "", ["code-reviewer"], reused), "qa-verifier")
        self.assertEqual(self.run_missing("S", "001", [], {}), "code-reviewer")
        self.assertEqual(self.run_missing("XS", "001", [], {}), "")

    def test_both_controllers_wire_the_reuse_lookup(self):
        sh = LOOP_SH.read_text(encoding="utf-8")
        self.assertIn('missing_gate_receipts "$log_file" "$TASK_TIER_NOTIF" "$TASK_NNN"', sh)
        self.assertIn("export BACKLOG_ITER_LOG=$(printf '%q' \"$log\")", sh)      # task window
        self.assertIn('export BACKLOG_ITER_LOG="$log_file"', sh)                  # inline
        self.assertEqual(sh.count("export BACKLOG_AGENT_PROVIDER=claude"), 2)
        ps = LOOP_PS.read_text(encoding="utf-8")
        self.assertIn('Invoke-BacklogOps @("receipts", $taskNnn, "--step", $reusedGate)', ps)
        self.assertIn("$env:BACKLOG_ITER_LOG = $iterLog", ps)
        self.assertIn("Remove-Item Env:\\BACKLOG_ITER_LOG", ps)
        self.assertIn("$env:BACKLOG_AGENT_PROVIDER = $Provider", ps)


if __name__ == "__main__":
    unittest.main()
