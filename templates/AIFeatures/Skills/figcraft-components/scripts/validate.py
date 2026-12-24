#!/usr/bin/env python3
"""Deterministic checks of one component set in a .figcraft file (read-only; no screenshot).

  validate.py --file F --set ID [--expected N]

Checks: variant count against the axis product (holes), duplicate variant names, variants sharing a
position, more than one variant axis (rule 7), property conflicts, generic node names (hygiene S-2),
text without a text style (hygiene V-3), clipping masters (rule 9), unbound visual properties, no description.
"""
import argparse
import re
import sys
from collections import OrderedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "figcraft-tokens" / "scripts"))
import fc_read as fc  # noqa: E402

GENERIC = re.compile(r"^(Frame|Group|Rectangle|Ellipse|Vector|Component|Line|Text)( \d+)?$")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--file", required=True)
    a.add_argument("--set", type=int, required=True)
    a.add_argument("--expected", type=int)
    args = a.parse_args()
    props = fc.run([{"command": "component.properties", "params": {"id": args.set}}], args.file)[0]
    sid = props.get("set") or args.set
    nodes = fc.tree(args.file, [sid], fc.FIELDS)
    st = nodes[sid]
    vs = fc.variants(nodes, sid)
    errors, warnings = [], []
    axes = OrderedDict((p["name"], p.get("options") or []) for p in props["properties"] if p["type"] == "variant")
    product = 1
    for vals in axes.values():
        product *= len(vals)
    if st["type"] == "COMPONENT_SET" and product != len(vs):
        errors.append("variant count %d != axis product %d — the matrix has holes" % (len(vs), product))
    if args.expected is not None and len(vs) != args.expected:
        errors.append("variant count %d != expected %d" % (len(vs), args.expected))
    names = [nodes[v]["name"] for v in vs]
    for n in {x for x in names if names.count(x) > 1}:
        errors.append("duplicate variant name: " + n)
    pos = {(nodes[v]["x"], nodes[v]["y"]) for v in vs}
    if st["type"] == "COMPONENT_SET" and len(pos) < len(vs):
        errors.append("%d variants share a position" % (len(vs) - len(pos)))
    if len(axes) > 1:
        errors.append("%d variant axes (%s) — one axis per set, State counts; nest the others as exposed instances "
                      "unless one axis's recipe reads the other's value" % (len(axes), ", ".join(axes)))
    if props.get("conflicts"):
        errors.append("property conflicts: %s" % props["conflicts"])
    generic, unbound, unstyled, clipping = [], [], [], []
    for v in vs:
        if nodes[v].get("clip"):
            clipping.append({"id": v, "name": nodes[v]["name"]})
        for i in [v] + fc.descendants(nodes, v, stop_at_instance=True):
            n, bv = nodes[i], nodes[i].get("boundVariables") or {}
            if i != v and GENERIC.match(n["name"]):
                generic.append({"id": i, "name": n["name"]})
            for kind in ("fill", "stroke"):
                for k, p in enumerate(n.get(kind + "s") or []):
                    if p.get("type") == "solid" and not fc.is_bound(bv, kind, k):
                        unbound.append({"id": i, "name": n["name"], "prop": "%ss[%d]" % (kind, k)})
            r = n.get("cornerRadius")
            if isinstance(r, (int, float)) and r > 0 and "cornerRadius" not in bv:
                unbound.append({"id": i, "name": n["name"], "prop": "cornerRadius"})
            lay = n.get("layout") or {}
            if lay.get("mode") in ("horizontal", "vertical", "grid") and (lay.get("gap") or 0) > 0 and "gap" not in bv:
                unbound.append({"id": i, "name": n["name"], "prop": "gap"})
            if n.get("type") == "TEXT" and not (n.get("styles") or {}).get("text"):
                unstyled.append({"id": i, "name": n["name"], "chars": (n.get("characters") or "")[:20]})
    if generic:
        errors.append("%d generic node names (hygiene S-2)" % len(generic))
    if unstyled:
        errors.append("%d TEXT nodes without a text style (hygiene V-3)" % len(unstyled))
    if clipping:
        errors.append("%d variants clip content (rule 9; FigCraft components clip by default)" % len(clipping))
    if unbound:
        warnings.append("%d unbound visual properties" % len(unbound))
    desc = fc.descriptions(args.file).get(sid) or ""
    if not desc:
        warnings.append("no description")
    fc.dump({"name": st["name"], "id": sid, "type": st["type"], "variantCount": len(vs),
             "expected": args.expected if args.expected is not None else product, "axes": axes,
             "props": [p["name"] for p in props["properties"]], "description": len(desc),
             "generic": generic, "unbound": unbound[:50], "unstyledText": unstyled, "clipping": clipping,
             "errors": errors, "warnings": warnings, "pass": not errors})


if __name__ == "__main__":
    main()
