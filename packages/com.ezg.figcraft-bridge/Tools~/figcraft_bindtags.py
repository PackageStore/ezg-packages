#!/usr/bin/env python3
"""Write `bind` / `component` tags onto existing FigCraft screens from how the game prefab wires its fields.

  python3 <bridge>/Tools~/figcraft_bindtags.py Screen-A[,Screen-B] --file Design/Screens.figcraft --art-folder Assets/Game/UI/Skin
  python3 <bridge>/Tools~/figcraft_bindtags.py Screen-A --file ... --art-folder ... --write      # write the tags into --file

It reads no builder code, only its result in the game prefab: a dry-run skin (figcraft_skin.py --dry-run --list-fields,
one Unity pass, an open Editor works) reports which game node each layer lands on (`layerMap`) and every serialized field
of a game component that points to a node of the prefab (`fieldRefs`). A field pointing to a node that has a layer ->
a `bind` tag on that layer: `field` (component on the prefab root), `Type.field` (another component), `[i]` for an array
item; the target component type (Transform / Graphic types excluded: images and texts come from the design) -> a
`component` tag, so the skin can make the node again if it is deleted; the component holding the field, when it sits on
a node with a layer, is tagged on that layer too. Existing tags are kept, only missing entries are added. Fields pointing
to nodes with no layer are listed (they stay as they are in the prefab).

Run at the Unity project root. Exit 0 = done (or nothing to add), 1 = a report is missing or figcraft-cli failed,
2 = could not run.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import figcraft_import as fi  # noqa: E402
import figcraft_skin as fs  # noqa: E402

DOC_JSON = "Library/FigCraftBridge/bindtags-convert.json"
NO_COMPONENT = {"Transform", "RectTransform", "GameObject", "Image", "RawImage", "TextMeshProUGUI", "TMP_Text", "Text",
                "TextMeshPro"}
UNMAPPED_SHOWN = 12


def log(msg):
    print(f"[figcraft_bindtags] {msg}", flush=True)


def split_tag(value):
    return [s.strip() for s in (value or "").replace(";", ",").split(",") if s.strip()]


def plan_screen(report, root_name):
    """(tags per layer id, unmapped field lines) from one skin report."""
    layer_of = {}
    for line in report.get("layerMap") or []:
        lid, path = line.split("\t", 1)
        layer_of.setdefault(path, int(lid))
    tags, unmapped = {}, []
    for line in report.get("fieldRefs") or []:
        owner, owner_type, field, index, target, target_type = line.split("\t")
        lid = layer_of.get(target)
        entry = (field if owner == root_name else f"{owner_type}.{field}") + (f"[{index}]" if index != "-1" else "")
        if lid is None:
            unmapped.append(f"{owner_type}.{field}{'' if index == '-1' else f'[{index}]'} -> {target} ({target_type})")
            continue
        t = tags.setdefault(lid, {"bind": [], "component": []})
        if entry not in t["bind"]:
            t["bind"].append(entry)
        if target_type not in NO_COMPONENT and target_type not in t["component"]:
            t["component"].append(target_type)
        owner_lid = layer_of.get(owner)
        if owner != root_name and owner_lid is not None:
            o = tags.setdefault(owner_lid, {"bind": [], "component": []})
            if owner_type not in o["component"]:
                o["component"].append(owner_type)
    return tags, unmapped


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("screens", help="frame names, comma separated")
    ap.add_argument("--file", required=True, help=".figcraft holding the screens; the tags are written here")
    ap.add_argument("--art-folder", required=True, help="passed to figcraft_skin.py (the dry run copies nothing)")
    ap.add_argument("--write", action="store_true", help="write the tags into --file (default: print only)")
    ap.add_argument("--project", default=".", help="Unity project root (default: current folder)")
    ap.add_argument("--settings", default=fi.DEFAULT_SETTINGS, help="bridge settings asset")
    ap.add_argument("--no-import", action="store_true", help="skin from the prefabs imported already")
    ap.add_argument("--build-target", help="-buildTarget for Unity")
    ap.add_argument("--restore", action="append", default=[], help="path Unity rewrites on open: put back from git")
    ap.add_argument("--clean", action="append", default=[], help="path deleted before and after the run")
    ap.add_argument("--keep-name", action="append", default=[], help="game node name never touched (repeatable)")
    ap.add_argument("--output", default=fs.OUT_DIR, help=f"skin report folder (default {fs.OUT_DIR})")
    args = ap.parse_args()
    os.chdir(args.project)
    if not os.path.isdir("Assets") or not os.path.isdir("ProjectSettings"):
        fi.die(2, "not a Unity project root (pass --project)")
    if not os.path.exists(args.file):
        fi.die(2, f"no FigCraft file at {args.file}")
    screens = [s.strip() for s in args.screens.split(",") if s.strip()]
    if not screens:
        fi.die(2, "no screen named")

    cmd = [sys.executable, os.path.join(HERE, "figcraft_skin.py"), ",".join(screens), "--file", args.file,
           "--art-folder", args.art_folder, "--settings", args.settings, "--output", args.output,
           "--dry-run", "--list-fields"]
    cmd += ["--no-import"] if args.no_import else []
    cmd += ["--build-target", args.build_target] if args.build_target else []
    for flag, values in (("--restore", args.restore), ("--clean", args.clean), ("--keep-name", args.keep_name)):
        for v in values:
            cmd += [flag, v]
    log("dry-run skin to list the game fields (one Unity pass)")
    if subprocess.run(cmd, stdout=subprocess.DEVNULL).returncode == 2:
        fi.die(2, "figcraft_skin.py could not run (run it with the same options to see why)")

    doc = fi.load_doc(args.file, DOC_JSON)
    nodes = doc["nodes"]
    steps, total = [], 0
    for screen in screens:
        path = os.path.join(args.output, screen + ".report.json")
        if not os.path.exists(path):
            fi.die(1, f"{screen}: no skin report {path}")
        with open(path, encoding="utf-8") as fh:
            report = json.load(fh)
        root_name = os.path.splitext(os.path.basename(report["game"]))[0]
        tags, unmapped = plan_screen(report, root_name)
        log(f"{screen}: {len(report.get('fieldRefs') or [])} field(s) point into the prefab, {len(tags)} layer(s) get tags")
        for lid, t in sorted(tags.items()):
            pd = nodes[str(lid)].get("plugin_data") or {}
            bind = split_tag(pd.get("bind"))
            comp = split_tag(pd.get("component"))
            new_bind = bind + [b for b in t["bind"] if b not in bind]
            new_comp = comp + [c for c in t["component"] if c not in comp]
            if new_bind == bind and new_comp == comp:
                continue
            data = {"bind": ", ".join(new_bind)}
            if new_comp:
                data["component"] = ", ".join(new_comp)
            print(f"    {nodes[str(lid)]['name']} #{lid}: bind {data['bind']}" + (f" · component {data['component']}" if new_comp else ""))
            steps.append({"command": "node.set", "params": {"ids": [lid], "pluginData": data}})
            total += 1
        # mostly the template's / kit's own wiring (tweens, press feedback) under nodes with no layer: show the first few
        for line in unmapped[:UNMAPPED_SHOWN]:
            print(f"    (no layer) {line}")
        if len(unmapped) > UNMAPPED_SHOWN:
            print(f"    ... {len(unmapped) - UNMAPPED_SHOWN} more field(s) point to nodes with no layer (kept as they are)")
    if not steps:
        log("no new tag")
        return 0
    if not args.write:
        log(f"{total} layer(s) would change; add --write to write {args.file}")
        return 0
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(steps, fh)
    out = args.file + ".bindtags.tmp.figcraft"
    try:
        r = subprocess.run([fi.find_cli(), "run", fh.name, "--in", args.file, "--out", out], capture_output=True, text=True,
                           timeout=fi.CLI_TIMEOUT * 5)
    finally:
        os.unlink(fh.name)
    if r.returncode != 0 or not os.path.exists(out):
        if os.path.exists(out):
            os.remove(out)
        fi.die(1, f"figcraft-cli run failed: {r.stdout[-800:]} {r.stderr[-400:]}")
    os.replace(out, args.file)
    log(f"wrote the tags of {total} layer(s) into {args.file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
