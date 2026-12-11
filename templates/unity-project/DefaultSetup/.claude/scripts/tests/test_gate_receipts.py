"""Tests for gate-receipts.py — the receipt hooks and the STEP 8.0 receipt check.

The hook runs in EVERY Claude Code session of every project, so most of these pin what it
must NOT do: print, fail, write outside a checkout with a backlog, create `.git/backlog`.
`verify` must never turn "no receipt could exist" into a block (exit 6, not 5), and never
enforce receipts on a Codex / Gemini session. Every test drives the REAL script (and, for
--task, the real backlog-ops.py) in a throw-away git repo.

Run from the repo root:
    python3 -m unittest discover -s .claude/scripts/tests -p "test_gate_receipts.py" -v
"""

import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / ".claude" / "scripts"
GR = SCRIPTS / "gate-receipts.py"
OPS = SCRIPTS / "backlog-ops.py"
SETTINGS = REPO / ".claude" / "settings.json"
BASH = shutil.which("bash")

_spec = importlib.util.spec_from_file_location("gate_receipts", GR)
gr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gr)

SKELETON = "# Backlog\n\n## TODO\n\n- (none)\n\n## IN PROGRESS\n\n- (none)\n\n## DONE\n\n- (none)\n"
# Everything that could make the real environment leak into a test: the session this suite
# itself may run in, a provider override, a user-level settings.json.
SCRUB = ("CLAUDE_CODE_SESSION_ID", "CLAUDECODE", "BACKLOG_AGENT_PROVIDER", "CODEX_THREAD_ID",
         "CODEX_SESSION_ID", "CODEX_SANDBOX", "CODEX_SANDBOX_NETWORK_DISABLED", "GEMINI_CLI",
         "CLAUDE_PROJECT_DIR", "BACKLOG_OWNER_PID", "BACKLOG_LOOP_TOKEN", "BACKLOG_ITER_LOG",
         "AGENT_MODE")


def run_git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True).stdout.strip()


def stop_message(verdict):
    return '```json\n{"verdict": "%s", "findings": []}\n```' % verdict


class ReceiptTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gate-receipts-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.dir = self.tmp / "repo"
        self.dir.mkdir()
        run_git(self.dir, "init", "-q", "-b", "main")
        run_git(self.dir, "config", "user.email", "test@test.local")
        run_git(self.dir, "config", "user.name", "test")
        (self.dir / "README.md").write_text("repo\n", encoding="utf-8")
        run_git(self.dir, "add", "-A")
        run_git(self.dir, "commit", "-qm", "init")
        self.bl = self.dir / ".git" / "backlog"
        for d in ("planning", "todo", "in-progress", "done"):
            (self.bl / d).mkdir(parents=True)
        (self.bl / "BACKLOG.md").write_text(SKELETON, encoding="utf-8")
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.procs = []
        self.addCleanup(self._kill_all)

    def _kill_all(self):
        for p in self.procs:
            if p.poll() is None:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except OSError:
                    p.kill()
            p.wait()

    def env(self, **extra):
        env = {k: v for k, v in os.environ.items() if k not in SCRUB}
        env["HOME"] = str(self.home)
        env["USERPROFILE"] = str(self.home)
        env.update({k: str(v) for k, v in extra.items()})
        return env

    def install_settings(self):
        (self.dir / ".claude").mkdir(exist_ok=True)
        shutil.copy(SETTINGS, self.dir / ".claude" / "settings.json")

    def fire(self, event, session="sess-1", cwd=None, **fields):
        payload = dict({"session_id": session, "hook_event_name": event,
                        "cwd": str(cwd or self.dir)}, **fields)
        p = subprocess.run([sys.executable, str(GR), "hook"], input=json.dumps(payload),
                           cwd=cwd or self.dir, capture_output=True, text=True,
                           env=self.env(CLAUDE_PROJECT_DIR=cwd or self.dir), timeout=60)
        self.assertEqual((p.returncode, p.stdout), (0, ""), p.stderr)
        return p

    def subagent(self, agent_type, verdict="pass", session="sess-1", agent_id=None):
        aid = agent_id or "id-" + agent_type
        self.fire("SubagentStart", session, agent_id=aid, agent_type=agent_type)
        self.fire("SubagentStop", session, agent_id=aid, agent_type=agent_type,
                  last_assistant_message=stop_message(verdict))

    def verify(self, *args, expect_rc=0, session="sess-1", provider="claude", env_extra=None):
        argv = [sys.executable, str(GR), "verify", *args]
        if session:
            argv += ["--session", session]
        if provider:
            argv += ["--provider", provider]
        p = subprocess.run(argv, cwd=self.dir, capture_output=True, text=True,
                           env=self.env(**(env_extra or {})), timeout=120)
        self.assertEqual(p.returncode, expect_rc, msg=f"{argv}\n{p.stdout}\n{p.stderr}")
        return json.loads(p.stdout)

    def receipt_files(self, session="sess-1"):
        d = self.bl / "runs" / "receipts" / session
        return sorted(f.name for f in d.glob("*.json")) if d.is_dir() else []


class HookTests(ReceiptTestCase):
    def test_writes_one_receipt_per_event_under_the_git_common_dir(self):
        self.fire("SessionStart", source="startup")
        self.subagent("code-reviewer", "pass")
        names = self.receipt_files()
        self.assertEqual([n.rsplit("-", 1)[1] for n in names],
                         ["SessionStart.json", "SubagentStart.json", "SubagentStop.json"])
        stop = json.loads((self.bl / "runs" / "receipts" / "sess-1" / names[-1]).read_text())
        self.assertEqual((stop["agent_type"], stop["verdict"], stop["session_id"]),
                         ("code-reviewer", "pass", "sess-1"))
        self.assertEqual(len(stop["message_sha"]), 16)
        self.assertEqual(run_git(self.dir, "status", "--porcelain"), "")   # nothing in the tree

    def test_silent_and_exit_0_on_garbage(self):
        for raw in ("", "not json", "[1, 2]", '{"hook_event_name": "Stop"}'):
            p = subprocess.run([sys.executable, str(GR), "hook"], input=raw, cwd=self.dir,
                               capture_output=True, text=True, env=self.env(), timeout=60)
            self.assertEqual((p.returncode, p.stdout), (0, ""), raw)
        self.assertFalse((self.bl / "runs").exists())

    def test_no_backlog_writes_nothing_and_creates_no_backlog_dir(self):
        shutil.rmtree(self.bl)
        self.fire("SessionStart")
        self.subagent("code-reviewer")
        self.assertFalse(self.bl.exists())

    def test_outside_git_writes_nothing(self):
        outside = self.tmp / "plain"
        outside.mkdir()
        self.fire("SubagentStop", cwd=outside, agent_type="code-reviewer")
        self.assertEqual(list(outside.iterdir()), [])

    def test_linked_worktree_writes_into_the_shared_backlog(self):
        wt = self.tmp / "repo-agent-main"
        run_git(self.dir, "worktree", "add", "-q", "-b", "agent/dev-main", str(wt))
        self.fire("SessionStart", session="wt-sess", cwd=wt)
        self.assertEqual(len(self.receipt_files("wt-sess")), 1)

    def test_session_start_prunes_old_sessions_only(self):
        old = self.bl / "runs" / "receipts" / "old-sess"
        recent = self.bl / "runs" / "receipts" / "recent-sess"
        for d in (old, recent):
            d.mkdir(parents=True)
            (d / "1-1-SessionStart.json").write_text("{}\n", encoding="utf-8")
        stale = time.time() - 40 * 86400
        os.utime(old, (stale, stale))
        self.fire("SessionStart", session="new-sess")
        self.assertFalse(old.exists())
        self.assertTrue(recent.exists())
        self.assertEqual(len(self.receipt_files("new-sess")), 1)

    def test_verdict_extraction(self):
        self.assertEqual(gr.extract_verdict(stop_message("block")), "block")
        self.assertEqual(gr.extract_verdict('{"status": "FAIL"}'), "fail")
        self.assertIsNone(gr.extract_verdict("no json here"))

    def test_hook_is_fast(self):
        start = time.time()
        self.fire("SubagentStop", agent_type="code-reviewer", last_assistant_message="x")
        self.assertLess(time.time() - start, 5.0)   # the settings.json timeout is 10 s


@unittest.skipIf(os.name == "nt" or not BASH, "needs a POSIX bash")
class SettingsHookCommandTests(ReceiptTestCase):
    """The exact command the shipped settings.json runs."""

    def commands(self, event):
        data = json.loads(SETTINGS.read_text(encoding="utf-8"))
        return [h for g in data["hooks"].get(event, []) for h in g.get("hooks", [])]

    def gate_command(self, event):
        found = [h for h in self.commands(event) if gr.HOOK_SCRIPT in h["command"]]
        self.assertEqual(len(found), 1, event)
        return found[0]

    def test_settings_ship_the_three_hooks_next_to_the_existing_ones(self):
        for event in gr.HOOK_EVENTS:
            h = self.gate_command(event)
            self.assertLessEqual(h["timeout"], 10)
            self.assertTrue(h["command"].rstrip().endswith("|| true"))
            self.assertIn(" hook", h["command"])
        session_start = [h["command"] for h in self.commands("SessionStart")]
        self.assertTrue(any("ezg_base.py\" session-context" in c for c in session_start))
        self.assertTrue(any("ezg_base.py\" guard" in h["command"] for h in self.commands("PreToolUse")))

    def test_shipped_command_records_and_never_fails(self):
        (self.dir / ".claude" / "scripts").mkdir(parents=True)
        cmd = self.gate_command("SubagentStop")["command"]
        payload = json.dumps({"session_id": "cmd-sess", "hook_event_name": "SubagentStop",
                              "agent_id": "a", "agent_type": "qa-verifier",
                              "last_assistant_message": stop_message("warn")})
        env = self.env(CLAUDE_PROJECT_DIR=self.dir)
        # The script is not there (a branch that predates it): silent no-op.
        p = subprocess.run([BASH, "-c", cmd], input=payload, cwd=self.dir, capture_output=True,
                           text=True, env=env, timeout=60)
        self.assertEqual((p.returncode, p.stdout, self.receipt_files("cmd-sess")), (0, "", []))
        shutil.copy(GR, self.dir / ".claude" / "scripts" / gr.HOOK_SCRIPT)
        p = subprocess.run([BASH, "-c", cmd], input=payload, cwd=self.dir, capture_output=True,
                           text=True, env=env, timeout=60)
        self.assertEqual((p.returncode, p.stdout), (0, ""))
        self.assertEqual(len(self.receipt_files("cmd-sess")), 1)

    def test_settings_are_detected_as_configured(self):
        self.assertFalse(gr.hooks_configured(str(self.dir)))
        self.install_settings()
        self.assertTrue(gr.hooks_configured(str(self.dir)))


class VerifyTests(ReceiptTestCase):
    def setUp(self):
        super().setUp()
        self.install_settings()
        self.fire("SessionStart", source="startup")

    def test_required_gates_per_tier(self):
        self.assertEqual(self.verify("--tier", "XS")["required"], [])
        self.subagent("code-reviewer")
        self.assertEqual(self.verify("--tier", "S")["missing"], [])
        res = self.verify("--tier", "M", expect_rc=5)
        self.assertEqual(res["missing"], ["qa-verifier"])
        self.subagent("qa-verifier", "warn")
        res = self.verify("--tier", "L")
        self.assertEqual([r["agent_type"] for r in res["receipts"]], ["code-reviewer", "qa-verifier"])
        self.assertEqual(res["receipts"][1]["verdict"], "warn")

    def test_conditional_gates_and_no_diff(self):
        self.subagent("code-reviewer")
        res = self.verify("--tier", "XS", "--gates", "security-auditor", expect_rc=5)
        self.assertEqual(res["missing"], ["security-auditor"])
        self.subagent("security-auditor")
        self.verify("--tier", "S", "--gates", "security-auditor,performance-reviewer", expect_rc=5)
        res = self.verify("--tier", "M", "--no-diff", expect_rc=5)
        self.assertEqual(res["required"], ["qa-verifier"])
        self.subagent("qa-verifier")
        self.verify("--tier", "M", "--no-diff")

    def test_receipts_of_another_session_never_count(self):
        self.fire("SessionStart", session="other")
        self.subagent("code-reviewer", session="other")
        self.verify("--tier", "S", expect_rc=5)

    def test_session_without_session_start_is_legacy_not_missing(self):
        res = self.verify("--tier", "M", session="late-sess", expect_rc=6)
        self.assertTrue(res["legacy"])
        self.assertIn("did not run in this session", res["reason"])

    def test_settings_without_the_hooks_is_legacy(self):
        (self.dir / ".claude" / "settings.json").unlink()
        res = self.verify("--tier", "S", session="never", expect_rc=6)
        self.assertIn("not in .claude/settings.json", res["reason"])

    def test_no_session_id_is_legacy(self):
        res = self.verify("--tier", "S", session=None, expect_rc=6)
        self.assertIn("no session id", res["reason"])
        # The session id comes from Claude Code's environment when not passed.
        self.subagent("code-reviewer")
        self.verify("--tier", "S", session=None, env_extra={"CLAUDE_CODE_SESSION_ID": "sess-1"})

    def test_cli_without_subagent_type_is_legacy(self):
        self.fire("SubagentStop", agent_id="x", last_assistant_message="done")
        res = self.verify("--tier", "S", expect_rc=6)
        self.assertIn("agent type", res["reason"])

    def test_non_claude_sessions_are_never_enforced(self):
        res = self.verify("--tier", "M", provider="codex")
        self.assertEqual((res["ok"], res["enforced"]), (True, False))
        res = self.verify("--tier", "M", provider=None, env_extra={"BACKLOG_AGENT_PROVIDER": "gemini"})
        self.assertEqual((res["provider"], res["enforced"]), ("gemini", False))
        res = self.verify("--tier", "M", provider=None, env_extra={"BACKLOG_AGENT_PROVIDER": "claude"},
                          expect_rc=5)
        self.assertEqual(res["provider_source"], "env:BACKLOG_AGENT_PROVIDER")

    def test_receipts_lists_the_session(self):
        self.subagent("code-reviewer")
        p = subprocess.run([sys.executable, str(GR), "receipts", "--session", "sess-1"], cwd=self.dir,
                           capture_output=True, text=True, env=self.env(), timeout=60)
        events = [r["event"] for r in json.loads(p.stdout)]
        self.assertEqual(events, ["SessionStart", "SubagentStart", "SubagentStop"])

    def test_bad_tier_is_a_usage_error(self):
        p = subprocess.run([sys.executable, str(GR), "verify", "--tier", "XL"], cwd=self.dir,
                           capture_output=True, text=True, env=self.env(), timeout=60)
        self.assertEqual(p.returncode, 2)


class ProviderTests(unittest.TestCase):
    """The nearest agent above the call decides; env markers only when the table says nothing."""

    def table(self, *chain):
        t, pid = {}, 100
        t[pid] = [pid + 1, "python3", ""]
        for name, args in chain:
            pid += 1
            t[pid] = [pid + 1, name, args]
        return t

    def test_nearest_agent_wins(self):
        t = self.table(("zsh", ""), ("codex", ""), ("bash", ""), ("claude", ""))
        self.assertEqual(gr.ancestor_agent(t, pid=100), "codex")
        self.assertEqual(gr.ancestor_agent(self.table(("bash", ""), ("claude", "")), pid=100), "claude")

    def test_npm_launches_and_native_codex_binaries(self):
        node = ("node", "node /usr/lib/node_modules/@anthropic-ai/claude-code/cli.js -p")
        self.assertEqual(gr.ancestor_agent(self.table(("sh", ""), node), pid=100), "claude")
        gem = ("node", "node C:\\npm\\node_modules\\@google\\gemini-cli\\dist\\index.js")
        self.assertEqual(gr.ancestor_agent(self.table(gem), pid=100), "gemini")
        self.assertEqual(gr.ancestor_agent(self.table(("codex-x86_64-pc-windows-msvc", "")), pid=100), "codex")
        self.assertIsNone(gr.ancestor_agent(self.table(("node", ""), ("explorer", "")), pid=100))
        self.assertIsNone(gr.ancestor_agent(self.table(("claudette", "")), pid=100))

    def test_env_markers_and_override(self):
        empty = {100: [1, "python3", ""]}
        self.assertEqual(gr.detect_provider({"CLAUDECODE": "1"}, empty), ("claude", "env-marker"))
        self.assertEqual(gr.detect_provider({"GEMINI_CLI": "1"}, empty), ("gemini", "env-marker"))
        self.assertEqual(gr.detect_provider({"CLAUDECODE": "1", "CODEX_THREAD_ID": "t"}, empty),
                         (None, "unknown"))       # ambiguous: never enforce
        self.assertEqual(gr.detect_provider({}, empty), (None, "unknown"))
        forced = {"BACKLOG_AGENT_PROVIDER": "Codex", "CLAUDECODE": "1"}
        self.assertEqual(gr.detect_provider(forced, self.table(("claude", ""))),
                         ("codex", "env:BACKLOG_AGENT_PROVIDER"))


@unittest.skipIf(os.name == "nt", "POSIX process table only")
class TaskScopeTests(ReceiptTestCase):
    """--task: only the current attempt's receipts count, plus those of the attempt a reused
    gate really ran in (backlog-ops.py receipts)."""

    def agent(self):
        p = subprocess.Popen(["sleep", "300"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        self.procs.append(p)
        time.sleep(0.15)
        return p

    def kill(self, p):
        os.killpg(p.pid, signal.SIGKILL)
        p.wait()

    def ops(self, *args, owner=None, session=None, log=None, expect_rc=0):
        extra = {}
        if owner is not None:
            extra["BACKLOG_OWNER_PID"] = owner.pid
        if session:
            extra["CLAUDE_CODE_SESSION_ID"] = session
        if log:
            extra["BACKLOG_ITER_LOG"] = log
        p = subprocess.run([sys.executable, str(OPS), *args], cwd=self.dir, capture_output=True,
                           text=True, env=self.env(**extra), timeout=120)
        self.assertEqual(p.returncode, expect_rc, msg=f"{args}\n{p.stdout}\n{p.stderr}")
        return json.loads(p.stdout)

    def queue_m_task(self):
        name = "001-M-alpha.md"
        (self.bl / "todo" / name).write_text("### [HIGH] alpha\n\n**Tier:** M\n\nbody\n", encoding="utf-8")
        text = (self.bl / "BACKLOG.md").read_text(encoding="utf-8")
        text = text.replace("## TODO\n\n- (none)\n", f"## TODO\n\n- [HIGH] [M] [alpha](backlog/todo/{name})\n", 1)
        (self.bl / "BACKLOG.md").write_text(text, encoding="utf-8")

    def setUp(self):
        super().setUp()
        self.install_settings()
        self.queue_m_task()

    def test_receipts_from_before_the_attempt_do_not_count(self):
        self.fire("SessionStart", session="hand")
        self.subagent("code-reviewer", session="hand")       # an earlier task of this session
        self.subagent("qa-verifier", session="hand")
        time.sleep(gr.SINCE_SLACK_S + 1.1)
        a = self.agent()
        self.ops("start", "001", owner=a, session="hand")
        res = self.verify("--tier", "M", "--task", "001", session="hand", expect_rc=5)
        self.assertEqual(res["missing"], ["code-reviewer", "qa-verifier"])
        self.assertIsNotNone(res["since"])
        self.subagent("code-reviewer", session="hand")
        self.subagent("qa-verifier", session="hand")
        self.verify("--tier", "M", "--task", "001", session="hand")

    def test_a_reused_gate_counts_with_the_receipts_of_the_attempt_that_ran_it(self):
        a = self.agent()
        self.ops("start", "001", owner=a, session="sess-A")
        self.fire("SessionStart", session="sess-A")
        (self.dir / "feature.cs").write_text("done\n", encoding="utf-8")
        run_git(self.dir, "add", "-A")
        self.subagent("code-reviewer", session="sess-A")
        self.subagent("qa-verifier", session="sess-A")
        for step, result in (("implemented", None), ("compile", "pass"), ("preflight", "pass"),
                             ("review", "pass"), ("qa", "pass")):
            self.ops("checkpoint", "001", "--step", step, *(["--result", result] if result else []), owner=a)
        self.kill(a)

        b = self.agent()
        res = self.ops("resume", "001", owner=b, session="sess-B")
        self.assertEqual(res["reusable_gates"], ["compile", "preflight", "review", "qa"])
        self.fire("SessionStart", session="sess-B")
        # Not recorded as reused yet: this attempt has no receipt of its own.
        res = self.verify("--tier", "M", "--task", "001", session="sess-B", expect_rc=5)
        self.assertEqual(res["missing"], ["code-reviewer", "qa-verifier"])
        self.ops("checkpoint", "001", "--step", "review", "--reused", owner=b)
        self.ops("checkpoint", "001", "--step", "qa", "--reused", owner=b)
        res = self.verify("--tier", "M", "--task", "001", session="sess-B")
        self.assertEqual([r["reused"]["session"] for r in res["receipts"]], ["sess-A", "sess-A"])
        # A conditional reviewer the original attempt never ran stays missing.
        res = self.verify("--tier", "M", "--task", "001", "--gates", "security-auditor",
                          session="sess-B", expect_rc=5)
        self.assertEqual(res["missing"], ["security-auditor"])


if __name__ == "__main__":
    unittest.main()
