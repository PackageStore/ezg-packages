"""Tests for planning-audit.py — gate chất lượng của task planning (provenance, độ sâu, batch, coverage).

Mỗi test dựng một repo git tạm có `.git/backlog/planning/` + `TechSpec/<Name>-Coverage.md`, chạy script
thật qua subprocess (đúng cách /planning-system và /campaign gọi nó) rồi đọc kết quả `--json`.

Run from the repo root:
    python3 -m unittest discover -s .claude/scripts/tests -p "test_planning_audit.py" -v
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / ".claude" / "scripts"
TS = "20261202T100000"


def task_md(slug, wi, deps="none", polish=True, verify=True, drafted="task-planner", extra_guard=""):
    cls = slug.title().replace("-", "")
    crit_verify = " | Verify: EditMode test of " + slug + " asserts it" if verify else ""
    polish_crit = f"- [ ] [POLISH] PolishRules P11 P15 pass for {slug} | Verify: tap Play, feedback plays once\n" \
        if polish else ""
    guard = "**Guardrails:** [CSV-CONFIG]" + (" [POLISH]" if polish else "") + extra_guard
    return f"""### [HIGH] {slug.replace('-', ' ').title()}

**Tier:** M
**Drafted by:** {drafted}
**Work item:** `{wi}`
**Context docs:** `GDD/Game.md`
**Depends on:** {deps}

**Description:**
Build the {slug} formula from the GDD table, item for {slug} only.

**Related files** for {slug}:
- `Assets/_Project/Features/Gameplay/{cls}/Scripts/Controller/{cls}Service.cs` [NEW] — formula owner for {slug}

**Scope control:**
- Broad change: no — a single new static service for {slug}
- Affected areas: Gameplay bucket, {slug} only
- Out of scope: Home screen layout, save data, shop ({slug})
- Migration plan: none — no saved data touched by {slug}
- Test/regression plan: replay Home then Play for {slug}
- Checkpoints: service compiles; value returned for {slug}
- Rollback/fallback: none — delete the new folder of {slug}

**Mobile impact** (each axis):
- GC alloc: none — integer math only in {slug}
- APK size: none — no asset added by {slug}
- Draw calls: none — no UI added by {slug}
- Save data: none — nothing persisted by {slug}
- Localize: none — no player text in {slug}
- Backend write: none — offline formula in {slug}
- CSV: none — constants come from the GDD table for {slug}

**Completion criteria:**
- [ ] {cls}Service returns the GDD value for {slug}{crit_verify}
- [ ] Regression: Home then Play still opens for {slug} | Verify: Play Mode, tap Play
{polish_crit}
**Required verification steps after loop stops (manual):**
1. Happy path: run the EditMode test of {slug} and see it green
2. Edge case: level 0 returns 0 in {slug}
3. Regression: Home screen still opens after {slug}

{guard}
**Guardrails skipped:** cheat (pure formula service of {slug}, nothing to grind for)
"""


class _Repo:
    def __init__(self, test):
        self.tmp = Path(tempfile.mkdtemp(prefix="planning-audit-"))
        test.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = self.tmp / "repo"
        (self.root / ".claude").mkdir(parents=True)
        shutil.copytree(SCRIPTS, self.root / ".claude" / "scripts",
                        ignore=shutil.ignore_patterns("tests", "__pycache__"))
        shutil.copytree(REPO / ".claude" / "backlog-templates", self.root / ".claude" / "backlog-templates")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root / "GDD").mkdir()
        (self.root / "GDD" / "Game.md").write_text("# Game\n## Economy\n## Lore\n", encoding="utf-8")
        self.planning = self.root / ".git" / "backlog" / "planning"
        self.planning.mkdir(parents=True)

    def task(self, nn, slug, **kw):
        name = f"{TS}-{nn:02d}-M-{slug}.md"
        (self.planning / name).write_text(task_md(slug, **kw), encoding="utf-8")
        return name

    def coverage(self, rows):
        p = self.root / "TechSpec" / "Game-Coverage.md"
        p.parent.mkdir(exist_ok=True)
        lines = ["| GDD section | Work item | Phase | Task |", "|---|---|---|---|"]
        lines += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in rows]
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def audit(self, *args):
        r = subprocess.run([sys.executable, str(self.root / ".claude" / "scripts" / "planning-audit.py"), *args,
                            "--json"], cwd=self.root, capture_output=True, text=True, timeout=120)
        data = json.loads(r.stdout) if r.stdout.strip().startswith("{") else {}
        return r.returncode, data, r.stdout + r.stderr


def codes(data):
    return sorted({f["code"] for f in data.get("errors", [])})


class PlanningAuditTests(unittest.TestCase):
    def batch(self, repo, **kw):
        a = repo.task(1, "wave-budget", wi="10.1 WaveBudget", **kw)
        b = repo.task(2, "coin-reward", wi="10.1 CoinReward", deps=f"`{a}`", **kw)
        repo.coverage([("Game.md#Economy", "10.1 WaveBudget", "1", a), ("Game.md#Economy", "10.1 CoinReward", "1", b),
                       ("Game.md#Economy", "10.1 CoinShop", "2", "pending"),
                       ("Game.md#Lore", "N/A — lore only, nothing to build", "-", "-")])
        return a, b

    def test_clean_batch_passes(self):
        repo = _Repo(self)
        self.batch(repo)
        rc, data, out = repo.audit(TS, "--coverage", "TechSpec/Game-Coverage.md", "--owner-delegated")
        self.assertEqual(rc, 0, out)
        self.assertTrue(data["ok"])
        self.assertEqual(data["mode"], "batch")

    def test_final_run_rejects_pending_rows(self):
        repo = _Repo(self)
        self.batch(repo)
        rc, data, out = repo.audit(TS, "--coverage", "TechSpec/Game-Coverage.md", "--final")
        self.assertEqual(rc, 1, out)
        self.assertIn("B5", codes(data))

    def test_polish_decision_is_required(self):
        # EZG rule game-polish: [POLISH] + PolishRules ids, or `polish (<reason>)` on Guardrails skipped.
        repo = _Repo(self)
        self.batch(repo, polish=False)
        rc, data, out = repo.audit(TS, "--coverage", "TechSpec/Game-Coverage.md")
        self.assertEqual(rc, 1, out)
        self.assertEqual(codes(data), ["D12"])

    def test_polish_skipped_with_reason_passes(self):
        repo = _Repo(self)
        self.batch(repo, polish=False)
        for f in repo.planning.glob("*.md"):
            text = f.read_text(encoding="utf-8").replace(
                "**Guardrails skipped:** cheat (", "**Guardrails skipped:** polish (editor-only formula, nothing shown), cheat (")
            f.write_text(text, encoding="utf-8")
        rc, data, out = repo.audit(TS, "--coverage", "TechSpec/Game-Coverage.md")
        self.assertEqual(rc, 0, out)

    def test_polish_tag_without_ids_fails(self):
        repo = _Repo(self)
        self.batch(repo)
        for f in repo.planning.glob("*.md"):
            f.write_text(f.read_text(encoding="utf-8").replace("PolishRules P11 P15 pass", "PolishRules pass"),
                         encoding="utf-8")
        rc, data, _ = repo.audit(TS, "--coverage", "TechSpec/Game-Coverage.md")
        self.assertIn("D12", codes(data))

    def test_criterion_without_verify_fails(self):
        repo = _Repo(self)
        self.batch(repo, verify=False)
        rc, data, _ = repo.audit(TS, "--coverage", "TechSpec/Game-Coverage.md")
        self.assertEqual(rc, 1)
        self.assertIn("D1", codes(data))

    def test_template_provenance_rejected_for_m(self):
        repo = _Repo(self)
        self.batch(repo, drafted="template (_TEMPLATE_WF.md)")
        rc, data, _ = repo.audit(TS, "--coverage", "TechSpec/Game-Coverage.md")
        self.assertIn("P1", codes(data))

    def test_forward_dependency_rejected(self):
        repo = _Repo(self)
        a = repo.task(1, "wave-budget", wi="10.1 WaveBudget", deps=f"`{TS}-02-M-coin-reward.md`")
        b = repo.task(2, "coin-reward", wi="10.1 CoinReward")
        repo.coverage([("Game.md#Economy", "10.1 WaveBudget", "1", a), ("Game.md#Economy", "10.1 CoinReward", "1", b)])
        rc, data, _ = repo.audit(TS, "--coverage", "TechSpec/Game-Coverage.md")
        self.assertIn("B2", codes(data))

    def test_promoted_twin_resolves_in_later_phase(self):
        # /campaign: phase 2 names a phase-1 task by its planning filename after promote renamed it.
        repo = _Repo(self)
        todo = repo.root / ".git" / "backlog" / "done"
        todo.mkdir(parents=True)
        (todo / "001-M-wave-budget.md").write_text("# done\n", encoding="utf-8")
        old = "20261201T090000-01-M-wave-budget.md"
        c = repo.task(1, "coin-shop", wi="10.1 CoinShop", deps=f"`{old}`")
        repo.coverage([("Game.md#Economy", "10.1 WaveBudget", "1", old), ("Game.md#Economy", "10.1 CoinShop", "2", c)])
        rc, data, out = repo.audit(TS, "--coverage", "TechSpec/Game-Coverage.md", "--final")
        self.assertEqual(rc, 0, out)

    def test_open_question_in_owner_delegated_run_fails(self):
        repo = _Repo(self)
        self.batch(repo)
        f = sorted(repo.planning.glob("*.md"))[0]
        f.write_text(f.read_text(encoding="utf-8") + "\nAssumption: starting gold 500\n", encoding="utf-8")
        rc, data, _ = repo.audit(TS, "--coverage", "TechSpec/Game-Coverage.md", "--owner-delegated")
        self.assertIn("D8", codes(data))


if __name__ == "__main__":
    unittest.main()
