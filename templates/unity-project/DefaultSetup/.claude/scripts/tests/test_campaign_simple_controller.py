"""Regression tests of .claude/scripts/campaign-simple.py -- the deterministic parts only.

The controller trusts no model for its decisions, so each is pinned here:
  - validate_batch: what a planner output must look like before a single task runs (test specs included);
  - decide: the next step, derived from the task list + section map every turn;
  - compile_evidence / test_evidence: whether the session REALLY checked the compile after its last C# edit
    and then ran the WHOLE EditMode + PlayMode suite green, read from the stream log (the session's own
    claim never counts);
  - test_file_problems: the task's test file asserts every spec; earlier tasks' tests and the boot smoke
    are left alone;
  - the test scaffold, the prompt templates, and the Discord report (same fields and rounding as the loop).

Run from the repo root:
    python3 -m unittest discover -s .claude/scripts/tests -p "test_campaign_simple_controller.py" -v
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SCRIPTS = Path(os.environ.get("CAMPAIGN_SCRIPTS_DIR") or HERE.parent).resolve()
sys.path.insert(0, str(SCRIPTS))  # campaign-simple.py imports campaign.py from its own folder

_spec = importlib.util.spec_from_file_location("campaign_simple", SCRIPTS / "campaign-simple.py")
cs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cs)


def section(sid, status="pending", tasks=None, reason=None):
    s = {"id": sid, "ref": f"GDD/Core.md#{sid}", "title": f"Section {sid}", "status": status}
    if tasks is not None:
        s["tasks"] = tasks
    if reason is not None:
        s["reason"] = reason
    return s


def task(tid, deps=(), secs=("S01",), tier="M"):
    return {
        "id": tid, "title": f"Build {tid}", "tier": tier, "workflow": "none",
        "goal": "Create the CurrencyManager and wire it to PlayerDataManager.Currency.",
        "context": ["GDD/Core.md#Economy"], "criteria": ["Gold starts at 500", "Gold persists on save"],
        "tests": [{"call": "CurrencyManager.StartGold()", "expect": "500"}],
        "depends_on": list(deps), "sections": list(secs),
    }


def round_one():
    return {
        "notes": ["Decision: start gold 500 - GDD leaves it open"],
        "sections": [section("S01", "planned", ["T001", "T002"]), section("S02"),
                     section("S03", "na", reason="lore only")],
        "tasks": [task("T001"), task("T002", deps=["T001"])],
    }


class Defaults(unittest.TestCase):
    def test_defaults_match_the_contract(self):
        d = cs.DEFAULTS
        self.assertEqual((d["plan"]["model"], d["plan"]["effort"]), ("opus", "xhigh"))
        e = d["execute"]
        self.assertEqual((e["smallModel"], e["smallEffort"], e["mediumModel"], e["mediumEffort"],
                          e["largeModel"], e["largeEffort"]), ("opus", "medium", "opus", "high", "opus", "high"))
        self.assertEqual((d["mockup"]["model"], d["mockup"]["effort"]), ("opus", "high"))
        self.assertEqual((d["conformance"]["model"], d["conformance"]["effort"]), ("opus", "high"))
        self.assertTrue(d["leanContext"])
        self.assertEqual((d["tests"]["perTask"], d["tests"]["playPerTask"], d["tests"]["fullEvery"]), ("own", 5, 10))
        self.assertEqual(cs.validate_config(cs.DEFAULTS), [])

    def test_task_route_by_tier_and_attempt(self):
        e = cs.DEFAULTS["execute"]
        self.assertEqual(cs.exec_route(e, "XS", 1), ("opus", "medium"))
        self.assertEqual(cs.exec_route(e, "S", 1), ("opus", "medium"))
        self.assertEqual(cs.exec_route(e, "M", 1), ("opus", "high"))
        self.assertEqual(cs.exec_route(e, "L", 1), ("opus", "high"))
        for tier in ("XS", "S", "M", "L", None):
            self.assertEqual(cs.exec_route(e, tier, 2), ("opus", "high"), tier)

    def test_legacy_single_effort_sets_every_tier(self):
        # before 1.4.0 the config held one execute.effort; it must keep acting on every task session, explicit tier keys win
        with tempfile.TemporaryDirectory() as d:
            repo = cs.Repo.locate(Path(__file__).resolve().parent)
            repo.config_path = Path(d) / "campaign-simple.json"
            repo.config_path.write_text(json.dumps({"execute": {"effort": "low", "smallEffort": "medium"}}),
                                        encoding="utf-8")
            cfg, over, problems = repo.load_config()
        ex = cfg["execute"]
        self.assertEqual((ex["smallEffort"], ex["mediumEffort"], ex["largeEffort"]), ("medium", "low", "low"))
        self.assertNotIn("effort", over["execute"])
        self.assertEqual(problems, [])


class ValidateBatch(unittest.TestCase):
    def errs(self, data, plan=None, tasks=(), batch=20):
        return cs.validate_batch(data, plan, list(tasks), batch)

    def test_a_good_first_round_passes(self):
        self.assertEqual(self.errs(round_one()), [])

    def test_ids_continue_from_earlier_rounds(self):
        data = round_one()
        done = [dict(task("T001"), status="done"), dict(task("T002"), status="done")]
        self.assertTrue(any("must be T003" in e for e in self.errs(data, tasks=done)))

    def test_depends_on_must_point_backwards(self):
        data = round_one()
        data["tasks"][0]["depends_on"] = ["T002"]
        self.assertTrue(any("not an earlier task" in e for e in self.errs(data)))

    def test_pending_sections_need_tasks(self):
        data = round_one()
        data["tasks"] = []
        data["sections"][0] = section("S01", "pending")
        self.assertTrue(any("no tasks while" in e for e in self.errs(data)))

    def test_batch_size_is_a_ceiling(self):
        self.assertTrue(any("at most 1 per round" in e for e in self.errs(round_one(), batch=1)))

    def test_earlier_sections_are_kept_and_stay_planned(self):
        plan = {"sections": round_one()["sections"]}
        done = [dict(task("T001"), status="done"), dict(task("T002"), status="done")]
        dropped = {"notes": [], "sections": [section("S02", "planned", ["T003"])], "tasks": [task("T003", secs=["S02"])]}
        self.assertTrue(any("S01" in e and "missing" in e for e in self.errs(dropped, plan, done)))
        reopened = {"notes": [], "sections": [section("S01"), section("S02", "planned", ["T003"]),
                                              section("S03", "na", reason="lore only")],
                    "tasks": [task("T003", secs=["S02"])]}
        self.assertTrue(any("stays planned" in e for e in self.errs(reopened, plan, done)))

    def test_criteria_and_tier_are_checked(self):
        data = round_one()
        data["tasks"][0]["criteria"] = ["only one"]
        data["tasks"][1]["tier"] = "XL"
        errs = self.errs(data)
        self.assertTrue(any("criteria" in e for e in errs))
        self.assertTrue(any("tier" in e for e in errs))


class Decide(unittest.TestCase):
    def test_running_task_resumes_first(self):
        tasks = [dict(task("T001"), status="done"), dict(task("T002"), status="running", attempts=1)]
        kind, t, _ = cs.decide(tasks, {"sections": []})
        self.assertEqual((kind, t["id"]), ("EXECUTE", "T002"))

    def test_pending_runs_only_after_its_dependencies(self):
        tasks = [dict(task("T001"), status="pending"), dict(task("T002", deps=["T001"]), status="pending")]
        self.assertEqual(cs.decide(tasks, {"sections": []})[1]["id"], "T001")

    def test_a_parked_dependency_is_stuck_not_skipped(self):
        tasks = [dict(task("T001"), status="parked"), dict(task("T002", deps=["T001"]), status="pending")]
        kind, _, why = cs.decide(tasks, {"sections": []})
        self.assertEqual(kind, "STUCK")
        self.assertIn("parked: T001", why)
        self.assertIn("T002", why)

    def test_plan_when_no_plan_or_pending_sections(self):
        self.assertEqual(cs.decide([], None)[0], "PLAN")
        tasks = [dict(task("T001"), status="done")]
        self.assertEqual(cs.decide(tasks, {"sections": [section("S02")]})[0], "PLAN")

    def test_done_when_nothing_is_pending(self):
        tasks = [dict(task("T001"), status="done")]
        plan = {"sections": [section("S01", "planned", ["T001"]), section("S02", "na", reason="lore")]}
        self.assertEqual(cs.decide(tasks, plan)[0], "DONE")


class CompileEvidence(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.n = 0

    def use(self, name, inp):
        self.n += 1
        return {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": f"t{self.n}", "name": name, "input": inp}]}}, f"t{self.n}"

    @staticmethod
    def result(tid, text, is_error=False):
        return {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": tid, "content": text, "is_error": is_error}]}}

    def log(self, *steps):
        """steps: ("edit", path) | ("compile", text, is_error)."""
        lines = []
        for step in steps:
            if step[0] == "edit":
                obj, tid = self.use("Edit", {"file_path": step[1]})
                lines += [obj, self.result(tid, "ok")]
            else:
                obj, tid = self.use("mcp__unity__unity_get_compilation_errors", {"severity": "error"})
                lines += [obj, self.result(tid, step[1], step[2] if len(step) > 2 else False)]
        path = Path(self.tmp.name) / f"s{self.n}.jsonl"
        path.write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
        return cs.compile_evidence(path)

    def test_clean_check_after_the_last_edit_is_ok(self):
        self.assertEqual(self.log(("edit", "Assets/A.cs"), ("compile", '{"errorCount": 0, "errors": []}'))[0], "ok")

    def test_a_check_before_the_last_edit_does_not_count(self):
        status, why = self.log(("compile", '{"errorCount": 0}'), ("edit", "Assets/A.cs"))
        self.assertEqual(status, "missing")
        self.assertIn("after the last C# edit", why)

    def test_errors_in_the_last_check_reject(self):
        self.assertEqual(self.log(("edit", "Assets/A.cs"),
                                  ("compile", "Assets/A.cs(3,1): error CS1002: ; expected"))[0], "errors")
        self.assertEqual(self.log(("edit", "Assets/A.cs"), ("compile", '{"errorCount": 2}'))[0], "errors")

    def test_a_failed_check_is_missing_evidence(self):
        self.assertEqual(self.log(("edit", "Assets/A.cs"), ("compile", "Editor not reachable", True))[0], "missing")

    def test_no_check_at_all_is_missing(self):
        self.assertEqual(self.log(("edit", "Assets/A.cs"))[0], "missing")
        self.assertEqual(cs.compile_evidence(Path(self.tmp.name) / "absent.jsonl")[0], "missing")


class CodeWrites(unittest.TestCase):
    """Which shell commands / Editor C# count as a C# edit. The read-only ones are real commands that sent a
    finished task back for a retry."""

    READS = [
        'grep -c "\\[Test\\]" Assets/_Project/Tests/EditMode/*.cs | awk \'{s+=$2}\'; grep -rc x --include=*.cs 2>/dev/null',
        "find ~/Library/Logs -newer Assets/_Project/GameFlow.cs 2>/dev/null",
        "grep -rh \"\\[Test\\]\" Assets/_Project/Tests --include=*.cs 2>/dev/null | wc -l",
        "git add -A && python3 .claude/scripts/backlog-preflight.py 2>&1 | tail -5; grep -c Test Assets/A/Foo.cs",
        'grep -n "private static [A-Za-z<>,]* _[a-zA-Z]* =" Assets/ShopService.cs | head',
        "cat Assets/Foo.cs",
        'grep -n "List<int>" Assets/Foo.cs',
        'grep -n "x => " Assets/Foo.cs',
        "awk '$3 > 100' Assets/Foo.cs",
        "grep -n \\<Foo\\> Assets/Foo.cs",
        "Select-String -Path Assets\\*.cs -Pattern '\\[Test\\]' 2>$null | Measure-Object",
        "findstr /n Foo Assets\\Foo.cs 2>nul",
        "git diff --stat -- Assets/Foo.cs >/dev/null",
        # a write of other files next to a `git add` of code files parked a passing task
        'git status --short | grep "^??" | head; for f in .claude/ui-kit/kit-preview.html .claude/ui-kit/ui-kit.json; '
        'do git show HEAD:$f > $f; done; git add -- Assets/A/Foo.cs Assets/Tests/T012_Tests.cs && '
        'git status --short | grep -v "^A  \\\\|^M  "',
        "git add Assets/Foo.cs && sed -i '' 's/a/b/' Assets/Data/a.csv",
        "grep -l Foo Assets/Foo.cs; echo x > notes.txt",
        # an evidence map written to /tmp by Python, code paths only as data
        "python3 - <<'EOF'\nimport json\nE='Assets/Rules/PriceTable.cs'\nres={'R1':E+':12'}\n"
        "open('/tmp/result.json','w').write(json.dumps(res))\nEOF",
        "cat > /tmp/m/req.py <<'EOF'\nS='Assets/A.cs:'\njson.dump(out,open('/tmp/m/req.json','w'))\nEOF",
        # a grep FOR a write API is no write
        "grep -n 'File.WriteAllText(' Assets/A.cs; grep -n \"new StreamWriter(\" Assets/B.cs | head -3",
    ]
    WRITES = [
        "cat > Assets/Foo.cs <<'EOF'\nclass A {}\nEOF",
        "echo x >> Assets/Foo.cs",
        "printf 'x' | tee -a Assets/Foo.cs",
        "sed -i '' 's/a/b/' Assets/Foo.cs",
        "sed --in-place 's/a/b/' Assets/Foo.cs",
        "perl -pi -e 's/a/b/' Assets/Foo.cs",
        "mv Assets/A.cs Assets/B.cs",
        "git checkout -- Assets/Foo.cs",
        "f=Assets/Foo.cs; cat > \"$f\" <<EOF\nclass A {}\nEOF",
        "dotnet format whitespace --include Assets/Foo.cs 2>&1 | tail",
        "python3 - <<'EOF'\np='Assets/Foo.cs'\ns=open(p).read()\nopen(p,'w').write(s)\nEOF",
        # T005: a generator script written to /tmp, the path built with os.path.join
        "cat > /tmp/gen.py <<'EOF'\nopen(os.path.join(scripts, cls+\".cs\"),\"w\").write(src)\nEOF",
        "python3 - <<'EOF'\nf=open('Assets/Foo.cs','r+'); f.write('x')\nEOF",
        "python3 -c \"import os; os.replace('/tmp/x', 'Assets/Foo.cs')\"",
        "python3 -c \"from pathlib import Path; Path('Assets/Foo.cs').write_text('x')\"",
        "cat > C:\\Users\\dev\\G\\Assets\\Foo.cs <<EOF\nclass A {}\nEOF",
        "echo x >> /c/Users/dev/G/Assets/Foo.cs",
        "(Get-Content Assets\\Foo.cs) -replace 'a','b' | Set-Content Assets\\Foo.cs",
        "$s | Out-File -Encoding utf8 Assets\\Foo.cs",
        "[IO.File]::WriteAllText('Assets\\Foo.cs', $s)",
        "Move-Item Assets\\A.cs Assets\\B.cs",
        "remove-item Assets\\A.cs",
        "@'\np='Assets/Foo.cs'; open(p,'w').write('x')\n'@ | py -",
        "for f in Assets/A.cs Assets/B.cs; do git show HEAD:$f > $f; done",
        "git add Assets/A.cs && sed -i '' 's/a/b/' Assets/B.cs",
        "grep -l Foo Assets/*.cs | xargs sed -i '' 's/a/b/'",
        "cat Assets/A.cs > Assets/B.cs",
        "git show HEAD:Assets/A.cs > \"Assets/A.cs\"",
        "grep -n 'x' Assets/A.cs | tee 'Assets/B.cs'",
        "python3 - <<'EOF'\nopen('/tmp/x.json','w').write('1')\nopen('Assets/A.cs','w').write('x')\nEOF",
        "python3 -c \"open('Assets/A.cs','w').write('x')\"",
    ]

    def test_commands_that_only_name_a_code_file_are_not_edits(self):
        for cmd in self.READS:
            with self.subTest(cmd=cmd):
                self.assertFalse(cs._shell_edits_code(cmd))

    def test_commands_that_write_a_code_file_are_edits(self):
        for cmd in self.WRITES:
            with self.subTest(cmd=cmd):
                self.assertTrue(cs._shell_edits_code(cmd))

    def test_no_code_file_named_no_edit(self):
        self.assertFalse(cs._shell_edits_code("echo x > notes.txt; rm -rf Temp/x"))
        self.assertFalse(cs._shell_edits_code("sed -i '' s/a/b/ data.csv"))

    def test_editor_csharp(self):
        self.assertTrue(cs._editor_code_edits_code('System.IO.File.WriteAllText("Assets/A.cs", s); return 1;'))
        self.assertTrue(cs._editor_code_edits_code('AssetDatabase.DeleteAsset("Assets/A.cs");'))
        self.assertFalse(cs._editor_code_edits_code('return System.IO.File.ReadAllText("Assets/A.cs").Length;'))
        self.assertFalse(cs._editor_code_edits_code('File.WriteAllText("Assets/Data/a.json", s);'))


class TestSpecs(unittest.TestCase):
    def errs(self, data, require_tests=True):
        return cs.validate_batch(data, None, [], 20, require_tests)

    def test_tests_key_is_required_only_while_the_gate_is_on(self):
        data = round_one()
        del data["tasks"][0]["tests"]
        self.assertTrue(any("tests: missing" in e for e in self.errs(data)))
        self.assertEqual(self.errs(data, require_tests=False), [])

    def test_expect_must_come_from_the_criteria(self):
        data = round_one()
        data["tasks"][0]["tests"] = [{"call": "CurrencyManager.StartGold()", "expect": "750"}]
        self.assertTrue(any("not in this task's criteria" in e for e in self.errs(data)))
        data["tasks"][0]["tests"] = [{"call": "Save.Roundtrip()", "expect": "true"}]  # trivial literal: no check
        self.assertEqual(self.errs(data), [])

    def test_spec_shape_mode_and_count(self):
        data = round_one()
        data["tasks"][0]["tests"] = [{"call": "X()", "expect": "500", "mode": "Smoke"}, {"call": "", "expect": "500"}]
        errs = self.errs(data)
        self.assertTrue(any(".mode" in e for e in errs))
        self.assertTrue(any("non-empty strings" in e for e in errs))
        data["tasks"][0]["tests"] = [{"call": "X()", "expect": "500"}] * (cs.TEST_SPEC_MAX + 1)
        self.assertTrue(any("at most" in e for e in self.errs(data)))

    def test_updates_tests_points_backwards(self):
        data = round_one()
        data["tasks"][0]["updates_tests"] = ["T002"]
        self.assertTrue(any("updates_tests" in e for e in self.errs(data)))
        data["tasks"][0]["updates_tests"] = []
        data["tasks"][1]["updates_tests"] = ["T001"]
        self.assertEqual(self.errs(data), [])

    def test_a_changed_value_names_the_test_that_pins_the_old_one(self):
        def t(tid, expect, **over):
            return dict(task(tid), tests=[{"call": "Boss.Health(3)", "expect": expect}], **over)
        old = [t("T001", "500"), t("T002", "650", updates_tests=["T001"])]
        errs = cs.moved_spec_errors(old, [t("T003", "700")])
        self.assertEqual(len(errs), 1)
        self.assertIn('add "T002"', errs[0])  # the last task that set the value, not T001
        self.assertEqual(cs.moved_spec_errors(old, [t("T003", "700", updates_tests=["T002"])]), [])
        self.assertEqual(cs.moved_spec_errors(old, [t("T003", "650")]), [])
        self.assertEqual(cs.moved_spec_errors([t("T001", "500", status=cs.SUPERSEDED)], [t("T003", "700")]), [])
        self.assertEqual(len(cs.moved_spec_errors([], [t("T001", "5"), t("T002", "6")])), 1)  # inside one batch
        self.assertEqual(cs.moved_spec_errors([], [{"tests": "x"}, None, dict(t("T002", "6"), updates_tests="x")]), [])

    def test_callee_and_literal(self):
        self.assertEqual(cs.callee("WaveBudget(10, 1.5f)"), "WaveBudget")
        self.assertEqual(cs.callee('StageTable.Get("6-10").HpMultiplier'), "Get")
        self.assertEqual(cs.callee("Pool.Count"), "Pool")
        self.assertEqual(cs.literal('"Common"'), "Common")
        self.assertEqual(cs.literal("9.64"), "9.64")


class StreamLog:
    """Builds a stream-json session log the way the claude CLI writes it."""

    def __init__(self, tmp):
        self.tmp, self.n, self.lines = tmp, 0, []

    def call(self, name, inp, result, is_error=False, ts=None, at=None):
        """ts = timestamp of the result, at = timestamp of the call"""
        self.n += 1
        tid = f"t{self.n}"
        self.lines.append({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": tid, "name": name, "input": inp}]}, **({"timestamp": at} if at else {})})
        text = result if isinstance(result, str) else json.dumps(result)
        res = {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": tid, "content": text, "is_error": is_error}]}}
        if ts:
            res["timestamp"] = ts
        self.lines.append(res)
        return self

    def edit(self, path="Assets/_Project/Features/Economy.cs"):
        return self.call("Edit", {"file_path": path}, "ok")

    def shell(self, cmd, tool="Bash", at=None):
        return self.call(tool, {"command": cmd}, "ok", at=at)

    def refused(self, tool="Bash"):
        """A refused call as the CLI logs it: this system event carries `message` as plain text."""
        self.lines.append({"type": "system", "subtype": "permission_denied", "tool_name": tool, "tool_use_id": "x",
                           "message": "Claude Code can't be sure it read this command the way the shell will."})
        return self

    def compile(self, text='{"errorCount": 0, "errors": []}', ts=None):
        return self.call("mcp__unity__unity_get_compilation_errors", {"severity": "error"}, text, ts=ts)

    def run_done(self, mode, job, status="succeeded", total=3, failed=0, failures=()):
        """run_tests whose answer is already final: the MCP server polls get_job once inside it."""
        res = {"jobId": job, "status": status, "mode": mode,
               "progress": {"completed": total, "total": total, "passed": total - failed, "failed": failed,
                            "failuresSoFar": [{"name": f, "fullName": f"CampaignTests.{f}", "message": "Expected 63"}
                                              for f in failures]}}
        return self.call("mcp__unity__unity_advanced_tool", {"tool": "unity_testing_run_tests",
                                                             "params": {"mode": mode}}, {"success": True, "data": res})

    def run(self, mode, job, direct=False, **filters):
        params = {"mode": mode, **filters}
        if direct:
            return self.call("mcp__unity__unity_testing_run_tests", params, {"success": True, "jobId": job, "status": "running"})
        return self.call("mcp__unity__unity_advanced_tool", {"tool": "unity_testing_run_tests", "params": params},
                         {"success": True, "jobId": job, "status": "running", "mode": mode})

    def job(self, job, status="succeeded", total=3, failed=0, mode="EditMode", failures=()):
        res = {"jobId": job, "status": status, "mode": mode,
               "progress": {"completed": total, "total": total, "passed": total - failed, "failed": failed,
                            "failuresSoFar": [{"name": f, "fullName": f"CampaignTests.{f}", "message": "Expected 63"}
                                              for f in failures]},
               "summary": {"total": total, "passed": total - failed, "failed": failed, "skipped": 0}}
        return self.call("mcp__unity__unity_advanced_tool",
                         {"tool": "unity_testing_get_job", "params": {"jobId": job, "waitTimeout": 60}}, res)

    def green(self, edit_total=3, play_total=1):
        return self.run("EditMode", "e1").job("e1", total=edit_total).run("PlayMode", "p1").job(
            "p1", total=play_total, mode="PlayMode")

    def save(self):
        path = Path(self.tmp) / f"s{len(self.lines)}-{self.n}.jsonl"
        path.write_text("\n".join(json.dumps(x) for x in self.lines) + "\n", encoding="utf-8")
        return path


class TestEvidence(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def log(self):
        return StreamLog(self.tmp.name)

    def test_whole_suite_green_after_the_compile_check_is_ok(self):
        status, detail, summary = cs.test_evidence(self.log().edit().compile().green().save())
        self.assertEqual((status, detail), ("ok", ""))
        self.assertEqual(summary, "EditMode 3/3 · PlayMode 1/1")

    def test_direct_tool_names_count_too(self):
        log = self.log().edit().compile().run("EditMode", "e1", direct=True).job("e1").run(
            "PlayMode", "p1", direct=True).job("p1", total=1, mode="PlayMode")
        self.assertEqual(cs.test_evidence(log.save())[0], "ok")

    def test_a_run_before_the_last_edit_or_compile_does_not_count(self):
        status, detail, _ = cs.test_evidence(self.log().edit().green().compile().save())
        self.assertEqual(status, "missing")
        self.assertIn("no test run after the last C# edit", detail)
        status, _, _ = cs.test_evidence(self.log().compile().green().edit().compile().save())
        self.assertEqual(status, "missing")

    def test_a_repeated_clean_compile_check_keeps_the_earlier_runs(self):
        log = self.log().edit().compile().run("EditMode", "e1").job("e1").compile().run("PlayMode", "p1").job(
            "p1", total=1, mode="PlayMode").compile()
        self.assertEqual(cs.test_evidence(log.save())[0], "ok")

    def test_a_filtered_run_is_not_the_suite(self):
        log = self.log().edit().compile().run("EditMode", "e1", filter="T012").job("e1").run("PlayMode", "p1").job(
            "p1", total=1, mode="PlayMode")
        status, detail, _ = cs.test_evidence(log.save())
        self.assertEqual(status, "missing")
        self.assertIn("WHOLE suite", detail)

    def test_an_unfinished_run_is_missing(self):
        log = self.log().edit().compile().run("EditMode", "e1").job("e1", status="running").run("PlayMode", "p1").job(
            "p1", total=1, mode="PlayMode")
        status, detail, _ = cs.test_evidence(log.save())
        self.assertEqual(status, "missing")
        self.assertIn("never finished", detail)

    def test_failures_reject_with_the_test_names(self):
        log = self.log().edit().compile().run("EditMode", "e1").job("e1", status="failed", total=5, failed=1,
                                                                    failures=["T004_WaveTests.Budget"])
        log.run("PlayMode", "p1").job("p1", total=1, mode="PlayMode")
        status, detail, summary = cs.test_evidence(log.save())
        self.assertEqual(status, "failed")
        self.assertIn("T004_WaveTests.Budget", detail)
        self.assertIn("EditMode 4/5", summary)

    def test_the_latest_green_rerun_wins(self):
        log = self.log().edit().compile().run("EditMode", "e1").job("e1", status="failed", failed=1)
        log.edit().compile().green()
        self.assertEqual(cs.test_evidence(log.save())[0], "ok")

    def test_playmode_without_tests_fails_when_the_smoke_is_required(self):
        log = self.log().edit().compile().green(play_total=0)
        self.assertEqual(cs.test_evidence(log.save(), need_smoke=True)[0], "failed")
        self.assertEqual(cs.test_evidence(log.save(), need_smoke=False)[0], "ok")

    def test_compile_evidence_keeps_its_contract(self):
        self.assertEqual(cs.compile_evidence(self.log().edit().compile().save())[0], "ok")
        self.assertEqual(cs.test_evidence(Path(self.tmp.name) / "absent.jsonl")[0], "missing")

    def test_a_run_finished_inside_run_tests_counts(self):
        log = self.log().edit().compile().run_done("EditMode", "e1", total=407).run("PlayMode", "p1").job(
            "p1", total=1, mode="PlayMode")
        status, detail, summary = cs.test_evidence(log.save())
        self.assertEqual((status, detail), ("ok", ""))
        self.assertEqual(summary, "EditMode 407/407 · PlayMode 1/1")

    def test_a_run_failed_inside_run_tests_fails(self):
        log = self.log().edit().compile().run_done("EditMode", "e1", status="failed", total=5, failed=1,
                                                   failures=["T004_WaveTests.Budget"])
        log.run("PlayMode", "p1").job("p1", total=1, mode="PlayMode")
        status, detail, _ = cs.test_evidence(log.save())
        self.assertEqual(status, "failed")
        self.assertIn("T004_WaveTests.Budget", detail)

    def test_a_read_only_command_after_the_suite_changes_no_gate(self):
        log = self.log().edit().compile().green().shell('grep -c "\\[Test\\]" Assets/_Project/Tests/*/*.cs 2>/dev/null')
        log.shell("Select-String -Path Assets\\*.cs -Pattern Test 2>$null", tool="PowerShell")
        path = log.save()
        self.assertEqual(cs.compile_evidence(path)[0], "ok")
        self.assertEqual(cs.test_evidence(path)[0], "ok")

    def test_an_edit_after_the_suite_needs_a_new_compile_check(self):
        edits = [("Bash", "python3 - <<'EOF'\np='Assets/A.cs'; open(p,'w').write('x')\nEOF"),
                 ("PowerShell", "Set-Content -Path Assets\\A.cs -Value $s")]
        for tool, cmd in edits:
            with self.subTest(tool=tool):
                path = self.log().edit().compile().green().shell(cmd, tool=tool).save()
                self.assertEqual(cs.compile_evidence(path)[0], "missing")
                self.assertEqual(cs.test_evidence(path)[0], "missing")
        log = self.log().edit().compile().green().call(
            "mcp__unity__unity_execute_code", {"code": 'System.IO.File.WriteAllText("Assets/A.cs", "x");'}, "{}")
        self.assertEqual(cs.compile_evidence(log.save())[0], "missing")


class AffectedEvidence(unittest.TestCase):
    """Tests proved by filtered runs of the classes the task has to run; flaky tests; what is left to run."""
    A, B = "CampaignTests.T001_APlayTests", "CampaignTests.T002_BPlayTests"
    E = "CampaignTests.T002_RuleTests"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def base(self):
        return StreamLog(self.tmp.name).edit().compile().run("EditMode", "e1").job("e1")

    def play(self, log, job, names, **kw):
        return log.run("PlayMode", job, testNames=names).job(job, mode="PlayMode", **kw)

    def ev(self, log, play=None):
        return cs.suite_evidence(log.save(), True, None, play if play is None else {"EditMode": [self.E], "PlayMode": play})

    def test_filtered_runs_prove_only_the_classes_they_cover(self):
        ev = self.ev(self.play(self.base(), "p1", [self.A]), [self.A, self.B])
        self.assertEqual((ev["status"], ev["gaps"]), ("missing", {"PlayMode": [self.B]}))
        both = self.play(self.play(self.base(), "p1", [self.A]), "p2", [self.B], total=4)
        ev = self.ev(both, [self.A, self.B])
        self.assertEqual((ev["status"], ev["gaps"], ev["full"]), ("ok", {}, False))
        self.assertEqual(ev["summary"], "EditMode 3/3 · PlayMode 7/7 (own)")
        self.assertEqual(self.ev(both)["gaps"], {"PlayMode": None})  # the whole suite is asked: a filter never passes

    def test_an_unfiltered_run_always_proves_playmode(self):
        ev = self.ev(self.base().run("PlayMode", "p1").job("p1", mode="PlayMode"), [self.A])
        self.assertEqual((ev["status"], ev["full"]), ("ok", True))

    def test_editmode_is_proved_by_its_own_classes_or_needs_none(self):
        log = StreamLog(self.tmp.name).edit().compile().run("EditMode", "e1", testNames=[self.E]).job("e1")
        ev = self.ev(self.play(log, "p1", [self.A]), [self.A])
        self.assertEqual((ev["status"], ev["full"], ev["summary"]), ("ok", False, "EditMode 3/3 (own) · PlayMode 3/3 (own)"))
        only = self.play(StreamLog(self.tmp.name).edit().compile(), "p1", [self.A]).save()
        self.assertEqual(cs.suite_evidence(only, True, None, {"EditMode": [], "PlayMode": [self.A]})["status"], "ok")
        self.assertEqual(cs.suite_evidence(only, True, None, {"EditMode": [self.E], "PlayMode": [self.A]})["gaps"],
                         {"EditMode": [self.E]})

    def test_an_edit_after_the_filtered_run_or_an_empty_run_proves_nothing(self):
        self.assertEqual(self.ev(self.play(self.base(), "p1", [self.A]).edit().compile(), [self.A])["gaps"],
                         {"EditMode": [self.E], "PlayMode": [self.A]})
        self.assertEqual(self.ev(self.play(self.base(), "p1", [self.A], total=0), [self.A])["status"], "missing")

    def test_a_failed_test_that_passes_alone_later_is_flaky(self):
        def red():
            return self.base().run("PlayMode", "p1").job("p1", "failed", total=9, failed=1, mode="PlayMode",
                                                         failures=["T001_APlayTests.Opens"])
        self.assertEqual(self.ev(red())["status"], "failed")
        ev = self.ev(self.play(red(), "p2", [self.A + ".Opens"], total=1))
        self.assertEqual((ev["status"], ev["flaky"]), ("ok", [self.A + ".Opens"]))
        self.assertIn("1 flaky", ev["summary"])
        self.assertEqual(self.ev(self.play(red(), "p2", [self.A + ".Closes"], total=1))["status"], "failed")
        still = self.play(red(), "p2", [self.A + ".Opens"], status="failed", total=1, failed=1,
                          failures=["T001_APlayTests.Opens"])
        self.assertEqual(self.ev(still)["status"], "failed")

    def test_failures_the_job_does_not_name_are_never_flaky(self):
        log = self.base().run("PlayMode", "p1").job("p1", "failed", total=9, failed=2, mode="PlayMode",
                                                    failures=["T001_APlayTests.Opens"])
        self.assertEqual(self.ev(self.play(log, "p2", [self.A], total=3))["status"], "failed")

    def test_filters_join_with_and(self):
        f = cs._filter_covers
        self.assertTrue(f({"testNames": ["CampaignTests"]}, self.A))
        self.assertFalse(f({"testNames": ["CampaignTests.T001"]}, self.A))
        self.assertTrue(f({"groupNames": ["T001"]}, self.A))
        self.assertFalse(f({"testNames": [self.A], "groupNames": ["T002"]}, self.A))
        self.assertFalse(f({"testNames": [self.A], "categories": ["x"]}, self.A))
        self.assertFalse(f({"groupNames": ["("]}, self.A))


class RefusedCall(unittest.TestCase):
    """`system / permission_denied` carries `message` as text; every log reader must take it."""

    def test_no_log_reader_crashes_on_a_text_message(self):
        with tempfile.TemporaryDirectory() as d:
            log = StreamLog(d).edit().refused().compile().green().save()
            self.assertEqual(cs.compile_evidence(log), ("ok", ""))
            self.assertEqual(cs.test_evidence(log)[0], "ok")
            self.assertFalse(cs.mockup_evidence(log, "TechSpec/Mockups/A/A.ui-spec.json"))
            cs.timing_breakdown(log)
            for obj in cs._read_stream(log):
                cs.C.render_stream_line(obj)
        for msg in ("text", None, ["x"], {"content": "text"}, {"content": ["x", None]}, {}):
            self.assertEqual(cs.C.content_blocks({"message": msg}), [])
        self.assertEqual(cs.C.content_blocks({"message": {"content": [{"type": "text"}, 3]}}), [{"type": "text"}])


@unittest.skipUnless(shutil.which("git"), "git missing")
class TheDiskDecides(unittest.TestCase):
    """A shell command that may write code is a guess: it counts as an edit only when code changed on disk since."""
    AT = "2026-12-01T10:00:00.000Z"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.feature = self.root / "Assets" / "_Project" / "Features"
        self.feature.mkdir(parents=True)
        self.code = self.feature / "Hero.cs"
        self.code.write_text("class Hero { }", encoding="utf-8")
        self.at = cs._parse_ts(self.AT)

    def age(self, code, folder=None):
        """Put the last write of the file / its folder that many seconds after the shell command."""
        os.utime(self.code, (self.at + code,) * 2)
        os.utime(self.feature, (self.at + (code if folder is None else folder),) * 2)
        os.utime(self.feature.parent, (self.at - 60,) * 2)

    def evidence(self, cmd, tool="Bash"):
        log = StreamLog(self.root).edit().compile().green().shell(cmd, tool, at=self.AT).save()
        real = cs.code_disk_time(cs.Repo(self.root))
        # ctime cannot be set from a test: take it out, test_a_move_... covers it
        with mock.patch.object(cs, "IS_WINDOWS", True):
            disk = cs.code_disk_time(cs.Repo(self.root))
        self.assertGreaterEqual(real, disk)
        return cs.compile_evidence(log, disk), cs.test_evidence(log, True, disk)[0], cs.compile_evidence(log)[0]

    def test_real_commands_that_wrote_nothing(self):
        self.age(-60)
        for cmd in ("git restore --staged -- Assets/_Project/Features/Hero.cs && git status --short",  # T036 / T205
                    "git show HEAD:Hero.cs > \"$OUT\"; wc -l \"$OUT\" Assets/_Project/Features/Hero.cs",
                    "rm -f /tmp/map.json; python3 check.py Assets/_Project/Features/Hero.cs"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.evidence(cmd), (("ok", ""), "ok", "missing"))

    def test_a_write_after_the_command_counts_and_is_named(self):
        self.age(1)
        (status, detail), tests, _ = self.evidence("sed -i '' 's/a/b/' Assets/_Project/Features/Hero.cs")
        self.assertEqual((status, tests), ("missing", "missing"))
        self.assertIn("sed -i", detail)

    def test_a_deleted_file_leaves_its_trace_in_the_folder(self):
        self.age(-60, folder=1)
        self.assertEqual(self.evidence("rm Assets/_Project/Features/Old.cs")[0][0], "missing")

    def test_a_move_keeps_the_mtime_but_not_the_ctime(self):
        if os.name == "nt":
            self.skipTest("st_ctime is the creation time on Windows")
        old = self.at - 9999
        os.utime(self.code, (old, old))
        self.code.rename(self.feature / "Moved.cs")
        for d in (self.feature, self.feature.parent):
            os.utime(d, (old, old))
        self.assertGreater(cs.code_disk_time(cs.Repo(self.root)), old + 60)

    def test_an_edit_tool_is_never_a_guess(self):
        self.age(-60)
        log = StreamLog(self.root).compile().green().edit().save()
        self.assertEqual(cs.compile_evidence(log, self.at - 60)[0], "missing")

    def test_agent_system_code_is_not_project_code(self):
        self.age(-60)
        tool = self.root / ".claude" / "skills" / "x" / "Bridge.cs"
        tool.parent.mkdir(parents=True)
        tool.write_text("x", encoding="utf-8")
        with mock.patch.object(cs, "IS_WINDOWS", True):
            self.assertEqual(cs.code_disk_time(cs.Repo(self.root)), self.at - 60)


class CodeTouchedAfterCompile(unittest.TestCase):
    """The mtime cross-check rejects nothing (it starts the controller's own check), so it only has to be right about
    what it reports."""
    TS = "2026-12-01T10:00:00.000Z"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "Assets").mkdir()
        self.at = cs._parse_ts(self.TS)

    def file(self, rel, offset):
        p = self.root / rel
        p.write_text("x", encoding="utf-8")
        os.utime(p, (self.at + offset, self.at + offset))
        return rel

    def check(self, paths, ts=TS, text='{"errorCount": 0}'):
        log = StreamLog(self.tmp.name).edit().compile(text, ts=ts).save()
        return cs.code_touched_after_compile(self.root, log, paths)

    def test_reports_only_code_files_written_after_the_accepted_check(self):
        old, new = self.file("Assets/Old.cs", -30), self.file("Assets/New.cs", 12)
        data = self.file("Assets/data.csv", 60)
        self.assertEqual(self.check([old, new, data, "Assets/Deleted.cs"]), [("Assets/New.cs", 12.0)])

    def test_within_the_slack_is_not_after(self):
        self.assertEqual(self.check([self.file("Assets/A.cs", cs.MTIME_SLACK_S - 0.5)]), [])

    def test_no_timestamp_or_no_accepted_check_reports_nothing(self):
        late = self.file("Assets/A.cs", 60)
        self.assertEqual(self.check([late], ts=None), [])
        self.assertEqual(self.check([late], text="Assets/A.cs(3,1): error CS1002: ; expected"), [])


def fake_repo(tmp: str, source_root="Assets/_Project"):
    root = Path(tmp)
    (root / ".claude").mkdir(parents=True, exist_ok=True)
    (root / ".claude" / "project-profile.json").write_text(json.dumps({"sourceRoot": source_root}), encoding="utf-8")
    skill = root / ".claude" / "skills" / "campaign-simple"
    shutil.copytree(SCRIPTS.parent / "skills" / "campaign-simple", skill)
    return cs.Repo(root)


class Scaffold(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = fake_repo(self.tmp.name)
        src = self.repo.root / "Assets" / "_Project"
        for rel, data in {
            "Core/4.CORE.asmdef": {"name": "4.CORE"},
            "Features/2.BUS.asmdef": {"name": "2.BUS", "includePlatforms": []},
            "Others/Editor/Tools.Editor.asmdef": {"name": "Tools.Editor", "includePlatforms": ["Editor"]},
            "Tests/EditMode/Old.Tests.asmdef": {"name": "Old.Tests"},
            "Other/Lib.Tests.asmdef": {"name": "Lib.Tests", "defineConstraints": ["UNITY_INCLUDE_TESTS"]},
        }.items():
            (src / rel).parent.mkdir(parents=True, exist_ok=True)
            (src / rel).write_text(json.dumps(data), encoding="utf-8")
        self.cfg = cs.C.deep_merge(cs.DEFAULTS, {})

    def test_references_every_runtime_asmdef_of_the_source_root(self):
        self.assertEqual(cs.game_assemblies(self.repo), ["2.BUS", "4.CORE"])

    def test_writes_the_missing_pieces_once(self):
        written = cs.ensure_scaffold(self.repo, self.cfg)
        paths = cs.scaffold_paths(self.repo)
        self.assertEqual(sorted(written), sorted(paths.values()))
        edit = json.loads((self.repo.root / paths["edit"]).read_text(encoding="utf-8"))
        play = json.loads((self.repo.root / paths["play"]).read_text(encoding="utf-8"))
        self.assertEqual(edit["includePlatforms"], ["Editor"])
        self.assertEqual(play["includePlatforms"], [])
        for a in (edit, play):
            self.assertIn("UNITY_INCLUDE_TESTS", a["defineConstraints"])
            self.assertIn("nunit.framework.dll", a["precompiledReferences"])
            self.assertTrue({"UnityEngine.TestRunner", "2.BUS", "4.CORE"} <= set(a["references"]))
        smoke = (self.repo.root / paths["smoke"]).read_text(encoding="utf-8")
        self.assertNotIn("{{", smoke)
        self.assertIn('"(at Assets/_Project/"', smoke)
        self.assertIn("BOOT_SECONDS = 8f", smoke)
        self.assertEqual(cs.ensure_scaffold(self.repo, self.cfg), [])

    def test_no_smoke_when_turned_off(self):
        cfg = cs.C.deep_merge(cs.DEFAULTS, {"tests": {"smoke": False}})
        written = cs.ensure_scaffold(self.repo, cfg)
        self.assertFalse(any(w.endswith(cs.SMOKE_FILE) for w in written))


class TestFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = fake_repo(self.tmp.name)
        self.dir = "Assets/_Project/Tests/EditMode"
        self.task = {"id": "T012", "tests": [{"call": "Economy.WaveBudget(10, 1.5f)", "expect": "63"}],
                     "updates_tests": []}

    def write(self, name, text):
        path = self.repo.root / self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return f"{self.dir}/{name}"

    def test_own_test_file_must_assert_every_spec(self):
        rel = self.write("T012_EconomyTests.cs", "Assert.AreEqual(63, Economy.WaveBudget(10, 1.5f));")
        self.assertEqual(cs.test_file_problems(self.repo, self.task, [("A", rel)]), [])
        rel = self.write("T012_EconomyTests.cs", "Assert.AreEqual(64, Economy.WaveBudget(10, 1.5f));")
        self.assertTrue(any("do not assert every spec" in p for p in cs.test_file_problems(self.repo, self.task, [("A", rel)])))
        self.assertTrue(any("no test file" in p for p in cs.test_file_problems(self.repo, self.task, [])))

    def test_earlier_tests_and_the_smoke_are_locked(self):
        rel = self.write("T012_EconomyTests.cs", "Assert.AreEqual(63, Economy.WaveBudget(10, 1.5f));")
        other = f"{self.dir}/T004_WaveTests.cs"
        smoke = "Assets/_Project/Tests/PlayMode/CampaignBootSmokeTests.cs"
        probs = cs.test_file_problems(self.repo, self.task, [("A", rel), ("M", other), ("D", smoke)])
        self.assertTrue(any("tests of T004" in p for p in probs))
        self.assertTrue(any("boot smoke" in p for p in probs))
        allowed = dict(self.task, updates_tests=["T004"])
        self.assertEqual(cs.test_file_problems(self.repo, allowed, [("A", rel), ("M", other)]), [])
        self.assertEqual(cs.test_file_problems(self.repo, self.task, [("A", rel), ("A", f"{self.dir}/T013_New.cs")]), [])

    def test_a_reported_update_changes_asserts_but_never_deletes_or_skips(self):
        if not shutil.which("git"):
            self.skipTest("git missing")
        own = self.write("T012_EconomyTests.cs", "Assert.AreEqual(63, Economy.WaveBudget(10, 1.5f));")
        base = ("[Test] public void Chest_Stand_In() { Assert.AreEqual(0, X.Models); }\n"
                "[UnityTest] public IEnumerator Fights() { yield return null; }\n")
        old = self.write("T004_WaveTests.cs", base)
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base"]):
            subprocess.run(["git", *a], cwd=self.repo.root, check=True, capture_output=True)
        probs = lambda t, code: cs.test_file_problems(self.repo, t, [("A", own), (code, old)])  # noqa: E731
        self.assertTrue(any('"updated_tests": {"T004"' in p for p in probs(self.task, "M")))  # says how to report it
        rep = dict(self.task, updates_tests=["T004"], test_updates_why={"T004": "[R1] x"})
        self.write("T004_WaveTests.cs", base.replace("(0,", "(6,"))
        self.assertEqual(probs(rep, "M"), [])
        self.assertTrue(any("never deletes" in p for p in probs(rep, "D")))
        self.assertEqual(probs(dict(self.task, updates_tests=["T004"]), "D"), [])  # the planner may drop a feature
        for skip in ('[Test, Ignore("x")]', "[Test]\n[Explicit]"):
            self.write("T004_WaveTests.cs", base.replace("[Test]", skip))
            self.assertTrue(any("skips tests of T004" in p for p in probs(rep, "M")), skip)
        self.write("T004_WaveTests.cs", base.replace("{ Assert", "{ Assert.Ignore(); Assert"))
        self.assertTrue(any("skips tests" in p for p in probs(rep, "M")))
        self.write("T004_WaveTests.cs", base.split("\n", 1)[1])
        self.assertEqual(cs.test_changes(self.repo, old), (["Chest_Stand_In"], False))
        self.assertEqual(probs(rep, "M"), [])  # a stand-in's test may go: the event names it

    def test_staged_status_lists_codes_and_splits_renames(self):
        if not shutil.which("git"):
            self.skipTest("git missing")
        root = self.repo.root
        run = lambda *a: subprocess.run(["git", *a], cwd=str(root), capture_output=True, text=True, check=True)
        run("init", "-q")
        run("config", "user.email", "t@t")
        run("config", "user.name", "t")
        self.write("T004_WaveTests.cs", "a")
        self.write("Ölé.cs", "b")
        run("add", "-A")
        run("commit", "-qm", "base")
        self.write("T004_WaveTests.cs", "changed")
        (root / self.dir / "Ölé.cs").rename(root / self.dir / "Renamed.cs")
        repo = cs.Repo(root)
        got = sorted(cs.staged_status(repo))
        self.assertIn(("M", f"{self.dir}/T004_WaveTests.cs"), got)
        self.assertIn(("D", f"{self.dir}/Ölé.cs"), got)
        self.assertIn(("A", f"{self.dir}/Renamed.cs"), got)


class Prompts(unittest.TestCase):
    def test_both_gate_states_render_clean(self):
        repo = cs.Repo(SCRIPTS.parent.parent)
        for on in (True, False):
            for name in ("plan.md", "execute.md"):
                text = cs.template(repo, name, on, PY="python3", KNOWLEDGE="-", TESTS_DIR="Assets/_Project/Tests",
                                   BATCH="20", SPEC_MAX="8", PLAY_MAX="5", MAX_NOTES="40", MAX_CRITERIA="12", MAX_CONTEXT="8",
                                   MAX_WEIGHT="12", DECISIONS="owner-delegated", MAX_ROUNDS="2")
                self.assertNotIn("<!--", text)
                self.assertNotIn("{{", text)
                self.assertEqual("unity_testing_run_tests" in text, on and name == "execute.md")


class Report(unittest.TestCase):
    """Same fields, wording and rounding as get_token_report / get_timing_breakdown in run-backlog-loop.sh."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, objs):
        path = Path(self.tmp.name) / "s.jsonl"
        path.write_text("\n".join(json.dumps(o) for o in objs) + "\n", encoding="utf-8")
        return path

    def test_formatting_matches_the_loop(self):
        self.assertEqual(cs.fmt_tokens(950), "950")
        self.assertEqual(cs.fmt_tokens(1250), "1.3K")
        self.assertEqual(cs.fmt_tokens(2_000_000), "2M")
        self.assertEqual(cs.fmt_tokens(1_234_567), "1.2M")
        self.assertEqual(cs.fmt_cost(0.125), "0.13")  # jq round: half away from zero (Python round() gives 0.12)
        self.assertEqual(cs.fmt_cost(28.9), "28.90")
        self.assertEqual(cs.fmt_secs(42.4), "42s")
        self.assertEqual(cs.fmt_secs(125), "2.1m")
        self.assertEqual(cs.fmt_duration(3725), "01:02:05")
        self.assertEqual(cs.format_cumulative(0, 0, 0), "")
        self.assertEqual(cs.format_cumulative(3, 41_200_000, 28.9), "3 sessions | 41.2M tok | ~$28.90")

    def test_session_report_reads_model_usage(self):
        log = self.write([{"type": "result", "num_turns": 12, "total_cost_usd": 1.5, "modelUsage": {
            "claude-opus-5-5": {"inputTokens": 1000, "outputTokens": 2000, "cacheCreationInputTokens": 3000,
                                "cacheReadInputTokens": 1_000_000, "costUSD": 1.2},
            "claude-haiku-5-5": {"inputTokens": 500, "outputTokens": 500, "costUSD": 0.3}}}])
        rep = cs.session_report(log)
        self.assertEqual(rep["summary"].splitlines(), ["1M total | ~$1.50", "In 1.5K | Out 2.5K",
                                                       "Cache W 3K | R 1M", "12 turns"])
        self.assertEqual(rep["per_model"].splitlines(), ["opus-5-5: 1M | ~$1.20", "haiku-5-5: 1K | ~$0.30"])
        self.assertEqual(rep["total_tokens"], 1_007_000)

    def test_no_result_line_is_partial(self):
        log = self.write([{"type": "assistant", "message": {"id": "m1", "usage": {"input_tokens": 10, "output_tokens": 5}}},
                          {"type": "assistant", "message": {"id": "m1", "usage": {"input_tokens": 10, "output_tokens": 50}}}])
        rep = cs.session_report(log)
        self.assertIn("(partial: no result line)", rep["summary"])
        self.assertEqual(rep["total_tokens"], 60)

    def test_breakdown_charges_the_gap_to_the_tool_that_ends_it(self):
        def use(mid, tid, name, out):
            return {"type": "assistant", "message": {"id": mid, "usage": {"input_tokens": 100, "output_tokens": out},
                                                     "content": [{"type": "tool_use", "id": tid, "name": name}]}}

        def res(tid, ts):
            return {"type": "user", "timestamp": ts, "message": {"content": [{"type": "tool_result", "tool_use_id": tid}]}}
        log = self.write([use("m1", "a", "Read", 0), res("a", "2026-11-30T10:00:00.000Z"),
                          use("m2", "b", "Bash", 900), res("b", "2026-11-30T10:02:00.500Z"),
                          use("m3", "c", "mcp__unity__unity_get_compilation_errors", 0),
                          res("c", "2026-11-30T10:02:30Z")])
        rows = cs.timing_breakdown(log).splitlines()
        self.assertTrue(rows[0].startswith("Tool"))
        self.assertTrue(rows[1].split()[0] == "exec" and rows[1].split()[1] == "2m" and rows[1].split()[2] == "1K")
        self.assertEqual(rows[2].split()[:2], ["unity_get_compilation_errors", "30s"])


class Notices(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = fake_repo(self.tmp.name)
        ctl = cs.Controller.__new__(cs.Controller)
        ctl.repo, ctl.cfg, ctl.log_file = self.repo, cs.C.deep_merge(cs.DEFAULTS, {}), None
        ctl.state = cs.C.State(self.repo)
        self.ctl = ctl
        patcher = mock.patch.object(cs.C, "notify")
        self.sent = patcher.start()
        self.addCleanup(patcher.stop)

    def test_runtime_events_reach_discord_with_this_controllers_wording(self):
        self.ctl.set_context("T012 Economy", "task")
        self.ctl.event("LIMIT_WAIT", "usage limit -- sleeping 30 min, then the same planning run again", "CAMPAIGN_WAITING")
        args, kw = self.sent.call_args
        self.assertEqual(args[2], "LIMIT_WAIT")
        self.assertEqual(kw["task"], "T012 Economy")
        self.assertIn("the same task session again", kw["details"])
        for kind, event in (("API_RETRY", "API_RETRY"), ("RUN_FAILED", "CLI_ERROR"), ("EDITOR_RESTART", "EDITOR_RECOVERY")):
            self.ctl.event(kind, "x")
            self.assertEqual(self.sent.call_args[0][2], event)
        n = self.sent.call_count
        self.ctl.event("PLANNED", "quiet")
        self.assertEqual(self.sent.call_count, n)

    def test_campaign_events_get_campaign_simple_titles(self):
        self.ctl.set_context("Campaign-simple", "campaign")
        self.ctl.event("STUCK", "parked: T003", "CAMPAIGN_STUCK")
        kw = self.sent.call_args[1]
        self.assertEqual(self.sent.call_args[0][2], "CAMPAIGN_STUCK")
        self.assertIn("Campaign-simple", kw["title"])
        self.assertIn("/campaign-simple", kw["description"])

    def test_notify_command_passes_every_report_field(self):
        cmd = cs.C.notify_command(self.repo, "TASK_COMPLETED", "T012 X", "done", tokens="1M total", progress="5/12",
                                  title="T", description="D", per_model="", url=None)
        if cmd is None:  # the fake repo has no notify twin: check against the real one
            cmd = cs.C.notify_command(cs.Repo(SCRIPTS.parent.parent), "TASK_COMPLETED", "T012 X", "done",
                                      tokens="1M total", progress="5/12", title="T", description="D", per_model="")
        flags = cmd[cmd.index("TASK_COMPLETED") + 1:]
        if not cs.IS_WINDOWS:
            for flag in ("--tokens", "--progress", "--title", "--description"):
                self.assertIn(flag, flags)
            self.assertNotIn("--per-model", flags)
        with self.assertRaises(KeyError):
            cs.C.notify_command(self.repo, "X", bogus="1")

    @unittest.skipIf(cs.IS_WINDOWS, "notify.sh is the macOS / Linux twin")
    def test_notify_sh_overrides_title_and_sentence(self):
        out = subprocess.run(["bash", str(SCRIPTS / "notify.sh"), "--event", "CAMPAIGN_STARTED", "--task", "Campaign-simple",
                              "--title", "🚀 Campaign-simple Started", "--description", "Own sentence.",
                              "--details", "x", "--project", "P"], capture_output=True, text=True,
                             env=dict(os.environ, NOTIFY_DRY_RUN="1")).stdout
        embed = json.loads(out)
        self.assertEqual(embed["title"], "P: 🚀 Campaign-simple Started")
        self.assertIn("Own sentence.", embed["description"])
        self.assertNotIn("backlog loop", embed["description"])


FT_GUID, BTN_GUID, SCROLL_GUID = "a" * 32, "b" * 32, "c" * 32


class Mockup(unittest.TestCase):
    """The new-ui mockup step: planner fields, prompts, and the deterministic build gate."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = fake_repo(self.tmp.name)
        root = self.repo.root
        kit = root / "Assets" / "Templates"
        for name, guid in (("screen_template", FT_GUID), ("button_template_CTA_txt", BTN_GUID), ("ScrollViewTemplate", SCROLL_GUID)):
            (kit / f"{name}.prefab").parent.mkdir(parents=True, exist_ok=True)
            (kit / f"{name}.prefab.meta").write_text(f"fileFormatVersion: 2\nguid: {guid}\n", encoding="utf-8")
        (root / ".claude" / "ui-kit").mkdir(parents=True, exist_ok=True)
        (root / ".claude" / "ui-kit" / "ui-kit.json").write_text(
            json.dumps({"_meta": {"source": "Assets/Templates"}, "templates": {}}), encoding="utf-8")
        self.spec_rel = "TechSpec/Mockups/Horde/HordeHud.ui-spec.json"
        spec = {"branch": "FullScreen", "elements": [
            {"id": "Top", "template": "button_close", "parent": "root", "baseChrome": True},
            {"id": "Go", "template": "button_template_CTA_txt", "parent": "Mid"}],
            "containers": [{"id": "List", "scroll": "vertical"}]}
        (root / self.spec_rel).parent.mkdir(parents=True, exist_ok=True)
        (root / self.spec_rel).write_text(json.dumps(spec), encoding="utf-8")

    def prefab(self, *guids):
        rel = "Assets/_Project/Features/Horde/Resources/screen_horde_hud.prefab"
        (self.repo.root / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.repo.root / rel).write_text("\n".join(f"  m_SourcePrefab: {{fileID: 100100000, guid: {g}, type: 3}}"
                                                    for g in guids), encoding="utf-8")
        return rel

    def test_new_ui_tasks_need_screen_and_branch(self):
        data = round_one()
        data["tasks"][1]["workflow"] = "new-ui"
        errs = cs.validate_batch(data, None, [], 20)
        self.assertTrue(any(".screen" in e for e in errs))
        self.assertTrue(any(".branch" in e for e in errs))
        data["tasks"][1].update(screen="Horde/HordeHud", branch="FullScreen")
        self.assertEqual(cs.validate_batch(data, None, [], 20), [])

    def test_template_gate_wants_the_variant_and_every_placed_template(self):
        self.assertEqual(cs.spec_templates(json.loads((self.repo.root / self.spec_rel).read_text())),
                         ["button_template_CTA_txt", "ScrollViewTemplate"])
        self.assertTrue(any("no screen prefab" in p for p in cs.template_problems(self.repo, self.spec_rel, [])))
        raw = self.prefab()
        probs = cs.template_problems(self.repo, self.spec_rel, [raw])
        self.assertTrue(any("not a Prefab Variant" in p for p in probs))
        self.assertTrue(any("button_template_CTA_txt" in p and "ScrollViewTemplate" in p for p in probs))
        good = self.prefab(FT_GUID, BTN_GUID, SCROLL_GUID)
        self.assertEqual(cs.template_problems(self.repo, self.spec_rel, [good]), [])

    def test_mockup_evidence_needs_a_read_of_the_spec(self):
        log = Path(self.tmp.name) / "s.jsonl"
        log.write_text("\n".join(json.dumps(o) for o in StreamLog(self.tmp.name).edit().lines), encoding="utf-8")
        self.assertFalse(cs.mockup_evidence(log, self.spec_rel))
        sl = StreamLog(self.tmp.name).call("Read", {"file_path": "D:\\G\\" + self.spec_rel.replace("/", "\\")}, "{}")
        log.write_text("\n".join(json.dumps(o) for o in sl.lines), encoding="utf-8")
        self.assertTrue(cs.mockup_evidence(log, self.spec_rel))

    def test_open_questions_are_rejected_before_any_script(self):
        html = self.spec_rel.replace(".ui-spec.json", ".html")
        (self.repo.root / html).write_text("<html></html>", encoding="utf-8")
        spec = json.loads((self.repo.root / self.spec_rel).read_text())
        spec["questions"] = [{"q": "4 or 5 slots?"}]
        (self.repo.root / self.spec_rel).write_text(json.dumps(spec), encoding="utf-8")
        status, info = cs.approve_mockup(self.repo, html)
        self.assertEqual(status, "rejected")
        self.assertIn("question", info)

    def test_prompts_carry_the_mockup(self):
        t = dict(task("T005"), workflow="new-ui", screen="Horde/HordeHud", branch="FullScreen")
        text = cs.build_mockup_prompt(self.repo, t, [t], {"notes": ["n1"]}, 1)
        self.assertNotIn("{{", text)
        self.assertIn("TechSpec/Mockups/Horde/HordeHud.html", text)
        self.assertIn("CAMPAIGN_SIMPLE_MOCKUP_RESULT", text)
        t["mockup"] = {"status": "approved", "spec": self.spec_rel, "png": "TechSpec/Mockups/Horde/HordeHud.png"}
        exec_text = cs.build_exec_prompt(self.repo, t, [t], None, 1, False)
        self.assertIn(self.spec_rel, exec_text)
        self.assertIn("groundTruth=TechSpec/Mockups/Horde/HordeHud.png", exec_text)
        self.assertNotIn("Mockup — the approved", cs.build_exec_prompt(self.repo, task("T006"), [], None, 1, False))

    def test_only_new_ui_tasks_get_a_mockup(self):
        cfg = cs.C.deep_merge(cs.DEFAULTS, {})
        self.assertTrue(cs.mockup_wanted(cfg, {"workflow": "new-ui"}))
        self.assertFalse(cs.mockup_wanted(cfg, {"workflow": "none"}))
        self.assertFalse(cs.mockup_wanted(cs.C.deep_merge(cs.DEFAULTS, {"mockup": {"enabled": False}}),
                                          {"workflow": "new-ui"}))



class FakeRun:
    def __init__(self, cost=0.1):
        self.stopped, self.failed, self.result = False, False, {"total_cost_usd": cost}
        self.result_text, self.texts, self.log = "", [], None


class NewUi(unittest.TestCase):
    """Fixture: a repo with a features root and one pending new-ui task, Horde/HordeHud."""

    FEATURES = "Assets/_Project/Features"
    PREFAB = f"{FEATURES}/Combat/Horde/Resources/screen_horde_hud.prefab"
    BASE = "TechSpec/Mockups/Horde/HordeHud"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = fake_repo(self.tmp.name)
        (self.repo.root / ".claude" / "project-profile.json").write_text(json.dumps(
            {"sourceRoot": "Assets/_Project", "featuresRoot": self.FEATURES}), encoding="utf-8")
        self.cfg = cs.C.deep_merge(cs.DEFAULTS, {})
        self.f = cs.mockup_files(self.BASE + ".html")

    def write(self, rel, text):
        p = self.repo.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return rel

    def ui_task(self, **over):
        t = dict(task("T005"), workflow="new-ui", screen="Horde/HordeHud", branch="FullScreen",
                 cheats=["AddCoins: +1000 coins", "ResetHorde: back to the first run"])
        t.update(over)
        return t

    def controller(self, max_attempts=2, **over):
        ctl = cs.Controller.__new__(cs.Controller)
        ctl.repo, ctl.log_file = self.repo, None
        ctl.cfg = cs.C.deep_merge(cs.DEFAULTS, dict({"mockup": {"maxAttempts": max_attempts}}, **over))
        ctl.state = cs.C.State(self.repo)
        ctl.events = []
        ctl.event = lambda kind, text, *a, **k: ctl.events.append(kind)
        ctl.notify = mock.Mock()
        ctl.say = ctl.set_context = ctl.add_cost = lambda *a, **k: None
        ctl.claude = mock.Mock(side_effect=lambda *a, **k: FakeRun())
        cs.save_tasks(self.repo, [self.ui_task()])
        return ctl

    def write_mockup(self, base=None, approve=True, **over):
        """A mockup pair as /ui-mockup leaves it, approved with the hashes ui-review.py freezes."""
        f, root = cs.mockup_files((base or self.BASE) + ".html"), self.repo.root
        spec = dict({"specVersion": 1, "screen": Path(f["html"]).stem, "branch": "FullScreen", "title": "Horde",
                     "designResolution": [1080, 2400], "elements": [], "questions": []}, **over)
        self.write(f["spec"], json.dumps(spec))
        self.write(f["html"], f'<html>\n<script id="spec" type="application/json">{json.dumps(spec)}</script></html>\n')
        self.write(f["png"], "png")
        if approve:
            self.approve(f)
        return f

    def approve(self, f=None):
        f, root = f or self.f, self.repo.root
        self.write(f["approval"], json.dumps({
            "approvalVersion": 1, "screen": Path(f["html"]).stem, "specHash": cs.html_spec_hash(self.repo, f["html"]),
            "htmlSha256": cs._sha256(root / f["html"]), "pngSha256": cs._sha256(root / f["png"]),
            "approvedAt": "2026-12-11T00:00:00Z"}))

    def sha_all(self):
        return {k: cs._sha256(self.repo.root / self.f[k]) for k in ("spec", "html", "png", "approval")}


class MockupReuse(NewUi):
    """mockup.source auto / existing: mockups approved before the run are reused with no drafting session; one that is
    not approved (any more) is never used, redrawn or overwritten."""

    def entry(self, key="Horde/HordeHud"):
        return cs.mockup_inventory(self.repo)[key]

    def test_inventory_binds_the_approval_to_the_files(self):
        self.write_mockup(approve=False)
        self.assertEqual((self.entry()["status"], self.entry()["branch"]), ("unapproved", "FullScreen"))
        self.assertIn("no approval", self.entry()["why"])
        self.approve()
        e = self.entry()
        self.assertEqual((e["status"], e["why"], e["title"], e["resolution"]), ("approved", "", "Horde", "1080×2400"))
        (self.repo.root / self.f["html"]).write_text("<html>edited</html>\n", encoding="utf-8")
        self.assertIn("HTML changed", self.entry()["why"])
        self.write_mockup()
        self.write(self.f["png"], "another png")
        self.assertIn("PNG changed", self.entry()["why"])
        self.write_mockup()
        spec = json.loads((self.repo.root / self.f["spec"]).read_text(encoding="utf-8"))
        self.write(self.f["spec"], json.dumps(dict(spec, title="Horde v2")))
        self.assertIn("spec changed", self.entry()["why"])
        self.write_mockup()
        appr = json.loads((self.repo.root / self.f["approval"]).read_text(encoding="utf-8"))
        self.write(self.f["approval"], json.dumps(dict(appr, specHash="")))
        with mock.patch.object(cs, "html_spec_hash", return_value=""):  # no hash on either side proves nothing
            self.assertEqual(self.entry()["status"], "unapproved")
        self.write_mockup(questions=["4 or 5 slots?"])
        self.assertIn("open questions", self.entry()["why"])
        self.write_mockup()
        (self.repo.root / self.f["png"]).unlink()
        self.assertIn("missing", self.entry()["why"])

    def test_a_version_the_dev_approves_during_the_build_is_kept(self):
        c, t = self.controller(), self.ui_task()
        cs.save_tasks(self.repo, [t])
        self.write_mockup()
        self.assertEqual(c.reuse_mockup(t["id"]), "reused")
        t = next(x for x in cs.load_tasks(self.repo) if x["id"] == t["id"])
        self.write_mockup(title="Horde v2")
        log = self.repo.root / "s.jsonl"

        def said(name, inp):
            log.write_text(json.dumps({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "name": name, "input": inp}]}}) + "\n", encoding="utf-8")
        for name, inp in (("Read", {"file_path": self.f["spec"]}), ("Bash", {
                "command": f"python3 .claude/scripts/ui-spec-validator.py {self.f['spec']} --mode build"})):  # as its prompt says
            said(name, inp)
            self.assertTrue(c.newer_mockup(t, t["mockup"], log))
        for name, inp in (("Edit", {"file_path": self.f["spec"]}), ("Bash", {"command": "python3 .claude/scripts/ui-review.py approve x"})):
            said(name, inp)
            self.assertFalse(c.newer_mockup(t, t["mockup"], log))  # the session changed or approved it itself
        self.assertTrue(c.restore_mockup(t["id"], t["mockup"]))
        self.assertEqual(json.loads((self.repo.root / self.f["spec"]).read_text(encoding="utf-8"))["title"], "Horde")
        kept = [p for p in (c.mockup_copy_dir(t["id"]) / "replaced").iterdir() if p.name.endswith(".ui-spec.json")]
        self.assertEqual(json.loads(kept[0].read_text(encoding="utf-8"))["title"], "Horde v2")

    def test_the_review_script_accepts_the_same_approval(self):
        """The inventory and ui-review.py must agree on what is approved, or a mockup approved on the dashboard is
        never reused."""
        self.write_mockup()
        spec = importlib.util.spec_from_file_location("ui_review_under_test", SCRIPTS / "ui-review.py")
        review = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(review)
        html = self.repo.root / self.f["html"]
        self.assertTrue(review.matching_approval(html))
        (self.repo.root / self.f["html"]).write_text("<html>edited</html>\n", encoding="utf-8")
        self.assertFalse(review.matching_approval(html))

    def test_crlf_checkout_keeps_the_approval(self):
        self.write_mockup()
        html = self.repo.root / self.f["html"]
        html.write_bytes(html.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(self.entry()["status"], "approved")

    def test_an_approved_mockup_is_reused_without_a_session(self):
        self.write_mockup()
        ctl, before = self.controller(), self.sha_all()
        self.assertEqual(ctl.reuse_mockup("T005"), "reused")
        self.assertEqual(ctl.reuse_mockup("T005"), "reused")  # every attempt checks it again, no new event
        self.assertEqual(ctl.events, ["MOCKUP_REUSED"])
        t = cs.load_tasks(self.repo)[0]
        self.assertEqual((t["mockup"]["status"], t["mockup"]["reused"], t["mockup"]["spec"]),
                         ("approved", True, self.f["spec"]))
        self.assertTrue(cs.mockup_settled(self.repo, t))
        self.assertTrue(ctl.draft_mockup("T005"))  # nothing left to draft
        ctl.claude.assert_not_called()
        self.assertEqual(self.sha_all(), before)
        self.assertIn(self.f["spec"], cs.build_exec_prompt(self.repo, t, [t], None, 1, False))
        # the dev changed it and approved it again: the newer version is the mockup now
        self.write_mockup(title="Horde v2")
        self.assertEqual(ctl.reuse_mockup("T005"), "reused")
        self.assertEqual(ctl.events, ["MOCKUP_REUSED", "MOCKUP_REUSED"])
        self.assertEqual(cs.load_tasks(self.repo)[0]["mockup"]["specSha"], self.sha_all()["spec"])

    def test_an_unapproved_mockup_is_named_and_left_alone(self):
        self.write_mockup(approve=False)
        ctl, before = self.controller(), self.sha_all()
        why = ctl.reuse_mockup("T005")
        self.assertIn("not approved", why)
        self.assertIn("ui-review.py approve", why)
        ctl.claude.assert_not_called()
        self.assertEqual(self.sha_all(), before)
        self.assertIsNone(cs.load_tasks(self.repo)[0].get("mockup"))
        bad = cs.inventory_blockers(self.repo, ctl.cfg, cs.load_tasks(self.repo), planned=True)
        self.assertEqual([e["key"] for e in bad], ["Horde/HordeHud"])
        self.assertIn("ui-review.py approve", cs.mockups_stuck_reason(self.repo, bad))

    def test_blockers_skip_own_drafts_built_screens_and_draft_mode(self):
        self.write_mockup(approve=False)
        ctl = self.controller()
        t = cs.load_tasks(self.repo)
        blockers = lambda tasks, cfg=ctl.cfg, **k: [e["key"] for e in cs.inventory_blockers(self.repo, cfg, tasks, **k)]
        self.assertEqual(blockers(t), ["Horde/HordeHud"])
        self.assertEqual(blockers([], planned=True), [])  # no task needs it: a leftover never stops a run
        t[0]["mockup"] = {"status": "rejected", "attempts": 1}  # this campaign drafts it (state of 1.3.1: no `drafted`)
        self.assertEqual(blockers(t), [])
        cs.save_tasks(self.repo, t)
        self.assertEqual(ctl.reuse_mockup("T005"), "")
        t[0].update(mockup={}, status="done")
        self.assertEqual(blockers(t), [])
        draft = cs.C.deep_merge(cs.DEFAULTS, {"mockup": {"source": "draft"}})
        self.assertEqual(blockers([dict(t[0], status="pending")], draft), [])

    def test_a_draft_left_by_a_superseded_task_is_drafted_again(self):
        self.write_mockup(approve=False)
        ctl = self.controller()
        old = dict(self.ui_task(), id="T003", status=cs.SUPERSEDED, mockup={"status": "rejected", "attempts": 2})
        cs.save_tasks(self.repo, [old, self.ui_task()])
        self.assertEqual(ctl.reuse_mockup("T005"), "")
        cs.save_tasks(self.repo, [dict(old, status="done"), self.ui_task()])
        self.assertIn("not approved", ctl.reuse_mockup("T005"))  # built, then edited by the dev: theirs

    def test_an_own_draft_is_marked_before_its_session(self):
        ctl = self.controller(max_attempts=1)
        seen = []

        def session(*_a, **_k):
            seen.append(dict(cs.load_tasks(self.repo)[0]["mockup"]))
            self.write_mockup(approve=False)  # a stop now leaves an unapproved draft on disk
            return None

        ctl.claude = mock.Mock(side_effect=session)
        ctl.stop_request = lambda *a: "now"
        self.assertFalse(ctl.draft_mockup("T005"))
        self.assertTrue(seen[0]["drafted"])
        self.assertEqual(ctl.reuse_mockup("T005"), "")  # its own to finish, not the dev's unapproved mockup

    def test_source_existing_never_drafts(self):
        ctl = self.controller(mockup={"source": "existing"})
        self.assertEqual(ctl.reuse_mockup("T005"), "skipped")
        t = cs.load_tasks(self.repo)[0]
        self.assertEqual(t["mockup"]["status"], "skipped")
        self.assertIn("mockup.source=existing", t["mockup"]["last_error"])
        self.assertTrue(ctl.draft_mockup("T005"))
        ctl.claude.assert_not_called()
        self.assertEqual(ctl.events, ["MOCKUP_SKIPPED"])
        self.assertEqual(self.controller().reuse_mockup("T005"), "")  # auto: none there -> the controller drafts one

    def test_planner_list_and_validator(self):
        self.write_mockup()
        env = cs.ui_env(self.repo, cs.C.deep_merge(cs.DEFAULTS, {"cheats": {"enabled": False}}))
        text = "\n".join(cs.inventory_lines(env["inventory"], env["source"]))
        self.assertIn("Horde/HordeHud", text)
        self.assertIn("FullScreen", text)
        data = round_one()
        data["tasks"][1].update(workflow="new-ui", screen="Horde/HordeHud", branch="Popup")
        errs = lambda: cs.validate_batch(data, None, [], 20, ui_env=env)
        self.assertTrue(any(".branch" in e and "FullScreen" in e for e in errs()), errs())
        data["tasks"][1]["screen"] = "Battle/HordeHud"
        self.assertTrue(any("Horde/HordeHud" in e and ".screen" in e for e in errs()), errs())
        data["tasks"][1].update(screen="Horde/HordeHud", branch="FullScreen")
        self.assertEqual(errs(), [])
        data["tasks"][0].update(workflow="new-ui", screen="Horde/HordeHud", branch="FullScreen")
        self.assertTrue(any("one screen, one task" in e for e in errs()), errs())
        self.assertEqual(cs.validate_batch(data, None, [], 20), [])  # no env: the old contract
        self.assertEqual(cs.unused_mockups(self.repo, cs.DEFAULTS, [data["tasks"][1]]), [])
        self.assertEqual(cs.unused_mockups(self.repo, cs.DEFAULTS, []), ["Horde/HordeHud"])


class Cheats(NewUi):
    """new-ui tasks decide the feature's dev cheats; the build is gated on the methods, the buttons and the CheatMenu
    that hides them from players."""

    MENU = f"    m_SourcePrefab: {{fileID: 100100000, guid: {cs.CHEAT_MENU_GUID}, type: 3}}\n"

    def project(self):
        self.write(f"{self.FEATURES}/System/GameCheat/Scripts/CheatMenuController.cs", "public class CheatMenuController {}")

    def code(self, *names):
        return self.write(f"{self.FEATURES}/Combat/Horde/Scripts/Controller/HordeHudController.cs",
                          "public class HordeHudController {\n  #region Cheats\n"
                          + "".join(f"  public void Cheat_{n}() {{ }}\n" for n in names) + "  #endregion\n}")

    def test_env_follows_the_project_and_the_config(self):
        self.assertFalse(cs.cheats_active(self.repo, self.cfg))
        self.assertIn("OFF", "\n".join(cs.plan_ui_lines(self.repo, self.cfg)))
        self.project()
        self.assertTrue(cs.cheats_active(self.repo, self.cfg))
        self.assertIn("required this run: screen, branch, cheats", "\n".join(cs.plan_ui_lines(self.repo, self.cfg)))
        off = cs.C.deep_merge(cs.DEFAULTS, {"cheats": {"enabled": False}})
        self.assertFalse(cs.cheats_active(self.repo, off))

    def test_the_field_is_required_only_with_the_env(self):
        env = {"inventory": {}, "source": "auto", "cheats": True}
        data = round_one()
        t = data["tasks"][1]
        t.update(workflow="new-ui", screen="Horde/HordeHud", branch="FullScreen")
        errs = lambda: cs.validate_batch(data, None, [], 20, ui_env=env)
        self.assertEqual(cs.validate_batch(data, None, [], 20), [])
        self.assertTrue(any(".cheats" in e for e in errs()), errs())
        for cheats, part in ((["AddCoins: +1000 coins"], "reset cheat"), (["add coins"], "<Name>: <what it does>"),
                             ([f"Add{c}: +1" for c in "ABCDE"] + ["ResetAll: first run"], "at most 5"),
                             (["ResetAll: first run", "ResetAll: again"], "used twice")):
            t["cheats"] = cheats
            self.assertTrue(any(part in e for e in errs()), (cheats, errs()))
        t["cheats"] = []
        self.assertTrue(any(".cheats_reason" in e for e in errs()), errs())
        t["cheats_reason"] = "static info popup, nothing to reach"
        self.assertEqual(errs(), [])
        t.pop("cheats_reason")
        t["cheats"] = ["AddCoins: +1000 coins", "ClearClaims: back to the first run"]
        self.assertEqual(errs(), [])

    def test_merge_keeps_the_new_ui_fields_on_new_ui_tasks_only(self):
        data = round_one()
        data["tasks"][0].update(cheats=["AddCoins: +1"])
        data["tasks"][1].update(workflow="new-ui", screen="Horde/HordeHud", branch="FullScreen", cheats=[],
                                cheats_reason="nothing to reach")
        added = cs.merge_batch(self.repo, data, 1)
        self.assertNotIn("cheats", added[0])
        self.assertEqual((added[1]["cheats"], added[1]["cheats_reason"]), ([], "nothing to reach"))

    def test_exec_prompt_carries_the_block(self):
        t = self.ui_task()
        text = cs.build_exec_prompt(self.repo, t, [t], None, 1, False)
        for want in ("Cheats [CHEAT] — the dev", "`Cheat_AddCoins()` — +1000 coins", "CheatMenu/Menu", "ButtonCheatTemplate"):
            self.assertIn(want, text)
        self.assertNotIn("Cheats [CHEAT] — the dev",
                         cs.build_exec_prompt(self.repo, self.ui_task(cheats=[]), [], None, 1, False))

    def test_gate(self):
        t = self.ui_task()
        code = self.code("AddCoins")
        probs = cs.cheat_problems(self.repo, t, [code])
        self.assertTrue(any("Cheat_ResetHorde" in p and "not defined" in p for p in probs), probs)
        self.assertTrue(any("no saved prefab" in p for p in probs), probs)
        self.code("AddCoins", "ResetHorde")
        prefab = self.write(self.PREFAB, self.MENU + "        m_MethodName: Cheat_AddCoins\n")
        probs = cs.cheat_problems(self.repo, t, [code, prefab])
        self.assertEqual(len(probs), 1)
        self.assertIn("Cheat_ResetHorde not called", probs[0])
        calls = "        m_MethodName: Cheat_AddCoins\n        m_MethodName: Cheat_ResetHorde\n"
        self.write(self.PREFAB, calls)  # wired, but on buttons players would see
        probs = cs.cheat_problems(self.repo, t, [code, prefab])
        self.assertEqual(len(probs), 1)
        self.assertIn("no CheatMenu instance", probs[0])
        self.write(self.PREFAB, self.MENU + calls)
        self.assertEqual(cs.cheat_problems(self.repo, t, [code, prefab]), [])
        self.assertEqual(cs.cheat_problems(self.repo, t, []), [])  # both are found in the feature folder too
        self.assertEqual(cs.cheat_problems(self.repo, self.ui_task(cheats=[]), []), [])

    def test_gate_reads_the_overrides_of_a_button_instance(self):
        """A ButtonCheatTemplate placed in the screen is a prefab instance: its onClick is saved as property overrides."""
        def override(method, prop="m_MethodName"):
            return ("    - target: {fileID: 2835805430731192022, guid: " + "a" * 32 + ", type: 3}\n"
                    f"      propertyPath: m_OnClick.m_PersistentCalls.m_Calls.Array.data[0].{prop}\n"
                    f"      value: {method}\n      objectReference: {{fileID: 0}}\n")
        t, code = self.ui_task(), self.code("AddCoins", "ResetHorde")
        both = self.MENU + override("Cheat_AddCoins") + override("Cheat_ResetHorde")
        prefab = self.write(self.PREFAB, both)
        self.assertEqual(cs.cheat_problems(self.repo, t, [code, prefab]), [])
        (self.repo.root / prefab).write_bytes(both.replace("\n", "\r\n").encode("utf-8"))
        self.assertEqual(cs.cheat_problems(self.repo, t, [code, prefab]), [])
        # still rejected: no call at all, a longer name, the name as a label or another property
        for rest in ("", override("Cheat_ResetHordeAll"), override("Cheat_ResetHorde", "m_Target"),
                     "      propertyPath: m_text\n      value: Cheat_ResetHorde\n",
                     "        m_MethodName: Cheat_ResetHordeAll\n"):
            self.write(self.PREFAB, self.MENU + override("Cheat_AddCoins") + rest)
            probs = cs.cheat_problems(self.repo, t, [code, prefab])
            self.assertEqual(len(probs), 1, rest)
            self.assertIn("Cheat_ResetHorde not called", probs[0])

    def test_the_kit_guid_is_the_shipped_one(self):
        kit = SCRIPTS.parents[1] / "Assets/_Project/Visual/ArtAsset/Shared/Resources/Prefabs/Templates/CheatMenu.prefab.meta"
        if not kit.exists():
            self.skipTest("the UI kit prefabs are not in this checkout")
        self.assertIn(cs.CHEAT_MENU_GUID, kit.read_text(encoding="utf-8"))

    def test_config_keys(self):
        d = cs.DEFAULTS
        self.assertEqual((d["mockup"]["source"], d["cheats"]["enabled"], d["polish"]["enabled"]), ("auto", True, True))
        self.assertEqual(cs.validate_config(d), [])
        self.assertEqual(cs.coerce("mockup.source", "existing"), "existing")
        with self.assertRaises(ValueError):
            cs.coerce("mockup.source", "sometimes")
        self.assertEqual(cs.coerce("cheats.enabled", "false"), False)
        self.assertEqual(cs.mockup_source(cs.C.deep_merge(d, {"mockup": {"enabled": False}})), "draft")


class Polish(NewUi):
    """A new-ui build runs the designer pass or says why not, and opens without a hitch -- asked, never a wall."""

    def view(self, body, name="HordeHudController"):
        return self.write(f"{self.FEATURES}/Combat/Horde/Scripts/{name}.cs", body)

    def probs(self, changed, notes="", **over):
        return cs.polish_problems(self.repo, self.ui_task(**over), changed, {"notes": notes})

    def test_exec_prompt_carries_the_block_for_new_ui_only(self):
        t = self.ui_task()
        text = cs.build_exec_prompt(self.repo, t, [t], None, 1, False)
        for want in ("Polish — part of every new-ui build", "ui-designer-pass.md", "ScrollViewLoopTemplate", "designer-pass: skipped"):
            self.assertIn(want, text)
        self.assertNotIn("Polish — part", cs.build_exec_prompt(self.repo, task("T006"), [], None, 1, False))
        off = cs.C.deep_merge(cs.DEFAULTS, {"polish": {"enabled": False}})
        self.assertNotIn("Polish — part", cs.build_exec_prompt(self.repo, t, [t], None, 1, False, cfg=off))

    def test_motion_or_a_reason(self):
        view = self.view("public class HordeHudController { void LoadData() { } }")
        self.assertTrue(any("no motion" in p for p in self.probs([view])))
        for word in ("skipped (text only, no focal point)", "reverted (gate failed twice)", "done (stagger on 4 cards)"):
            self.assertEqual(self.probs([view], f"built. designer-pass: {word}"), [], word)
        prefab = self.write(self.PREFAB, "  m_Script: {fileID: 11500000, guid: 5284c06484784976a0ee08006eba0cac, type: 3}\n")
        self.assertEqual(self.probs([view, prefab]), [])  # the template's tween component on the prefab
        self.write(self.PREFAB, "")
        self.view("class C { void In() { _frame.DOKill(); } }")
        self.assertTrue(self.probs([view, prefab]))  # killing a tween is no motion
        self.view("class C { void In() { _frame.DOScale(1f, 0.3f); } }")
        self.assertEqual(self.probs([view, prefab]), [])
        self.assertEqual(cs.polish_problems(self.repo, task("T006"), [view], {}), [])

    def test_a_whole_list_in_one_frame(self):
        view = self.view("class C { void In() { _frame.DOScale(1f, 0.3f); } }")
        rows = lambda body: self.view(body, "HordeRows")
        lst = rows("class L { void LoadData() { foreach (var r in rows) Instantiate(_cell, _root); } }")
        self.assertTrue(any("HordeRows.cs" in p for p in self.probs([view, lst])))
        for body in ("class L { void LoadData() { foreach (var r in rows) { Fill(r); Object.Instantiate(_cell); } } }",
                     "class L { void A() { for (int i = 0; i < Count(x); i++) { if (ok) { Instantiate<Cell>(c); } } } }"):
            rows(body)
            self.assertTrue(self.probs([view, lst]), body)
        for body in ("class L { void LoadData() { Instantiate(_header); foreach (var r in rows) Fill(r); } }",
                     "class L { LoopListView2 _list; void A() { foreach (var r in rows) Instantiate(c); } }",
                     "class L { void A() { foreach (var r in rows) PoolingManager.Instantiate(c); } }",
                     "class L { async UniTask A() { foreach (var r in rows) { Instantiate(c); await UniTask.Yield(t); } } }",
                     "class L { void A() { foreach (var r in rows) Fill(r); /* Instantiate(c) */ } }"):
            rows(body)
            self.assertEqual(self.probs([view, lst]), [], body)

    def test_only_the_screens_code_must_build_its_list_smoothly(self):
        view = self.view("class C { void In() { _frame.DOScale(1f, 0.3f); } }")
        spawn = "class X { void A() { foreach (var s in all) Object.Instantiate(s); } }"
        for rel in (f"{self.FEATURES}/Combat/Horde/Editor/HordeTool.cs", "Assets/_Project/Core/Battle/Hero.cs",
                    f"{self.FEATURES}/_Shared/Systems/Ads/GameAds.cs", "Assets/_Project/Tests/EditMode/T005_HordeTests.cs"):
            self.write(rel, spawn)
            self.assertEqual(self.probs([view, rel]), [], rel)

    def test_why_the_pass_was_skipped_is_no_deferred_work(self):
        t = dict(self.ui_task(), covers=["R0000000a"])
        led = {"reqs": {"a": {"tag": "R0000000a", "text": "Show the horde timer"}}}
        rep = {"R0000000a": ("built", "A.cs:1", "")}
        check = lambda notes: cs.deferral_check(self.repo, t, [t], {"notes": notes}, rep, led)[1]
        self.assertEqual(check("designer-pass: skipped (capture tool not connected, static layout for now)"), [])
        self.assertEqual(len(check("designer-pass: done (stagger). The timer is not wired yet.")), 1)


class SelfHeal(unittest.TestCase):
    """A stuck state is recovered, planned again or set aside -- and every way out is bounded."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for a in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"],
                  ["config", "core.hooksPath", "/dev/null"]):
            self.git(*a)
        self.write("Assets/A.cs", "one\ntwo\nthree\nfour\nfive\nsix\n")
        self.write("Assets/B.cs", "b\n")
        self.commit("base")
        self.repo = cs.Repo(self.root)
        self.repo.state_dir.mkdir(parents=True, exist_ok=True)
        cfg = json.loads(json.dumps(cs.DEFAULTS))
        cfg.update(notify=False, push=False)
        self.c = cs.Controller(self.repo, cfg, None)
        self.c.say = lambda *a, **k: None
        self.c.tests_on = True

    def git(self, *a):
        return subprocess.run(["git", *a], cwd=self.root, capture_output=True, text=True, check=True).stdout.strip()

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "-qm", msg)

    def ledger(self, **reqs):
        base = {"class": cs.L.BUILD, "kind": "rule", "file": "GDD/a.md", "field": "f", "pos": 1, "text": "x", "weight": 1}
        led = {"reqs": {k: dict(base, id=k, tag=k, **v) for k, v in reqs.items()}, "adopted": "x"}
        cs.save_ledger(self.repo, led)
        return led

    def status(self, tid):
        return next(t for t in cs.load_tasks(self.repo) if t["id"] == tid)

    def test_a_parked_task_gets_its_work_back_and_conflicts_keep_head(self):
        self.write("Assets/A.cs", "one\ntwo\nthree\nfour\nfive\nSIX\n")
        self.write("Assets/B.cs", "mine\n")
        self.write("Assets/New.cs", "new\n")
        ref = self.c.park("T001", "why")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.write("Assets/A.cs", "ONE\ntwo\nthree\nfour\nfive\nsix\n")
        self.write("Assets/B.cs", "theirs\n")
        self.commit("later task")
        cs.save_tasks(self.repo, [dict(task("T001"), status="parked", parked_ref=ref, last_error="gate")])
        self.assertTrue(self.c.heal_stuck("parked: T001"))
        t = self.status("T001")
        self.assertEqual((t["status"], t["heals"], t["restored"], t["port"]), ("running", 1, 2, ["Assets/B.cs"]))
        self.assertEqual((self.root / "Assets/A.cs").read_text(), "ONE\ntwo\nthree\nfour\nfive\nSIX\n")
        self.assertEqual((self.root / "Assets/B.cs").read_text(), "theirs\n")
        self.assertTrue((self.root / "Assets/New.cs").exists())
        self.assertEqual(cs.task_scope(self.repo, t["pre_dirty"])["paths"], ["Assets/A.cs", "Assets/New.cs"])
        self.assertIn("Assets/B.cs", "\n".join(cs.heal_lines(t)))

    def test_a_task_out_of_heal_rounds_goes_back_to_the_planner_with_its_dependents(self):
        cs.save_tasks(self.repo, [dict(task("T001"), status="parked", heals=2, covers=["R1"], last_error="x"),
                                  dict(task("T002", deps=["T001"]), status="pending", covers=["R2"])])
        self.ledger(R1={"status": "planned", "tasks": ["T001"]}, R2={"status": "planned", "tasks": ["T002"]})
        self.assertTrue(self.c.heal_stuck("parked: T001"))
        self.assertEqual([self.status(t)["status"] for t in ("T001", "T002")], [cs.SUPERSEDED] * 2)
        led = cs.load_ledger(self.repo)
        self.assertEqual((led["reqs"]["R1"]["status"], led["reqs"]["R1"]["partial_count"]), ("partial", 2))
        self.assertEqual(led["reqs"]["R2"]["status"], "pending")
        self.assertEqual(cs.decide(cs.load_tasks(self.repo), {}, led)[0], "PLAN")

    def test_a_stubborn_req_is_set_aside_and_the_run_ends_with_owner_items(self):
        cs.save_tasks(self.repo, [])
        self.ledger(R1={"status": "partial", "partial_count": 4, "cause": "needs a phone"})
        kind, _, why = cs.decide([], {}, cs.load_ledger(self.repo))
        self.assertEqual(kind, "STUCK")
        self.assertTrue(self.c.heal_stuck(why))
        led = cs.load_ledger(self.repo)
        self.assertEqual(led["reqs"]["R1"]["status"], "external_dependency")
        led["final_clean"] = cs.ledger_signature(led)
        kind, _, why = cs.decide([], {}, led)
        self.assertEqual(kind, "DONE")
        self.assertIn(cs.L.OUTCOME_OWNER, why)

    def test_heal_off_stays_stuck(self):
        self.c.cfg["heal"]["enabled"] = False
        cs.save_tasks(self.repo, [dict(task("T001"), status="parked")])
        self.assertFalse(self.c.heal_stuck("parked: T001"))

    def test_planned_reqs_without_a_live_task_open_again(self):
        led = self.ledger(R1={"status": "planned", "tasks": ["T001"]}, R2={"status": "planned", "tasks": ["T002"]})
        self.c.before_step([dict(task("T001"), status="done"), dict(task("T002"), status="pending")], led)
        self.assertEqual([led["reqs"][k]["status"] for k in ("R1", "R2")], ["pending", "planned"])

    def test_an_unplannable_round_shrinks_then_sets_its_reqs_aside(self):
        self.ledger(R1={"status": "pending"}, R2={"status": "pending"})
        for n in range(3):
            self.c.heal_plan(1, ["bad R1"], ["R1", "R2"], n)
            self.assertEqual(self.c.state.get("plan_heals"), n + 1)
        self.c.heal_plan(1, ["bad R1"], ["R1", "R2"], 3)
        led = cs.load_ledger(self.repo)
        self.assertEqual([led["reqs"][k]["status"] for k in ("R1", "R2")], ["external_dependency", "pending"])

    def test_two_unplannable_slices_in_a_row_stop_the_run_and_keep_their_reqs(self):
        self.ledger(R1={"status": "pending"}, R2={"status": "pending"}, R3={"status": "pending"})
        self.assertIsNone(self.c.heal_plan(1, ["bad R1"], ["R1", "R2"], 3))
        self.assertEqual(self.c.heal_plan(1, ["bad R2"], ["R2", "R3"], 3), cs.EXIT_STUCK)
        led = cs.load_ledger(self.repo)
        self.assertEqual([led["reqs"][k]["status"] for k in ("R1", "R2", "R3")], ["external_dependency", "pending", "pending"])

    GATE = "The owner plays the prototype and finds it fun before stage B is built."

    def gated(self, **over):
        return dict({"reqs": ["R1"], "quote": self.GATE, "ask": "Play the prototype on levels 1-5 and say if it is fun."}, **over)

    def test_a_gate_of_the_gdd_ends_the_loop_after_one_planning_session(self):
        """Seen: 32 sessions and 206 reqs set aside because the planner could only leave the slice open."""
        self.ledger(R1={"status": "pending", "text": self.GATE, "rounds_in_slice": 2},
                    R2={"status": "pending", "rounds_in_slice": 2}, R3={"status": "pending"})
        cs.save_tasks(self.repo, [])
        sessions = []

        def planner(prompt, model, effort, label, *a):
            sessions.append(label)
            cs.C.write_json(self.repo.logs / "plan" / "round-01.json",
                            {"notes": [], "tasks": [], "resolutions": {}, "owner_gate": self.gated()})
            return mock.Mock(stopped=False, result={}, log=self.repo.logs / "x.jsonl", started=0)
        with mock.patch.object(self.c, "claude", side_effect=planner), \
                mock.patch.object(self.c, "ledger_now", side_effect=lambda *a: cs.load_ledger(self.repo)), \
                mock.patch.object(self.c, "commit_report"), mock.patch.object(cs, "build_plan_prompt_ledger", return_value=""):
            self.assertEqual(self.c.loop(), cs.EXIT_OWNER)
            self.assertEqual(self.c.loop(), cs.EXIT_OWNER)  # started again without an answer: still no session
        self.assertEqual(len(sessions), 1)
        led = cs.load_ledger(self.repo)
        self.assertEqual({q["status"] for q in led["reqs"].values()}, {"pending"})
        self.assertEqual(led["reqs"]["R2"]["rounds_in_slice"], 2)  # waiting is not a round spent in the slice

    def test_the_gate_opens_on_the_owners_answer_or_when_the_gdd_drops_it(self):
        def led():
            x = self.ledger(R1={"status": "pending", "text": self.GATE, "rounds_in_slice": 3}, R2={"status": "pending", "rounds_in_slice": 3},
                            R3={"status": "partial", "planned_round": 1})
            x["owner_gate"] = dict(self.gated(), round=2)
            cs.save_ledger(self.repo, x)
            return x
        self.assertEqual(cs.decide([], {}, led())[0], "OWNER")
        mine = led()
        mine["reqs"]["R3"]["planned_round"] = 2  # a task of the gate's round came back incomplete: fix it first
        self.assertEqual(cs.decide([], {}, mine)[0], "PLAN")
        gone = led()
        gone["reqs"]["R1"]["status"] = "removed"
        self.assertEqual(cs.decide([], {}, gone)[0], "PLAN")
        ns = argparse.Namespace(action="reject", note="")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            led()
            self.assertEqual(cs.cmd_gate(self.repo, ns), cs.EXIT_CONFIG)  # rejected without saying what to change
            ns.note = "the tank turns too slowly"
            self.assertEqual(cs.cmd_gate(self.repo, ns), 0)
            x = cs.load_ledger(self.repo)
            self.assertEqual((x["reqs"]["R1"]["status"], x["gate_answers"][-1]["answer"]), ("pending", "rejected"))
            led()
            self.assertEqual(cs.cmd_gate(self.repo, argparse.Namespace(action="pass", note="fun, go on")), 0)
            self.assertEqual(cs.cmd_gate(self.repo, argparse.Namespace(action="pass", note="")), cs.EXIT_ERROR)
        x = cs.load_ledger(self.repo)
        self.assertEqual((x["reqs"]["R1"]["status"], x["reqs"]["R2"]["status"]), ("verified", "pending"))
        self.assertNotIn("rounds_in_slice", x["reqs"]["R2"])
        self.assertEqual(cs.decide([], {}, x)[0], "PLAN")

    def test_the_loop_survives_a_crash_and_a_lost_login(self):
        self.c.sleep = lambda *a: True
        steps = [RuntimeError("boom"), cs.C.AuthFailure("login"), cs.EXIT_DONE]
        with mock.patch.object(self.c, "loop", side_effect=steps):
            self.assertEqual(self.c.supervised_loop(), cs.EXIT_DONE)
        with mock.patch.object(self.c, "loop", side_effect=RuntimeError("always")):
            self.assertRaises(RuntimeError, self.c.supervised_loop)

    def test_a_reported_test_update_needs_a_known_task_and_an_own_req_as_reason(self):
        cs.save_tasks(self.repo, [task("T001"), task("T002")])
        res = {"updated_tests": {"T001": "GDD Balance: k_reward 1.6", "T002": "own task, long reason", "T009": "unknown task id"}}
        mine = dict(task("T002"), covers=["R8dccfccf"], covers_data=[])
        self.assertEqual(cs.reported_test_updates(self.repo, mine, res), {})  # names no req of the task
        for why in ("[R8dccfccf] The sword has its own attack range", "R8dccfccf: The sword has its own attack range"):
            self.assertEqual(cs.reported_test_updates(self.repo, mine, {"updated_tests": {"T001": why}}), {"T001": why})
        self.assertEqual(cs.reported_test_updates(self.repo, mine, {"updated_tests": {"T001": "[Rffffffff] another task's req"}}), {})
        self.assertEqual(list(cs.reported_test_updates(self.repo, dict(mine, heals=1), res)), ["T001"])
        self.assertEqual(cs.reported_test_updates(self.repo, dict(mine, heals=1), {"updated_tests": {"T001": ""}}), {})
        self.assertEqual(list(cs.reported_test_updates(self.repo, task("T002"), res)), ["T001"])  # no ledger: no tags
        self.assertEqual(cs.reported_test_updates(self.repo, mine, {"updated_tests": ["T001"]}), {})

    def test_the_controllers_own_check_reads_the_editor(self):
        class Fake:
            fail, errors, blocked, polls, refusals, cleared = set(), 0, False, 0, [], 0

            def call(self, route, body=None, timeout=0):
                if route == "compilation/errors":
                    return {"count": self.errors, "entries": [{"message": "error CS1002"}] * self.errors}
                if route == "testing/run-tests":
                    if body.get("clearStuck"):  # a plugin that only clears: this call never starts a run
                        self.cleared += 1
                        return {"success": True, "message": "Stuck job cleared", "clearedJobId": "old"}
                    if self.refusals:
                        why = self.refusals.pop(0)
                        if isinstance(why, Exception):
                            raise why
                        return {"error": why, "currentJobId": "old"}
                    self.mode, self.polls = body["mode"], 0
                    if self.blocked:
                        raise OSError("timed out")
                    bad = body["mode"] in self.fail
                    return {"jobId": "j", "status": "failed" if bad else "succeeded",
                            "summary": {"total": 3, "passed": 2 if bad else 3, "failed": int(bad)}}
                if route == "testing/get-job":
                    self.polls += 1
                    if not self.blocked or self.polls < 3:
                        return {"jobId": "old", "status": "succeeded", "mode": "EditMode", "summary": {"total": 1, "failed": 1}}
                    return {"jobId": f"new{self.polls}", "status": "succeeded", "mode": self.mode,
                            "summary": {"total": 3, "passed": 3, "failed": 0}}
                return {"isCompiling": False, "isPlaying": False}
        fake = Fake()
        with mock.patch.object(cs.Bridge, "find", return_value=fake), mock.patch.object(cs.time, "sleep"):
            self.assertEqual(self.c.verify_in_editor(), ("ok", "", "EditMode 3/3 · PlayMode 3/3"))
            self.assertEqual(fake.cleared, 0)  # nothing was stuck: the run is asked for plainly
            fake.refusals = ["Cannot run tests while scripts are compiling.", "A test run is already in progress",
                             cs.urllib.error.URLError(ConnectionRefusedError(61, "refused"))]
            self.assertEqual(self.c.verify_in_editor(), ("ok", "", "EditMode 3/3 · PlayMode 3/3"))
            self.assertEqual((fake.cleared, fake.refusals), (1, []))
            clock = iter(range(0, 10 ** 6, 100))
            fake.refusals = ["Cannot run tests while Play Mode is active."] * 50
            with mock.patch.object(cs.time, "monotonic", lambda: next(clock)):
                status, detail, _ = self.c.verify_in_editor()
            self.assertEqual(status, "unavailable")
            self.assertIn("EditMode does not start: Cannot run tests while Play Mode", detail)
            fake.refusals = []
            fake.blocked = True  # the suite blocks the Editor: the run-tests answer never arrives
            self.assertEqual(self.c.verify_in_editor(), ("ok", "", "EditMode 3/3 · PlayMode 3/3"))
            fake.blocked = False
            fake.fail = {"PlayMode"}
            self.assertEqual(self.c.verify_in_editor()[0], "failed")
            fake.errors = 1
            self.assertEqual(self.c.verify_in_editor()[0], "errors")
        with mock.patch.object(cs.Bridge, "find", return_value=None):
            self.assertEqual(self.c.verify_in_editor()[0], "unavailable")

    def test_the_watchdog_leaves_a_stopped_or_finished_run_alone_and_backs_off(self):
        for st in ("stopped", "done", "done_with_owner_items", "waiting-owner"):
            self.assertFalse(cs.watchdog_due({"status": st}, False, {}, 1, 1e6)[0])
        self.assertFalse(cs.watchdog_due({"status": "running"}, True, {}, 1, 1e6)[0])
        go, mark = cs.watchdog_due({"status": "running"}, False, {}, 1, 1e6)
        self.assertTrue(go)
        self.assertFalse(cs.watchdog_due({"status": "error"}, False, mark, 1, 1e6 + 600)[0])
        self.assertTrue(cs.watchdog_due({"status": "error"}, False, mark, 1, 1e6 + 1200)[0])
        self.assertTrue(cs.watchdog_due({"status": "error"}, False, mark, 2, 1e6 + 600)[0])

    # -- one whole execute() turn, the session faked ----------------------------------------------------------------
    TAG = "R8dccfccf"
    TESTS = "Assets/_Project/Tests/EditMode"
    PLAY, EDIT = "Assets/_Project/Tests/PlayMode", "Assets/_Project/Tests/EditMode"

    def attempt(self, result, write=None, log=None, during=None):
        """execute("T002") with a session that writes `write` ({path: text or None}) and ends with `result`."""
        def session(*_a, **_k):
            for rel, text in (write or {}).items():
                if text is None:
                    (self.root / rel).unlink()
                else:
                    self.write(rel, text)
            if during:
                during()
            path = self.root / ".git" / "s.jsonl"
            built = (log or StreamLog(self.root / ".git").compile().green()).save()
            path.write_text(built.read_text(encoding="utf-8"), encoding="utf-8")
            built.unlink()
            run = cs.C.ClaudeRun(path)
            run.result = {"subtype": "success", "result": "CAMPAIGN_SIMPLE_RESULT: " + json.dumps(result)}
            return run
        self.c.claude = session
        with mock.patch.object(cs, "preflight", return_value=(True, "")), \
                mock.patch.object(cs, "ensure_scaffold", return_value=[]):
            return self.c.execute("T002")

    def plan_two(self, **over):
        shutil.copytree(SCRIPTS.parent / "skills" / "campaign-simple", self.root / ".claude" / "skills" / "campaign-simple")
        self.write(f"{self.TESTS}/T001_ChestTests.cs",
                   "[Test] public void StandIn() { Assert.AreEqual(0, X.Models(4)); }\n[Test] public void Hp() { }\n")
        self.commit("CampaignSimple: T001 Build T001")
        self.ledger(**{self.TAG: {"status": "planned", "text": "The sword has its own attack range", "priority": "core",
                                   "source": "entry", "entry": "sword"}})
        two = dict(task("T002", deps=["T001"]), covers=[self.TAG], covers_data=[], tests=[], status="pending", **over)
        cs.save_tasks(self.repo, [dict(task("T001"), status="done"), two])
        self.c.ram_guard = lambda: None
        self.events = []
        plain = self.c.event
        self.c.event = lambda kind, msg, *a, **k: (self.events.append((kind, msg)), plain(kind, msg, *a, **k))[0]
        self.c.cfg["heal"]["verify"] = False
        return {"status": "done", "summary": "sword range built", "notes": "",
                "requirements": {self.TAG: {"state": "done", "evidence": "Assets/A.cs:1"}}}

    def said(self, kind):
        return [m for k, m in self.events if k == kind]

    def test_an_old_test_the_gdd_replaces_changes_in_the_first_attempt(self):
        res = self.plan_two()
        rel = f"{self.TESTS}/T001_ChestTests.cs"
        new = {"Assets/A.cs": "model\n", rel: "[Test] public void Hp() { }\n"}
        self.attempt(res, new)
        self.assertEqual(self.status("T002")["status"], "running")  # unreported: rejected, and told how to report it
        self.assertIn('"updated_tests": {"T001"', self.status("T002")["last_error"])
        cs.save_tasks(self.repo, [self.status("T001"), dict(self.status("T002"), attempts=0, last_error=None)])
        self.attempt(dict(res, updated_tests={"T001": f"[{self.TAG}] The sword has its own attack range"}), new)
        two = self.status("T002")
        self.assertEqual((two["status"], two["attempts"]), ("done", 1))
        self.assertIn("tests it removed: StandIn", self.said("TESTS_UPDATED")[0])
        self.assertIn("+ Feat: T002", self.git("log", "-1", "--format=%s"))

    def test_words_that_defer_work_cost_one_retry_then_go_to_conformance(self):
        res = dict(self.plan_two(), notes="The reward timer is not built.")
        self.attempt(res, {"Assets/A.cs": "model\n"})
        two = self.status("T002")
        self.assertEqual((two["status"], two["attempts"], two["deferral_asked"]), ("running", 1, True))
        self.assertIn("out_of_scope", two["last_error"])
        self.attempt(res)
        self.assertEqual(self.status("T002")["status"], "done")
        q = cs.load_ledger(self.repo)["reqs"][self.TAG]
        self.assertEqual((q["status"], q["conform"]), ("built", "due"))
        self.assertIn("reward timer", q["p20_cause"])

    def test_a_declared_item_of_another_owner_passes_at_once_and_is_kept_as_a_follow_up(self):
        res = dict(self.plan_two(), notes="The reward timer is not built.",
                   out_of_scope=[{"item": "reward timer", "owner": "none", "why": "no req of this task asks for it"}])
        self.attempt(res, {"Assets/A.cs": "model\n"})
        self.assertEqual(self.status("T002")["status"], "done")
        led = cs.load_ledger(self.repo)
        self.assertNotIn("reward timer", str(led["reqs"][self.TAG].get("p20_cause")))
        self.assertTrue(any("reward timer" in f["text"] for f in led["followups"]))

    def test_a_commit_git_cannot_make_costs_no_attempt(self):
        res = self.plan_two()
        real, answers = self.c.commit_task, []

        def commit(t, paths=None):
            if len(answers) < 3:
                answers.append(1)
                return "", "", "This should be run through Git's post-merge hook. Run `git lfs update` to install it."
            return real(t, paths)
        waits = []
        self.c.commit_task, self.c.sleep = commit, lambda s, *a: waits.append(s) or True
        self.attempt(res, {"Assets/A.cs": "model\n"})
        self.assertEqual((self.status("T002")["status"], self.status("T002")["attempts"]), ("done", 1))
        self.assertEqual(waits, [30, 60, 120])
        self.assertEqual(len(self.said("COMMIT_WAIT")), 3)

    def test_git_broken_for_good_is_stuck_and_a_stop_leaves_the_task_running(self):
        res = self.plan_two()
        self.c.commit_task = lambda *a: ("", "", "fatal: Unable to create '/x/.git/index.lock': File exists.")
        self.c.sleep = lambda *a: False
        self.assertIsNone(self.attempt(res, {"Assets/A.cs": "model\n"}))
        self.assertEqual((self.status("T002")["status"], self.status("T002").get("attempts") or 0), ("running", 0))
        self.c.sleep = lambda *a: True
        self.assertEqual(self.attempt(res), cs.EXIT_STUCK)
        self.assertIn("index.lock", self.c.state.get("stuck_reason"))
        self.assertEqual((self.status("T002")["status"], self.status("T002").get("attempts") or 0), ("running", 0))

    def test_a_hook_that_rejects_the_change_is_a_normal_rejection(self):
        self.plan_two()
        self.c.commit_task = lambda *a: ("", "", "lint: Assets/A.cs has tabs; files over 100 MB belong in git lfs")
        self.attempt({"status": "done", "summary": "x", "requirements": {self.TAG: {"state": "done", "evidence": "Assets/A.cs:1"}}},
                     {"Assets/A.cs": "model\n"})
        self.assertIn("git commit failed", self.status("T002")["last_error"])
        self.assertEqual((self.status("T002")["attempts"], self.said("COMMIT_WAIT")), (1, []))

    def test_an_index_lock_never_passes_as_nothing_to_commit(self):
        self.plan_two()
        self.write("Assets/A.cs", "model\n")
        (self.root / ".git" / "index.lock").write_text("", encoding="utf-8")
        sha, _, err = self.c.commit_task(self.status("T002"), ["Assets/A.cs"])
        self.assertEqual(sha, "")
        self.assertTrue(cs.COMMIT_ENV_RE.search(err), err)
        (self.root / ".git" / "index.lock").unlink()
        self.assertEqual(self.c.commit_task(self.status("T002"), ["Assets/A.cs"])[2], "")

    def test_code_written_behind_the_logs_back_is_checked_by_the_controller(self):
        res = self.plan_two()
        self.c.cfg["heal"]["verify"] = True
        checks = []
        self.c.verify_in_editor = lambda *_: checks.append(1) or ("failed", "EditMode: 1 of 3 test(s) failed", "EditMode 2/3")
        old = StreamLog(self.root / ".git").compile(ts="2026-12-01T10:00:00.000Z").green()
        self.attempt(res, {"Assets/A.cs": "model\n"}, old)  # the file on disk is newer than that check
        self.assertEqual(checks, [1])
        self.assertIn("test gate", self.status("T002")["last_error"])
        self.c.verify_in_editor = lambda *_: ("unavailable", "", "")
        self.attempt(res, None, old)
        self.assertEqual(self.status("T002")["status"], "done")  # nobody could check: warned, not rejected
        self.assertEqual(len(self.said("COMPILE_MTIME_WARN")), 1)

    def suites(self):
        def cls(name, body, n=3):
            tests = "".join(f"        [UnityTest]\n        public IEnumerator T{i}() {{ {body} }}\n" for i in range(n))
            return (f"namespace CampaignTests\n{{\n    /// <summary>a class of tests</summary>\n    public class {name}\n    {{\n"
                    f"        private sealed class Fake {{ }}\n{tests}    }}\n}}\n")
        self.write("Assets/_Project/Features/Shop/ShopController.cs", "public class ShopController { }\n")
        self.write("Assets/_Project/Features/Shop/ShopRail.cs", "public class ShopRail { ShopController c; }\n")
        self.write("Assets/_Project/Features/Gear/GearController.cs", "public class GearController { }\n")
        self.write(f"{self.PLAY}/CampaignBootSmokeTests.cs", cls("CampaignBootSmokeTests", "", 1))
        for n, name, body in ((1, "Shop", "ShopController x;"), (3, "Rail", "ShopRail x;"), (4, "Gear", "GearController x;")):
            self.write(f"{self.PLAY}/T00{n}_{name}PlayTests.cs", cls(f"T00{n}_{name}PlayTests", body))
        self.write(f"{self.EDIT}/T001_PriceTests.cs", cls("T001_PriceTests", ""))
        self.write(f"{self.EDIT}/T002_RuleTests.cs", cls("T002_RuleTests", "", 2))

    def names(self, changed, **t):
        got = cs.own_tests(self.repo, self.c.cfg, dict(task("T002"), **t), changed)
        return got if got is None else tuple([x.split(".")[1].split("_")[0] for x in got[m]] for m in ("EditMode", "PlayMode"))

    def test_a_task_runs_its_own_tests_and_the_boot_smoke(self):
        self.suites()
        smoke, shop = "CampaignBootSmokeTests", "Assets/_Project/Features/Shop/ShopController.cs"
        self.assertEqual(cs.test_classes(self.repo, "PlayMode")["CampaignTests.T001_ShopPlayTests"]["tests"], 3)
        self.assertEqual(self.names([shop]), (["T002"], [smoke]))  # nobody guesses which older tests the change reaches
        self.assertEqual(self.names([shop], id="T009"), ([], [smoke]))
        self.assertEqual(self.names([f"{self.PLAY}/T004_GearPlayTests.cs", f"{self.EDIT}/T001_PriceTests.cs"]),
                         (["T001", "T002"], [smoke, "T004"]))
        self.assertEqual(self.names([shop], id="T009", must_run={"EditMode": ["CampaignTests.T001_PriceTests"], "PlayMode": ["CampaignTests.T003_RailPlayTests"]}),
                         (["T001"], [smoke, "T003"]))
        self.assertEqual(self.names([f"{self.PLAY}/CampaignTests.PlayMode.asmdef"]), (["T002"], [smoke]))
        self.c.cfg["tests"]["perTask"] = "full"
        self.assertIsNone(self.names([shop]))

    def test_classes_whose_tests_live_in_a_base_class_are_found(self):
        self.write(f"{self.EDIT}/T005_BaseTests.cs", "namespace CampaignTests\n{\n    public abstract class T005_Base\n    {\n"
                   "        [TestCaseSource(nameof(Rows))]\n        public void A(int x) { }\n    }\n"
                   "    public sealed class T005_OneTests : T005_Base { }\n    public static class T005_Rows { }\n}\n")
        self.assertEqual(list(cs.test_classes(self.repo, "EditMode")), ["CampaignTests.T005_OneTests"])

    def test_own_runs_pass_the_gate_and_count_towards_the_whole_suite(self):
        res = self.plan_two()
        self.suites()
        self.commit("suites")
        shop = {"Assets/_Project/Features/Shop/ShopController.cs": "public class ShopController { int a; }\n"}
        res["requirements"][self.TAG]["evidence"] = "Assets/_Project/Features/Shop/ShopController.cs:1"
        log = StreamLog(self.root / ".git").compile().run("EditMode", "e1", testNames=["CampaignTests.T002_RuleTests"]).job(
            "e1", total=2).run("PlayMode", "p1", testNames=["CampaignTests.CampaignBootSmokeTests"]).job(
            "p1", total=1, mode="PlayMode")
        self.attempt(res, shop, log)
        self.assertEqual((self.status("T002")["status"], self.c.state.get("since_full")), ("done", 1))
        self.assertEqual(self.status("T002")["tests_result"], "EditMode 2/2 (own) · PlayMode 1/1 (own)")

    def test_only_the_missing_part_is_run_by_the_controller(self):
        res = self.plan_two()
        self.suites()
        self.commit("suites")
        self.c.cfg["heal"]["verify"] = True
        res["requirements"][self.TAG]["evidence"] = "Assets/_Project/Features/Shop/ShopController.cs:1"
        asked = []
        self.c.verify_in_editor = lambda need=None, *a: asked.append(need) or ("ok", "", "EditMode 2/2")
        log = StreamLog(self.root / ".git").compile().run(
            "PlayMode", "p1", testNames=["CampaignTests.CampaignBootSmokeTests"]).job("p1", total=1, mode="PlayMode")
        self.attempt(res, {"Assets/_Project/Features/Shop/ShopController.cs": "public class ShopController { int a; }\n"}, log)
        self.assertEqual(asked, [{"EditMode": ["CampaignTests.T002_RuleTests"]}])
        self.assertEqual(self.status("T002")["status"], "done")

    def test_the_whole_suite_is_due_by_count_and_before_a_round_ends(self):
        due, todo = self.c.suite_due, task("T009")
        self.assertFalse(due("PLAN", None))
        self.c.state.set(since_full=1)
        self.assertFalse(due("EXECUTE", dict(todo, status="pending")))
        for kind in ("CONFORM", "PLAN", "DONE", "OWNER"):
            self.assertTrue(due(kind, None))
        self.assertFalse(due("STUCK", None))
        self.c.state.set(since_full=9)
        self.assertFalse(due("EXECUTE", dict(todo, status="pending")))
        self.c.state.set(since_full=10)
        self.assertTrue(due("EXECUTE", dict(todo, status="pending")))
        self.assertFalse(due("EXECUTE", dict(todo, status="running")))
        self.assertFalse(due("EXECUTE", dict(todo, status="pending", regression=True)))
        self.c.tests_on = False
        self.assertFalse(due("PLAN", None))

    def suite_says(self, verdict, failed=(), detail=""):
        def run(*_a):
            self.c.last_failed, self.c.last_flaky = list(failed), []
            return verdict, detail, "PlayMode"
        self.c.verify_in_editor = run

    def test_a_red_suite_puts_a_regression_task_first_and_a_green_one_resets(self):
        self.suites()
        self.commit("CampaignSimple: T010 x")
        self.c.state.set(since_full=5, suite_green="abc123")
        cs.save_tasks(self.repo, [dict(task("T008"), status="done"), dict(task("T009"), status="pending")])
        self.suite_says("failed", ["CampaignTests.T004_GearPlayTests.T1"], "PlayMode: 1 of 10 failed")
        self.assertIsNone(self.c.regress(cs.load_tasks(self.repo), {"rounds": 3}))
        ts = cs.load_tasks(self.repo)
        self.assertEqual([t["id"] for t in ts], ["T008", "T011", "T009"])
        t = ts[1]
        self.assertEqual((t["must_run"], t["round"], t["regression"]), ({"PlayMode": ["CampaignTests.T004_GearPlayTests"]}, 3, True))
        self.assertEqual(cs.decide(ts, None)[1]["id"], "T011")
        self.assertIn("abc123..HEAD", t["goal"])
        self.assertIn("Regression task", "\n".join(cs.heal_lines(t)))
        self.assertTrue(self.c.suite_due("PLAN", None))  # the round cannot end before it is green
        self.suite_says("ok")
        self.c.regress(ts, {"rounds": 3})
        self.assertEqual((self.c.state.get("since_full"), self.c.state.get("suite_tried")), (0, {}))

    def test_a_suite_that_stays_red_ends_with_the_owner_not_in_a_loop(self):
        self.suites()
        self.commit("base2")
        self.ledger()
        cs.save_tasks(self.repo, [])
        self.suite_says("failed", ["CampaignTests.T004_GearPlayTests.T1"], "red")
        for _ in range(4):
            self.c.state.set(since_full=1)
            self.assertIsNone(self.c.regress(cs.load_tasks(self.repo), {"rounds": 1}))
        self.assertEqual(len(cs.load_tasks(self.repo)), 3)
        self.assertIn("still fails", cs.load_ledger(self.repo)["followups"][0]["text"])
        self.assertEqual(self.c.state.get("since_full"), 0)
        self.c.state.set(since_full=1)
        self.c.regress(cs.load_tasks(self.repo), {"rounds": 1})  # known: no new task
        self.assertEqual((len(cs.load_tasks(self.repo)), self.c.state.get("since_full")), (3, 0))

    def test_a_suite_that_cannot_run_is_never_taken_for_green(self):
        self.c.editor_recovery = lambda n: None
        self.suite_says("unavailable")
        self.c.state.set(since_full=2)
        with mock.patch.object(cs.Bridge, "find", return_value=object()):  # it answers, yet no suite ends
            self.assertEqual([self.c.regress([], None) for _ in range(3)], [None, None, cs.EXIT_STUCK])
        waits = []
        self.c.wait_for_editor = lambda n: waits.append(n) or True
        with mock.patch.object(cs.Bridge, "find", return_value=None):  # it is gone: waited for once, then one more try
            self.assertEqual([self.c.regress([], None) for _ in range(4)], [None, None, None, cs.EXIT_STUCK])
        self.assertEqual((waits, self.c.state.get("since_full")), ([4], 2))

    def test_the_controller_reruns_only_the_failed_tests(self):
        calls = []

        class Fake:
            stays = False

            def call(self, route, body=None, timeout=0):
                if route == "compilation/errors":
                    return {"count": 0}
                if route == "testing/get-job":
                    return {"jobId": "old", "status": "succeeded"}
                if route == "testing/run-tests":
                    calls.append((body["mode"], body.get("testNames")))
                    red = body["mode"] == "PlayMode" and (self.stays or not body.get("testNames"))
                    n = 1 if body.get("testNames") else 9
                    return {"jobId": f"j{len(calls)}", "status": "failed" if red else "succeeded",
                            "progress": {"failuresSoFar": [{"fullName": "CampaignTests.X.A"}] if red else []},
                            "summary": {"total": n, "passed": n - int(red), "failed": int(red)}}
                return {}
        fake = Fake()
        with mock.patch.object(cs.Bridge, "find", return_value=fake), mock.patch.object(cs.time, "sleep"):
            got = self.c.verify_in_editor()
            self.assertEqual(got[0], "ok")
            self.assertIn("PlayMode 9/9 · 1 flaky", got[2])
            self.assertEqual(calls, [("EditMode", None), ("PlayMode", None), ("PlayMode", ["CampaignTests.X.A"])])
            fake.stays = True
            self.assertEqual(self.c.verify_in_editor()[0], "failed")
            self.assertEqual(self.c.last_failed, ["CampaignTests.X.A"])
            calls.clear()
            self.assertEqual(self.c.verify_in_editor({})[0], "ok")
            self.assertEqual(calls, [])

    def test_a_suite_left_by_a_stopped_session_restarts_the_editor(self):
        for status, cmd, times in (("running", ["restart"], 1), ("running", None, 0), ("succeeded", ["restart"], 0)):
            bridge = mock.Mock(call=mock.Mock(return_value={"jobId": "a", "status": status}))
            with mock.patch.object(cs.Bridge, "find", return_value=bridge), mock.patch.object(cs.time, "sleep"), \
                    mock.patch.object(cs, "restart_unity_cmd", return_value=cmd), \
                    mock.patch.object(cs.subprocess, "run") as run:
                self.c.drop_orphan_suite()  # None: the project has no restart script
            self.assertEqual(run.call_count, times, (status, cmd))

    def test_check_names_source_problems_before_any_suite(self):
        self.plan_two()
        self.suites()
        self.commit("suites")
        cs.save_tasks(self.repo, [dict(self.status("T002"), status="running", pre_dirty={}, tests=[
            {"call": "Shop.Price(1)", "expect": "63"}])])
        self.write("Assets/_Project/Features/Shop/ShopController.cs", "public class ShopController { int a; }\n")

        def check():
            out = io.StringIO()
            with mock.patch.object(cs, "tests_active", return_value=True), contextlib.redirect_stdout(out), \
                    mock.patch.object(cs, "preflight", return_value=(True, "")):
                return cs.cmd_check(self.repo, argparse.Namespace()), out.getvalue()
        code, text = check()
        self.assertEqual(code, 1)
        self.assertIn("no test file of this task", text)
        self.assertNotIn("RUN ", text)
        self.write(f"{self.TESTS}/T002_ShopTests.cs", "Assert.AreEqual(63, Shop.Price(1));")
        code, text = check()
        self.assertEqual(code, 0, text)
        self.assertIn('RUN  unity_testing_run_tests {"mode": "EditMode", "testNames": ["CampaignTests.T002_RuleTests"]}', text)
        self.assertIn('"testNames": ["CampaignTests.CampaignBootSmokeTests"]', text)
        self.assertNotIn("NOTE", text)
        self.write(f"{self.PLAY}/T002_ShopPlayTests.cs", "namespace CampaignTests\n{\n    public class T002_ShopPlayTests\n    {\n"
                   + "        [UnityTest]\n        public IEnumerator A() { }\n" * 6 + "    }\n}\n")
        code, text = check()
        self.assertEqual(code, 0)  # a note, never a rejection
        self.assertIn("NOTE 6 PlayMode tests in this task, 5 are enough", text)

    def test_parks_in_a_row_wait_before_the_next_heal(self):
        waits = []
        self.c.sleep = lambda s, *a: waits.append(s) or True
        for row in (3, 4, 9):
            cs.save_tasks(self.repo, [dict(task("T001"), status="parked", last_error="x")])
            self.c.state.set(parks_in_a_row=row)
            self.assertTrue(self.c.heal_stuck("parked: T001"))
        self.assertEqual(waits, [3600, 21600])

    def test_a_start_leaves_the_leftovers_of_a_park_to_their_task(self):
        self.write("Assets/Mới/Held.cs", "task\n")
        held = cs.dirty_snapshot(self.repo)
        with mock.patch.multiple(
                cs, config_or_exit=lambda repo: (self.c.cfg, 0), doctor_checks=lambda *a, **k: [],
                refresh_ledger=lambda *a, **k: ({"reqs": {}}, [], [], []), needs_adopt=lambda *a: False,
                decide=lambda *a: ("STUCK", None, "parked: T001"), launch_detached=lambda repo: (2 ** 22 + 1, "a test")):
            for relaunch, rounds, dev, code, want in (
                    (False, 2, False, cs.EXIT_ERROR, ("parked", 0)), (True, 2, False, cs.EXIT_ERROR, ("parked", 2)),
                    (False, 0, False, cs.EXIT_ERROR, ("pending", 2)), (False, 2, True, cs.EXIT_CONFIG, ("parked", 2))):
                self.c.cfg["heal"]["maxRounds"] = rounds
                cs.save_tasks(self.repo, [dict(task("T001"), status="parked", heals=2, attempts=2, parked_left=held)])
                if dev:
                    self.write("Assets/Dev.cs", "dev\n")
                err = io.StringIO()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                    got = cs.cmd_start(self.repo, argparse.Namespace(force=False, relaunch=relaunch))
                self.assertEqual((got, self.status("T001")["status"], self.status("T001")["heals"]), (code, *want), err.getvalue())
                self.assertEqual("Dev.cs" in err.getvalue(), dev)
                self.assertNotIn("Held", err.getvalue())

    def test_a_start_by_hand_clears_the_parks_in_a_row(self):
        """The owner fixed the cause and starts again: no hour of waiting; a watchdog relaunch keeps the count."""
        self.repo.git("add", "-A")
        self.repo.git("commit", "-qm", "clean tree")
        self.write("Assets/InitTestScene6f1e.unity", "left by an Editor that crashed\n")  # nobody's work: no reason to refuse
        with mock.patch.multiple(
                cs, config_or_exit=lambda repo: (self.c.cfg, 0), doctor_checks=lambda *a, **k: [],
                refresh_ledger=lambda *a, **k: ({"reqs": {}}, [], [], []), needs_adopt=lambda *a: False,
                decide=lambda *a: ("STUCK", None, "parked: T001"),
                launch_detached=lambda repo: (2 ** 22 + 1, "a test")):  # no such process: start gives up at once
            for relaunch, left in ((True, 4), (False, 0)):
                cs.save_tasks(self.repo, [dict(task("T001"), status="parked", last_error="x", editor_lost=4)])
                self.c.state.set(parks_in_a_row=4, editor_lost_by="T001")
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    cs.cmd_start(self.repo, argparse.Namespace(force=False, relaunch=relaunch))
                self.assertEqual(cs.C.State(self.repo).get("parks_in_a_row"), left)
                self.assertEqual((cs.C.State(self.repo).get("editor_lost_by"), self.status("T001").get("editor_lost")),
                                 ("T001", 4) if relaunch else (None, None))

    # -- nobody's work gets lost ------------------------------------------------------------------------------------
    def broken_filter(self, *globs):
        """git cannot add these files on this machine (git-lfs missing with a required filter)."""
        self.write(".git/info/attributes", "".join(f"{g} filter=nolfs\n" for g in globs))
        for k, v in (("clean", "false"), ("smudge", "cat"), ("required", "true")):
            self.git("config", f"filter.nolfs.{k}", v)

    def test_a_park_never_reverts_what_it_could_not_save(self):
        self.broken_filter("*.png")
        self.write("Assets/A.cs", "mine\n")
        self.write("Assets/New.cs", "new\n")
        self.write("Assets/pic.png", "pixels\n")
        t = dict(task("T001"), status="parked", last_error="gate")
        ref = self.c.park("T001", "why", {}, t)
        self.assertEqual(self.git("diff", "--name-only", f"{ref}^", ref).split(), ["Assets/A.cs", "Assets/New.cs"])
        self.assertEqual((self.root / "Assets/A.cs").read_text(), "one\ntwo\nthree\nfour\nfive\nsix\n")
        self.assertFalse((self.root / "Assets/New.cs").exists())
        self.assertEqual((self.root / "Assets/pic.png").read_text(), "pixels\n")
        self.assertEqual(list(t["parked_left"]), ["Assets/pic.png"])
        cs.save_tasks(self.repo, [dict(t, parked_ref=ref)])
        self.c.unpark("T001")  # the picture is still the task's own, not a file of the dev
        self.assertEqual(cs.task_scope(self.repo, self.status("T001")["pre_dirty"])["paths"],
                         ["Assets/A.cs", "Assets/New.cs", "Assets/pic.png"])
        self.assertNotIn("parked_left", self.status("T001"))

    def test_a_park_that_saves_nothing_leaves_the_tree_alone(self):
        for how in ("add", "commit-tree", "update-ref"):
            with self.subTest(how):
                self.write("Assets/A.cs", "mine\n")
                self.write("Assets/New.cs", "new\n")
                real = self.repo.git

                def git(*a, **k):
                    if how in a and k.get("env"):
                        return subprocess.CompletedProcess(a, 128, "", "fatal: no")
                    return real(*a, **k)
                t = dict(task("T001"))
                with mock.patch.object(self.repo, "git", git):
                    self.assertEqual(self.c.park("T001", "why", {}, t), "")
                self.assertEqual((self.root / "Assets/A.cs").read_text(), "mine\n")
                self.assertTrue((self.root / "Assets/New.cs").exists())
                self.assertEqual(sorted(t["parked_left"]), ["Assets/A.cs", "Assets/New.cs"])

    def test_a_locked_index_never_leaves_half_a_revert(self):
        self.write("Assets/A.cs", "mine\n")
        self.write("Assets/New.cs", "new\n")
        lock, waits = self.root / ".git" / "index.lock", []
        lock.write_text("", encoding="utf-8")
        self.assertEqual(cs.revert_paths(self.repo, ["Assets/A.cs", "Assets/New.cs"]), ["Assets/A.cs", "Assets/New.cs"])
        self.assertTrue((self.root / "Assets/New.cs").exists())
        self.c.sleep = lambda s, *a: waits.append(s) or (len(waits) < 2 or lock.unlink() or True)
        self.assertTrue(self.c.park("T001", "why", {}, {}))  # saved through its own index, put back once the lock is gone
        self.assertEqual((waits, self.git("status", "--porcelain")), ([30, 60], ""))

    def test_a_second_park_keeps_the_first_save(self):
        self.write("Assets/New.cs", "first\n")
        one = self.git("rev-parse", self.c.park("T001", "why"))
        self.write("Assets/New.cs", "second\n")
        ref = self.c.park("T001", "why")
        self.assertEqual(self.git("rev-parse", f"{ref}^2"), one)
        self.assertEqual(self.git("show", f"{ref}:Assets/New.cs"), "second")
        self.git("reset", "-q", "--hard")
        self.assertEqual(cs.restore_parked(self.repo, ref, {}), (1, []))

    def test_what_was_never_ported_is_not_forgotten_by_the_next_round(self):
        self.write("Assets/B.cs", "task v1\n")
        self.write("Assets/New.cs", "n\n")
        t = dict(task("T001"), status="parked", last_error="gate")
        t["parked_ref"] = self.c.park("T001", "a", {}, t)
        one = self.git("rev-parse", t["parked_ref"])
        self.write("Assets/B.cs", "a later task\n")
        self.commit("later")
        cs.save_tasks(self.repo, [t])
        self.c.unpark("T001")
        t = self.status("T001")
        self.assertEqual((t["port"], t["port_old"], t["restored"]), (["Assets/B.cs"], {}, 1))
        for ported, want in ((False, {"Assets/B.cs": one}), (True, {})):  # round 2 leaves B.cs alone, round 3 ports it
            if ported:
                self.write("Assets/B.cs", "a later task + task v1\n")
            t["parked_ref"] = self.c.park("T001", "b", t["pre_dirty"], t)
            cs.save_tasks(self.repo, [dict(t, status="parked")])
            self.c.unpark("T001")
            t = self.status("T001")
            self.assertEqual((t["port"], t["port_old"]), ([], want))
            self.assertEqual(f"git show {one[:10]}:Assets/B.cs" in "\n".join(cs.heal_lines(t)), not ported)
        self.assertEqual(self.git("show", f"{one[:10]}:Assets/B.cs"), "task v1")

    def test_a_round_that_changes_nothing_keeps_the_save_of_the_round_before(self):
        self.plan_two()
        self.c.cfg["execute"]["maxAttempts"] = 1
        blocked = {"status": "blocked", "reason": "x"}
        self.attempt(blocked, {"Assets/A.cs": "work\n"})
        ref = self.status("T002")["parked_ref"]
        self.write("Assets/A.cs", "a later task\n")
        self.commit("later")
        self.c.unpark("T002")
        self.assertEqual(self.status("T002")["port"], ["Assets/A.cs"])
        self.attempt(blocked)  # nothing in the tree to save
        two = self.status("T002")
        self.assertEqual((two["status"], two["parked_ref"]), ("parked", ref))
        self.c.unpark("T002")
        self.assertEqual((self.status("T002")["port"], self.git("show", f"{ref}:Assets/A.cs")), (["Assets/A.cs"], "work"))

    def test_the_devs_own_files_never_come_back_with_a_parked_task(self):
        self.write("Assets/A.cs", "dev work\n")
        self.write("secret.txt", "private\n")
        pre = cs.dirty_snapshot(self.repo)
        self.write("Assets/A.cs", "dev work + task\n")
        self.write("Assets/New.cs", "task\n")
        ref = self.c.park("T001", "why", pre)
        self.assertEqual(self.git("diff", "--name-only", f"{ref}^", ref).split(), ["Assets/A.cs", "Assets/New.cs"])
        self.assertEqual((self.root / "Assets/A.cs").read_text(), "dev work + task\n")
        self.git("stash", "-q", "-u")  # `start` asks for a clean tree
        self.assertEqual(cs.restore_parked(self.repo, ref, {}), (1, ["Assets/A.cs"]))
        self.assertEqual((self.git("status", "--porcelain"), (self.root / "secret.txt").exists()), ("?? Assets/New.cs", False))

    def test_a_ref_of_an_older_version_is_ported_by_hand(self):
        """<= 1.3.x saved the whole tree: which files were the dev's is not known any more."""
        self.write("Assets/A.cs", "task\n")
        self.write("secret.txt", "private\n")
        self.git("add", "-A")
        old = self.git("commit-tree", self.git("write-tree"), "-p", "HEAD", "-m", "campaign-simple parked T001\n\nwhy")
        self.git("update-ref", "refs/campaign-simple/parked/T001", old)
        self.git("reset", "-q", "--hard")
        self.assertEqual(cs.restore_parked(self.repo, "refs/campaign-simple/parked/T001", {}), (0, ["Assets/A.cs", "secret.txt"]))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_a_path_that_is_gone_does_not_keep_the_others_out_of_the_commit(self):
        self.plan_two()
        names = [f"Assets/F{i:03d}.cs" for i in range(150)]
        for n in names:
            self.write(n, "x\n")
        (self.root / names[7]).unlink()
        sha, _, err = self.c.commit_task(self.status("T002"), names)
        self.assertEqual((bool(sha), err), (True, ""))
        self.assertEqual(len(self.git("show", "--name-only", "--format=", "HEAD").split()), 149)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_a_file_git_cannot_add_is_an_error_not_a_smaller_commit(self):
        self.plan_two()
        self.broken_filter("*.png")
        self.write("Assets/A.cs", "x\n")
        self.write("Assets/pic.png", "x\n")
        head = self.git("rev-parse", "HEAD")
        for paths in (["Assets/A.cs", "Assets/pic.png"], ["Assets/pic.png"]):
            sha, _, err = self.c.commit_task(self.status("T002"), paths)
            self.assertEqual(sha, "")
            self.assertTrue(cs.COMMIT_ENV_RE.search(err), err)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        with mock.patch.object(cs, "stage_paths", return_value=[]):  # nothing staged, no message either
            self.assertIn("git staged nothing", self.c.commit_task(self.status("T002"), ["Assets/A.cs"])[2])

    def test_the_test_runners_own_scene_belongs_to_nobody(self):
        self.write("Assets/InitTestScene6f1e.unity", "scene\n")
        self.write("Assets/InitTestScene6f1e.unity.meta", "meta\n")
        self.write("Assets/Levels/InitTestScene.unity", "a real one\n")
        self.assertEqual(list(cs.dirty_snapshot(self.repo)), ["Assets/Levels/InitTestScene.unity"])

    def test_a_git_that_cannot_tell_is_an_error_not_a_clean_tree(self):
        with mock.patch.object(self.repo, "git", return_value=subprocess.CompletedProcess([], 128, "", "fatal: bad")), \
                mock.patch.object(cs.time, "sleep"):
            self.assertRaises(RuntimeError, cs.dirty_snapshot, self.repo)

    def test_a_lock_file_at_the_gates_costs_no_attempt(self):
        res, lock, waits = self.plan_two(), self.root / ".git" / "index.lock", []
        self.c.sleep = lambda s, *a: waits.append(s) or (lock.unlink() if len(waits) == 2 else None) or True
        self.attempt(res, {"Assets/A.cs": "model\n", ".git/index.lock": ""})
        self.assertEqual((self.status("T002")["status"], self.status("T002")["attempts"], waits), ("done", 1, [30, 60]))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_a_push_that_hangs_after_the_commit_is_a_failed_push(self):
        res = self.plan_two()
        self.c.cfg["push"] = True
        self.git("remote", "add", "origin", "https://example.invalid/x.git")
        real = self.repo.git
        hang = self.root / ".git" / "hang.sh"
        hang.write_text("#!/bin/sh\nsleep 30\n", encoding="utf-8")
        hang.chmod(0o755)
        self.git("remote", "set-url", "origin", "ssh://x.invalid/r.git")
        self.git("config", "core.sshCommand", str(hang))
        self.repo.git = lambda *a, **k: real(*a, **(dict(k, timeout=1) if a[0] == "push" else k))
        self.attempt(res, {"Assets/A.cs": "model\n"})
        self.assertIn("PUSH FAILED", self.c.push())
        self.assertEqual(self.status("T002")["status"], "done")
        self.assertTrue(cs.COMMIT_ENV_RE.search("git commit timed out after 1800s"))

    def test_a_read_only_session_takes_back_only_what_it_did_itself(self):
        self.write("Assets/Old.cs", "dirty before\n")
        pre, head = cs.dirty_snapshot(self.repo), self.repo.head()
        self.write("Assets/A.cs", "the session\n")
        self.write("Assets/Probe.cs", "the session\n")
        self.write("Assets/Dev.cs", "the dev\n")
        self.write(".claude/scripts/x.py", "an update\n")
        self.git("add", "Assets/B.cs")
        self.write("Assets/B.cs", "the dev, committed\n")
        self.git("commit", "-qm", "dev", "--", "Assets/B.cs")
        dev = self.repo.head()
        log = self.root / ".git" / "s.jsonl"

        def said(*uses):
            log.write_text("".join(json.dumps({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "name": n, "input": i}]}}) + "\n" for n, i in uses), encoding="utf-8")
        said(("Read", {"file_path": "Assets/Dev.cs"}), ("Edit", {"file_path": str(self.root / "Assets/A.cs")}),
             ("Bash", {"command": "echo x > Assets/Probe.cs"}))
        self.c.undo_readonly(log, pre, [head, self.c.head_now()[1]])
        self.assertEqual(self.repo.head(), dev)
        self.assertEqual(sorted(cs.dirty_snapshot(self.repo)), [".claude/scripts/x.py", "Assets/Dev.cs", "Assets/Old.cs"])
        ref = self.git("for-each-ref", "--format=%(refname)", "refs/campaign-simple/stray/")
        self.assertEqual(self.git("show", f"{ref}:Assets/Probe.cs"), "the session")
        said(("Bash", {"command": "git add -A && git commit -m 'by the session'"}))
        self.c.undo_readonly(log, cs.dirty_snapshot(self.repo), [head, self.c.head_now()[1]])  # refused: the dev's commit is not its own
        self.assertEqual(self.repo.head(), dev)
        pre = cs.dirty_snapshot(self.repo)
        self.write("Assets/Late.cs", "the session\n")
        self.git("add", "Assets/Late.cs")
        self.by_session("commit", "-qm", "by the session", "--", "Assets/Late.cs")
        self.write("Assets/Old.cs", "dirty before + the session\n")
        said(("Bash", {"command": "echo x > Assets/Late.cs; echo x >> Assets/Old.cs; git commit -m 'by the session'"}))
        self.c.undo_readonly(log, pre, [dev, self.c.head_now()[1]])
        self.assertEqual((self.repo.head(), (self.root / "Assets/Late.cs").exists()), (dev, False))
        self.assertEqual((self.root / "Assets/Old.cs").read_text(), "dirty before + the session\n")  # the dev's work is in it

    def test_what_counts_as_a_change_or_a_commit_of_the_session(self):
        path = "Assets/_Project/A.cs"
        sh = lambda c, tool="Bash": [(tool, {"command": c, "description": f"git commit {path}"})]
        for c in (f"cat > {path} <<'E'\nx\nE", f"echo x >> \"{path}\"", f"sed -i '' 's|a|b|;s/c/d/' {path}", f"rm -f x {path}",
                  f"rm {path}.meta", f"cp /tmp/a.cs {path}", f"git checkout -- {path}", f"cd x && mv {path} y", f"cat a | tee {path}",
                  f"python3 -c 'open(\"{path}\", \"w\").write(1)'", f"python3 - <<E\nPath('{path}').write_text('x')\nE",
                  f"echo x > /repo/{path}", f"sed -i.bak -e 's/;/|/' \"{path}\"", f"perl -0pi -e 's/a/b/' {path}", f"cat x 2>&1 >{path}"):
            self.assertTrue(cs.session_wrote(sh(c), path), c)
        self.assertTrue(cs.session_wrote(sh(path.replace("/", "\\").join(("Set-Content ", " x")), "PowerShell"), path))
        self.assertTrue(cs.session_wrote([("Edit", {"file_path": f"/repo/{path}"})], path + ".meta"))
        for c in (f"sed -n 1,40p {path}", f"git grep -n Gold -- {path}", f"cat {path} > /tmp/x", f"cp {path} /tmp/x", f"cat {path} | tee /tmp/x",
                  f"echo x > {path}.bak", f"cat > logs/out.json <<E\n{{\"evidence\": \"{path}:12\"}}\nE", f"git diff HEAD~1 {path}",
                  f"sed -n 1,20p x.cs; grep -in foo {path}", f"sed -n 1p {path} | grep -i x", f"cat > logs/o <<E\nEmit -> {path}:42\nE",
                  f"python3 - <<E\nd = {{'e': '{path}:3'}}; json.dump(d, open('logs/o.json', 'w'))\nE"):
            self.assertFalse(cs.session_wrote(sh(c), path), c)
        self.assertFalse(cs.session_wrote([("Write", {"file_path": "/repo/logs/o.json", "content": path}),
                                           ("Edit", {"file_path": f"/repo/Other{path}"})], path))

    @unittest.skipIf(os.name == "nt", "a POSIX filter")
    def test_a_git_that_times_out_leaves_no_lock_file(self):
        self.write(".git/info/attributes", "*.png filter=slow\n")
        self.git("config", "filter.slow.clean", "sleep 20; cat")
        self.write("Assets/p.png", "x\n")
        r = self.repo.git("add", "-A", "--", "Assets/p.png", timeout=1)
        self.assertEqual((r.returncode, (self.root / ".git/index.lock").exists()), (124, False))
        self.assertTrue(cs.COMMIT_ENV_RE.search(r.stderr))

    @unittest.skipIf(os.name == "nt", "a POSIX hook")
    def test_a_commit_that_failed_is_not_taken_for_the_devs(self):
        """HEAD moves while the hooks run (a pull): git refuses our commit, the new HEAD is not ours."""
        res, waits, hooks = self.plan_two(), [], self.root / ".git" / "hk"
        hooks.mkdir()
        (hooks / "pre-commit").write_text("#!/bin/sh\n[ -e .git/once ] && exit 0\ntouch .git/once\nunset GIT_INDEX_FILE\n"
                                          "git update-ref HEAD $(git commit-tree HEAD^{tree} -p HEAD -m 'team pull')\n", encoding="utf-8")
        (hooks / "pre-commit").chmod(0o755)
        self.git("config", "core.hooksPath", str(hooks))
        self.c.sleep = lambda s, *a: waits.append(s) or True
        self.attempt(res, {"Assets/A.cs": "model\n"})
        self.assertEqual((self.status("T002")["status"], self.status("T002")["attempts"], waits), ("done", 1, [30]))
        self.assertEqual(self.git("log", "-2", "--format=%s").split("\n")[1], "team pull")
        self.assertEqual(self.git("show", "--name-only", "--format=", "HEAD"), "Assets/A.cs")
        (hooks / "pre-commit").unlink()
        (hooks / "post-commit").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        self.write("Assets/A.cs", "model 2\n")
        sha, _, err = self.c.commit_task(dict(task("T003"), pre_dirty={}))
        self.assertEqual((bool(sha), err), (True, ""))

    def test_a_merge_of_the_dev_is_waited_for_never_swallowed(self):
        res, waits = self.plan_two(), []
        br = self.git("rev-parse", "--abbrev-ref", "HEAD")
        self.git("checkout", "-q", "-b", "up")
        self.write("Assets/B.cs", "theirs\n")
        self.write("Assets/Team.cs", "team\n")
        self.commit("team")
        self.git("checkout", "-q", br)
        self.write("Assets/B.cs", "ours\n")
        self.commit("ours")
        merge = lambda: subprocess.run(["git", "merge", "up"], cwd=self.root, capture_output=True)

        def sleep(s, *a):
            waits.append(s)
            if len(waits) == 2:
                self.write("Assets/B.cs", "both\n")
                self.git("add", "Assets/B.cs", "Assets/Team.cs")
                self.git("commit", "-qm", "merged by the dev")
            return True
        self.c.sleep = sleep
        self.attempt(res, {"Assets/A.cs": "model\n"}, during=merge)
        self.assertEqual((self.status("T002")["status"], waits), ("done", [30, 60]))
        self.assertEqual(self.git("show", "--name-only", "--format=", "HEAD"), "Assets/A.cs")
        self.assertEqual(self.git("log", "-1", "--format=%s", "HEAD^"), "merged by the dev")
        self.git("reset", "-q", "--hard", "HEAD~2")
        merge()
        errors = []
        self.assertEqual((cs.stage_paths(self.repo, ["Assets/A.cs"], errors), len(errors)), ([], 1))
        cs.unstage(self.repo)
        self.assertTrue((self.root / ".git/MERGE_HEAD").exists() and cs.COMMIT_ENV_RE.search(errors[0]))

    def test_a_merge_the_session_left_open_does_not_stop_the_run(self):
        res = self.plan_two()
        self.c.sleep = lambda *a: self.fail("waited for nobody")
        log = lambda out: StreamLog(self.root / ".git").call("Bash", {"command": "git -C . cherry-pick abc"}, out).compile().green()
        open_ = {"Assets/A.cs": "model\n", ".git/CHERRY_PICK_HEAD": self.repo.head() + "\n"}
        self.attempt(res, open_, log=log("CONFLICT (content): Merge conflict in x"))
        self.assertEqual(self.status("T002")["status"], "done")
        cs.save_tasks(self.repo, [dict(t, status="running") if t["id"] == "T002" else t for t in cs.load_tasks(self.repo)])
        waits = []
        self.c.sleep = lambda s, *a: waits.append(s) or len(waits) < 3
        self.attempt(res, open_, log=log("ok"))  # its own went well: the open one is the dev's
        self.assertEqual((len(waits), (self.root / ".git/CHERRY_PICK_HEAD").exists()), (3, True))
        self.c.sleep = lambda s, *a: waits.append(s) or True
        self.assertEqual(self.attempt(res, during=lambda: self.fail("a session was paid for")), cs.EXIT_STUCK)
        self.assertEqual(len(waits), 3 + cs.COMMIT_ENV_TRIES)
        cs.save_tasks(self.repo, [dict(task("T009"), status="parked")])
        self.assertFalse(self.c.heal_stuck("only parked tasks left"))
        self.assertEqual(self.status("T009")["status"], "parked")

    def test_a_git_status_that_fails_at_the_gates_is_waited_for(self):
        res, waits, real = self.plan_two(), [], cs.dirty_snapshot
        self.c.sleep = lambda s, *a: waits.append(s) or True

        def snap(repo):
            if (self.root / "Assets/New.cs").exists() and len(waits) < 2:
                raise RuntimeError("git status failed: git-lfs filter-process: command not found")
            return real(repo)
        with mock.patch.object(cs, "dirty_snapshot", snap):
            self.attempt(res, {"Assets/A.cs": "model\n", "Assets/New.cs": "n\n"})
        self.assertEqual((self.status("T002")["status"], self.status("T002")["attempts"], waits), ("done", 1, [30, 60]))

    def test_a_park_that_is_killed_while_it_waits_is_not_forgotten(self):
        self.write("Assets/New.cs", "task\n")
        self.write("Assets/B.cs", "task\n")
        t = dict(task("T001"), status="running", pre_dirty={})
        cs.save_tasks(self.repo, [t])
        with mock.patch.object(cs, "revert_paths", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.c.park("T001", "why", {}, t)
        (self.root / "Assets/New.cs").unlink()  # one was put back already, the other not
        self.assertEqual(self.status("T001")["status"], "parked")
        self.c.unpark("T001")
        t = self.status("T001")
        self.assertEqual((t["port"], cs.task_scope(self.repo, t["pre_dirty"])["paths"]), ([], ["Assets/B.cs", "Assets/New.cs"]))

    def test_what_a_park_left_in_the_tree_is_still_the_tasks_without_the_heal(self):
        res = self.plan_two()
        self.write("Assets/Held.cs", "task\n")
        self.write("Assets/Dev.cs", "dev\n")
        rows = cs.load_tasks(self.repo)
        rows[1]["parked_left"] = {"Assets/Held.cs": cs.dirty_snapshot(self.repo)["Assets/Held.cs"]}
        cs.save_tasks(self.repo, rows)
        self.attempt(res, {"Assets/A.cs": "model\n"})
        self.assertEqual(self.git("show", "--name-only", "--format=", "HEAD").split(), ["Assets/A.cs", "Assets/Held.cs"])
        self.assertEqual(self.git("status", "--porcelain"), "?? Assets/Dev.cs")

    def test_a_heal_names_every_file_it_could_not_bring_back(self):
        for p in ("Assets/M.cs", "Assets/D.cs"):
            self.write(p, "1\n2\n3\n4\n5\n")
        self.commit("base2")
        for p in ("Assets/M.cs", "Assets/D.cs", "Assets/Z.cs"):
            self.write(p, "1\n2\n3\n4\ntask\n")
        t = dict(task("T001"), status="parked", last_error="gate")
        t["parked_ref"] = self.c.park("T001", "why", {}, t)
        cs.save_tasks(self.repo, [t])
        self.write("Assets/M.cs", "head\n2\n3\n4\n5\n")
        self.commit("later")
        self.write("Assets/D.cs", "the dev, since the park\n")
        real = Path.write_bytes

        def locked(p, data):
            if p.name == "M.cs":
                raise PermissionError(13, "in use")
            return real(p, data)
        with mock.patch.object(Path, "write_bytes", locked):
            self.c.unpark("T001")
        t = self.status("T001")
        self.assertEqual((t["restored"], sorted(t["port"])), (1, ["Assets/D.cs", "Assets/M.cs"]))
        self.assertEqual((self.root / "Assets/D.cs").read_text(), "the dev, since the park\n")
        self.assertEqual(cs.task_scope(self.repo, t["pre_dirty"])["paths"], ["Assets/Z.cs"])
        # a park of 1.4.0 that was healed there knows its files, not the save: that one is under the new save
        t.pop("port_sha")
        old = self.git("rev-parse", t["parked_ref"])
        t["parked_ref"] = self.c.park("T001", "b", t["pre_dirty"], t)
        cs.save_tasks(self.repo, [dict(t, status="parked")])
        self.c.unpark("T001")
        self.assertEqual(self.status("T001")["port_old"], {"Assets/D.cs": old, "Assets/M.cs": old})

    def test_a_file_that_holds_what_was_saved_is_not_ported(self):
        self.write("Assets/New.cs", "task\n")
        t = dict(task("T001"), status="parked", last_error="gate")
        t["parked_ref"] = self.c.park("T001", "why", {}, t)
        cs.save_tasks(self.repo, [t])
        self.write("Assets/New.cs", "task\n")  # written again by Unity: the task's, as it was
        self.c.unpark("T001")
        t = self.status("T001")
        self.assertEqual((t["port"], cs.task_scope(self.repo, t["pre_dirty"])["paths"]), ([], ["Assets/New.cs"]))
        # a ref of 1.3.x holds the whole tree: what the dev still has as it was is theirs, and nothing to port
        self.write("Assets/Dev.cs", "dev\n")
        self.git("add", "-A")
        old = self.git("commit-tree", self.git("write-tree"), "-p", "HEAD", "-m", "campaign-simple parked T001\n\nwhy")
        self.git("reset", "-q")
        (self.root / "Assets/New.cs").unlink()
        self.git("update-ref", "refs/campaign-simple/parked/T001", old)
        cs.save_tasks(self.repo, [dict(task("T001"), status="parked", parked_ref="refs/campaign-simple/parked/T001")])
        self.c.unpark("T001")
        t = self.status("T001")
        self.assertEqual((t["port"], cs.task_scope(self.repo, t["pre_dirty"])["paths"]), (["Assets/New.cs"], []))

    def test_an_add_that_hangs_is_not_tried_per_file(self):
        calls, real = [], self.repo.git

        def git(*a, **k):
            if "add" in a:
                calls.append(a)
                return subprocess.CompletedProcess(a, 124, "", "git add timed out after 900s")
            return real(*a, **k)
        self.repo.git = git
        bad = cs.git_add(self.repo, [f"Assets/{i}.cs" for i in range(150)])
        self.assertEqual((len(bad), len(calls)), (150, 1))

    def test_odd_paths_of_a_task_are_staged_and_put_back(self):
        self.write(".gitignore", "*.log\n")
        self.write("Assets/F", "a file\n")
        self.commit("base2")
        self.write("Assets/forced.log", "x\n")
        self.git("add", "-f", "Assets/forced.log")
        self.write("Assets/InitTestScene1.unity", "x\n")
        self.git("add", "Assets/InitTestScene1.unity")
        (self.root / "Assets/F").unlink()
        self.write("Assets/F/inner.cs", "x\n")
        paths, errors = cs.task_scope(self.repo, {})["paths"], []
        self.assertEqual(paths, ["Assets/F", "Assets/F/inner.cs", "Assets/forced.log"])
        self.assertEqual(([p for _, p in cs.stage_paths(self.repo, paths, errors)], errors), (paths, []))
        saved = cs.save_paths(self.repo, paths, "refs/x", "m")
        self.assertEqual((saved, cs.revert_paths(self.repo, saved)), (paths, []))
        self.assertEqual((self.root / "Assets/F").read_text(), "a file\n")
        self.write("Assets/A.cs", "the dev\n")  # unreadable when the task started: never the task's
        self.assertEqual(cs.task_scope(self.repo, {"Assets/A.cs": ""})["paths"], [])

    def by_session(self, *a):
        env = dict(os.environ, GIT_COMMITTER_NAME=cs.SESSION_COMMITTER, GIT_AUTHOR_NAME=cs.SESSION_COMMITTER)
        subprocess.run(["git", *a], cwd=self.root, capture_output=True, text=True, check=True, env=env)
        return self.repo.head()

    def test_only_the_sessions_own_commits_are_undone(self):
        def team(subject):
            self.write(f"Assets/{subject}.cs", subject + "\n")
            self.commit(subject)
            return self.repo.head()

        def mine(subject, *more):
            self.write(f"Assets/{subject}.cs", subject + "\n")
            self.git("add", "-A")
            return self.by_session("commit", "-qm", subject, *more)
        log = StreamLog(self.root / ".git").shell("git commit -m 'fix: x'").shell("git pull").save()
        back = lambda before, path=log: cs.before_own_commits(self.repo, path, before)
        start = self.repo.head()
        self.assertIsNone(back(start))
        fix = team("fix")
        self.assertIsNone(back(start))  # its own commit was refused: the dev's stays, whatever it is called
        mine("one")
        own = mine("two")
        self.assertEqual((back(start), back(fix)), (fix, fix))
        team("on top")
        self.assertIsNone(back(start))  # somebody built on it: no history is rewritten
        self.git("reset", "-q", "--hard", fix)
        for more in (["-m", "fix better"], ["--no-edit"]):  # the commit it started from, amended
            self.write("Assets/A.cs", "more\n")
            self.git("add", "-A")
            self.by_session("commit", "-q", "--amend", *more)
            self.assertEqual(back(fix), fix)
            self.git("reset", "-q", "--hard", fix)
        self.git("checkout", "-q", "-b", "up", start)
        up = team("upstream")
        self.git("checkout", "-q", "-B", "work", fix)
        self.by_session("rebase", "-q", "up")
        self.assertEqual(self.git("log", "-1", "--format=%cn"), cs.SESSION_COMMITTER)
        self.assertIsNone(back(fix))  # the older commit it moved is not its own
        moved = self.repo.head()
        mine("three")
        self.assertEqual(back(fix), moved)
        self.git("commit", "-q", "--amend", "--no-edit")  # what a `pull --rebase` of the dev leaves: their committer name
        self.assertEqual(self.git("log", "-1", "--format=%cn"), "t")
        self.assertEqual(back(fix), moved)
        self.by_session("merge", "-q", "--no-ff", "-m", "m", own)
        self.assertIsNone(back(fix))
        self.git("checkout", "-q", "-B", "work", own)
        self.git("reset", "-q", "--soft", "HEAD~1")
        self.assertIsNone(back(own))  # the dev did that
        self.assertEqual(back(own, StreamLog(self.root / ".git").shell("git -C . reset --soft HEAD~1").save()), own)
        self.assertTrue(up)

    def test_a_session_commits_under_its_own_name_only_while_it_runs(self):
        seen = []
        with mock.patch.object(cs.C.Controller, "run_claude_once", lambda s, *a: seen.append(
                (a, *{os.environ["GIT_COMMITTER_NAME"], os.environ["GIT_AUTHOR_NAME"]}))), \
                mock.patch.dict(os.environ):
            os.environ.pop("GIT_COMMITTER_NAME", None)
            self.c.run_claude_once("p", "m")
            self.assertNotIn("GIT_COMMITTER_NAME", os.environ)
            os.environ["GIT_COMMITTER_NAME"] = "dev"
            self.c.run_claude_once("q")
            self.assertEqual(os.environ["GIT_COMMITTER_NAME"], "dev")
        self.assertEqual(seen, [(("p", "m"), cs.SESSION_COMMITTER), (("q",), cs.SESSION_COMMITTER)])

    def test_a_commit_of_a_session_that_did_not_finish_never_stays(self):
        self.plan_two()
        self.c.cfg["execute"]["maxAttempts"] = 1
        before = self.repo.head()

        def commit():
            self.git("add", "Assets/A.cs")
            self.by_session("commit", "-qm", "half done")
        self.attempt({"status": "blocked", "reason": "x"}, {"Assets/A.cs": "broken\n"}, during=commit)
        t = self.status("T002")
        self.assertEqual((self.repo.head(), t["status"]), (before, "parked"))
        self.assertEqual(self.git("show", f"{t['parked_ref']}:Assets/A.cs"), "broken")

        def lost(*_a, **_k):
            self.write("Assets/A.cs", "half\n")
            commit()
            raise cs.C.AuthFailure("not logged in")
        cs.save_tasks(self.repo, [dict(t, status="pending") if t["id"] == "T002" else t for t in cs.load_tasks(self.repo)])
        self.c.claude = lost
        with mock.patch.object(cs, "ensure_scaffold", return_value=[]), self.assertRaises(cs.C.AuthFailure):
            self.c.execute("T002")
        self.assertEqual((self.repo.head(), (self.root / "Assets/A.cs").read_text()), (before, "half\n"))

    def test_a_file_of_the_dev_and_the_task_is_committed_after_a_heal(self):
        self.write("Assets/A.cs", "dev work\n")
        pre = cs.dirty_snapshot(self.repo)
        self.write("Assets/A.cs", "dev work + task\n")
        self.write("Assets/New.cs", "task\n")
        for changed, want in ((False, ["Assets/A.cs", "Assets/New.cs"]), (True, ["Assets/New.cs"])):
            t = dict(task("T001"), status="parked", last_error="gate")
            t["parked_ref"] = self.c.park("T001", "why", pre, t)
            cs.save_tasks(self.repo, [t])
            if changed:
                self.write("Assets/A.cs", "the dev went on\n")
            self.c.unpark("T001")
            t = self.status("T001")
            self.assertEqual((cs.task_scope(self.repo, t["pre_dirty"])["paths"], t["port"]),
                             (want, ["Assets/A.cs"] if changed else []))

    def test_a_park_survives_a_git_that_breaks_after_the_save(self):
        self.write("Assets/New.cs", "task\n")
        real, calls, t = cs.dirty_snapshot, [], dict(task("T001"))

        def snap(repo):
            calls.append(1)
            if len(calls) > 1:
                raise RuntimeError("git status failed")
            return real(repo)
        with mock.patch.object(cs, "dirty_snapshot", snap):
            ref = self.c.park("T001", "why", {}, t)
        self.assertEqual(self.git("show", f"{ref}:Assets/New.cs"), "task")
        self.assertNotIn("parked_left", t)

    # -- every way out is bounded -----------------------------------------------------------------------------------
    def test_an_editor_only_the_session_cannot_reach_stops_after_three_sessions(self):
        self.plan_two()
        self.c.sleep = lambda *a: True
        self.c.editor_recovery = lambda n: self.fail("a healthy Editor was restarted")
        with mock.patch.object(cs.Bridge, "find", return_value=object()):
            self.assertEqual([self.attempt({"status": "editor_required"}) for _ in range(3)], [None, None, cs.EXIT_STUCK])
            self.assertIn(".mcp.json", self.c.state.get("stuck_reason"))
            self.attempt({"status": "editor_required"})
            self.attempt({"status": "blocked", "reason": "x"})  # it was reached in between: the count starts over
            self.assertEqual(self.c.state.get("editor_unreached"), 0)
        self.assertEqual(self.status("T002")["attempts"], 1)

    def test_an_editor_that_never_comes_back_needs_a_person_in_the_end(self):
        self.plan_two()
        tries = []
        self.c.sleep, self.c.editor_recovery = (lambda *a: True), tries.append
        with mock.patch.object(cs.Bridge, "find", return_value=None), mock.patch.object(cs.C, "sleep_scale", return_value=0):
            codes = [self.attempt({"status": "editor_required"}) for _ in range(4)]
        self.assertEqual((codes, tries), ([None, None, None, cs.EXIT_STUCK], [1, 2, 3, 4, 5, 6, 7, 8]))

    def test_a_task_that_kills_the_editor_every_time_is_parked(self):
        """The Editor comes back after every restart and is gone again in the next session."""
        self.plan_two()
        self.c.sleep = lambda *a: True
        alive = []  # answers right after a restart only
        self.c.editor_recovery = lambda n: alive.append(1)
        sessions = 0
        with mock.patch.object(cs.Bridge, "find", side_effect=lambda *_: alive.pop() if alive else None), \
                mock.patch.object(cs.C, "sleep_scale", return_value=0):
            while self.status("T002")["status"] in ("pending", "running") and sessions < 40:
                sessions += 1
                alive.clear()
                self.assertIsNone(self.attempt({"status": "editor_required"}, {"Assets/A.cs": "while (true) {}\n"}))
        two = self.status("T002")
        self.assertEqual((two["status"], sessions), ("parked", 4 + self.c.cfg["execute"]["maxAttempts"]))
        self.assertIn("hangs or crashes it", two["last_error"])
        self.c.unpark("T002")
        self.assertNotIn("editor_lost", self.status("T002"))

    def test_an_editor_that_dies_whatever_the_task_stops_the_run(self):
        self.plan_two()
        cs.save_tasks(self.repo, [self.status("T001"), dict(self.status("T002"), editor_lost=4)])
        self.c.sleep = lambda *a: True
        self.c.editor_recovery = lambda n: None
        self.c.state.set(editor_lost_by="T001")
        with mock.patch.object(cs.Bridge, "find", return_value=None):
            self.assertEqual(self.attempt({"status": "editor_required"}), cs.EXIT_STUCK)
            self.assertIn("two tasks in a row", self.c.state.get("stuck_reason"))
            self.attempt({"status": "blocked", "reason": "x"})  # a session that had an Editor: the count starts over
            self.assertEqual((self.c.state.get("editor_lost_by"), self.status("T002").get("editor_lost")), (None, None))

    def test_a_pull_during_the_session_stays_out_of_the_tasks_commit(self):
        res = self.plan_two()

        def commit():
            self.write("Assets/Team.cs", "a teammate\n")
            self.git("add", "Assets/Team.cs")
            self.git("commit", "-qm", "team", "--", "Assets/Team.cs")
        look = StreamLog(self.root / ".git").shell("git log --oneline -3").compile().green()
        self.attempt(res, {"Assets/A.cs": "model\n"}, log=look, during=commit)
        self.assertEqual(self.status("T002")["status"], "done")
        self.assertEqual(self.git("log", "-1", "--format=%s", "HEAD~1"), "team")
        self.assertEqual(self.git("show", "--name-only", "--format=", "HEAD"), "Assets/A.cs")

    def test_the_final_pass_never_reopens_what_the_owner_already_has(self):
        led = self.ledger(R1={"status": "external_dependency", "set_aside": True}, R2={"status": "verified"},
                          R3={"status": "owner_deferred"}, R4={"status": "built", "conform": "due"})
        led["final_run"] = {"failures": 0, "decisions": True}
        data = {"results": {"R4": {"state": "verified", "evidence": "Assets/A.cs:1"}},
                "undeclared_deviations": [{"decision": "D01", "why": "x", "tags": ["R1", "R2", "R3"]}]}
        self.c.apply_conformance(led, [led["reqs"]["R4"]], data, "final")
        self.assertEqual([led["reqs"][k]["status"] for k in ("R1", "R2", "R3")],
                         ["external_dependency", "partial", "owner_deferred"])
        self.assertEqual(led["final_run"]["failures"], 1)

    def test_the_self_heal_opens_a_bounded_number_of_final_passes(self):
        cs.save_tasks(self.repo, [])
        self.ledger(R1={"status": "verified"})
        why = "final conformance pass failed 3 time(s)"
        self.assertEqual([self.c.heal_stuck(why) for _ in range(cs.FINAL_HEALS + 1)], [True] * cs.FINAL_HEALS + [False])

    def test_the_watchdog_respects_a_stop_and_a_run_that_needs_a_person(self):
        self.assertFalse(cs.watchdog_due({"status": "stuck"}, False, {}, 1, 1e6)[0])
        self.c.state.set(status="running")
        with mock.patch.object(cs, "cmd_start", return_value=7) as start, contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.dict(os.environ):
            (self.repo.state_dir / "stop.json").write_text('{"mode": "graceful"}', encoding="utf-8")
            self.assertEqual(cs.cmd_watchdog(self.repo, argparse.Namespace(action="check")), 0)
            start.assert_not_called()
            (self.repo.state_dir / "stop.json").unlink()
            self.assertEqual(cs.cmd_watchdog(self.repo, argparse.Namespace(action="check")), 7)

    # -- the gates stay the gates -----------------------------------------------------------------------------------
    def test_a_baseline_claim_is_checked_and_never_removes_older_tests(self):
        res = self.plan_two()
        self.c.cfg["heal"]["verify"] = True
        self.c.verify_in_editor = lambda *_: ("ok", "", "EditMode 3/3 · PlayMode 1/1")
        self.attempt({"status": "blocked", "reason": "baseline: T001 fails"})
        two = self.status("T002")
        self.assertEqual((two.get("heals"), two["attempts"]), (None, 1))
        self.assertIn("they are green (EditMode 3/3", two["last_error"])
        cs.save_tasks(self.repo, [self.status("T001"), dict(two, attempts=0, last_error=None)])
        red, a = [], self.root / "Assets/A.cs"  # red: an older test fails whatever the task does
        self.c.verify_in_editor = lambda *_: ("failed", "1 of 3 failed", "") if red or "breaks" in a.read_text() else ("ok", "", "3/3")
        self.attempt({"status": "blocked", "reason": "baseline: T001 fails"}, {"Assets/A.cs": "breaks T001\n", "Assets/New.cs": "n\n"})
        two = self.status("T002")  # its own change breaks the test: that is no baseline
        self.assertEqual((two.get("heals"), two.get("aside")), (None, None))
        self.assertIn("the failure is this task's own", two["last_error"])
        self.assertEqual((a.read_text(), (self.root / "Assets/New.cs").read_text()), ("breaks T001\n", "n\n"))
        red.append(1)
        cs.save_tasks(self.repo, [self.status("T001"), dict(two, attempts=0)])
        self.attempt({"status": "blocked", "reason": "baseline: T001 fails"})
        self.assertEqual(self.status("T002")["heals"], 1)  # red without the task's files too: accepted at once
        self.assertEqual(cs.task_scope(self.repo, self.status("T002")["pre_dirty"])["paths"], ["Assets/A.cs", "Assets/New.cs"])
        self.c.cfg["execute"]["maxAttempts"], self.c.cfg["heal"]["verify"] = 9, False
        rel, why = f"{self.TESTS}/T001_ChestTests.cs", {"T001": "GDD Balance: the old value was wrong"}
        for n in range(2):  # not reported again the second time: still refused
            self.attempt(dict(res, updated_tests=why if n == 0 else {}), {"Assets/A.cs": "m\n", rel: "[Test] public void Hp() { }\n"})
            self.assertIn("were removed (StandIn)", self.status("T002")["last_error"])
        self.attempt(dict(res, updated_tests=why), {rel: "[Test] public void StandIn() { Assert.AreEqual(1, X.Models(4)); }\n"
                                                         "[Test] public void Hp() { }\n"})
        self.assertEqual(self.status("T002")["status"], "done")

    def test_a_baseline_check_never_loses_the_work_it_sets_aside(self):
        self.plan_two()
        self.c.cfg["heal"]["verify"] = True
        self.git("update-ref", "refs/campaign-simple/parked/T002", "HEAD")  # an older save of the same task
        a, new = self.root / "Assets/A.cs", self.root / "Assets/New.cs"
        base = a.read_text()

        def dies(*_):
            self.assertEqual((a.read_text(), new.exists(), self.status("T002")["status"]), (base, False, "running"))
            raise SystemExit("killed")
        self.c.verify_in_editor = dies
        with self.assertRaises(SystemExit):
            self.attempt({"status": "blocked", "reason": "baseline"}, {"Assets/A.cs": "work\n", "Assets/New.cs": "n\n"})
        self.assertEqual((a.read_text(), new.read_text()), ("work\n", "n\n"))
        with mock.patch.object(self.c, "bring_back", side_effect=SystemExit("power cut")), self.assertRaises(SystemExit):
            self.attempt({"status": "blocked", "reason": "baseline"})
        self.assertEqual((a.read_text(), new.exists(), bool(self.status("T002")["aside"])), (base, False, True))
        self.write("Assets/B.cs", "the dev meanwhile\n")
        seen = []
        self.c.verify_in_editor = lambda *_: ("ok", "", "3/3")
        self.attempt({"status": "blocked", "reason": "x"}, during=lambda: seen.append((a.read_text(), new.read_text())))
        self.assertEqual((seen, self.status("T002").get("aside")), ([("work\n", "n\n")], None))
        self.assertEqual((self.root / "Assets/B.cs").read_text(), "the dev meanwhile\n")
        t = self.status("T002")
        self.git("config", "core.autocrlf", "true")
        new.write_bytes(b"1\n2\n")
        self.assertEqual(self.c.baseline_check([t], t, ["Assets/A.cs", "Assets/New.cs"]), (("ok", "", "3/3"), []))
        self.assertEqual((new.read_bytes(), a.read_bytes()), (b"1\n2\n", b"work\n"))
        self.git("config", "core.autocrlf", "false")
        # nothing could be saved: nothing leaves the tree, and an older save never comes back over it
        with mock.patch.object(cs, "save_paths", side_effect=RuntimeError("disk full")):
            t = self.status("T002")
            self.assertEqual(self.c.baseline_check([t], t, ["Assets/A.cs"]), (("unavailable", "", ""), []))
        self.assertEqual(a.read_text(), "work\n")

    def test_a_baseline_claim_runs_what_it_names(self):
        self.plan_two()
        self.suites()
        self.commit("suites")
        self.c.cfg["heal"]["verify"] = True
        asked, t = [], self.status("T002")
        smoke, shop = "CampaignTests.CampaignBootSmokeTests", "CampaignTests.T001_ShopPlayTests"
        own, price = "CampaignTests.T002_RuleTests", "CampaignTests.T001_PriceTests"
        for claim, want in (("baseline: T001_ShopPlayTests.T1 fails", {"EditMode": [price, own], "PlayMode": [smoke, shop]}),
                            ("baseline: the tests of T001 fail", {"EditMode": [price, own], "PlayMode": [smoke, shop]}),
                            ("baseline: CampaignBootSmokeTests throws", {"EditMode": [own], "PlayMode": [smoke]}),
                            ("baseline: 3 tests fail", None), ("baseline: Assets/B.cs(3): error CS0103", None)):
            self.assertEqual(self.c.baseline_need(t, [], claim), want, claim)
        self.c.cfg["tests"]["perTask"] = "full"
        self.assertIsNone(self.c.baseline_need(t, [], "baseline: T001_ShopPlayTests.T1 fails"))
        self.c.cfg["tests"]["perTask"] = "own"

        def red(need=None, *_):  # what fails is on the owner's list already: that is no broken baseline
            asked.append(need)
            self.c.last_failed, self.c.last_unnamed = [shop + ".T1"], False
            return "failed", "PlayMode: 1 of 4 failed", "PlayMode 3/4"
        self.c.verify_in_editor = red
        self.c.state.set(suite_known=[shop + ".T1"])
        self.attempt({"status": "blocked", "reason": "baseline: T001_ShopPlayTests.T1 fails"})
        two = self.status("T002")
        self.assertEqual((asked, two.get("heals")), ([{"EditMode": [price, own], "PlayMode": [smoke, shop]}], None))
        self.assertIn("1 failing test(s) already with the owner", two["last_error"])
        self.c.state.set(suite_known=[])
        self.attempt({"status": "blocked", "reason": "baseline: T001_ShopPlayTests.T1 fails"}, {"Assets/A.cs": "x\n"})
        self.assertEqual(self.status("T002").get("heals"), 1)

    def test_a_baseline_claim_waits_for_the_devs_merge(self):
        self.plan_two()
        self.c.cfg["heal"]["verify"] = True
        br = self.git("rev-parse", "--abbrev-ref", "HEAD")
        self.git("checkout", "-q", "-b", "up")
        self.write("Assets/B.cs", "theirs\n")
        self.commit("team")
        self.git("checkout", "-q", br)
        self.write("Assets/B.cs", "ours\n")
        self.commit("ours")
        waits, seen = [], []

        def sleep(s, *a):
            waits.append(s)
            self.write("Assets/B.cs", "both\n")
            self.git("add", "Assets/B.cs")
            self.git("commit", "-qm", "merged by the dev")
            return True
        self.c.sleep = sleep
        self.c.verify_in_editor = lambda *_: seen.append(cs.git_operation(self.repo)) or ("ok", "", "3/3")
        self.attempt({"status": "blocked", "reason": "baseline: x"}, {"Assets/A.cs": "work\n"},
                     during=lambda: subprocess.run(["git", "merge", "up"], cwd=self.root, capture_output=True))
        self.assertEqual((len(waits), seen), (1, [""]))
        self.assertEqual((len(self.git("log", "-1", "--format=%p").split()), self.git("log", "-1", "--format=%s")),
                         (2, "merged by the dev"))
        self.assertEqual(((self.root / "Assets/A.cs").read_text(), (self.root / "Assets/B.cs").read_text()), ("work\n", "both\n"))

    def test_rough_polish_is_asked_before_the_tests_and_only_once(self):
        res = self.plan_two(workflow="new-ui", screen="Shop/Shop")
        self.suites()
        self.commit("suites")
        self.c.cfg["heal"]["verify"], self.c.cfg["mockup"]["enabled"] = True, False
        ran, old = [], StreamLog(self.root / ".git").compile()  # no test ran in the session
        self.c.verify_in_editor = lambda need=None, *_: ran.append(need) or ("ok", "", "PlayMode 1/1")
        with mock.patch.object(cs, "polish_problems", side_effect=lambda r, t, c, result: [] if "designer-pass" in (
                result.get("notes") or "") else ["no motion on the screen"]), \
                mock.patch.object(cs, "test_file_problems", return_value=[]):
            self.attempt(res, {"Assets/A.cs": "a\n"}, old)
            two = self.status("T002")
            self.assertEqual((ran, two["status"], two["polish_asked"]), ([], "running", True))
            self.assertIn("no motion on the screen", two["last_error"])
            with mock.patch.object(cs, "tests_active", return_value=False), mock.patch.object(
                    cs, "preflight", return_value=(True, "")), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cs.cmd_check(self.repo, argparse.Namespace()), 0)  # a note: the result line may answer it
            self.assertIn("NOTE polish: no motion", out.getvalue())
            self.attempt(res, {"Assets/A.cs": "b\n"}, StreamLog(self.root / ".git").compile())
        self.assertEqual((len(ran), self.status("T002")["status"]), (1, "done"))
        self.assertTrue(self.said("POLISH_WARN"))

    def test_the_commit_of_a_regression_task_keeps_its_id_taken(self):
        self.suites()
        self.commit("suites")
        t = cs.regression_task(self.repo, [task("T008")], None, "failed", "x", ["CampaignTests.T004_GearPlayTests.T1"], None, 3)
        self.assertEqual((t["id"], cs.commit_message(t)), ("T009", "+ Feat: T009 Regressions found by the whole test suite"))
        self.git("commit", "-q", "--allow-empty", "-m", cs.commit_message(t))
        self.assertEqual(cs.first_task_number([], self.repo), 10)

    def test_a_project_without_edit_mode_tests_yet_is_not_a_failure(self):
        job = lambda n: {"status": "succeeded", "summary": {"total": n, "passed": n, "failed": 0}}
        self.assertEqual(cs.editor_verdict({"EditMode": job(0), "PlayMode": job(1)}, True)[0], "ok")
        self.assertEqual(cs.editor_verdict({"EditMode": job(3), "PlayMode": job(0)}, True)[0], "failed")
        self.assertEqual(cs.editor_verdict({"EditMode": job(0), "PlayMode": job(0)}, False)[0], "ok")

    def test_retry_leaves_the_saved_work_to_the_self_heal(self):
        for on, rounds, want in ((True, 2, ("parked", 0)), (True, 0, ("pending", 2)), (False, 2, ("pending", 2))):
            cs.save_tasks(self.repo, [dict(task("T001"), status="parked", heals=2, attempts=2)])
            with mock.patch.object(self.repo, "load_config", return_value=({"heal": {"enabled": on, "maxRounds": rounds}}, {}, [])), \
                    contextlib.redirect_stdout(io.StringIO()):
                cs.cmd_retry(self.repo, argparse.Namespace(ids=["T001"], all=False))
            self.assertEqual((self.status("T001")["status"], self.status("T001")["heals"]), want)

    def test_the_tries_of_a_red_suite_are_counted_per_test(self):
        """A test that turns red later still gets its regression tasks, whatever the suites before it said."""
        self.suites()
        self.commit("base2")
        self.ledger()
        cs.save_tasks(self.repo, [])
        gear, shop, rail = (f"CampaignTests.{c}" for c in ("T004_GearPlayTests.T1", "T001_ShopPlayTests.T1", "T003_RailPlayTests.T1"))
        got = []
        for red in ([gear], [gear, shop], [shop], [gear], [gear, rail], [rail], [rail, gear]):
            self.c.state.set(since_full=4)
            self.suite_says("failed", red, "red")
            before = len(cs.load_tasks(self.repo))
            self.assertIsNone(self.c.regress(cs.load_tasks(self.repo), {"rounds": 1}))
            ts = cs.load_tasks(self.repo)
            got.append([c.split(".")[1][5:9] for c in ts[-1]["criteria"]] if len(ts) > before else [])
            for t in ts:
                t["status"] = "done"
            cs.save_tasks(self.repo, ts)
        self.assertEqual(got, [["Gear"], ["Gear", "Shop"], ["Shop"], ["Gear"], ["Rail"], ["Rail"], ["Rail"]])
        self.assertEqual([f["text"] for f in cs.load_ledger(self.repo)["followups"]],
                         [f"need owner: test {gear} still fails after 3 regression tasks"])
        self.assertEqual((self.c.state.get("suite_known"), self.c.state.get("since_full")), ([gear], 1))
        for i in range(5):  # tests given up one after the other: each had its own 3 tasks
            for n in (1, 2, 3, 3):
                self.assertEqual(self.red(f"CampaignTests.T002_RuleTests.N{i}")[1], len(ts) + 3 * i + n)
        self.suite_says("ok")
        self.c.regress([], None)
        self.assertEqual((self.c.state.get("suite_known"), self.c.state.get("suite_tried")), ([], {}))

    def red(self, *names):
        self.c.state.set(since_full=2)
        self.suite_says("failed", names, "red")
        code = self.c.regress(cs.load_tasks(self.repo), {"rounds": 1})
        return code, len(cs.load_tasks(self.repo))

    def test_red_suites_in_a_row_are_bounded_whatever_fails(self):
        self.suites()
        self.commit("base2")
        self.ledger()
        cs.save_tasks(self.repo, [])
        got = [self.red(f"CampaignTests.T001_PriceTests.Roll({i})") for i in range(cs.SUITE_ROW + 1)]
        self.assertEqual(got[-1], (None, cs.SUITE_ROW))
        self.assertEqual(self.c.state.get("since_full"), 0)  # the round can end
        self.assertIn(f"after {cs.SUITE_ROW} regression tasks in a row", cs.load_ledger(self.repo)["followups"][0]["text"])
        got = [self.red(f"CampaignTests.T001_PriceTests.Roll({i})")[1] for i in range(50, 54)]  # the next row is a short one
        self.assertEqual(got, [cs.SUITE_ROW + n for n in (1, 2, 3, 3)])
        self.red("CampaignTests.T001_PriceTests.Roll(53)")  # only listed ones: the count starts over
        self.assertEqual(self.c.state.get("suite_row"), 0)
        self.c.state.set(suite_row=cs.SUITE_ROW, since_full=2)
        self.suite_says("errors", [], "CS0103")
        self.assertEqual(self.c.regress([], None), cs.EXIT_STUCK)

    def test_a_listed_test_neither_uses_up_the_tries_of_others_nor_stays_an_excuse(self):
        self.suites()
        self.commit("base2")
        self.ledger()
        cs.save_tasks(self.repo, [])
        known, boot = "CampaignTests.T004_GearPlayTests.T1", "CampaignTests.CampaignBootSmokeTests.T0"
        self.c.state.set(suite_known=[known])
        for i in range(1, 6):  # broken and repaired five times
            self.assertEqual(self.red(known, boot), (None, i))
            self.assertEqual(self.red(known), (None, i))
        self.assertEqual(self.c.state.get("suite_known"), [known])
        self.red(boot)  # the listed one passes again
        self.assertEqual(self.c.state.get("suite_known"), [])
        self.assertEqual(self.red(boot, known), (None, 7))
        self.assertIn(f"`{known}` passes.", cs.load_tasks(self.repo)[0]["criteria"])

    def test_every_test_that_is_given_up_reaches_the_owners_list(self):
        self.suites()
        self.commit("base2")
        self.ledger()
        cs.save_tasks(self.repo, [])
        names = [f"CampaignTests.T001_PriceTests.C({i})" for i in range(40)]
        self.c.state.set(suite_tried=dict.fromkeys(names, 3))
        self.red(*names)
        rows = cs.load_ledger(self.repo)["followups"]
        self.assertEqual((len(rows), "10 more tests" in rows[-1]["text"], names[39] in rows[-1]["text"]), (31, True, True))
        led = cs.load_ledger(self.repo)
        for f in led["followups"]:
            f["status"] = "closed"
        cs.save_ledger(self.repo, led)
        self.c.state.set(suite_tried=dict.fromkeys(names, 3), suite_known=[])
        self.red(*names)
        self.assertEqual(len(cs.L.open_followups(cs.load_ledger(self.repo))), 31)

    def test_a_rerun_that_dies_halfway_proves_nothing(self):
        names = [f"CampaignTests.T001_PriceTests.{x}" for x in "KAB"]

        class Fake:
            def call(self, route, body=None, timeout=0):
                if route == "compilation/errors":
                    return {"count": 0}
                if route == "testing/get-job":
                    return {"jobId": "old", "status": "succeeded"}
                if route != "testing/run-tests":
                    return {}
                again = len(body.get("testNames") or []) == 3
                return dict({"jobId": "j", "status": "failed", "summary": {"total": 3, "passed": 0, "failed": 1 if again else 3},
                             "progress": {"failuresSoFar": [{"fullName": n} for n in (names[:1] if again else names)]}},
                            **({"error": "Job became stale after domain reload"} if again else {}))
        with mock.patch.object(cs.Bridge, "find", return_value=Fake()), mock.patch.object(cs.time, "sleep"):
            self.assertEqual(self.c.verify_in_editor({"EditMode": ["CampaignTests.T001_PriceTests"]})[0], "failed")
        self.assertEqual((self.c.last_failed, self.c.last_flaky), (names, []))
        cls = "CampaignTests.T001_PriceTests"
        log = StreamLog(self.root / ".git").compile().run("EditMode", "e1", testNames=[cls]).job(
            "e1", "failed", total=3, failed=3, failures=["T001_PriceTests.K", "T001_PriceTests.A", "T001_PriceTests.B"])
        log.run("EditMode", "e2", testNames=names).call(
            "mcp__unity__unity_testing_get_job", {"jobId": "e2"}, {
                "jobId": "e2", "status": "failed", "mode": "EditMode", "error": "Job became stale after domain reload",
                "progress": {"failuresSoFar": [{"fullName": names[0]}]}, "summary": {"total": 3, "passed": 0, "failed": 1}})
        path = log.save()
        got = cs.suite_evidence(path, False, None, {"EditMode": [cls], "PlayMode": []}, {names[0]})
        self.assertEqual((got["status"], got["flaky"]), ("failed", []))

    def test_a_regression_task_runs_a_parametrised_fixture(self):
        self.suites()
        t = cs.regression_task(self.repo, [], None, "failed", "red", ["CampaignTests.T001_PriceTests(2).T1"], None, 3)
        self.assertEqual(t["must_run"], {"EditMode": ["CampaignTests.T001_PriceTests"]})

    def test_a_stop_ends_what_is_dead_or_waiting(self):
        for status, want in (("running", "stopped"), ("error", "stopped"), ("stuck", "stuck"), ("done", "done")):
            self.c.state.set(status=status)
            with contextlib.redirect_stdout(io.StringIO()):
                cs.cmd_stop(self.repo, argparse.Namespace(now=False))
            self.assertEqual(cs.C.State(self.repo).get("status"), want)
        self.assertFalse((self.repo.state_dir / "stop.json").exists())
        stop = []
        self.c.stop_request = lambda: bool(stop)
        self.c.waits = 0

        def recover(n):
            self.c.waits += 1
        self.c.editor_recovery = recover
        with mock.patch.object(cs.Bridge, "find", return_value=None), \
                mock.patch.object(cs.time, "monotonic", side_effect=(x * 10000.0 for x in range(99))):
            self.c.sleep = lambda s, *a: True
            self.assertFalse(self.c.wait_for_editor(1))
        self.c.waits = 0
        self.c.sleep = lambda s, *a: (stop.append(1) if self.c.waits == 5 else None) or not stop
        ticks = iter(range(10 ** 6))
        with mock.patch.object(cs.Bridge, "find", return_value=None), \
                mock.patch.object(cs.time, "monotonic", side_effect=lambda: next(ticks) * (3000.0 if self.c.waits < 5 else 1.0)):
            self.assertTrue(self.c.wait_for_editor(1))  # a stop in the last window is a stop, not `stuck`

    def test_what_a_run_of_a_class_covers(self):
        for name, want in (("N.X.T1", True), ("N.X(2).T1", True), ("N.X.T1(3)", True), ("N.XY.T1", False)):
            self.assertEqual(cs._filter_covers({"testNames": ["N.X"]}, name), want, name)

    def test_a_failure_that_names_no_test_is_never_taken_for_a_known_one(self):
        self.suites()
        self.commit("base2")
        known = "CampaignTests.T004_GearPlayTests.T1"
        for verdict, failed, unnamed in (("errors", [], False), ("failed", [], False), ("failed", [known], True)):
            with self.subTest(verdict=verdict, failed=failed):
                cs.save_tasks(self.repo, [])
                self.c.state.set(since_full=2, suite_known=[known], suite_tried={})
                self.suite_says(verdict, failed, "PlayMode ran 0 tests")
                self.c.last_unnamed = unnamed
                got = [self.c.regress(cs.load_tasks(self.repo), None) for _ in range(4)]
                self.assertEqual((got, len(cs.load_tasks(self.repo))), ([None, None, None, cs.EXIT_STUCK], 3))
                self.assertIn("still red after 3", self.c.state.get("stuck_reason"))

    def test_the_controllers_run_tells_failures_without_a_name(self):
        class Fake:
            def call(self, route, body=None, timeout=0):
                if route == "compilation/errors":
                    return {"count": 0}
                if route == "testing/get-job":
                    return {"jobId": "old", "status": "succeeded"}
                if route == "testing/run-tests":
                    none = body["mode"] == "PlayMode"  # no boot smoke: a failure that names no test
                    red = not none
                    return {"jobId": "j", "status": "failed" if red else "succeeded",
                            "progress": {"failuresSoFar": [{"fullName": "CampaignTests.X.A"}] if red else []},
                            "summary": {"total": 0 if none else 1, "passed": 0, "failed": int(red)}}
                return {}
        with mock.patch.object(cs.Bridge, "find", return_value=Fake()), mock.patch.object(cs.time, "sleep"):
            self.assertEqual(self.c.verify_in_editor()[0], "failed")
            self.assertEqual((self.c.last_failed, self.c.last_unnamed), (["CampaignTests.X.A"], True))
            self.assertEqual(self.c.verify_in_editor({"EditMode": None})[0], "failed")
            self.assertEqual((self.c.last_failed, self.c.last_unnamed), (["CampaignTests.X.A"], False))

    def test_a_failing_test_the_owner_has_blocks_no_other_task(self):
        res = self.plan_two()
        self.suites()
        self.commit("suites")
        boot = "CampaignTests.CampaignBootSmokeTests"

        def log():
            return StreamLog(self.root / ".git").compile().run("EditMode", "e1", testNames=["CampaignTests.T002_RuleTests"]).job(
                "e1", total=2).run("PlayMode", "p1", testNames=[boot]).job(
                "p1", "failed", total=2, failed=1, mode="PlayMode", failures=["CampaignBootSmokeTests.Old"])
        self.attempt(res, {"Assets/A.cs": "T04 model\n"}, log())
        self.assertIn("1 of 2 test(s) failed", self.status("T002")["last_error"])
        self.c.state.set(suite_known=[boot + ".Old"])
        self.attempt(res, {"Assets/A.cs": "T04 model 2\n"}, log())
        two = self.status("T002")
        self.assertEqual(two["status"], "done")
        self.assertIn("1 failing test(s) already with the owner", two["tests_result"])

    def test_the_controllers_own_check_ignores_only_tests_the_owner_has(self):
        res = self.plan_two()
        self.suites()
        self.commit("suites")
        self.c.cfg["heal"]["verify"] = True
        self.c.cfg["execute"]["maxAttempts"] = 9
        self.c.state.set(suite_known=["X.Old"])
        for failed, unnamed, want in ((["X.Old", "X.New"], False, "running"), (["X.Old"], True, "running"), (["X.Old"], False, "done")):
            with self.subTest(failed=failed, unnamed=unnamed):
                def verify(*_a):
                    self.c.last_failed, self.c.last_flaky, self.c.last_unnamed = failed, [], unnamed
                    return "failed", "PlayMode: 1 of 3 test(s) failed", "PlayMode 2/3"
                self.c.verify_in_editor = verify
                self.attempt(res, {"Assets/A.cs": f"model {failed} {unnamed}\n"}, StreamLog(self.root / ".git").compile())
                self.assertEqual(self.status("T002")["status"], want)
        self.assertIn("1 failing test(s) already with the owner", self.status("T002")["tests_result"])

    def test_check_names_the_failing_tests_the_owner_has(self):
        self.plan_two()
        self.suites()
        self.commit("suites")
        cs.save_tasks(self.repo, [dict(self.status("T002"), status="running", pre_dirty={}, tests=[])])
        self.c.state.set(suite_known=["CampaignTests.CampaignBootSmokeTests.Old", "CampaignTests.T004_GearPlayTests.T1"])
        self.write("Assets/A.cs", "x\n")
        out = io.StringIO()
        with mock.patch.object(cs, "tests_active", return_value=True), contextlib.redirect_stdout(out), \
                mock.patch.object(cs, "preflight", return_value=(True, "")):
            self.assertEqual(cs.cmd_check(self.repo, argparse.Namespace()), 0)
        self.assertIn("listed for the owner -- not this task's work: CampaignTests.CampaignBootSmokeTests.Old\n", out.getvalue())
        real, err = self.repo.git, io.StringIO()
        with mock.patch.object(self.repo, "git", lambda *a, **k: subprocess.CompletedProcess(a, 128, "", "fatal: bad")
                               if a[0] == "status" else real(*a, **k)), mock.patch.object(cs.time, "sleep"), \
                contextlib.redirect_stderr(err):
            self.assertEqual(cs.cmd_check(self.repo, argparse.Namespace()), cs.EXIT_ERROR)
        self.assertIn("git status failed", err.getvalue())

    # ------------------------------------------------------------------ which tests are a task's own
    def test_a_test_class_is_found_however_it_is_written(self):
        body = "public class T012_A\n{\n    [Test]\n    public void X() { }\n}\n"
        rel, inside = f"{self.EDIT}/T012_A.cs", "namespace N\n{\n" + body + "}\n"
        for label, src, want in (
                ("a comment names a namespace", "// Test T012: namespace Game.Wave\nusing NUnit.Framework;\n" + inside, ["N.T012_A"]),
                ("a comment names a class", "using Game; // class WaveService\n/*\nTests of class Wave { }\n*/\n" + inside, ["N.T012_A"]),
                ("a string holds code", inside.replace("[Test]", "const string S = @\"\nclass Foo { [Test] \"\"\";\n    char c = '{';\n    [Test]"),
                 ["N.T012_A"]),
                ("a helper after the namespace", inside + "internal class FakeClock { }\n", ["N.T012_A"]),
                ("two namespaces", "namespace Game.Fakes\n{\n    public class FakeClock { }\n}\n" + inside, ["N.T012_A"]),
                ("nested namespaces", "namespace M\n{\n" + inside + "}\n", ["M.N.T012_A"]),
                ("a file-scoped namespace", "namespace M.N;\n" + body, ["M.N.T012_A"]),
                ("no namespace", body, ["T012_A"]),
                ("a nested fixture", inside.replace("[Test]", "[Test] public void Y() { }\n    public class Open\n    {\n        [Test] public void Z() { }\n    }\n    [Test]"),
                 ["N.T012_A", "N.T012_A+Open"]),
                ("another attribute first", inside.replace("[Test]", '[Category("x"), Test]'), ["N.T012_A"]),
                ("a qualified attribute", inside.replace("[Test]", "[NUnit.Framework.TestAttribute]"), ["N.T012_A"]),
                ("fixture arguments", inside.replace("public class", "[TestFixture(1)]\npublic sealed partial class"), ["N.T012_A"]),
                ("a constraint", inside.replace("[Test]", "T Make<T, U>() where T : class where U : struct { return null; }\n    [Test]"),
                 ["N.T012_A"])):
            self.write(rel, src)
            with self.subTest(label):
                self.assertEqual(sorted(cs.test_classes(self.repo, "EditMode")), want)
                self.assertEqual(cs.own_tests(self.repo, self.c.cfg, task("T012"), [])["EditMode"], want)
        self.write(f"{self.EDIT}/SaveTestBase.cs", "namespace N\n{\n    public abstract class SaveTestBase<T>\n    {\n        [Test] public void A() { }\n    }\n}\n")
        self.write(rel, "namespace N\n{\n    public class T012_A : SaveTestBase<int>, System.IDisposable { }\n}\n")
        self.assertEqual(list(cs.test_classes(self.repo, "EditMode")), ["N.T012_A"])  # tests inherited from another file
        self.write(rel, inside.replace("public class", "public partial class"))
        self.write(f"{self.EDIT}/T012_B.cs", inside.replace("public class", "public partial class").replace("X()", "Y()"))
        self.assertEqual({n: (c["tests"], len(c["files"])) for n, c in cs.test_classes(self.repo, "EditMode").items()}, {"N.T012_A": (2, 2)})

    def test_a_test_file_that_cannot_be_read_for_sure_runs_its_whole_mode(self):
        self.suites()
        rel, smoke = f"{self.EDIT}/T002_RuleTests.cs", ["CampaignTests.CampaignBootSmokeTests"]
        for src in ("namespace N\n{\n    public class T002_A : ProjectTestBase { }\n}\n",
                    "namespace N\n{\n    [TestFixture(typeof(int))]\n    public class T002_A<T>\n    {\n        [Test] public void X() { }\n    }\n}\n",
                    "namespace N\n{\n    public class T002_A\n    {\n        [ShopTest] public void X() { }\n    }\n}\n",
                    "#if A\nclass T002_A {\n#else\nclass T002_B {\n#endif\n    [Test] public void X() { }\n}\n"):
            self.write(rel, src)
            with self.subTest(src):
                self.assertEqual(cs.own_tests(self.repo, self.c.cfg, task("T002"), []), {"EditMode": None, "PlayMode": smoke})
                self.assertEqual(cs.own_tests(self.repo, self.c.cfg, task("T009"), [])["EditMode"], [])  # not its file
        own = cs.own_tests(self.repo, self.c.cfg, task("T002"), [])
        log = StreamLog(self.root / ".git").compile().run("EditMode", "e1", testNames=["N.T002_A"]).job("e1").run(
            "PlayMode", "p1", testNames=smoke).job("p1", total=1, mode="PlayMode")
        got = cs.suite_evidence(log.save(), own=own)
        self.assertEqual((got["status"], got["gaps"]), ("missing", {"EditMode": None}))
        log.run("EditMode", "e2").job("e2")
        self.assertEqual(cs.suite_evidence(log.save(), own=own)["status"], "ok")
        self.commit("suites")
        cs.save_tasks(self.repo, [dict(task("T002"), status="running", pre_dirty={}, tests=[])])
        self.write(f"{self.EDIT}/T002_MoreTests.cs", "namespace N\n{\n    public class T002_More : ProjectTestBase { }\n}\n")
        out = io.StringIO()
        with mock.patch.object(cs, "tests_active", return_value=True), contextlib.redirect_stdout(out), \
                mock.patch.object(cs, "preflight", return_value=(True, "")):
            cs.cmd_check(self.repo, argparse.Namespace())
        self.assertIn('RUN  unity_testing_run_tests {"mode": "EditMode"}\n', out.getvalue())
        (self.root / f"{self.EDIT}/T002_MoreTests.cs").unlink()
        self.write(rel, "namespace N\n{\n    public class T002_FakeClock : IClock { }\n}\n")
        self.assertEqual(cs.own_tests(self.repo, self.c.cfg, task("T002"), [])["EditMode"], [])  # a helper holds no tests

    def test_a_filter_the_runner_does_not_know_proves_nothing(self):
        names, asked = ["N.A", "N.B"], []
        log = StreamLog(self.root / ".git").compile().run("EditMode", "e1", testNames=names).job("e1", total=1)
        got = cs.suite_evidence(log.save(), False, own={"EditMode": names, "PlayMode": []})
        self.assertEqual((got["status"], got["gaps"]), ("missing", {"EditMode": names}))

        class Fake:
            def call(self, route, body=None, timeout=0):
                if route == "compilation/errors":
                    return {"count": 0}
                if route == "testing/run-tests":
                    asked.append(body.get("testNames"))
                    some = body.get("testNames")
                    red = not some  # the test nobody found by name is red
                    return {"jobId": "j", "status": "failed" if red else "succeeded", "summary": {"total": 1 if some else 9, "failed": int(red)}}
                return {"jobId": "old", "status": "succeeded"} if route == "testing/get-job" else {}
        with mock.patch.object(cs.Bridge, "find", return_value=Fake()), mock.patch.object(cs.time, "sleep"):
            self.assertEqual(self.c.verify_in_editor({"EditMode": names})[0], "failed")
            self.assertEqual(asked, [names, None, None])
            self.assertEqual(self.c.verify_in_editor({"EditMode": names[:1]})[0], "ok")

    def test_a_suite_that_blocks_the_editor_for_long_is_waited_for(self):
        now = [0.0]

        class Fake:
            polls, gone = 0, False

            def call(self, route, body=None, timeout=0):
                if route == "compilation/errors":
                    return {"count": 0}
                if route == "testing/run-tests":
                    self.polls = 0
                    raise OSError("timed out")
                if route != "testing/get-job":
                    return {}
                self.polls += 1
                if self.polls == 1:
                    return {"jobId": "old", "status": "succeeded"}
                if self.gone:
                    now[0] += 60
                    raise cs.urllib.error.URLError(ConnectionRefusedError(61, "refused"))
                if self.polls < 40:  # 38 minutes without an answer
                    now[0] += 60
                    raise OSError("timed out")
                return {"jobId": "new", "status": "succeeded", "mode": "EditMode", "summary": {"total": 5000, "passed": 5000}}
        fake = Fake()
        with mock.patch.object(cs.Bridge, "find", return_value=fake), mock.patch.object(cs.time, "sleep"), \
                mock.patch.object(cs.time, "monotonic", lambda: now[0]), mock.patch.object(self.c, "ram_guard"):
            # one poll before the run, so the suite's own polls start at 2
            self.assertEqual(self.c.verify_in_editor({"EditMode": None})[:1], ("ok",))
            fake.gone, now[0] = True, 0.0
            self.assertEqual(self.c.verify_in_editor({"EditMode": None})[0], "unavailable")
            self.assertLess(now[0], 1300)  # an Editor that is gone is not waited for that long

    def test_the_newest_run_of_a_class_speaks_for_it(self):
        own = {"EditMode": ["CampaignTests.T002_R"], "PlayMode": []}
        red = lambda x: x.run("EditMode", "w").job("w", "failed", total=900, failed=1, failures=["T001_P.T0"])
        mine = lambda x: x.run("EditMode", "e", testNames=own["EditMode"]).job("e", total=2)
        log = lambda: StreamLog(self.root / ".git").edit().compile()
        got = cs.suite_evidence(mine(red(log())).save(), False, own=own)
        self.assertEqual((got["status"], got["full"], got["summary"]), ("ok", False, "EditMode 2/2 (own)"))
        self.assertEqual(cs.suite_evidence(red(mine(log())).save(), False, own=own)["status"], "failed")

    def test_a_data_edit_between_two_runs_ends_the_flaky_rule(self):
        cls, one = "CampaignTests.T002_R", "CampaignTests.T002_R.A"
        own = {"EditMode": [cls], "PlayMode": []}
        for touch in (None, lambda x: x.edit("Assets/Data/waves.csv"), lambda x: x.shell("sed -i '' s/1/2/ Assets/Data/waves.csv")):
            log = StreamLog(self.root / ".git").edit().compile().run("EditMode", "a", testNames=[cls]).job(
                "a", "failed", total=2, failed=1, failures=["T002_R.A"])
            if touch:
                touch(log)
            got = cs.suite_evidence(log.run("EditMode", "b", testNames=[one]).job("b", total=1).save(), False, own=own)
            with self.subTest(touched=bool(touch)):
                self.assertEqual((got["status"], got["gaps"]), ("missing", {"EditMode": [cls]}) if touch else ("ok", {}))

    def test_a_baseline_claim_about_a_test_nobody_knows_runs_everything(self):
        self.suites()
        t = task("T002")
        for claim in ("baseline: `Game.Tests.SaveMigration.OldSave` fails since T001 changed the save",
                      "baseline: SaveMigrationTests and T001_PriceTests fail"):
            self.assertIsNone(self.c.baseline_need(t, [], claim), claim)
        self.assertIsNotNone(self.c.baseline_need(t, [], "baseline: Assets/_Project/Tests/EditMode/T001_PriceTests.cs, T1 fails"))

    # ------------------------------------------------------------------ the whole suite and its regression tasks
    def test_a_regression_task_requires_what_failed_wherever_it_lives(self):
        self.suites()
        red = ["Game.Tests.SaveTests.Old", "CampaignTests.T001_PriceTests.T1"]
        t = cs.regression_task(self.repo, [task("T004")], None, "failed", "red", red, "abc", 3, dict.fromkeys(red, "EditMode"))
        self.assertEqual(t["must_run"], {"EditMode": ["CampaignTests.T001_PriceTests", "Game.Tests.SaveTests.Old"]})
        own = cs.own_tests(self.repo, self.c.cfg, t, [])
        self.assertEqual((own["EditMode"], own["PlayMode"]), (t["must_run"]["EditMode"], ["CampaignTests.CampaignBootSmokeTests"]))
        everything = dict.fromkeys(cs.TEST_MODES)
        self.assertEqual(cs.regression_task(self.repo, [], None, "failed", "red", red, None, 3)["must_run"], everything)
        many = [f"Game.Tests.S{n}.Old" for n in range(70)]
        self.assertEqual(cs.regression_task(self.repo, [], None, "failed", "red", many, None, 3, dict.fromkeys(many, "PlayMode"))["must_run"],
                         {"PlayMode": None})
        self.commit("suites")
        cs.save_tasks(self.repo, [])
        self.c.state.set(since_full=2)
        self.suite_says("errors", [], "CS0103")
        self.c.regress([], None)
        t = cs.load_tasks(self.repo)[0]
        self.assertEqual((t["must_run"], cs.own_tests(self.repo, self.c.cfg, t, [])), (everything, everything))
        self.assertIn("no whole suite was green yet", t["goal"])

    def test_a_regression_task_that_fails_is_not_healed(self):
        """Each one costs its two attempts, not six and hours of waiting; the next whole suite judges again."""
        self.plan_two()
        self.suites()
        self.commit("suites")
        self.c.cfg["execute"]["maxAttempts"] = 1
        cs.save_tasks(self.repo, [dict(task("T001"), status="done"), dict(task("T002"), regression=True, status="pending", must_run={})])
        self.c.state.set(parks_in_a_row=2, since_full=1)
        self.attempt({"status": "blocked", "reason": "cannot be fixed"}, {"Assets/A.cs": "try\n"})
        t = self.status("T002")
        self.assertEqual((t["status"], self.c.state.get("parks_in_a_row"), self.c.state.get("since_full")), (cs.SUPERSEDED, 2, 1))
        self.assertEqual((self.git("show", f"{t['parked_ref']}:Assets/A.cs"), (self.root / "Assets/A.cs").read_text()[:4]), ("try", "one\n"))
        self.assertFalse(self.c.heal_stuck("x"))

    def test_the_boot_smoke_is_never_listed_as_known(self):
        self.suites()
        self.commit("suites")
        cs.save_tasks(self.repo, [])
        boot = "CampaignTests.CampaignBootSmokeTests.Boot"
        got = [self.red(boot)[0] for _ in range(4)]
        self.assertEqual((got, self.c.state.get("suite_known")), ([None] * 3 + [cs.EXIT_STUCK], []))
        self.assertIn("the boot smoke is still red", self.c.state.get("stuck_reason"))
        self.assertIsNone(self.red(boot)[0])  # started again by hand: new tries

    def test_a_test_that_only_passes_alone_reaches_the_owner_once(self):
        cs.save_tasks(self.repo, [])
        self.ledger(R1={"status": "verified"})
        shared = "CampaignTests.T001_PriceTests.K"

        def run(*_a):
            self.c.last_failed, self.c.last_flaky = [], [shared]
            return "ok", "", "EditMode 9/9"
        rows = lambda: [f["text"] for f in cs.L.open_followups(cs.load_ledger(self.repo))]
        for n in range(1, 6):
            self.c.verify_in_editor = run
            self.c.state.set(since_full=2)
            self.c.regress([], None)
            self.assertEqual(len(rows()), int(n >= 3), n)
        self.assertIn(f"{shared} fails in the whole suite and passes alone, 3 suites in a row", rows()[0])
        self.suite_says("ok")
        self.c.state.set(since_full=2)
        self.c.regress([], None)
        self.assertEqual(self.c.state.get("suite_flaky"), {})

    def test_a_crash_while_a_test_is_listed_lists_it_again(self):
        self.suites()
        self.commit("suites")
        cs.save_tasks(self.repo, [])
        self.ledger(R1={"status": "verified"})
        x = "CampaignTests.T001_PriceTests.T1"
        for _ in range(3):
            self.red(x)
        with mock.patch.object(cs, "save_ledger", side_effect=OSError("disk full")), self.assertRaises(OSError):
            self.red(x)
        self.assertEqual(self.c.state.get("suite_known"), [])
        self.red(x)
        self.assertEqual((self.c.state.get("suite_known"), len(cs.L.open_followups(cs.load_ledger(self.repo)))), ([x], 1))

    def test_a_change_outside_assets_waits_for_the_whole_suite_too(self):
        res = self.plan_two()
        self.suites()
        self.commit("suites")
        res["requirements"][self.TAG]["evidence"] = "Packages/com.x/R.cs:1"
        self.c.state.set(since_full=4)
        self.attempt(res, {"Packages/com.x/R.cs": "x\n"})
        self.assertEqual((self.status("T002")["status"], self.c.state.get("since_full")), ("done", 5))

    def test_a_start_with_only_the_whole_suite_left_is_no_done(self):
        self.write("Packages/manifest.json", '{"dependencies": {"com.unity.test-framework": "1.4.5"}}')
        self.commit("tests on")
        led = self.ledger(R1={"status": "verified"})
        led["final_clean"] = cs.ledger_signature(led)
        cs.save_ledger(self.repo, led)
        cs.save_tasks(self.repo, [dict(task("T001"), status="done")])
        cs.save_plan(self.repo, {"rounds": 1, "sections": [], "notes": []})
        for due, want in ((0, 0), (3, 1)):
            started, out = [], io.StringIO()
            self.c.state.set(since_full=due)
            with mock.patch.object(cs, "config_or_exit", return_value=(self.c.cfg, None)), \
                    mock.patch.object(cs, "doctor_checks", return_value=[]), \
                    mock.patch.object(cs, "refresh_ledger", return_value=(led, [], [], [])), \
                    mock.patch.object(cs, "launch_detached", side_effect=lambda r: started.append(1) or (0, "x")), \
                    mock.patch.object(cs.time, "monotonic", side_effect=iter(range(0, 10 ** 6, 100))), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                cs.cmd_start(self.repo, argparse.Namespace(force=False, relaunch=False))
            self.assertEqual(len(started), want, out.getvalue())

    # ------------------------------------------------------------------ the dev works in the same checkout
    def blocked(self, during, before=None, **cfg):
        """A baseline claim of a task that changed A.cs and added New.cs; `during` runs while the controller tests."""
        self.plan_two()
        if before:
            before()
        self.c.cfg["heal"]["verify"] = True
        self.c.cfg["execute"].update(cfg)
        self.waits = []
        self.c.sleep = lambda s, *a: self.waits.append(s) or True

        def verify(*_a):
            during()
            return "ok", "", "3/3"
        self.c.verify_in_editor = verify
        self.attempt({"status": "blocked", "reason": "baseline: T001 fails"}, {"Assets/A.cs": "task\n", "Assets/New.cs": "new\n"})
        return self.status("T002")

    def test_what_the_dev_writes_during_a_baseline_check_stays(self):
        t = self.blocked(lambda: self.write("Assets/A.cs", "an hour of the dev's work\n"))
        self.assertEqual((self.root / "Assets/A.cs").read_text(), "an hour of the dev's work\n")
        self.assertEqual((self.root / "Assets/New.cs").read_text(), "new\n")
        self.assertIn("Not back in the tree after that check: Assets/A.cs", t["last_error"])
        self.assertEqual(cs.task_scope(self.repo, t["pre_dirty"])["paths"], ["Assets/New.cs"])  # theirs from now on
        self.assertIn(f"git show {t['port_sha'][:12]}:<path>", "\n".join(cs.heal_lines(t)))
        self.assertEqual(self.git("show", f"{t['port_sha']}:Assets/A.cs"), "task")

    def test_a_file_both_had_changed_never_left_the_tree(self):
        self.write("Assets/B.cs", "dev\n")
        self.plan_two()
        self.write("Assets/B.cs", "dev again\n")
        t = dict(self.status("T002"), status="running", pre_dirty=cs.dirty_snapshot(self.repo))
        self.write("Assets/B.cs", "dev again\ntask\n")
        self.write("Assets/A.cs", "task\n")
        self.c.verify_in_editor = lambda *_a: ("ok", "", "")
        self.assertEqual(self.c.baseline_check([t], t, ["Assets/A.cs", "Assets/B.cs"])[1], [])
        self.assertEqual((self.root / "Assets/B.cs").read_text(), "dev again\ntask\n")

    def merge(self):
        subprocess.run(["git", "merge", "-q", "up"], cwd=self.root, capture_output=True)
        self.write("Assets/B.cs", "resolved\n")
        self.git("add", "Assets/B.cs")

    def team(self):
        self.git("branch", "-M", "main")
        self.git("checkout", "-q", "-b", "up")
        self.write("Assets/B.cs", "theirs\n")
        self.write("Assets/Team.cs", "team\n")
        self.commit("team")
        self.git("checkout", "-q", "main")
        self.write("Assets/B.cs", "ours\n")
        self.commit("ours")

    def test_a_merge_opened_during_a_baseline_check_is_left_alone(self):
        t = self.blocked(self.merge, self.team, maxAttempts=1)
        self.assertTrue((self.root / ".git/MERGE_HEAD").exists())
        self.assertEqual((self.git("status", "--porcelain").split("\n"), len(self.waits)), (["M  Assets/B.cs", "A  Assets/Team.cs"], cs.COMMIT_ENV_TRIES))
        self.assertEqual((t["status"], bool(t.get("aside"))), ("running", True))
        self.assertIn("MERGE_HEAD", self.c.state.get("stuck_reason"))
        self.git("commit", "-qm", "merged by the dev")
        self.assertEqual(self.git("show", "HEAD:Assets/Team.cs"), "team")
        seen = []
        self.c.verify_in_editor = lambda *_a: ("ok", "", "")
        self.attempt({"status": "blocked", "reason": "x"}, during=lambda: seen.append((self.root / "Assets/New.cs").read_text()))
        self.assertEqual(seen, ["new\n"])

    def test_the_work_comes_back_once_the_merge_is_done(self):
        def sleep(s, *_a):
            self.git("commit", "-qm", "merged by the dev")
            return True
        real = self.merge
        self.merge = lambda: (real(), setattr(self.c, "sleep", sleep))
        t = self.blocked(self.merge, self.team)
        self.assertEqual((self.git("log", "-1", "--format=%s"), t.get("aside")), ("merged by the dev", None))
        self.assertEqual(cs.task_scope(self.repo, t["pre_dirty"])["paths"], ["Assets/A.cs", "Assets/New.cs"])

    def test_a_locked_index_delays_the_work_that_comes_back(self):
        lock, real, left = self.root / ".git/index.lock", cs.restore_parked, [2]

        def locked(*a):
            if left[0] > 0:
                left[0] -= 1
                lock.write_text("")
            try:
                return real(*a)
            finally:
                if lock.exists():
                    lock.unlink()
        with mock.patch.object(cs, "restore_parked", locked):
            t = self.blocked(lambda: None)
        self.assertEqual((len(self.waits), t.get("aside"), t.get("port")), (2, None, None))
        self.assertEqual([(self.root / f"Assets/{x}.cs").read_text() for x in ("A", "New")], ["task\n", "new\n"])
        # it stays locked: the save is known to the task, and so to its next session
        left[0] = 99
        with mock.patch.object(cs, "restore_parked", locked):
            self.attempt({"status": "blocked", "reason": "baseline: T001 fails"})
        t = self.status("T002")
        self.assertEqual((t["status"], t["port"]), ("parked", ["Assets/A.cs", "Assets/New.cs"]))
        self.c.unpark("T002")
        self.assertEqual((self.root / "Assets/New.cs").read_text(), "new\n")

    def test_a_park_never_writes_over_what_changed_after_the_save(self):
        t = dict(task("T001"), status="running", pre_dirty={})
        cs.save_tasks(self.repo, [t])
        self.write("Assets/A.cs", "task\n")
        real, tries = cs.revert_paths, []

        def revert(repo, paths):
            paths = list(paths)
            tries.append(paths)
            return paths if len(tries) == 1 else real(repo, paths)
        self.c.sleep = lambda *_a: self.write("Assets/A.cs", "task\ndev\n") or True
        with mock.patch.object(cs, "revert_paths", revert):
            ref = self.c.park("T001", "why", {}, t)
        self.assertEqual((tries, (self.root / "Assets/A.cs").read_text()), ([["Assets/A.cs"], []], "task\ndev\n"))
        self.assertEqual((self.git("show", f"{ref}:Assets/A.cs"), t.get("parked_left")), ("task", None))

    def test_a_heal_killed_in_the_middle_goes_on_at_the_next_start(self):
        self.plan_two()
        paths = ["Assets/A.cs", "Assets/N1.cs", "Assets/N2.cs"]
        for p in paths:
            self.write(p, "work\n")
        t = dict(self.status("T002"), status="parked", last_error="gate")
        t["parked_ref"] = self.c.park("T002", "why", {}, t)
        cs.save_tasks(self.repo, [t])
        real, before, killed = self.repo.git, [t], 0
        for k in range(1, 40):
            for p in paths:
                self.git("checkout", "-q", "HEAD", "--", ".")
                (self.root / p).unlink() if p != "Assets/A.cs" and (self.root / p).exists() else None
            cs.save_tasks(self.repo, before)
            calls = [0]

            def git(*a, **kw):
                calls[0] += 1
                if calls[0] == k:
                    raise SystemExit("power cut")
                return real(*a, **kw)
            self.repo.git = git
            try:
                self.c.unpark("T002")
                done = True
            except SystemExit:
                done = False
            self.repo.git = real
            if done:
                break
            if self.status("T002")["status"] == "running":
                killed += 1
                seen = []
                self.attempt({"status": "blocked", "reason": "x"}, during=lambda: seen.append(
                    cs.task_scope(self.repo, self.status("T002")["pre_dirty"])["paths"]))
                self.assertEqual((seen, self.status("T002").get("aside")), ([paths], None), k)
        self.assertGreater(killed, 3)

    def test_a_return_killed_in_the_middle_keeps_what_the_task_deleted(self):
        self.plan_two()
        self.write("Assets/A.cs", "work\n")
        (self.root / "Assets/B.cs").unlink()
        t = dict(self.status("T002"), status="running", pre_dirty={})
        ref = self.c.park("T002", "baseline", {}, dict(t), record=False)
        t["aside"] = {"ref": ref, "was": ""}
        (self.root / "Assets/B.cs").unlink()  # this much was back when the power went
        self.assertEqual(self.c.bring_back([t], t), [])
        self.assertEqual(cs.task_scope(self.repo, t["pre_dirty"])["paths"], ["Assets/A.cs", "Assets/B.cs"])

    @unittest.skipIf(cs.IS_WINDOWS, "a POSIX process group")
    def test_a_hung_git_takes_its_hooks_and_its_lock_with_it(self):
        hooks, mark = self.root / ".git/hk", self.root / ".git/finished"
        hooks.mkdir()
        (hooks / "pre-commit").write_text(f"#!/bin/sh\nsleep 4\ntouch '{mark}'\n")
        (hooks / "pre-commit").chmod(0o755)
        self.git("config", "core.hooksPath", str(hooks))
        self.write("Assets/A.cs", "x\n")
        self.git("add", "-A")
        self.assertEqual(self.repo.git("commit", "-m", "m", timeout=1).returncode, 124)
        cs.time.sleep(4)
        self.assertFalse(mark.exists())
        lock, sleep = self.root / ".git/index.lock", mock.patch.object(cs.time, "sleep")
        with sleep:
            for age, gone in ((0, True), (-100, False)):  # an older one is somebody else's
                lock.write_text("")
                at = cs.time.time() + age
                os.utime(lock, (at, at))
                self.repo.drop_lock(cs.time.time() - 1)
                self.assertEqual(lock.exists(), not gone)

    def test_a_git_that_always_hangs_is_tried_three_times(self):
        self.c.sleep = lambda *_a: True
        self.c.commit_task = lambda *_a: calls.append(1) or ("", "", "git commit timed out after 1800s")
        calls = []
        self.assertIn("timed out", self.c.commit_when_git_can(task("T001"), [])[2])
        self.assertEqual(len(calls), 3)

    def test_no_commit_on_a_detached_head(self):
        res = self.plan_two()
        self.git("branch", "-M", "main")
        self.repo.home_branch, waits = "main", []

        def sleep(*_a):
            waits.append(1)
            self.git("checkout", "-q", "main")
            return True
        self.c.sleep = sleep
        self.attempt(res, {"Assets/A.cs": "model\n"}, during=lambda: self.git("checkout", "-q", "--detach"))
        self.assertEqual((self.status("T002")["status"], waits, self.git("symbolic-ref", "--short", "HEAD")), ("done", [], "main"))
        cs.save_tasks(self.repo, [dict(x, status="pending" if x["id"] == "T002" else x["status"]) for x in cs.load_tasks(self.repo)])
        self.attempt(res, {"Assets/New.cs": "model 2\n"}, during=lambda: self.git("checkout", "-q", "--detach", "HEAD~1"))
        self.assertEqual((len(waits), self.git("symbolic-ref", "--short", "HEAD")), (1, "main"))

    def test_conflicts_of_a_stash_pop_are_no_work_of_the_task(self):
        res = self.plan_two()
        self.write("Assets/Shop.prefab", "a: dev\n")
        self.git("add", "-A")
        self.git("stash", "-q")
        self.write("Assets/Shop.prefab", "a: team\n")
        self.commit("team")
        self.c.sleep = lambda *_a: True
        pop = lambda: subprocess.run(["git", "stash", "pop"], cwd=self.root, capture_output=True)
        self.attempt(res, {"Assets/A.cs": "model\n"}, during=pop)
        self.assertEqual((self.git("log", "-1", "--format=%s"), self.git("show", "HEAD:Assets/Shop.prefab")), ("team", "a: team"))
        self.assertIn("conflicts nobody resolved", self.c.state.get("stuck_reason"))
        self.git("reset", "-q")  # the marks alone are enough
        self.attempt(res, {"Assets/A.cs": "model\n"})
        self.assertIn("Assets/Shop.prefab: unresolved conflict marks", self.status("T002")["last_error"])

    def test_a_commit_a_killed_controller_left_is_taken_back(self):
        res, before = self.plan_two(), self.repo.head()

        def dies():
            self.git("add", "Assets/A.cs")
            self.by_session("commit", "-qm", "wip")
            raise SystemExit("power cut")
        with mock.patch.object(self.c, "take_back_commits"), self.assertRaises(SystemExit):  # a power cut runs no `finally`
            self.attempt(res, {"Assets/A.cs": "never compiled\n"}, during=dies)
        self.assertNotEqual(self.repo.head(), before)
        self.attempt(dict(res, nochange=True), log=StreamLog(self.root / ".git"))
        t = self.status("T002")
        self.assertEqual((self.repo.head(), t["status"], t.get("session_from")), (before, "running", None))
        self.assertIn("compile gate", t["last_error"])

    def test_a_branch_the_dev_switched_to_is_not_moved(self):
        res = self.plan_two()
        self.git("branch", "-M", "main")
        self.git("branch", "release")
        self.write("Assets/Later.cs", "later\n")
        self.commit("later work")
        old = self.git("rev-parse", "release")
        log = StreamLog(self.root / ".git").shell("git reset -q -- Assets/A.cs").compile().green()
        self.attempt(res, {"Assets/A.cs": "model\n"}, log, during=lambda: self.git("checkout", "-q", "release"))
        self.assertEqual(self.git("rev-parse", "release~1"), old)
        self.git("checkout", "-q", "main")
        self.assertTrue((self.root / "Assets/Later.cs").exists())
        start = self.c.head_now()
        self.git("checkout", "-q", "release")
        tip = self.repo.head()
        self.write("Assets/A.cs", "own\n")
        self.git("add", "-A")
        self.by_session("commit", "-qm", "on the other branch")
        self.c.take_back_commits(None, start)
        self.assertEqual((self.repo.head(), self.git("status", "--porcelain")), (tip, "M  Assets/A.cs"))

    def test_plan_and_mockup_sessions_commit_nothing_either(self):
        self.ledger(R1={"status": "pending"})
        cs.save_tasks(self.repo, [])
        head = self.repo.head()

        def session(*_a, **_k):
            self.write("Assets/A.cs", "x\n")
            self.git("add", "-A")
            self.by_session("commit", "-qm", "mine")
            return mock.Mock(stopped=True, log=None)
        self.c.claude = session
        with mock.patch.object(cs, "build_plan_prompt_ledger", return_value=""):
            self.c.plan(None, [], cs.load_ledger(self.repo))
        self.assertEqual(self.repo.head(), head)

    def test_an_old_port_names_the_save_that_holds_the_file(self):
        """A baseline check of <= 1.4.0 made a save of its own between the one with the file and the newest."""
        t = dict(task("T001"), status="running", pre_dirty={}, port=["Assets/B.cs"])
        cs.save_tasks(self.repo, [t])
        shas = []
        for rel in ("Assets/B.cs", "Assets/A.cs", "Assets/New.cs"):
            self.write(rel, "part\n")
            shas.append(self.repo.git_out("rev-parse", self.c.park("T001", rel, {}, {})))
        self.assertEqual(self.c.save_of("refs/campaign-simple/parked/T001", "Assets/B.cs"), shas[0])
        cs.save_tasks(self.repo, [dict(t, status="parked", parked_ref="refs/campaign-simple/parked/T001")])
        self.c.unpark("T001")
        self.assertEqual(self.status("T001")["port_old"], {"Assets/B.cs": shas[0]})
        self.assertEqual(self.c.save_of("refs/campaign-simple/parked/T001", "Assets/None.cs"), "")

    def test_a_folder_leaves_with_its_last_file_and_returns_with_its_own_meta(self):
        """An empty folder that stays gets a new .meta from Unity's next refresh: another GUID than the task's."""
        res = self.plan_two()
        self.c.cfg["heal"]["verify"], self.c.cfg["execute"]["maxAttempts"] = True, 5
        shop, seen = "Assets/_Project/Features/Shop", []

        def unity(*_a):
            seen.append((self.root / shop).is_dir())
            for d in [p for p in (self.root / "Assets").rglob("*") if p.is_dir()]:
                meta = d.with_name(d.name + ".meta")
                if not meta.exists():
                    meta.write_text("guid: UNITY\n", encoding="utf-8")
            return "ok", "", "3/3"
        self.write("Assets/_Project/Features/Keep.cs", "k\n")
        unity()
        self.commit("metas")
        self.c.verify_in_editor = unity
        work = {f"{shop}.meta": "guid: TASK\n", f"{shop}/Shop.cs": "class Shop {}\n", f"{shop}/.DS_Store": "x"}
        self.write(".gitignore", ".DS_Store\n")
        self.commit("ignore")
        self.attempt({"status": "blocked", "reason": "baseline: T001 fails"}, work)
        self.assertFalse(seen[-1])
        self.assertEqual((self.root / f"{shop}.meta").read_text(), "guid: TASK\n")
        self.assertEqual(self.status("T002")["pre_dirty"], {})
        # a folder another program keeps open gets Unity's .meta all the same: the task's own one wins
        with mock.patch.object(cs, "drop_empty_dirs"):
            self.attempt({"status": "blocked", "reason": "baseline: T001 fails"})
            self.assertTrue(seen[-1])
            self.assertEqual((self.root / f"{shop}.meta").read_text(), "guid: TASK\n")
            t = self.status("T002")
            t.update(status="parked", parked_ref=self.c.park("T002", "why", {}, t))
            cs.save_tasks(self.repo, [t])
            unity()
        self.c.unpark("T002")
        self.assertEqual((self.status("T002")["pre_dirty"], self.status("T002")["port"]), ({}, []))
        self.assertEqual((self.root / f"{shop}.meta").read_text(), "guid: TASK\n")
        res["requirements"][self.TAG]["evidence"] = f"{shop}/Shop.cs:1"
        self.attempt(res, {f"{shop}/Shop.cs": "class Shop { }\n"})
        self.assertEqual(self.status("T002")["status"], "done", self.status("T002").get("last_error"))
        self.assertIn(f"{shop}.meta", self.git("show", "--name-only", "--format=").split())
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_an_empty_folder_of_the_project_stays(self):
        self.write("Assets/Art/Icons.meta", "guid: x\n")
        self.commit("an empty folder with its .meta")
        self.write("Assets/Art/Icons/New.png", "x\n")
        self.assertEqual(cs.revert_paths(self.repo, ["Assets/Art/Icons/New.png"]), [])
        self.assertTrue((self.root / "Assets/Art/Icons").is_dir())

    def test_a_run_holds_every_test_its_classes_have(self):
        """The class the runner does not know hides behind the other one's tests when only the names are counted."""
        res = self.plan_two()
        self.suites()
        self.commit("suites")
        more = "namespace CampaignTests\n{\n    public class T002_MoreTests\n    {\n        [Test] public void Red() { }\n    }\n}\n"
        shop, own = "Assets/_Project/Features/Shop/ShopController.cs", ["CampaignTests.T002_MoreTests", "CampaignTests.T002_RuleTests"]
        smoke = ["CampaignTests.CampaignBootSmokeTests"]
        res["requirements"][self.TAG]["evidence"] = shop + ":1"

        def log(total):
            return StreamLog(self.root / ".git").compile().run("EditMode", "e1", testNames=own).job("e1", total=total).run(
                "PlayMode", "p1", testNames=smoke).job("p1", total=1, mode="PlayMode")
        self.attempt(res, {shop: "public class ShopController { int a; }\n", f"{self.EDIT}/T002_MoreTests.cs": more}, log(2))
        self.assertEqual(self.status("T002")["status"], "running")
        self.assertIn("no finished run of CampaignTests.T002_MoreTests", self.status("T002")["last_error"])
        self.attempt(res, log=log(3))
        self.assertEqual(self.status("T002")["status"], "done", self.status("T002").get("last_error"))

    def test_the_least_number_of_tests_of_a_class(self):
        self.write(f"{self.EDIT}/T009_Tests.cs", "namespace N {\n"
                   "public class T009_Base { [Test] public virtual void A() { } [Test] public void B() { } }\n"
                   "public class T009_Down : T009_Base { [Test] public override void A() { } }\n"
                   "public class T009_Cases { [Test, TestCase(1)] [TestCase(2)] public void P(int x) { } [Test, Explicit] public void Slow() { }\n"
                   "  [Test]\n  [Category(\"x\")]\n  public void Q() { } }\n}\n")
        self.assertEqual(cs.least_tests(self.repo)["EditMode"], {"N.T009_Base": 2, "N.T009_Down": 2, "N.T009_Cases": 2})

    def test_the_run_remembers_its_branch(self):
        res = self.plan_two()
        self.git("branch", "-M", "main")
        self.assertEqual(cs.home_branch(self.repo, self.c.state), "main")
        self.c.state.set(home_branch="main")
        self.write("Assets/Later.cs", "later\n")
        self.commit("later work")
        self.git("checkout", "-q", "HEAD~1")
        self.repo.home_branch = cs.home_branch(self.repo, self.c.state)  # what the next start reads
        self.assertEqual(self.repo.home_branch, "main")
        self.c.sleep = lambda *_a: True
        self.attempt(res, {"Assets/A.cs": "model\n"})
        self.assertIn("`git switch main`", self.c.state.get("stuck_reason"))
        err = io.StringIO()
        with contextlib.redirect_stderr(err), mock.patch.object(cs, "doctor_checks", return_value=[]), \
                mock.patch.object(cs, "launch_detached", side_effect=AssertionError("started")):
            self.assertEqual(cs.cmd_start(self.repo, argparse.Namespace(force=False, relaunch=False)), cs.EXIT_CONFIG)
        self.assertIn("git switch main", err.getvalue())
        self.git("checkout", "-q", "-b", "other")  # another branch: the run goes on there
        self.assertEqual(self.c.git_free(self.status("T002")), "")
        self.assertEqual((self.repo.home_branch, self.c.state.get("home_branch")), ("other", "other"))
        self.git("checkout", "-q", "HEAD~0")
        self.git("branch", "-D", "other")
        self.assertIsNone(cs.home_branch(self.repo, self.c.state))

    def test_whose_conflict_it_is(self):
        """A file the session puts back is no merge of its own; its patch or stash with conflicts is."""
        res = self.plan_two()
        self.c.sleep = lambda *_a: True
        self.write("Assets/B.cs", "patched\n")
        patch = self.git("diff") + "\n"
        self.write("Assets/B.cs", "newer\n")
        self.commit("newer")

        def conflict():
            subprocess.run(["git", "apply", "--3way"], cwd=self.root, input=patch, text=True, capture_output=True)
        say = "Applied patch to 'Assets/B.cs' with conflicts."
        log = StreamLog(self.root / ".git").call("Bash", {"command": "git show abc | git apply --3way"}, say).compile().green()
        self.attempt(res, {"Assets/A.cs": "model\n"}, log, during=conflict)
        self.assertIsNone(self.c.state.get("stuck_reason"))
        self.assertIn("Assets/B.cs", self.status("T002")["last_error"])  # the marks, for the next attempt
        self.git("reset", "-q")
        self.git("checkout", "-q", "HEAD", "--", "Assets/B.cs")
        head = self.repo.head()
        self.git("checkout", "-q", "-b", "side", "HEAD~1")
        self.write("Assets/C.cs", "side\n")
        self.git("add", "Assets/C.cs")
        self.git("commit", "-qm", "side", "--", "Assets/C.cs")
        self.git("checkout", "-q", "-")
        self.assertEqual(self.repo.head(), head)
        log = StreamLog(self.root / ".git").call("Bash", {"command": "git checkout -- Assets/C.cs; grep -rn apply Docs"},
                                                 "Docs/a.md: a patch we could not apply").compile().green()
        self.attempt(res, {"Assets/A.cs": "model 2\n"}, log,
                     during=lambda: self.git("merge", "-q", "--no-ff", "--no-commit", "side"))
        self.assertTrue((self.root / ".git/MERGE_HEAD").exists())
        self.assertEqual(self.repo.head(), head)

    def test_a_prefab_edited_in_unity_ends_the_flaky_rule(self):
        cls = "CampaignTests.T002_R"
        for tool, args, want in ((None, None, "ok"), ("unity_component_set_property", {"path": "Shop"}, "missing"),
                                 ("unity_execute_code", {"code": "PrefabUtility.SaveAsPrefabAsset(go, p);"}, "missing"),
                                 ("unity_component_get_properties", {"path": "Shop"}, "ok"), ("unity_editor_state", {}, "ok"),
                                 ("unity_testing_get_job", {"jobId": "a"}, "ok")):
            log = StreamLog(self.root / ".git").edit().compile().run("EditMode", "a", testNames=[cls]).job(
                "a", "failed", total=9, failed=1, failures=["T002_R.A"])
            if tool:
                log.call(f"mcp__unity__{tool}", args, "ok")
            log.run("EditMode", "b", testNames=[cls + ".A"]).job("b", total=1)
            got = cs.suite_evidence(log.save(), False, own={"EditMode": [cls], "PlayMode": []})
            self.assertEqual((tool, got["status"]), (tool, want))

    def test_a_file_git_or_the_system_refuses_once_comes_back_as_the_task_left_it(self):
        self.write("Assets/Old/B.cs", "b\n")
        self.write("Assets/Old/C.cs", "c\n")
        self.write("Assets/Hero.psd", "base\n")
        self.commit("old")
        self.plan_two()
        self.c.cfg["heal"]["verify"], waits = True, []
        real, unlink, broken = self.repo.git, Path.unlink, []

        def git(*a, **k):
            if broken and "checkout" in a and a[-1] == "Assets/Hero.psd":  # a filter that fails has deleted the file by then
                unlink(self.root / a[-1])
                return subprocess.CompletedProcess(a, 128, "", "external filter failed")
            return real(*a, **k)

        def held(path, *a, **k):
            if broken and path.name == "B.cs":
                raise PermissionError("in use")
            return unlink(path, *a, **k)
        self.repo.git = git
        self.c.verify_in_editor = lambda *_a: broken.append(1) or ("ok", "", "3/3")
        self.c.sleep = lambda s, *_a: (waits.append(s), broken.clear(), True)[-1]
        with mock.patch.object(Path, "unlink", held):
            self.attempt({"status": "blocked", "reason": "baseline: T001 fails"}, {"Assets/Hero.psd": "task\n"},
                         during=lambda: unlink(self.root / "Assets/Old/B.cs"))
        t = self.status("T002")
        self.assertEqual((waits, t["pre_dirty"], t.get("port")), ([30], {}, None))
        self.assertEqual(self.git("status", "--porcelain").split("\n"), ["M Assets/Hero.psd", " D Assets/Old/B.cs"])

    def test_a_port_note_outlives_a_park_that_could_not_save(self):
        t = dict(task("T001"), status="running", pre_dirty={})
        cs.save_tasks(self.repo, [t])
        self.write("Assets/B.cs", "part\n")
        sha = self.repo.git_out("rev-parse", self.c.park("T001", "why", {}, {}))
        cs.save_tasks(self.repo, [dict(t, status="parked", parked_ref="", heals=1, port=["Assets/B.cs"], port_sha=sha)])
        self.c.unpark("T001")
        self.assertEqual(self.status("T001")["port_old"], {"Assets/B.cs": sha})
        self.assertIn("Assets/B.cs", "\n".join(cs.heal_lines(self.status("T001"))))

    def test_a_merged_file_stays_the_tasks_when_the_return_is_killed(self):
        self.write("Assets/A.cs", "one\ntwo\nthree\nfour\nfive\nsix\n")
        self.plan_two()  # commits it
        t = dict(self.status("T002"), status="running", pre_dirty={})
        self.write("Assets/A.cs", "one task\ntwo\nthree\nfour\nfive\nsix\n")
        t["aside"] = {"ref": self.c.park("T002", "baseline", {}, dict(t), record=False), "was": ""}
        self.write("Assets/A.cs", "one\ntwo\nthree\nfour\nfive\nsix dev\n")
        self.commit("the dev's part")
        both = "one task\ntwo\nthree\nfour\nfive\nsix dev\n"
        self.write("Assets/A.cs", both)  # this much was done when the power went
        self.assertEqual(self.c.bring_back([t], t), [])
        self.assertEqual((t["pre_dirty"], (self.root / "Assets/A.cs").read_text()), ({}, both))

    def test_git_calls_that_never_end_are_not_tried_for_every_file(self):
        names = [f"Assets/Art/{i}.psd" for i in range(9)]
        for n in names:
            self.write(n, "a\n")
        self.commit("art")
        for n in names:
            self.write(n, "task\n")
        real, hung = self.repo.git, []

        def git(*a, **k):
            if "checkout" in a:
                hung.append(a[-1])
                return subprocess.CompletedProcess(a, 124, "", "timed out")
            return real(*a, **k)
        ref = "refs/campaign-simple/parked/T1"
        cs.save_paths(self.repo, names, ref, "x\n\n" + cs.PARK_NOTE + "[]")
        self.repo.git = git
        self.assertEqual((cs.revert_paths(self.repo, names), len(hung)), (names, 3))
        failed = []
        self.assertEqual((cs.restore_parked(self.repo, ref, {}, failed), len(hung), failed), ((0, names), 6, names))

    def test_a_last_attempt_that_waits_for_a_merge_keeps_its_verdict(self):
        self.plan_two()
        self.c.cfg["execute"]["maxAttempts"] = 1
        free, calls = self.c.git_free, []
        self.c.git_free = lambda t: (calls.append(1), None if len(calls) == 3 else free(t))[1]  # stopped during the wait
        self.attempt({"status": "blocked", "reason": "the API is missing"}, {"Assets/A.cs": "work\n"})
        t = self.status("T002")
        self.assertEqual((t["status"], int(t.get("attempts") or 0)), ("running", 0))
        self.assertIn("the API is missing", t["last_error"])

    def test_a_stopped_conformance_session_leaves_no_commit(self):
        self.plan_two()
        self.ledger(R1={"status": "built", "conform": "due", "evidence": "Assets/A.cs:1"})
        head = self.repo.head()

        def session(*_a, **_k):
            self.write("Assets/A.cs", "x\n")
            self.git("add", "-A")
            self.by_session("commit", "-qm", "mine")
            return mock.Mock(stopped=True, log=None)
        self.c.claude = session
        with mock.patch.object(cs, "build_conform_prompt", return_value=""), \
                mock.patch.object(cs.L, "check_req", return_value=("unclear", "", "")):
            self.assertIsNone(self.c.conform(cs.load_ledger(self.repo), [], {"rounds": 1}))
        self.assertEqual(self.repo.head(), head)

    def test_the_same_class_name_in_both_modes_is_counted_per_mode(self):
        two = "namespace CampaignTests\n{\n    public class T009_X\n    {\n%s    }\n}\n"
        self.write(f"{self.EDIT}/T009_X.cs", two % "        [Test] public void A() { }\n")
        self.write(f"{self.PLAY}/T009_X.cs", two % "".join(f"        [UnityTest] public IEnumerator P{i}() {{ }}\n" for i in range(4)))
        least, x = cs.least_tests(self.repo), "CampaignTests.T009_X"
        self.assertEqual(least, {"EditMode": {x: 1}, "PlayMode": {x: 4}})
        log = lambda play: StreamLog(self.root / ".git").compile().run("EditMode", "e", testNames=[x]).job("e", total=1).run(
            "PlayMode", "p", testNames=[x]).job("p", total=play, mode="PlayMode").save()
        own = {"EditMode": [x], "PlayMode": [x]}
        self.assertEqual(cs.suite_evidence(log(4), False, own=own, least=least)["status"], "ok")
        self.assertEqual(cs.suite_evidence(log(3), False, own=own, least=least)["gaps"], {"PlayMode": [x]})
        # a whole suite without a filter proves a class only when it holds as many tests as there are on disk
        self.write(f"{self.EDIT}/T001_Old.cs", "public class T001_Old { [Test] public void A() { } [Test] public void B() { } }\n")
        least = cs.least_tests(self.repo)
        for total, want in ((3, "ok"), (2, "missing")):
            whole = StreamLog(self.root / ".git").compile().run("EditMode", "e").job("e", total=total).save()
            self.assertEqual(cs.suite_evidence(whole, False, own={"EditMode": [x], "PlayMode": []}, least=least)["status"], want)

    def test_least_is_never_more_than_the_runner_can_find(self):
        self.write(f"{self.EDIT}/T009_If.cs", "public class T009_If { [Test] public void A() { }\n#if HAS_ADS\n [Test] public void B() { }\n#endif\n}\n")
        self.write(f"{self.EDIT}/T009_Base.cs", "namespace One { public class Shared { [Test] public virtual void A() { } [Test] public virtual void B() { } } }\n"
                                                "namespace Two { public class Shared { [Test] public void Z() { } } }\n")
        self.write(f"{self.EDIT}/T009_Down.cs", "namespace Two { public class T009_Down : Shared { [Test] public void Own() { } } }\n")
        self.write(f"{self.EDIT}/T009_Rows.cs", "namespace One { public class Rows { [Test] public virtual void A() { } [Test] public virtual void B() { } } }\n")
        for part, name in (("P1", "A"), ("P2", "B")):
            self.write(f"{self.EDIT}/T009_{part}.cs", "namespace One { public partial class T009_Part%s { [Test] public override void %s() { } } }\n"
                       % (" : Rows" if part == "P1" else "", name))
        got = cs.least_tests(self.repo)["EditMode"]
        self.assertEqual({n: got[n] for n in ("T009_If", "Two.T009_Down", "One.T009_Part")}, {"T009_If": 1, "Two.T009_Down": 1, "One.T009_Part": 2})

    def test_a_class_unity_does_not_hold_is_a_failure_whatever_the_whole_suite_says(self):
        own, rel = "CampaignTests.T002_New", f"{self.EDIT}/T002_New.cs"
        body = "namespace CampaignTests\n{\n    public class T002_New\n    {\n        [Test] public void A() { }\n        [Test] public void B() { }\n    }\n}\n"
        self.write(rel, body)
        held, asked = [], []

        class Fake:
            def call(self, route, body=None, timeout=0):
                if route == "compilation/errors":
                    return {"count": 0}
                if route == "testing/list-tests":
                    if held is None:
                        raise cs.urllib.error.HTTPError("u", 404, "no such route", {}, None)
                    return {"tests": [{"fullName": x} for x in held if body["nameFilter"].lower() in x.lower()]}
                if route == "testing/run-tests":
                    asked.append(body.get("testNames"))
                    return {"jobId": "j", "status": "succeeded", "summary": {"total": 1 if asked[-1] else 50, "passed": 1}}
                return {"jobId": "old", "status": "succeeded"} if route == "testing/get-job" else {}

        def run(*tests, text=body):
            nonlocal held
            held = None if tests == (None,) else list(tests)
            asked.clear()
            self.write(rel, text)
            seen = self.c.verify_in_editor({"EditMode": [own]})
            return seen[0], len(asked)
        with mock.patch.object(cs.Bridge, "find", return_value=Fake()), mock.patch.object(cs.time, "sleep"):
            self.assertEqual(run("CampaignTests.T001_Old.A", "CampaignTests.T002_NewShop.A"), ("failed", 1))
            seen = self.c.verify_in_editor({"EditMode": [own]})
            self.assertIn(f"Unity holds no test of {own} ({rel})", seen[1])
            self.assertTrue(self.c.last_unnamed)  # no test the owner could have on the list
            self.assertEqual(run(own + ".A"), ("ok", 1))  # it is known: the count from disk was too high
            self.assertEqual(run("CampaignTests.T002_New(2).A"), ("ok", 1))
            self.assertEqual(run("Elsewhere.T002_New.A"), ("ok", 2))  # the name was read wrong: the whole suite decides
            self.assertEqual(run(None), ("ok", 2))  # an Editor plugin without that route
            self.assertEqual(run("X.Y.Z", text="#if HAS_ADS\n" + body + "#endif\n" + body.replace("T002_New", "T002_More")), ("ok", 1))

    def test_a_file_nobody_can_read_does_not_end_the_return(self):
        self.write("Assets/Balance.xlsx", "x\n")
        self.commit("sheet")
        self.plan_two()
        self.c.cfg["heal"]["verify"], self.c.cfg["execute"]["maxAttempts"] = True, 5
        locked, read = [], Path.read_bytes

        def read_bytes(p):
            if locked and p.name == "~$Balance.xlsx":
                raise PermissionError("open in another program")
            return read(p)

        def verify(*_a):
            self.write("Assets/~$Balance.xlsx", "owner\n")
            locked.append(1)
            return "ok", "", "3/3"
        self.c.verify_in_editor = verify
        with mock.patch.object(Path, "read_bytes", read_bytes):
            self.attempt({"status": "blocked", "reason": "baseline: T001 fails"}, {"Assets/A.cs": "task\n"})
            self.assertEqual(((self.root / "Assets/A.cs").read_text(), self.status("T002").get("aside")), ("task\n", None))
            self.c.verify_in_editor = lambda *_a: ("ok", "", "3/3")
            self.attempt({"status": "blocked", "reason": "baseline: T001 fails"}, {"Assets/A.cs": "task 2\n"})  # locked from the start
        self.assertEqual((self.root / "Assets/A.cs").read_text(), "task 2\n")

    def test_a_branch_open_in_another_worktree_is_not_this_runs(self):
        self.git("branch", "-M", "main")
        self.c.state.set(home_branch="main")
        with tempfile.TemporaryDirectory() as td:
            other = Path(td).resolve() / "side"
            self.git("worktree", "add", "-q", "--detach", str(other))
            self.assertIsNone(cs.home_branch(cs.Repo(other), self.c.state))
            self.git("checkout", "-q", "--detach")
            self.assertEqual(cs.home_branch(self.repo, self.c.state), "main")
            self.git("worktree", "remove", "--force", str(other))

    def test_a_file_git_never_wrote_back_is_no_deletion_of_the_task(self):
        self.write("Assets/Hero.psd", "base\n")
        self.commit("art")
        res = self.plan_two()
        self.c.cfg["heal"]["verify"], self.c.sleep = True, lambda *_a: True
        real, broken = self.repo.git, []

        def git(*a, **k):
            if broken and "checkout" in a and a[-1] == "Assets/Hero.psd":
                (self.root / a[-1]).unlink(missing_ok=True)
                return subprocess.CompletedProcess(a, 128, "", "external filter failed")
            return real(*a, **k)
        self.repo.git = git
        self.c.verify_in_editor = lambda *_a: broken.append(1) or ("ok", "", "3/3")
        self.attempt({"status": "blocked", "reason": "baseline: T001 fails"}, {"Assets/Hero.psd": "task\n", "Assets/A.cs": "task\n"})
        self.assertEqual(self.status("T002")["port"], ["Assets/Hero.psd"])
        self.assertIn("Assets/Hero.psd", self.status("T002")["last_error"])
        self.c.cfg["heal"]["verify"] = False
        self.attempt(res, {"Assets/A.cs": "task 2\n"})
        self.assertEqual(self.status("T002")["status"], "done", self.status("T002").get("last_error"))
        self.assertEqual(self.git("show", "--name-status", "--format="), "M\tAssets/A.cs")

    def test_sql_is_no_merge_conflict(self):
        for text, want in (("INSERT INTO t VALUES (1) ON CONFLICT (id) DO NOTHING;", False),
                           ("Auto-merging Assets/B.cs\nCONFLICT (content): Merge conflict in Assets/B.cs", True)):
            self.assertEqual((bool(cs._GIT_UNMERGED_RE.search(text)), bool(cs._GIT_CONFLICT_RE.search(text))), (want, want))


if __name__ == "__main__":
    unittest.main()
