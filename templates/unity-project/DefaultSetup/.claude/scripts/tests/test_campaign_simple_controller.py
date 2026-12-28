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
                                   BATCH="20", SPEC_MAX="8", MAX_NOTES="40", MAX_CRITERIA="12", MAX_CONTEXT="8",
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
        self.c.verify_in_editor = lambda: checks.append(1) or ("failed", "EditMode: 1 of 3 test(s) failed", "EditMode 2/3")
        old = StreamLog(self.root / ".git").compile(ts="2026-12-01T10:00:00.000Z").green()
        self.attempt(res, {"Assets/A.cs": "model\n"}, old)  # the file on disk is newer than that check
        self.assertEqual(checks, [1])
        self.assertIn("test gate", self.status("T002")["last_error"])
        self.c.verify_in_editor = lambda: ("unavailable", "", "")
        self.attempt(res, None, old)
        self.assertEqual(self.status("T002")["status"], "done")  # nobody could check: warned, not rejected
        self.assertEqual(len(self.said("COMPILE_MTIME_WARN")), 1)

    def test_parks_in_a_row_wait_before_the_next_heal(self):
        waits = []
        self.c.sleep = lambda s, *a: waits.append(s) or True
        for row in (3, 4, 9):
            cs.save_tasks(self.repo, [dict(task("T001"), status="parked", last_error="x")])
            self.c.state.set(parks_in_a_row=row)
            self.assertTrue(self.c.heal_stuck("parked: T001"))
        self.assertEqual(waits, [3600, 21600])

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
        real = subprocess.run

        def run(cmd, *a, **k):
            if cmd[:2] == ["git", "push"]:
                self.assertEqual(k["env"]["GIT_TERMINAL_PROMPT"], "0")
                raise subprocess.TimeoutExpired(cmd, 1)
            return real(cmd, *a, **k)
        with mock.patch.object(cs.subprocess, "run", run):
            self.attempt(res, {"Assets/A.cs": "model\n"})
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
        self.c.undo_readonly(log, pre, head)
        self.assertEqual(self.repo.head(), dev)
        self.assertEqual(sorted(cs.dirty_snapshot(self.repo)), [".claude/scripts/x.py", "Assets/Dev.cs", "Assets/Old.cs"])
        ref = self.git("for-each-ref", "--format=%(refname)", "refs/campaign-simple/stray/")
        self.assertEqual(self.git("show", f"{ref}:Assets/Probe.cs"), "the session")
        said(("Bash", {"command": "git add -A && git commit -m x"}))
        self.c.undo_readonly(log, cs.dirty_snapshot(self.repo), head)  # it committed itself: the commit is undone
        self.assertEqual(self.repo.head(), head)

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
        for c in ("git commit -m x", "git add -A && git commit -qm \"a b\"", "git -C /repo -c user.name=x commit -m y", "FOO=1 git commit",
                  "bash -lc \"git commit -m x\"", "cd a\ngit cherry-pick abc", "if x; then git commit -m y; fi", "{ git commit; }",
                  "timeout 60 git commit -m x", "env A=1 git commit", "/usr/bin/git commit -m x", "bash .claude/scripts/git_push.sh"):
            self.assertTrue(cs.session_committed(sh(c)), c)
        for c in ("git log --oneline -5", "git show HEAD | grep \"git commit\"", "echo '; git commit'", "git log --grep=commit",
                  "git diff commit -- a", "git commit-graph write", "git status"):
            self.assertFalse(cs.session_committed(sh(c)), c)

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
            self.assertEqual((cs.task_scope(self.repo, t["pre_dirty"])["paths"], t["port"]), (want, []))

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
        self.c.verify_in_editor = lambda: ("ok", "", "EditMode 3/3 · PlayMode 1/1")
        self.attempt({"status": "blocked", "reason": "baseline: T001 fails"})
        two = self.status("T002")
        self.assertEqual((two.get("heals"), two["attempts"]), (None, 1))
        self.assertIn("it is green (EditMode 3/3", two["last_error"])
        cs.save_tasks(self.repo, [self.status("T001"), dict(two, attempts=0, last_error=None)])
        red, a = [], self.root / "Assets/A.cs"  # red: an older test fails whatever the task does
        self.c.verify_in_editor = lambda: ("failed", "1 of 3 failed", "") if red or "breaks" in a.read_text() else ("ok", "", "3/3")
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

        def dies():
            self.assertEqual((a.read_text(), new.exists()), (base, False))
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
        self.c.verify_in_editor = lambda: ("ok", "", "3/3")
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

    def test_a_project_without_edit_mode_tests_yet_is_not_a_failure(self):
        job = lambda n: {"status": "succeeded", "summary": {"total": n, "passed": n, "failed": 0}}
        self.assertEqual(cs.editor_verdict({"EditMode": job(0), "PlayMode": job(1)}, True)[0], "ok")
        self.assertEqual(cs.editor_verdict({"EditMode": job(3), "PlayMode": job(0)}, True)[0], "failed")
        self.assertEqual(cs.editor_verdict({"EditMode": job(0), "PlayMode": job(0)}, False)[0], "ok")

    def test_retry_leaves_the_saved_work_to_the_self_heal(self):
        for on, want in ((True, ("parked", 0)), (False, ("pending", 2))):
            cs.save_tasks(self.repo, [dict(task("T001"), status="parked", heals=2, attempts=2)])
            with mock.patch.object(self.repo, "load_config", return_value=({"heal": {"enabled": on}}, {}, [])), \
                    contextlib.redirect_stdout(io.StringIO()):
                cs.cmd_retry(self.repo, argparse.Namespace(ids=["T001"], all=False))
            self.assertEqual((self.status("T001")["status"], self.status("T001")["heals"]), want)


if __name__ == "__main__":
    unittest.main()
