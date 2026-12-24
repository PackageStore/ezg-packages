#!/usr/bin/env python3
"""Build a component set from a bound base component and a variant matrix, then lay it out.

  variants.py --file F --name Button --base 26 --axes '{"Color": ["Green", "Red"]}' [--description TEXT] [--gap 20] [--pad 30]

The base is a standalone COMPONENT, built and bound first (binding after the set exists is the most common
cause of a set where every variant looks the same). Each other combination is a copy made with
`component.addVariant` from a variant that differs in one axis; per-variant visual changes are the caller's
next step. The LAST axis goes on columns. Refuses more than 30 combinations and a name that already exists.
The set is placed per figcraft-hygiene S-10. Saves the file.
"""
import argparse
import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "figcraft-tokens" / "scripts"))
import fc_read as fc  # noqa: E402

CAP = 30


def vname(axes, combo):
    return ", ".join("%s=%s" % (a, v) for a, v in zip(axes, combo))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--file", required=True)
    a.add_argument("--name", required=True)
    a.add_argument("--base", type=int, required=True)
    a.add_argument("--axes", required=True, help='JSON object {"Axis": ["v1", "v2"]}; the last axis is the column axis')
    a.add_argument("--description")
    a.add_argument("--section", help="optional target family SECTION name or id on the page")
    a.add_argument("--gap", type=float, default=20)
    a.add_argument("--pad", type=float, default=30)
    args = a.parse_args()
    axes = json.loads(args.axes)
    names = list(axes)
    combos = list(itertools.product(*axes.values()))
    if not names:
        raise SystemExit("variants: --axes is empty")
    if len(combos) > CAP:
        fc.dump({"error": "%d combinations exceeds the %d cap" % (len(combos), CAP),
                 "advice": "move an icon axis to instanceSwap, extract a Building-Blocks-* set, or split by the primary axis"})
        return 1
    comps = fc.run([{"command": "component.list", "params": {}}], args.file)[0]
    base = next((c for c in comps if c["id"] == args.base), None)
    if not base or base["type"] != "COMPONENT":
        raise SystemExit("variants: %s is not a component" % args.base)
    clash = [c for c in comps if c["name"] == args.name and c.get("page") == base.get("page")
             and c["type"] in ("COMPONENT_SET", "COMPONENT") and c["id"] != args.base]
    if clash:
        fc.dump({"existed": True, "id": clash[0]["id"], "type": clash[0]["type"], "name": args.name})
        return 0
    if fc.run([{"command": "component.properties", "params": {"id": args.base}}], args.file)[0].get("set"):
        raise SystemExit("variants: the base is already in a set; pass a standalone component")
    steps = [{"command": "node.set", "params": {"ids": [args.base], "name": vname(names, combos[0])}}]
    made = {combos[0]: args.base}
    for k, combo in enumerate(combos[1:], 1):
        src = next(c for c in made if sum(x != y for x, y in zip(c, combo)) == 1)
        axis = next(i for i, (x, y) in enumerate(zip(src, combo)) if x != y)
        ref = made[src] if isinstance(made[src], int) else {"$ref": made[src]}
        steps.append({"command": "component.addVariant", "as": "v%d" % k,
                      "params": {"id": ref, "property": names[axis], "value": combo[axis]}})
        made[combo] = "v%d" % k
    steps.append({"command": "component.properties", "as": "p", "params": {"id": args.base}})
    props = {"name": args.name, "clip": False}
    if args.description:
        props["description"] = args.description
    steps.append({"command": "node.set", "params": dict(props, ids=[{"$ref": "p", "field": "set"}])})
    res = fc.run(steps, args.file, save=True)
    set_id = res[-2]["set"]
    nodes = fc.tree(args.file, [set_id], ["name", "type", "x", "y", "width", "height"])
    vs = fc.variants(nodes, set_id)
    w = max(nodes[v]["width"] for v in vs)
    h = max(nodes[v]["height"] for v in vs)
    lay, positions = [], []
    for v in vs:
        val = dict(p.split("=", 1) for p in (s.strip() for s in nodes[v]["name"].split(",")))
        col = axes[names[-1]].index(val[names[-1]])
        row = 0
        for ax in names[:-1]:
            row = row * len(axes[ax]) + axes[ax].index(val[ax])
        x, y = args.pad + col * (w + args.gap), args.pad + row * (h + args.gap)
        lay.append({"command": "node.set", "params": {"ids": [v], "x": x, "y": y}})
        positions.append({"name": nodes[v]["name"], "x": x, "y": y})
    cols = len(axes[names[-1]])
    rows = len(combos) // cols
    set_w = 2 * args.pad + cols * w + (cols - 1) * args.gap
    set_h = 2 * args.pad + rows * h + (rows - 1) * args.gap
    page_kids = fc.page_kids(args.file, base["page"])
    sections = [k for k in page_kids if k.get("type") == "SECTION"]
    target_sec = None
    if args.section:
        target_sec = next((s for s in sections if str(s["id"]) == str(args.section) or s["name"].lower() == args.section.lower()), None)
    else:
        prefix = args.name.split("-", 1)[0].lower()
        target_sec = next((s for s in sections if s["name"].lower() in (prefix, prefix + "s") or s["name"].lower().startswith(prefix)), None)
    if target_sec is not None:
        sec_kids = fc.page_kids(args.file, target_sec["id"])
        hx, hy = fc.s10_home(sec_kids, exclude={set_id}) if sec_kids else (40, 40)
        lay.append({"command": "node.reparent", "params": {"ids": [set_id], "parent": target_sec["id"]}})
        lay.append({"command": "node.set", "params": {"ids": [set_id], "width": set_w, "height": set_h, "x": hx, "y": hy, "clip": False}})
        lay.append({"command": "object.resizeToFit", "params": {"ids": [target_sec["id"]]}})
    else:
        hx, hy = fc.s10_home(page_kids, exclude={set_id})
        lay.append({"command": "node.set", "params": {"ids": [set_id], "width": set_w, "height": set_h, "x": hx, "y": hy, "clip": False}})
    fc.run(lay, args.file, save=True)
    fc.dump({"componentSetId": set_id, "variantCount": len(vs), "axes": axes, "positions": positions,
             "createdNodeIds": [set_id] + [v for v in vs if v != args.base]})


if __name__ == "__main__":
    sys.exit(main())
