#!/usr/bin/env python3
"""Skin target mode, headless: apply imported FigCraft screens onto the game prefabs their frames name.

  python3 <bridge>/Tools~/figcraft_skin.py Screen-Revive[,Screen-...] --art-folder Assets/Game/UI/Skin
  python3 <bridge>/Tools~/figcraft_skin.py Screen-Revive --art-folder ... --no-import --dry-run

Tags (FigCraft plugin data): the frame's `unity` = game prefab path, `unityKeep` = game nodes left as they are
(comma separated); a layer's `unity` = game node path from the prefab root, or relative to the nearest tagged
ancestor; a layer's `skin = rect` = take only the rect; `component` = components the game node must have; `bind` =
serialized fields it fills (`field`, `field[i]`, `field[]`, `Type.field`). A tagged layer whose game node is missing
makes it (unless --no-create); nodes skinned from a layer now gone are listed, and with --prune off|delete turned off
or deleted. Steps: job JSON from `figcraft-cli convert` -> ONE Unity pass (FigCraftBridge.Editor.Batch.FigCraftPipeline:
import the screens unless --no-import, every --file in turn; skin; --after <static method>) in the Editor open on the
project, else one batch Unity -> put back what Unity rewrote -> print the reports (<output>/<screen>.report.json). Exit 0 only when every tagged layer
was found in both prefabs, every bind was set and the game prefabs keep no reference into the import folder; 1 when a screen failed;
2 when it could not run. Run at the Unity project root. --git-add stages the untracked sprites, materials and
assets the saved game prefabs point to, so the prefab never lands without them.
"""
import argparse
import collections
import glob
import json
import os
import re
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
IGNORE_MARKER = "[ignore]"
STAGE_EXT = (".png", ".jpg", ".jpeg", ".tga", ".psd", ".mat", ".asset")
# A new .mat / .asset can point on to a new image (a text material, a preset): read on through it
YAML_EXT = (".mat", ".asset", ".prefab", ".spriteatlas")
GUID_REF = re.compile(r"guid: ([0-9a-f]{32}), type: [23]\}")
META_GUID = re.compile(r"^guid:\s*([0-9a-f]{32})", re.M)
BUILTIN_GUID = re.compile(r"^0{16}[0-9a-f]0{15}$")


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
        layout = n.get("layout") or {}
        sizing = n.get("child_layout") or {}
        line = n["type"] != "text" and layout.get("mode") in ("horizontal", "vertical")
        out.append({
            "id": nid, "parent": parent_id, "name": n["name"], "type": n["type"], "nth": nth, "depth": depth,
            "unity": unity, "anchor": anchor_id if unity else 0, "skin": npd.get("skin") or "",
            "component": npd.get("component") or "", "bind": npd.get("bind") or "", "active": npd.get("active") or "",
            "fontFamily": style.get("font_family") or "", "fontStyle": style.get("font_style") or "",
            "x": x, "y": y, "w": w, "h": h, "rotated": rotated, "visible": n.get("visible", True),
            "hugW": n["type"] == "text" and (n.get("auto_resize") == "width_and_height"
                                             or (n.get("child_layout") or {}).get("sizing_h") == "hug"),
            # An auto layout frame that hugs its children: its padding is the margin a game ContentSizeFitter line keeps
            "hugFrameW": line and sizing.get("sizing_h") == "hug", "hugFrameH": line and sizing.get("sizing_v") == "hug",
            "padding": [float(v) for v in layout.get("padding") or [0, 0, 0, 0]] if line else [],
            # A layout group the component tag adds is set from the frame's own auto layout
            "line": layout.get("mode") if line else "", "gap": float(layout.get("gap") or 0) if line else 0.0,
            "mainAlign": layout.get("main_align") or "" if line else "", "crossAlign": layout.get("cross_align") or "" if line else "",
            "reverseZ": bool(layout.get("reverse_z")) if line else False,
        })
        child_anchor = nid if (unity or nid == frame["id"]) else anchor_id
        seen = {}
        for c in n.get("children") or []:
            name = nodes[str(c)]["name"]
            # The importer drops "[ignore]" layers with their subtree (FigmaDataUtils.IsIgnored), before it numbers duplicate names
            if IGNORE_MARKER in name.lower():
                continue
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
          f" (repeated cells left out {c.get('repeats', 0)})"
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


def git(*args):
    return subprocess.run(["git"] + list(args), capture_output=True, text=True, check=True).stdout


def stage_skin_assets(output, since):
    """git add the untracked images / .mat / .asset (+ .meta, + the .meta of new folders) that the game prefabs saved
    in this run point to, read on through new .mat / .asset files. A sprite left untracked is a white box on every other
    checkout, so it goes in with the prefab."""
    prefabs = set()
    for path in glob.glob(os.path.join(output, "*.report.json")):
        if os.path.getmtime(path) < since:
            continue
        r = fi.read_json(path)
        if r.get("ok") and not r.get("dryRun") and r.get("game"):
            prefabs.add(r["game"])
    if not prefabs:
        return
    pool = {}
    for path in git("ls-files", "-z", "--others", "--exclude-standard", "--", "Assets").split("\0"):
        if path.endswith(".meta"):
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    m = META_GUID.search(fh.read(400))
            except OSError:
                continue
            if m:
                pool[m.group(1)] = path[:-5]
    found, odd, queue, seen = set(), set(), sorted(prefabs), set()
    while queue:
        src = queue.pop()
        if src in seen:
            continue
        seen.add(src)
        try:
            with open(src, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            continue
        for g in set(GUID_REF.findall(text)):
            asset = pool.get(g)
            if not asset or BUILTIN_GUID.match(g):
                continue
            (found if asset.lower().endswith(STAGE_EXT) else odd).add(asset)
            if asset.lower().endswith(YAML_EXT):
                queue.append(asset)
    files = set()
    for asset in found:
        files.update((asset, asset + ".meta"))
        folder = os.path.dirname(asset)
        while folder.startswith("Assets/") and os.path.exists(folder + ".meta") \
                and not git("ls-files", "--", folder + ".meta").strip():
            files.add(folder + ".meta")
            folder = os.path.dirname(folder)
    files = sorted(f for f in files if os.path.exists(f))
    if files:
        subprocess.run(["git", "add", "--"] + files, check=True)
        log(f"git add {len(files)} untracked file(s) the {len(prefabs)} skinned prefab(s) point to:")
        for f in files:
            print(f"    + {f}")
    else:
        log(f"git add: the {len(prefabs)} skinned prefab(s) point to no untracked file")
    for asset in sorted(odd):
        log(f"WARNING untracked, referenced by a skinned prefab, not added (unknown extension): {asset}")


def main():
    # The report prints → and · : a Windows console (cp1252) stopped with UnicodeEncodeError without PYTHONUTF8
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("screens", help="frame names, comma separated")
    ap.add_argument("--art-folder", required=True, help="tracked folder the skinned prefabs' assets are copied to")
    ap.add_argument("--project", default=".", help="Unity project root (default: current folder)")
    ap.add_argument("--settings", default=fi.DEFAULT_SETTINGS, help="bridge settings asset")
    ap.add_argument("--file", action="append", default=[],
                    help="a .figcraft holding some of the screens (repeatable; default: the settings asset's)")
    ap.add_argument("--no-import", action="store_true", help="skin from the prefabs imported already")
    ap.add_argument("--offline", action="store_true", help="import from the cached document (images unchanged)")
    ap.add_argument("--no-check", action="store_true", help="skip the import's visual check")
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
    ap.add_argument("--list-fields", action="store_true",
                    help="report each layer's game node and the game fields referencing prefab nodes (report layerMap / fieldRefs)")
    ap.add_argument("--after", help="static method Namespace.Type.Method run last in the same Unity pass (a capture)")
    ap.add_argument("--batch", action="store_true", help="never use the open Editor (it must be closed)")
    ap.add_argument("--output", default=OUT_DIR, help="report folder")
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    ap.add_argument("--unity", help="Unity binary")
    ap.add_argument("--build-target", help="-buildTarget for Unity")
    ap.add_argument("--restore", action="append", default=[], help="path Unity rewrites on open: put back from git")
    ap.add_argument("--clean", action="append", default=[], help="path deleted before and after the run")
    ap.add_argument("--git-add", action="store_true",
                    help="git add the untracked images / materials / assets the saved game prefabs point to")
    ap.add_argument("--json", help="also write the result to this file")
    args = ap.parse_args()
    os.chdir(args.project)
    if not os.path.isdir("Assets") or not os.path.isdir("ProjectSettings"):
        fi.die(2, "not a Unity project root (pass --project)")
    screens = [s.strip() for s in args.screens.split(",") if s.strip()]

    fields = fi.read_settings(args.settings)
    files = args.file or [fields.get("FigCraftFile") or ""]
    page = fields.get("ScreensPageName") or "Screens"
    import_root = (fields.get("AssetsRootFolder") or "Assets/_Project/UI").rstrip("/")
    if not files[0]:
        fi.die(2, "the settings asset names no FigCraft file (pass --file)")

    t_all = time.time()
    folder = fi.screen_prefab_folder(fields)
    job_screens, imports, owners, all_frames = {}, [], {}, []
    salt = fi.salt_hash([])
    for i, file in enumerate(files):
        doc = fi.load_doc(file, DOC_JSON if i == 0 else DOC_JSON[:-5] + f"-{i}.json")
        frames_list = fi.screen_nodes(doc, page)
        all_frames += frames_list
        frames = {f["name"]: f for f in frames_list}
        mine = [s for s in screens if s in frames and s not in job_screens]
        for s in mine:
            try:
                job_screens[s] = build_screen(doc, frames[s], folder, args.keep_name)
            except ValueError as e:
                fi.die(2, str(e))
            owners[s] = (file, doc)
        if mine and not args.no_import:
            report_path = fi.REPORT if not imports else fi.REPORT[:-5] + f"-{len(imports)}.json"
            if os.path.exists(report_path):
                os.remove(report_path)
            imports.append({"file": file if args.file else "", "screens": mine, "root": "", "offline": args.offline,
                            "check": not args.no_check, "reportPath": report_path})
    unknown = [s for s in screens if s not in job_screens]
    if unknown:
        fi.die(2, f"no frame on page {page} of {', '.join(files)}: {', '.join(unknown)}")
    if args.no_import:
        for s, item in job_screens.items():
            if not os.path.exists(item["imported"]):
                fi.die(2, f"no imported prefab {item['imported']} (drop --no-import)")
    design_w, design_h = design_size(all_frames, args.design)
    job = {"output": args.output, "artFolder": args.art_folder.rstrip("/"), "importRoot": import_root,
           "dryRun": args.dry_run, "designWidth": design_w, "designHeight": design_h,
           "wrapMinLines": args.wrap_min_lines, "create": not args.no_create, "prune": args.prune or "",
           "listFields": args.list_fields, "screens": [job_screens[s] for s in screens]}
    os.makedirs(args.output, exist_ok=True)
    for s in screens:
        p = os.path.join(args.output, s + ".report.json")
        if os.path.exists(p):
            os.remove(p)
    job_path = os.path.join(args.output, "job.json")
    with open(job_path, "w", encoding="utf-8") as fh:
        json.dump(job, fh, ensure_ascii=False, indent=1)
    t_prep = time.time() - t_all

    fi.remove(args.clean + ["Temp/__Backupscenes"])
    restore_paths = args.restore + [args.settings]
    clean_before = fi.dirty(restore_paths)
    log(f"design {design_w:.0f}x{design_h:.0f}; {'import + ' if imports else ''}skin{' + ' + args.after if args.after else ''}"
        f" in one Unity pass")

    def on_line(line, t):
        if line.startswith(("[FigCraftSkin]", "[FigCraftBatch]", "[FigCraftPipeline]", "[FigmaVisualCheck]")) \
                or "error CS" in line or "Scripts have compiler errors" in line:
            print(f"  {t:6.1f} {line.rstrip()}", flush=True)

    t_run = time.time()
    request = {"imports": imports, "skinJob": os.path.abspath(job_path), "after": args.after or ""}
    run, elapsed, where = fi.run_request(request, args.timeout, args.unity, args.build_target, "skin", on_line,
                                         use_editor=not args.batch)
    restored = fi.restore(restore_paths, clean_before) if where == "batch" else []
    fi.remove(args.clean)
    if restored:
        log(f"put back from git ({len(restored)}): {', '.join(restored)}")

    # Screens whose import passed its check keep their hash, as figcraft_import.py does
    state = fi.read_state()
    for item in imports:
        report = fi.read_json(item["reportPath"])
        passed = {s["name"] for s in report.get("screens", []) if s.get("passed")}
        for s in item["screens"]:
            if s in passed:
                file, doc = owners[s]
                hashes = fi.screen_hashes(doc, page, salt)
                screens_state = dict(state["files"].get(file or fields.get("FigCraftFile"), {}))
                screens_state[s] = hashes[s]
                fi.save_state(state, file or fields.get("FigCraftFile"), screens_state)
        if report.get("exitCode", 0) != 0:
            failing = [f"{x['name']} {x.get('minScore', 0):.3f}" for x in report.get("screens", []) if not x.get("passed")]
            log(f"import {item['file'] or 'settings file'}: exit {report.get('exitCode')} "
                f"(visual check below threshold?) {', '.join(failing)} — skinned from the prefabs it wrote")

    ok = run.get("skinExit", 1) == 0 and run.get("exitCode", 1) != 2
    reports = {}
    for s in screens:
        passed, r = print_report(args.output, s)
        ok = passed and ok
        reports[s] = r
    if run.get("error"):
        log(f"error: {run['error']}")
    # A prefab saved (report ok) takes its sprites along, also when a later step failed
    if args.git_add and not args.dry_run:
        stage_skin_assets(args.output, t_run)
    exit_code = 0 if ok else 1
    seconds = {"prepare (convert, job)": round(t_prep, 1),
               "import": round(sum(run.get("importSeconds") or []), 1), "skin": round(run.get("skinSeconds", 0), 1),
               "after": round(run.get("afterSeconds", 0), 1),
               f"Unity ({'open Editor' if where == 'editor' else 'batch'})": round(elapsed, 1),
               "TOTAL": round(time.time() - t_all, 1)}
    log(" · ".join(f"{k} {v:.1f} s" for k, v in seconds.items()) + f" · exit {exit_code}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"exitCode": exit_code, "screens": screens, "reports": reports, "run": run, "where": where,
                       "seconds": seconds}, fh, ensure_ascii=False, indent=1)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
