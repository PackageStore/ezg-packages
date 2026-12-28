"""Regression tests of the GDD requirement ledger of /campaign-simple (campaign_simple_ledger.py) and of the
ledger mode of campaign-simple.py -- the "nothing of the GDD is lost" contract:

  layer 1 (extracted everything): every field / file classified, JSON exact element by element, Markdown
          >= 98%, stable hash ids, renders / audits / translations excluded, Markdown copies deduped;
  layer 2 (covered everything): validate-plan in ledger mode (covers / resolutions / weight ceiling / [R…]
          tags + numbers / Decisions resolves|deviates / replace -> unreachable / slice rounds);
  layer 3 (built right): the deterministic per-kind checks (P20), the executor's per-req report (P5),
          conformance batches + output gate, the run outcome (DONE / DONE_WITH_OWNER_ITEMS);
  plus scoped commits (P19), global task ids (P14), owner scope / deviations (P18 / P10), and an
  end-to-end run of the real controller with a fake claude (plan -> execute -> conform -> done, a partial
  req planned again, and adopt of a project built by an earlier version).

EZG template specifics: commits `+ Feat: T001 …` / `* AI: campaign-simple ledger …`, config in
.claude/project/campaign-simple.json, follow-ups `need localize|art|model`, the ezg-gdd `gdd.json` bundle as the
entry source, `Features/<Domain>/<Feature>` buckets, `LocalizationData/<lang>/<tab>.csv`, config assets in the
feature tree, `DataPlayerBaseGeneric<XData>` save data.

Run: python3 -m unittest discover -s .claude/scripts/tests
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = Path(os.environ.get("CAMPAIGN_SCRIPTS_DIR") or HERE.parent).resolve()
sys.path.insert(0, str(SCRIPTS))
PY = sys.executable

_spec = importlib.util.spec_from_file_location("campaign_simple", SCRIPTS / "campaign-simple.py")
cs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cs)
L = cs.L


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True)


def claims(n, prefix="Claim"):
    return [{"text": f"{prefix} {i}: the wall regains {10 + i} hp per second while the prep timer runs",
             "evidence": "DESIGNED", "ref": "BIBLE.md §2"} for i in range(n)]


def feature_entry(eid="game.wall", n_claims=3, **over):
    e = {
        "id": eid, "kind": "feature", "layer": "feature", "category": "core", "status": "draft",
        "schemaVersion": 3, "title": "Wall — the castle wall", "summary": "The wall protects the castle.",
        "tags": ["core"], "genres": ["td"], "platforms": ["android"],
        "source": {"type": "original", "refs": ["BIBLE.md §2"]},
        "purpose": {"playerFantasy": "My wall holds.", "designGoals": ["a wall worth upgrading"],
                    "antiGoals": ["never force an ad to repair the wall"],
                    "kpis": ["wall upgrades per D1 user >= 2"]},
        "rules": {"claims": claims(n_claims),
                  "formulas": [{"name": "repair", "expression": "hp = 40 + 5 × level", "variables": [
                      {"name": "level", "meaning": "wall level"}], "evidence": "DESIGNED", "ref": "BIBLE.md §2"}],
                  "edgeCases": [{"text": "A wall at 0 hp cannot be repaired during a wave", "evidence": "DESIGNED",
                                 "ref": "BIBLE.md §2"}]},
        "flow": {"states": [{"name": "idle", "description": "between waves", "transitions": ["wave"]}],
                 "loop": ["prep", "wave"], "entryPoints": ["castle tap"], "unlock": "stage 1-2",
                 "resetCycle": "daily repair kit refills at 00:00 UTC server time"},
        "ux": {"screens": ["Wall panel with the repair button"], "touchpoints": {"ads": [], "iap": []},
               "analytics": ["wall_repaired{level, hp_before}"], "feel": ["the wall shakes on hit"]},
        "contract": {"events": {"emits": ["wall_broken"], "listens": ["wave_started"]},
                     "uiSlots": ["wall-panel"], "produces": [], "consumes": [],
                     "requires": [], "optionalWith": [], "conflictsWith": []},
        "persistence": {"fields": [{"key": "wall.level", "type": "int", "lifetime": "permanent", "storage": "local",
                                    "description": "wall level", "ref": "BIBLE.md §2"}],
                        "notes": "the wall level is saved after every upgrade"},
        "config": {"params": [{"key": "wallBaseHp", "type": "int", "default": 400, "description": "hp at lv1",
                               "evidence": "DESIGNED", "ref": "BIBLE.md §2"}],
                   "tables": [{"name": "wall-levels", "description": "hp per level", "columns": ["Level", "HP"],
                               "rows": [[1, 400], [2, 900], [3, 1500]], "evidence": "DESIGNED", "ref": "BIBLE.md §2"}],
                   "charts": []},
        "implementation": {"packages": [], "codeRefs": [], "dataFiles": [], "notes": ""},
        "facets": {"complexity": "low"}, "relations": {"seeAlso": []},
    }
    for k, v in over.items():
        e[k] = v
    return e


def profile_entry():
    return {"id": "game", "kind": "game_profile", "layer": "profile", "category": "profile", "status": "draft",
            "schemaVersion": 3, "title": "Game — profile", "summary": "a td game", "tags": [], "genres": [],
            "platforms": [], "source": {"type": "original"},
            "profile": {"platforms": ["android"], "featureMap": [{"name": "Wall", "category": "core", "note": "x",
                                                                 "milestone": "mvp", "basedOn": []}],
                        "resources": [{"name": "gem", "role": "premium", "description": "gems"}],
                        "kpiTargets": ["D1 40%"]}}


def write_gdd(root: Path, entries=None, bible=None, extra=None):
    g = root / "GDD"
    (g / "entries").mkdir(parents=True, exist_ok=True)
    for e in entries if entries is not None else [feature_entry(), profile_entry()]:
        (g / "entries" / f"{e['id']}.json").write_text(json.dumps(e, indent=1), encoding="utf-8")
    (g / "supplements").mkdir(exist_ok=True)
    (g / "supplements" / "BIBLE.md").write_text(bible if bible is not None else (
        "# Bible\n\n## 2. Wall — entry `game.wall`\n\n"
        "- Claim 0: the wall regains 10 hp per second while the prep timer runs\n"
        "- The wall gate costs 40 wood and opens for allies only, never for raiders on the beach\n\n"
        "| Level | HP |\n|---|---|\n| 1 | 400 |\n| 4 | 2200 |\n"), encoding="utf-8")
    (g / "data" / "entries" / "game.wall").mkdir(parents=True, exist_ok=True)
    (g / "data" / "entries" / "game.wall" / "wall-levels.csv").write_text("Level,HP\n1,400\n2,900\n3,1500\n",
                                                                         encoding="utf-8")
    (g / "gdd.json").write_text("{}", encoding="utf-8")
    (g / "GDD-full.md").write_text("# render\n\n- Claim 9 only in the render\n", encoding="utf-8")
    (g / "Audit").mkdir(exist_ok=True)
    (g / "Audit" / "report.md").write_text("- audit finding\n", encoding="utf-8")
    (g / "README.md").write_text("# Game GDD\n\nRead the entries first.\n", encoding="utf-8")
    (g / "README-VI.md").write_text("# GDD\n\nĐọc entries trước.\n", encoding="utf-8")
    for rel, text in (extra or {}).items():
        (g / rel).parent.mkdir(parents=True, exist_ok=True)
        (g / rel).write_text(text, encoding="utf-8")
    return g


def cfg_with(**over):
    cfg = copy.deepcopy(cs.DEFAULTS)
    for k, v in over.items():
        cur = cfg
        parts = k.split(".")
        for p in parts[:-1]:
            cur = cur.setdefault(p, {})
        cur[parts[-1]] = v
    return cfg


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cs-ledger-"))
        self.root = self.tmp / "proj"
        self.root.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def extract(self, cfg=None, report=None):
        return L.extract(self.root, self.root / "GDD", cfg or cfg_with(), report or (self.root / "CampaignSimple"))


# --------------------------------------------------------------------------- layer 1
class Extract(Tmp):
    def test_one_req_per_element_with_stable_ids(self):
        write_gdd(self.root)
        a, b = self.extract(), self.extract()
        self.assertEqual(a["errors"], [])
        self.assertEqual(set(a["reqs"]), set(b["reqs"]))
        fields = {}
        for q in a["reqs"].values():
            if q["entry"] == "game.wall":
                fields[q["field"]] = fields.get(q["field"], 0) + 1
        self.assertEqual(fields["rules.claims"], 3)
        self.assertEqual(fields["contract.events.emits"], 1)
        self.assertEqual(fields["contract.events.listens"], 1)
        self.assertEqual(fields["config.tables"], 1)
        self.assertEqual(fields["flow.resetCycle"], 1)
        self.assertEqual(fields["purpose.antiGoals"], 1)
        tags = [q["tag"] for q in a["reqs"].values()]
        self.assertEqual(len(tags), len(set(tags)))
        claim = next(q for q in a["reqs"].values() if q["field"] == "rules.claims")
        self.assertRegex(claim["id"], r"^game\.wall#rules\.claims#[0-9a-f]{8}$")

    def test_editing_one_claim_changes_one_req(self):
        write_gdd(self.root)
        old = L.merge(None, self.extract(), cfg_with())
        for q in old["reqs"].values():
            q["status"] = "verified"
        e = feature_entry()
        e["rules"]["claims"][1]["text"] = e["rules"]["claims"][1]["text"].replace("11 hp", "12 hp")
        write_gdd(self.root, [e, profile_entry()])
        new = L.merge(old, self.extract(), cfg_with())
        changed = [q for q in new["reqs"].values() if q["status"] == "pending" and q["field"] == "rules.claims"]
        self.assertEqual(len(changed), 1)
        self.assertTrue(changed[0].get("supersedes"))
        self.assertEqual(len([r for r in new["removed"] if r["field"] == "rules.claims"]), 1)
        self.assertEqual(sum(1 for q in new["reqs"].values() if q["field"] == "rules.claims" and q["status"] == "verified"), 2)

    def test_inserting_or_deleting_an_element_touches_only_it(self):
        write_gdd(self.root)
        old = L.merge(None, self.extract(), cfg_with())
        for q in old["reqs"].values():
            q["status"] = "verified"
        e = feature_entry()
        e["rules"]["claims"].insert(0, {"text": "A brand new rule about towers and their 3 targets", "ref": "BIBLE.md §2"})
        write_gdd(self.root, [e, profile_entry()])
        new = L.merge(copy.deepcopy(old), self.extract(), cfg_with())
        pend = [q for q in new["reqs"].values() if q["field"] == "rules.claims" and q["status"] == "pending"]
        self.assertEqual(len(pend), 1)
        self.assertIn("brand new", pend[0]["text"])
        e = feature_entry()
        del e["rules"]["claims"][2]
        write_gdd(self.root, [e, profile_entry()])
        new = L.merge(copy.deepcopy(old), self.extract(), cfg_with())
        self.assertEqual(sum(1 for q in new["reqs"].values() if q["field"] == "rules.claims"), 2)
        self.assertEqual(sum(1 for r in new["removed"] if r["field"] == "rules.claims"), 1)

    def test_csv_row_change_reopens_the_table_req(self):
        write_gdd(self.root)
        old = L.merge(None, self.extract(), cfg_with())
        for q in old["reqs"].values():
            q["status"] = "verified"
        (self.root / "GDD/data/entries/game.wall/wall-levels.csv").write_text("Level,HP\n1,400\n2,900\n", encoding="utf-8")
        new = L.merge(old, self.extract(), cfg_with())
        csvq = [q for q in new["reqs"].values() if q["kind"] == "csv"]
        self.assertEqual(len(csvq), 1)
        self.assertEqual(csvq[0]["status"], "pending")
        self.assertEqual(csvq[0]["rows"], 2)

    def test_unknown_field_stops_extract(self):
        write_gdd(self.root, [feature_entry(rules={"claims": claims(1), "newThing": ["x"]}), profile_entry()])
        errs = self.extract()["errors"]
        self.assertTrue(any("unclassified" in e and "rules.newThing" in e for e in errs), errs)

    def test_a_field_missing_from_the_class_table_stops_extract(self):
        write_gdd(self.root)
        saved = dict(L.FIELD_CLASSES)
        try:
            del L.FIELD_CLASSES["rules.claims"]
            errs = self.extract()["errors"]
        finally:
            L.FIELD_CLASSES.clear()
            L.FIELD_CLASSES.update(saved)
        self.assertTrue(any("rules.claims" in e for e in errs), errs)

    def test_a_dropped_element_is_caught_exactly(self):
        e = feature_entry(n_claims=40)
        e["summary"] = "x" * 30000  # a big entry: one claim is far below any % threshold
        write_gdd(self.root, [e, profile_entry()])
        orig = L.extract_entry

        def lossy(root, rel, classes, errors, data=None):
            reqs, ctx, exp = orig(root, rel, classes, errors, data)
            drop = next((i for i, q in enumerate(reqs) if q["field"] == "rules.claims"), None)
            if drop is not None:
                reqs.pop(drop)
            return reqs, ctx, exp
        L.extract_entry = lossy
        try:
            errs = self.extract()["errors"]
        finally:
            L.extract_entry = orig
        self.assertTrue(any("dropped an element" in x and "rules.claims" in x for x in errs), errs)

    def test_markdown_below_98_percent_is_an_error(self):
        write_gdd(self.root)
        orig = L.md_blocks

        def lossy(text):
            blocks = orig(text)
            return [b for b in blocks if "gate costs" not in b[3]]
        L.md_blocks = lossy
        try:
            errs = self.extract()["errors"]
        finally:
            L.md_blocks = orig
        self.assertTrue(any("BIBLE.md" in e and "98%" in e for e in errs), errs)

    def test_sources_renders_audits_translations_outside_refs(self):
        e = feature_entry()
        e["rules"]["claims"].append({"text": "FTUE skip rules follow the plan", "ref": "TechSpec/FTUE-Plan.md"})
        write_gdd(self.root, [e, profile_entry()])
        (self.root / "TechSpec").mkdir()
        (self.root / "TechSpec" / "FTUE-Plan.md").write_text("# FTUE\n\n- skip is offered after 3 deaths\n",
                                                            encoding="utf-8")
        led = self.extract()
        files = {q["file"] for q in led["reqs"].values()}
        excluded = {rel: why for rel, why in led["excluded"]}
        self.assertIn("GDD/supplements/BIBLE.md", files)
        self.assertIn("TechSpec/FTUE-Plan.md", files)
        self.assertIn("TechSpec/FTUE-Plan.md", led["outside"])
        for rel in ("GDD/gdd.json", "GDD/GDD-full.md", "GDD/Audit/report.md", "GDD/README-VI.md"):
            self.assertIn(rel, excluded)
            self.assertNotIn(rel, files)
        self.assertIn("translation", excluded["GDD/README-VI.md"])

    def test_unknown_file_type_stops_until_excluded(self):
        write_gdd(self.root, extra={"notes/design.pdf": "%PDF"})
        self.assertTrue(any("unclassified file" in e for e in self.extract()["errors"]))
        led = self.extract(cfg_with(**{"ledger.exclude": ["notes/*.pdf"]}))
        self.assertEqual(led["errors"], [])

    def test_report_dir_inside_the_gdd_is_never_read(self):
        write_gdd(self.root, extra={"CampaignSimple/GDD-Coverage.md": "- 999 reqs verified\n"})
        led = self.extract(report=self.root / "GDD" / "CampaignSimple")
        self.assertFalse(any("CampaignSimple" in q["file"] for q in led["reqs"].values()))
        self.assertTrue(any("reportDir" in why for _, why in led["excluded"]))

    def test_self_declared_render_is_excluded(self):
        write_gdd(self.root, extra={"Horde/RENDER.md": "Generated from `GDD/entries/game.wall.json` by the renderer.\n\n- x\n"})
        led = self.extract()
        self.assertIn("GDD/Horde/RENDER.md", {rel for rel, _ in led["excluded"]})

    def test_markdown_only_gdd(self):
        g = self.root / "GDD"
        (g / "01-core").mkdir(parents=True)
        (g / "01-core" / "loop.md").write_text("# Core\n\n## Loop\n\n- A run lasts 3 min\n\nParagraph rule.\n\n"
                                               "| Item | Cost |\n|---|---|\n| Sword | 40 gold |\n", encoding="utf-8")
        led = self.extract()
        self.assertEqual(led["errors"], [])
        kinds = sorted((q["class"], q["kind"]) for q in led["reqs"].values())
        self.assertIn(("build", "rule"), kinds)
        self.assertIn(("build", "prose"), kinds)
        self.assertIn(("data", "row"), kinds)
        self.assertTrue(led["md_only"])

    def test_feature_map_items_ride_with_their_entry(self):
        write_gdd(self.root)
        led = self.extract()
        fm = [q for q in led["reqs"].values() if q["kind"] == "feature"]
        self.assertEqual(fm[0]["status"], "duplicate")
        self.assertEqual(fm[0]["feature_entry"], "game.wall")


class Numbers(unittest.TestCase):
    def test_only_value_numbers_count(self):
        self.assertEqual(L.numbers_of("stage 1-4 grants 30% more"), ["30%"])
        self.assertEqual(L.numbers_of("1. Spawn 1,500 gems every 10 s in 2026"), ["1500", "10"])
        self.assertEqual(L.numbers_of("hp = 40 + 5 × level", every=True), ["40", "5"])

    def test_numbers_in_text(self):
        self.assertEqual(L.numbers_in(["1500", "30%"], "grants 1,500 gems and 30 % more"), [])
        self.assertEqual(L.numbers_in(["50"], "costs 500 gold"), ["50"])

    def test_decision_numbers_contradict_only_the_same_unit(self):
        c = L.contradicting_numbers
        self.assertEqual(c("regen 99 hp per second - faster", "the wall regains 10 hp per second"), ["99 hp"])
        self.assertEqual(c("cap 20 per call", "capped at 10 per call"), ["20 max"])
        self.assertEqual(c("2 waves of 30 seconds", "each wave lasts 45 s"), ["30 s"])
        # values for what the req leaves open (another unit) or agreeing ones are the Decision's to set
        self.assertEqual(c("sim at 30 Hz; 64 px = 1 tile; caps 60 units", "fixed 30 Hz step; caps 60 player units, "
                           "40 buildings"), [])
        self.assertEqual(c("regen 10 hp per second, 2 s delay", "the wall regains 10 hp per second"), [])
        self.assertEqual(c("UI at 1080x2400, stage 1-4", "stage 1-10 unlocks the shop"), [])


class Dedupe(Tmp):
    def bible(self, line):
        return "# Bible\n\n## 2. Wall\n\n" + line + "\n"

    def test_same_ref_same_numbers_is_a_duplicate(self):
        write_gdd(self.root, bible=self.bible("- Claim 0: the wall regains 10 hp per second while the prep timer runs"))
        md = [q for q in self.extract()["reqs"].values() if q["source"] == "md" and "regains" in q["text"]]
        self.assertEqual(md[0]["status"], "duplicate")

    def test_same_ref_other_numbers_is_a_conflict(self):
        write_gdd(self.root, bible=self.bible("- Claim 0: the wall regains 15 hp per second while the prep timer runs"))
        led = self.extract()
        md = next(q for q in led["reqs"].values() if q["source"] == "md" and "regains" in q["text"])
        self.assertEqual(md["status"], "pending")
        self.assertTrue(md.get("conflict"))
        ent = next(q for q in led["reqs"].values() if q["tag"] == md["conflict"][0])
        self.assertIn(md["tag"], ent["conflict"])

    def test_precedence_settles_a_conflict(self):
        write_gdd(self.root, bible=self.bible("- Claim 0: the wall regains 15 hp per second while the prep timer runs"))
        led = self.extract(cfg_with(**{"ledger.precedence": ["GDD/supplements/BIBLE.md"]}))
        ent = [q for q in led["reqs"].values() if q["source"] == "entry" and q["status"] == "duplicate"
               and "regains 10" in q["text"]]
        self.assertEqual(len(ent), 1)

    def test_other_ref_is_not_deduped(self):
        bible = "# Bible\n\n## 7. Towers\n\n- The wall regains 10 hp each second while the preparation timer runs down\n"
        write_gdd(self.root, bible=bible)
        md = [q for q in self.extract()["reqs"].values() if q["source"] == "md" and "regains" in q["text"]]
        self.assertEqual(md[0]["status"], "pending")


class Order(Tmp):
    def test_requires_orders_and_cycles_group(self):
        a = feature_entry("game.a")
        b = feature_entry("game.b")
        c = feature_entry("game.c")
        a["contract"]["requires"] = ["entry:game.b", "entry:game.nowhere"]
        b["contract"]["requires"] = ["entry:game.c"]
        c["contract"]["requires"] = ["entry:game.b"]
        g = feature_entry("game.play", kind="gameplay")
        write_gdd(self.root, [a, b, c, g, profile_entry()])
        led = self.extract()
        order = [x for x in led["order"] if not x.startswith("file:")]
        self.assertLess(order.index("game.b"), order.index("game.a"))
        self.assertLess(order.index("game.c"), order.index("game.a"))
        self.assertEqual(order[0], "game.play")
        self.assertEqual(order[-1], "game")
        self.assertTrue(any("requires-cycle" in w for w in led["warnings"]))
        self.assertTrue(any("requires-missing" in w and "game.nowhere" in w for w in led["warnings"]))
        led = self.extract(cfg_with(**{"ledger.templateSystems": ["game.nowhere"]}))
        self.assertFalse(any("requires-missing" in w for w in led["warnings"]))


class Scope(Tmp):
    def test_include_defers_and_brings_back(self):
        write_gdd(self.root)
        led = L.merge(None, self.extract(), cfg_with(**{"ledger.include": ["core"]}))
        feel = [q for q in led["reqs"].values() if q["kind"] == "feel"]
        self.assertEqual(feel[0]["status"], "owner_deferred")
        led = L.merge(led, self.extract(), cfg_with())
        self.assertEqual([q for q in led["reqs"].values() if q["kind"] == "feel"][0]["status"], "pending")

    def test_outcome(self):
        write_gdd(self.root)
        led = L.merge(None, self.extract(), cfg_with())
        self.assertIsNone(L.outcome(led)[0])
        for q in L.contract_reqs(led):
            if q["status"] == "pending":
                q["status"] = "verified"
        self.assertEqual(L.outcome(led)[0], L.OUTCOME_DONE)
        next(q for q in L.contract_reqs(led) if q["kind"] == "feel")["status"] = "owner_deferred"
        self.assertEqual(L.outcome(led)[0], L.OUTCOME_OWNER)
        next(q for q in L.contract_reqs(led) if q["kind"] == "rule")["status"] = "awaiting_owner"
        self.assertEqual(L.outcome(led)[0], L.OUTCOME_OWNER)
        next(q for q in L.contract_reqs(led) if q["kind"] == "edge")["status"] = "pending"
        self.assertIsNone(L.outcome(led)[0])

    def test_owner_decisions(self):
        write_gdd(self.root)
        led = L.merge(None, self.extract(), cfg_with())
        rules = [q for q in L.contract_reqs(led) if q["kind"] == "rule"]
        rules[0].update(status="awaiting_owner", decision="D03", deviates=True)
        rules[1].update(status="awaiting_owner", decision="D04", deviates=True)
        notes = ["Decision D03: x [deviates: %s]" % rules[0]["tag"], "Decision D04: y [deviates: %s]" % rules[1]["tag"],
                 "keep me"]
        kept, changed = L.apply_owner_decisions(led, cfg_with(**{"ledger.approvedDeviations": ["D03"],
                                                                 "ledger.rejectedDeviations": ["d04"]}), notes)
        self.assertEqual(rules[0]["status"], "deviated")
        self.assertEqual(rules[1]["status"], "pending")
        self.assertEqual(kept, [notes[0], "keep me"])


# --------------------------------------------------------------------------- P20
class DeterministicChecks(Tmp):
    def src(self, rel, text):
        p = self.root / "Assets" / "_Project" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def idx(self):
        return L.SourceIndex(self.root, "Assets/_Project", "Assets/_Project/Tests")

    def q(self, kind, text, cls="build", **kw):
        return dict({"tag": "R1", "kind": kind, "text": text, "class": cls, "numbers": []}, **kw)

    def test_param(self):
        self.src("Config/WallConfig.cs", "public const int WALL_BASE_HP = 400;\n")
        v, ev, _ = L.check_req(self.q("param", "key: wallBaseHp; default: 400; type: int", "data"), self.idx(), {})
        self.assertEqual(v, "verified")
        self.assertTrue(ev.startswith("Assets/_Project/Config/WallConfig.cs:1"))
        v, _, _ = L.check_req(self.q("param", "key: wallBaseHp; default: 450; type: int", "data"), self.idx(), {})
        self.assertEqual(v, "model")

    def test_event_emitted_without_listener(self):
        self.src("Wall/Wall.cs", "void Break() { EventManager.EmitEvent(EventName.WallBroken); }\n")
        led = {"reqs": {"x": {"kind": "event_listen", "text": "wall_broken", "status": "built"}}}
        v, _, cause = L.check_req(self.q("event_emit", "wall_broken"), self.idx(), led)
        self.assertEqual(v, "partial")
        self.assertIn("nothing listens", cause)
        led["reqs"]["x"]["status"] = "planned"
        self.assertEqual(L.check_req(self.q("event_emit", "wall_broken"), self.idx(), led)[0], "wait")
        self.src("Hud/Hud.cs", "void OnEnable() { EventManager.StartListening(EventName.WallBroken, OnBroken); }\n")
        self.assertEqual(L.check_req(self.q("event_emit", "wall_broken"), self.idx(), led)[0], "verified")

    def test_analytics_and_save_field(self):
        self.src("Wall/WallAnalytics.cs", 'Log("wall_repaired", new { level = l });\n')
        v, _, cause = L.check_req(self.q("analytics", "wall_repaired{level, hp_before}"), self.idx(), {})
        self.assertEqual(v, "partial")
        self.assertIn("hp_before", cause)
        self.src("Data/WallData.cs", "public class WallData : DataPlayer { public int level; "
                                     "public override void SetupDefaultData() { level = 1; } }\n")
        self.assertEqual(L.check_req(self.q("save_field", "key: wall.level; type: int"), self.idx(), {})[0], "verified")
        self.assertEqual(L.check_req(self.q("save_field", "key: wall.missingKey; type: int"), self.idx(), {})[0], "partial")

    def test_reset_never_verified(self):
        self.src("Daily/Daily.cs", "bool Ready() => TrustedClock.Now.Date > _last;\n")
        v, _, _ = L.check_req(self.q("reset", "daily reset at 00:00 UTC server time"), self.idx(), {},
                              ["Assets/_Project/Daily/Daily.cs"])
        self.assertEqual(v, "model")
        self.src("Daily/Daily.cs", "bool Ready() => DateTime.Now.Date > _last;\n")
        v, ev, cause = L.check_req(self.q("reset", "daily reset at 00:00 UTC server time"), self.idx(), {},
                                   ["Assets/_Project/Daily/Daily.cs"])
        self.assertEqual(v, "partial")
        self.assertIn("device clock", cause)

    def test_ui_slot_tables_csv_languages(self):
        self.assertEqual(L.check_req(self.q("ui_slot", "wall-panel"), self.idx(), {})[0], "partial")
        self.src("Wall/WallPanel.prefab", "m_Name: WallPanel\n")
        self.assertEqual(L.check_req(self.q("ui_slot", "wall-panel"), self.idx(), {})[0], "model")
        self.src("Resources/CSV/wall.csv", "Level,Name,HP\n1,Wood wall,400\n2,Stone wall,900\n3,Iron wall,1500\n")
        t = self.q("table", "name: wall-levels", "data", samples=[[1, "Wood wall", "400"], [2, "Stone wall", "900"],
                                                                  [3, "Iron wall", "1500"]])
        self.assertEqual(L.check_req(t, self.idx(), {})[0], "verified")
        t["samples"] = [[1, "400"], [2, "900"], [3, "1500"]]
        self.assertEqual(L.check_req(t, self.idx(), {})[0], "model")  # numbers alone prove nothing
        t["samples"] = [[1, "Wood wall", "450"], [2, "Stone wall", "900"]]
        self.assertEqual(L.check_req(t, self.idx(), {})[0], "model")
        self.src("Wall/WallPanel.prefab", "m_Name: WallPanel\n  Wood wall 400\n  Stone wall 900\n")
        t["samples"] = [[1, "Wood wall", "400"], [2, "Stone wall", "900"]]
        self.assertTrue(L.check_req(t, self.idx(), {})[1].startswith("Assets/_Project/Resources/CSV/wall.csv"))
        c = self.q("csv", "x", "data", header=["Level", "HP"], rows=3)
        self.assertEqual(L.check_req(c, self.idx(), {})[0], "verified")
        c["rows"] = 5
        self.assertEqual(L.check_req(c, self.idx(), {})[0], "partial")
        self.src("Resources/Localize/Localization.csv", "key,en,vi,th\nk1,Play now,Chơi ngay,Play now\n"
                                                         "k2,Settings,Cài đặt,Settings\n")
        v, _, cause = L.check_req(self.q("rule", "Language: English, Vietnamese and Thai at launch; Korean later"),
                                  self.idx(), {})
        self.assertEqual(v, "partial")
        self.assertIn("thai 2/2 identical to English", cause)
        self.assertNotIn("korean", cause)
        self.assertNotIn("vietnamese", cause)

    def test_config_asset_gaps_only_for_services_the_gdd_uses(self):
        p = self.root / "Assets" / "Resources" / "Supabase.asset"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("MonoBehaviour:\n  SupabaseURL: \n", encoding="utf-8")
        (self.root / "Assets" / "Resources" / "AdsConfig.asset").write_text(
            "MonoBehaviour:\n  interstitialId: \n", encoding="utf-8")
        gaps = L.config_asset_gaps(self.root)
        self.assertEqual(len(gaps), 2)
        self.assertEqual(L.gaps_for_gdd(gaps, "a rewarded ad doubles the chest"), [g for g in gaps if "AdsConfig" in g])
        self.assertEqual(L.gaps_for_gdd(gaps, "offline single player"), [])

    def test_config_asset_gaps(self):
        p = self.root / "Assets" / "Resources" / "AdsConfig.asset"
        p.parent.mkdir(parents=True)
        p.write_text("MonoBehaviour:\n  m_Name: AdsConfig\n  interstitialId: \n  appKey: abc\n", encoding="utf-8")
        gaps = L.config_asset_gaps(self.root)
        self.assertEqual(len(gaps), 1)
        self.assertIn("interstitialId", gaps[0])
        self.assertNotIn("appKey", gaps[0])

    def test_unwired_symbols(self):
        self.src("Academy/AcademyRules.cs", "public static int Drill() => 3;\npublic static int Used() => 1;\n")
        self.src("Battle/Battle.cs", "int x = AcademyRules.Used();\n")
        self.src("Tests/EditMode/T001_A.cs", "AcademyRules.Drill();\n")
        diff = ("+++ b/Assets/_Project/Academy/AcademyRules.cs\n+public static int Drill() => 3;\n"
                "+public static int Used() => 1;\n")
        found = L.unwired_symbols(diff, self.idx(), "Assets/_Project/Tests/")
        self.assertEqual([n for n, _ in found], ["Drill"])


# --------------------------------------------------------------------------- layer 2: validate-plan
class LedgerValidation(Tmp):
    def setUp(self):
        super().setUp()
        write_gdd(self.root)
        self.cfg = cfg_with()
        self.led = L.merge(None, self.extract(), self.cfg)
        self.tag = {q["tag"]: q for q in self.led["reqs"].values()}
        self.claims = [q for q in L.contract_reqs(self.led) if q["field"] == "rules.claims"]
        self.param = next(q for q in self.led["reqs"].values() if q["kind"] == "param")

    def task(self, tid="T001", reqs=None, **over):
        reqs = self.claims[:2] if reqs is None else reqs
        t = {"id": tid, "title": "Wall regen", "tier": "M", "workflow": "none",
             "goal": "Build WallRegen in Assets/_Project/Features/Wall and wire it to the prep timer.",
             "context": ["GDD/entries/game.wall.json"],
             "criteria": [f"[{q['tag']}] {q['text']}" for q in reqs] + ["WallRegen compiles"],
             "depends_on": [], "covers": [q["tag"] for q in reqs], "covers_data": [self.param["tag"]]}
        t.update(over)
        return t

    def errs(self, data, first=1, slice_tags=None, cfg=None):
        return cs.validate_batch(data, None, [], 20, False, self.led, cfg or self.cfg, first, slice_tags)

    def test_good_batch(self):
        self.assertEqual(self.errs({"notes": [], "tasks": [self.task()], "resolutions": {}}), [])

    def test_tags_and_numbers_in_criteria(self):
        t = self.task(criteria=["WallRegen exists", "it compiles"])
        e = self.errs({"notes": [], "tasks": [t]})
        self.assertTrue(any("no criterion carries" in x for x in e), e)
        t = self.task(criteria=[f"[{q['tag']}] the wall regains hp" for q in self.claims[:2]])
        e = self.errs({"notes": [], "tasks": [t]})
        self.assertTrue(any("verbatim" in x for x in e), e)
        t = self.task(criteria=[f"[{q['tag']} no-number] the wall regains hp" for q in self.claims[:2]])
        self.assertEqual(self.errs({"notes": [], "tasks": [t]}), [])

    def test_weight_ceiling_counts_only_covers(self):
        e = feature_entry(n_claims=10)
        e["contract"]["uiSlots"] = [f"slot-{i}" for i in range(6)]
        write_gdd(self.root, [e, profile_entry()])
        led = L.merge(None, self.extract(), self.cfg)
        reqs = [q for q in L.contract_reqs(led) if q["field"] in ("rules.claims", "contract.uiSlots")]
        self.assertEqual(cs.task_weight([q["tag"] for q in reqs], cs.by_tag(led)), 13)
        self.led, self.claims = led, reqs
        self.param = next(q for q in led["reqs"].values() if q["kind"] == "param")
        e = self.errs({"notes": [], "tasks": [self.task(reqs=reqs, criteria=[f"[{q['tag']}] {q['text']}" for q in reqs][:12])]},
                      cfg=cfg_with(**{"plan.maxCriteria": 20}))
        self.assertTrue(any("weight 13 > plan.maxReqWeightPerTask 12" in x for x in e), e)

    def test_ids_continue_from_every_run(self):
        e = self.errs({"notes": [], "tasks": [self.task("T001")]}, first=39)
        self.assertTrue(any("must be T039" in x for x in e), e)

    def test_decisions(self):
        c = self.claims[0]
        base = {"tasks": [self.task()], "resolutions": {}}
        e = self.errs(dict(base, notes=["Decision: start gold 500 - open"]))
        self.assertTrue(any("give it an id" in x for x in e), e)
        e = self.errs(dict(base, notes=["Decision D01: start gold 500 - open"]))
        self.assertTrue(any("carries no label" in x for x in e), e)
        e = self.errs(dict(base, notes=[f"Decision D01: regen 99 hp per second - faster [resolves: {c['tag']}]"]))
        self.assertTrue(any("deviates" in x for x in e), e)
        self.assertEqual(self.errs(dict(base, notes=[f"Decision D01: regen 99 hp per second - faster [deviates: {c['tag']}]"])), [])
        save = next(q for q in L.contract_reqs(self.led) if q["kind"] == "save_field")
        e = self.errs(dict(base, notes=[f"Decision D02: save once a day - simpler [deviates: {save['tag']}]"]),
                      cfg=cfg_with(**{"plan.decisions": "ask"}))
        self.assertTrue(any("forbidden group" in x for x in e), e)

    def test_decisions_inside_notes_get_their_own_id(self):
        # earlier plans put Decisions mid-note: each becomes a note of its own with a fresh id
        notes = ["Game data: CSVs in Data/CsvConfig, read through GameDb (Load<T>(Dir.X)). Decision: maps = "
                 "MapGenerator saved as MapLayout assets.",
                 "Decision D03: portrait only; UI at 1080x2400. Decision: info card + confirm = one popup "
                 "(info, Start). Decision: chest contents roll locally at grant.",
                 "Decision D07: local-first account - no anonymous auth",
                 "Source of truth: the bible (§23 detail decisions); Decisions: none here"]
        out = cs.number_decisions(notes, reserved={"D07", "D08"})
        self.assertEqual(len(out), 7, out)
        self.assertEqual(out[0], "Game data: CSVs in Data/CsvConfig, read through GameDb (Load<T>(Dir.X)).")
        ids = [(L.parse_decision(n) or {}).get("id") for n in out]
        self.assertEqual(ids, [None, "D01", "D03", "D02", "D04", "D07", None])
        self.assertTrue(out[3].startswith("Decision D02: info card"))
        self.assertEqual(cs.number_decisions(out, reserved={"D07", "D08"}), out)
        self.assertFalse(any(L.mid_note_decision(n) for n in out))
        # a rejected id is never given again, even once its note has left the plan
        cfg = cfg_with(**{"ledger.rejectedDeviations": ["D01", "D02"]})
        kept, _ = L.apply_owner_decisions(self.led, cfg, out)
        self.assertEqual(sorted(L.decision_ids(kept)), ["D03", "D04", "D07"])
        again = cs.number_decisions(kept + ["Decision: new start gold 300"], L.reserved_decision_ids(self.led, cfg))
        self.assertEqual(L.parse_decision(again[-1])["id"], "D05")

    def test_decision_ids_never_reused_and_one_per_note(self):
        c = self.claims[0]
        plan = {"notes": [f"Decision D03: portrait only [resolves: {c['tag']}]"]}
        cfg = cfg_with(**{"ledger.rejectedDeviations": ["D01"]})
        self.led["decisions"] = ["D01", "D02", "D03"]
        base = {"tasks": [self.task()], "resolutions": {}}
        ok = dict(base, notes=plan["notes"] + [f"Decision D04: start gold 500 - open [resolves: {c['tag']}]"])
        self.assertEqual(cs.validate_batch(ok, plan, [], 20, False, self.led, cfg, 1, None), [])
        bad = dict(base, notes=plan["notes"] + [f"Decision D01: start gold 500 - open [resolves: {c['tag']}]"])
        e = cs.validate_batch(bad, plan, [], 20, False, self.led, cfg, 1, None)
        self.assertTrue(any("never reused: take D04" in x for x in e), e)
        mid = dict(base, notes=[f"Wall notes. Decision D04: regen later [resolves: {c['tag']}]"] + plan["notes"])
        e = cs.validate_batch(mid, plan, [], 20, False, self.led, cfg, 1, None)
        self.assertTrue(any("one Decision per note" in x for x in e), e)

    def test_earlier_plans_keep_their_notes(self):
        # an earlier version kept more / longer notes: the planner adds labels without having to drop or cut them
        c = self.claims[0]
        old = [f"shared note {i}" for i in range(44)] + ["Decision D01: " + "long value " * 40]
        plan = {"notes": old}
        cfg = cfg_with(**{"plan.maxNotes": 40})
        new = old[:-1] + [old[-1] + f" [resolves: {c['tag']}]"]
        data = {"notes": new, "tasks": [self.task()], "resolutions": {}}
        self.assertEqual(cs.validate_batch(data, plan, [], 20, False, self.led, cfg, 1, None), [])
        e = cs.validate_batch(dict(data, notes=new + ["one more"]), plan, [], 20, False, self.led, cfg, 1, None)
        self.assertTrue(any("keep at most 45" in x for x in e), e)
        e = cs.validate_batch(dict(data, notes=new[:-1] + ["Decision D01: " + "other value " * 40 +
                                                           f"[resolves: {c['tag']}]"]),
                              plan, [], 20, False, self.led, cfg, 1, None)
        self.assertTrue(any("at most 400 characters" in x for x in e), e)

    def test_replace_needs_unreachable(self):
        t = self.task(goal="Replace the template GloryPass with the Royal Pass screen and its 40 tiers.")
        e = self.errs({"notes": [], "tasks": [t]})
        self.assertTrue(any("unreachable" in x for x in e), e)
        t["criteria"].append("GloryPass is unreachable: its popup never opens and its manager does not start at boot")
        self.assertEqual(self.errs({"notes": [], "tasks": [t]}), [])

    def test_resolutions(self):
        md_dup = next(q for q in self.led["reqs"].values() if q["source"] == "md" and "gate costs" in q["text"])
        claim = self.claims[0]
        other = feature_entry("game.tower")
        other["rules"]["claims"] = [{"text": "Towers shoot", "ref": "BIBLE.md §7"}]
        write_gdd(self.root, [feature_entry(), other, profile_entry()])
        self.led = L.merge(None, self.extract(), self.cfg)
        tower = next(q for q in self.led["reqs"].values() if q["text"] == "Towers shoot")
        md_dup = self.led["reqs"][md_dup["id"]]
        claim = self.led["reqs"][claim["id"]]
        e = self.errs({"notes": [], "tasks": [], "resolutions": {md_dup["tag"]: {"state": "duplicate", "of": tower["tag"]}}})
        self.assertTrue(any("same `ref`" in x for x in e), e)
        self.assertEqual(self.errs({"notes": [], "tasks": [], "resolutions": {
            md_dup["tag"]: {"state": "duplicate", "of": claim["tag"]}}}), [])
        e = self.errs({"notes": [], "tasks": [], "resolutions": {claim["tag"]: {"state": "na_gdd", "quote": "this is not in the gdd at all, really"}}})
        self.assertTrue(any("verbatim" in x for x in e), e)
        self.assertEqual(self.errs({"notes": [], "tasks": [], "resolutions": {claim["tag"]: {
            "state": "na_gdd", "quote": claim["text"][:40]}}}), [])
        e = self.errs({"notes": [], "tasks": [], "resolutions": {claim["tag"]: {"state": "external_dependency",
                                                                              "owner_input": "the ad unit id"}}})
        self.assertTrue(any("not an infrastructure req" in x for x in e), e)
        e = self.errs({"notes": [], "tasks": [], "resolutions": {claim["tag"]: {"state": "later"}}})
        self.assertTrue(any("one of duplicate, na_gdd, external_dependency" in x for x in e), e)

    def test_slice_rounds(self):
        c = self.claims[2]
        data = {"notes": [], "tasks": [self.task()], "resolutions": {}}
        self.assertEqual(self.errs(data, slice_tags=[c["tag"]]), [])
        c["rounds_in_slice"] = 2
        e = self.errs(data, slice_tags=[c["tag"]])
        self.assertTrue(any("still not covered" in x for x in e), e)

    def test_slice_takes_lone_data_and_leaves_stubborn_reqs_out(self):
        def req(i, cls, status, file, **over):
            q = {"id": f"q{i}", "tag": f"R{i:08d}", "class": cls, "kind": "rule" if cls == L.BUILD else "row",
                 "status": status, "file": file, "pos": i, "entry": "", "weight": 1.0 if cls == L.BUILD else 0.0}
            q.update(over)
            return q
        led = {"order": ["file:a.md", "file:b.md", "file:c.md"], "reqs": {}}
        for q in (req(1, L.BUILD, "partial", "a.md", partial_count=4),   # cannot be finished (needs an image tool)
                  req(2, L.DATA, "partial", "a.md"),                     # rode with it
                  req(3, L.DATA, "pending", "b.md"),                     # its group has no open build req
                  req(4, L.DATA, "pending", "b.md"),
                  req(5, L.BUILD, "pending", "c.md"),
                  req(6, L.DATA, "pending", "c.md")):
            led["reqs"][q["id"]] = q
        tags = lambda sl: sorted(q["tag"] for q in sl["build"] + sl["data"])
        # before: the two b.md data reqs waited until NO build req was open anywhere -> never, while a.md stayed partial
        sl = L.plan_slice(led, 100)
        self.assertEqual(tags(sl), [f"R{i:08d}" for i in (1, 2, 3, 4, 5, 6)])
        # the req still partial after 4 tries is left out; its data req no longer has a ride, so it comes as lone data
        sl = L.plan_slice(led, 100, partial_limit=4)
        self.assertEqual(tags(sl), [f"R{i:08d}" for i in (2, 3, 4, 5, 6)])
        self.assertEqual([q["tag"] for q in sl["build"]], ["R00000005"])
        # a full build slice leaves no room for lone data (it comes in a later round); riders always come
        sl = L.plan_slice(led, 1.0, partial_limit=4)
        self.assertEqual(tags(sl), ["R00000005", "R00000006"])
        # nothing but data left: all of it, as before
        led["reqs"]["q5"]["status"] = "verified"
        sl = L.plan_slice(led, 100, partial_limit=4)
        self.assertEqual(tags(sl), [f"R{i:08d}" for i in (2, 3, 4, 6)])
        self.assertTrue(L.is_stubborn(led["reqs"]["q1"], 4))
        self.assertFalse(L.is_stubborn(led["reqs"]["q1"], 0))
        self.assertFalse(L.is_stubborn(led["reqs"]["q2"], 4))

    def test_an_owner_gate_is_a_quote_of_an_open_req_and_frees_the_slice(self):
        g, c = self.claims[2], self.claims[1]
        c["rounds_in_slice"] = g["rounds_in_slice"] = 5
        gate = {"reqs": [g["tag"]], "quote": g["text"][:60], "ask": "Play the prototype and say whether it is fun."}
        data = {"notes": [], "tasks": [], "resolutions": {}}
        tags = [g["tag"], c["tag"]]
        self.assertTrue(self.errs(data, slice_tags=tags))
        self.assertEqual(self.errs(dict(data, owner_gate=gate), slice_tags=tags), [])
        for bad, why in (({"quote": "the owner has to approve everything first"}, "verbatim"), ({"reqs": ["Rffffffff"]}, "not a req"),
                         ({"reqs": []}, "owner_gate.reqs"), ({"ask": "ok?"}, "owner_gate.ask")):
            e = self.errs(dict(data, owner_gate=dict(gate, **bad)), slice_tags=tags)
            self.assertTrue(any(why in x for x in e), (bad, e))
            self.assertTrue(any("still not covered" in x for x in e), e)  # an invalid gate frees nothing
        e = self.errs(dict(data, tasks=[self.task(reqs=[g])], owner_gate=gate), slice_tags=tags)
        self.assertTrue(any("waits for the owner" in x for x in e), e)
        g["status"] = "verified"  # the owner passed it: it cannot be raised again
        e = self.errs(dict(data, owner_gate=gate), slice_tags=tags)
        self.assertTrue(any("behind us" in x for x in e), e)

    def test_the_gate_survives_a_new_extract(self):
        g = self.claims[2]
        self.led["owner_gate"] = {"reqs": [g["tag"]], "quote": g["text"], "ask": "play it", "round": 1}
        again = L.merge(self.led, self.extract(), self.cfg)
        self.assertEqual(L.gate_waiting(again)["reqs"], [g["tag"]])

    def test_prompt_and_validator_share_the_ceilings(self):
        cfg = cfg_with(**{"plan.maxCriteria": 10, "plan.maxNotes": 30, "plan.maxReqWeightPerTask": 9})
        repo = cs.Repo(self.root)
        shutil.copytree(SCRIPTS.parent / "skills" / "campaign-simple", self.root / ".claude" / "skills" / "campaign-simple")
        out = self.root / "logs" / "r1.json"
        sl = L.plan_slice(self.led, 100)
        text = cs.build_plan_prompt_ledger(repo, cfg, 1, out, None, [], self.led, sl, 1, None)
        self.assertNotIn("{{", text)
        self.assertIn("2–10 checkable", text)
        self.assertIn("At most 30 short bullets", text)
        self.assertIn("covers weight ≤\n  9", text.replace("covers weight ≤ 9", "covers weight ≤\n  9"))
        t = self.task(criteria=[f"[{q['tag']}] {q['text']}" for q in self.claims[:2]] + [f"c{i}" for i in range(9)])
        e = cs.validate_batch({"notes": [], "tasks": [t]}, None, [], 20, False, self.led, cfg, 1, [])
        self.assertTrue(any("2..10" in x for x in e), e)
        for name in ("plan.md", "execute.md", "conform.md"):
            body = (SCRIPTS.parent / "skills" / "campaign-simple" / "prompts" / name).read_text(encoding="utf-8")
            for bad in ("DONE_WITH_DEVIATIONS", "DONE_WITH_FOLLOWUPS", "deferred_by_owner", "`git add -A` only",
                        "`git add -A`, then"):
                self.assertNotIn(bad, body)


class StateNames(unittest.TestCase):
    def test_only_the_4b_names(self):
        for p in (SCRIPTS / "campaign-simple.py", SCRIPTS / "campaign_simple_ledger.py",
                  SCRIPTS.parent / "skills" / "campaign-simple" / "SKILL.md"):
            text = p.read_text(encoding="utf-8")
            for bad in ("DONE_WITH_DEVIATIONS", "DONE_WITH_FOLLOWUPS", "deferred_by_owner"):
                self.assertNotIn(bad, text, p.name)
        self.assertEqual(set(L.STATES), {"pending", "planned", "built", "partial", "awaiting_owner", "verified",
                                         "duplicate", "na_gdd", "owner_deferred", "external_dependency", "deviated",
                                         "removed"})


# --------------------------------------------------------------------------- layer 3 pieces
class ExecutorReport(Tmp):
    def setUp(self):
        super().setUp()
        (self.root / "A.cs").write_text("line1\nline2\n", encoding="utf-8")
        self.repo = cs.Repo(self.root)
        self.task = {"id": "T001", "covers": ["R1", "R2"], "covers_data": ["R3"]}

    def test_states(self):
        res = {"summary": "built", "requirements": {"R1": {"state": "done", "evidence": "A.cs:2"},
                                                    "R2": {"state": "done", "evidence": "A.cs:9"},
                                                    "R3": {"state": "deferred", "why": "needs art"}}}
        rep, probs = cs.requirement_report(self.repo, self.task, res, {}, [])
        self.assertEqual(rep["R1"][0], "built")
        self.assertEqual(rep["R2"][0], "partial")
        self.assertEqual(rep["R3"][0], "partial")
        self.assertEqual(probs, [])

    def test_needs_owner_waits_for_its_follow_up(self):
        res = {"summary": "import pipeline ready", "requirements": {
            "R1": {"state": "needs_owner", "evidence": "A.cs:1", "need": "need art: final guard sheet 5a_guards.png",
                   "why": "no image model in this session"},
            "R2": {"state": "needs_owner", "why": "the art is missing"},
            "R3": {"state": "needs_owner", "why": "interim icons wired; need localize: wall_title = Wall / Tường; then done"}}}
        rep, probs = cs.requirement_report(self.repo, self.task, res, {}, [])
        self.assertEqual(rep["R1"], ("blocked", "A.cs:1", "need art: final guard sheet 5a_guards.png"))
        self.assertEqual(rep["R2"][0], "partial")           # no `need <kind>:` line -> an ordinary partial
        self.assertIn("needs_owner without", rep["R2"][2])
        self.assertEqual(rep["R3"][:1] + rep["R3"][2:], ("blocked", "need localize: wall_title = Wall / Tường"))
        self.assertEqual(probs, [])
        # the controller: owner item + follow-up, not planned again; closing the follow-up sends it to the adopt check
        led = {"reqs": {t: {"id": t, "tag": t, "class": L.BUILD, "kind": "rule", "status": "planned", "file": "a.md",
                            "pos": i, "text": t, "weight": 1.0} for i, t in enumerate(("R1", "R2", "R3"))},
               "adopt_p20": "x"}
        git(self.root, "init", "-q")
        cs.save_ledger(self.repo, led)

        class Ctl:
            repo = self.repo

            def conf(self):
                return {"enabled": True, "maxCycles": 3}
        line = cs.Controller.apply_task_ledger(Ctl(), self.task, rep, res)
        self.assertIn("2 waiting for a follow-up", line)
        self.assertIn("2 follow-up(s)", line)
        led = cs.load_ledger(self.repo)
        self.assertEqual([led["reqs"][t]["status"] for t in ("R1", "R2", "R3")],
                         ["awaiting_owner", "partial", "awaiting_owner"])
        self.assertEqual(led["reqs"]["R1"]["blocked_on"], "need art: final guard sheet 5a_guards.png")
        self.assertEqual([q["tag"] for q in cs.open_reqs(led)], ["R2"])
        self.assertEqual(L.outcome(led)[0], None)            # R2 is still work
        led["reqs"]["R2"]["status"] = "verified"
        self.assertEqual(L.outcome(led)[0], L.OUTCOME_OWNER)
        self.assertEqual(cs.release_blocked(led), 0)         # both follow-ups still open
        next(f for f in led["followups"] if "need art" in f["text"])["status"] = "closed"
        self.assertEqual(cs.release_blocked(led), 1)
        q = led["reqs"]["R1"]
        self.assertEqual((q["status"], q["conform"], q["partial_count"]), ("partial", "adopt", 0))
        self.assertNotIn("blocked_on", q)
        self.assertNotIn("adopt_p20", led)
        self.assertEqual(cs.decide([], None, led, {"enabled": True, "maxCycles": 3})[0], "CONFORM")
        self.assertEqual(led["reqs"]["R3"]["status"], "awaiting_owner")

    def test_unreported_and_undeclared_deferral(self):
        rep, probs = cs.requirement_report(self.repo, self.task, {"summary": "ok"}, {}, [])
        self.assertTrue(all(v[0] == "partial" for v in rep.values()))
        self.assertTrue(any(p[0] == "REQS_UNREPORTED" for p in probs))
        res = {"summary": "the refund handler is a stub for now", "requirements": {
            t: {"state": "done", "evidence": "A.cs:1"} for t in ("R1", "R2", "R3")}}
        _, probs = cs.requirement_report(self.repo, self.task, res, {}, [])
        self.assertTrue(any(p[0] == "DEFERRAL_UNDECLARED" for p in probs))
        res["summary"] = "placeholder art for the icon (need art: wall icon)"
        _, probs = cs.requirement_report(self.repo, self.task, res, {}, [])
        self.assertEqual(probs, [])
        res["summary"] = "the Thai strings come in a later task (need localize: wall_title = Wall / Tường)"
        self.assertEqual(cs.requirement_report(self.repo, self.task, res, {}, [])[1], [])
        notes = "need localize: wall_title = Wall / Tường; need art: wall icon\nneed model: tower"
        self.assertEqual(cs.followups_of({"notes": notes}, "T001"),
                         ["need localize: wall_title = Wall / Tường", "need art: wall icon", "need model: tower"])


class WorkLeftOut(Tmp):
    """deferral_check on sentences sessions really wrote: 20 of 31 rejections were missing work, 11 were not."""

    def setUp(self):
        super().setUp()
        (self.root / "A.cs").write_text("line1\n", encoding="utf-8")
        self.repo = cs.Repo(self.root)
        self.task = {"id": "T054", "covers": ["R9d7fa1b8", "R0000000a"], "covers_data": [], "screen": "Splash/SplashScreen"}
        self.led = {"reqs": {t: {"tag": t, "text": x} for t, x in (
            ("R9d7fa1b8", "Shop price scales with price_per_item"), ("R0000000a", "Tickets refill at reset"))}}
        cs.save_tasks(self.repo, [self.task,
                                  {"id": "T057", "status": "pending", "depends_on": ["T054"], "screen": "Events/EventsScreen"},
                                  {"id": "T060", "status": "pending", "screen": "Profile/ProfileScreen"},
                                  {"id": "T010", "status": "done", "screen": "Shop/ShopScreen"}])

    def gates(self, text, claims=(), partial=(), asked=False):
        res = {"summary": "built", "notes": text, "out_of_scope": list(claims), "requirements": {
            t: {"state": "partial" if t in partial else "done", "evidence": "A.cs:1"} for t in self.task["covers"]}}
        _, probs = cs.requirement_report(self.repo, dict(self.task, **({"deferral_asked": True} if asked else {})), res,
                                         self.led, [])
        return [p[1] for p in probs if p[0] == "DEFERRAL_UNDECLARED"]

    def claim(self, item, owner="none", why="no req of this task asks for it"):
        return {"item": item, "owner": owner, "why": why}

    def test_another_tasks_work_is_no_deferral(self):
        for text in ("There is no Events hub screen yet (Events/EventsScreen is a later task): Open() is the entry it calls.",
                     "The avatar tap opens SCR_ACHIEVEMENTS (SCR_PROFILE not built yet).", "The hub is not wired yet, T057 does it."):
            self.assertEqual(self.gates(text), [], text)

    def test_missing_work_is_still_rejected(self):
        for text in ("Swipe to close and the win haptic not built.", "Loading state not built.",
                     "SCR_SHOP not wired yet.",                                        # T010 is done: nobody else builds it
                     "The SplashScreen fade is not built yet.", "EventsScreenHelper is not wired yet."):
            self.assertEqual(len(self.gates(text)), 1, text)
        self.assertEqual(self.gates("Swipe to close not built.", partial=["R0000000a"]), [])  # the report declares it

    def test_a_declared_item_covers_its_sentence_only(self):
        c = self.claim("Combo bonus counter", why="outside this task's reqs")
        self.assertEqual(self.gates("Combo 'bonus x1.5' counter was not built.", [c]), [])
        left = self.gates("Combo 'bonus x1.5' counter was not built. Swipe to close not built.", [c])
        self.assertEqual(len(left), 1)
        self.assertNotIn("Combo", left[0])
        self.assertEqual(self.gates("", [self.claim("Events hub screen", "T057", "its own task")]), [])

    def test_own_work_cannot_be_declared_away(self):
        for c, part in ((self.claim("weekly recalibration of price_per_item"), "`price_per_item` of [R9d7fa1b8]"),
                        (self.claim("ticket refill", why="R0000000a comes later"), "[R0000000a]"),
                        (self.claim("shop entry", "T010"), "T010 is done"),
                        (self.claim("x", "T054"), "not another task"), (self.claim("x", "T999"), "not another task"),
                        (self.claim("hub", owner=""), "`owner`"), ("just text", "`owner`")):
            got = self.gates("", [c])
            self.assertEqual(len(got), 1, c)
            self.assertIn(part, got[0])

    def test_asked_once_then_left_to_conformance(self):
        text = "Swipe to close not built."
        self.assertEqual(self.gates(text, asked=True), [])
        rep = {t: ("built", "A.cs:1", "") for t in self.task["covers"]}
        doubt = cs.deferral_doubts(self.repo, self.task, cs.load_tasks(self.repo), {"notes": text}, rep, self.led)
        self.assertIn("Swipe to close", doubt)
        q = dict(self.led["reqs"]["R0000000a"], kind="rule", file="GDD/a.md", field="f", pos=1, priority="core", weight=1,
                 source="entry", entry="x", status="built", p20_cause=f'the session that built it wrote: "{doubt}"')
        q["class"] = L.BUILD
        shutil.copytree(SCRIPTS.parent / "skills" / "campaign-simple", self.root / ".claude" / "skills" / "campaign-simple")
        prompt = cs.build_conform_prompt(self.repo, cs.DEFAULTS, [q], "incremental", self.root / "o.json", self.led, [], None)
        self.assertIn("Swipe to close", prompt)

    def test_odd_results_never_crash(self):
        for bad in (None, "x", 3, [None, 3, {}, {"item": None}]):
            self.assertIsInstance(cs.scope_claims({"out_of_scope": bad}), list)
        rep = {"R0000000a": ("built", "A.cs:1", "")}
        task = dict(self.task, mockup={"spec": "missing.json"})
        self.assertEqual(cs.deferral_check(self.repo, task, [], {"notes": None}, rep, None), ([], []))


class DecideLedger(Tmp):
    def setUp(self):
        super().setUp()
        write_gdd(self.root)
        self.led = L.merge(None, self.extract(), cfg_with())

    def all_to(self, state):
        for q in L.contract_reqs(self.led):
            if q["status"] == "pending":
                q["status"] = state

    def test_steps(self):
        conf = {"enabled": True, "maxCycles": 3}
        self.assertEqual(cs.decide([], None, self.led, conf)[0], "PLAN")
        self.all_to("verified")
        q = next(q for q in L.contract_reqs(self.led) if q["kind"] == "rule")
        q.update(status="built", conform="due")
        self.assertEqual(cs.decide([], None, self.led, conf)[0], "CONFORM")
        q.update(status="verified")
        q.pop("conform")
        self.assertEqual(cs.decide([], None, self.led, conf)[0], "CONFORM")  # final pass first
        self.led["final_clean"] = cs.ledger_signature(self.led)
        kind, _, reason = cs.decide([], None, self.led, conf)
        self.assertEqual((kind, reason.split(":")[0]), ("DONE", "DONE"))
        q["status"] = "awaiting_owner"
        self.led["final_clean"] = cs.ledger_signature(self.led)
        kind, _, reason = cs.decide([], None, self.led, conf)
        self.assertTrue(reason.startswith("DONE_WITH_OWNER_ITEMS"), reason)
        self.led["final_clean"] = ""
        self.led["final_cycles"] = 3
        self.assertEqual(cs.decide([], None, self.led, conf)[0], "STUCK")

    def test_stubborn_req_is_set_aside_until_nothing_else_is_left(self):
        conf = {"enabled": True, "maxCycles": 3}
        rules = [q for q in L.contract_reqs(self.led) if q["kind"] == "rule"]
        stub, other = rules[0], rules[1]
        self.all_to("verified")
        stub.update(status="partial", partial_count=cs.PARTIAL_LIMIT, cause="final art not generated")
        other.update(status="pending")
        kind, _, reason = cs.decide([], None, self.led, conf)
        self.assertEqual(kind, "PLAN")                       # was STUCK: one req held every other req up
        self.assertIn("1 req(s) open", reason)
        self.assertIn(f"1 set aside after {cs.PARTIAL_LIMIT} tries", reason)
        other.update(status="verified")
        kind, _, reason = cs.decide([], None, self.led, conf)
        self.assertEqual(kind, "STUCK")
        self.assertIn(f"still partial after {cs.PARTIAL_LIMIT} tries", reason)
        self.assertIn(stub["tag"], reason)
        stub.update(partial_count=cs.PARTIAL_LIMIT - 1)
        self.assertEqual(cs.decide([], None, self.led, conf)[0], "PLAN")

    def test_tasks_first(self):
        tasks = [{"id": "T001", "status": "pending", "depends_on": []}]
        self.assertEqual(cs.decide(tasks, None, self.led)[0], "EXECUTE")


class ConformanceGate(Tmp):
    def test_batches_and_output(self):
        reqs = [{"tag": f"R{i}", "entry": "a" if i < 4 else "b", "file": "x"} for i in range(7)]
        batches = cs.conform_batches(reqs, 5)
        self.assertEqual([len(b) for b in batches], [5, 2])
        (self.root / "A.cs").write_text("x\n", encoding="utf-8")
        repo = cs.Repo(self.root)
        errs = cs.validate_conform(repo, {"results": {"R1": {"state": "verified", "evidence": "A.cs:5"},
                                                      "R9": {"state": "partial", "cause": "x"}}}, ["R1", "R2"], "final")
        self.assertTrue(any("R1.evidence" in e for e in errs))
        self.assertTrue(any("R2: missing" in e for e in errs))
        self.assertTrue(any("R9: not in this batch" in e for e in errs))
        self.assertEqual(cs.validate_conform(repo, {"results": {"R1": {"state": "verified", "evidence": "A.cs:1"}},
                                                    "undeclared_deviations": []}, ["R1"], "final"), [])


class GitPieces(Tmp):
    def setUp(self):
        super().setUp()
        if not shutil.which("git"):
            self.skipTest("git missing")
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "t@t")
        git(self.root, "config", "user.name", "t")
        (self.root / ".claude").mkdir()
        (self.root / ".claude" / "x.md").write_text("a", encoding="utf-8")
        for name in ("keep.txt", "pre.txt", "both.txt", "gone.txt"):
            (self.root / name).write_text("base", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "base")
        self.repo = cs.Repo(self.root)

    def test_scoped_commit(self):
        (self.root / "pre.txt").write_text("owner edit", encoding="utf-8")
        (self.root / "both.txt").write_text("owner edit", encoding="utf-8")
        pre = cs.dirty_snapshot(self.repo)
        (self.root / "both.txt").write_text("owner edit + task edit", encoding="utf-8")
        (self.root / "new.cs").write_text("task", encoding="utf-8")
        (self.root / "gone.txt").unlink()
        (self.root / ".claude" / "x.md").write_text("task edited the agent system", encoding="utf-8")
        scope = cs.task_scope(self.repo, pre)
        self.assertEqual(sorted(scope["paths"]), ["both.txt", "gone.txt", "new.cs"])
        self.assertEqual(scope["watch"], ["both.txt"])
        self.assertEqual(scope["untouched"], ["pre.txt"])
        self.assertEqual(scope["meta"], [".claude/x.md"])
        staged = sorted(cs.stage_paths(self.repo, scope["paths"]))
        self.assertEqual(staged, [("A", "new.cs"), ("D", "gone.txt"), ("M", "both.txt")])
        cs.revert_paths(self.repo, ["new.cs", "gone.txt"])
        self.assertFalse((self.root / "new.cs").exists())
        self.assertTrue((self.root / "gone.txt").exists())
        self.assertEqual((self.root / "pre.txt").read_text(encoding="utf-8"), "owner edit")

    def test_global_ids_and_same_id_lock(self):
        t = self.root / "Assets/_Project/Tests/EditMode"
        t.mkdir(parents=True)
        (t / "T001_OldTests.cs").write_text("old", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "+ Feat: T001 Horde assembly")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "+ UI: T038 Horde build card")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "+ Feat: add T900 notes by hand")  # not a task id
        self.assertEqual(cs.first_task_number([], self.repo), 39)
        git(self.root, "commit", "-q", "--allow-empty", "-m", "CampaignSimple: T040 legacy form")
        self.assertEqual(cs.first_task_number([], self.repo), 41)
        self.assertEqual(cs.first_task_number([{"id": "T050"}], self.repo), 51)
        rel = "Assets/_Project/Tests/EditMode/T001_OldTests.cs"
        probs = cs.test_file_problems(self.repo, {"id": "T001", "title": "Campaign core", "tests": []}, [("M", rel)])
        self.assertTrue(any("earlier run" in p for p in probs), probs)
        probs = cs.test_file_problems(self.repo, {"id": "T001", "title": "Horde assembly", "tests": []}, [("M", rel)])
        self.assertEqual(probs, [])
        probs = cs.test_file_problems(self.repo, {"id": "T039", "title": "x", "tests": []}, [("M", rel)])
        self.assertTrue(any("tests of T001" in p for p in probs))

    def test_spec_boolean_literal_matches_the_csharp_spelling(self):
        t = self.root / "Assets/_Project/Tests/EditMode"
        t.mkdir(parents=True)
        rel = "Assets/_Project/Tests/EditMode/T105_ArtTests.cs"
        task = {"id": "T105", "title": "Art queue", "tests": [
            {"call": 'Importer.RequestOf("5a.png").Transparent', "expect": "True"},
            {"call": "Importer.IsOpaque(Target.Fg)", "expect": "False"},
            {"call": "Importer.Count()", "expect": "9"}]}
        body = ('Assert.AreEqual(true, Importer.RequestOf("5a.png").Transparent);\n'
                "Assert.IsFalse(Importer.IsOpaque(Target.Fg));\nAssert.AreEqual(9, Importer.Count());\n")
        (self.root / rel).write_text(body, encoding="utf-8")
        self.assertEqual(cs.test_file_problems(self.repo, task, [("A", rel)]), [])
        (self.root / rel).write_text(body.replace("true, ", "1 == 1, "), encoding="utf-8")
        probs = cs.test_file_problems(self.repo, task, [("A", rel)])
        self.assertTrue(any("Transparent` == `True`" in p for p in probs), probs)
        self.assertFalse(any("IsOpaque" in p for p in probs), probs)
        for text, lit, ok in (("Assert.IsTrue(x)", "True", True), ("Assert.That(x, Is.True)", "True", True),
                              ("Assert.AreEqual(true, x)", "True", True), ("var construe = 1;", "True", False),
                              ("Assert.AreEqual(false, x)", "False", True), ("Assert.AreEqual(63, x)", "63", True),
                              ("Assert.AreEqual(6, x)", "63", False), ('Assert.AreEqual("True", x)', "'True'", True)):
            self.assertEqual(cs.literal_in(text, lit), ok, (text, lit))


class ExecPrompt(Tmp):
    def test_reqs_verbatim_and_data_cap(self):
        e = feature_entry()
        e["config"]["params"] = [{"key": f"param{i}", "type": "int", "default": i,
                                  "description": "d" * 280, "ref": "BIBLE.md §2"} for i in range(30)]
        write_gdd(self.root, [e, profile_entry()])
        led = L.merge(None, self.extract(), cfg_with())
        claim = next(q for q in led["reqs"].values() if q["field"] == "rules.claims")
        data = [q["tag"] for q in led["reqs"].values() if q["kind"] == "param"]
        task = {"id": "T001", "covers": [claim["tag"]], "covers_data": data}
        lines = cs.exec_requirements(cs.Repo(self.root), cfg_with(), task, led)
        text = "\n".join(lines)
        self.assertIn(claim["text"], text)
        shown = sum(len(l) for l in lines if l.startswith("- [") and "read it in" not in l and "(param" in l)
        self.assertLessEqual(shown, 6000 + 400)
        self.assertTrue(any("read it in `GDD/entries/game.wall.json`" in l for l in lines))


class Report(Tmp):
    def test_coverage_report(self):
        write_gdd(self.root)
        led = L.merge(None, self.extract(), cfg_with())
        q = next(q for q in L.contract_reqs(led) if q["kind"] == "rule")
        q.update(status="external_dependency", owner_input="the server URL")
        led["followups"] = [{"n": 1, "task": "T001", "text": "need art: wall icon", "status": "open"}]
        text = L.render_coverage(led, {"at": "now", "round": 1})
        self.assertIn("## By source", text)
        self.assertIn("the server URL", text)
        self.assertIn("need art: wall icon", text)
        self.assertIn("GDD/gdd.json", text)
        comp = L.compact_reqs(led)
        self.assertTrue(all("text" not in r for r in comp["reqs"]))


# --------------------------------------------------------------------------- end to end
FAKE = r'''
import json, os, re, sys
from pathlib import Path
prompt = sys.stdin.buffer.read().decode("utf-8")  # the controller writes UTF-8 (Windows: not the locale)
root = Path.cwd()
scn_path = Path(os.environ["FAKE_SCENARIO"])
scn = json.loads(scn_path.read_text(encoding="utf-8"))
calls_path = scn_path.with_name("calls.json")
calls = json.loads(calls_path.read_text(encoding="utf-8")) if calls_path.exists() else []
calls.append(prompt.splitlines()[0])
calls_path.write_text(json.dumps(calls), encoding="utf-8")
state = Path(os.environ["CAMPAIGN_STATE_DIR"])
ledger = json.loads((state / "ledger.json").read_text(encoding="utf-8"))
tagged = {q["tag"]: q for q in ledger["reqs"].values()}
DATA = ("param", "table", "chart", "csv", "row", "datafile")

def emit(o):
    print(json.dumps(o), flush=True)

def done(text):
    emit({"type": "result", "subtype": "success", "is_error": False, "result": text, "total_cost_usd": 0.01,
          "usage": {"input_tokens": 10, "output_tokens": 10}})
    sys.exit(0)

def out_path():
    return root / re.search(r"- output file: `([^`]+)`", prompt).group(1)

emit({"type": "system", "subtype": "init", "session_id": "fake", "model": "fake"})
head = prompt.splitlines()[0]
flags_path = scn_path.with_name("flags.json")
flags = json.loads(flags_path.read_text(encoding="utf-8")) if flags_path.exists() else {}

def once(name):
    if scn.get(name) and not flags.get(name):
        flags[name] = True
        flags_path.write_text(json.dumps(flags), encoding="utf-8")
        return True
    return False
if "PLANNER" in head:
    first = int(re.search(r"first task id of this round: T(\d+)", prompt).group(1))
    body = prompt.split("## SLICE", 1)[1].split("### Your previous", 1)[0]
    tags = list(dict.fromkeys(re.findall(r"^- \[(R[0-9a-f]+)\]", body, re.M)))
    build = [t for t in tags if tagged[t]["kind"] not in DATA]
    data = [t for t in tags if tagged[t]["kind"] in DATA]
    tasks, cur, w = [], [], 0.0
    for t in build:
        wt = float(tagged[t].get("weight") or 0.5)
        if cur and (w + wt > 12 or len(cur) >= 10):
            tasks.append(cur)
            cur, w = [], 0.0
        cur.append(t)
        w += wt
    if cur or data:
        tasks.append(cur)
    out = []
    for i, group in enumerate(tasks):
        bad = once("plan_bad_once")
        crit = [(f"{tagged[t]['text']}" if bad else f"[{t}] {tagged[t]['text']}") for t in group] or ["data is imported"]
        crit += ["it compiles"] if len(crit) < 2 else []
        out.append({"id": f"T{first + i:03d}", "title": f"Build part {i + 1}", "tier": "M", "workflow": "none",
                    "goal": "Build these GDD requirements in Assets/_Project/Features/Gen.", "context": [],
                    "criteria": crit, "depends_on": [], "covers": group, "covers_data": data if i == 0 else []})
        if scn.get("new_ui") and i == 0:
            out[-1].update(workflow="new-ui", screen="Gen/GenScreen", branch="Popup")
    out_path().parent.mkdir(parents=True, exist_ok=True)
    out_path().write_text(json.dumps({"notes": ["Gen code lives in Assets/_Project/Features/Gen"], "tasks": out,
                                      "resolutions": {}}), encoding="utf-8")
    done("planned\nCAMPAIGN_SIMPLE_PLAN_RESULT: status=planned tasks=%d covered=%d resolved=0" % (len(out), len(build)))
if "MOCKUP DRAFTER" in head:
    done("CAMPAIGN_SIMPLE_MOCKUP_RESULT: " + json.dumps({"status": "error", "notes": "fake drafter"}))
if "EXECUTOR" in head:
    tid = re.search(r"^## TASK (T\d+)", prompt, re.M).group(1)
    if scn.get("exec_block_always"):
        gen = root / "Assets" / "_Project" / "Features" / "Gen" / f"{tid}.cs"
        gen.parent.mkdir(parents=True, exist_ok=True)
        gen.write_text("// half done\n", encoding="utf-8")
        done("CAMPAIGN_SIMPLE_RESULT: " + json.dumps({"status": "blocked", "reason": "cannot build it"}))
    sect = prompt.split("## GDD requirements this task builds", 1)[1]
    tags = list(dict.fromkeys(re.findall(r"^- \[(R[0-9a-f]+)\]", sect, re.M)))
    pdone_path = scn_path.with_name("partial_done.json")
    pdone = json.loads(pdone_path.read_text(encoding="utf-8")) if pdone_path.exists() else []
    partial = [p for p in scn.get("partial_once", []) if p not in pdone]
    gen = root / "Assets" / "_Project" / "Features" / "Gen" / f"{tid}.cs"
    gen.parent.mkdir(parents=True, exist_ok=True)
    lines, reqs = ["// generated"], {}
    for t in tags:
        q = tagged[t]
        hit = next((p for p in partial if q["text"].startswith(p)), None)
        if hit:
            reqs[t] = {"state": "partial", "evidence": "", "why": "half of it"}
            pdone.append(hit)
            pdone_path.write_text(json.dumps(pdone), encoding="utf-8")
            continue
        text = q["text"].replace("\n", " ")
        if q["kind"] == "analytics":
            lines.append('var e = "%s"; // %s' % (re.match(r"[A-Za-z0-9_]+", text).group(0), text))
        else:
            lines.append("// [%s] %s" % (t, text))
        reqs[t] = {"state": "done", "evidence": "Assets/_Project/Features/Gen/%s.cs:%d" % (tid, len(lines))}
    gen.write_text("\n".join(lines) + "\n", encoding="utf-8")
    emit({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "c1",
          "name": "mcp__unity__unity_get_compilation_errors", "input": {"severity": "error"}}]}})
    emit({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "c1",
          "content": '{"errorCount": 0, "errors": []}'}]}})
    res = {"status": "done", "summary": "built " + tid, "files": [str(gen.relative_to(root))], "notes": "",
           "requirements": {} if once("exec_no_reqs_once") else reqs}
    done("CAMPAIGN_SIMPLE_RESULT: " + json.dumps(res))
if "CONFORMANCE" in head:
    body = prompt.split("### Reqs", 1)[1]
    tags = list(dict.fromkeys(re.findall(r"^- \[(R[0-9a-f]+)\]", body, re.M)))
    adopt = "- mode: adopt" in prompt
    results = {}
    files = [p for p in (root / "Assets").rglob("*.cs")] if (root / "Assets").exists() else []
    for t in tags:
        q = tagged[t]
        hit = None
        for f in files:
            rows = f.read_text(encoding="utf-8").splitlines()
            for i, row in enumerate(rows, 1):
                if ("[%s]" % t) in row or (q["text"][:30] and q["text"][:30] in row):
                    hit = "%s:%d" % (f.relative_to(root).as_posix(), i)
                    break
            if hit:
                break
        cp = next((p for p in scn.get("conform_partial_once", []) if q["text"].startswith(p)
                   and not flags.get("cp:" + p)), None)
        if cp and not adopt:
            flags["cp:" + cp] = True
            flags_path.write_text(json.dumps(flags), encoding="utf-8")
            results[t] = {"state": "partial", "evidence": "", "cause": "the value differs from the GDD"}
        elif q["class"] == "constraint":
            results[t] = {"state": "verified", "evidence": files[0].relative_to(root).as_posix() + ":1", "cause": ""}
        elif hit:
            results[t] = {"state": "verified", "evidence": hit, "cause": ""}
        else:
            results[t] = {"state": "pending" if adopt else "partial", "evidence": "", "cause": "not found"}
    out_path().parent.mkdir(parents=True, exist_ok=True)
    out_path().write_text(json.dumps({"results": results, "undeclared_deviations": []}), encoding="utf-8")
    done("CAMPAIGN_SIMPLE_CONFORM_RESULT: judged=%d" % len(results))
done("unknown prompt")
'''


class EndToEnd(unittest.TestCase):
    """The real controller (campaign-simple.py run) with a fake claude: plan -> execute -> conform -> done."""

    def setUp(self):
        if not shutil.which("git"):
            self.skipTest("git missing")
        self.tmp = Path(tempfile.mkdtemp(prefix="cs-e2e-"))
        self.root = self.tmp / "proj"
        sd = self.root / ".claude" / "scripts"
        sd.mkdir(parents=True)
        for name in ("campaign.py", "campaign-simple.py", "campaign_simple_ledger.py"):
            shutil.copy2(SCRIPTS / name, sd / name)
        shutil.copytree(SCRIPTS.parent / "skills" / "campaign-simple", self.root / ".claude" / "skills" / "campaign-simple")
        (self.root / ".claude" / "project-profile.json").write_text(json.dumps({"sourceRoot": "Assets/_Project"}),
                                                                    encoding="utf-8")
        (self.root / ".claude" / "project").mkdir(parents=True)
        (self.root / ".claude" / "project" / "campaign-simple.json").write_text(json.dumps(
            {"notify": False, "push": False, "leanContext": False}), encoding="utf-8")
        e = feature_entry(n_claims=2)
        e["config"]["tables"] = []
        e["contract"]["events"] = {"emits": [], "listens": []}
        e["contract"]["uiSlots"] = []
        e["persistence"]["fields"] = []
        e["flow"]["resetCycle"] = ""
        write_gdd(self.root, [e], bible="# Bible\n\n## 2. Wall\n\n- Claim 0: the wall regains 10 hp per second "
                                        "while the prep timer runs\n")
        shutil.rmtree(self.root / "GDD" / "data")
        # what a real project ignores (DefaultSetup/.gitignore): logs + the bytecode campaign-simple.py leaves on import
        (self.root / ".gitignore").write_text("logs/\n/.claude/scripts/__pycache__/\n", encoding="utf-8")
        self.fake = self.tmp / "fake.py"
        self.fake.write_text(FAKE, encoding="utf-8")
        self.scn = self.tmp / "scenario.json"
        self.scn.write_text("{}", encoding="utf-8")
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "t@t")
        git(self.root, "config", "user.name", "t")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "init")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cs(self, *args, expect=0):
        env = dict(os.environ, CAMPAIGN_SIMPLE_CLAUDE_CMD=json.dumps([PY, str(self.fake)]), FAKE_SCENARIO=str(self.scn),
                   CAMPAIGN_SLEEP_SCALE="0", CAMPAIGN_NO_NOTIFY="1", CAMPAIGN_NO_TERMINAL="1")
        env.pop("CAMPAIGN_CLAUDE_CMD", None)
        r = subprocess.run([PY, str(self.root / ".claude" / "scripts" / "campaign-simple.py"), "--repo", str(self.root),
                            *args], cwd=str(self.root), capture_output=True, text=True, timeout=600, env=env)
        self.assertEqual(r.returncode, expect, f"exit {r.returncode}\n{r.stdout[-5000:]}\n{r.stderr[-3000:]}")
        return r

    def state_dir(self):
        common = git(self.root, "rev-parse", "--git-common-dir").stdout.strip()
        return (self.root / common).resolve() / "campaign-simple"

    def ledger(self):
        return json.loads((self.state_dir() / "ledger.json").read_text(encoding="utf-8"))

    def calls(self):
        p = self.tmp / "calls.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []

    def test_full_run_reaches_done(self):
        r = self.run_cs("extract", "--dry-run")
        self.assertIn("every field and file is classified", r.stdout)
        self.run_cs("run")
        led = self.ledger()
        res, work = L.outcome(led)
        self.assertEqual(res, L.OUTCOME_DONE, [q["tag"] + " " + q["status"] for q in work])
        log = git(self.root, "log", "--format=%s").stdout
        self.assertIn("+ Feat: T001 ", log)
        self.assertTrue(log.splitlines()[0].startswith("* AI: campaign-simple ledger "), log)
        self.assertNotIn("CampaignSimple:", log)
        self.assertTrue((self.root / "CampaignSimple" / "GDD-Coverage.md").exists())
        self.assertIn("outcome: **DONE**", (self.root / "CampaignSimple" / "GDD-Coverage.md").read_text(encoding="utf-8"))
        kinds = [c.split("—")[-1].strip() for c in self.calls()]
        self.assertEqual(kinds[0], "PLANNER")
        self.assertIn("EXECUTOR", kinds)
        self.assertIn("CONFORMANCE (read-only judge)", kinds)
        self.assertEqual(git(self.root, "status", "--porcelain").stdout.strip(), "")
        st = json.loads((self.state_dir() / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(st["status"], "done")
        r = self.run_cs("start")
        self.assertIn("nothing to do", r.stdout)

    def test_a_partial_req_is_planned_again(self):
        self.scn.write_text(json.dumps({"partial_once": ["Claim 1:"]}), encoding="utf-8")
        self.run_cs("run")
        led = self.ledger()
        claim1 = next(q for q in led["reqs"].values() if q["text"].startswith("Claim 1:"))
        self.assertEqual(claim1["status"], "verified")
        self.assertEqual(len(claim1["tasks"]), 2)
        tasks = json.loads((self.state_dir() / "tasks.json").read_text(encoding="utf-8"))["tasks"]
        self.assertEqual(sum(1 for c in self.calls() if "PLANNER" in c), 2)
        self.assertIn(claim1["tag"], tasks[-1]["covers"])
        self.assertEqual(L.outcome(led)[0], L.OUTCOME_DONE)

    def test_adopt_checks_the_existing_code_first(self):
        gen = self.root / "Assets" / "_Project" / "Features" / "Old" / "Old.cs"
        gen.parent.mkdir(parents=True)
        e = json.loads((self.root / "GDD" / "entries" / "game.wall.json").read_text(encoding="utf-8"))
        gen.write_text("// " + e["rules"]["claims"][0]["text"] + "\n", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "CampaignSimple: T001 Old wall")
        sd = self.state_dir()
        sd.mkdir(parents=True, exist_ok=True)
        (sd / "tasks.json").write_text(json.dumps({"version": 1, "tasks": [
            {"id": "T001", "title": "Old wall", "status": "done", "sections": ["S01"]}]}), encoding="utf-8")
        (sd / "plan.json").write_text(json.dumps({"notes": [], "sections": [], "rounds": 1}), encoding="utf-8")
        self.run_cs("run")
        calls = self.calls()
        self.assertIn("CONFORMANCE", calls[0])
        led = self.ledger()
        self.assertTrue(led.get("adopted"))
        claim0 = next(q for q in led["reqs"].values() if q["text"] == e["rules"]["claims"][0]["text"])
        self.assertNotIn("T002", claim0.get("tasks") or [])
        tasks = json.loads((sd / "tasks.json").read_text(encoding="utf-8"))["tasks"]
        self.assertEqual(tasks[1]["id"], "T002")
        self.assertNotIn(claim0["tag"], tasks[1]["covers"])
        self.assertEqual(L.outcome(led)[0], L.OUTCOME_DONE)


class EndToEndRecovery(EndToEnd):
    """Retries, parking, owner items and conformance gaps through the real controller."""

    def test_full_run_reaches_done(self):  # covered by EndToEnd
        pass

    def test_a_partial_req_is_planned_again(self):
        pass

    def test_adopt_checks_the_existing_code_first(self):
        pass

    def history(self):
        return [h["kind"] for h in json.loads((self.state_dir() / "state.json").read_text(encoding="utf-8"))["history"]]

    def test_rejected_plan_and_unreported_reqs_recover(self):
        self.scn.write_text(json.dumps({"plan_bad_once": True, "exec_no_reqs_once": True}), encoding="utf-8")
        self.run_cs("run")
        h = self.history()
        self.assertIn("PLAN_RETRY", h)
        self.assertIn("RETRY", h)
        self.assertEqual(L.outcome(self.ledger())[0], L.OUTCOME_DONE)

    def test_a_task_that_never_works_ends_as_an_owner_item_not_stuck(self):
        self.scn.write_text(json.dumps({"exec_block_always": True}), encoding="utf-8")
        (self.root / "owner-notes.txt").write_text("mine", encoding="utf-8")
        self.run_cs("run")
        h = self.history()
        for kind in ("PARKED", "HEAL", "SUPERSEDED", "SET_ASIDE", "DONE"):
            self.assertIn(kind, h)
        self.assertEqual(L.outcome(self.ledger())[0], L.OUTCOME_OWNER)
        self.assertEqual(git(self.root, "status", "--porcelain").stdout.strip(), "?? owner-notes.txt")

    def test_parked_task_keeps_files_dirty_before_it(self):
        self.scn.write_text(json.dumps({"exec_block_always": True}), encoding="utf-8")
        cfg_path = self.root / ".claude" / "project" / "campaign-simple.json"
        cfg_path.write_text(json.dumps(dict(json.loads(cfg_path.read_text(encoding="utf-8")), heal={"enabled": False})),
                            encoding="utf-8")
        (self.root / "owner-notes.txt").write_text("mine", encoding="utf-8")
        self.run_cs("run", expect=3)
        self.assertTrue((self.root / "owner-notes.txt").exists())
        self.assertFalse((self.root / "Assets" / "_Project" / "Features" / "Gen" / "T001.cs").exists())
        self.assertTrue(git(self.root, "rev-parse", "--verify", "-q", "refs/campaign-simple/parked/T001").stdout.strip())
        st = json.loads((self.state_dir() / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(st["status"], "stuck")
        self.assertNotIn("+ Feat: T001", git(self.root, "log", "--format=%s").stdout)

    def test_owner_scope_ends_with_owner_items(self):
        cfg_path = self.root / ".claude" / "project" / "campaign-simple.json"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg["ledger"] = {"include": ["core", "telemetry"]}
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        git(self.root, "commit", "-qam", "config")
        self.run_cs("run")
        led = self.ledger()
        self.assertEqual(L.outcome(led)[0], L.OUTCOME_OWNER)
        self.assertTrue(all(q["status"] == "owner_deferred" for q in led["reqs"].values() if q["kind"] == "feel"))
        st = json.loads((self.state_dir() / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(st["status"], "done_with_owner_items")
        self.assertIn("Deferred by `ledger.include`", (self.root / "CampaignSimple" / "GDD-Coverage.md").read_text(encoding="utf-8"))

    def test_conformance_gap_is_planned_again(self):
        self.scn.write_text(json.dumps({"conform_partial_once": ["Claim 0:"]}), encoding="utf-8")
        self.run_cs("run")
        led = self.ledger()
        c0 = next(q for q in led["reqs"].values() if q["text"].startswith("Claim 0:") and q["source"] == "entry")
        self.assertEqual(c0["status"], "verified")
        self.assertEqual(len(c0["tasks"]), 2)
        self.assertEqual(L.outcome(led)[0], L.OUTCOME_DONE)

    def test_new_ui_mockup_that_never_approves_is_skipped_not_parked(self):
        self.scn.write_text(json.dumps({"new_ui": True}), encoding="utf-8")
        self.run_cs("run")
        tasks = json.loads((self.state_dir() / "tasks.json").read_text(encoding="utf-8"))["tasks"]
        self.assertEqual(tasks[0]["workflow"], "new-ui")
        self.assertEqual(tasks[0]["mockup"]["status"], "skipped")
        self.assertEqual(tasks[0]["mockup"]["attempts"], 2)
        self.assertEqual(tasks[0]["status"], "done")
        self.assertEqual(sum(1 for c in self.calls() if "MOCKUP" in c), 2)
        self.assertIn("+ UI: T001 ", git(self.root, "log", "--format=%s").stdout)
        self.assertEqual(L.outcome(self.ledger())[0], L.OUTCOME_DONE)

    def test_markdown_only_gdd(self):
        shutil.rmtree(self.root / "GDD")
        g = self.root / "GDD"
        (g / "01-core").mkdir(parents=True)
        (g / "README.md").write_text("# Game\n\nRead 01-core first.\n", encoding="utf-8")
        (g / "01-core" / "loop.md").write_text("# Core\n\n## Loop\n\n- A run lasts 3 min\n- Each kill gives 5 gold\n\n"
                                               "| Item | Cost |\n|---|---|\n| Sword | 40 gold |\n", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "md gdd")
        self.run_cs("run")
        self.assertEqual(L.outcome(self.ledger())[0], L.OUTCOME_DONE)


# --------------------------------------------------------------------------- EZG template specifics
class EzgSources(Tmp):
    def test_gdd_json_bundle_is_the_entry_source_when_there_are_no_entry_files(self):
        g = self.root / "GDD"
        g.mkdir()
        (g / "gdd.json").write_text(json.dumps([feature_entry(), profile_entry()]), encoding="utf-8")
        (g / "GDD.md").write_text("# Game GDD\n\n48 entries · generated from entries/*.json\n\n- Claim 0 render\n",
                                  encoding="utf-8")
        (g / "QUALITY.md").write_text("# Quality\n\n- 3 sentences cut by the purity check\n", encoding="utf-8")
        led = self.extract()
        self.assertEqual(led["errors"], [])
        self.assertEqual(led["sources"]["bundles"], 1)
        claims = [q for q in led["reqs"].values() if q["field"] == "rules.claims"]
        self.assertEqual(len(claims), 3)
        self.assertTrue(all(q["file"] == "GDD/gdd.json" and q["entry"] == "game.wall" for q in claims))
        excluded = {rel for rel, _ in led["excluded"]}
        self.assertNotIn("GDD/gdd.json", excluded)
        self.assertIn("GDD/GDD.md", excluded)       # a render of the bundle it came from
        self.assertIn("GDD/QUALITY.md", excluded)   # the export's quality report is not design input
        self.assertEqual(set(led["entries"]), {"game.wall", "game"})

    def test_a_dropped_bundle_element_is_caught(self):
        g = self.root / "GDD"
        g.mkdir()
        (g / "gdd.json").write_text(json.dumps([feature_entry(n_claims=5)]), encoding="utf-8")
        orig = L.extract_entry

        def lossy(root, rel, classes, errors, data=None):
            reqs, ctx, exp = orig(root, rel, classes, errors, data)
            return [q for q in reqs if q["field"] != "rules.edgeCases"], ctx, exp
        L.extract_entry = lossy
        try:
            errs = self.extract()["errors"]
        finally:
            L.extract_entry = orig
        self.assertTrue(any("dropped an element" in e and "gdd.json entry game.wall" in e for e in errs), errs)

    def test_entry_files_win_over_the_bundle(self):
        write_gdd(self.root)
        (self.root / "GDD" / "gdd.json").write_text(json.dumps([feature_entry(), profile_entry()]), encoding="utf-8")
        led = self.extract()
        self.assertFalse(any(q["file"] == "GDD/gdd.json" for q in led["reqs"].values()))
        self.assertIn("GDD/gdd.json", {rel for rel, _ in led["excluded"]})

    def test_a_render_is_read_when_it_is_the_only_copy(self):
        g = self.root / "GDD"
        g.mkdir()
        (g / "GDD.md").write_text("# Game GDD\n\nGenerated from entries/*.json by the exporter.\n\n"
                                  "## Loop\n\n- A run lasts 3 min\n", encoding="utf-8")
        led = self.extract()
        self.assertEqual(led["errors"], [])
        self.assertTrue(any("A run lasts 3 min" in q["text"] for q in led["reqs"].values()))

    def test_an_empty_gdd_stops_the_run(self):
        (self.root / "GDD" / "Audit").mkdir(parents=True)
        (self.root / "GDD" / "Audit" / "a.md").write_text("- finding\n", encoding="utf-8")
        errs = self.extract()["errors"]
        self.assertTrue(any("yields no requirement" in e for e in errs), errs)


class EzgProject(Tmp):
    def src(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def idx(self):
        return L.SourceIndex(self.root, "Assets/_Project", "Assets/_Project/Tests")

    def test_localization_data_per_language_folder(self):
        base = "Assets/_Project/Features/_Shared/Localize/LocalizationData"
        self.src(f"{base}/en/common.csv", "key~value\nui_play~Play now\nui_settings~Settings\n")
        self.src(f"{base}/vi/common.csv", "key~value\nui_play~Chơi ngay\nui_settings~Cài đặt\n")
        self.src(f"{base}/th/common.csv", "key~value\nui_play~Play now\nui_settings~Settings\n")
        header, rows = L.localization_table(self.idx())
        self.assertEqual(header, ["key", "en", "th", "vi"])
        self.assertIn(["common/ui_play", "Play now", "Play now", "Chơi ngay"], rows)
        q = {"tag": "R1", "kind": "rule", "class": "build", "numbers": [],
             "text": "Languages at launch: English, Vietnamese, Thai and Chinese; Korean later"}
        v, _, cause = L.check_req(q, self.idx(), {})
        self.assertEqual(v, "partial")
        self.assertIn("no localization column for chinese", cause)
        self.assertIn("thai 2/2 identical to English", cause)
        self.assertNotIn("korean", cause)
        self.src(f"{base}/zhcn/common.csv", "key~value\nui_play~现在玩\nui_settings~设置\n")
        self.assertNotIn("chinese", L.check_req(q, self.idx(), {})[2])

    def test_generic_player_data_counts_as_save_data_with_defaults(self):
        self.src("Assets/_Project/Features/Meta/Wall/Scripts/Data/PlayerWallData.cs",
                 "public class PlayerWallData : DataBase { public int WallLevel = 1; }\n")
        q = {"tag": "R1", "kind": "save_field", "class": "build", "numbers": [], "text": "key: wall.wallLevel; type: int"}
        self.assertEqual(L.check_req(q, self.idx(), {})[0], "model")  # no module owns it yet
        self.src("Assets/_Project/Features/Meta/Wall/Scripts/Data/PlayerWall.cs",
                 "public class PlayerWall : DataPlayerBaseGeneric<PlayerWallData> { }\n")
        v, ev, _ = L.check_req(q, self.idx(), {})
        self.assertEqual(v, "verified")
        self.assertTrue(ev.startswith("Assets/_Project/Features/Meta/Wall/Scripts/Data/PlayerWallData.cs:1"))

    def test_config_assets_in_the_feature_tree(self):
        self.src("Assets/_Project/Features/_Shared/Ads/Resources/AdsConfig.asset",
                 "MonoBehaviour:\n  m_Name: AdsConfig\n  maxAndroidInterstitialId: \n  debugAds: 1\n")
        self.src("Assets/_Project/Features/_Shared/Ads/AdsTuning.asset", "MonoBehaviour:\n  bannerId: \n")  # not Resources
        gaps = L.config_asset_gaps(self.root)
        self.assertEqual(gaps, ["Assets/_Project/Features/_Shared/Ads/Resources/AdsConfig.asset: maxAndroidInterstitialId"])

    def test_retire_scan_walks_the_domain_buckets(self):
        f = "Assets/_Project/Features"
        self.src(f"{f}/Meta/HomeScene/Scripts/Controller/HomeScreenController.cs", "public class HomeScreenController {}\n")
        self.src(f"{f}/Monetization/Shop/Scripts/Controller/ShopController.cs", "public class ShopController {}\n")
        self.src(f"{f}/_Shared/UI/UIManager.cs", "class UIManager { void A() { new HomeScreenController(); } }\n")
        self.src(f"{f}/Gameplay/Wall/Scripts/Controller/WallService.cs", "public static class WallService {}\n")
        out = L.retire_scan(self.root, f, {f"{f}/Gameplay/Wall/Scripts/Controller/WallService.cs"}, self.idx())
        self.assertEqual({r["folder"]: r["status"] for r in out},
                         {f"{f}/Meta/HomeScene": "reachable", f"{f}/Monetization/Shop": "dead"})


class EzgController(Tmp):
    def test_commit_formats(self):
        self.assertEqual(cs.commit_message({"id": "T012", "title": "Wall regen", "workflow": "none"}),
                         "+ Feat: T012 Wall regen")
        self.assertEqual(cs.report_commit_message("round 3"), "* AI: campaign-simple ledger round 3")
        for msg, tid in (("+ Feat: T012 Wall regen", "T012"), ("+ UI: T013 Shop", "T013"), ("+ Mon: T014 Gems", "T014"),
                         ("CampaignSimple: T015 legacy", "T015")):
            self.assertEqual(cs.COMMIT_ID_RE.match(msg).group(1), tid)
        for msg in ("* AI: campaign-simple ledger round 3", "+ Feat: add T900 notes", "# UI: T012 fix"):
            self.assertIsNone(cs.COMMIT_ID_RE.match(msg), msg)

    def test_art_style_hub_rides_in_the_task_commit(self):
        self.assertFalse(cs.is_meta(".claude/docs/ArtStyle.md"))
        self.assertFalse(cs.is_meta(".claude/docs/ArtStyle/screens/approved/home.png"))
        self.assertTrue(cs.is_meta(".claude/docs/PolishRules.md"))
        self.assertTrue(cs.is_meta(".claude/skills/x/SKILL.md"))
        self.assertTrue(cs.is_meta("CLAUDE_PROJECT.md"))

    def test_ezg_defaults(self):
        self.assertEqual(cs.DEFAULTS["conformance"]["model"], "opus")
        self.assertEqual(cs.DEFAULTS["mockup"]["model"], "opus")
        self.assertEqual(cs.BASE_TEMPLATES, ("screen_template",))
        for name in ("plan.md", "execute.md", "conform.md", "mockup.md"):
            body = (SCRIPTS.parent / "skills" / "campaign-simple" / "prompts" / name).read_text(encoding="utf-8")
            for bad in ("image-generation", "FeatureTemplate", "PackageTemplate", "EnumBase.Scenes",
                        "CampaignSimple: T", "1080×1920", "hub §8"):
                self.assertNotIn(bad, body, name)


SCREEN_GUID, BTN_GUID, SCROLL_GUID, PANEL_GUID, CLOSE_GUID = "a" * 32, "b" * 32, "c" * 32, "d" * 32, "e" * 32


class EzgMockup(Tmp):
    """The new-ui mockup step on the EZG kit: a screen_template Variant, kit templates by the kit's own path."""

    def setUp(self):
        super().setUp()
        self.repo = cs.Repo(self.root)
        kit = "Assets/_Project/Visual/ArtAsset/Shared/Resources/Prefabs/Templates"
        files = {"Popup_Template/screen_template": SCREEN_GUID, "Button_Template/button_template_CTA_txt": BTN_GUID,
                 "Templates/ScrollViewTemplate": SCROLL_GUID, "Frame_Template/panel_template": PANEL_GUID,
                 "Button_Template/button_close": CLOSE_GUID, "Text_Template/TapText_Template/Tap Variant": "f" * 32}
        templates = {}
        for rel, guid in files.items():
            meta = self.root / kit / f"{rel}.prefab.meta"
            meta.parent.mkdir(parents=True, exist_ok=True)
            meta.write_text(f"fileFormatVersion: 2\nguid: {guid}\n", encoding="utf-8")
            name = Path(rel).name.replace(" ", "_")
            templates[name] = {"path": f"{kit}/{rel}.prefab" if " " not in rel else f"{kit}/{Path(rel).parent}/Tap",
                               "prefab": Path(rel).name}
        templates["screen_template"]["nested"] = ["button_close", "popup_template", "text_title"]
        (self.root / ".claude" / "ui-kit").mkdir(parents=True)
        (self.root / ".claude" / "ui-kit" / "ui-kit.json").write_text(
            json.dumps({"_meta": {"source": kit}, "templates": templates}), encoding="utf-8")
        self.spec_rel = "TechSpec/Mockups/Shop/ShopScreen.ui-spec.json"
        self.spec = {"branch": "FullScreen", "contentRoot": "content",
                     "containers": [{"id": "top_view", "baseChrome": True, "parent": "root"},
                                    {"id": "botview", "baseChrome": True, "parent": "root"},
                                    {"id": "content", "parent": "root"},
                                    {"id": "List", "parent": "content", "scroll": "vertical"},
                                    {"id": "Rules", "parent": "content", "section": {"title": "Luật", "localize": "none"}}],
                     "elements": [{"id": "Title", "template": "text_title", "parent": "top_view"},
                                  {"id": "Close", "template": "button_close", "parent": "botview"},
                                  {"id": "Buy", "template": "button_template_CTA_txt", "parent": "content"}]}
        (self.root / self.spec_rel).parent.mkdir(parents=True, exist_ok=True)
        (self.root / self.spec_rel).write_text(json.dumps(self.spec), encoding="utf-8")

    def prefab(self, *guids):
        rel = "Assets/_Project/Features/Monetization/Shop/Resources/ShopScreen.prefab"
        (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.root / rel).write_text("\n".join(f"  m_SourcePrefab: {{fileID: 100100000, guid: {g}, type: 3}}"
                                               for g in guids), encoding="utf-8")
        return rel

    def test_kit_guids_follow_the_kit_path(self):
        guids = cs.template_guids(self.repo)
        self.assertEqual(guids["screen_template"], SCREEN_GUID)
        self.assertEqual(guids["Tap_Variant"], "f" * 32)  # file `Tap Variant.prefab`, kit name with `_`

    def test_spec_templates_skip_the_chrome_the_base_owns(self):
        self.assertEqual(cs.spec_templates(self.spec, cs.base_nested(self.repo)),
                         ["button_template_CTA_txt", "ScrollViewTemplate", "panel_template"])
        loop = dict(self.spec, containers=[{"id": "L", "parent": "content", "scroll": "loop"}],
                    elements=[{"id": "x", "template": "popup_template", "parent": "content"}])
        self.assertEqual(cs.spec_templates(loop), ["ScrollViewLoopTemplate"])

    def test_gate_wants_the_screen_template_variant_and_every_placed_template(self):
        self.assertTrue(any("no screen prefab" in p for p in cs.template_problems(self.repo, self.spec_rel, [])))
        probs = cs.template_problems(self.repo, self.spec_rel, [self.prefab(BTN_GUID)])
        self.assertTrue(any("not a Prefab Variant of screen_template" in p for p in probs), probs)
        self.assertTrue(any("ScrollViewTemplate" in p and "panel_template" in p for p in probs), probs)
        good = self.prefab(SCREEN_GUID, BTN_GUID, SCROLL_GUID, PANEL_GUID)
        self.assertEqual(cs.template_problems(self.repo, self.spec_rel, [good]), [])

    def test_planner_fields(self):
        write_gdd(self.root)
        led = L.merge(None, self.extract(), cfg_with())
        claims = [q for q in L.contract_reqs(led) if q["field"] == "rules.claims"][:1]
        t = {"id": "T001", "title": "Shop screen", "tier": "M", "workflow": "new-ui",
             "goal": "Build the shop screen prefab and wire it to the shop controller.", "context": [],
             "criteria": [f"[{q['tag']}] {q['text']}" for q in claims] + ["opens from Home"],
             "depends_on": [], "covers": [q["tag"] for q in claims], "covers_data": []}
        errs = cs.validate_batch({"notes": [], "tasks": [t]}, None, [], 20, False, led, cfg_with(), 1, [])
        self.assertTrue(any(".screen" in e for e in errs) and any(".branch" in e for e in errs), errs)
        t.update(screen="Shop/ShopScreen", branch="FullScreen")
        self.assertEqual(cs.validate_batch({"notes": [], "tasks": [t]}, None, [], 20, False, led, cfg_with(), 1, []), [])

    def test_open_questions_are_rejected_before_any_script(self):
        html = self.spec_rel.replace(".ui-spec.json", ".html")
        (self.root / html).write_text("<html></html>", encoding="utf-8")
        spec = dict(self.spec, questions=[{"q": "4 or 5 slots?"}])
        (self.root / self.spec_rel).write_text(json.dumps(spec), encoding="utf-8")
        status, info = cs.approve_mockup(self.repo, html)
        self.assertEqual(status, "rejected")
        self.assertIn("question", info)

    def test_evidence_and_prompts(self):
        log = self.root / "s.jsonl"
        log.write_text(json.dumps({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "1", "name": "Read", "input": {"file_path": "/x/" + self.spec_rel}}]}}) + "\n",
            encoding="utf-8")
        self.assertTrue(cs.mockup_evidence(log, self.spec_rel))
        self.assertFalse(cs.mockup_evidence(log, "TechSpec/Mockups/Shop/Other.ui-spec.json"))
        shutil.copytree(SCRIPTS.parent / "skills" / "campaign-simple", self.root / ".claude" / "skills" / "campaign-simple")
        t = {"id": "T005", "title": "Shop", "tier": "M", "workflow": "new-ui", "screen": "Shop/ShopScreen",
             "branch": "FullScreen", "goal": "Build the shop.", "criteria": ["a", "b"], "depends_on": []}
        text = cs.build_mockup_prompt(self.repo, t, [t], {"notes": ["n1"]}, 1)
        self.assertNotIn("{{", text)
        self.assertIn("TechSpec/Mockups/Shop/ShopScreen.html", text)
        self.assertIn("CAMPAIGN_SIMPLE_MOCKUP_RESULT", text)
        t["mockup"] = {"status": "approved", "spec": self.spec_rel, "png": "TechSpec/Mockups/Shop/ShopScreen.png",
                       "resolution": "1080×2400"}
        exec_text = cs.build_exec_prompt(self.repo, t, [t], None, 1, False)
        self.assertIn("groundTruth=TechSpec/Mockups/Shop/ShopScreen.png", exec_text)
        self.assertIn("screen_template", exec_text)
        self.assertIn("1080×2400", exec_text)
        self.assertNotIn("Mockup — the approved", cs.build_exec_prompt(self.repo, dict(t, mockup={}, workflow="none"),
                                                                        [], None, 1, False))
        cfg = cs.C.deep_merge(cs.DEFAULTS, {})
        self.assertTrue(cs.mockup_wanted(cfg, {"workflow": "new-ui"}))
        self.assertFalse(cs.mockup_wanted(cfg, {"workflow": "none"}))
        self.assertFalse(cs.mockup_wanted(cs.C.deep_merge(cs.DEFAULTS, {"mockup": {"enabled": False}}),
                                          {"workflow": "new-ui"}))


if __name__ == "__main__":
    unittest.main()
