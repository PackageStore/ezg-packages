"""Tests for campaign.py (/campaign) — những hợp đồng controller dựa vào trong template EZG.

- coverage map: dòng pending / N/A / đã ground (cùng cách đọc với planning-audit.py)
- notify: cờ --title / --description (-TitleOverride / -DescriptionOverride) + 7 event CAMPAIGN_* có ở cả hai
  twin notify.sh / notify.ps1 (notify.sh chạy thật ở dry-run; notify.ps1 kiểm tĩnh khi máy không có pwsh)
- loop runner: tham số gửi cho run-backlog-loop.sh / run-backlog-loop-claude.ps1, effort xhigh/max hợp lệ ở core
- Discord: doctor đọc DISCORD_* giống discord-send.sh (placeholder, .env thắng env, giá trị rỗng = tắt)
- config ở `.claude/project/campaign.json` (của project), commit thiết kế theo format EZG

Run from the repo root:
    python3 -m unittest discover -s .claude/scripts/tests -p "test_campaign.py" -v
"""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / ".claude" / "scripts"
BASH = shutil.which("bash")
CAMPAIGN_EVENTS = ("CAMPAIGN_STARTED", "CAMPAIGN_PHASE_PLANNED", "CAMPAIGN_PHASE_DONE", "CAMPAIGN_WAITING",
                   "CAMPAIGN_STUCK", "CAMPAIGN_DONE", "CAMPAIGN_STOPPED")


def load_campaign():
    spec = importlib.util.spec_from_file_location("campaign", SCRIPTS / "campaign.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


campaign = load_campaign()


def temp_repo(test) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="campaign-"))
    test.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
    root = tmp / "repo"
    (root / ".claude").mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    return root.resolve()  # macOS: /var -> /private/var, Repo() resolves too


class CoverageTests(unittest.TestCase):
    def test_pending_na_and_grounded_rows(self):
        C = load_campaign()
        root = temp_repo(self)
        p = root / "Game-Coverage.md"
        p.write_text("| GDD section | Work item | Phase | Task |\n|---|---|---|---|\n"
                     "| A | 10.1 X | 1 | 20261202T100000-01-M-x.md |\n"
                     "| A | 10.1 Y | 2 | pending |\n"
                     "| B | 10.1 Z | 3 | - |\n"
                     "| C | N/A — lore only | - | - |\n", encoding="utf-8")
        cov = C.parse_coverage(p)
        self.assertTrue(cov["ok"])
        self.assertEqual((cov["pending"], cov["na"]), (2, 1))
        self.assertEqual(cov["grounded"], ["20261202T100000-01-M-x.md"])
        self.assertEqual(cov["batches"], ["20261202T100000"])
        self.assertEqual(cov["pending_phases"], ["2", "3"])

    def test_missing_work_item_column(self):
        C = load_campaign()
        root = temp_repo(self)
        p = root / "x.md"
        p.write_text("| a | b |\n|---|---|\n| 1 | 2 |\n", encoding="utf-8")
        self.assertFalse(C.parse_coverage(p)["ok"])


class NotifyCommandTests(unittest.TestCase):
    def test_title_and_description_flags_on_both_twins(self):
        C = load_campaign()
        root = temp_repo(self)
        (root / ".claude" / "scripts").mkdir()
        for name in ("notify.sh", "notify.ps1"):
            (root / ".claude" / "scripts" / name).write_text("", encoding="utf-8")
        repo = C.Repo(root)
        old = C.IS_WINDOWS
        try:
            C.IS_WINDOWS = False
            sh = C.notify_command(repo, "CAMPAIGN_STARTED", "T", "d", title="t1", description="d1", progress="1/2")
            C.IS_WINDOWS = True
            ps = C.notify_command(repo, "CAMPAIGN_STARTED", "T", "d", title="t1", description="d1")
        finally:
            C.IS_WINDOWS = old
        self.assertEqual(sh[:2], ["bash", str(root / ".claude" / "scripts" / "notify.sh")])
        for flag, value in (("--title", "t1"), ("--description", "d1"), ("--progress", "1/2")):
            self.assertEqual(sh[sh.index(flag) + 1], value)
        self.assertEqual(ps[ps.index("-TitleOverride") + 1], "t1")
        self.assertEqual(ps[ps.index("-DescriptionOverride") + 1], "d1")

    def test_unknown_field_rejected(self):
        C = load_campaign()
        with self.assertRaises(KeyError):
            C.notify_command(C.Repo(temp_repo(self)), "X", nope="1")


@unittest.skipUnless(BASH, "cần bash")
class NotifyShTwinTests(unittest.TestCase):
    """notify.sh thật, NOTIFY_DRY_RUN=1: mỗi event CAMPAIGN_* có tiêu đề riêng, override thay được text."""

    def run_notify(self, *args):
        tmp = Path(tempfile.mkdtemp(prefix="campaign-notify-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        scripts = tmp / "repo" / ".claude" / "scripts"
        scripts.mkdir(parents=True)
        for name in ("notify.sh", "discord-send.sh", "project_profile.py"):
            shutil.copy2(SCRIPTS / name, scripts / name)
        env = {k: v for k, v in os.environ.items() if not k.startswith("DISCORD_")}
        env["NOTIFY_DRY_RUN"] = "1"
        r = subprocess.run([BASH, str(scripts / "notify.sh"), *args], capture_output=True, text=True,
                           encoding="utf-8", env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def test_every_campaign_event_has_its_own_title(self):
        for ev in CAMPAIGN_EVENTS:
            with self.subTest(ev):
                embed = self.run_notify("--event", ev, "--task", "Campaign", "--details", "x", "--project", "P")
                self.assertNotIn("Automation Event", embed["title"])
                self.assertIn("Campaign", embed["title"])

    def test_title_and_description_override(self):
        embed = self.run_notify("--event", "TASK_RECOVERING", "--task", "T", "--project", "P",
                                "--title", "🛠️ Custom", "--description", "Custom sentence")
        self.assertEqual(embed["title"], "P: 🛠️ Custom")
        self.assertIn("Custom sentence", embed["description"])
        self.assertEqual(embed["color"], 15105570)  # màu vẫn theo event


class NotifyPs1ParityTests(unittest.TestCase):
    """Kiểm tĩnh (chạy được không cần pwsh): bảng event CAMPAIGN_* + cờ override của notify.ps1 khớp notify.sh."""

    def sh_table(self):
        text = (SCRIPTS / "notify.sh").read_text(encoding="utf-8")
        return {m.group(1): (m.group(2), m.group(3)) for m in re.finditer(
            r'^\s{2}(CAMPAIGN_\w+)\)\n\s+TITLE="([^"]*)"\n\s+DESCRIPTION="([^"]*)"', text, re.M)}

    def ps_table(self):
        text = (SCRIPTS / "notify.ps1").read_bytes().decode("utf-8-sig")
        return {m.group(1): (m.group(2), m.group(3)) for m in re.finditer(
            r'^\s{4}"(CAMPAIGN_\w+)" \{\n\s+\$title = "([^"]*)"\n\s+\$description = "([^"]*)"', text, re.M)}

    def test_event_tables_match(self):
        sh, ps = self.sh_table(), self.ps_table()
        self.assertEqual(sorted(sh), sorted(CAMPAIGN_EVENTS))
        self.assertEqual(sh, ps)

    def test_override_parameters(self):
        ps = (SCRIPTS / "notify.ps1").read_bytes().decode("utf-8-sig")
        self.assertIn("[string]$TitleOverride = \"\"", ps)
        self.assertIn("[string]$DescriptionOverride = \"\"", ps)
        self.assertIn("if ($TitleOverride) { $title = $TitleOverride }", ps)
        self.assertIn("if ($DescriptionOverride) { $description = $DescriptionOverride }", ps)


class LoopCommandTests(unittest.TestCase):
    def test_posix_and_windows_runner_args(self):
        C = load_campaign()
        root = temp_repo(self)
        cfg = C.deep_merge(C.DEFAULTS, {})
        repo = C.Repo(root)
        env_backup = os.environ.pop("CAMPAIGN_LOOP_CMD", None)
        try:
            sh = C.build_loop_cmd(repo, cfg, windows=False)
            ps = C.build_loop_cmd(repo, cfg, windows=True)
        finally:
            if env_backup is not None:
                os.environ["CAMPAIGN_LOOP_CMD"] = env_backup
        self.assertEqual(sh[:2], ["bash", str(root / ".claude" / "scripts" / "run-backlog-loop.sh")])
        self.assertEqual(sh[2:], ["--inline", "--model", "opus", "--effort", "xhigh", "--thinking-tokens", "0",
                                  "--mode", "current"])
        self.assertIn(str(root / ".claude" / "scripts" / "run-backlog-loop-claude.ps1"), ps)
        self.assertEqual(ps[ps.index("-Effort") + 1], "xhigh")
        self.assertEqual(ps[ps.index("-Mode") + 1], "Current")

    def test_loop_core_accepts_campaign_efforts(self):
        core = (SCRIPTS / "run-backlog-loop-core.ps1").read_text(encoding="utf-8")
        m = re.search(r'\[ValidateSet\(([^)]*)\)\]\s*\n\s*\[string\]\$ReasoningEffort', core)
        self.assertIsNotNone(m)
        allowed = re.findall(r'"([^"]*)"', m.group(1))
        C = load_campaign()
        for effort in C.EFFORTS:
            self.assertIn(effort, allowed)

    def test_claude_only_runtime(self):
        C = load_campaign()
        for name in ("campaign_provider", "codex_route", "codex_exec_pipeline"):
            self.assertFalse(hasattr(C, name), name)


class DiscordStatusTests(unittest.TestCase):
    def status(self, env_text=None, **process_env):
        C = load_campaign()
        root = temp_repo(self)
        if env_text is not None:
            (root / ".env").write_text(env_text, encoding="utf-8")
        saved = {k: os.environ.pop(k, None) for k in C.DISCORD_ENV_KEYS}
        os.environ.update(process_env)
        try:
            return C.discord_status(C.Repo(root))
        finally:
            for k in C.DISCORD_ENV_KEYS:
                os.environ.pop(k, None)
                if saved[k] is not None:
                    os.environ[k] = saved[k]

    def test_nothing_configured(self):
        ok, why = self.status()
        self.assertFalse(ok)
        self.assertIn("DISCORD_BOT_TOKEN", why)

    def test_placeholder_token(self):
        self.assertFalse(self.status("DISCORD_BOT_TOKEN=YOUR_DISCORD_BOT_TOKEN_HERE\nDISCORD_CHANNELS=123\n")[0])

    def test_token_without_valid_ids(self):
        ok, why = self.status("DISCORD_BOT_TOKEN=abc\nDISCORD_DEVELOPERS=DEVELOPER_USER_ID_1\n")
        self.assertFalse(ok)
        self.assertIn("DISCORD_DEVELOPERS", why)

    def test_env_file_formats(self):
        ok, why = self.status('﻿export DISCORD_BOT_TOKEN="abc" # bot\r\nDISCORD_CHANNELS=111, 222 # two\r\n')
        self.assertTrue(ok, why)
        self.assertIn("2 channel(s)", why)

    def test_env_file_wins_and_empty_value_disables(self):
        self.assertFalse(self.status("DISCORD_BOT_TOKEN=\n", DISCORD_BOT_TOKEN="abc", DISCORD_CHANNELS="1")[0])
        self.assertTrue(self.status(None, DISCORD_BOT_TOKEN="abc", DISCORD_DEVELOPERS="42")[0])


class UsageLimitTests(unittest.TestCase):
    LIMIT = ('{"type":"result","subtype":"success","is_error":true,"terminal_reason":"api_error",'
             '"result":"You\'ve hit your 5-hour limit \u00b7 resets 3:20pm (Asia/Saigon)"}')

    def test_a_hit_limit_is_a_usage_wall_not_a_transient_error(self):
        C = load_campaign()
        run = C.ClaudeRun(Path("x.jsonl"))
        for text, kind in ((self.LIMIT, "usage"),
                           ('{"type":"result","result":"You\'ve hit your weekly limit \u00b7 resets Dec 9, 3am"}', "usage"),
                           ('{"type":"result","result":"You\'ve hit your limit \u00b7 resets 7pm"}', "usage"),
                           ('{"type":"result","result":"You\'ve hit your session limit - resets 7:40pm"}', "usage"),
                           ('{"terminal_reason":"api_error","api_error":"usage_limit_reached","result":"x"}', "usage"),
                           ('{"type":"result","terminal_reason":"api_error","result":"Connection closed mid-response"}', "transient"),
                           ('{"type":"result","result":"API Error: Overloaded"}', "transient"),
                           ('{"type":"result","result":"the test hit your breakpoint; the limit is 5"}', "unknown")):
            run.result_line = text
            self.assertEqual(C.failure_kind(run), kind, text)
        import datetime as dt
        delay = C.limit_reset_delay(0, "You've hit your 5-hour limit \u00b7 resets 3:20pm (Asia/Saigon)",
                                    dt.datetime(2026, 12, 5, 13, 54))
        self.assertEqual(delay, 86 * 60 + 120)

    def test_loop_twins_know_the_same_wall(self):
        sh = (SCRIPTS / "run-backlog-loop.sh").read_text(encoding="utf-8")
        ps = (SCRIPTS / "run-backlog-loop-core.ps1").read_text(encoding="utf-8")
        self.assertIn("hit your ([[:alnum:]_-]+ ){0,3}limit", sh)
        self.assertEqual(sh.count('grep -Eiq "$USAGE_LIMIT_PATTERN"'), 2)
        self.assertIn(r"hit your (?:[\w-]+ ){0,3}limit", ps)
        if shutil.which("bash"):
            pattern = re.search(r"^USAGE_LIMIT_PATTERN='([^']+)'", sh, re.M).group(1)
            for text, hit in (("You've hit your 5-hour limit", True), ("You've hit your limit", True),
                              ("Session limit reached", True), ("Connection closed mid-response", False)):
                r = subprocess.run(["bash", "-c", 'printf %s "$1" | grep -Eiq "$2"', "_", text, pattern])
                self.assertEqual(r.returncode == 0, hit, text)


class UsageWait(unittest.TestCase):
    """Controller.wait_for_usage: a closed limit is looked at every usageProbeMinutes (a run slept 12 h past it)."""

    def wait(self, delay, probes=(), minutes=30, stop_at=None, clock_jump=0):
        probes, naps, events, models = list(probes), [], [], []
        clock = [1_000_000.0]
        with tempfile.TemporaryDirectory() as d:
            class Ctl:
                cfg = {"usageProbeMinutes": minutes}
                usage_probe_step = campaign.Controller.usage_probe_step

                def sleep(self, s, *_):
                    naps.append(int(s))
                    clock[0] += s + clock_jump
                    return stop_at is None or len(naps) < stop_at

                def run_claude_once(self, prompt, model, effort, label, *_):
                    models.append((model, effort, label))
                    run = campaign.ClaudeRun(Path(d) / "probe.jsonl")
                    run.log.write_text("x", encoding="utf-8")
                    kind = probes.pop(0) if probes else "closed"
                    if kind == "stopped":
                        run.stopped = True
                    elif kind == "open":
                        run.result = {"subtype": "success", "result": "OK"}
                    else:
                        text = "Overloaded" if kind == "blip" else "You've hit your usage limit"
                        run.result = {"subtype": "error_during_execution", "is_error": True, "result": text}
                        run.result_line = json.dumps(run.result)
                        run.reset_at = clock[0] + kind if isinstance(kind, int) else 0
                    return run

                def event(self, kind, msg, *_):
                    events.append(kind)
            with mock.patch.object(campaign, "now", lambda: clock[0]):
                ok = campaign.Controller.wait_for_usage(Ctl(), delay, "opus")
            self.assertEqual(list(Path(d).iterdir()), [])  # a probe leaves no session log behind
        return ok, naps, events, models

    def test_goes_on_as_soon_as_the_limit_opens(self):
        ok, naps, events, models = self.wait(43200, ["closed", "blip", "open"])
        self.assertEqual((ok, naps, events), (True, [1800] * 3, ["LIMIT_OPEN"]))
        self.assertEqual(models[0], ("opus", "low", "usage-probe"))

    def test_waits_to_the_reset_while_it_stays_closed(self):
        self.assertEqual(self.wait(4000)[:3], (True, [1800, 1800, 400], []))
        self.assertEqual(self.wait(1500), (True, [1500], [], []))       # shorter than one step: no probe
        self.assertEqual(self.wait(9000, minutes=0), (True, [9000], [], []))

    def test_an_earlier_reset_in_the_answer_shortens_the_wait(self):
        self.assertEqual(self.wait(43200, [600])[1], [1800, 720])       # 10 min + the 2 min slack

    def test_a_stop_ends_it_and_a_sleeping_computer_does_not_stretch_it(self):
        self.assertEqual(self.wait(9000, stop_at=2)[:2], (False, [1800, 1800]))
        self.assertFalse(self.wait(9000, ["stopped"])[0])
        self.assertEqual(self.wait(9000, clock_jump=8000)[1], [1800])


class TerminalLaunch(unittest.TestCase):
    """A Terminal.app started by the launcher keeps the caller's environment for every later window: a test's
    fake claude, no waits and no notices must never reach it (a real run was lost to that)."""

    def setUp(self):
        self.calls = []
        self.saved = (campaign.IS_MAC, campaign.shutil.which, campaign.subprocess.run, dict(os.environ))
        campaign.IS_MAC = True
        campaign.shutil.which = lambda name: "/usr/bin/" + name
        campaign.subprocess.run = lambda args, **kw: (self.calls.append((args, kw)),
                                                      subprocess.CompletedProcess(args, 0))[1]
        for k in list(os.environ):
            if k.startswith("CAMPAIGN_") or k == "FAKE_SCENARIO":
                del os.environ[k]

    def tearDown(self):
        campaign.IS_MAC, campaign.shutil.which, campaign.subprocess.run, env = self.saved
        os.environ.clear()
        os.environ.update(env)

    def test_never_from_a_process_with_test_overrides(self):
        for key, value in (("CAMPAIGN_SIMPLE_CLAUDE_CMD", "[\"fake.py\"]"), ("CAMPAIGN_SLEEP_SCALE", "0"),
                           ("CAMPAIGN_NO_NOTIFY", "1"), ("CAMPAIGN_NO_TERMINAL", "1")):
            os.environ[key] = value
            self.assertFalse(campaign.terminal_launch(Path("/p"), ["py", "run"]), key)
            del os.environ[key]
        self.assertEqual(self.calls, [])
        os.environ["CAMPAIGN_SLEEP_SCALE"] = "1"
        self.assertEqual(campaign.test_overrides(), [])

    def test_scrubbed_environment_and_command(self):
        os.environ["CAMPAIGN_STATE_DIR"] = "/x"   # not an override, still never handed on
        # a macOS path on every host: Path("/p q") is "\p q" on Windows
        self.assertTrue(campaign.terminal_launch(PurePosixPath("/p q"), ["py", "run"]))
        (args, kw), = self.calls
        self.assertEqual(args[:2], ["osascript", "-"])
        self.assertFalse([k for k in kw["env"] if k.startswith("CAMPAIGN_")])
        for k in campaign.SCRUB_ENV:
            self.assertIn(f"-u {k} ", args[2])
        self.assertTrue(args[2].startswith("cd '/p q' && env -u "), args[2])
        self.assertTrue(args[2].endswith(" py run"), args[2])

    def test_warning_names_the_overrides(self):
        self.assertEqual(campaign.test_override_warning(), "")
        os.environ["CAMPAIGN_SIMPLE_CLAUDE_CMD"] = "fake"
        self.assertIn("CAMPAIGN_SIMPLE_CLAUDE_CMD", campaign.test_override_warning())


class ConfigAndPromptTests(unittest.TestCase):
    def test_config_is_project_owned(self):
        C = load_campaign()
        root = temp_repo(self)
        self.assertEqual(C.Repo(root).config_path, root / ".claude" / "project" / "campaign.json")

    def test_design_commit_format(self):
        C = load_campaign()
        self.assertRegex(C.DESIGN_COMMIT_PREFIX + " Campaign plan X", r"^[+*#] [A-Z][A-Za-z]+: \S")

    def test_plan_prompt_calls_the_planning_skill_and_its_gates(self):
        C = load_campaign()
        root = temp_repo(self)
        (root / "GDD").mkdir()
        (root / "GDD" / "README.md").write_text("# GDD\n", encoding="utf-8")
        repo = C.Repo(root)
        cfg = C.deep_merge(C.DEFAULTS, {})
        prompt = C.build_plan_prompt(repo, cfg, {"feature": "Game"}, "run-1")
        self.assertTrue(prompt.startswith("/planning-system "))
        self.assertIn("campaign: run-1", prompt)
        self.assertIn("decisions: owner-delegated", prompt)
        self.assertIn(".claude/scripts/planning-audit.py <batchTS> --coverage TechSpec/Game-Coverage.md "
                      "--owner-delegated", prompt)
        self.assertIn("CAMPAIGN_PLAN_RESULT:", prompt)
        self.assertIn("keeps the `[POLISH]` criterion", prompt)


if __name__ == "__main__":
    unittest.main()
