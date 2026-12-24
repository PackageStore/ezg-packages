#!/usr/bin/env python3
"""Inventory of a .figcraft file for discovery and resume (read-only).

  inspect.py --file F

Returns pages (with top-level node counts), components and sets by page, variable collections with
modes and variable counts, styles by type, enabled libraries and what the file publishes.
Use the names to rebuild the {name: id} map after a context reset.
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "figcraft-tokens" / "scripts"))
import fc_read as fc  # noqa: E402


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--file", required=True)
    args = a.parse_args()
    comps, varl, styles, libs = fc.run([{"command": "component.list", "params": {}},
                                        {"command": "variable.list", "params": {}},
                                        {"command": "style.list", "params": {}},
                                        {"command": "library.list", "params": {}}], args.file)
    inf = fc.info(args.file)
    pages = {p["id"]: p["name"] for p in inf["pages"]}
    per_col = Counter(v["collection"] for v in varl["variables"])
    fc.dump({
        "name": inf.get("name"),
        "pages": [{"id": p["id"], "name": p["name"], "topLevel": p.get("topLevel"), "nodes": p.get("nodes")} for p in inf["pages"]],
        "components": [{"id": c["id"], "name": c["name"], "type": c["type"], "page": pages.get(c.get("page")),
                        "instances": c.get("instances"), "library": c.get("library")}
                       for c in comps if c["type"] == "COMPONENT_SET" or len(c.get("folder") or []) <= 1],
        "variants": sum(1 for c in comps if c["type"] == "COMPONENT" and len(c.get("folder") or []) > 1),
        "collections": [{"id": c["id"], "name": c["name"], "modes": [m["name"] for m in c["modes"]],
                         "variables": per_col.get(c["id"], 0)} for c in varl["collections"]],
        "variables": [{"id": v["id"], "name": v["name"], "type": v["resolvedType"]} for v in varl["variables"]],
        "styles": [{"id": s["id"], "name": s["name"], "type": s["type"]} for s in styles],
        "libraries": libs,
        "missingFonts": inf.get("missingFonts"),
    })


if __name__ == "__main__":
    main()
