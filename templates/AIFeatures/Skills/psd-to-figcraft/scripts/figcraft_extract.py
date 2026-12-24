#!/usr/bin/env python3
"""Re-measure built screens in a .figcraft file for verify_figma_vs_psd.py.

The FigCraft counterpart of figma_extract.js + figma_extract_save.py: the same extract config
(tables.extract or figma_extract_config.json: pageName, frames {frame name: key}, clipLeafNames,
rowFilter), the same leaf rule, and the same figma_extract_<key>.json files, so the numeric gate
reads them unchanged. Text ink comes from figcraft-build's ink pass (each text exported at 4x, its
alpha bounds measured), because FigCraft reports no render bounds.

    python3 figcraft_extract.py --data-dir <data> [--file <x.figcraft>] [--frames A,B | --keys a,b]
                                [--allow-unknown] [--dry-run]

--file defaults to `figcraft.file` in psd2figma.json (relative to the data dir).
"""
import argparse
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
def _skill_scripts(skill):
    local = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), skill, "scripts")
    return local if os.path.isdir(local) else os.path.expanduser(f"~/.claude/skills/{skill}/scripts")
sys.path.insert(1, _skill_scripts("psd-to-figma"))
sys.path.insert(2, _skill_scripts("figcraft-build"))

from figcraft_mcp import FigcraftMcp  # noqa: E402
from pipeline_config import resolve  # noqa: E402
from figma_extract_gen import load_extract_config, select_frames  # noqa: E402
from figma_extract_save import write_results  # noqa: E402

SLICE_HOSTS = ("FRAME", "INSTANCE", "COMPONENT")
EFFECT = {"dropShadow": "DROP_SHADOW", "innerShadow": "INNER_SHADOW", "layerBlur": "LAYER_BLUR",
          "backgroundBlur": "BACKGROUND_BLUR"}


def is_slice_frame(n):
    kids = n.get("children") or []
    return n.get("type") in SLICE_HOSTS and bool(kids) and all(c.get("name", "").startswith("slice_") for c in kids)


def has_visible_fill(n):
    return any(f.get("visible") is not False for f in (n.get("fills") or []) if isinstance(f, dict))


def font_name(n):
    runs = n.get("styledRuns") or []
    faces = {(r.get("fontFamily"), r.get("fontStyle")) for r in runs if isinstance(r, dict) and r.get("fontFamily")}
    if len(faces) > 1 or not n.get("fontFamily"):
        return "MIXED"
    return {"family": n["fontFamily"], "style": n.get("fontStyle", "Regular")}


def font_size(n):
    runs = n.get("styledRuns") or []
    sizes = {r.get("fontSize") for r in runs if isinstance(r, dict) and r.get("fontSize") is not None}
    return "MIXED" if len(sizes) > 1 else n.get("fontSize")


def text_style_id(n):
    ranges = n.get("textStyleRanges") or []
    ids = {r[2] if len(r) > 2 else None for r in ranges}
    if len(ids) > 1:
        return "MIXED"
    one = next(iter(ids)) if ids else (n.get("styles") or {}).get("text")
    return str(one) if one else ""


def effect(e):
    off = e.get("offset") or [0, 0]
    x, y = (off[0], off[1]) if isinstance(off, list) else (off.get("x", 0), off.get("y", 0))
    return {"type": EFFECT.get(e.get("type"), str(e.get("type", "")).upper()), "visible": e.get("visible") is not False,
            "radius": e.get("radius", 0), "offset": {"x": x, "y": y}}


def collect_clipped_text(n, leaf_name, out):
    if n.get("visible") is False:
        return
    if n.get("type") == "TEXT":
        out.append({"id": str(n["id"]), "name": n.get("name", ""), "type": "TEXT", "parentLeaf": leaf_name,
                    "fontName": font_name(n), "fontSize": font_size(n), "textStyleId": text_style_id(n)})
        return
    for c in n.get("children") or []:
        collect_clipped_text(c, leaf_name, out)


def walk(n, frame, out, clipped, frame_name, config, texts):
    if n.get("visible") is False:
        return
    ab = n.get("absoluteBounds")
    if not ab:
        return
    rf = config.get("rowFilter") or {}
    if frame_name == rf.get("screen") and any(str(n["id"]).startswith(p) for p in rf.get("skipRows", [])):
        return
    rec = {"id": str(n["id"]), "name": n.get("name", ""), "type": n.get("type"),
           "x": ab["x"] - frame["x"], "y": ab["y"] - frame["y"], "w": ab["width"], "h": ab["height"]}
    leaf = is_slice_frame(n) or n.get("name") in (config.get("clipLeafNames") or [])
    if n.get("type") == "TEXT":
        rec["strokeWeight"] = n.get("strokeWeight", 1) if isinstance(n.get("strokeWeight"), (int, float)) else 1
        rec["strokeAlign"] = str(n.get("strokeAlign", "inside")).upper()
        rec["hasVisibleStroke"] = any(s.get("visible") is not False for s in (n.get("strokes") or []) if isinstance(s, dict))
        rec["effects"] = [effect(e) for e in (n.get("effects") or [])]
        rec["fontName"] = font_name(n)
        rec["fontSize"] = font_size(n)
        rec["textStyleId"] = text_style_id(n)
        texts.append((rec, ab))
        out.append(rec)
        return
    if n.get("type") == "RECTANGLE" or leaf or (n.get("type") == "FRAME" and has_visible_fill(n)):
        out.append(rec)
    if leaf:
        for c in n.get("children") or []:
            collect_clipped_text(c, n.get("name", ""), clipped)
        return
    for c in n.get("children") or []:
        walk(c, frame, out, clipped, frame_name, config, texts)


def extract(path, config, measure=None):
    """Returns {key: extract} for config['frames'] read from the .figcraft file at `path`."""
    with FigcraftMcp() as fc:
        fc.call("open_file", {"path": str(path)})
        pages = fc.call("inspect_document", {"allPages": True, "depth": 1, "fields": ["name", "type"]}).get("pages", [])
        page = next((p for p in pages if p.get("name") == config["pageName"]), None)
        if page is None:
            raise SystemExit(f"figcraft_extract: page not found: {config['pageName']}")
        tops = {c.get("name"): c for c in page.get("children") or []}
        for fname in config["frames"]:
            if fname not in tops:
                raise SystemExit(f"figcraft_extract: frame not found on page {config['pageName']}: {fname}")
        trees = {fname: fc.call("get_node", {"id": tops[fname]["id"], "depth": 1000, "maxBytes": 256 * 1024 * 1024})
                 for fname in config["frames"]}
    res, texts = {}, []
    for fname, key in config["frames"].items():
        tree = trees[fname]
        ab = tree["absoluteBounds"]
        nodes, clipped = [], []
        for c in tree.get("children") or []:
            walk(c, ab, nodes, clipped, fname, config, texts)
        res[key] = {"frameId": str(tree["id"]), "frameName": tree.get("name", fname), "frameX": 0, "frameY": 0,
                    "frameW": ab["width"], "frameH": ab["height"], "nodes": nodes, "clippedText": clipped}
    if texts:
        if measure is None:
            from figcraft_build import measure_ink as measure
        with tempfile.TemporaryDirectory() as work:
            ink = measure(str(path), [int(r["id"]) for r, _ in texts], work)
        frame_of = {}
        for key, ex in res.items():
            for r in ex["nodes"]:
                frame_of[r["id"]] = trees[next(f for f, k in config["frames"].items() if k == key)]["absoluteBounds"]
        for rec, ab in texts:
            b = ink.get(int(rec["id"])) or ink.get(rec["id"])
            if not b:
                continue
            fr = frame_of[rec["id"]]
            left, top, right, bottom = b
            rec["inkX"], rec["inkY"] = ab["x"] + left - fr["x"], ab["y"] + top - fr["y"]
            rec["inkW"], rec["inkH"] = right - left, bottom - top
    return res


def main():
    cfg, argv = resolve()
    parser = argparse.ArgumentParser(prog="figcraft_extract.py")
    parser.add_argument("--file")
    parser.add_argument("--frames")
    parser.add_argument("--keys")
    parser.add_argument("--allow-unknown", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    path = args.file or (cfg.settings.get("figcraft") or {}).get("file")
    if not path:
        raise SystemExit("figcraft_extract: pass --file or set figcraft.file in psd2figma.json")
    path = Path(path) if os.path.isabs(path) else (cfg.data_dir / path).resolve()
    if not path.is_file():
        raise SystemExit(f"figcraft_extract: no file {path}")
    ec = load_extract_config(cfg)
    config = dict(ec)
    config["frames"] = select_frames(ec["frames"], args.frames, args.keys)
    data = extract(path, config)
    screens = cfg.load("screens")
    unknown = [k for k in data if k not in screens]
    if unknown and not args.allow_unknown:
        raise SystemExit("figcraft_extract: key(s) not in screens.json: " + ", ".join(unknown)
                         + " (pass --allow-unknown to write anyway)")
    write_results(data, cfg, args.dry_run)


if __name__ == "__main__":
    main()
