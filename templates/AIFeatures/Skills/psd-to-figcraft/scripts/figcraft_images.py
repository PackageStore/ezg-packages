#!/usr/bin/env python3
"""The FigCraft stand-in for figma_upload.py: FigCraft keys an image by the SHA-256 of its bytes, so
no upload is needed to know it.

    hashes  write image_hashes.json (stem -> sha256) for every PNG in assets_index.json and
            icons_index.json, the table build_plan_gen.py reads (no NO_HASH warning then)
    paths   add `path` (the PNG on disk) to every image op of a build plan, so figcraft-build
            places the image into the .figcraft file during the build

    python3 figcraft_images.py --data-dir <data> hashes [--only a,b]
    python3 figcraft_images.py --data-dir <data> paths --plan <plan.json> [--out <plan.json>]
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

def _skill_scripts(skill):
    local = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), skill, "scripts")
    return local if os.path.isdir(local) else os.path.expanduser(f"~/.claude/skills/{skill}/scripts")
sys.path.insert(0, _skill_scripts("psd-to-figma"))
from pipeline_config import resolve  # noqa: E402

IMAGE_OPS = ("rect", "nineSlice")


def indexed_pngs(cfg):
    """[(stem, path)] from assets_index.json and icons_index.json, as figma_upload.py reads them."""
    items = []
    for name, info in sorted(cfg.load("assets_index.json").items()):
        items.append((name, cfg.path(info["file"])))
    icons = cfg.load_optional("icons_index.json", {})
    for name, info in sorted(icons.items()):
        items.append((name, cfg.path("icons", info["file"])))
    return items


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cmd_hashes(cfg, only):
    out = cfg.path("image_hashes.json")
    table = json.loads(out.read_text()) if out.is_file() else {}
    missing = []
    for stem, path in indexed_pngs(cfg):
        if only and stem not in only:
            continue
        if not path.is_file():
            missing.append(str(path))
            continue
        table[stem] = sha256(path)
    out.write_text(json.dumps(dict(sorted(table.items())), indent=2) + "\n")
    print(f"wrote {out} ({len(table)} images)")
    if missing:
        print("missing PNGs: " + ", ".join(missing), file=sys.stderr)
        return 1
    return 0


def cmd_paths(cfg, plan_path, out_path):
    by_hash = {}
    for _, path in indexed_pngs(cfg):
        if path.is_file():
            by_hash.setdefault(sha256(path), str(path.resolve()))
    plan = json.loads(Path(plan_path).read_text())
    unknown = []
    for op in plan.get("ops", []):
        if op.get("op") in IMAGE_OPS and op.get("hash") and not op.get("path"):
            p = by_hash.get(op["hash"])
            if p:
                op["path"] = p
            else:
                unknown.append(op.get("id"))
    Path(out_path or plan_path).write_text(json.dumps(plan, indent=2) + "\n")
    print(f"wrote {out_path or plan_path}" + (f"; no PNG for ops {', '.join(map(str, unknown))}" if unknown else ""))
    return 1 if unknown else 0


def main():
    cfg, argv = resolve()
    parser = argparse.ArgumentParser(prog="figcraft_images.py")
    sub = parser.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("hashes")
    h.add_argument("--only")
    p = sub.add_parser("paths")
    p.add_argument("--plan", required=True)
    p.add_argument("--out")
    args = parser.parse_args(argv)
    if args.cmd == "hashes":
        return cmd_hashes(cfg, set(args.only.split(",")) if args.only else None)
    return cmd_paths(cfg, args.plan, args.out)


if __name__ == "__main__":
    sys.exit(main())
