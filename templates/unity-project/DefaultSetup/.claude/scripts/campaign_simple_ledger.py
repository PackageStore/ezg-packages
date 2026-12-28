#!/usr/bin/env python3
"""campaign_simple_ledger -- the GDD requirement ledger of /campaign-simple. Deterministic, no model.

campaign-simple.py imports it (keep the two files side by side). The ledger turns the GDD into atomic
requirements (req) with stable ids, so the controller -- not a model -- knows what the GDD asks for and
which part of it is planned, built, verified or still missing:

  EXTRACT   every field of every GDD entry JSON and every file of the GDD folder belongs to exactly one class
            (FIELD_CLASSES / file rules); an unclassified field or file stops the run. Entry JSON -> one req
            per element (id = <entry>#<field path>#<hash8 of the element>); CSV -> one data req per file;
            Markdown / text -> one req per bullet, table row, code block or paragraph. The "extracted
            everything" check runs at the end: exact element-by-element for JSON, >= 98% of the characters
            for Markdown.
  DEDUPE    a Markdown req that repeats an entry req (same `ref`, similar tokens, numbers included) is a
            `duplicate`; similar but other numbers -> `conflict` (the planner resolves it with a Decision).
  ORDER     topological order of the entries by `contract.requires`, gameplay first.
  STATES    one table (STATES / FINAL_STATES); the run outcome (DONE / DONE_WITH_OWNER_ITEMS) is derived
            from the ledger only.
  CHECKS    P20: deterministic per-kind checks that verify (params, events, save fields, analytics, tables,
            CSV, localization) or lower (resetCycle on the device clock, missing UI slots) a req; anything
            they cannot decide goes to the conformance model.
  WIRING    P12: public symbols / event ids added by a round that nothing outside Tests references.
  RETIRE    P13: template feature folders no campaign task touched, reachable or dead.
  REPORT    <reportDir>/GDD-Coverage.md + requirements.json (committed by the controller once per round).

EZG template specifics:
  - GDD input: entry JSON files (`GDD/entries/*.json`), or -- when there are none -- the `gdd.json` bundle the
    ezg-gdd export writes (a list of entries) is read as the entries; a Markdown file that calls itself a render
    of the entries is extracted as text when no entry source exists at all (never an empty ledger).
  - Features: `Features/<Domain>/<Feature>/` (domain buckets) for the retire scan.
  - Localization: `LocalizationData/<lang>/<tab>.csv` (`key~value`, one folder per language) of com.ezg.localize,
    or one CSV with a column per language.
  - Config assets: every `Resources/` folder under Assets/ (AdsConfig.asset lives in the feature tree).

Python 3.9+, standard library only.
"""

from __future__ import annotations

import csv
import difflib
import fnmatch
import hashlib
import io
import json
import math
import re
from pathlib import Path

LEDGER_VERSION = 1

# --------------------------------------------------------------------------- states (doc 4b: the ONLY names)
ACTIVE_STATES = ("pending", "planned", "built", "partial", "awaiting_owner")
FINAL_STATES = ("verified", "duplicate", "na_gdd", "owner_deferred", "external_dependency", "deviated")
STATES = ACTIVE_STATES + FINAL_STATES + ("removed",)
CLEAN_FINAL = ("verified", "duplicate", "na_gdd")              # DONE needs every req in one of these
OWNER_FINAL = ("owner_deferred", "external_dependency", "deviated")
RESOLUTION_STATES = ("duplicate", "na_gdd", "external_dependency")  # what a planner may resolve a req to
EXECUTOR_STATES = ("done", "partial", "deferred")
CONFORM_STATES = ("verified", "partial", "pending")
OUTCOME_DONE, OUTCOME_OWNER = "DONE", "DONE_WITH_OWNER_ITEMS"
PRIORITIES = ("core", "telemetry", "polish")

# --------------------------------------------------------------------------- field classes (doc: Chinh P1)
# unit path -> (class, kind, priority, weight). A unit covers everything below it (a list: one req per
# element; a scalar: one req). Weight None = by text length (WEIGHT_BY_LENGTH).
BUILD, DATA, WIRING, CONSTRAINT, CROSSCUT, NOTE, CONTEXT, META = (
    "build", "data", "wiring", "constraint", "crosscut", "note", "context", "meta")
REQ_CLASSES = (BUILD, DATA, WIRING, CONSTRAINT, CROSSCUT, NOTE)   # classes that make reqs
COVER_CLASSES = (BUILD, CROSSCUT, NOTE)                            # a task `covers` them
GRAPH_KINDS = ("requires", "optional_with", "conflicts_with")      # wiring that orders the build, no status

FIELD_CLASSES = {
    # build: into `covers`, counts against the task's weight ceiling
    "rules.claims": (BUILD, "rule", "core", 1.0),
    "rules.formulas": (BUILD, "formula", "core", 1.0),
    "rules.edgeCases": (BUILD, "edge", "core", 1.0),
    "flow.states": (BUILD, "state", "core", 1.0),
    "flow.loop": (BUILD, "loop", "core", 0.5),
    "flow.entryPoints": (BUILD, "entry_point", "core", 0.5),
    "flow.unlock": (BUILD, "unlock", "core", 1.0),
    "flow.resetCycle": (BUILD, "reset", "core", 1.0),
    "ux.screens": (BUILD, "screen", "core", 1.0),
    "ux.touchpoints.ads": (BUILD, "touchpoint", "core", 0.5),
    "ux.touchpoints.iap": (BUILD, "touchpoint", "core", 0.5),
    "ux.feel": (BUILD, "feel", "polish", 0.5),
    "ux.analytics": (BUILD, "analytics", "telemetry", 0.5),
    "contract.uiSlots": (BUILD, "ui_slot", "core", 0.5),
    "contract.events.emits": (BUILD, "event_emit", "core", 0.5),
    "contract.events.listens": (BUILD, "event_listen", "core", 0.5),
    "persistence.fields": (BUILD, "save_field", "core", 1.0),
    "contract.produces": (BUILD, "produces", "core", 0.5),
    "contract.consumes": (BUILD, "consumes", "core", 0.5),
    # data: into `covers_data`, no weight; checked deterministically
    "config.params": (DATA, "param", "core", 0.0),
    "config.tables": (DATA, "table", "core", 0.0),
    "config.charts": (DATA, "chart", "core", 0.0),
    "profile.charts": (DATA, "chart", "core", 0.0),
    # wiring: build order (no status of their own)
    "contract.requires": (WIRING, "requires", "core", 0.0),
    "contract.optionalWith": (WIRING, "optional_with", "core", 0.0),
    "contract.conflictsWith": (WIRING, "conflicts_with", "core", 0.0),
    # constraint: never a task, judged by conformance ("not violated")
    "purpose.antiGoals": (CONSTRAINT, "anti_goal", "core", 0.0),
    # cross-cutting: infrastructure / profile -- covered by infra or analytics tasks
    "purpose.kpis": (CROSSCUT, "kpi", "telemetry", None),
    "profile.kpiTargets": (CROSSCUT, "kpi", "telemetry", None),
    "profile.platforms": (CROSSCUT, "platform", "core", None),
    "profile.techNotes": (CROSSCUT, "tech", "core", None),
    "profile.resources": (CROSSCUT, "resource", "core", None),
    "profile.monetization": (CROSSCUT, "monetization", "core", None),
    "profile.featureMap": (CROSSCUT, "feature", "core", None),
    "profile.coreLoop": (CROSSCUT, "core_loop", "core", None),
    "profile.pacing": (CROSSCUT, "pacing", "core", None),
    "profile.retentionLoops": (CROSSCUT, "retention", "core", None),
    "profile.scope": (CROSSCUT, "scope", "core", None),
    "profile.artDirection": (CROSSCUT, "art", "polish", None),
    "profile.audioDirection": (CROSSCUT, "audio", "polish", None),
    "implementation.packages": (CROSSCUT, "package", "core", None),
    # note: the planner covers each one (or resolves it)
    "implementation.notes": (NOTE, "note", "core", None),
    "persistence.notes": (NOTE, "note", "core", None),
    "notes": (NOTE, "note", "core", None),
    # context: no req -- the design intent the executor reads with the task
    "summary": (CONTEXT, "context", "core", 0.0),
    "title": (CONTEXT, "context", "core", 0.0),
    "purpose.designGoals": (CONTEXT, "context", "core", 0.0),
    "purpose.playerFantasy": (CONTEXT, "context", "core", 0.0),
    "implementation.codeRefs": (CONTEXT, "context", "core", 0.0),
    "implementation.dataFiles": (CONTEXT, "context", "core", 0.0),
    "profile.standoutMechanics": (CONTEXT, "context", "core", 0.0),
    "profile.businessModel": (CONTEXT, "context", "core", 0.0),
    "profile.sessionModel": (CONTEXT, "context", "core", 0.0),
    "profile.targetAudience": (CONTEXT, "context", "core", 0.0),
    "profile.pillars": (CONTEXT, "context", "core", 0.0),
    # meta: no req
    "id": (META, "meta", "core", 0.0), "kind": (META, "meta", "core", 0.0), "layer": (META, "meta", "core", 0.0),
    "category": (META, "meta", "core", 0.0), "status": (META, "meta", "core", 0.0),
    "schemaVersion": (META, "meta", "core", 0.0), "tags": (META, "meta", "core", 0.0),
    "genres": (META, "meta", "core", 0.0), "platforms": (META, "meta", "core", 0.0),
    "source": (META, "meta", "core", 0.0), "facets": (META, "meta", "core", 0.0),
    "relations": (META, "meta", "core", 0.0), "profile.genre": (META, "meta", "core", 0.0),
    "profile.subgenres": (META, "meta", "core", 0.0), "profile.genreKit": (META, "meta", "core", 0.0),
    "profile.comparables": (META, "meta", "core", 0.0), "profile.developer": (META, "meta", "core", 0.0),
    "profile.export": (META, "meta", "core", 0.0),
}
CLASS_NAMES = (BUILD, DATA, WIRING, CONSTRAINT, CROSSCUT, NOTE, CONTEXT, META)
WEIGHT_SHORT, WEIGHT_LONG = 130, 600
LONG_TEXT_SPLIT = 600   # a cross-cutting / note scalar longer than this is split into sentences

# --------------------------------------------------------------------------- sources (doc: Chinh P1 "Nguon")
TEXT_EXT = (".md", ".markdown", ".txt")
TABLE_EXT = (".csv", ".tsv")
DATAFILE_EXT = (".json", ".yaml", ".yml")
DEFAULT_EXCLUDE = (
    # renders of the entries (counted twice otherwise)
    "gdd.json", "GDD-full.md", "*.html", "*.htm",
    # not design input: audits (the ezg-gdd export's QUALITY.md too), code, images, archives, audio, fonts
    "Audit/**", "**/Audit/**", "QUALITY.md", "*.py", "*.pyc", "*.pyo", "**/__pycache__/**", "*.mjs", "*.js", "*.ts",
    "*.cs", "*.sh", "*.ps1", "*.bat",
    "*.cs.txt", "*.shader.txt", "*.cginc.txt", "*.hlsl.txt", "*.py.txt", "*.js.txt",
    "*.svg", "*.png", "*.jpg", "*.jpeg", "*.gif", "*.webp", "*.bmp", "*.tga", "*.psd", "*.psb", "*.aseprite",
    "*.zip", "*.7z", "*.rar", "*.unitypackage", "*.wav", "*.mp3", "*.ogg", "*.m4a", "*.mp4", "*.mov",
    "*.ttf", "*.otf", "*.meta", ".DS_Store", "**/.DS_Store", "Thumbs.db", "**/node_modules/**", "**/.git/**",
)
TRANSLATION_RE = re.compile(r"^(?P<base>.+)[-._](?P<lang>[A-Za-z]{2}(?:-[A-Za-z]{2})?)(?P<ext>\.(?:md|markdown|txt))$")
LANG_CODES = {"vi", "en", "es", "pt", "fr", "de", "ja", "ko", "zh", "th", "id", "ru", "tr", "ar", "it", "hi",
              "pt-br", "zh-cn", "zh-tw"}
DEFAULT_SKIP_HEADINGS = ("Intent", "Design goals", "KPIs", "Works well with", "Open questions")

# --------------------------------------------------------------------------- text helpers
_WS_RE = re.compile(r"\s+")
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)?")


def norm_text(text) -> str:
    """Whitespace collapsed, stripped -- the text a hash is taken of."""
    return _WS_RE.sub(" ", str(text or "")).strip()


def hash8(text: str) -> str:
    return hashlib.sha1(norm_text(text).encode("utf-8")).hexdigest()[:8]


def tag_of(rid: str, width: int = 8) -> str:
    """The short public handle of a req (what the planner, the executor and the reports use)."""
    return "R" + hashlib.sha1(rid.encode("utf-8")).hexdigest()[:width]


def tokens(text: str) -> set:
    return set(_TOKEN_RE.findall(str(text or "").lower().replace("−", "-")))


def dice(a: set, b: set) -> float:
    return (2.0 * len(a & b) / (len(a) + len(b))) if a and b else 0.0


def element_text(value) -> str:
    """One readable line for a JSON element: a string as it is; an object as `key: value` parts in a stable
    order (the fields a req is about first)."""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)) or value is None:
        return json.dumps(value)
    if isinstance(value, list):
        return " | ".join(element_text(v) for v in value)
    lead = ("name", "key", "expression", "default", "type", "range", "resource", "via", "amount",
            "description", "lifetime", "storage", "transitions", "columns")
    parts = [norm_text(value["text"])] if isinstance(value.get("text"), str) else []
    for k in lead:
        if k in value:
            parts.append(f"{k}: {element_text(value[k])}")
    for k in sorted(value):
        if k not in lead and k not in ("text", "evidence", "ref", "rows", "variables", "series", "markers", "x"):
            parts.append(f"{k}: {element_text(value[k])}")
    if isinstance(value.get("variables"), list):
        parts.append("variables: " + "; ".join(element_text(v) for v in value["variables"]))
    if isinstance(value.get("rows"), list):
        parts.append(f"rows: {len(value['rows'])}")
    return "; ".join(parts)


def element_hash(value) -> str:
    """Hash of the whole element (every sub-field), so any change re-opens the req."""
    if isinstance(value, str):
        return hash8(value)
    return hash8(json.dumps(value, ensure_ascii=False, sort_keys=True))


def split_sentences(text: str) -> list:
    """A long cross-cutting / note text cut into sentence-sized pieces (no character lost)."""
    text = norm_text(text)
    if len(text) <= LONG_TEXT_SPLIT:
        return [text] if text else []
    pieces = re.split(r"(?<=[.;])\s+(?=[A-Z0-9(\"'])", text)
    out, cur = [], ""
    for p in pieces:
        if cur and len(cur) + len(p) + 1 > LONG_TEXT_SPLIT:
            out.append(cur)
            cur = p
        else:
            cur = f"{cur} {p}".strip()
    if cur:
        out.append(cur)
    return out


def weight_by_length(text: str) -> float:
    n = len(norm_text(text))
    if n <= WEIGHT_SHORT:
        return 0.5
    if n <= WEIGHT_LONG:
        return 1.0
    return 1.0 + 0.5 * math.ceil((n - WEIGHT_LONG) / WEIGHT_LONG)


# --------------------------------------------------------------------------- numbers (doc: Chinh P3)
_NUM = r"(?<![\w.§#/])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_UNIT_WORDS = (
    r"%|×|x\b|s\b|sec\b|secs\b|seconds?\b|ms\b|min\b|mins\b|minutes?\b|h\b|hrs?\b|hours?\b|days?\b|d\b|"
    r"weeks?\b|months?\b|px\b|pt\b|dp\b|fps\b|hz\b|gb\b|mb\b|kb\b|k\b|m\b|tiles?\b|cells?\b|hp\b|dps\b|xp\b|"
    r"gems?\b|coins?\b|gold\b|crowns?\b|keys?\b|shards?\b|tomes?\b|blueprints?\b|stars?\b|points?\b|tokens?\b|"
    r"waves?\b|levels?\b|slots?\b|troops?\b|units?\b|enemies\b|spins?\b|ads?\b|times?\b|per\b|/|f\b|"
    r"damage\b|range\b|speed\b|armou?r\b|wood\b|food\b|stone\b|meat\b|sheep\b|chests?\b|tiers?\b|kills?\b"
)
_NUM_UNIT_RE = re.compile(rf"(?P<n>{_NUM})\s?(?P<u>{_UNIT_WORDS})", re.I)
_NUM_PREFIX_RE = re.compile(rf"(?:[×x=+<>≤≥$€£]|\bat least|\bup to|\bmax(?:imum)?|"
                            rf"\bmin(?:imum)?|\bcap(?:ped)?(?: at)?)\s?(?P<n>{_NUM})", re.I)
_ANY_NUM_RE = re.compile(_NUM)
_ID_RANGE_RE = re.compile(r"(?<![\w.])\d+-\d+(?![\w.])")     # stage ids: 1-4, 6-10
_YEAR_RE = re.compile(r"^(?:19|20)\d\d$")


def _norm_num(n: str) -> str:
    n = n.replace(",", "")
    if "." in n:
        n = n.rstrip("0").rstrip(".") or "0"
    return n


def numbers_of(text: str, every: bool = False) -> list:
    """Value numbers of a GDD text, normalised ('1,500' -> '1500', '30%' -> '30%'). every=False keeps only
    numbers with a unit / value context (doc Chinh P3: no stage ids, list ordinals, years); every=True (formulas,
    params, table rows) keeps every number but stage ids and years."""
    t = str(text or "").replace("−", "-").replace(" ", " ").replace(" ", " ")
    t = _ID_RANGE_RE.sub(" ", t)
    t = re.sub(r"^\s*\d+[.)]\s+", " ", t)     # list ordinal at the start
    found = []
    if every:
        for m in _ANY_NUM_RE.finditer(t):
            found.append(_norm_num(m.group(0)))
    else:
        for m in _NUM_UNIT_RE.finditer(t):
            n = _norm_num(m.group("n"))
            found.append(n + "%" if m.group("u") == "%" else n)
        for m in _NUM_PREFIX_RE.finditer(t):
            found.append(_norm_num(m.group("n")))
    out = []
    for n in found:
        if _YEAR_RE.match(n.rstrip("%")):
            continue
        if n not in out:
            out.append(n)
    return out


_UNIT_KEYS = {"sec": "s", "secs": "s", "second": "s", "seconds": "s", "mins": "min", "minute": "min",
              "minutes": "min", "hr": "h", "hrs": "h", "hour": "h", "hours": "h", "day": "d", "days": "d",
              "×": "x", "armor": "armour", "enemies": "enemy", "up to": "max", "maximum": "max", "capped": "max",
              "capped at": "max", "cap": "max", "cap at": "max", "≤": "max", "<": "max", "at least": "min",
              "minimum": "min", "≥": "min", ">": "min", "€": "$", "£": "$"}
_PREFIX_UNIT_RE = re.compile(rf"(?P<u>\bat least|\bup to|\bmax(?:imum)?|\bmin(?:imum)?|\bcap(?:ped)?(?: at)?|[≤≥<>$€£])"
                             rf"\s?(?P<n>{_NUM})", re.I)


def _unit_key(u: str) -> str:
    u = re.sub(r"\s+", " ", u.strip().lower())
    u = _UNIT_KEYS.get(u, u)
    if len(u) > 3 and u.endswith("s") and u not in ("dps",):
        u = u[:-1]
    return u


def number_pairs(text: str) -> dict:
    """{unit: {numbers}} of a text: '10 hp per second' -> {'hp': {'10'}}, 'cap 10' -> {'max': {'10'}}. Numbers
    without a unit or a bound word are left out (they say nothing about which value they set)."""
    t = str(text or "").replace("−", "-").replace(" ", " ").replace(" ", " ")
    t = _ID_RANGE_RE.sub(" ", t)
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    out = {}
    for m in _NUM_UNIT_RE.finditer(t):
        u = m.group("u").lower()
        if u in ("per", "/", "f", "times"):
            continue
        out.setdefault(_unit_key(u), set()).add(_norm_num(m.group("n")))
    for m in _PREFIX_UNIT_RE.finditer(t):
        out.setdefault(_unit_key(m.group("u")), set()).add(_norm_num(m.group("n")))
    return out


def contradicting_numbers(decision_text: str, req_text: str) -> list:
    """The Decision's values that replace what the req states: both give a value with the same unit and none of
    the values agree ('regen 99 hp' vs '10 hp' -> ['99 hp']). Values for things the req leaves open (another unit,
    no number) are the Decision's to set."""
    d, q = number_pairs(decision_text), number_pairs(req_text)
    out = []
    for u, vals in d.items():
        if u in q and not (vals & q[u]):
            out += [f"{v} {u}" for v in sorted(vals)]
    return out


def numbers_in(numbers: list, text: str) -> list:
    """The numbers NOT present in text (commas, minus signs and a space before % normalised)."""
    t = str(text or "").replace("−", "-").replace(" ", " ")
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    t = re.sub(r"(\d)\s+%", r"\1%", t)
    missing = []
    for n in numbers:
        base = n.rstrip("%")
        pat = re.escape(base) + (r"%" if n.endswith("%") else r"(?![\d])")
        if not re.search(r"(?<![\d.])" + pat, t):
            missing.append(n)
    return missing


# --------------------------------------------------------------------------- refs
_REF_SECTION_RE = re.compile(r"§\s*([0-9]+[a-z]?(?:\.[0-9]+)*)", re.I)


def parse_refs(ref: str) -> list:
    """`DESIGN-BIBLE.md §12, §18; HordeSiege/TECH.md §3` -> [(file, '12'), (file, '18'), (file2, '3')];
    a part without § -> (file, None)."""
    out, cur_file = [], None
    for part in re.split(r"[;,]", str(ref or "")):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"([^\s§]+\.(?:md|markdown|txt|csv|json))", part, re.I)
        if m:
            cur_file = m.group(1).replace("\\", "/")
        secs = _REF_SECTION_RE.findall(part)
        if cur_file:
            if secs:
                out += [(cur_file, s.split(".")[0].lower()) for s in secs]
            elif m:
                out.append((cur_file, None))
    return list(dict.fromkeys(out))


def ref_keys(ref: str) -> set:
    """Comparable keys of a ref: ('design-bible.md', '12') and the file-level ('design-bible.md', None)."""
    keys = set()
    for f, s in parse_refs(ref):
        base = f.rsplit("/", 1)[-1].lower()
        keys.add((base, s))
        keys.add((base, None))
    return keys


# --------------------------------------------------------------------------- config view
def ledger_cfg(cfg: dict) -> dict:
    lc = dict((cfg or {}).get("ledger") or {})
    lc.setdefault("reportDir", "CampaignSimple")
    lc.setdefault("include", list(PRIORITIES))
    lc.setdefault("exclude", [])
    lc.setdefault("extraSources", [])
    lc.setdefault("precedence", [])
    lc.setdefault("dedupeSimilarity", 0.75)
    lc.setdefault("maxPendingRounds", 2)
    lc.setdefault("approvedDeviations", [])
    lc.setdefault("rejectedDeviations", [])
    lc.setdefault("fieldClasses", [])
    lc.setdefault("skipHeadings", list(DEFAULT_SKIP_HEADINGS))
    lc.setdefault("templateSystems", [])
    return lc


def field_classes(cfg: dict) -> dict:
    """FIELD_CLASSES plus the owner's `ledger.fieldClasses` overrides (`path=class` or `path=class:kind`)."""
    out = dict(FIELD_CLASSES)
    for item in ledger_cfg(cfg).get("fieldClasses") or []:
        if "=" not in str(item):
            continue
        path, _, spec = str(item).partition("=")
        cls, _, kind = spec.strip().partition(":")
        cls = cls.strip().lower()
        if cls not in CLASS_NAMES:
            continue
        old = out.get(path.strip(), (cls, kind or cls, "core", None))
        out[path.strip()] = (cls, (kind.strip() or old[1]), old[2], old[3] if cls == old[0] else None)
    return out


# --------------------------------------------------------------------------- file discovery
_GLOB_CACHE = {}


def _glob_re(pattern: str) -> re.Pattern:
    """`**` = any characters (slashes too), `*` = any but a slash, `?` = one. A pattern without a slash
    matches the file name; one with a slash the whole relative path (`**/` = in any folder)."""
    rx = _GLOB_CACHE.get(pattern)
    if rx is None:
        out, i = "", 0
        while i < len(pattern):
            c = pattern[i]
            if pattern.startswith("**/", i):
                out += r"(?:.*/)?"
                i += 3
                continue
            if pattern.startswith("**", i):
                out += r".*"
                i += 2
                continue
            out += {"*": r"[^/]*", "?": r"[^/]"}.get(c, re.escape(c))
            i += 1
        rx = _GLOB_CACHE[pattern] = re.compile(out + r"\Z", re.I)
    return rx


def _match_any(rel: str, patterns) -> str:
    """The first pattern that matches `rel` (repo- or GDD-relative), '' when none."""
    name = rel.rsplit("/", 1)[-1]
    for p in patterns or []:
        p = str(p).strip().replace("\\", "/")
        while p.startswith("./"):
            p = p[2:]
        if not p:
            continue
        if "/" not in p.rstrip("/"):
            if _glob_re(p).match(name):
                return p
            continue
        if _glob_re(p).match(rel):
            return p
    return ""


def is_entry_json(data) -> bool:
    return isinstance(data, dict) and isinstance(data.get("id"), str) and isinstance(data.get("kind"), str) and \
        any(k in data for k in ("rules", "profile", "schemaVersion", "contract", "flow"))


def bundle_entries(data) -> list:
    """The entries of an ezg-gdd bundle (`gdd.json`: a list of entries, or {"entries": [...]}); [] otherwise."""
    items = data.get("entries") if isinstance(data, dict) else data
    if not isinstance(items, list) or not items:
        return []
    return items if all(is_entry_json(x) for x in items) else []


def read_bundle(p: Path) -> list:
    try:
        return bundle_entries(json.loads(p.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError):
        return []


def discover(root: Path, gdd: Path, cfg: dict, report_dir: Path | None = None) -> dict:
    """Classify every file of the GDD input: {entries, bundles, tables, texts, datafiles, excluded [(rel, why)],
    unclassified [rel]} -- paths relative to the repo root. A file the rules do not know is unclassified
    (extract stops): add it to `ledger.exclude` or give it a known extension. Without any entry JSON file, a
    `gdd.json` bundle of entries is the entry source, and without either, a self-declared render is read as text
    -- the renders are skipped only when the entries they render are extracted."""
    lc = ledger_cfg(cfg)
    out = {"entries": [], "bundles": [], "tables": [], "texts": [], "datafiles": [], "excluded": [],
           "unclassified": []}
    renders, bundles = [], []
    rd = (report_dir.resolve() if report_dir else None)
    targets = [gdd] + [(root / p) if not Path(p).is_absolute() else Path(p) for p in lc.get("extraSources") or []]
    seen = set()
    for target in targets:
        if not target.exists():
            continue
        files = [target] if target.is_file() else sorted(p for p in target.rglob("*") if p.is_file())
        base = target if target.is_dir() else target.parent
        for f in files:
            rp = f.resolve()
            if rp in seen:
                continue
            seen.add(rp)
            rel = _rel(root, f)
            inner = f.relative_to(base).as_posix() if target.is_dir() else f.name
            if rd and (rp == rd or rd in rp.parents):
                out["excluded"].append((rel, "reportDir (the campaign's own report)"))
                continue
            hit = _match_any(inner, lc.get("exclude") or []) or _match_any(rel, lc.get("exclude") or [])
            if hit:
                out["excluded"].append((rel, f"ledger.exclude {hit}"))
                continue
            hit = _match_any(inner, DEFAULT_EXCLUDE)
            if hit:
                out["excluded"].append((rel, f"default {hit}"))
                if f.name.lower().endswith(".json") and read_bundle(f):
                    bundles.append(rel)
                continue
            low = f.name.lower()
            m = TRANSLATION_RE.match(f.name)
            if m and m.group("lang").lower() in LANG_CODES and (f.parent / (m.group("base") + m.group("ext"))).exists():
                out["excluded"].append((rel, f"translation of {m.group('base') + m.group('ext')}"))
                continue
            if low.endswith(DATAFILE_EXT) and low.endswith(".json"):
                try:
                    data = json.loads(f.read_text(encoding="utf-8-sig"))
                except (OSError, ValueError):
                    data = None
                if is_entry_json(data):
                    out["entries"].append(rel)
                else:
                    out["datafiles"].append(rel)
            elif low.endswith(DATAFILE_EXT):
                out["datafiles"].append(rel)
            elif low.endswith(TABLE_EXT):
                out["tables"].append(rel)
            elif low.endswith(TEXT_EXT):
                if _says_render(f):
                    out["excluded"].append((rel, "render of the entries (the file says it is generated from them)"))
                    renders.append(rel)
                else:
                    out["texts"].append(rel)
            else:
                out["unclassified"].append(rel)
    if not out["entries"] and bundles:
        # EZG: the ezg-gdd export may ship the entries only as the `gdd.json` bundle -- it is then THE source
        out["bundles"] = bundles
        out["excluded"] = [x for x in out["excluded"] if x[0] not in bundles]
    elif not out["entries"] and renders:
        # no entry source at all: a "render" is the only copy of the design -- extract it as text
        out["texts"] += renders
        out["excluded"] = [x for x in out["excluded"] if x[0] not in renders]
    return out


RENDER_HINT_RE = re.compile(r"\b(?:generated|rendered|exported)\s+(?:automatically\s+)?from\b[^\n]{0,200}?"
                            r"(?:entries/|\.json\b|gdd\.json)", re.I)


def _says_render(p: Path) -> bool:
    """A text file whose head says it is generated from the entry JSON (edit the entries, not it)."""
    try:
        with open(p, encoding="utf-8", errors="replace") as fh:
            head = fh.read(1500)
    except OSError:
        return False
    return bool(RENDER_HINT_RE.search(head))


def _rel(root: Path, p: Path) -> str:
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


# --------------------------------------------------------------------------- extract: entries
def walk_entry(entry: dict, classes: dict) -> tuple:
    """(units [(path, class spec, value)], unclassified [path]) -- every key path of the entry is a unit
    (classified) or an object on the way to one; anything else is unclassified."""
    units, unknown = [], []

    def walk(obj, path):
        spec = classes.get(path) if path else None
        if spec is not None:
            units.append((path, spec, obj))
            return
        if isinstance(obj, dict) and (not path or any(k.startswith(path + ".") for k in classes)):
            for k, v in obj.items():
                walk(v, f"{path}.{k}" if path else str(k))
            return
        unknown.append(path)

    walk(entry, "")
    return units, unknown


def _unit_elements(path: str, spec: tuple, value) -> list:
    """[(pos, text, hash, raw element)] -- one per element of a list unit, one for a scalar / object unit,
    a long cross-cutting / note text split into sentence pieces."""
    cls = spec[0]
    if isinstance(value, list):
        items = list(enumerate(value))
    elif value is None or value == "" or value == {}:
        return []
    elif isinstance(value, dict) and spec[1] == "pacing":
        # nested lists of an object unit: one element per leaf item
        items = []
        for k in sorted(value):
            v = value[k]
            if isinstance(v, list):
                items += [(f"{k}[{i}]", x) for i, x in enumerate(v)]
            elif v not in (None, "", [], {}):
                items.append((k, v))
    else:
        items = [(None, value)]
    out = []
    for pos, el in items:
        if isinstance(el, str) and cls in (CROSSCUT, NOTE) and len(norm_text(el)) > LONG_TEXT_SPLIT:
            for j, piece in enumerate(split_sentences(el)):
                out.append((f"{pos}~{j}" if pos is not None else f"~{j}", piece, hash8(piece), piece))
            continue
        if el in (None, "", [], {}):
            continue
        out.append((pos, norm_text(element_text(el)), element_hash(el), el))
    return out


def extract_entry(root: Path, rel: str, classes: dict, errors: list, data: dict | None = None) -> tuple:
    """(reqs, context, expected) of one entry JSON (`data` given: one entry of a `gdd.json` bundle, `rel` the
    bundle). expected = {(field, hash): count} -- the independent tally the "extracted everything" check
    compares the reqs against."""
    if data is None:
        try:
            data = json.loads((root / rel).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            errors.append(f"{rel}: not readable JSON ({e})")
            return [], {}, {}
    eid = str(data.get("id"))
    units, unknown = walk_entry(data, classes)
    where = rel if (root / rel).name != "gdd.json" else f"{rel} entry {eid}"
    for path in unknown:
        errors.append(f"unclassified: {where} field `{path}` -- add it to FIELD_CLASSES or `ledger.fieldClasses`")
    reqs, expected = [], {}
    ctx = {"id": eid, "file": rel, "kind": str(data.get("kind") or ""), "title": norm_text(data.get("title")),
           "summary": norm_text(data.get("summary")), "goals": [], "fantasy": "", "requires": [],
           "optional": [], "conflicts": []}
    seen_ids = {}
    for path, spec, value in units:
        cls, kind, prio, weight = spec
        if cls == CONTEXT:
            if path == "purpose.designGoals" and isinstance(value, list):
                ctx["goals"] = [norm_text(element_text(v)) for v in value]
            elif path == "purpose.playerFantasy":
                ctx["fantasy"] = norm_text(element_text(value))
            continue
        if cls == META:
            continue
        for pos, text, h, el in _unit_elements(path, spec, value):
            expected[(path, h)] = expected.get((path, h), 0) + 1
            if cls == WIRING:
                key = {"requires": "requires", "optional_with": "optional", "conflicts_with": "conflicts"}[kind]
                ctx[key].append(text)
            base = f"{eid}#{path}#{h}"
            n = seen_ids.get(base, 0) + 1
            seen_ids[base] = n
            rid = base if n == 1 else f"{base}-{n}"
            ref = el.get("ref") if isinstance(el, dict) else None
            every = kind in ("formula", "param", "table", "chart")
            reqs.append({
                "id": rid, "source": "entry", "file": rel, "entry": eid, "field": path, "pos": pos, "class": cls,
                "kind": kind, "priority": prio, "text": text, "hash": h, "ref": norm_text(ref) if ref else "",
                "numbers": numbers_of(text, every) if cls != WIRING else [],
                "weight": (weight if weight is not None else weight_by_length(text)) if cls in COVER_CLASSES else 0.0,
                "storage": el.get("storage") if isinstance(el, dict) else None,
            })
            if kind == "table" and isinstance(el, dict) and isinstance(el.get("rows"), list) and el["rows"]:
                rows = el["rows"]
                reqs[-1]["samples"] = [rows[i] for i in sorted({0, len(rows) // 2, len(rows) - 1})]
                reqs[-1]["rows"] = len(rows)
                reqs[-1]["_rows"] = rows  # dedupe only, dropped before the ledger is saved
    return reqs, ctx, expected


def recount_entry(root: Path, rel: str, classes: dict, data: dict | None = None) -> dict:
    """The independent tally of the "extracted everything" check: walks the raw JSON again."""
    if data is None:
        try:
            data = json.loads((root / rel).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return {}
    units, _ = walk_entry(data, classes)
    tally = {}
    for path, spec, value in units:
        if spec[0] in (CONTEXT, META):
            continue
        for _, _, h, _ in _unit_elements(path, spec, value):
            tally[(path, h)] = tally.get((path, h), 0) + 1
    return tally


# --------------------------------------------------------------------------- extract: CSV / data files
def extract_table(root: Path, rel: str) -> list:
    p = root / rel
    try:
        raw = p.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []
    delim = "\t" if rel.lower().endswith(".tsv") else ","
    rows = [r for r in csv.reader(io.StringIO(raw), delimiter=delim) if any(c.strip() for c in r)]
    header = rows[0] if rows else []
    body = rows[1:]
    entry = ""
    m = re.search(r"(?:^|/)data/entries/([^/]+)/", rel)
    if m:
        entry = m.group(1)
    text = f"{rel}: {len(body)} row(s) · columns {', '.join(header)}"
    return [{
        "id": f"{rel}#table#{hash8(raw)}", "source": "csv", "file": rel, "entry": entry, "field": "csv", "pos": None,
        "class": DATA, "kind": "csv", "priority": "core", "text": text, "hash": hash8(raw), "ref": "", "numbers": [],
        "weight": 0.0, "rows": len(body), "header": header,
        "samples": [body[i] for i in sorted({0, len(body) // 2, len(body) - 1}) if body] if body else [],
    }]


def extract_datafile(root: Path, rel: str) -> list:
    try:
        raw = (root / rel).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []
    return [{"id": f"{rel}#data#{hash8(raw)}", "source": "datafile", "file": rel, "entry": "", "field": "file",
             "pos": None, "class": DATA, "kind": "datafile", "priority": "core",
             "text": f"{rel}: data file ({len(raw)} characters) -- every value in it is part of the GDD",
             "hash": hash8(raw), "ref": "", "numbers": [], "weight": 0.0}]


# --------------------------------------------------------------------------- extract: Markdown / text
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_BULLET_RE = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.*)$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_MARKUP_RE = re.compile(r"[#*_`>|~\[\]()\-:=]")


def _strip_markup(s: str) -> str:
    s = re.sub(r"<!--.*?-->", " ", s, flags=re.S)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return norm_text(_MARKUP_RE.sub(" ", s))


def md_blocks(text: str) -> tuple:
    """([(line, heading_path, block_kind, text, header)], heading lines) of a Markdown file. block kinds:
    bullet, row, code, prose."""
    lines = text.splitlines()
    blocks, path, i, header = [], [], 0, None
    para, para_line = [], 0

    def flush_para():
        nonlocal para
        if para:
            blocks.append((para_line, list(path), "prose", norm_text(" ".join(para)), None))
            para = []

    in_comment = False
    while i < len(lines):
        raw = lines[i]
        s = raw.rstrip()
        if in_comment:
            if "-->" in s:
                in_comment = False
            i += 1
            continue
        if s.strip().startswith("<!--") and "-->" not in s:
            flush_para()
            in_comment = True
            i += 1
            continue
        if s.strip().startswith("```") or s.strip().startswith("~~~"):
            flush_para()
            fence = s.strip()[:3]
            start, body = i + 1, []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(fence):
                body.append(lines[i])
                i += 1
            if body and norm_text(" ".join(body)):
                blocks.append((start, list(path), "code", "\n".join(body).strip(), None))
            i += 1
            continue
        m = _HEADING_RE.match(s)
        if m:
            flush_para()
            level = len(m.group(1))
            path = (path + [""] * level)[:level - 1] + [norm_text(m.group(2))]
            header = None
            i += 1
            continue
        if not s.strip() or re.match(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$", s):
            flush_para()
            header = None if not s.strip() else header
            i += 1
            continue
        if s.lstrip().startswith("|"):
            flush_para()
            cells = [c.strip() for c in s.strip().strip("|").split("|")]
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if header is None and _TABLE_SEP_RE.match(nxt or ""):
                header = cells
                blocks.append((i + 1, list(path), "header", " | ".join(cells), None))
                i += 2
                continue
            if _TABLE_SEP_RE.match(s):
                i += 1
                continue
            blocks.append((i + 1, list(path), "row", " | ".join(cells), header))
            i += 1
            continue
        b = _BULLET_RE.match(s)
        if b:
            flush_para()
            indent = len(b.group(1))
            start, body = i + 1, [b.group(2)]
            i += 1
            while i < len(lines):
                nxt = lines[i]
                if not nxt.strip() or _BULLET_RE.match(nxt) or _HEADING_RE.match(nxt) or nxt.lstrip().startswith("|"):
                    break
                if len(nxt) - len(nxt.lstrip()) <= indent and not nxt.startswith(" " * (indent + 1)):
                    break
                body.append(nxt.strip())
                i += 1
            blocks.append((start, list(path), "bullet", norm_text(" ".join(body)), None))
            continue
        if not para:
            para_line = i + 1
        para.append(s.strip().lstrip(">").strip())
        i += 1
    flush_para()
    return blocks


def extract_text(root: Path, rel: str, skip_headings, md_only: bool) -> tuple:
    """(reqs, coverage) of a Markdown / text file. coverage = (covered chars, total chars, dropped samples)."""
    try:
        text = (root / rel).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return [], (0, 0, [])
    blocks = md_blocks(text)
    skip = {s.strip().lower() for s in skip_headings or []}
    reqs, covered, seen = [], 0, {}
    for line, hpath, bkind, btext, header in blocks:
        clean = _strip_markup(btext)
        if not clean:
            continue
        covered += len(clean.replace(" ", ""))
        if bkind == "header":
            continue  # carried by every row of its table
        context = any(h.lower().lstrip("0123456789. ") in skip or h.lower() in skip for h in hpath if h)
        if context:
            continue
        if bkind == "row":
            cls, kind, every = DATA, "row", True
            body = btext if not header else " | ".join(
                f"{h}: {c}" if h else c for h, c in zip(header + [""] * 50, btext.split(" | ")))
        else:
            cls, kind, every = BUILD, {"code": "formula", "bullet": "rule", "prose": "prose"}[bkind], bkind == "code"
            body = btext
        hp = " > ".join(h for h in hpath if h)
        base = "R" + hashlib.sha1(f"{rel}\n{hp}\n{norm_text(body)}".encode("utf-8")).hexdigest()[:10]
        n = seen.get(base, 0) + 1
        seen[base] = n
        rid = base if n == 1 else f"{base}-{n}"
        sec = next((_md_section(h) for h in hpath if _md_section(h)), "")
        reqs.append({
            "id": rid, "source": "md", "file": rel, "entry": "", "field": hp or "(top)", "pos": line,
            "class": cls, "kind": kind, "priority": "polish" if re.search(r"\b(feel|juice|polish)\b", hp, re.I) else "core",
            "text": norm_text(body), "hash": hash8(body), "ref": "", "numbers": numbers_of(body, every),
            "weight": weight_by_length(body) if cls == BUILD else 0.0, "heading": hp,
            "section": sec,
        })
    total = len(_strip_markup(_drop_headings(text)).replace(" ", ""))
    return reqs, (covered, total, [])


def _drop_headings(text: str) -> str:
    out = []
    for line in text.splitlines():
        if _HEADING_RE.match(line.rstrip()) or _TABLE_SEP_RE.match(line) and line.strip().startswith("|"):
            continue
        out.append(line)
    return "\n".join(out)


def _md_section(heading: str) -> str:
    """'12. Currencies & rewards — ...' -> '12'; '§3b Foo' -> '3b'; else ''."""
    m = re.match(r"^\s*(?:§\s*)?([0-9]+[a-z]?)(?:[.)]|\s|$)", heading or "", re.I)
    return m.group(1).lower() if m else ""


# --------------------------------------------------------------------------- extract: the whole GDD
def extract(root: Path, gdd: Path, cfg: dict, report_dir: Path | None = None) -> dict:
    """The fresh ledger of the GDD (every req `pending`) + the checks of layer 1. Never raises on content:
    problems land in `errors` (they stop the run) and `warnings`."""
    classes = field_classes(cfg)
    lc = ledger_cfg(cfg)
    files = discover(root, gdd, cfg, report_dir)
    errors, warnings = [], []
    for rel in files["unclassified"]:
        errors.append(f"unclassified file: {rel} -- add it to `ledger.exclude` (not design input) or give it a "
                      f"design extension ({', '.join(TEXT_EXT + TABLE_EXT + DATAFILE_EXT)})")
    reqs, entries = [], {}
    sources = [(rel, None) for rel in files["entries"]]
    for rel in files.get("bundles") or []:
        sources += [(rel, e) for e in read_bundle(root / rel)]
    for rel, data in sources:
        r, ctx, _ = extract_entry(root, rel, classes, errors, data)
        reqs += r
        if ctx:
            entries[ctx["id"] or rel] = ctx
    md_only = not sources
    # files the entries `ref` outside the GDD folder (P1 source 4)
    refd = set()
    for q in reqs:
        for f, _ in parse_refs(q.get("ref")):
            refd.add(f)
    texts = list(files["texts"])
    for f in sorted(refd):
        cand = root / f
        if cand.is_file() and f.lower().endswith(TEXT_EXT):
            rel = _rel(root, cand)
            if rel not in texts and not any(rel == x[0] for x in files["excluded"]):
                texts.append(rel)
                files.setdefault("outside", []).append(rel)
    text_cov = {}
    for rel in texts:
        r, cov = extract_text(root, rel, lc.get("skipHeadings"), md_only)
        reqs += r
        text_cov[rel] = cov
    for rel in files["tables"]:
        reqs += extract_table(root, rel)
    for rel in files["datafiles"]:
        reqs += extract_datafile(root, rel)

    # layer 1: extracted everything (per entry: a bundle holds many)
    by_entry = {}
    for q in reqs:
        if q["source"] == "entry":
            k = (q["field"], q["hash"])
            row = by_entry.setdefault((q["file"], q["entry"]), {})
            row[k] = row.get(k, 0) + 1
    for rel, data in sources:
        want = recount_entry(root, rel, classes, data)
        if data is None:
            try:
                eid = str(json.loads((root / rel).read_text(encoding="utf-8-sig")).get("id"))
            except (OSError, ValueError, AttributeError):
                continue
        else:
            eid = str(data.get("id"))
        have = by_entry.get((rel, eid), {})
        label = rel if data is None else f"{rel} entry {eid}"
        for k in sorted(set(want) | set(have)):
            if want.get(k, 0) != have.get(k, 0):
                errors.append(f"extract dropped an element: {label} `{k[0]}` hash {k[1]} (GDD {want.get(k, 0)}, "
                              f"ledger {have.get(k, 0)})")
    for rel, (covered, total, _) in text_cov.items():
        if total and covered / total < 0.98:
            errors.append(f"extract covers only {covered * 100 // max(total, 1)}% of the text of {rel} (< 98%)")
    if not reqs and not errors:
        errors.append(f"the GDD input {_rel(root, gdd)} yields no requirement -- point `gdd` at the design (entry "
                      "JSON, a gdd.json bundle, Markdown) or check `ledger.exclude`")

    # featureMap: each feature needs an entry (else it stays a req to build -- reported)
    slugs = {eid.rsplit(".", 1)[-1]: eid for eid in entries}
    titles = {norm_text(c.get("title", "")).split(" — ")[0].lower(): eid for eid, c in entries.items()}
    for q in reqs:
        if q["kind"] == "feature":
            name = re.sub(r"^name:\s*", "", q["text"].split(";")[0]).strip()
            slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
            hit = slugs.get(slug) or titles.get(name.lower())
            if hit:
                q.update(feature_entry=hit, status="duplicate", duplicate_of=f"entry {hit}",
                         auto="profile.featureMap item built through its own entry")
            else:
                warnings.append(f"profile.featureMap `{name}` has no GDD entry -- it stays a req to build")

    # ids, tags, collisions
    out_reqs, tags = {}, {}
    for q in reqs:
        if q["id"] in out_reqs:
            q["id"] = f"{q['id']}~{hash8(q['file'] + str(q['pos']))}"
        width = 8
        tag = tag_of(q["id"], width)
        while tag in tags and tags[tag] != q["id"]:
            width += 2
            tag = tag_of(q["id"], width)
        tags[tag] = q["id"]
        q["tag"] = tag
        q.setdefault("status", "pending")
        out_reqs[q["id"]] = q

    ledger = {"version": LEDGER_VERSION, "reqs": out_reqs, "entries": entries,
              "excluded": files["excluded"], "outside": files.get("outside", []),
              "sources": {"entries": len(sources), "texts": len(texts), "tables": len(files["tables"]),
                          "datafiles": len(files["datafiles"]), "bundles": len(files.get("bundles") or [])},
              "md_only": md_only, "errors": errors, "warnings": warnings}
    dedupe(ledger, cfg)
    map_md_to_entries(ledger)
    ledger["order"] = build_order(ledger, cfg, warnings)
    return ledger


# --------------------------------------------------------------------------- dedupe (Markdown <-> entry)
def _cell(c) -> str:
    return norm_text(str(c)).lower().replace(",", "")


def containment(a: set, b: set) -> float:
    """Share of a's tokens that b holds (1.0 = everything a says is in b)."""
    return len(a & b) / len(a) if a else 0.0


def dedupe(ledger: dict, cfg: dict) -> None:
    """Deterministic, 0 tokens. A Markdown req is a `duplicate` of an entry req when nothing it says is lost:
      - same ref (the heading the entry refs): Dice of tokens >= ledger.dedupeSimilarity or >= 85% of its
        tokens inside the entry req, and every number of it in the entry req; similar but other numbers ->
        `conflict` on both (or settled by ledger.precedence);
      - any entry req (a render of the entries): >= 90% of its tokens inside it, numbers included;
      - a table row whose cells all sit in one row of an entry table."""
    lc = ledger_cfg(cfg)
    thr = float(lc.get("dedupeSimilarity") or 0.75)
    reqs = ledger["reqs"]
    entry_reqs = [q for q in reqs.values() if q["source"] == "entry" and q["class"] in COVER_CLASSES + (DATA,)]
    by_ref, index, rows_index = {}, {}, {}
    for q in entry_reqs:
        q["_tok"] = tokens(q["text"])
        for k in ref_keys(q.get("ref")):
            by_ref.setdefault(k, []).append(q)
        for t in q["_tok"]:
            index.setdefault(t, []).append(q)
        for row in q.get("_rows") or []:
            cells = {_cell(c) for c in (row if isinstance(row, list) else [row]) if _cell(c)}
            for c in cells:
                rows_index.setdefault(c, []).append((cells, q))
    for eid, ctx in (ledger.get("entries") or {}).items():
        for i, text in enumerate([ctx.get("title"), ctx.get("summary"), ctx.get("fantasy")] + list(ctx.get("goals") or [])):
            if text:
                pseudo = {"tag": f"entry {eid} (design intent)", "text": text, "_tok": tokens(text), "ref": ""}
                for t in pseudo["_tok"]:
                    index.setdefault(t, []).append(pseudo)
    df = {t: len(v) for t, v in index.items()}
    prec = [str(p) for p in lc.get("precedence") or []]
    for q in reqs.values():
        if q["source"] != "md" or q.get("status") != "pending":
            continue
        qt = tokens(q["text"])
        if not qt:
            continue
        if q["kind"] == "row":
            cells = {_cell(c.split(": ", 1)[-1]) for c in q["text"].split(" | ")} - {""}
            if len(cells) >= 2:
                probe = min(cells, key=lambda c: len(rows_index.get(c, [])) or 10 ** 9)
                hit = next((t for cs, t in rows_index.get(probe, []) if cells <= cs), None)
                if hit is not None:
                    q.update(status="duplicate", duplicate_of=hit["tag"], auto="row of an entry table")
                    continue
        key = (q["file"].rsplit("/", 1)[-1].lower(), q.get("section") or None)
        cands = list(by_ref.get(key, [])) if key[1] else list(by_ref.get((key[0], None), []))
        best, best_sim = None, 0.0
        for c in cands:
            s = max(dice(qt, c["_tok"]), containment(qt, c["_tok"]) * (thr / 0.85))
            if s > best_sim:
                best, best_sim = c, s
        if best is not None and best_sim >= thr:
            _settle_pair(q, best, prec)
            continue
        rare = sorted(qt, key=lambda t: df.get(t, 10 ** 9))[:3]
        pool = {id(c): c for t in rare for c in index.get(t, [])[:600]}
        best, best_sim = None, 0.0
        for c in pool.values():
            s = containment(qt, c["_tok"])
            if s > best_sim or (s == best_sim and best is not None and len(c["_tok"]) < len(best["_tok"])):
                best, best_sim = c, s
        if best is not None and best_sim >= 0.9 and not numbers_in(q["numbers"], best["text"]):
            q.update(status="duplicate", duplicate_of=best["tag"], auto="render copy of an entry req")
    for q in entry_reqs:
        q.pop("_tok", None)
        q.pop("_rows", None)


def _settle_pair(md: dict, ent: dict, precedence: list) -> None:
    missing = numbers_in(md["numbers"], ent["text"])
    if not missing:
        md.update(status="duplicate", duplicate_of=ent["tag"], auto="same ref, same numbers")
        return
    winner = _precedence_winner(md, ent, precedence)
    if winner is ent:
        md.update(status="duplicate", duplicate_of=ent["tag"], auto=f"conflict settled by ledger.precedence "
                                                                     f"({ent['file']} wins)")
    elif winner is md:
        ent.update(status="duplicate", duplicate_of=md["tag"], auto=f"conflict settled by ledger.precedence "
                                                                     f"({md['file']} wins)")
    else:
        md.setdefault("conflict", [])
        ent.setdefault("conflict", [])
        if ent["tag"] not in md["conflict"]:
            md["conflict"].append(ent["tag"])
        if md["tag"] not in ent["conflict"]:
            ent["conflict"].append(md["tag"])


def _precedence_winner(a: dict, b: dict, precedence: list):
    def rank(q):
        for i, p in enumerate(precedence):
            if fnmatch.fnmatch(q["file"], p) or q["file"].endswith("/" + p.lstrip("*/")) or q["file"] == p:
                return i
        return None
    ra, rb = rank(a), rank(b)
    if ra is None and rb is None or ra == rb:
        return None
    if rb is None or (ra is not None and ra < rb):
        return a
    return b


# --------------------------------------------------------------------------- build order (doc: Chinh P4)
LAYER_RANK = {"gameplay": 0, "content_template": 0, "feature": 1, "game_profile": 3}


def build_order(ledger: dict, cfg: dict, warnings: list) -> list:
    """Entry ids in build order: topological by `contract.requires` (cycles = one group), ties gameplay
    first, then the GDD file order. Markdown / table groups follow (keys `file:<rel>`)."""
    entries = ledger["entries"]
    ids = list(entries)
    known_templates = set(ledger_cfg(cfg).get("templateSystems") or [])
    deps = {}
    for eid in ids:
        d = set()
        for r in entries[eid].get("requires") or []:
            m = re.match(r"^entry:(.+)$", r.strip())
            if not m:
                continue
            target = m.group(1).strip()
            if target in entries:
                if target != eid:
                    d.add(target)
            elif target not in known_templates:
                warnings.append(f"requires-missing: {eid} requires {target} (not in the GDD; add it to "
                                "`ledger.templateSystems` when it is a template system)")
        deps[eid] = d
    comps = _scc(ids, deps)
    comp_of = {n: i for i, c in enumerate(comps) for n in c}
    for c in comps:
        if len(c) > 1:
            warnings.append(f"requires-cycle: {', '.join(sorted(c))} -- built as one group")
    cdeps = {i: {comp_of[d] for n in c for d in deps[n] if comp_of[d] != i} for i, c in enumerate(comps)}
    pos = {eid: i for i, eid in enumerate(ids)}

    def ckey(i):
        c = comps[i]
        return (min(LAYER_RANK.get(entries[n].get("kind"), 2) for n in c), min(pos[n] for n in c))

    done, order, ready = set(), [], sorted([i for i in cdeps if not cdeps[i]], key=ckey)
    waiting = {i: set(d) for i, d in cdeps.items() if d}
    while ready:
        i = ready.pop(0)
        done.add(i)
        order += sorted(comps[i], key=lambda n: (LAYER_RANK.get(entries[n].get("kind"), 2), pos[n]))
        for j, d in list(waiting.items()):
            d.discard(i)
            if not d:
                del waiting[j]
                ready.append(j)
        ready.sort(key=ckey)
    groups = []
    for q in ledger["reqs"].values():
        if q["source"] != "entry" and not q.get("entry") and not q.get("mapped_entry"):
            g = f"file:{q['file']}"
            if g not in groups:
                groups.append(g)
    return order + groups


def _scc(nodes: list, deps: dict) -> list:
    """Tarjan's strongly connected components (iterative), in a stable order."""
    index, low, on, stack, out, counter = {}, {}, set(), [], [], [0]
    for root in nodes:
        if root in index:
            continue
        work = [(root, iter(sorted(deps.get(root, ()))))]
        index[root] = low[root] = counter[0]
        counter[0] += 1
        stack.append(root)
        on.add(root)
        while work:
            node, it = work[-1]
            nxt = next(it, None)
            if nxt is not None:
                if nxt not in index:
                    index[nxt] = low[nxt] = counter[0]
                    counter[0] += 1
                    stack.append(nxt)
                    on.add(nxt)
                    work.append((nxt, iter(sorted(deps.get(nxt, ())))))
                elif nxt in on:
                    low[node] = min(low[node], index[nxt])
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[node])
            if low[node] == index[node]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == node:
                        break
                out.append(comp)
    return out


def group_of(q: dict) -> str:
    """The build-order group of a req: its entry, or `file:<rel>` (a Markdown req mapped to an entry by its
    section rides with that entry)."""
    if q.get("entry"):
        return q["entry"]
    if q.get("mapped_entry"):
        return q["mapped_entry"]
    return f"file:{q['file']}"


def map_md_to_entries(ledger: dict) -> None:
    """A Markdown req under a heading an entry refs rides with that entry in the build order."""
    owner = {}
    for q in ledger["reqs"].values():
        if q["source"] == "entry":
            for k in ref_keys(q.get("ref")):
                if k[1]:
                    owner.setdefault(k, q["entry"])
    for q in ledger["reqs"].values():
        if q["source"] == "md" and q.get("section"):
            e = owner.get((q["file"].rsplit("/", 1)[-1].lower(), q["section"]))
            if e:
                q["mapped_entry"] = e


# --------------------------------------------------------------------------- merge with the previous ledger
def merge(old: dict | None, new: dict, cfg: dict) -> dict:
    """Carry every state of the previous ledger over to the fresh extract: same id -> same req; a changed
    element (same file + field, similar text >= 0.8) -> `pending` with `supersedes`; an old req without a
    pair -> `removed`. Priorities left out of `ledger.include` -> `owner_deferred` (back to `pending` when
    included again)."""
    if old:
        oreqs = old.get("reqs") or {}
        nreqs = new["reqs"]
        unmatched_new = {}
        for rid, q in nreqs.items():
            o = oreqs.get(rid)
            if o is not None:
                auto_dup = q.get("status") == "duplicate" and q.get("auto")
                for k, v in o.items():
                    if k in EXTRACT_KEYS or (k == "status" and auto_dup) or (k == "duplicate_of" and auto_dup):
                        continue
                    q[k] = v
                if auto_dup and o.get("status") not in ("pending", "duplicate", None):
                    q["status"] = o["status"]  # work already done on it outranks the auto duplicate
                    q.pop("duplicate_of", None) if o.get("status") != "duplicate" else None
                if o.get("status") == "duplicate" and not o.get("auto") and not auto_dup:
                    q["status"], q["duplicate_of"] = "duplicate", o.get("duplicate_of")
            else:
                unmatched_new.setdefault((q["file"], q["field"]), []).append(q)
        removed = []
        for rid, o in oreqs.items():
            if rid in nreqs or o.get("status") == "removed":
                continue
            pool = unmatched_new.get((o.get("file"), o.get("field"))) or []
            best, best_r = None, 0.0
            for q in pool:
                if q.get("supersedes"):
                    continue
                r = difflib.SequenceMatcher(None, o.get("text", ""), q["text"]).ratio()
                if r > best_r:
                    best, best_r = q, r
            if best is not None and best_r >= 0.8:
                best["supersedes"] = rid
                best["supersedes_tag"] = o.get("tag")
                best["status"] = "pending"
                best["tasks"] = list(o.get("tasks") or [])
            removed.append(dict(o, status="removed", removed_text=o.get("text", "")[:300]))
        new["removed"] = (old.get("removed") or [])[-500:] + [
            {k: r.get(k) for k in ("id", "tag", "file", "field", "removed_text")} for r in removed]
        for k in LEDGER_CARRY:
            if k in old:
                new[k] = old[k]
    apply_include(new, cfg)
    return new


# what a fresh extract computes (never carried from the old ledger) / ledger-level state that is carried
EXTRACT_KEYS = {"id", "source", "file", "entry", "field", "pos", "class", "kind", "priority", "text", "hash", "ref",
                "numbers", "weight", "storage", "samples", "rows", "header", "heading", "section", "tag",
                "mapped_entry", "feature_entry", "auto", "conflict"}
LEDGER_CARRY = ("followups", "decisions", "unwired", "retire", "owner_inputs", "rounds", "final_clean",
                "final_cycles", "final_run", "adopted", "adopt_p20", "conform_run", "extracted_at", "owner_gate",
                "gate_answers")


def apply_include(ledger: dict, cfg: dict) -> list:
    include = set(ledger_cfg(cfg).get("include") or PRIORITIES)
    changed = []
    for q in ledger["reqs"].values():
        if q["class"] not in (BUILD, CROSSCUT, NOTE, DATA):
            continue
        if q.get("priority") not in include and q.get("status") in ("pending", "partial"):
            q["status"] = "owner_deferred"
            q["cause"] = f"priority {q.get('priority')} not in ledger.include"
            changed.append(q["tag"])
        elif q.get("priority") in include and q.get("status") == "owner_deferred":
            q["status"] = "pending"
            q.pop("cause", None)
            changed.append(q["tag"])
    return changed


def apply_owner_decisions(ledger: dict, cfg: dict, notes: list) -> tuple:
    """`ledger.approvedDeviations` / `rejectedDeviations` (Decision ids like D03): approved -> the reqs it
    deviates become `deviated`; rejected -> back to `pending` and the Decision note leaves the notes.
    Returns (notes kept, [tags changed])."""
    lc = ledger_cfg(cfg)
    approved = {str(x).strip().upper() for x in lc.get("approvedDeviations") or []}
    rejected = {str(x).strip().upper() for x in lc.get("rejectedDeviations") or []}
    changed, kept = [], []
    for n in notes or []:
        d = parse_decision(n)
        if d and d["id"] in rejected:
            continue
        kept.append(n)
    for q in ledger["reqs"].values():
        did = str(q.get("decision") or "").upper()
        if not did:
            continue
        if did in approved and q.get("status") == "awaiting_owner":
            q["status"] = "deviated"
            changed.append(q["tag"])
        elif did in rejected and q.get("status") in ("awaiting_owner", "deviated", "built", "planned", "verified"):
            q["status"] = "pending"
            q["cause"] = f"owner rejected Decision {did}: build what the GDD says"
            q.pop("decision", None)
            changed.append(q["tag"])
    return kept, changed


# --------------------------------------------------------------------------- Decisions (doc: P10)
DECISION_RE = re.compile(r"^\s*Decision(?:\s+(?P<id>D\d{2,3}))?\s*:\s*(?P<body>.*)$", re.I | re.S)
_DEC_TAG_RE = re.compile(r"\[(?P<kind>resolves|deviates)\s*:\s*(?P<tags>[^\]]*)\]", re.I)


def parse_decision(note: str) -> dict | None:
    m = DECISION_RE.match(str(note or ""))
    if not m:
        return None
    body = m.group("body")
    resolves, deviates = [], []
    for t in _DEC_TAG_RE.finditer(body):
        tags = [x.strip() for x in re.split(r"[,\s]+", t.group("tags")) if x.strip()]
        (resolves if t.group("kind").lower() == "resolves" else deviates).extend(tags)
    text = _DEC_TAG_RE.sub("", body).strip()
    return {"id": (m.group("id") or "").upper(), "text": text, "resolves": resolves, "deviates": deviates}


# a Decision written inside another note (earlier plans did that): starts after a sentence end or a line break
_MID_DECISION_RE = re.compile(r"(?:(?<=[.;!?)\]])[ \t]+|\s*\n\s*)(?=Decision(?:\s+D\d{2,3})?\s*:)")


def split_decisions(notes: list) -> list:
    """One Decision per note, at its start: a note that carries `… . Decision: …` inside it is cut there, so
    every Decision gets its own id and the owner can approve or reject it. The text before it stays a note."""
    out = []
    for n in notes or []:
        parts = [p.strip() for p in _MID_DECISION_RE.split(str(n)) if p and p.strip()]
        out += parts if len(parts) > 1 else [n]
    return out


def mid_note_decision(note: str) -> bool:
    return bool(_MID_DECISION_RE.search(str(note or "")))


def decision_ids(notes: list) -> set:
    return {d["id"] for d in (parse_decision(n) for n in notes or []) if d and d["id"]}


def reserved_decision_ids(ledger: dict | None, cfg: dict) -> set:
    """Every Decision id ever used: the ids the ledger has seen, the ones the owner approved or rejected and the
    ones reqs still carry. An id is never given to a second Decision (a rejected D07 would drop the new one)."""
    lc = ledger_cfg(cfg)
    ids = {str(x).strip().upper() for x in (ledger or {}).get("decisions") or []}
    ids |= {str(x).strip().upper() for x in (lc.get("approvedDeviations") or []) + (lc.get("rejectedDeviations") or [])}
    ids |= {str(q.get("decision")).upper() for q in ((ledger or {}).get("reqs") or {}).values() if q.get("decision")}
    return {i for i in ids if re.fullmatch(r"D\d{2,3}", i)}


def next_decision_id(used: set) -> str:
    n = 1
    while f"D{n:02d}" in used:
        n += 1
    return f"D{n:02d}"


def note_core(note: str) -> str:
    """A note without its labels: adding `[resolves: …]` to a kept note does not make it a new note."""
    return norm_text(_DEC_TAG_RE.sub("", str(note or ""))).lower()


FORBIDDEN_GROUPS = {
    "economy": re.compile(r"\b(price|cost|reward|grant|gems?|coins?|crowns?|currency|economy|drop rate|odds|"
                          r"payout|sink|source)\b", re.I),
    "save": re.compile(r"\b(save|persist|migration|playerprefs|cloud save)\b", re.I),
    "backend/IAP/security": re.compile(r"\b(server|backend|receipt|iap|purchase|validat|auth|cheat|trusted|"
                                       r"clock|time source|refund)\b", re.I),
    "core UX": re.compile(r"\b(core loop|controls?|tutorial|ftue|flow|navigation)\b", re.I),
}


def forbidden_group(q: dict, decision_text: str = "") -> str:
    if q.get("field", "").startswith("persistence"):
        return "save"
    if q.get("kind") in ("reset", "touchpoint") or q.get("field") == "implementation.packages":
        return "backend/IAP/security"
    if q.get("kind") in ("param", "table", "produces", "consumes"):
        return "economy"
    text = f"{q.get('text', '')} {decision_text}"
    for name, rx in FORBIDDEN_GROUPS.items():
        if rx.search(text):
            return name
    return ""


# --------------------------------------------------------------------------- planner slice (doc: P2 / P4)
def coverable(q: dict) -> bool:
    return q["class"] in COVER_CLASSES or q["class"] == DATA


def is_stubborn(q: dict, limit: int) -> bool:
    """Planned again `limit` times and still partial: the planner stops getting it (the run names it at the end)."""
    return bool(limit) and q.get("status") == "partial" and int(q.get("partial_count") or 0) >= int(limit)


def plan_slice(ledger: dict, budget: float, max_data: int = 200, partial_limit: int = 0) -> dict:
    """The next reqs the planner must cover or resolve, in build order: `partial` first (with their cause),
    then `pending`; whole groups while the weight budget lasts (a group bigger than the budget is cut).
    Constraint reqs come only when `partial` (a violation conformance found). Data reqs ride with the
    groups of the slice (no weight). The data reqs of a group that has no open build req left have nothing
    to ride with: they come too, as far as the unused part of the budget goes -- otherwise they wait for
    every build req of the GDD, and one build req that cannot be finished starves them for good. A req
    still partial after `partial_limit` tries is left out (it does not hold up the rest)."""
    reqs = ledger["reqs"]
    order = ledger.get("order") or []
    rank = {g: i for i, g in enumerate(order)}
    todo = [q for q in reqs.values() if q.get("status") in ("pending", "partial")
            and not is_stubborn(q, partial_limit)
            and (q["class"] in COVER_CLASSES or q["class"] == DATA or
                 (q["class"] == CONSTRAINT and q.get("status") == "partial"))]
    todo.sort(key=lambda q: (0 if q.get("status") == "partial" else 1, rank.get(group_of(q), 10 ** 6),
                             str(q.get("file")), str(q.get("pos"))))
    picked, weight, groups = [], 0.0, []
    for q in todo:
        if q["class"] == DATA:
            continue
        w = float(q.get("weight") or 0.5)
        g = group_of(q)
        if weight + w > budget and picked:
            break
        picked.append(q)
        weight += w
        if g not in groups:
            groups.append(g)
    gset = set(groups)
    riding = {group_of(q) for q in todo if q["class"] != DATA}  # groups whose data still has a build req to ride with
    data = [q for q in todo if q["class"] == DATA and group_of(q) in gset]
    room = max_data if not picked or budget <= 0 else int(max_data * max(0.0, 1.0 - weight / budget))
    data += [q for q in todo if q["class"] == DATA and group_of(q) not in riding][:max(0, room)]
    return {"build": picked, "data": data[:max_data], "weight": round(weight, 1), "groups": groups}


def req_line(q: dict, limit: int = 0) -> str:
    text = q["text"] if not limit else _short(q["text"], limit)
    bits = [f"[{q['tag']}]", f"({q['kind']}{', ' + q['priority'] if q.get('priority') != 'core' else ''}"
                             f"{', w' + _fmt_w(q.get('weight')) if q['class'] in COVER_CLASSES else ''})", text]
    if q.get("status") == "partial" and q.get("cause"):
        bits.append(f"<<PARTIAL: {_short(q['cause'], 240)}>>")
    elif q.get("last_cause"):
        bits.append(f"<<earlier gap: {_short(q['last_cause'], 240)}>>")
    if q.get("conflict"):
        bits.append(f"<<CONFLICT with {', '.join(q['conflict'])}>>")
    if q.get("ref"):
        bits.append(f"(ref {q['ref']})")
    return " ".join(bits)


def _fmt_w(w) -> str:
    w = float(w or 0)
    return str(int(w)) if w.is_integer() else f"{w:.1f}"


def _short(s, n: int) -> str:
    s = norm_text(s)
    return s if len(s) <= n else s[: n - 1] + "…"


# --------------------------------------------------------------------------- owner gate
def gate_waiting(ledger: dict | None) -> dict | None:
    """The gate of the GDD the campaign stands at (the owner has to play / approve something before the next stage),
    or None. It lapses by itself when the GDD no longer holds an open req that states it."""
    gate = (ledger or {}).get("owner_gate")
    if not gate:
        return None
    open_tags = {q.get("tag") for q in ledger.get("reqs", {}).values() if q.get("status") in ("pending", "partial")}
    return gate if open_tags & set(gate.get("reqs") or []) else None


def answer_gate(ledger: dict, passed: bool, note: str, at: str) -> dict | None:
    """The owner's word on the gate. Passed: its reqs are met and the later stages are planned with a fresh round
    count. Rejected: its reqs stay open and the planner gets the note (fix or drop the gated stage first)."""
    gate = gate_waiting(ledger)
    if gate is None:
        return None
    ledger["gate_answers"] = (ledger.get("gate_answers") or []) + [
        {"reqs": gate["reqs"], "quote": gate["quote"], "answer": "passed" if passed else "rejected",
         "note": norm_text(note), "at": at}]
    ledger.pop("owner_gate", None)
    for q in ledger["reqs"].values():
        if passed and q.get("tag") in gate["reqs"] and q.get("status") in ("pending", "partial"):
            q.update(status="verified", resolved_by=f"owner {at}: {norm_text(note) or 'gate passed'}")
        q.pop("rounds_in_slice", None)
    ledger["final_clean"] = ""
    return gate


# --------------------------------------------------------------------------- outcome (doc 4b)
def counts_by_state(ledger: dict) -> dict:
    out = {s: 0 for s in STATES}
    for q in (ledger or {}).get("reqs", {}).values():
        if q["class"] == WIRING and q["kind"] in GRAPH_KINDS:
            continue
        out[q.get("status", "pending")] = out.get(q.get("status", "pending"), 0) + 1
    return out


def contract_reqs(ledger: dict) -> list:
    """Every req the status contract covers (graph wiring orders the build and has no status)."""
    return [q for q in (ledger or {}).get("reqs", {}).values()
            if not (q["class"] == WIRING and q["kind"] in GRAPH_KINDS) and q.get("status") != "removed"]


def open_followups(ledger: dict) -> list:
    return [f for f in (ledger or {}).get("followups") or [] if f.get("status") != "closed"]


def outcome(ledger: dict, conformance_on: bool = True) -> tuple:
    """(outcome or None, open reqs). DONE: every req verified / duplicate / na_gdd and no open follow-up.
    DONE_WITH_OWNER_ITEMS: nothing left but awaiting_owner + owner states / follow-ups. None: work left."""
    reqs = contract_reqs(ledger)
    ok_final = set(CLEAN_FINAL) | ({"built"} if not conformance_on else set())
    work = [q for q in reqs if q.get("status") not in ok_final and q.get("status") not in OWNER_FINAL
            and q.get("status") != "awaiting_owner"
            and not (not conformance_on and q["class"] == CONSTRAINT and q.get("status") == "pending")]
    if work:
        return None, work
    owner = [q for q in reqs if q.get("status") in OWNER_FINAL or q.get("status") == "awaiting_owner"]
    if owner or open_followups(ledger) or (ledger or {}).get("owner_inputs"):
        return OUTCOME_OWNER, []
    return OUTCOME_DONE, []


# --------------------------------------------------------------------------- P20: deterministic checks
SECURITY_RE = re.compile(r"\b(receipt|server[- ]authoritative|server transaction|server[- ]side|cloud function|"
                         r"validat\w*\s+(?:the\s+)?(?:purchase|receipt)|anti[- ]cheat|trusted (?:time|clock)|"
                         r"server time|refund)\b", re.I)
DEVICE_CLOCK_RE = re.compile(r"\b(?:System\.)?DateTime\s*\.\s*(?:Now|UtcNow|Today)\b")
EMIT_RE = re.compile(r"\b(EmitEvent|Emit|Invoke|TriggerEvent|Raise|Publish|Dispatch|Fire|Broadcast|SendEvent)\b")
LISTEN_RE = re.compile(r"\b(StartListening|AddListener|Subscribe|Listen|Register|On)\b|\+=")
LANGUAGES = {
    "english": "en", "vietnamese": "vi", "spanish": "es", "portuguese": "pt", "brazilian portuguese": "pt-br",
    "indonesian": "id", "thai": "th", "japanese": "ja", "korean": "ko", "german": "de", "french": "fr",
    "chinese": "zh", "russian": "ru", "turkish": "tr", "arabic": "ar", "italian": "it", "hindi": "hi",
    "dutch": "nl", "polish": "pl",
}


_IDENT_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class SourceIndex:
    """Text of the project files the deterministic checks read (lazy, cached by mtime): C# outside the tests
    folder, CSV / JSON / small asset data, prefab / scene YAML. An identifier index (token -> files) keeps a
    check over thousands of files cheap: only the files holding the name are searched."""
    CODE = (".cs",)
    DATA = (".csv", ".tsv", ".json", ".asset", ".txt", ".bytes")
    YAML = (".prefab", ".unity", ".asset")
    MAX_YAML = 4_000_000
    MAX_DATA = 512_000

    def __init__(self, root: Path, source_root: str, tests_rel: str):
        self.root = Path(root)
        self.roots = [self.root / source_root, self.root / "Assets" / "Resources"]
        self.tests = (self.root / tests_rel).resolve()
        self._files = None
        self._cache = {}
        self._tokens = None

    def token_files(self, names) -> list | None:
        """Files holding any of the identifiers (a kebab / spaced name: all of its parts); None = no hint."""
        names = [n for n in names or [] if n]
        if not names:
            return None
        if self._tokens is None:
            self._tokens = {}
            for i, p in enumerate(self.files()):
                for tok in set(_IDENT_TOKEN_RE.findall(self.text(p))):
                    self._tokens.setdefault(tok, set()).add(i)
        hit = set()
        for n in names:
            parts = _IDENT_TOKEN_RE.findall(n)
            if not parts:
                continue
            if len(parts) == 1:
                hit |= self._tokens.get(parts[0], set())
            else:
                sets = [self._tokens.get(x, set()) for x in parts]
                hit |= set.intersection(*sets) if sets else set()
        files = self.files()
        return [files[i] for i in sorted(hit)]

    def files(self) -> list:
        if self._files is None:
            seen, out = set(), []
            for r in self.roots:
                if not r.is_dir():
                    continue
                for p in r.rglob("*"):
                    if not p.is_file() or p.suffix.lower() not in self.CODE + self.DATA + self.YAML:
                        continue
                    rp = p.resolve()
                    if rp in seen or self.tests == rp.parent or self.tests in rp.parents:
                        continue
                    if "Editor" in p.relative_to(r).parts[:-1] and p.suffix.lower() == ".cs":
                        continue  # editor tooling (prefab builders, inspectors) is not the game
                    seen.add(rp)
                    out.append(p)
            self._files = sorted(out)
        return self._files

    def text(self, p: Path) -> str:
        try:
            st = p.stat()
        except OSError:
            return ""
        key = str(p)
        hit = self._cache.get(key)
        if hit and hit[0] == st.st_mtime:
            return hit[1]
        suf = p.suffix.lower()
        if (suf in self.YAML and st.st_size > self.MAX_YAML) or (suf in self.DATA and suf not in self.YAML and
                                                                   st.st_size > self.MAX_DATA * 4) or \
                (suf == ".asset" and st.st_size > self.MAX_DATA):
            return ""
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            t = ""
        self._cache[key] = (st.st_mtime, t)
        return t

    def rel(self, p: Path) -> str:
        return _rel(self.root, p)

    def find(self, pattern: re.Pattern, exts=None, exclude=None, names=None) -> list:
        """[(rel, line)] of every match (names: only files holding one of these identifiers)."""
        out = []
        cand = self.token_files(names)
        for p in (cand if cand is not None else self.files()):
            if exts and p.suffix.lower() not in exts:
                continue
            if exclude and self.rel(p) in exclude:
                continue
            t = self.text(p)
            for m in pattern.finditer(t):
                out.append((self.rel(p), t.count("\n", 0, m.start()) + 1))
        return out

    def first(self, pattern: re.Pattern, exts=None, names=None) -> tuple:
        cand = self.token_files(names)
        for p in (cand if cand is not None else self.files()):
            if exts and p.suffix.lower() not in exts:
                continue
            t = self.text(p)
            m = pattern.search(t)
            if m:
                return self.rel(p), t.count("\n", 0, m.start()) + 1
        return "", 0


def name_variants(name: str) -> list:
    """camelCase / PascalCase / snake_case / kebab-case / UPPER_SNAKE spellings of one identifier."""
    words = [w for w in re.split(r"[^A-Za-z0-9]+|(?<=[a-z0-9])(?=[A-Z])", str(name or "")) if w]
    if not words:
        return []
    low = [w.lower() for w in words]
    out = [name, "".join(w.capitalize() for w in low), low[0] + "".join(w.capitalize() for w in low[1:]),
           "_".join(low), "-".join(low), "_".join(low).upper()]
    return list(dict.fromkeys(v for v in out if v))


def _ident_re(variants: list) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(re.escape(v) for v in variants) + r")(?![A-Za-z0-9_])")


def _event_name(text: str) -> str:
    m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_.:-]*)", text or "")
    return m.group(1) if m else ""


def check_req(q: dict, idx: SourceIndex, ledger: dict, evidence_files: list | None = None,
              param_map: dict | None = None) -> tuple:
    """(verdict, evidence, cause) -- verdict: verified | partial | model | wait. Never `verified` for the
    security / economy group (resetCycle, IAP validation, server transactions) or when unsure."""
    kind = q.get("kind")
    text = q.get("text", "")
    secure = bool(SECURITY_RE.search(text)) or kind == "reset"
    if kind == "reset":
        for rel in evidence_files or []:
            t = idx.text(idx.root / rel)
            m = DEVICE_CLOCK_RE.search(t)
            if m:
                return "partial", f"{rel}:{t.count(chr(10), 0, m.start()) + 1}", (
                    "the reset reads the device clock (DateTime.Now/UtcNow) -- use the trusted/server time source "
                    "the GDD names (TimeManager), never the device clock")
        return "model", "", "resetCycle: what is the time source when offline or the backend is not configured?"
    if kind == "param":
        key = re.sub(r"^key:\s*", "", text.split(";")[0]).strip()
        variants = name_variants(key) + ([param_map[q["tag"]]] if param_map and q["tag"] in param_map else [])
        if not key:
            return "model", "", ""
        rel, line = idx.first(_ident_re(variants), SourceIndex.CODE + SourceIndex.DATA, names=variants)
        if not rel:
            return "model", "", f"param key {key} not found under the source root"
        dm = re.search(r"default:\s*([^;]*)", text)
        nums = numbers_of(dm.group(1), every=True) if dm else []
        body = idx.text(idx.root / rel)
        if nums and numbers_in(nums, body):
            return "model", f"{rel}:{line}", f"default {', '.join(nums)} not next to the key"
        return ("model" if secure else "verified"), f"{rel}:{line}", ""
    if kind in ("event_emit", "event_listen", "event"):
        name = _event_name(text)
        if not name:
            return "model", "", ""
        pat = _ident_re(name_variants(name))
        hits = idx.find(pat, SourceIndex.CODE, names=name_variants(name))
        emit = listen = None
        for rel, line in hits:
            row = idx.text(idx.root / rel).splitlines()[line - 1] if line else ""
            if EMIT_RE.search(row) and emit is None:
                emit = (rel, line)
            if LISTEN_RE.search(row) and listen is None and not EMIT_RE.search(row):
                listen = (rel, line)
        if not hits:
            return "partial", "", f"event {name} is not in the code (outside Tests)"
        if kind == "event_emit":
            if not emit:
                return "partial", f"{hits[0][0]}:{hits[0][1]}", f"event {name} is declared but never emitted"
            if not listen:
                listeners = [x for x in ledger.get("reqs", {}).values() if x.get("kind") == "event_listen"
                             and _event_name(x.get("text")) == name]
                if listeners and all(x.get("status") in ("built", "verified") for x in listeners):
                    return "partial", f"{emit[0]}:{emit[1]}", f"event {name} is emitted but nothing listens"
                return "wait", f"{emit[0]}:{emit[1]}", f"event {name}: listener not built yet"
            return "verified", f"{emit[0]}:{emit[1]}", ""
        if kind == "event_listen":
            if not listen:
                return "partial", f"{hits[0][0]}:{hits[0][1]}", f"nothing listens to event {name}"
            return "verified", f"{listen[0]}:{listen[1]}", ""
        return ("verified", f"{(emit or hits[0])[0]}:{(emit or hits[0])[1]}", "") if emit and listen else \
            ("model", f"{hits[0][0]}:{hits[0][1]}", "")
    if kind == "save_field":
        key = re.sub(r"^key:\s*", "", text.split(";")[0]).strip()
        if not key:
            return "model", "", ""
        if str(q.get("storage") or "").lower() in ("server", "remote"):
            return "model", "", "server-side save field"
        found = []
        for alt in re.split(r"\s*(?:/|,|\bor\b)\s*", key):
            last = re.sub(r"[^A-Za-z0-9_]", "", alt.split(".")[-1])
            if not last:
                continue
            variants = name_variants(last)
            decl = re.compile(r"(?:public|private|protected|internal)?\s*[\w<>\[\],.? ]+\s+(?:" +
                              "|".join(re.escape(v) for v in variants) + r")\s*(?:[;={]|=>)")
            found.append(idx.first(decl, SourceIndex.CODE, names=variants))
        if not found:
            return "model", "", ""
        if not all(rel for rel, _ in found):
            return "partial", "", f"save field {key} is not declared in the player data classes"
        rel, line = found[0]
        if all(_player_data_file(idx, r) for r, _ in found):
            return "verified", f"{rel}:{line}", ""
        return "model", f"{rel}:{line}", "save field declared outside a DataPlayer class with SetupDefaultData"
    if kind == "analytics":
        m = re.match(r"\s*([A-Za-z0-9_.:-]+)\s*(?:\{([^}]*)\})?", text)
        if not m:
            return "model", "", ""
        name = m.group(1)
        params = [p.split(":")[0].strip() for p in (m.group(2) or "").split(",") if p.strip()]
        rel, line = idx.first(re.compile(r"[\"']" + re.escape(name) + r"[\"']"), SourceIndex.CODE, names=[name])
        if not rel:
            return "partial", "", f"analytics event {name} is never logged"
        rows = idx.text(idx.root / rel).splitlines()
        window = "\n".join(rows[max(0, line - 40): line + 40])
        miss = [p for p in params if not re.search(r"(?<![A-Za-z0-9_])" + re.escape(p) + r"(?![A-Za-z0-9_])", window)]
        if miss:
            return "partial", f"{rel}:{line}", f"analytics event {name} misses parameter(s) {', '.join(miss)}"
        return "verified", f"{rel}:{line}", ""
    if kind == "ui_slot":
        name = _event_name(text)
        if not name:
            return "model", "", ""
        rel, line = idx.first(_ident_re(name_variants(name)), SourceIndex.CODE + SourceIndex.YAML,
                              names=name_variants(name))
        if not rel:
            return "partial", "", f"UI slot {name} is in no prefab or UI code"
        return "model", f"{rel}:{line}", ""
    if kind in ("table", "row") and q["class"] == DATA:
        rows = _sample_rows(q)
        if len(rows) < (1 if q.get("kind") == "row" else 2) or not any(
                not _NUM_CELL_RE.fullmatch(c) for r in rows for c in r):
            return "model", "", ""  # numbers alone prove nothing
        for p in idx.files():
            if p.suffix.lower() in SourceIndex.YAML:
                continue  # prefab / scene / asset YAML holds numbers everywhere: no proof of a table
            t = idx.text(p)
            lines = [_row_on_one_line(t, r) for r in rows]
            if all(lines):
                return "verified", f"{idx.rel(p)}:{lines[0]}", ""
        return "model", "", "sample rows of the table are not in one project data file"
    if kind == "csv":
        want = [h.strip().lower() for h in q.get("header") or [] if h.strip()]
        rows = int(q.get("rows") or 0)
        for p in idx.files():
            if p.suffix.lower() not in (".csv", ".tsv"):
                continue
            first = idx.text(p).splitlines()[:1]
            have = [h.strip().lower() for h in (first[0].split("\t" if p.suffix.lower() == ".tsv" else ",")
                                                if first else [])]
            if want and all(h in have for h in want):
                n = max(0, len([l for l in idx.text(p).splitlines() if l.strip()]) - 1)
                if n >= rows:
                    return "verified", f"{idx.rel(p)}:1", ""
                return "partial", f"{idx.rel(p)}:1", f"{idx.rel(p)} has {n} row(s), the GDD table {rows}"
        return "model", "", ""
    if re.search(r"\blanguages?\b", text, re.I):
        langs = launch_languages(text)
        if len(langs) >= 2:
            gaps = localization_gaps(idx, langs)
            if gaps:
                return "partial", "", gaps
    return "model", "", ""


_CLASS_DECL_RE = re.compile(r"\bclass\s+([A-Za-z_]\w*)")


def _player_data_file(idx: SourceIndex, rel: str) -> bool:
    """The file holds save data with defaults: a DataPlayer module with SetupDefaultData, or (EZG) the data
    class of a `DataPlayerBaseGeneric<XData>` module, whose defaults are the field initialisers."""
    text = idx.text(idx.root / rel)
    if "SetupDefaultData" in text:
        return True
    for name in _CLASS_DECL_RE.findall(text):
        pat = re.compile(r"DataPlayerBaseGeneric\s*<\s*" + re.escape(name) + r"\s*>")
        if idx.first(pat, SourceIndex.CODE, names=[name])[0]:
            return True
    return False


_NUM_CELL_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?%?")


def _sample_rows(q: dict) -> list:
    """Per sampled row (first, middle, last) its 2-3 most specific cells: a word cell (4+ letters) when the
    row has one, numbers with 2+ digits. A project file proves the table only when each sampled row's cells
    sit on ONE line of it (a CSV row, an array literal line)."""
    rows = q.get("samples") or []
    if not rows and q.get("kind") == "row":
        rows = [[c.split(": ", 1)[-1] for c in q.get("text", "").split(" | ")]]
    out = []
    for row in rows:
        vals = [str(c).strip() for c in (row if isinstance(row, list) else []) if str(c).strip()]
        vals = [v for v in vals if len(v) <= 40 and not re.fullmatch(r"[-\u2013\u2014.?\s]+", v)]
        nums = [v.replace(",", "") for v in vals if _NUM_CELL_RE.fullmatch(v) and len(v.replace(",", "")) >= 2]
        words = sorted((v for v in vals if not _NUM_CELL_RE.fullmatch(v) and re.search(r"[A-Za-z]{4}", v)),
                       key=len, reverse=True)
        cells = list(dict.fromkeys(words[:1] + nums[:2]))
        if len(cells) >= 2:
            out.append(cells)
    return out


def _sample_cells(q: dict) -> list:
    return [c for row in _sample_rows(q) for c in row]


def _row_on_one_line(text: str, cells: list) -> int:
    """1-based line holding every cell of the row (numbers whole, words case-insensitive), 0 when none."""
    pats = [re.compile(r"(?<![\d.])" + re.escape(c) + r"(?![\d])") if _NUM_CELL_RE.fullmatch(c) else
            re.compile(r"(?<![A-Za-z])" + re.escape(c) + r"(?![A-Za-z])", re.I) for c in cells]
    first = pats[0]
    for m in first.finditer(text):
        a = text.rfind("\n", 0, m.start()) + 1
        b = text.find("\n", m.end())
        line = text[a: b if b != -1 else len(text)]
        if len(line) <= 2000 and all(p.search(line) for p in pats[1:]):
            return text.count("\n", 0, a) + 1
    return 0


def launch_languages(text: str) -> list:
    """Language names a text lists for launch (a clause after 'later' / 'post-launch' does not count)."""
    later = re.compile(r"\b(?:later|post-launch|after launch|v1\.\d|room for)\b")
    t = " ; ".join(c for c in re.split(r"[;.]\s", text.lower()) if not later.search(c))
    found = []
    for name in sorted(LANGUAGES, key=len, reverse=True):
        if re.search(r"\b" + re.escape(name) + r"\b", t) and not any(name in f for f in found):
            found.append(name)
    return found


LANG_ALIASES = {
    "english": ("english", "en"), "vietnamese": ("vietnamese", "vi", "vn"), "spanish": ("spanish", "es"),
    "portuguese": ("portuguese", "pt", "pt-br", "pt_br", "ptbr"),
    "brazilian portuguese": ("brazilian portuguese", "portuguese (brazil)", "pt-br", "pt_br", "ptbr", "portuguese", "pt"),
    "indonesian": ("indonesian", "id", "in"), "thai": ("thai", "thailand", "th"), "japanese": ("japanese", "ja", "jp"),
    "korean": ("korean", "ko", "kr"), "german": ("german", "de"), "french": ("french", "fr"),
    "chinese": ("chinese", "zh", "cn", "zh-cn", "zh_cn", "zhcn", "chinese (simplified)"), "russian": ("russian", "ru"),
    "turkish": ("turkish", "tr"), "arabic": ("arabic", "ar"), "italian": ("italian", "it"), "hindi": ("hindi", "hi"),
    "dutch": ("dutch", "nl"), "polish": ("polish", "pl"),
}


def ezg_localization_table(idx: SourceIndex):
    """(header, rows) of com.ezg.localize data: `LocalizationData/<lang>/<tab>.csv`, each line `key~value`
    (header `key~value`). Rows are keyed `<tab>/<key>`, one column per language folder; None when absent."""
    langs = {}
    for p in idx.files():
        if p.suffix.lower() != ".csv" or p.parent.parent.name.lower() != "localizationdata":
            continue
        lang = p.parent.name.lower()
        col = langs.setdefault(lang, {})
        for i, line in enumerate(idx.text(p).splitlines()):
            line = line.rstrip("\r")
            if not line or (i == 0 and line.lower().startswith("key~")):
                continue
            k, _, v = line.partition("~")
            if k.strip():
                col[f"{p.stem}/{k.strip()}"] = v
    if not langs:
        return None
    order = sorted(langs, key=lambda l: (l != "en", l))
    keys = sorted({k for col in langs.values() for k in col})
    return ["key"] + order, [[k] + [langs[l].get(k, "") for l in order] for k in keys]


def localization_table(idx: SourceIndex):
    """(header, rows) of the project's localization data, None when there is none: the EZG per-language
    folders first, else one CSV with a column per language."""
    ezg = ezg_localization_table(idx)
    if ezg is not None:
        return ezg
    for p in idx.files():
        if p.suffix.lower() == ".csv" and re.search(r"locali[sz]", p.name, re.I):
            rows = list(csv.reader(io.StringIO(idx.text(p))))
            if rows:
                return [h.strip().lower() for h in rows[0]], rows[1:]
    return None


def localization_header(idx: SourceIndex):
    t = localization_table(idx)
    return t[0] if t else None


def localization_gaps(idx: SourceIndex, langs: list) -> str:
    """'' when every launch language has a column filled for (almost) every English key; else what is missing."""
    t = localization_table(idx)
    if t is None:
        return ""
    header, rows = t
    col = {}
    for lang in langs:
        for alias in LANG_ALIASES.get(lang, (lang,)):
            if alias in header:
                col[lang] = header.index(alias)
                break
    missing = [l for l in langs if l not in col]
    base = col.get("english", next(iter(col.values()), None))
    thin = []
    if base is not None:
        keyed = [r for r in rows if len(r) > base and r[base].strip()]
        wordy = [r for r in keyed if len(r[base].strip()) > 3 and re.search(r"[A-Za-z]{3}", r[base])]
        for lang, i in col.items():
            filled = sum(1 for r in keyed if len(r) > i and r[i].strip())
            if keyed and filled < 0.9 * len(keyed):
                thin.append(f"{lang} {filled}/{len(keyed)} filled")
            elif i != base and wordy:
                same = sum(1 for r in wordy if len(r) > i and r[i].strip() == r[base].strip())
                if same > 0.3 * len(wordy):
                    thin.append(f"{lang} {same}/{len(wordy)} identical to English")
    out = []
    if missing:
        out.append(f"no localization column for {', '.join(missing)}")
    if thin:
        out.append(f"untranslated keys: {', '.join(thin)}")
    return "; ".join(out)


def _split_evidence(evidence: str) -> tuple:
    m = re.match(r"^(?P<p>.+?):(?P<l>\d+)(?:-\d+)?$", str(evidence or "").strip().strip("`"))
    return (m.group("p").strip(), int(m.group("l"))) if m else ("", 0)


def evidence_ok(root: Path, evidence: str) -> bool:
    """`path:line` (or `path:line-line`) exists: the file is there and the line is inside it."""
    rel, line = _split_evidence(evidence)
    if not rel or line < 1 or ".." in Path(rel).parts:
        return False
    try:
        with open(Path(root) / rel, encoding="utf-8", errors="replace") as fh:
            n = sum(1 for _ in fh)
    except OSError:
        return False
    return line <= max(n, 1)


def evidence_path(evidence: str) -> str:
    return _split_evidence(evidence)[0]


def file_sha(root: Path, rel: str) -> str:
    try:
        return hashlib.sha1((Path(root) / rel).read_bytes()).hexdigest()[:12]
    except OSError:
        return ""


# --------------------------------------------------------------------------- P12: wiring (report-only first)
PUBLIC_METHOD_RE = re.compile(r"^\+\s*(?:\[[^\]]*\]\s*)*public\s+(?!override\b|class\b|struct\b|enum\b|interface\b|"
                              r"event\b|delegate\b)(?:static\s+|virtual\s+|async\s+|abstract\s+|new\s+)*"
                              r"[\w<>\[\],.? ]+?\s+(?P<name>[A-Za-z_]\w*)\s*\(", re.M)
CONST_RE = re.compile(r"^\+\s*public\s+const\s+string\s+(?P<name>[A-Za-z_]\w*)\s*=", re.M)
UNITY_MESSAGES = {"Awake", "Start", "Update", "LateUpdate", "FixedUpdate", "OnEnable", "OnDisable", "OnDestroy",
                  "OnValidate", "Reset", "OnApplicationPause", "OnApplicationFocus", "OnApplicationQuit",
                  "OnGUI", "OnDrawGizmos", "OnTriggerEnter2D", "OnTriggerExit2D", "OnCollisionEnter2D",
                  "OnPointerClick", "OnPointerDown", "OnPointerUp", "OnBeginDrag", "OnDrag", "OnEndDrag",
                  "ToString", "Equals", "GetHashCode", "Dispose", "Initialize", "Init", "Main"}


def unwired_symbols(diff_text: str, idx: SourceIndex, tests_prefix: str) -> list:
    """[(symbol, file)] of public methods / EventName constants a diff adds that nothing references outside
    the defining file and the tests (C#, prefab / scene / asset YAML: UnityEvent method names, string ids).
    Dev-only consumers ([Button], Cheat_*) do not count."""
    out, cur = [], ""
    added = []
    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            cur = line[6:] if line.startswith("+++ b/") else ""
            continue
        if not cur.endswith(".cs") or cur.startswith(tests_prefix):
            continue
        for rx in (PUBLIC_METHOD_RE, CONST_RE):
            m = rx.match(line)
            if m:
                name = m.group("name")
                cls_name = cur.rsplit("/", 1)[-1][:-3]
                if name in UNITY_MESSAGES or name.startswith("Cheat") or name == cls_name:
                    continue
                added.append((name, cur))
    for name, f in dict.fromkeys(added):
        pat = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])")
        refs = [h for h in idx.find(pat, SourceIndex.CODE + SourceIndex.YAML, exclude={f}, names=[name])
                if not _dev_only(idx, h)]
        if not refs:
            out.append((name, f))
    return out


def _dev_only(idx: SourceIndex, hit: tuple) -> bool:
    rel, line = hit
    rows = idx.text(idx.root / rel).splitlines()
    near = "\n".join(rows[max(0, line - 3): line])
    return "[Button" in near or re.search(r"\bCheat_?\w*\s*\(", rows[line - 1] if line - 1 < len(rows) else "") is not None


# --------------------------------------------------------------------------- P13: retire scan
FEATURE_MARKERS = ("Scripts", "Resources", "CsvConfig", "Visuals")


def feature_dirs(base: Path) -> list:
    """The feature folders under the features root. A child holding a feature layout (Scripts/, Resources/,
    CsvConfig/, Visuals/) or C# of its own is a feature; any other child is a domain bucket (EZG:
    `Features/<Domain>/<Feature>/`) whose children are the features. `_`-prefixed folders (`_Shared`) are
    cross-cutting, never a feature to retire."""
    out = []
    for d in sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))):
        if any((d / m).is_dir() for m in FEATURE_MARKERS) or any(d.glob("*.cs")):
            out.append(d)
            continue
        out += sorted(p for p in d.iterdir() if p.is_dir() and not p.name.startswith(("_", ".")))
    return out


def retire_scan(root: Path, features_root: str, touched: set, idx: SourceIndex) -> list:
    """[{folder, status: reachable|dead, refs}] of the feature folders no campaign task touched."""
    base = Path(root) / features_root
    out = []
    if not base.is_dir():
        return out
    for d in feature_dirs(base):
        rel = _rel(root, d)
        if any(t == rel or t.startswith(rel + "/") for t in touched):
            continue
        classes = set()
        for cs in d.rglob("*.cs"):
            for m in re.finditer(r"\bclass\s+([A-Za-z_]\w*)", idx.text(cs)):
                classes.add(m.group(1))
        refs = 0
        if classes:
            pat = re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(re.escape(c) for c in sorted(classes)[:60]) +
                             r")(?![A-Za-z0-9_])")
            for rel2, _ in idx.find(pat, SourceIndex.CODE):
                if not rel2.startswith(rel + "/"):
                    refs += 1
        out.append({"folder": rel, "status": "reachable" if refs else "dead", "refs": refs})
    return out


# --------------------------------------------------------------------------- config assets (doc: P11)
CONFIG_ASSET_RE = re.compile(r"(supabase|cloudflare|firebase|ads|admob|levelplay|ironsource|applovin|iap|"
                             r"remoteconfig|backend|server|network)", re.I)
EMPTY_FIELD_RE = re.compile(r"^\s{2}(?P<k>[A-Za-z_]*(?:[Uu]rl|URL|[Kk]ey|[Ii]d|ID|[Tt]oken|[Ss]ecret|[Ee]ndpoint|"
                            r"[Aa]pp[A-Za-z]*|[Uu]nit[A-Za-z]*))\s*:\s*(?:''|\"\"|)\s*$", re.M)


SERVICE_WORDS = {
    "supabase": ("supabase",), "cloudflare": ("cloudflare", "worker"), "firebase": ("firebase",),
    "ads": ("rewarded", "interstitial", "banner", "ad unit", "mediation", "admob", "levelplay", "ironsource",
            "applovin", "remove ads"),
    "iap": ("iap", "in-app purchase", "store product", "receipt"), "remoteconfig": ("remote config",),
    "backend": ("server", "backend"), "server": ("server", "backend"), "network": ("server", "backend", "online"),
}


def service_of(asset_name: str) -> str:
    m = CONFIG_ASSET_RE.search(asset_name or "")
    if not m:
        return ""
    key = m.group(1).lower()
    return "ads" if key in ("admob", "levelplay", "ironsource", "applovin") else key


def gaps_for_gdd(gaps: list, corpus: str) -> list:
    """Only the config assets of services the GDD uses (an empty Supabase URL matters only when the game
    has a backend)."""
    low = (corpus or "").lower()
    out = []
    for g in gaps:
        name = g.split(":", 1)[0].rsplit("/", 1)[-1]
        words = SERVICE_WORDS.get(service_of(name), ())
        if any(w in low for w in words):
            out.append(g)
    return out


def config_asset_gaps(root: Path) -> list:
    """['Assets/Resources/Supabase.asset: url, anonKey'] -- SDK / backend config assets with empty required
    fields (an ad unit id, a server URL): values only the owner can give."""
    out = []
    assets = Path(root) / "Assets"
    cands = []
    if assets.is_dir():
        cands += sorted(p for p in assets.glob("*.asset") if CONFIG_ASSET_RE.search(p.name))
        # EZG: config assets sit in the feature tree (`Features/_Shared/Ads/Resources/AdsConfig.asset`)
        cands += sorted(p for p in assets.rglob("*.asset") if CONFIG_ASSET_RE.search(p.name)
                        and "Resources" in p.relative_to(assets).parts[:-1])
    for p in dict.fromkeys(cands):
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "MonoBehaviour:" not in t:
            continue
        empty = [m.group("k") for m in EMPTY_FIELD_RE.finditer(t) if not m.group("k").startswith("m_")]
        if empty:
            line = f"{_rel(root, p)}: {', '.join(dict.fromkeys(empty))}"
            if line not in out:
                out.append(line)
    return out


# --------------------------------------------------------------------------- report (doc: P8)
def coverage_rows(ledger: dict) -> list:
    groups = {}
    for q in contract_reqs(ledger):
        g = q.get("entry") or q["file"]
        row = groups.setdefault(g, {s: 0 for s in STATES})
        row[q.get("status", "pending")] = row.get(q.get("status", "pending"), 0) + 1
    order = {g: i for i, g in enumerate(ledger.get("order") or [])}
    return sorted(groups.items(), key=lambda kv: (order.get(kv[0], order.get("file:" + kv[0], 10 ** 6)), kv[0]))


def render_coverage(ledger: dict, run: dict) -> str:
    """GDD-Coverage.md: every source -> req -> task -> commit -> state, the owner's to-do list, what was
    excluded and why."""
    c = counts_by_state(ledger)
    total = sum(v for k, v in c.items() if k != "removed")
    res, open_work = outcome(ledger, run.get("conformance_on", True))
    lines = ["# GDD coverage — /campaign-simple", "",
             f"Generated {run.get('at', '')} · round {run.get('round', 0)} · ledger of {total} req(s) · "
             f"outcome: **{res or 'in progress'}**", "",
             "| State | Reqs |", "|---|---|"]
    lines += [f"| `{s}` | {c.get(s, 0)} |" for s in STATES if c.get(s)]
    lines += ["", "## By source", "",
              "| Source | verified | built | planned | pending | partial | awaiting_owner | duplicate | na_gdd | "
              "owner_deferred | external_dependency | deviated |", "|---|" + "---|" * 11]
    for g, row in coverage_rows(ledger):
        lines.append(f"| {g} | " + " | ".join(str(row.get(s, 0)) for s in (
            "verified", "built", "planned", "pending", "partial", "awaiting_owner", "duplicate", "na_gdd",
            "owner_deferred", "external_dependency", "deviated")) + " |")
    reqs = contract_reqs(ledger)
    owner = [q for q in reqs if q.get("status") == "awaiting_owner"]
    ext = [q for q in reqs if q.get("status") == "external_dependency"]
    deferred = [q for q in reqs if q.get("status") == "owner_deferred"]
    fus = open_followups(ledger)
    inputs = ledger.get("owner_inputs") or []
    gate = gate_waiting(ledger)
    if gate:
        lines += ["", "## Waiting for the owner", "",
                  f"- {gate.get('ask')}", f"- GDD ({', '.join(gate['reqs'])}): \"{gate.get('quote')}\"",
                  "- Answer: `campaign-simple.py gate pass --note \"…\"` or `gate reject --note \"…\"`, then `start`"]
    lines += ["", "## Owner items", ""]
    if not (owner or ext or deferred or fus or inputs):
        lines.append("- none")
    blocked = [q for q in owner if q.get("blocked_on")]
    owner = [q for q in owner if not q.get("blocked_on")]
    if owner:
        lines.append(f"### Approve or reject (`ledger.approvedDeviations` / `rejectedDeviations`) — {len(owner)}")
        for q in owner[:200]:
            lines.append(f"- {q.get('decision') or '?'} · `{q['tag']}` {q.get('entry') or q['file']}: {_short(q['text'], 160)}")
    if blocked:
        lines.append(f"### Waiting for a follow-up (do it, then `campaign-simple.py followups close <n>`) — {len(blocked)}")
        for q in blocked[:200]:
            lines.append(f"- `{q['tag']}` {q.get('entry') or q['file']}: {_short(q['text'], 120)} — {_short(q['blocked_on'], 160)}")
    if ext:
        lines.append(f"### Values to provide — {len(ext)}")
        for q in ext[:200]:
            lines.append(f"- `{q['tag']}` {q.get('owner_input') or '?'} — {_short(q['text'], 120)}")
    if inputs:
        lines.append("### Empty config fields")
        lines += [f"- {x}" for x in inputs]
    if deferred:
        by = {}
        for q in deferred:
            by[q.get("priority")] = by.get(q.get("priority"), 0) + 1
        lines.append("### Deferred by `ledger.include` — " + ", ".join(f"{k} {v}" for k, v in by.items()))
    if fus:
        lines.append(f"### Follow-ups — {len(fus)} (`campaign-simple.py followups close <n>|--all`)")
        lines += [f"- #{f['n']} {f.get('task', '')}: {_short(f.get('text'), 200)}" for f in fus[:200]]
    if open_work:
        lines += ["", f"## Still open — {len(open_work)}", ""]
        for q in open_work[:300]:
            lines.append(f"- `{q['tag']}` [{q.get('status')}] {q.get('entry') or q['file']} · {q['field']}: "
                         f"{_short(q['text'], 140)}" + (f" — {_short(q.get('cause'), 160)}" if q.get("cause") else ""))
    conflicts = [q for q in reqs if q.get("conflict")]
    if conflicts:
        lines += ["", f"## Conflicts in the GDD — {len(conflicts)}", ""]
        lines += [f"- `{q['tag']}` vs {', '.join(q['conflict'])}: {_short(q['text'], 140)}" for q in conflicts[:100]]
    nonum = [q for q in reqs if q.get("no_number")]
    if nonum:
        lines += ["", "## `no-number` tags (review)", ""]
        lines += [f"- `{q['tag']}` ({q.get('no_number')}): {_short(q['text'], 140)}" for q in nonum[:100]]
    if ledger.get("unwired"):
        lines += ["", "## Unwired (declared, nothing references it outside Tests)", ""]
        lines += [f"- `{u['symbol']}` in {u['file']} (round {u.get('round')})" for u in ledger["unwired"][-200:]]
    if ledger.get("retire"):
        lines += ["", "## Template folders no task touched", ""]
        lines += [f"- {r['folder']}: {r['status']} ({r['refs']} reference(s))" for r in ledger["retire"]]
    lines += ["", "## Excluded from the GDD input", ""]
    lines += [f"- {rel} — {why}" for rel, why in ledger.get("excluded") or []] or ["- none"]
    if ledger.get("outside"):
        lines += ["", "Files outside the GDD folder that entries ref (extracted too): " +
                  ", ".join(ledger["outside"])]
    lines += ["", "Details per req: `requirements.json` next to this file."]
    return "\n".join(lines) + "\n"


def compact_reqs(ledger: dict) -> dict:
    """requirements.json: per req its handle, source, state and links -- no GDD text (the GDD has it)."""
    out = []
    for q in contract_reqs(ledger):
        row = {k: q.get(k) for k in ("tag", "id", "file", "entry", "field", "pos", "class", "kind", "priority",
                                     "status", "tasks", "evidence", "cause", "decision", "duplicate_of",
                                     "owner_input", "conflict", "supersedes_tag") if q.get(k) not in (None, "", [])}
        out.append(row)
    return {"version": LEDGER_VERSION, "counts": counts_by_state(ledger), "reqs": out,
            "followups": ledger.get("followups") or [], "removed": len(ledger.get("removed") or [])}
