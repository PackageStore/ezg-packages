#!/usr/bin/env python3
"""Skin target mode, headless: apply imported FigCraft screens onto the game prefabs their frames name.

  python3 <bridge>/Tools~/figcraft_skin.py Screen-Revive[,Screen-...] --art-folder Assets/Game/UI/Skin
  python3 <bridge>/Tools~/figcraft_skin.py Screen-Revive --art-folder ... --no-import --dry-run

Tags (FigCraft plugin data): the frame's `unity` = game prefab path, `unityKeep` = game nodes left as they are
(comma separated); a layer's `unity` = game node path from the prefab root, or relative to the nearest tagged
ancestor; a layer's `skin = rect` = take only the rect; `component` = components the game node must have; `bind` =
serialized fields it fills (`field`, `field[i]`, `field[]`, `Type.field`). A tagged layer whose game node is missing
makes it (unless --no-create); nodes skinned from a layer now gone are listed, and with --prune off|delete turned off
or deleted. Steps: import the screens (figcraft_import.py, unless
--no-import) -> job JSON from `figcraft-cli convert` -> Unity batch FigCraftBridge.Editor.Skin.FigCraftSkin.Run ->
put back what Unity rewrote -> print the reports (<output>/<screen>.report.json). Exit 0 only when every tagged layer
was found in both prefabs, every bind was set and the game prefabs keep no reference into the import folder; 1 when a screen failed;
2 when it could not run. Run at the Unity project root with no Editor open on it.
"""
import argparse
import collections
import json
import os
import subprocess
import sys
import time

# Tools~ sits in the package cache: write no __pycache__ there
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figcraft_import as fi  # noqa: E402

METHOD = "FigCraftBridge.Editor.Skin.FigCraftSkin.Run"
OUT_DIR = "Library/FigCraftBridge/skin"
DOC_JSON = "Library/FigCraftBridge/skin-convert.json"
DEFAULT_TIMEOUT = 300


def log(msg):
    print(f"[figcraft_skin] {msg}", flush=True)


def frame_rect(nodes, nid, frame_id):
    """Rect of a layer in frame coordinates (summed translations; rotation dropped)."""
    x = y = 0.0
    cur = nodes[str(nid)]
    rotated = False
    while cur["id"] != frame_id:
        t = cur.get("transform") or [1, 0, 0, 1, 0, 0]
        if abs(t[1]) > 1e-4 or abs(t[2]) > 1e-4:
            rotated = True
        x += t[4]
        y += t[5]
        cur = nodes[str(cur["parent"])]
    return x, y, float(nodes[str(nid)]["width"]), float(nodes[str(nid)]["height"]), rotated


def build_screen(doc, frame, prefab_folder, keep_names):
    nodes = doc["nodes"]
    pd = frame.get("plugin_data") or {}
    game = pd.get("unity")
    if not game or not game.endswith(".prefab"):
        raise ValueError(f"{frame['name']}: the frame has no plugin_data unity = game prefab path")
    if not os.path.exists(game):
        raise ValueError(f"{frame['name']}: no game prefab {game}")
    keep = [k.strip() for k in (pd.get("unityKeep") or "").split(",") if k.strip()]

    out = []

    def walk(nid, parent_id, anchor_id, nth, depth):
        n = nodes[str(nid)]
        npd = n.get("plugin_data") or {}
        unity = "" if nid == frame["id"] else (npd.get("unity") or "")
        x, y, w, h, rotated = frame_rect(nodes, nid, frame["id"])
        style = n.get("style") or {}
        out.append({
            "id": nid, "parent": parent_id, "name": n["name"], "type": n["type"], "nth": nth, "depth": depth,
            "unity": unity, "anchor": anchor_id if unity else 0, "skin": npd.get("skin") or "",
            "component": npd.get("component") or "", "bind": npd.get("bind") or "",
            "fontFamily": style.get("font_family") or "", "fontStyle": style.get("font_style") or "",
            "x": x, "y": y, "w": w, "h": h, "rotated": rotated, "visible": n.get("visible", True),
        })
        child_anchor = nid if (unity or nid == frame["id"]) else anchor_id
        seen = {}
        for c in n.get("children") or []:
            name = nodes[str(c)]["name"]
            k = seen.get(name, 0)
            seen[name] = k + 1
            walk(c, nid, child_anchor, k, depth + 1)

    walk(frame["id"], 0, 0, 0, 0)
    return {"screen": frame["name"], "imported": os.path.join(prefab_folder, frame["name"] + ".prefab"),
            "game": game, "keep": keep, "keepNames": keep_names, "nodes": out}


def design_size(frames, arg):
    """--design WxH, else the most common frame size on the screens page."""
    if arg:
        w, h = arg.lower().split("x")
        return float(w), float(h)
    sizes = collections.Counter((round(f["width"]), round(f["height"])) for f in frames)
    return tuple(float(v) for v in sizes.most_common(1)[0][0]) if sizes else (1080.0, 2400.0)


def print_report(output, screen):
    path = os.path.join(output, screen + ".report.json")
    if not os.path.exists(path):
        log(f"{screen}: no report {path}")
        return False, None
    with open(path, encoding="utf-8") as fh:
        r = json.load(fh)
    c = r["counts"]
    log(f"{screen} -> {r['game']}{' (dry run)' if r.get('dryRun') else ''}")
    print(f"    layers {c['nodes']} · tagged {c['mapped']} (game nodes {c['gameTargets']}, by id {c.get('matchedById', 0)})"
          f" · made {c.get('created', 0)} · components added {c.get('componentsAdded', 0)} · bound {c.get('bound', 0)}"
          f" · orphans {c.get('orphans', 0)} (pruned {c.get('pruned', 0)}) · rects {c['rects']}"
          f" (layout {c['layoutDriven']}) · graphics {c['graphics']} · texts {c['texts']} · decor {c['decor']}"
          f" · off {c['disabled']} · clear touch areas {c['clearRaycast']} · assets copied {c['assetsCopied']}"
          f" (reused {c['assetsReused']}) · max rect error {c['maxRectError']:.1f} px")
    for key, title in (("unresolved", "NOT FOUND"), ("bindErrors", "BIND / COMPONENT ERRORS"),
                       ("leftRefs", "STILL REFERENCES THE IMPORT FOLDER"), ("unbound", "[FigBind] fields left empty"),
                       ("orphans", "nodes whose layer is gone or untagged"), ("created", "made"), ("bindings", "bound"),
                       ("warnings", "warnings"), ("layout", "layout"), ("disabledList", "turned off"),
                       ("clearRaycastList", "clear touch areas")):
        items = r.get(key) or []
        if items:
            print(f"    {title} ({len(items)}):")
            for it in items[:40]:
                print("      " + it)
    return r.get("ok", False), r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("screens", help="frame names, comma separated")
    ap.add_argument("--art-folder", required=True, help="tracked folder the skinned prefabs' assets are copied to")
    ap.add_argument("--project", default=".", help="Unity project root (default: current folder)")
    ap.add_argument("--settings", default=fi.DEFAULT_SETTINGS, help="bridge settings asset")
    ap.add_argument("--file", help="the .figcraft (default: the settings asset's)")
    ap.add_argument("--no-import", action="store_true", help="skin from the prefabs imported already")
    ap.add_argument("--dry-run", action="store_true", help="match and report only, write no prefab or asset")
    ap.add_argument("--keep-name", action="append", default=[],
                    help="game node name never touched anywhere in the prefab (repeatable)")
    ap.add_argument("--design", help="design frame WxH for screen anchors and FrameFit (default: most common frame size)")
    ap.add_argument("--wrap-min-lines", type=float, default=0.0,
                    help="text boxes at least this many font sizes tall wrap in the game (0 = FigCraft's wrap mode)")
    ap.add_argument("--no-create", action="store_true",
                    help="a tagged layer whose game node is missing stays unresolved (default: the node is made)")
    ap.add_argument("--prune", choices=["off", "delete"],
                    help="game nodes skinned from a layer that is now gone: turn off or delete (default: report only)")
    ap.add_argument("--output", default=OUT_DIR, help="report folder")
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    ap.add_argument("--unity", help="Unity binary")
    ap.add_argument("--build-target", help="-buildTarget for Unity")
    ap.add_argument("--restore", action="append", default=[], help="path Unity rewrites on open: put back from git")
    ap.add_argument("--clean", action="append", default=[], help="path deleted before and after the run")
    ap.add_argument("--json", help="also write the result to this file")
    args = ap.parse_args()
    os.chdir(args.project)
    if not os.path.isdir("Assets") or not os.path.isdir("ProjectSettings"):
        fi.die(2, "not a Unity project root (pass --project)")
    screens = [s.strip() for s in args.screens.split(",") if s.strip()]
    if fi.editor_open():
        fi.die(2, "an Editor holds this project (Temp/UnityLockfile): close it, or call FigCraftSkin.SkinJson inside it")

    fields = fi.read_settings(args.settings)
    file = args.file or fields.get("FigCraftFile") or ""
    page = fields.get("ScreensPageName") or "Screens"
    import_root = (fields.get("AssetsRootFolder") or "Assets/_Project/UI").rstrip("/")
    if not file:
        fi.die(2, "the settings asset names no FigCraft file (pass --file)")

    t_all = time.time()
    if not args.no_import:
        cmd = [sys.executable, os.path.join(fi.HERE, "figcraft_import.py"), ",".join(screens), "--settings", args.settings]
        for flag, value in (("--file", args.file), ("--unity", args.unity), ("--build-target", args.build_target)):
            if value:
                cmd += [flag, value]
        for p in args.restore:
            cmd += ["--restore", p]
        for p in args.clean:
            cmd += ["--clean", p]
        log("import " + ",".join(screens))
        code = subprocess.run(cmd).returncode
        if code == 2:
            fi.die(2, "figcraft_import.py could not run")
        if code != 0:
            log(f"figcraft_import.py exit {code} (visual check below threshold?) — skinning from the prefabs it wrote")

    doc = fi.load_doc(file, DOC_JSON)
    all_frames = fi.screen_nodes(doc, page)
    frames = {f["name"]: f for f in all_frames}
    design_w, design_h = design_size(all_frames, args.design)
    folder = fi.screen_prefab_folder(fields)
    job = {"output": args.output, "artFolder": args.art_folder.rstrip("/"), "importRoot": import_root,
           "dryRun": args.dry_run, "designWidth": design_w, "designHeight": design_h,
           "wrapMinLines": args.wrap_min_lines, "create": not args.no_create, "prune": args.prune or "", "screens": []}
    for s in screens:
        if s not in frames:
            fi.die(2, f"no frame {s} on page {page}")
        try:
            item = build_screen(doc, frames[s], folder, args.keep_name)
        except ValueError as e:
            fi.die(2, str(e))
        if not os.path.exists(item["imported"]):
            fi.die(2, f"no imported prefab {item['imported']} (drop --no-import)")
        job["screens"].append(item)
    os.makedirs(args.output, exist_ok=True)
    for s in screens:
        p = os.path.join(args.output, s + ".report.json")
        if os.path.exists(p):
            os.remove(p)
    job_path = os.path.join(args.output, "job.json")
    with open(job_path, "w", encoding="utf-8") as fh:
        json.dump(job, fh, ensure_ascii=False, indent=1)

    fi.remove(args.clean + ["Temp/__Backupscenes"])
    restore_paths = args.restore + [args.settings]
    clean_before = fi.dirty(restore_paths)
    os.makedirs(fi.LOG_DIR, exist_ok=True)
    log_path = os.path.join(fi.LOG_DIR, time.strftime("skin-%Y%m%d-%H%M%S.log"))
    env = dict(os.environ, FCB_SKIN_JOB=os.path.abspath(job_path))
    cmd = [fi.unity_binary(args.unity), "-batchmode", "-projectPath", os.getcwd(), "-executeMethod", METHOD]
    if args.build_target:
        cmd += ["-buildTarget", args.build_target]
    log(f"design {design_w:.0f}x{design_h:.0f}; Unity batch (limit {args.timeout} s), log {log_path}")

    def on_line(line, t):
        if line.startswith("[FigCraftSkin]") or "error CS" in line or "Scripts have compiler errors" in line:
            print(f"  {t:6.1f} {line.rstrip()}", flush=True)

    code, elapsed = fi.launch(cmd, env, log_path, args.timeout, on_line)
    restored = fi.restore(restore_paths, clean_before)
    fi.remove(args.clean)
    if restored:
        log(f"put back from git ({len(restored)}): {', '.join(restored)}")

    ok = code == 0
    reports = {}
    for s in screens:
        passed, r = print_report(args.output, s)
        ok = passed and ok
        reports[s] = r
    exit_code = 0 if ok else 1
    log(f"Unity {elapsed:.1f} s · total {time.time() - t_all:.1f} s · exit {exit_code}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"exitCode": exit_code, "screens": screens, "reports": reports}, fh, ensure_ascii=False, indent=1)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
