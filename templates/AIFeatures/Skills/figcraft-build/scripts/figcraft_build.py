#!/usr/bin/env python3
"""Build one FigCraft frame from a build plan (../reference/build-plan.md).

Headless: drives `figcraft-cli run` / `info` on a .figcraft file on disk.
Standard library only.

  figcraft_build.py --plan P.json --file F.figcraft [--font Family/Style] [--at X,Y] [--result R.json]
  figcraft_build.py --plan P.json --emit-batch --page-id N [--at X,Y]   # commands for the MCP `batch` tool
  figcraft_build.py --selftest [--keep DIR]
"""
import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

CLI = os.environ.get("FIGCRAFT_CLI", os.path.expanduser("~/.local/bin/figcraft-cli"))
INK_SCALE = 4
BLOCKING = ("NO_STYLE", "NO_HASH")
EFFECT_TYPES = {"DROP_SHADOW": "dropShadow", "INNER_SHADOW": "innerShadow",
                "LAYER_BLUR": "layerBlur", "BACKGROUND_BLUR": "backgroundBlur"}
BAND = {"MIN": ("left", "top"), "STRETCH": ("leftRight", "topBottom"), "MAX": ("right", "bottom")}


def die(msg):
    raise SystemExit("figcraft_build: " + msg)


# ---- figcraft-cli ----------------------------------------------------------

def cli_run(steps, infile=None, outfile=None, timeout=120):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(steps, f)
        script = f.name
    cmd = [CLI, "run", script]
    if infile:
        cmd += ["--in", str(infile)]
    if outfile:
        cmd += ["--out", str(outfile)]
        if infile and Path(infile).resolve() == Path(outfile).resolve():
            # figcraft-cli ≥ 0.19 refuses --out == --in without --in-place
            cmd.append("--in-place")
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    finally:
        os.unlink(script)
    lines = [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]
    bad = [l for l in lines if not l.get("ok")]
    if p.returncode != 0 or bad:
        die("run failed: " + (bad[0].get("error", "") if bad else p.stderr.strip()))
    return [l.get("result") for l in lines]


def cli_info(path):
    p = subprocess.run([CLI, "info", "--json", str(path)], capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        die("info failed: " + p.stderr.strip())
    return json.loads(p.stdout)


def file_images(path):
    with zipfile.ZipFile(path) as z:
        return {n.split("/", 1)[1] for n in z.namelist() if n.startswith("images/")}


# ---- PNG alpha bounds (ink) -------------------------------------------------

def png_alpha_bounds(path):
    data = Path(path).read_bytes()
    pos, idat, w = 8, b"", 0
    while pos < len(data):
        n, typ = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if typ == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", body[:10])
            if depth != 8 or ctype not in (4, 6) or body[12] != 0:
                die("ink: unsupported PNG (need 8-bit RGBA/GA, not interlaced): " + str(path))
            bpp = 4 if ctype == 6 else 2
        elif typ == b"IDAT":
            idat += body
        pos += 12 + n
    raw, stride = zlib.decompress(idat), w * bpp
    prev, colmax, rowmax = bytearray(stride), [0] * w, [0] * h
    for y in range(h):
        ft, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if ft == 1:
                line[i] = (line[i] + a) & 255
            elif ft == 2:
                line[i] = (line[i] + b) & 255
            elif ft == 3:
                line[i] = (line[i] + ((a + b) >> 1)) & 255
            elif ft == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        for x in range(w):
            al = line[x * bpp + bpp - 1]
            if al > colmax[x]:
                colmax[x] = al
            if al > rowmax[y]:
                rowmax[y] = al
        prev = line
    cols = [x for x in range(w) if colmax[x]]
    rows = [y for y in range(h) if rowmax[y]]
    if not cols:
        return None
    # Sub-pixel edge: the first/last covered column's coverage estimates where the ink starts/ends.
    left = cols[0] + 1 - colmax[cols[0]] / 255
    top = rows[0] + 1 - rowmax[rows[0]] / 255
    right = cols[-1] + colmax[cols[-1]] / 255
    bottom = rows[-1] + rowmax[rows[-1]] / 255
    return left, top, right, bottom


def measure_ink(path, ids, workdir):
    out = Path(workdir) / "ink"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    res = cli_run([{"command": "export.add", "params": {"ids": ids, "setting": {"size": f"{INK_SCALE}x", "format": "png"}}},
                   {"command": "file.exportLayers", "params": {"ids": ids, "dir": str(out)}}], infile=path)
    got = {}
    for f in res[1]["files"]:
        b = png_alpha_bounds(f["path"])
        got[f["id"]] = None if b is None else tuple(v / INK_SCALE for v in b)
    return got


# ---- plan -> commands -------------------------------------------------------

def hexa(color, opacity=None):
    s = str(color).lstrip("#")
    if opacity is not None and opacity != 1 and len(s) == 6:
        s += "%02X" % round(opacity * 255)
    return "#" + s.upper()


def effect(e):
    t = EFFECT_TYPES.get(e["type"])
    if not t:
        die("effect type not supported: " + e["type"])
    out = {"type": t, "radius": e.get("radius", 0) or 0}
    if t in ("dropShadow", "innerShadow"):
        o = e.get("offset") or {"x": 0, "y": 0}
        out.update(color=hexa(e.get("color", "#000000"), e.get("opacity", 1)),
                   offset=[o.get("x", 0), o.get("y", 0)], spread=e.get("spread", 0) or 0)
    return out


def bands(dim, near, far):
    if near == 0 and far == 0:
        return [(0, dim, "STRETCH")]
    out = [(0, near, "MIN")] if near > 0 else []
    out.append((near, dim - far, "STRETCH"))
    if far > 0:
        out.append((dim - far, dim, "MAX"))
    return out


def ref(op_id):
    return {"$ref": "o:" + op_id}


def text_props(op, font, with_look):
    r = op.get("recipe") or {}
    f = r.get("font") or font
    if not f:
        die("text op %s: no font; pass --font or recipe.font" % op["id"])
    p = {"fontFamily": f["family"], "fontStyle": f["style"], "textAutoResize": "widthAndHeight"}
    if r.get("fontSize"):
        p["fontSize"] = r["fontSize"]
    if r.get("fill"):
        p["fill"] = hexa(r["fill"])
    if op.get("align"):
        p["textAlign"] = op["align"].lower()
    if with_look:
        p.update(stroke_look(r))
    return p


def stroke_look(r):
    p = {}
    if r.get("strokeWeight"):
        p["strokeWeight"] = r["strokeWeight"]
        p["strokeAlign"] = (r.get("strokeAlign") or "OUTSIDE").lower()
        if r.get("strokes"):
            p["strokes"] = [hexa(s["color"]) for s in r["strokes"]]
    if r.get("effects"):
        p["effects"] = [effect(e) for e in r["effects"] if e.get("visible", True)]
    return p


def plan_commands(plan, page_id, frame_xy, images, ink_pass):
    """images: {op id: (hash, srcW, srcH, place_path or None)}."""
    font = plan.get("font")
    cmds = [{"command": "page.select", "params": {"id": page_id}}]
    fx, fy = frame_xy
    cmds.append({"command": "node.create", "as": "frame", "params": {
        "type": "frame", "name": plan["frameName"], "x": fx, "y": fy,
        "width": plan["frame"]["w"], "height": plan["frame"]["h"], "props": {"fills": [], "clip": True}}})
    if plan.get("gridStyleId"):
        cmds.append({"command": "style.apply", "params": {"ids": [{"$ref": "frame"}], "style": plan["gridStyleId"]}})
    placed = {}
    for oid, (h, _, _, src) in images.items():
        if src and src not in placed:
            placed[src] = "img%d" % len(placed)
            cmds.append({"command": "image.place", "as": placed[src], "params": {
                "path": src, "x": 0, "y": 0, "parent": {"$ref": "frame"}, "name": "_tmp_image"}})
    abs_xy, texts = {}, []
    for op in plan["ops"]:
        par = ref(op["parent"]) if op.get("parent") else {"$ref": "frame"}
        pax, pay = abs_xy.get(op.get("parent"), (0, 0)) if op.get("parent") else (0, 0)
        abs_xy[op["id"]] = (pax + op["x"], pay + op["y"])
        base = {"name": op["name"], "parent": par, "x": op["x"], "y": op["y"]}
        props = {}
        if op.get("opacity") is not None and op["opacity"] != 1:
            props["opacity"] = op["opacity"]
        kind = op["op"]
        if kind == "container":
            cmds.append({"command": "node.create", "as": "o:" + op["id"], "params": dict(
                base, type="frame", width=op["w"], height=op["h"], props=dict(props, fills=[], clip=op.get("clip") is True))})
        elif kind == "rect":
            h = images[op["id"]][0]
            crop = [1, 0, 0, 1, 0, 0] if op.get("scaleMode") == "CROP" else None
            paint = {"type": "image", "image": h, "scale_mode": "crop" if crop else (op.get("scaleMode") or "FILL").lower()}
            if crop:
                paint["crop"] = crop
            cmds.append({"command": "node.create", "as": "o:" + op["id"], "params": dict(
                base, type="rectangle", width=op["w"], height=op["h"], props=dict(props, fills=[paint]))})
        elif kind == "nineSlice":
            h, iw, ih = images[op["id"]][:3]
            b = op["border"]
            l, t, r, bt = (b if isinstance(b, list) else [b["left"], b["top"], b["right"], b["bottom"]])
            if l + r >= op["w"] or t + bt >= op["h"]:
                die("nineSlice %s: border pair >= size (P-8)" % op["id"])
            sw, sh = op.get("srcW") or iw, op.get("srcH") or ih
            cmds.append({"command": "node.create", "as": "o:" + op["id"], "params": dict(
                base, type="frame", width=op["w"], height=op["h"], props=dict(props, fills=[], clip=True))})
            for i, (ya, yb, yc) in enumerate(bands(op["h"], t, bt)):
                sy = bands(sh, t, bt)[i]
                for j, (xa, xb, xc) in enumerate(bands(op["w"], l, r)):
                    sx = bands(sw, l, r)[j]
                    crop = [(sx[1] - sx[0]) / sw, 0, 0, (sy[1] - sy[0]) / sh, sx[0] / sw, sy[0] / sh]
                    cmds.append({"command": "node.create", "params": {
                        "type": "rectangle", "name": "slice_%d_%d" % (i, j), "parent": ref(op["id"]),
                        "x": xa, "y": ya, "width": xb - xa, "height": yb - ya, "props": {
                            "fills": [{"type": "image", "image": h, "scale_mode": "crop", "crop": crop}],
                            "constraints": {"horizontal": BAND[xc][0], "vertical": BAND[yc][1]}}}})
        elif kind == "instance":
            cmds.append({"command": "instance.create", "as": "o:" + op["id"], "params": {
                "component": op["componentId"], "parent": par, "x": op["x"], "y": op["y"]}})
            props["name"] = op["name"]
            if not op.get("_natural"):
                props.update(width=op["w"], height=op["h"])
            cmds.append({"command": "node.set", "params": dict(props, ids=[ref(op["id"])])})
        elif kind == "text":
            if not op.get("chars"):
                continue
            ink = op["ink"]
            cmds.append({"command": "text.create", "as": "o:" + op["id"], "params": dict(
                base, text=op["chars"], x=ink["x"] - pax, y=ink["y"] - pay,
                props=dict(props, **text_props(op, font, not ink_pass)))})
            if op.get("styleId"):
                cmds.append({"command": "style.apply", "params": {"ids": [ref(op["id"])], "style": op["styleId"]}})
            texts.append(op)
        else:
            die("unknown op " + kind)
    if placed:
        cmds.append({"command": "edit.delete", "params": {"ids": [{"$ref": v} for v in placed.values()]}})
    return cmds, abs_xy, texts


# ---- build ------------------------------------------------------------------

def check_plan(plan):
    allow = set(plan.get("allowWarnings") or [])
    blocked = [w for w in plan.get("warnings") or [] if w.get("code") in BLOCKING and w["code"] not in allow]
    if blocked:
        die("%d blocking warning(s): %s" % (len(blocked), "; ".join(
            w["code"] + " " + str(w.get("layerKey", "")) for w in blocked[:5])))
    seen = set()
    for op in plan["ops"]:
        if op["id"] in seen:
            die("duplicate op id " + op["id"])
        if op.get("parent") and op["parent"] not in seen:
            die("parent not resolved: %s for op %s" % (op["parent"], op["id"]))
        seen.add(op["id"])


def resolve_images(plan, have):
    out = {}
    for op in plan["ops"]:
        if op["op"] not in ("rect", "nineSlice"):
            continue
        src = op.get("path")
        if src:
            data = Path(src).read_bytes()
            h = hashlib.sha256(data).hexdigest()
            w, hh = struct.unpack(">II", data[16:24]) if data[:8] == b"\x89PNG\r\n\x1a\n" else (op.get("srcW"), op.get("srcH"))
            out[op["id"]] = (h, w, hh, None if h in have else src)
        else:
            if op.get("hash") not in have:
                die("%s %s: image not found for hash %s" % (op["op"], op["id"], op.get("hash")))
            out[op["id"]] = (op["hash"], op.get("srcW") or op["w"], op.get("srcH") or op["h"], None)
    return out


def build(plan, path, workdir, ink=True):
    check_plan(plan)
    path = Path(path)
    new = not path.exists()
    if new:
        cli_run([{"command": "page.rename", "params": {"id": 1, "name": plan["pageName"]}}], outfile=path)
    pages = {p["name"]: p["id"] for p in cli_info(path)["pages"]}
    if plan["pageName"] not in pages:
        die("page not found: " + plan["pageName"])
    page_id = pages[plan["pageName"]]
    reads = [{"command": "node.get", "params": {"id": page_id, "fields": ["name", "type", "x", "y", "width", "height"]}}]
    inst = [op for op in plan["ops"] if op["op"] == "instance"]
    reads += [{"command": "node.get", "params": {"id": op["componentId"], "fields": ["type", "description"]}} for op in inst]
    res = cli_run(reads, infile=path)
    kids = res[0].get("children") or []
    for op, node in zip(inst, res[1:]):
        if node.get("type") != "COMPONENT":
            die("instance %s: %s is %s, need a COMPONENT (a variant id, not a set)" % (op["id"], op["componentId"], node.get("type")))
        op["_natural"] = "natural-size-only" in (node.get("description") or "")
    clash = [k for k in kids if k.get("name") == plan["frameName"]]
    replaced, home = None, None
    if clash:
        if plan.get("replace") is not True:
            die("frame name exists and replace is not true: " + plan["frameName"])
        replaced, home = clash[0]["id"], (clash[0]["x"], clash[0]["y"])
        cli_run([{"command": "edit.delete", "params": {"ids": [replaced]}}], infile=path, outfile=path)
        kids = [k for k in kids if k["id"] != replaced]
    f = plan["frame"]
    if f.get("x") is not None and f.get("y") is not None:
        home = (f["x"], f["y"])
    elif home is None:
        home = (0, 0)
        if kids:  # figma-hygiene S-10: end of the last row, 100 px right of its rightmost node
            last = max(k["y"] for k in kids)
            row = [k for k in kids if k["y"] + k["height"] >= last]
            home = (max(k["x"] + k["width"] for k in row) + 100, min(k["y"] for k in row))
    images = resolve_images(plan, file_images(path))
    cmds, abs_xy, texts = plan_commands(plan, page_id, home, images, ink)
    out = cli_run(cmds, infile=path, outfile=path)
    ids = {c["as"][2:]: r["id"] for c, r in zip(cmds, out) if c.get("as", "").startswith("o:")}
    frame_id = next(r["id"] for c, r in zip(cmds, out) if c.get("as") == "frame")
    warnings = ["EMPTY_TEXT " + op["name"] for op in plan["ops"] if op["op"] == "text" and not op.get("chars")]
    deltas = {}
    if texts and ink:
        deltas, more = fix_text(plan, path, workdir, texts, ids, abs_xy)
        warnings += more
    for fam in cli_info(path).get("missingFonts") or []:
        warnings.append("MISSING_FONT " + (fam if isinstance(fam, str) else json.dumps(fam)))
    return {"key": plan.get("key"), "file": str(path), "frameId": frame_id, "replacedId": replaced,
            "ops": ids, "layerIds": {op["layerKey"]: ids[op["id"]] for op in plan["ops"]
                                     if op.get("layerKey") and op["id"] in ids},
            "textDeltas": deltas, "warnings": warnings}


def fix_text(plan, path, workdir, texts, ids, abs_xy):
    nid = [ids[op["id"]] for op in texts]
    font = plan.get("font")

    def measure():
        got = measure_ink(path, nid, workdir)
        pos = cli_run([{"command": "node.get", "params": {"id": i, "fields": ["x", "y"]}} for i in nid], infile=path)
        d = {}
        for op, i, p in zip(texts, nid, pos):
            b = got.get(i)
            if b is None:
                continue
            par = abs_xy.get(op.get("parent"), (0, 0)) if op.get("parent") else (0, 0)
            d[op["id"]] = (p["x"], p["y"], op["ink"]["x"] - (par[0] + p["x"] + b[0]),
                           op["ink"]["y"] - (par[1] + p["y"] + b[1]))
        return d

    first = measure()
    cli_run([{"command": "node.set", "params": {"ids": [ids[o]], "x": x + dx, "y": y + dy}}
             for o, (x, y, dx, dy) in first.items()], infile=path, outfile=path)
    second = measure()
    look = [{"command": "node.set", "params": dict(stroke_look(op.get("recipe") or {}), ids=[ids[op["id"]]])}
            for op in texts if stroke_look(op.get("recipe") or {})]
    if look:
        cli_run(look, infile=path, outfile=path)
    warnings = ["NO_INK " + op["name"] for op in texts if op["id"] not in second]
    return {o: {"dx": round(dx, 3), "dy": round(dy, 3)} for o, (_, _, dx, dy) in second.items()}, warnings


# ---- self-test --------------------------------------------------------------

def selftest(keep=None):
    work = Path(keep or tempfile.mkdtemp(prefix="figcraft-build-"))
    work.mkdir(parents=True, exist_ok=True)
    png = work / "plate.png"
    rows = b"".join(b"\x00" + b"".join(
        (b"\x20\x60\xff\xff" if 10 <= x < 50 and 10 <= y < 30 else b"\xff\x30\x30\xff") for x in range(60)) for y in range(40))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 60, 40, 8, 6, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    doc = work / "selftest.figcraft"
    if doc.exists():
        doc.unlink()
    cli_run([{"command": "page.rename", "params": {"id": 1, "name": "Components"}},
             {"command": "node.create", "params": {"type": "component", "name": "Selftest-Badge", "x": 0, "y": 0,
                                                   "width": 80, "height": 40, "props": {"fill": "#FFCC00", "clip": False}}}],
            outfile=doc)
    comp = next(f["id"] for f in cli_info(doc)["pages"][0]["frames"] if f["name"] == "Selftest-Badge")
    plan = {"key": "selftest", "pageName": "Components", "frameName": "Selftest", "frame": {"x": None, "y": None, "w": 400, "h": 300},
            "replace": True, "font": {"family": "Inter", "style": "Bold"}, "warnings": [], "ops": [
                {"op": "container", "id": "c", "name": "Container-Body", "parent": None, "x": 20, "y": 20, "w": 360, "h": 260, "layerKey": "body"},
                {"op": "rect", "id": "r", "name": "Image-Plate", "parent": "c", "x": 0, "y": 0, "w": 60, "h": 40, "path": str(png)},
                {"op": "nineSlice", "id": "n", "name": "Plate-Wide", "parent": "c", "x": 0, "y": 60, "w": 300, "h": 100,
                 "path": str(png), "border": [10, 10, 10, 10]},
                {"op": "instance", "id": "i", "name": "Badge", "parent": "c", "x": 200, "y": 0, "w": 120, "h": 40, "componentId": comp},
                {"op": "text", "id": "t", "name": "Text-Title", "parent": "c", "x": 10, "y": 180, "w": 200, "h": 60, "chars": "Hello",
                 "styleId": None, "recipe": {"fontSize": 40, "fill": "#FFFFFF", "strokeWeight": 4, "strokes": [{"color": "#000000"}],
                                             "effects": [{"type": "DROP_SHADOW", "color": "#000000", "opacity": 0.5,
                                                          "offset": {"x": 0, "y": 4}, "radius": 0}]},
                 "ink": {"x": 30, "y": 200, "w": 100, "h": 30}}]}
    res = build(plan, doc, work)
    fails = []
    got = cli_run([{"command": "node.get", "params": {"id": res["ops"]["n"], "fields": ["width", "children"]}},
                   {"command": "node.get", "params": {"id": res["ops"]["i"], "fields": ["width", "height", "type"]}},
                   {"command": "node.get", "params": {"id": res["ops"]["t"], "fields": ["strokeWeight", "effects"]}},
                   {"command": "transform.resize", "params": {"ids": [res["ops"]["n"]], "width": 500, "height": 160}},
                   {"command": "node.get", "params": {"id": res["ops"]["n"], "fields": ["width", "height", "children"]}}], infile=doc)
    if len(got[0]["children"]) != 9:
        fails.append("nineSlice cells %d != 9" % len(got[0]["children"]))
    if (got[1]["width"], got[1]["height"], got[1]["type"]) != (120, 40, "INSTANCE"):
        fails.append("instance box %s" % got[1])
    if got[2].get("strokeWeight") != 4 or not got[2].get("effects"):
        fails.append("text look not applied")
    mid = [c for c in got[4]["children"] if c["width"] == 480 and c["height"] == 140]
    if len(mid) != 1:
        fails.append("nineSlice middle did not stretch on resize")
    d = res["textDeltas"].get("t")
    if not d or abs(d["dx"]) > 0.05 or abs(d["dy"]) > 0.05:
        fails.append("text ink residual %s" % d)
    if res["layerIds"].get("body") != res["ops"]["c"]:
        fails.append("layerIds")
    if not keep:
        shutil.rmtree(work, ignore_errors=True)
    print(json.dumps({"pass": not fails, "fails": fails, "result": res}, indent=1))
    return 0 if not fails else 1


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--plan")
    a.add_argument("--file", help=".figcraft to build into (created when missing)")
    a.add_argument("--font", help="Family/Style default font")
    a.add_argument("--at", help="X,Y frame position")
    a.add_argument("--result", help="write the result JSON here")
    a.add_argument("--no-ink", action="store_true", help="skip the text ink pass")
    a.add_argument("--emit-batch", action="store_true")
    a.add_argument("--page-id", type=int)
    a.add_argument("--selftest", action="store_true")
    a.add_argument("--keep", help="selftest: keep the scratch folder here")
    args = a.parse_args(argv)
    if args.selftest:
        return selftest(args.keep)
    if not args.plan:
        die("--plan is required")
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    if args.font:
        fam, _, sty = args.font.partition("/")
        plan["font"] = {"family": fam, "style": sty or die("--font wants Family/Style")}
    if args.at:
        x, y = args.at.split(",")
        plan["frame"]["x"], plan["frame"]["y"] = float(x), float(y)
    if args.emit_batch:
        if args.page_id is None or plan["frame"].get("x") is None:
            die("--emit-batch needs --page-id and a frame position (--at or plan.frame.x/y)")
        check_plan(plan)
        imgs = {}
        for op in plan["ops"]:
            if op["op"] in ("rect", "nineSlice"):
                if not op.get("path") and not (op.get("hash") and op.get("srcW")):
                    die("--emit-batch: image op %s needs path, or hash + srcW/srcH" % op["id"])
                if op.get("path"):
                    data = Path(op["path"]).read_bytes()
                    imgs[op["id"]] = (hashlib.sha256(data).hexdigest(), *struct.unpack(">II", data[16:24]), op["path"])
                else:
                    imgs[op["id"]] = (op["hash"], op["srcW"], op["srcH"], None)
        cmds = plan_commands(plan, args.page_id, (plan["frame"]["x"], plan["frame"]["y"]), imgs, False)[0]
        print(json.dumps(cmds, indent=1))
        return 0
    if not args.file:
        die("--file is required")
    with tempfile.TemporaryDirectory(prefix="figcraft-build-") as workdir:
        res = build(plan, args.file, workdir, ink=not args.no_ink)
    text = json.dumps(res, indent=1)
    if args.result:
        Path(args.result).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
