#!/usr/bin/env python3
"""Remove exactly the node, variable and collection ids the state ledger supplies, and nothing else.

  cleanup.py --file F [--nodes 12,13] [--variables VariableID:4,VariableID:5] [--collections VariableCollectionId:2]

Never deletes by name or prefix. Ids that no longer exist are reported as missing. Deleting a variable
leaves bound layers with their values and gives aliases of it its values (FigCraft's own behaviour).
Saves the file when something was removed.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "figcraft-tokens" / "scripts"))
import fc_read as fc  # noqa: E402


def split(s):
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--file", required=True)
    a.add_argument("--nodes")
    a.add_argument("--variables")
    a.add_argument("--collections")
    args = a.parse_args()
    nodes = [int(i) for i in split(args.nodes)]
    vl = fc.run([{"command": "variable.list", "params": {}}], args.file)[0]
    have_v = {v["id"]: v["name"] for v in vl["variables"]}
    have_c = {c["id"]: c["name"] for c in vl["collections"]}
    got = fc.run([{"command": "node.get", "params": {"id": i, "fields": ["name", "type"]}} for i in nodes], args.file) if nodes else []
    removed, missing, steps = [], [], []
    for i, n in zip(nodes, got):
        if n is None:
            missing.append(i)
        else:
            removed.append({"id": i, "name": n.get("name"), "type": n.get("type")})
    if removed:
        steps.append({"command": "edit.delete", "params": {"ids": [r["id"] for r in removed]}})
    cols = split(args.collections)
    for v in split(args.variables):
        if v not in have_v:
            missing.append(v)
        elif not any(c == next((x["collection"] for x in vl["variables"] if x["id"] == v), None) for c in cols):
            steps.append({"command": "variable.delete", "params": {"variable": v}})
            removed.append({"id": v, "name": have_v[v], "type": "VARIABLE"})
    for c in cols:
        if c not in have_c:
            missing.append(c)
        else:
            steps.append({"command": "variable.deleteCollection", "params": {"collection": c}})
            removed.append({"id": c, "name": have_c[c], "type": "COLLECTION"})
    if steps:
        fc.run(steps, args.file, save=True)
    fc.dump({"removed": removed, "missing": missing})


if __name__ == "__main__":
    main()
