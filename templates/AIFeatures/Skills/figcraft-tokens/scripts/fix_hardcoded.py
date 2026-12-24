#!/usr/bin/env python3
"""Bind hard-coded values in component sets to the closest existing variable, by scope.

  fix_hardcoded.py --file F --sets 5,27 [--threshold 0.85]           dry run: prints applied/skipped
  fix_hardcoded.py --file F --sets 5,27 [--threshold 0.85] --apply   binds and saves the file

Candidates come from each variable's scopes (ALL_FILLS / FRAME_FILL / SHAPE_FILL / TEXT_FILL /
STROKE_COLOR / GAP / CORNER_RADIUS), so a variable with no scopes is never offered. Alias values are skipped.
Review both lists with the user before --apply.
"""
import argparse
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fc_read as fc  # noqa: E402

SEMANTIC_BOOST = 0.1


def candidates(path):
    data = fc.run([{"command": "variable.list", "params": {}}], path)[0]
    cols = {c["id"]: c for c in data["collections"]}
    by_scope = {}
    for v in data["variables"]:
        if v["name"].startswith("_deprecated"):
            continue
        col = cols[v["collection"]]
        val = v["values"].get(col["modes"][0]["id"], {})
        if val.get("type") in ("alias", "VARIABLE_ALIAS") or "alias" in val:
            continue
        c = {"id": v["id"], "name": v["name"], "type": v["resolvedType"], "value": val.get("value"),
             "semantic": bool(re.search(r"semantic|alias|tokens?", col["name"], re.I))}
        for s in v.get("scopes") or []:
            by_scope.setdefault(s, []).append(c)
    return by_scope


def rank_color(hexv, cands):
    rgb, out = fc.hex_rgb(hexv), []
    for c in cands:
        if c["type"] != "color" or not isinstance(c["value"], dict):
            continue
        d = math.dist(rgb, fc.var_rgb(c["value"])) / math.sqrt(3 * 255 * 255) * 100
        out.append((min(1, max(0, 1 - d / 100) + (SEMANTIC_BOOST if c["semantic"] else 0)), c))
    return sorted(out, key=lambda x: -x[0])


def rank_number(val, cands):
    out = []
    for c in cands:
        if c["type"] != "number" or not isinstance(c["value"], (int, float)):
            continue
        s = max(0, 1 - abs(val - c["value"]) / max(val, c["value"], 1))
        out.append((min(1, s + (SEMANTIC_BOOST if c["semantic"] else 0)), c))
    return sorted(out, key=lambda x: -x[0])


def dedupe(cands):
    seen, out = set(), []
    for c in cands:
        if c["id"] not in seen:
            seen.add(c["id"])
            out.append(c)
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--file", required=True)
    a.add_argument("--sets", required=True)
    a.add_argument("--threshold", type=float, default=0.85)
    a.add_argument("--apply", action="store_true")
    args = a.parse_args()
    scope = candidates(args.file)
    sets = [int(s) for s in args.sets.split(",")]
    nodes = fc.tree(args.file, sets)
    applied, skipped, steps = [], [], []

    def decide(i, field, shown, ranked):
        n = nodes[i]
        top = ranked[0] if ranked else None
        if top and top[0] >= args.threshold:
            applied.append({"node": n["name"], "nodeId": i, "property": field, "value": shown,
                            "boundTo": top[1]["name"], "confidence": round(top[0], 2)})
            steps.append({"command": "variable.bind", "params": {"ids": [i], "field": field, "variable": top[1]["id"]}})
        else:
            skipped.append({"node": n["name"], "nodeId": i, "property": field, "value": shown,
                            "reason": "no candidate above threshold" if ranked else "no candidates in scope",
                            "candidates": [{"name": c["name"], "score": round(s, 2)} for s, c in ranked[:3]]})

    for sid in sets:
        if nodes[sid].get("type") not in ("COMPONENT_SET", "COMPONENT"):
            continue
        for v in fc.variants(nodes, sid):
            for i in [v] + fc.descendants(nodes, v, stop_at_instance=True):
                n, bv = nodes[i], nodes[i].get("boundVariables") or {}
                for k, p in enumerate(n.get("fills") or []):
                    if p.get("type") == "solid" and p.get("visible") is not False and not fc.is_bound(bv, "fill", k):
                        base = scope.get("TEXT_FILL", []) if n.get("type") == "TEXT" else \
                            scope.get("FRAME_FILL", []) + scope.get("SHAPE_FILL", [])
                        pool = dedupe(base + scope.get("ALL_FILLS", []))
                        decide(i, "fills/%d/color" % k, p["color"], rank_color(p["color"], pool))
                for k, p in enumerate(n.get("strokes") or []):
                    if p.get("type") == "solid" and p.get("visible") is not False and not fc.is_bound(bv, "stroke", k):
                        decide(i, "strokes/%d/color" % k, p["color"], rank_color(p["color"], scope.get("STROKE_COLOR", [])))
                lay = n.get("layout") or {}
                if lay.get("mode") in ("horizontal", "vertical", "grid"):
                    pad = lay.get("padding") or [0, 0, 0, 0]
                    for side, (_, idx) in fc.PAD_SIDES.items():
                        if pad[idx] and not fc.pad_bound(bv, side):
                            decide(i, side, "%gpx" % pad[idx], rank_number(pad[idx], scope.get("GAP", [])))
                    if lay.get("gap") and "gap" not in bv:
                        decide(i, "gap", "%gpx" % lay["gap"], rank_number(lay["gap"], scope.get("GAP", [])))
                r = n.get("cornerRadius")
                if n.get("type") != "COMPONENT_SET" and isinstance(r, (int, float)) and r > 0 and "cornerRadius" not in bv:
                    decide(i, "cornerRadius", "%gpx" % r, rank_number(r, scope.get("CORNER_RADIUS", [])))
    if args.apply and steps:
        fc.run(steps, args.file, save=True)
    fc.dump({"applied": applied, "skipped": skipped, "written": bool(args.apply and steps),
             "summary": {"applied": len(applied), "skipped": len(skipped), "threshold": args.threshold}})


if __name__ == "__main__":
    main()
