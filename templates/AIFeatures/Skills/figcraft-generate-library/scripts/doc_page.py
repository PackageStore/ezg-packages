#!/usr/bin/env python3
"""Create a documentation page: a 1440-wide auto-layout root, a title, a description and sections.

  doc_page.py --file F --spec page.json [--font Inter] [--emit-batch]

Spec:
{"page": "Foundations", "title": "Foundations", "description": "Tokens and styles.",
 "sections": [
   {"name": "Colors", "swatches": ["color/bg/primary", "color/text/primary"]},
   {"name": "Type", "styles": ["S:1", "S:2"]},
   {"name": "Notes", "text": "Free text."}]}

Swatches are rectangles whose fill is bound to the variable (by name or id), with the name as a label.
Type specimens are text layers with the text style applied. A page of that name that already exists is
refused (check before create). Saves the file; prints the page and frame ids.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "figcraft-tokens" / "scripts"))
import fc_read as fc  # noqa: E402


def text(name, chars, parent, size, style, fill, font):
    return {"command": "text.create", "as": name, "params": {"text": chars, "x": 0, "y": 0, "parent": parent, "name": name,
            "props": {"fontFamily": font, "fontStyle": style, "fontSize": size, "fill": fill, "sizingH": "fill"}}}


def steps_for(spec, font):
    s = [{"command": "page.add", "as": "page", "params": {"name": spec["page"]}},
         {"command": "page.select", "params": {"id": {"$ref": "page"}}},
         {"command": "page.setBackground", "params": {"id": {"$ref": "page"}, "color": "#222222"}},
         {"command": "node.create", "as": "root", "params": {"type": "frame", "name": spec["page"], "x": 0, "y": 0, "width": 1440,
          "height": 100, "props": {"layout": "vertical", "gap": 80, "padding": [80, 80, 120, 80], "sizingV": "hug", "fill": "#2C2C2C", "clip": False}}},
         {"command": "node.create", "as": "header", "params": {"type": "frame", "name": "Header", "parent": {"$ref": "root"},
          "props": {"layout": "vertical", "gap": 12, "fills": [], "sizingH": "fill", "sizingV": "hug", "clip": False}}},
         text("Title", spec["title"], {"$ref": "header"}, 40, "Bold", "#F5F5F5", font)]
    if spec.get("description"):
        s.append(text("Description", spec["description"], {"$ref": "header"}, 16, "Regular", "#CCCCCC", font))
    for k, sec in enumerate(spec.get("sections", [])):
        sid = "sec%d" % k
        s.append({"command": "node.create", "as": sid, "params": {"type": "frame", "name": "Section-" + sec["name"].replace(" ", "-"),
                  "parent": {"$ref": "root"}, "props": {"layout": "vertical", "gap": 20, "fills": [], "sizingH": "fill", "sizingV": "hug", "clip": False}}})
        s.append(text("Heading-%d" % k, sec["name"], {"$ref": sid}, 24, "Bold", "#F5F5F5", font))
        if sec.get("text"):
            s.append(text("Text-%d" % k, sec["text"], {"$ref": sid}, 16, "Regular", "#D4D4D4", font))
        if sec.get("swatches"):
            row = "row%d" % k
            s.append({"command": "node.create", "as": row, "params": {"type": "frame", "name": "Swatches", "parent": {"$ref": sid},
                      "props": {"layout": "horizontal", "gap": 16, "wrap": True, "fills": [], "sizingH": "fill", "sizingV": "hug", "clip": False}}})
            for j, var in enumerate(sec["swatches"]):
                cell, sw = "cell%d-%d" % (k, j), "sw%d-%d" % (k, j)
                s.append({"command": "node.create", "as": cell, "params": {"type": "frame", "name": "Swatch", "parent": {"$ref": row},
                          "props": {"layout": "vertical", "gap": 8, "fills": [], "sizingH": "hug", "sizingV": "hug", "clip": False}}})
                s.append({"command": "node.create", "as": sw, "params": {"type": "rectangle", "name": "Chip", "parent": {"$ref": cell},
                          "width": 120, "height": 80, "props": {"cornerRadius": 8, "stroke": "#555555"}}})
                s.append({"command": "variable.bind", "params": {"ids": [{"$ref": sw}], "field": "fill", "variable": var}})
                s.append(text("Label-%d-%d" % (k, j), var, {"$ref": cell}, 12, "Regular", "#CCCCCC", font))
                s[-1]["params"]["props"].pop("sizingH")
        for j, st in enumerate(sec.get("styles", [])):
            t = "spec%d-%d" % (k, j)
            s.append(text(t, "The quick brown fox", {"$ref": sid}, 16, "Regular", "#F5F5F5", font))
            s.append({"command": "style.apply", "params": {"ids": [{"$ref": t}], "style": st}})
    return s


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--spec", required=True)
    a.add_argument("--file")
    a.add_argument("--font", default="Inter")
    a.add_argument("--emit-batch", action="store_true")
    args = a.parse_args()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    steps = steps_for(spec, args.font)
    if args.emit_batch:
        print(json.dumps(steps, indent=1))
        return
    if not args.file:
        raise SystemExit("doc_page: --file or --emit-batch is required")
    if Path(args.file).exists() and any(p["name"] == spec["page"] for p in fc.info(args.file)["pages"]):
        fc.dump({"existed": True, "page": spec["page"]})
        return
    res = fc.run(steps, args.file, save=True)
    ids = {c["as"]: r.get("id") for c, r in zip(steps, res) if c.get("as") in ("page", "root") or c.get("as", "").startswith("sec")}
    fc.dump({"page": ids.pop("page"), "root": ids.pop("root"), "sections": list(ids.values())})


if __name__ == "__main__":
    main()
