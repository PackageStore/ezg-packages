#!/usr/bin/env python3
"""Component coverage of one page of a .figcraft file (read-only).

  coverage.py --file F --page Components   -> mode components: sets, variants, axes, props, descriptions, loose top-level
  coverage.py --file F --page Screens      -> mode screens: per screen node / instance / free-node counts, grid style,
                                              repeated free nodes grouped by name stem + size + type

A page that holds any component or set reads as a components page.
"""
import argparse
import re
import sys
from collections import OrderedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "figcraft-tokens" / "scripts"))
import fc_read as fc  # noqa: E402

FIELDS = ["name", "type", "width", "height", "description", "componentPropertyDefinitions", "styles"]


def _collect_roots(top_kids, nodes, target_types):
    out = []

    def walk(ids):
        for i in ids:
            n = nodes.get(i)
            if not n:
                continue
            t = n.get("type")
            if t == "SECTION":
                walk(n.get("kids", []))
            elif t in target_types:
                out.append(i)

    walk([k["id"] for k in top_kids])
    return out


def components_mode(path, pid, page):
    kids = fc.page_kids(path, pid)
    top = [k for k in kids if k["type"] in ("COMPONENT_SET", "COMPONENT", "SECTION")]
    nodes = fc.tree(path, [k["id"] for k in top], FIELDS) if top else {}
    roots = _collect_roots(top, nodes, ("COMPONENT_SET", "COMPONENT"))
    descs = fc.descriptions(path) if roots else {}
    sets = []
    for r in roots:
        n = nodes[r]
        vs = fc.variants(nodes, r)
        axes = OrderedDict()
        if n["type"] == "COMPONENT_SET":
            for v in vs:
                for pair in nodes[v]["name"].split(","):
                    k, _, val = pair.partition("=")
                    if val:
                        axes.setdefault(k.strip(), [])
                        if val.strip() not in axes[k.strip()]:
                            axes[k.strip()].append(val.strip())
        props = set((n.get("componentPropertyDefinitions") or {}).keys())
        for v in vs:
            props |= set((nodes[v].get("componentPropertyDefinitions") or {}).keys())
        desc = descs.get(r) or ""
        sets.append({"id": r, "name": n["name"], "type": n["type"], "w": round(n["width"]), "h": round(n["height"]),
                     "variantCount": len(vs), "variants": [nodes[v]["name"] for v in vs] if n["type"] == "COMPONENT_SET" else None,
                     "axes": list(axes), "props": sorted(props), "hasDesc": bool(desc), "descLen": len(desc)})
    return {"mode": "components", "page": {"id": pid, "name": page}, "setCount": len(sets),
            "totalVariants": sum(s["variantCount"] for s in sets), "sets": sets,
            "looseTopLevel": [{"id": k["id"], "name": k["name"], "type": k["type"], "w": round(k["width"]),
                               "h": round(k["height"])} for k in kids
                              if k["type"] not in ("COMPONENT_SET", "COMPONENT", "SECTION")]}


def screens_mode(path, pid, page):
    top = [k for k in fc.page_kids(path, pid) if k.get("type") in ("FRAME", "SECTION", "GROUP", "INSTANCE")]
    nodes = fc.tree(path, [k["id"] for k in top], FIELDS + ["grids"]) if top else {}
    screen_ids = _collect_roots(top, nodes, ("FRAME", "GROUP", "INSTANCE"))
    screens, groups = [], OrderedDict()
    for sid in screen_ids:
        s = nodes[sid]
        all_ids = fc.descendants(nodes, sid)
        inst = free = 0
        for i in all_ids:
            n = nodes[i]
            nested = fc.in_instance(nodes, i)
            if n.get("type") == "INSTANCE" and not nested:
                inst += 1
            if nested or n.get("type") == "INSTANCE":
                continue
            free += 1
            stem = re.sub(r"[ _-]?\d+$", "", n["name"])
            key = (stem, round(n["width"]), round(n["height"]), n["type"])
            groups.setdefault(key, []).append({"screen": s["name"], "id": i})
        st = nodes[s["id"]]
        screens.append({"screen": s["name"], "id": s["id"], "totalNodes": len(all_ids), "topLevelInstances": inst,
                        "freeNodes": free, "gridStyle": bool((st.get("styles") or {}).get("grid")),
                        "grids": len(st.get("grids") or [])})
    cands = []
    for (stem, w, h, t), hits in groups.items():
        if len(hits) < 2:
            continue
        uniq = list(OrderedDict.fromkeys(h_["screen"] for h_ in hits))
        cands.append({"name": stem, "type": t, "size": "%dx%d" % (w, h), "count": len(hits), "screens": uniq,
                      "crossScreen": len(uniq) > 1, "nodeIds": [h_["id"] for h_ in hits]})
    cands.sort(key=lambda c: -c["count"])
    return {"mode": "screens", "page": {"id": pid, "name": page}, "screens": screens,
            "crossScreenCandidates": [c for c in cands if c["crossScreen"]],
            "sameScreenRepeats": [c for c in cands if not c["crossScreen"]]}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--file", required=True)
    a.add_argument("--page", required=True)
    args = a.parse_args()
    pid = fc.page_id(args.file, args.page)
    comps = fc.run([{"command": "component.list", "params": {}}], args.file)[0]
    on_page = any(c.get("page") == pid for c in comps)
    fc.dump(components_mode(args.file, pid, args.page) if on_page else screens_mode(args.file, pid, args.page))


if __name__ == "__main__":
    main()
