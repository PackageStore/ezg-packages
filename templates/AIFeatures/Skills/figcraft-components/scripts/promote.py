#!/usr/bin/env python3
"""Promote repeated screen art into a master, then adopt it on the screens.

  promote.py promote --file F --source ID --name NAME [--to-page Components] [--col W --gutter G]
      A copy of the source becomes a COMPONENT named NAME on --to-page, at the end of its last row (S-10).
      The source stays on the screen for the adopt step. With --col/--gutter it reports the column span.
  promote.py adopt --file F --master ID --targets 40,41 [--apply]
      Replaces each loose copy with an instance of the master, in place (same parent, position and z-order),
      keeping the copy's name. Dry run unless --apply. A target whose size differs from the master, or that
      sits inside an instance, is reported in mismatches and NOT replaced: resizing art is a verify failure.

Adoption writes to the screens: follow it with the screen verify pass and the figcraft-hygiene post-flight.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "figcraft-tokens" / "scripts"))
import fc_read as fc  # noqa: E402


def promote(args):
    f = args.file
    comps = fc.run([{"command": "component.list", "params": {}}], f)[0]
    pid = fc.page_id(f, args.to_page)
    clash = next((c for c in comps if c["name"] == args.name and c.get("page") == pid), None)
    if clash:
        return {"existed": True, "id": clash["id"], "name": args.name}
    hx, hy = fc.s10_home(fc.page_kids(f, pid))
    res = fc.run([{"command": "edit.duplicate", "as": "d", "params": {"ids": [args.source], "dx": 0, "dy": 0}},
                  {"command": "component.create", "as": "m", "params": {"ids": [{"$ref": "d", "field": "ids/0"}]}},
                  {"command": "object.moveToPage", "params": {"ids": [{"$ref": "m"}], "page": pid}},
                  {"command": "node.set", "params": {"ids": [{"$ref": "m"}], "name": args.name, "x": hx, "y": hy, "clip": False}},
                  {"command": "node.get", "params": {"id": {"$ref": "m"}, "fields": ["width", "height"]}}], f, save=True)
    m = res[-1]
    out = {"masterId": m["id"], "name": args.name, "w": round(m["width"]), "h": round(m["height"]), "createdNodeIds": [m["id"]]}
    if args.col and args.gutter is not None:
        spans = [(n, n * args.col + (n - 1) * args.gutter) for n in range(1, 13)]
        match = next((n for n, w in spans if round(w) == round(m["width"])), None)
        out.update(span=match, offGrid=match is None)
        if match is None:
            out["note"] = ("width %d is off the column grid; spans %s. Do not resize an imported master — pin it as debt."
                           % (round(m["width"]), [round(w) for _, w in spans[:6]]))
    return out


def adopt(args):
    f = args.file
    targets = [int(t) for t in args.targets.split(",")]
    got = fc.run([{"command": "node.get", "params": {"id": i, "fields": ["name", "type", "width", "height"]}}
                  for i in [args.master] + targets], f)
    master = got[0]
    if not master or master.get("type") != "COMPONENT":
        return {"error": "%s is not a component" % args.master}
    pages = fc.page_of(f, targets)
    inside = set()
    for pname in set(pages.values()):
        roots = [k["id"] for k in fc.page_kids(f, fc.page_id(f, pname))]
        nodes = fc.tree(f, roots, ["name", "type"])
        inside |= {t for t in targets if t in nodes and fc.in_instance(nodes, t)}
    plan, mismatches = [], []
    for i, t in zip(targets, got[1:]):
        if t is None:
            mismatches.append({"id": i, "why": "not found"})
        elif i in inside:
            mismatches.append({"id": i, "name": t["name"], "why": "inside an instance — edit the master instead"})
        elif (round(t["width"]), round(t["height"])) != (round(master["width"]), round(master["height"])):
            mismatches.append({"id": i, "name": t["name"],
                               "advice": "vector/9-slice master: swap and resize the instance; pinned bitmap art: keep separate or add a variant",
                               "why": "size %dx%d != master %dx%d" % (t["width"], t["height"], master["width"], master["height"])})
        else:
            plan.append({"id": i, "name": t["name"]})
    if not args.apply or not plan:
        return {"dryRun": not args.apply, "planned": plan, "mismatches": mismatches, "masterId": args.master}
    steps = [{"command": "edit.copy", "params": {"ids": [args.master]}},
             {"command": "edit.pasteReplace", "as": "pr", "params": {"ids": [p["id"] for p in plan]}}]
    steps += [{"command": "node.set", "params": {"ids": [{"$ref": "pr", "field": "ids/%d" % k}], "name": p["name"]}}
              for k, p in enumerate(plan)]
    res = fc.run(steps, f, save=True)
    replaced = [{"instanceId": iid, "name": p["name"], "replacedId": p["id"]} for iid, p in zip(res[1]["ids"], plan)]
    return {"dryRun": False, "replaced": replaced, "mismatches": mismatches, "masterId": args.master,
            "createdNodeIds": [r["instanceId"] for r in replaced],
            "next": "run the screen verify pass on every screen touched, then figcraft-hygiene post-flight"}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("mode", choices=["promote", "adopt"])
    a.add_argument("--file", required=True)
    a.add_argument("--source", type=int)
    a.add_argument("--name")
    a.add_argument("--to-page", default="Components")
    a.add_argument("--col", type=float)
    a.add_argument("--gutter", type=float)
    a.add_argument("--master", type=int)
    a.add_argument("--targets")
    a.add_argument("--apply", action="store_true")
    args = a.parse_args()
    if args.mode == "promote":
        if args.source is None or not args.name:
            raise SystemExit("promote: --source and --name are required")
        fc.dump(promote(args))
    else:
        if args.master is None or not args.targets:
            raise SystemExit("adopt: --master and --targets are required")
        fc.dump(adopt(args))


if __name__ == "__main__":
    main()
