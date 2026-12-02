"""Tests for campaign-simple.py (/campaign-simple) — các gate tất định và phần thích nghi với template EZG.

- bằng chứng trong stream log: compile check sau lần sửa C# cuối, EditMode + PlayMode chạy cả bộ (không filter)
- CodeWrites: lệnh shell nào bị tính là sửa file code (đúng như comment trong script nói)
- validate-plan: spec test phải trích nguyên văn từ criteria
- EZG: commit `<prefix> Tag: <subject>`, MCP lean chỉ unity + codegraph, restart-unity của skill,
  knowledge index bỏ skill workflow / cần MCP ngoài, follow-ups `need …`, opus là sàn, prompt đúng template

Run from the repo root:
    python3 -m unittest discover -s .claude/scripts/tests -p "test_campaign_simple.py" -v
"""

import datetime
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / ".claude" / "scripts"
SKILL = REPO / ".claude" / "skills" / "campaign-simple"


def load_cs():
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("campaign_simple_under_test", SCRIPTS / "campaign-simple.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def temp_root(test) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="campaign-simple-"))
    test.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
    root = (tmp / "repo")
    (root / ".claude").mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    return root.resolve()


class _Log:
    """Builds a stream-json session log the way `claude -p --output-format stream-json` writes it."""

    def __init__(self):
        self.lines, self.n = [], 0

    def tool(self, name, inp, result="ok", is_error=False):
        self.n += 1
        tid = f"t{self.n}"
        self.lines.append({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": tid, "name": name, "input": inp}]}})
        self.lines.append({"type": "user", "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
                           "message": {"content": [{"type": "tool_result", "tool_use_id": tid,
                                                    "content": result, "is_error": is_error}]}})
        return self

    def compile(self, errors=0):
        return self.tool("mcp__unity__unity_get_compilation_errors", {"severity": "error"},
                         json.dumps({"errors": [{"m": "error CS0103: x"}] * errors, "errorCount": errors}))

    def run(self, mode, total=1, failed=0, params=None):
        job = f"{mode}-{self.n}"
        self.tool("mcp__unity__unity_advanced_tool", {"tool": "unity_testing_run_tests", "params": params or {"mode": mode}},
                  json.dumps({"jobId": job, "status": "running"}))
        return self.tool("mcp__unity__unity_advanced_tool", {"tool": "unity_testing_get_job", "params": {"jobId": job}},
                         json.dumps({"jobId": job, "status": "failed" if failed else "succeeded",
                                     "summary": {"total": total, "passed": total - failed, "failed": failed}}))

    def save(self, test) -> Path:
        tmp = Path(tempfile.mkdtemp(prefix="cs-log-"))
        test.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        p = tmp / "session.jsonl"
        p.write_text("\n".join(json.dumps(x) for x in self.lines) + "\n", encoding="utf-8")
        return p


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.cs = load_cs()

    def test_green_session(self):
        log = (_Log().tool("Write", {"file_path": "Assets/_Project/A.cs"}).compile()
               .run("EditMode", 3).run("PlayMode", 1).save(self))
        self.assertEqual(self.cs.compile_evidence(log)[0], "ok")
        status, detail, summary = self.cs.test_evidence(log)
        self.assertEqual(status, "ok", detail)
        self.assertEqual(summary, "EditMode 3/3 · PlayMode 1/1")

    def test_edit_after_compile_needs_a_new_check(self):
        log = (_Log().compile().tool("Edit", {"file_path": "Assets/_Project/A.cs"}).run("EditMode").run("PlayMode")
               .save(self))
        self.assertEqual(self.cs.compile_evidence(log)[0], "missing")

    def test_compile_errors(self):
        log = _Log().tool("Write", {"file_path": "A.cs"}).compile(errors=2).save(self)
        self.assertEqual(self.cs.compile_evidence(log)[0], "errors")

    def test_filtered_run_does_not_count(self):
        log = (_Log().compile().run("EditMode", params={"mode": "EditMode", "testNames": ["X"]})
               .run("PlayMode").save(self))
        status, detail, _ = self.cs.test_evidence(log)
        self.assertEqual(status, "missing")
        self.assertIn("filter", detail)

    def test_failed_suite(self):
        log = _Log().compile().run("EditMode", 4, failed=1).run("PlayMode").save(self)
        self.assertEqual(self.cs.test_evidence(log)[0], "failed")

    def test_playmode_must_run_the_boot_smoke(self):
        log = _Log().compile().run("EditMode").run("PlayMode", total=0).save(self)
        self.assertEqual(self.cs.test_evidence(log)[0], "failed")


class CodeWrites(unittest.TestCase):
    """_shell_edits_code: a command that may WRITE a code file counts as a C# edit; one that only names it does not."""

    def setUp(self):
        self.cs = load_cs()

    def test_writes(self):
        for cmd in ("echo x > Assets/A.cs", "sed -i '' 's/a/b/' Assets/A.cs", "mv A.cs B.cs", "rm Assets/A.cs",
                    "git checkout -- Assets/A.cs", "cat x | tee Assets/A.cs",
                    "python3 -c \"open('Assets/A.cs','w').write('x')\"", "Set-Content Assets/A.cs 'x'"):
            with self.subTest(cmd):
                self.assertTrue(self.cs._shell_edits_code(cmd))

    def test_reads(self):
        for cmd in ("grep -n Foo Assets/A.cs 2>/dev/null", "cat Assets/A.cs", "find . -newer Assets/A.cs",
                    "git add Assets/A.cs", "git diff -- Assets/A.cs"):
            with self.subTest(cmd):
                self.assertFalse(self.cs._shell_edits_code(cmd))


class PlanValidationTests(unittest.TestCase):
    def setUp(self):
        self.cs = load_cs()

    def plan(self, expect="63"):
        return {"notes": ["Testable logic: formulas live in static {X}Service methods."],
                "sections": [{"id": "S01", "ref": "GDD/Game.md#Economy", "title": "Economy", "status": "planned",
                              "tasks": ["T001"]},
                             {"id": "S02", "ref": "GDD/Game.md#Lore", "title": "Lore", "status": "na", "reason": "lore"}],
                "tasks": [{"id": "T001", "title": "Wave budget formula", "tier": "S", "workflow": "none",
                           "goal": "Build WaveBudgetService.WaveBudget(level, mult) from the GDD formula.",
                           "context": ["GDD/Game.md#Economy"], "criteria": ["WaveBudget(10, 1.5f) returns 63", "pure"],
                           "tests": [{"call": "WaveBudgetService.WaveBudget(10, 1.5f)", "expect": expect}],
                           "depends_on": [], "sections": ["S01"]}]}

    def test_valid_plan(self):
        self.assertEqual(self.cs.validate_batch(self.plan(), None, [], 20), [])

    def test_expect_must_come_from_the_criteria(self):
        errs = self.cs.validate_batch(self.plan(expect="64"), None, [], 20)
        self.assertTrue(any("not in this task's criteria" in e for e in errs), errs)


class EzgAdaptationTests(unittest.TestCase):
    def setUp(self):
        self.cs = load_cs()

    def test_commit_message_format(self):
        cm = self.cs.commit_message
        self.assertEqual(cm({"id": "T012", "title": "Wave  budget", "workflow": "none"}), "+ Feat: T012 Wave budget")
        self.assertEqual(cm({"id": "T013", "title": "Shop screen", "workflow": "new-ui"}), "+ UI: T013 Shop screen")
        self.assertEqual(cm({"id": "T014", "title": "Gem pack", "workflow": "new-package"}), "+ Mon: T014 Gem pack")

    def test_lean_mcp_config_keeps_only_unity_and_codegraph(self):
        root = temp_root(self)
        shutil.copy2(REPO / ".mcp.json", root / ".mcp.json")
        repo = self.cs.Repo(root)
        path, names = self.cs.write_lean_mcp_config(repo)
        self.assertEqual(names, ["unity", "codegraph"])
        servers = json.loads(path.read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(sorted(servers), ["codegraph", "unity"])
        self.assertEqual(servers["unity"], json.loads((REPO / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["unity"])
        self.assertTrue(str(path).startswith(str(repo.state_dir)))

    def test_lean_mcp_config_without_servers(self):
        root = temp_root(self)
        (root / ".mcp.json").write_text('{"mcpServers": {"other": {"command": "x"}}}', encoding="utf-8")
        self.assertEqual(self.cs.write_lean_mcp_config(self.cs.Repo(root)), (None, []))

    def test_restart_unity_uses_the_skill_script(self):
        root = temp_root(self)
        repo = self.cs.Repo(root)
        self.assertIsNone(self.cs.restart_unity_cmd(repo, False, windows=False))
        sd = root / ".claude" / "skills" / "restart-unity" / "scripts"
        sd.mkdir(parents=True)
        (sd / "restart-unity.sh").write_text("", encoding="utf-8")
        (sd / "restart-unity.ps1").write_text("", encoding="utf-8")
        self.assertEqual(self.cs.restart_unity_cmd(repo, True, windows=False),
                         ["bash", str(sd / "restart-unity.sh"), "--project", str(root), "--open-only"])
        ps = self.cs.restart_unity_cmd(repo, False, windows=True)
        self.assertEqual(ps[-2:], ["-Project", str(root)])
        self.assertIn("-OpenOnly", self.cs.restart_unity_cmd(repo, True, windows=True))

    def test_shipped_restart_script_has_the_flags_used(self):
        sh = (REPO / ".claude" / "skills" / "restart-unity" / "scripts" / "restart-unity.sh").read_text(encoding="utf-8")
        ps = (REPO / ".claude" / "skills" / "restart-unity" / "scripts" / "restart-unity.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("--open-only)", sh)
        self.assertIn("--project)", sh)
        self.assertIn("[switch]$OpenOnly", ps)
        self.assertIn("[string]$Project", ps)

    def test_knowledge_index_skips_workflow_and_mcp_only_skills(self):
        repo = self.cs.Repo(REPO)
        index = self.cs.knowledge_index(repo)
        for name in self.cs.NOT_KNOWLEDGE:
            self.assertNotIn(f".claude/skills/{name}/SKILL.md", index, name)
        for name in ("event-manager", "core-systems", "rewards-service", "create-ui"):
            self.assertIn(f".claude/skills/{name}/SKILL.md", index, name)
        for cmd in ("new-feature", "new-ui", "new-package"):
            self.assertIn(f".claude/commands/{cmd}.md", index)

    def test_need_notes_become_follow_ups(self):
        notes = "decided X; need localize: a_key = Play / Chơi; need art: shop banner\nneed model: car"
        self.assertEqual(self.cs.NEED_RE.findall(notes),
                         ["need localize: a_key = Play / Chơi", "need art: shop banner", "need model: car"])

    def test_opus_is_the_floor(self):
        self.assertEqual(self.cs.DEFAULTS["execute"]["smallModel"], "opus")
        self.assertEqual(self.cs.DEFAULTS["execute"]["largeModel"], "opus")

    def test_config_is_project_owned(self):
        root = temp_root(self)
        self.assertEqual(self.cs.Repo(root).config_path, root / ".claude" / "project" / "campaign-simple.json")


class PromptTemplateTests(unittest.TestCase):
    def test_plan_prompt_matches_the_template(self):
        text = (SKILL / "prompts" / "plan.md").read_text(encoding="utf-8")
        self.assertIn("GameEnums.Scenes.BattleScene", text)
        self.assertIn("EventName.ClickButtonPlay", text)
        self.assertNotIn("EnumBase.Scenes", text)
        for key in ("{{BATCH}}", "{{SPEC_MAX}}", "{{TESTS_DIR}}"):
            self.assertIn(key, text)

    def test_template_facts_exist_in_code(self):
        src = REPO / "Assets" / "_Project" / "Features"
        if not src.is_dir():
            self.skipTest("no Unity sources in this checkout")
        enums = (src / "_Shared" / "Config" / "GameEnums.cs").read_text(encoding="utf-8")
        self.assertIn("enum Scenes", enums)
        systems = (src / "_Shared" / "Systems" / "GameSystems.cs").read_text(encoding="utf-8")
        self.assertIn("ChangeScene(GameEnums.Scenes", systems)
        home = (src / "Meta" / "HomeScene" / "Scripts" / "Controller" / "HomeScreenController.cs").read_text(encoding="utf-8")
        self.assertIn("EventName.ClickButtonPlay", home)

    def test_exec_prompt_names_the_lean_follow_ups(self):
        text = (SKILL / "prompts" / "execute.md").read_text(encoding="utf-8")
        for needle in ("need localize:", "need art:", "need model:", "{{KNOWLEDGE}}", "{{TESTS_DIR}}", "{{PY}}",
                       ".claude/docs/ArtStyle.md"):
            self.assertIn(needle, text)

    def test_boot_smoke_template(self):
        text = (SKILL / "tests" / "CampaignBootSmokeTests.cs.txt").read_text(encoding="utf-8")
        self.assertIn("{{SOURCE_ROOT}}", text)
        self.assertIn("{{SMOKE_SECONDS}}", text)
        self.assertIn("Visual/ArtAsset/Shared/Transition/", text)
        self.assertIn("namespace CampaignTests", text)


if __name__ == "__main__":
    unittest.main()
