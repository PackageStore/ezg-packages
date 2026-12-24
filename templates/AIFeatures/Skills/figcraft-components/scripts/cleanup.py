#!/usr/bin/env python3
"""Remove exactly the node ids the state ledger names, and nothing else.

  cleanup.py --file F --ids 12,13,40 [--screens-page Screens]

Never delete by name prefix: a prefix match takes nodes a person made by hand. Refuses a node on the
Screens page (deleting screen art is not cleanup) and a component or set with live instances.
Saves the file when something was removed.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "figcraft-tokens" / "scripts"))
import fc_read as fc  # noqa: E402


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--file", required=True)
    a.add_argument("--ids", required=True)
    a.add_argument("--screens-page", default="Screens")
    args = a.parse_args()
    ids = [int(i) for i in args.ids.split(",")]
    got = fc.run([{"command": "node.get", "params": {"id": i, "fields": ["name", "type"]}} for i in ids], args.file)
    pages = fc.page_of(args.file, ids)
    comps = {c["id"]: c for c in fc.run([{"command": "component.list", "params": {}}], args.file)[0]}
    removed, missing, refused = [], [], []
    for i, n in zip(ids, got):
        if n is None:
            missing.append(i)
            continue
        info = {"id": i, "name": n.get("name"), "type": n.get("type")}
        if pages.get(i) == args.screens_page:
            refused.append(dict(info, why="node is on the %s page — deleting screen art is not cleanup" % args.screens_page))
            continue
        masters = [i] if n["type"] == "COMPONENT" else \
            [k["id"] for k in (n.get("children") or []) if k.get("type") == "COMPONENT"] if n["type"] == "COMPONENT_SET" else []
        live = sum(comps.get(m, {}).get("instances") or 0 for m in masters)
        if live:
            refused.append(dict(info, why="%d live instances" % live))
            continue
        removed.append(info)
    if removed:
        fc.run([{"command": "edit.delete", "params": {"ids": [r["id"] for r in removed]}}], args.file, save=True)
    fc.dump({"removed": removed, "missing": missing, "refused": refused})


if __name__ == "__main__":
    main()
