#!/usr/bin/env python3
"""Regression suite for com.ezg.figcraft-bridge: import a fixed FigCraft fixture into a Unity project with one bridge
version, run the visual check and the prefab checks, and report PASS / FAIL per frame. Run it before raising the bridge
version a project's `Packages/manifest.json` pins.

  python3 <bridge>/Tools~/figcraft_bridge_regress.py 0.1.48                       # baseline: a registry version
  python3 <bridge>/Tools~/figcraft_bridge_regress.py 0.1.49 --baseline 0.1.48     # exit 0 when no container got worse
  python3 <bridge>/Tools~/figcraft_bridge_regress.py /path/to/com.ezg.figcraft-bridge --baseline 0.1.48   # unpublished
  python3 <bridge>/Tools~/figcraft_bridge_regress.py build                        # rebuild the fixture only

Runs in the Unity project of the current folder (or --project), which must be a git repo with no Editor open on it and
no uncommitted change under `Packages/`. Each run writes the bridge under test into the manifest, imports every frame of
the fixture's Screens page through that bridge's own `Tools~/figcraft_import.py`, skins two frames with its
`Tools~/figcraft_skin.py`, then puts the manifest back from git (--keep-manifest keeps it). The fixture is built with
figcraft-cli into `Library/BridgeRegress/fixture/` on the first run, and again when the fonts or panel art change; no
.figcraft file ships with the package. Fonts must be installed for FigCraft (it lays text out with installed fonts) and
reachable for the bridge (project font, or the Google Fonts download).

Output: a PASS / FAIL table with the lowest score per frame, JSON `Library/BridgeRegress/<label>.json` and a
FigCraft | Unity | diff sheet `<proof dir>/<label>.webp`. Exit 0 = every frame and check passes; 1 = a frame or check
fails, or the import failed; 2 = could not run.

Fixture frames (each one a class of bridge defect met before; add a frame when fixing a new one):
  Reg-TextInk      glyph ink position (display and body font, stacked accents, middle / top / bottom vertical align)
  Reg-TextWrap     wrapping (fixed width with auto height, centred, fill text inside auto layout)
  Reg-TextKern     kerning off; a TMP font asset written by the import = FAIL (0.1.22)
  Reg-NineSlice    slice_R_C grid of one image (crop), two drawn sizes
  Reg-Bevel        bevelled vector path, even / mixed corner radius, inside stroke
  Reg-Paint        linear / radial gradient, centre / outside stroke, inner shadow (frame with children + single layer),
                   drop shadow
  Reg-Glow         radial gradient glow with layer opacity: direct, inside an instance, spilling past the panel
  Reg-Rotate       rotated shape, text, clipping frame with a child, icon flipped 180 degrees
  Reg-Constraint   scale / leftRight / center constraints in a resized instance (0.1.14)
  Reg-LayoutRows   nested children under auto layout rows keep their offset (0.1.16 / 0.1.17)
  Reg-Gamma        dark colours, transparent layers, gradient with alpha (Linear + vertexColorAlwaysGammaSpace)
  Reg-RotateNested rotated instances whose children stretch with the parent (0.1.22)
  Reg-HiddenState  hidden layers match their shown twins: sprite, colour, alpha (0.1.27)
  Reg-LibHidden    hidden layer of a master imported from a library still gets its image (0.1.29)
  Reg-HiddenLayer  hidden layers of a master turned on in instances (0.1.23)
  Reg-RoundResize  resized instance of a round 128 plate: radius 64 kept = rounded square, not the master's disc (0.1.35)
  Reg-SkinIgnore   skin onto a prepared game prefab: a "[ignore]" group with tagged layers stays out of the skin job,
                   no node is added to the game prefab (0.1.37)
  Reg-ZeroLine     zero-height line, stroke 5, scale constraints (line, vector path): the Image is as tall as the stroke
                   (0.1.38)
  Reg-TextOpacity  text opacity < 1 without stroke / shadow keeps its opacity, hidden text is off (0.1.40)
  Reg-IconScale    vector icon instance (children scale) resized 160 -> 240: its own render keeps stroke 10 (0.1.41)
  Reg-WrapNear     one-line text ~7 % wider than its fixed box (instance override + direct text) wraps as in FigCraft
                   (0.1.41)
  Reg-VcIgnore     a visible "[ignore]" group over a container is left out of the visual check's FigCraft image (0.1.42)
  Reg-SlotShape    stroke-only layer added to an instance slot gets a sprite (0.1.43)
  Reg-ResizedPill  instance pill (radius 20, with children) resized 40 -> 44 tall keeps its sprite (0.1.44)
  Reg-SkinLine     skin onto a game row: icon + untagged game text keeps padding 0 and warns (0.1.44); hug text in the
                   pill gets LayoutElement width -1 (0.1.44); a hugging pill takes FigCraft's left / right padding 18
                   (0.1.46)
  Reg-SkinGrid     skin onto a game grid of one template cell: repeated cells (tagged alike, or only their children
                   tagged) add no decor and measure the GridLayoutGroup; an art instance tagged `skin: rect` onto a
                   node the game lacks gets its art, also when skinned again (0.1.53)
More frames, and the repeat import check, are in `figcraft_regress_parity.py`.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import figcraft_import as fi  # noqa: E402
import figcraft_regress_parity as parity  # noqa: E402

PACKAGE = "com.ezg.figcraft-bridge"
FIXTURE_VERSION = 1
FIXTURE_DIR = "Library/BridgeRegress/fixture"
FIXTURE_NAME = "bridge-regress.figcraft"
LIB_FILE = "bridge-regress-lib.figcraft"
LIB_NAME = "BridgeRegressLib"
OUT_DIR = "Library/BridgeRegress"
OUT_ROOT = "Assets/_BridgeRegress"
DISPLAY_FONT = "Cinzel"
BODY_FONT = "EB Garamond"
BODY_STYLE = "SemiBold"  # --body-style: a project passes the weight its body font ships
DISPLAY_STYLE = "Bold"  # --display-style: the same for its display font
BG = "#14100D"
GOLD = "#E5BE45"
INK = "#F2E6C8"
NO_KERN = {"kern": False}
DROP = 0.02  # a score falling more than this below the baseline is a regression even above the pass mark
NEAR_WRAP = 1.07  # Reg-WrapNear: the text is this much wider than its box
NEAR_TEXT = "Echo: 17% chance to double each reward"
NEAR_MASTER = "Echo: 5% chance ×2"
SKIN_GAME = OUT_ROOT + "/Game/Reg-SkinIgnore.prefab"
SKIN_LINE_GAME = OUT_ROOT + "/Game/Reg-SkinLine.prefab"
SKIN_GRID_GAME = OUT_ROOT + "/Game/Reg-SkinGrid.prefab"
SKIN_ART = OUT_ROOT + "/SkinArt"
UI_IMAGE_GUID = "fe87c0e1cc204ed48ad3b37840f39efc"


def log(msg):
    print(f"[bridge-regress] {msg}", flush=True)


def die(code, msg):
    log(msg)
    sys.exit(code)


def git(*args, cwd=None, check=True):
    r = subprocess.run(["git"] + list(args), cwd=cwd, capture_output=True, text=True)
    if check and r.returncode != 0:
        die(2, f"git {' '.join(args)}: {r.stderr.strip()[:300]}")
    return r.stdout


# ---------------------------------------------------------------- fixture

class Steps:
    def __init__(self, display, body):
        self.steps = []
        self.n = 0
        self.screens = set()
        self.leaves = []
        self.display = display
        self.body = body

    def wrap_leaves(self):
        """The visual check scores only nodes with children: every leaf right under a fixture frame is wrapped in a
        frame `Case-<name>`."""
        for ref, name in self.leaves:
            self.add("object.frameSelection", {"ids": [{"$ref": ref}], "name": f"Case-{name}"}, f"case_{ref}")
            self.add("node.set", {"ids": [{"$ref": f"case_{ref}"}], "props": {"fills": [], "clip": False}})

    def add(self, command, params, name=None):
        step = {"command": command, "params": params}
        if name:
            step["as"] = name
        self.steps.append(step)
        return name

    def node(self, kind, name, parent=None, x=0, y=0, w=None, h=None, props=None, text=None, path=None):
        self.n += 1
        ref = f"n{self.n}"
        params = {"type": kind, "name": name, "x": x, "y": y, "props": props or {}, "select": False}
        if parent:
            params["parent"] = {"$ref": parent}
        if w is not None:
            params["width"] = w
        if h is not None:
            params["height"] = h
        if text is not None:
            params["text"] = text
        if path is not None:
            params["path"] = path
        if parent in self.screens and kind != "frame":
            self.leaves.append((ref, name))
        return self.add("node.create", params, ref)

    def text(self, name, parent, x, y, text, display=False, style=None, size=30, fill=INK, **props):
        family = self.display if display else self.body
        base = {"fontFamily": family, "fontStyle": style or (DISPLAY_STYLE if display else BODY_STYLE), "fontSize": size,
                "fill": fill, "features": NO_KERN}
        base.update(props)
        return self.node("text", name, parent, x, y, props=base, text=text)


def slice_grid(s, parent, name, x, y, w, h, art, border, art_px):
    """3 x 3 grid `slice_R_C` of one image, each cell a crop (a vector kit's 9-slice panel)."""
    grid = s.node("frame", name, parent, x, y, w, h, {"fills": []})
    b = border / art_px
    cols = [(0, border, 0.0, b), (border, w - 2 * border, b, 1 - 2 * b), (w - border, border, 1 - b, b)]
    rows = [(0, border, 0.0, b), (border, h - 2 * border, b, 1 - 2 * b), (h - border, border, 1 - b, b)]
    hc = ["left", "leftRight", "right"]
    vc = ["top", "topBottom", "bottom"]
    first = None
    for r, (cy, ch, ty, sy) in enumerate(rows):
        for c, (cx, cw, tx, sx) in enumerate(cols):
            cell = f"{name}_c{r}{c}"
            s.add("image.place", {"path": art, "parent": {"$ref": grid}, "x": cx, "y": cy, "width": cw, "height": ch,
                                  "name": f"slice_{r}_{c}"}, cell)
            first = first or cell
            s.add("node.set", {"ids": [{"$ref": cell}], "props": {
                "constraints": {"horizontal": hc[c], "vertical": vc[r]},
                "fills": [{"type": "image", "image": {"$ref": first, "field": "image"}, "scaleMode": "crop",
                           "scale_mode": "crop", "crop": [sx, 0, 0, sy, tx, ty]}]}})
    return grid


def frame(s, name, i, w=600, h=420, fill=BG):
    ref = s.node("frame", name, None, i * (w + 100), 0, w, h, {"fill": fill, "clip": True})
    s.screens.add(ref)
    return ref


def font_file(family, style):
    """Installed font file of family + style (static fonts may name the weight in the family), else None."""
    from PIL import ImageFont
    want = style.lower().replace(" ", "")
    dirs = [os.path.expanduser("~/Library/Fonts"), "/Library/Fonts", "/System/Library/Fonts",
            os.path.expanduser("~/.local/share/fonts"), "/usr/share/fonts", "C:/Windows/Fonts",
            os.path.expanduser("~/AppData/Local/Microsoft/Windows/Fonts")]
    for d in dirs:
        for base, _, files in os.walk(d):
            for f in files:
                if not f.lower().endswith((".ttf", ".otf")):
                    continue
                try:
                    fam, sty = ImageFont.truetype(os.path.join(base, f), 10).getname()
                except OSError:
                    continue
                sty = sty.lower().replace(" ", "")
                if (fam.lower() == family.lower() and sty == want) or \
                        (fam.lower() == f"{family} {style}".lower() and sty in ("regular", want)):
                    return os.path.join(base, f)
    return None


def near_box_width(body):
    """Reg-WrapNear box width: NEAR_TEXT at 40 px is NEAR_WRAP times wider (measured with the installed body font)."""
    path = font_file(body, BODY_STYLE)
    if not path:
        log(f"WARNING no installed file for {body} {BODY_STYLE}: Reg-WrapNear box stays 620 (it may not test a near wrap)")
        return 620
    from PIL import ImageFont
    return round(ImageFont.truetype(path, 40).getlength(NEAR_TEXT) / NEAR_WRAP)


def panel_art(path):
    """72 px 9-slice panel (border 24): dark face, light rim, rounded corners."""
    from PIL import Image, ImageDraw
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im = Image.new("RGBA", (72, 72), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 71, 71), radius=18, fill=(58, 42, 28, 255), outline=(229, 190, 69, 255), width=6)
    d.rounded_rectangle((10, 10, 61, 61), radius=10, outline=(140, 90, 31, 255), width=2)
    im.save(path)
    return path


def build_steps(art, lib_path, display, body, near_w):
    s = Steps(display, body)
    s.add("page.rename", {"id": 1, "name": "Screens"})
    s.add("page.add", {"name": "Components"}, "comps")
    s.add("page.select", {"id": {"$ref": "comps"}})

    # master: resized instance with constraints (Reg-Constraint)
    card = s.node("frame", "Reg-ScaleCard", None, 0, 0, 200, 120, {"fill": "#2A1E14", "cornerRadius": 12})
    s.node("rectangle", "Scale-Box", card, 40, 30, 120, 60,
           {"fill": GOLD, "constraints": {"horizontal": "scale", "vertical": "scale"}})
    s.node("rectangle", "Stretch-Bar", card, 10, 100, 180, 10,
           {"fill": "#8C2F1F", "constraints": {"horizontal": "leftRight", "vertical": "bottom"}})
    s.node("ellipse", "Center-Dot", card, 92, 8, 16, 16,
           {"fill": INK, "constraints": {"horizontal": "center", "vertical": "top"}})
    s.add("component.create", {"ids": [{"$ref": card}]})

    # master: glow inside an instance (Reg-Glow)
    gc = s.node("frame", "Reg-GlowCard", None, 300, 0, 220, 160, {"fill": "#1E1610", "cornerRadius": 16, "clip": False})
    s.node("ellipse", "Glow", gc, 10, 0, 200, 160,
           {"fills": [{"type": "radialGradient", "stops": [{"position": 0, "color": "#FFC24DFF"},
                                                           {"position": 1, "color": "#FFC24D00"}]}], "opacity": 0.5})
    s.text("Label", gc, 60, 60, "GLOW", display=True, size=32, fill=GOLD)
    s.add("component.create", {"ids": [{"$ref": gc}]})

    # master: children stretching with the parent, used in rotated instances (Reg-RotateNested; 0.1.22 off by 50 px
    # under a parent rotated 45 degrees)
    dm = s.node("frame", "Reg-DiamondCard", None, 600, 0, 120, 120, {"fills": [], "clip": False})
    stretch = {"horizontal": "leftRight", "vertical": "topBottom"}
    s.node("rectangle", "Edge", dm, 0, 0, 120, 120, {"fill": "#0B0705", "cornerRadius": 19, "constraints": stretch})
    s.node("rectangle", "Face", dm, 6, 6, 108, 108, {"fill": "#8C2F1F", "cornerRadius": 15, "constraints": stretch})
    s.node("rectangle", "Rim", dm, 12, 12, 96, 96,
           {"fills": [], "stroke": "#E08070", "strokeWeight": 3, "strokeAlign": "inside", "cornerRadius": 12,
            "constraints": stretch})
    s.add("component.create", {"ids": [{"$ref": dm}]})

    # master: hidden layers turned on by instances (Reg-HiddenLayer; 0.1.23 gave an Image without sprite = flat block)
    ht = s.node("frame", "Reg-HiddenTab", None, 800, 0, 220, 140, {"fill": "#2A1E14", "cornerRadius": 14, "clip": False})
    glow = s.node("ellipse", "Glow", ht, 10, 0, 200, 140,
                  {"fills": [{"type": "radialGradient", "stops": [{"position": 0, "color": "#FFC24DFF"},
                                                                  {"position": 1, "color": "#FFC24D00"}]}],
                   "opacity": 0.6, "visible": False})
    shine = s.node("rectangle", "Shine", ht, 20, 100, 180, 24,
                   {"fills": [{"type": "linearGradient", "stops": ["#E5BE45FF", "#E5BE4500"]}], "cornerRadius": 6,
                    "visible": False})
    s.text("Label", ht, 50, 40, "TAB", display=True, size=32, fill=GOLD)
    s.add("component.create", {"ids": [{"$ref": ht}]})
    s.add("component.addProperty", {"id": {"$ref": glow}, "name": "Glow", "type": "boolean", "default": False})
    s.add("component.addProperty", {"id": {"$ref": shine}, "name": "Shine", "type": "boolean", "default": False})

    # master: round plate 128 (radius 64 = half the side), children stretch (Reg-RoundResize; 0.1.35 a resized instance
    # took the master's disc image)
    rp = s.node("frame", "Reg-RoundPlate", None, 1100, 0, 128, 128, {"fills": [], "clip": False})
    s.node("rectangle", "Bg", rp, 0, 0, 128, 128, {"fill": "#5A3A22", "cornerRadius": 64, "constraints": stretch})
    s.node("rectangle", "Rim", rp, 0, 0, 128, 128,
           {"fills": [], "stroke": GOLD, "strokeWeight": 4, "strokeAlign": "inside", "cornerRadius": 64, "constraints": stretch})
    s.add("component.create", {"ids": [{"$ref": rp}]})

    # master: claimed row, text + icon + background at opacity 0.45 (Reg-TextOpacity; 0.1.40 text without stroke /
    # shadow lost its opacity. The background is a faded group of a dark fill + gold rim: one alpha for the whole group)
    fr = s.node("frame", "Reg-FadedRow", None, 1300, 0, 520, 120, {"fills": [], "clip": False})
    bg = s.node("frame", "Bg", fr, 0, 0, 520, 120, {"fills": [], "clip": False, "opacity": 0.45})
    s.node("rectangle", "Fill", bg, 0, 0, 520, 120, {"fill": "#190F07", "cornerRadius": 16, "constraints": stretch})
    s.node("rectangle", "Border", bg, 0, 0, 520, 120,
           {"fills": [], "stroke": GOLD, "strokeWeight": 3, "strokeAlign": "inside", "cornerRadius": 16, "constraints": stretch})
    s.text("Title", fr, 24, 16, "Sign in 2 days", size=36, opacity=0.45)
    s.text("Count", fr, 24, 70, "2 / 2", size=28, fill="#B8B3A9", opacity=0.45)
    s.node("rectangle", "Icon", fr, 420, 30, 60, 60, {"fill": "#8C2F1F", "cornerRadius": 30, "opacity": 0.45})
    s.add("component.create", {"ids": [{"$ref": fr}]})

    # master: vector icon, stroke 10, scale constraints (Reg-IconScale; 0.1.41 an instance at 240 scaled the master's
    # 160 image by 1.5 -> stroke 15, blurred)
    scaled = {"horizontal": "scale", "vertical": "scale"}
    ns = s.node("frame", "Reg-NoSignal", None, 1900, 0, 160, 160, {"fills": [], "clip": False})
    for name, x, y, w, h in (("Arc0", 22, 42, 116, 24), ("Arc1", 44, 74, 72, 16), ("Arc2", 64, 104, 32, 8)):
        s.node("vector", name, ns, x, y, w, h, {"fills": [], "stroke": INK, "strokeWeight": 10, "strokeCap": "round",
                                               "constraints": scaled}, path=f"M 0 {h} Q {w / 2} {-h} {w} {h}")
    # every layer is a vector, so the whole master is ONE render; an ellipse would split it into one render per layer
    s.node("vector", "Dot", ns, 71, 121, 18, 18, {"fill": INK, "constraints": scaled},
           path="M 9 0 A 9 9 0 1 1 9 18 A 9 9 0 1 1 9 0 Z")
    s.node("vector", "Slash", ns, 34, 26, 92, 116, {"fills": [], "stroke": "#D9534F", "strokeWeight": 11, "strokeCap": "round",
                                                   "constraints": scaled}, path="M 0 0 L 92 116")
    s.add("component.create", {"ids": [{"$ref": ns}]})

    # master: perk row, fixed text box near_w x 96 (Reg-WrapNear; 0.1.41 instance text 7 % wider than its box stayed on
    # one line)
    wr = s.node("frame", "Reg-PerkRow", None, 2100, 0, near_w + 80, 84, {"fill": "#2A1E14", "cornerRadius": 12, "clip": False})
    s.text("Text", wr, 20, -6, NEAR_MASTER, size=40, width=near_w, height=96,
           textAutoResize="none", textAlignVertical="middle", constraints={"horizontal": "left", "vertical": "topBottom"})
    s.add("component.create", {"ids": [{"$ref": wr}]})

    # master: panel with a Content slot (Reg-SlotShape)
    sp = s.node("frame", "Reg-SlotPanel", None, 2100 + near_w + 180, 0, 520, 300, {"fills": [], "clip": False})
    s.node("rectangle", "Bg", sp, 0, 0, 520, 300, {"fill": "#2A1E14", "cornerRadius": 16, "constraints": stretch})
    slot = s.node("frame", "Content", sp, 20, 40, 480, 220, {"fills": [], "clip": False})
    s.add("component.create", {"ids": [{"$ref": sp}]})
    s.add("component.makeSlot", {"id": {"$ref": slot}})

    # master: reward cell with a pill (radius 20, 40 tall), hug text in auto layout (Reg-ResizedPill)
    tc = s.node("frame", "Reg-TagCell", None, 2100 + near_w + 800, 0, 160, 110,
                {"fill": "#2A1E14", "cornerRadius": 12, "clip": False})
    pill = s.node("frame", "Pill", tc, 30, 60, 100, 40,
                  {"fills": [{"type": "solid", "color": "#13100E", "opacity": 0.94}], "cornerRadius": 20,
                   "layout": "horizontal", "gap": 0, "padding": [12, 18, 12, 18], "crossAlign": "center", "sizingH": "hug"})
    s.text("Count", pill, 0, 0, "×32", display=True, size=28, fill=INK)
    s.add("component.create", {"ids": [{"$ref": tc}]})

    # masters: bag cell, full and empty (two masters in one grid, as a game bag), children tagged `Icon` relative to the
    # cell; art card = one image rect inside a frame (Reg-SkinGrid)
    x0 = 2100 + near_w + 1100
    cells = {}
    for k, (name, face, mark) in enumerate((("Reg-Cell", "#3A2A1C", "Gem"), ("Reg-CellEmpty", "#1E1610", "Hole"))):
        cm = s.node("frame", name, None, x0 + k * 140, 0, 100, 100, {"fill": face, "cornerRadius": 12, "clip": False})
        ic = s.node("rectangle", "Icon", cm, 20, 20, 60, 60, {"fill": GOLD if k == 0 else "#4A3A2A", "cornerRadius": 8})
        s.add("node.set", {"ids": [{"$ref": ic}], "pluginData": {"unity": "Icon"}})
        s.node("ellipse", mark, cm, 72, 8, 20, 20, {"fill": "#8C2F1F" if k == 0 else "#0B0705"})
        s.add("component.create", {"ids": [{"$ref": cm}]})
        cells[name] = cm
    am = s.node("frame", "Reg-Art", None, x0 + 300, 0, 160, 200, {"fills": [], "clip": False})
    s.add("image.place", {"path": art, "parent": {"$ref": am}, "x": 0, "y": 0, "width": 160, "height": 200, "name": "Img"},
          "artImg")
    s.add("component.create", {"ids": [{"$ref": am}]})
    parity_refs = parity.masters(s)
    s.add("page.select", {"id": 1})

    # 0 glyph ink
    f = frame(s, "Reg-TextInk", 0)
    for va, y in (("top", 20), ("middle", 150), ("bottom", 280)):
        box = s.node("frame", f"Box-{va}", f, 20, y, 360, 110, {"fill": "#2A1E14"})
        s.text(f"Ink-{va}", box, 0, 0, "RARE BLADE", display=True, size=40, fill=GOLD,
               textAutoResize="none", width=360, height=110, textAlign="center", textAlignVertical=va)
    s.text("Body-Top", f, 400, 24, "Forge Ấ Ỷ", size=36)
    s.text("Body-Small", f, 400, 90, "Level 12 · Ễ Ặ", size=24)
    s.text("Digits", f, 400, 150, "1,250,000", display=True, size=28, fill=INK)

    # 1 wrapping
    f = frame(s, "Reg-TextWrap", 1)
    s.text("Wrap-Left", f, 20, 20, "Each strike deals bonus damage to marked targets for the next three seconds.",
           size=28, width=300, textAutoResize="height")
    s.text("Wrap-Center", f, 340, 20, "Claim a reward every day you sign in", display=True,
           size=26, fill=GOLD, width=240, textAutoResize="height", textAlign="center")
    lay = s.node("frame", "Card-Auto", f, 20, 250, 560, 10,
                 {"fill": "#2A1E14", "cornerRadius": 12, "layout": "vertical", "gap": 8, "padding": 16, "sizingV": "hug"})
    s.text("Card-Title", lay, 0, 0, "Night Chest", display=True, size=30, fill=GOLD)
    s.text("Card-Body", lay, 0, 0, "Open it for a random rare item, a handful of gems and old blade shards.", size=24,
           sizingH="fill")

    # 2 kerning off. No kerning-on case: since 0.1.22 the bridge writes no kern pairs into a project's font asset, so
    # kerned text on a project font is always wider than FigCraft (the bridge warns); a font asset dirtied by the import
    # = FAIL (dirty_fonts).
    f = frame(s, "Reg-TextKern", 2)
    s.text("Kern-off-Display", f, 20, 30, "AVATAR WAVE TOWER", display=True, size=40, fill=GOLD)
    s.text("Kern-off-Body", f, 20, 100, "Tokyo Wave AV Ty Yo", size=40)
    # hidden kerning-on text: not scored, still in the import's font map -> a bridge writing kern pairs into the font fails
    s.text("Kern-on-Hidden", f, 20, 200, "AVATAR Tokyo", display=True, size=40, features={"kern": True}, visible=False)
    s.text("Kern-on-Hidden-Body", f, 20, 270, "AVATAR Tokyo", size=40, features={"kern": True}, visible=False)

    # 3 9-slice
    f = frame(s, "Reg-NineSlice", 3)
    slice_grid(s, f, "Panel-Big", 20, 20, 400, 260, art, 24, 72)
    slice_grid(s, f, "Panel-Small", 440, 20, 140, 90, art, 24, 72)
    slice_grid(s, f, "Panel-Wide", 20, 300, 560, 100, art, 24, 72)

    # 4 bevel / corner radius
    f = frame(s, "Reg-Bevel", 4)
    s.node("vector", "Bevel-Path", f, 20, 20, 300, 140,
           {"fill": "#3A2A1C", "stroke": GOLD, "strokeWeight": 3, "strokeAlign": "inside"},
           path="M24 0 H276 L300 24 V116 L276 140 H24 L0 116 V24 Z")
    s.node("rectangle", "Round-Even", f, 340, 20, 240, 140,
           {"fill": "#3A2A1C", "cornerRadius": 24, "stroke": GOLD, "strokeWeight": 4, "strokeAlign": "inside"})
    s.node("rectangle", "Round-Mixed", f, 20, 200, 260, 160, {"fill": "#5A3A22", "cornerRadius": [32, 0, 32, 0]})
    s.node("vector", "Bevel-Tab", f, 320, 220, 240, 100, {"fill": "#8C2F1F"},
           path="M0 0 H200 L240 50 L200 100 H0 Z")

    # 5 paint: gradients / strokes / shadows
    f = frame(s, "Reg-Paint", 5)
    s.node("rectangle", "Grad-Linear", f, 20, 20, 260, 100,
           {"fills": [{"type": "linearGradient", "stops": ["#E5BE45", "#8C2F1F"]}], "cornerRadius": 10})
    s.node("ellipse", "Grad-Radial", f, 310, 20, 120, 120,
           {"fills": [{"type": "radialGradient", "stops": ["#FFF2C0", "#8C5A1F"]}]})
    s.node("rectangle", "Stroke-Center", f, 460, 30, 110, 90,
           {"fill": "#2A1E14", "stroke": INK, "strokeWeight": 6, "strokeAlign": "center"})
    s.node("rectangle", "Stroke-Outside", f, 30, 170, 160, 90,
           {"fill": "#2A1E14", "stroke": GOLD, "strokeWeight": 6, "strokeAlign": "outside"})
    inner = s.node("frame", "Inner-Frame", f, 230, 170, 160, 100,
                   {"fill": "#5A3A22", "cornerRadius": 12,
                    "effects": [{"type": "innerShadow", "color": "#000000A0", "offset": [0, 6], "radius": 10}]})
    s.text("Inner-Label", inner, 30, 30, "Button", size=28)
    s.node("rectangle", "Inner-Rect", f, 420, 170, 150, 100,
           {"fill": "#3A6A5A", "cornerRadius": 12,
            "effects": [{"type": "innerShadow", "color": "#00000080", "offset": [0, -4], "radius": 8}]})
    s.node("rectangle", "Drop-Shadow", f, 30, 300, 240, 90,
           {"fill": "#3A2A1C", "cornerRadius": 14,
            "effects": [{"type": "dropShadow", "color": "#000000C0", "offset": [0, 8], "radius": 12}]})

    # 6 glow
    f = frame(s, "Reg-Glow", 6)
    s.node("rectangle", "Panel", f, 40, 60, 260, 200, {"fill": "#2A1E14", "cornerRadius": 16})
    s.node("ellipse", "Glow-Direct", f, 60, 40, 220, 220,
           {"fills": [{"type": "radialGradient", "stops": [{"position": 0, "color": "#FFC24DFF"},
                                                           {"position": 1, "color": "#FFC24D00"}]}], "opacity": 0.35})
    s.add("instance.create", {"component": {"$ref": gc}, "parent": {"$ref": f}, "x": 340, "y": 40}, "glowInst")
    s.node("ellipse", "Glow-Spill", f, 380, 230, 260, 220,
           {"fills": [{"type": "radialGradient", "stops": [{"position": 0, "color": "#7FD7FFFF"},
                                                           {"position": 1, "color": "#7FD7FF00"}]}], "opacity": 0.5})

    # 7 rotation
    f = frame(s, "Reg-Rotate", 7)
    s.node("rectangle", "Rot-Rect", f, 80, 60, 160, 80, {"fill": GOLD, "rotation": 30})
    s.text("Rot-Text", f, 320, 60, "ROTATE", display=True, size=36, fill=INK, rotation=-15)
    clip = s.node("frame", "Rot-Clip", f, 80, 230, 200, 120, {"fill": "#3A2A1C", "clip": True, "rotation": 20})
    s.node("rectangle", "Rot-Clip-Child", clip, -30, 40, 260, 40, {"fill": "#8C2F1F"})
    s.node("vector", "Rot-Chevron", f, 400, 240, 80, 100, {"fill": INK, "rotation": 180},
           path="M0 0 L80 50 L0 100 L20 50 Z")

    # 8 constraints in resized instances
    f = frame(s, "Reg-Constraint", 8)
    s.add("instance.create", {"component": {"$ref": card}, "parent": {"$ref": f}, "x": 20, "y": 20}, "ci0")
    s.add("instance.create", {"component": {"$ref": card}, "parent": {"$ref": f}, "x": 240, "y": 20}, "ci1")
    s.add("node.set", {"ids": [{"$ref": "ci1"}], "props": {"width": 340, "height": 180}})
    s.add("instance.create", {"component": {"$ref": card}, "parent": {"$ref": f}, "x": 20, "y": 230}, "ci2")
    s.add("node.set", {"ids": [{"$ref": "ci2"}], "props": {"width": 160, "height": 170}})

    # 9 auto layout rows with nested children
    f = frame(s, "Reg-LayoutRows", 9)
    lst = s.node("frame", "List", f, 20, 20, 560, 10,
                 {"fills": [], "layout": "vertical", "gap": 12, "padding": 0, "sizingV": "hug"})
    for r in range(3):
        row = s.node("frame", f"Row-{r}", lst, 0, 0, 560, 110,
                     {"fill": "#2A1E14", "cornerRadius": 12, "layout": "horizontal", "gap": 16, "padding": 12,
                      "crossAlign": "center", "sizingH": "fill"})
        s.node("rectangle", "Icon", row, 0, 0, 72, 72, {"fill": "#8C5A1F", "cornerRadius": 10})
        s.text("Name", row, 0, 0, f"Row {r + 1}", size=28)
        btn = s.node("frame", "Btn", row, 0, 0, 160, 72, {"fill": "#5A3A22", "cornerRadius": 14})
        s.node("rectangle", "Face", btn, 4, 4, 152, 60, {"fill": "#8C2F1F", "cornerRadius": 12})
        s.text("Label", btn, 30, 16, "CLAIM", display=True, size=28, fill=GOLD)

    # 10 gamma
    f = frame(s, "Reg-Gamma", 10, fill="#000000")
    darks = ["#14100D", "#190F07", "#2A1E14", "#3A2A1C", "#5A3A22", "#8C5A1F"]
    for k, c in enumerate(darks):
        s.node("rectangle", f"Dark-{c[1:]}", f, 20 + k * 95, 20, 85, 110, {"fill": c})
    s.node("rectangle", "Gold", f, 20, 160, 270, 110, {"fill": GOLD})
    s.node("rectangle", "Black-50", f, 40, 180, 230, 70, {"fill": "#00000080"})
    s.node("rectangle", "Dark", f, 310, 160, 270, 110, {"fill": "#2A1E14"})
    s.node("rectangle", "White-30", f, 330, 180, 230, 70, {"fill": "#FFFFFF4D"})
    s.node("rectangle", "Grad-Alpha", f, 20, 300, 560, 100,
           {"fills": [{"type": "linearGradient", "stops": ["#E5BE45FF", "#E5BE4500"]}]})

    # 11 rotated instances whose children stretch with the parent (diamond button)
    f = frame(s, "Reg-RotateNested", 11)
    for k, (x, turn) in enumerate(((100, 45), (300, 45), (460, 20))):
        s.add("instance.create", {"component": {"$ref": dm}, "parent": {"$ref": f}, "x": x, "y": 120}, f"rn{k}")
        s.add("node.set", {"ids": [{"$ref": f"rn{k}"}], "props": {"rotation": turn}})
    s.add("node.set", {"ids": [{"$ref": "rn1"}], "props": {"width": 160, "height": 160}})

    # 12 hidden state layers in a frame (turned on at run time) match the shown ones exactly: sprite + alpha-corrected
    # colour (0.1.27: hidden layer without sprite, raw colour). Each Shown / Hidden pair has the same properties;
    # check_hidden_twins compares them in the prefab.
    f = frame(s, "Reg-HiddenState", 12)
    for vis, x in (("Shown", 20), ("Hidden", 320)):
        s.node("rectangle", f"Plate-{vis}", f, x, 30, 260, 120,
               {"fill": "#8C2F1F", "opacity": 0.6, "cornerRadius": 18, "stroke": GOLD, "strokeWeight": 3,
                "strokeAlign": "inside", "visible": vis == "Shown"})
        tag = s.node("frame", f"Tag-{vis}", f, x, 220, 200, 72,
                     {"fill": "#27371E", "opacity": 0.85, "cornerRadius": 14, "visible": vis == "Shown"})
        s.text(f"Tag-Label-{vis}", tag, 40, 14, "NEW", display=True, size=36, fill="#7FD06A")

    # 13 master imported from a library (read-only copy in the file): its hidden layer still gets an image (0.1.29: the
    # bridge could not turn the hidden layer on to export it -> sprite null, a solid block in Unity). check_lib_hidden
    # compares Stroke-Shown / Stroke-Hidden on the component prefab.
    f = frame(s, "Reg-LibHidden", 13)
    s.add("library.add", {"path": lib_path})
    s.add("library.import", {"library": LIB_NAME, "component": "Reg-LibButton"}, "libMain")
    s.add("instance.create", {"component": {"$ref": "libMain", "field": "component"}, "parent": {"$ref": f}, "x": 40, "y": 60},
          "libInst")

    # 14 hidden layers in a master: instance keeps them hidden / turns both on / both on + own gradient alpha / one on
    f = frame(s, "Reg-HiddenLayer", 14)
    cases = (((20, 30), {}), ((340, 30), {"Glow": True, "Shine": True}),
             ((20, 240), {"Glow": True, "Shine": True}), ((340, 240), {"Glow": True}))
    for k, ((x, y), shown) in enumerate(cases):
        s.add("instance.create", {"component": {"$ref": ht}, "parent": {"$ref": f}, "x": x, "y": y}, f"hl{k}")
        if shown:
            s.add("instance.setProperties", {"ids": [{"$ref": f"hl{k}"}], "properties": shown})
    s.add("node.find", {"root": {"$ref": "hl2"}, "name": "Shine"}, "hl2shine")
    s.add("node.set", {"ids": [{"$ref": "hl2shine", "field": "ids/0"}],
                       "props": {"fills": [{"type": "linearGradient", "stops": ["#E5BE4580", "#E5BE4500"]}]}})

    # 15 resized instances of the round plate: radius 64 kept (rounded square), radius half the side (disc), radius 32
    f = frame(s, "Reg-RoundResize", 15)
    for k, (x, y, size, radius) in enumerate(((20, 20, 128, None), (300, 20, 240, None), (20, 170, 240, 120),
                                              (300, 280, 120, 32))):
        s.add("instance.create", {"component": {"$ref": rp}, "parent": {"$ref": f}, "x": x, "y": y}, f"rr{k}")
        if size != 128:
            s.add("node.set", {"ids": [{"$ref": f"rr{k}"}], "props": {"width": size, "height": size}})
        if radius is not None:
            for part in ("Bg", "Rim"):
                s.add("node.find", {"root": {"$ref": f"rr{k}"}, "name": part}, f"rr{k}{part}")
                s.add("node.set", {"ids": [{"$ref": f"rr{k}{part}", "field": "ids/0"}], "props": {"cornerRadius": radius}})

    # 16 skin leaves "[ignore]" layers out like the importer (0.1.37: the skin job still listed them -> not found in the
    # imported prefab -> refused to save). The group is hidden so the visual check does not score what the importer
    # drops; check_skin_ignore skins this frame onto SKIN_GAME.
    f = frame(s, "Reg-SkinIgnore", 16)
    s.add("node.set", {"ids": [{"$ref": f}], "pluginData": {"unity": SKIN_GAME}})
    plate = s.node("rectangle", "Plate", f, 40, 60, 300, 160, {"fill": "#8C2F1F", "cornerRadius": 18})
    s.add("node.set", {"ids": [{"$ref": plate}], "pluginData": {"unity": "Plate"}})
    notes = s.node("frame", "Notes [ignore]", f, 360, 60, 200, 160, {"fill": "#27371E", "visible": False})
    ghost = s.node("rectangle", "Ghost", notes, 20, 20, 160, 120, {"fill": GOLD})
    s.add("node.set", {"ids": [{"$ref": ghost}], "pluginData": {"unity": "Ghost"}})

    # 17 zero-height line, stroke 5 (a phone glyph's speaker slot), scale constraints: 0.1.38 anchored to the 0-tall
    # layout box -> Image 0 tall, draws nothing. Line and vector path, each in a phone frame (a container to score).
    f = frame(s, "Reg-ZeroLine", 17)
    scale = {"horizontal": "scale", "vertical": "scale"}
    for x, kind, path in ((80, "line", None), (330, "vector", "M 0 0 L 40 0")):
        phone = s.node("frame", f"Phone-{kind}", f, x, 60, 160, 280, {"fills": [], "clip": False})
        s.node("rectangle", "Body", phone, 0, 0, 160, 280,
               {"fill": "#2A1E14", "cornerRadius": 24, "stroke": INK, "strokeWeight": 5, "strokeAlign": "inside",
                "constraints": scale})
        s.node(kind, "Speaker", phone, 60, 30, 40, 0,
               {"stroke": INK, "strokeWeight": 5, "strokeCap": "round", "constraints": scale}, path=path)

    # 18 text opacity < 1 without stroke / shadow keeps its opacity, hidden text is off (0.1.40 returned early: text at
    # 100 %, hidden text on). Faded row instance + faded text right on a panel; check_text_opacity reads CanvasGroup +
    # the hidden text in the imported prefab.
    f = frame(s, "Reg-TextOpacity", 18)
    s.add("instance.create", {"component": {"$ref": fr}, "parent": {"$ref": f}, "x": 40, "y": 30}, "fadedRow")
    panel = s.node("frame", "Panel", f, 40, 190, 520, 200, {"fill": "#2A1E14", "cornerRadius": 16})
    s.text("Faded-Body", panel, 24, 20, "Defeat 800 foes", size=36, opacity=0.45)
    s.text("Faded-Display", panel, 24, 80, "CLAIMED", display=True, size=40, fill=GOLD, opacity=0.45)
    s.text("Faded-Hidden", panel, 300, 80, "HIDDEN", display=True, size=40, fill=GOLD, visible=False)

    # 19 vector icon instance resized 160 -> 240: FigCraft keeps stroke 10, it does not scale the master's image (0.1.41)
    f = frame(s, "Reg-IconScale", 19)
    for k, (x, size) in enumerate(((40, 160), (260, 240))):
        s.add("instance.create", {"component": {"$ref": ns}, "parent": {"$ref": f}, "x": x, "y": 80}, f"is{k}")
        if size != 160:
            s.add("node.set", {"ids": [{"$ref": f"is{k}"}], "props": {"width": size, "height": size}})

    # 20 one-line text ~7 % wider than its fixed box: FigCraft wraps (0.1.41 guessed with TMP + a 15 % margin -> one
    # overflowing line). Instance with overridden text (the master fits one line) + text right on a panel.
    f = frame(s, "Reg-WrapNear", 20, w=near_w + 140)
    s.add("instance.create", {"component": {"$ref": wr}, "parent": {"$ref": f}, "x": 30, "y": 40}, "wn0")
    s.add("node.find", {"root": {"$ref": "wn0"}, "name": "Text"}, "wn0text")
    s.add("node.set", {"ids": [{"$ref": "wn0text", "field": "ids/0"}], "props": {"characters": NEAR_TEXT}})
    s.add("instance.create", {"component": {"$ref": wr}, "parent": {"$ref": f}, "x": 30, "y": 160}, "wn1")
    panel = s.node("frame", "Panel", f, 30, 280, near_w + 80, 100, {"fill": "#2A1E14", "cornerRadius": 12})
    s.text("Near-Direct", panel, 20, 2, NEAR_TEXT, size=40, width=near_w, height=96,
           textAutoResize="none", textAlignVertical="middle")

    # 21 a visible "[ignore]" group over a container (state rows drawn over a skin template): the importer drops the
    # group, the visual check's FigCraft image must drop it too (0.1.42 drew the group -> well 0.50 though the import
    # was right).
    f = frame(s, "Reg-VcIgnore", 21)
    well = s.node("frame", "Well", f, 40, 40, 520, 340, {"fill": "#2A1E14", "cornerRadius": 16})
    s.node("rectangle", "Row", well, 20, 20, 480, 84, {"fill": "#3A2A1C", "cornerRadius": 10})
    rows = s.node("frame", "Rows [ignore]", well, 0, 0, 520, 340, {"fills": [], "clip": False})
    s.node("rectangle", "Row-State", rows, 20, 20, 480, 136, {"fill": GOLD, "cornerRadius": 10})
    s.text("Row-State-Text", rows, 40, 140, NEAR_TEXT, size=36)

    # 22 stroke-only rounded layers an instance adds to its slot: no id on the component side -> 0.1.43 rendered
    # nothing, an empty Image at alpha 0. check_slot_shape: Rim-Shown / Rim-Hidden both have a sprite, the same image.
    f = frame(s, "Reg-SlotShape", 22)
    s.add("instance.create", {"component": {"$ref": sp}, "parent": {"$ref": f}, "x": 40, "y": 60}, "ss0")
    s.add("node.find", {"root": {"$ref": "ss0"}, "name": "Content"}, "ss0slot")
    for vis, x in (("Shown", 20), ("Hidden", 250)):
        s.add("node.create", {"type": "rectangle", "name": f"Rim-{vis}", "x": x, "y": 40, "width": 210, "height": 140,
                              "parent": {"$ref": "ss0slot", "field": "ids/0"}, "select": False,
                              "props": {"fills": [], "stroke": "#D8443A", "strokeWeight": 3, "strokeAlign": "inside",
                                        "cornerRadius": 19, "visible": vis == "Shown"}})

    # 23 instance pill (radius 20 frame with children) resized 40 -> 44 tall: an image drawn during the screen pass
    # (import batched) -> 0.1.44 loaded null, the pill became a flat square block. check_resized_pill: no m_Sprite
    # override set to empty.
    f = frame(s, "Reg-ResizedPill", 23)
    for k, x in enumerate((60, 330)):
        s.add("instance.create", {"component": {"$ref": tc}, "parent": {"$ref": f}, "x": x, "y": 120}, f"tc{k}")
    s.add("node.find", {"root": {"$ref": "tc1"}, "name": "Pill"}, "tc1pill")
    s.add("node.set", {"ids": [{"$ref": "tc1pill", "field": "ids/0"}], "props": {"height": 44}})

    # 24 skin onto a game row (check_skin_line, prefab SKIN_LINE_GAME; the pill is 48 tall, not 44: a 44 image drawn in
    # the page pass would hide the Reg-ResizedPill defect): Row = tagged icon + game text nobody tags -> padding stays 0
    # (0.1.44 -158 / +158); Tag = pill hugging the tagged text Text -> LayoutElement width -1, left / right padding =
    # FigCraft's 18 (the game prefab has 12; 0.1.46 kept 12: text against the edge of the hugging pill).
    f = frame(s, "Reg-SkinLine", 24)
    s.add("node.set", {"ids": [{"$ref": f}], "pluginData": {"unity": SKIN_LINE_GAME}})
    row = s.node("frame", "Row", f, 100, 80, 300, 60,
                 {"fills": [], "layout": "horizontal", "gap": 10, "padding": 0, "crossAlign": "center", "sizingH": "hug"})
    s.add("node.set", {"ids": [{"$ref": row}], "pluginData": {"unity": "Row"}})
    icon = s.node("rectangle", "Icon", row, 0, 0, 40, 40, {"fill": "#8C2F1F", "cornerRadius": 8})
    s.add("node.set", {"ids": [{"$ref": icon}], "pluginData": {"unity": "Icon"}})
    s.text("Value", row, 0, 0, "Essence ×12", size=30)
    tag = s.node("frame", "Pill", f, 100, 240, 100, 48,
                 {"fills": [{"type": "solid", "color": "#13100E", "opacity": 0.94}], "cornerRadius": 20,
                  "layout": "horizontal", "gap": 0, "padding": [12, 18, 12, 18], "crossAlign": "center", "sizingH": "hug"})
    s.add("node.set", {"ids": [{"$ref": tag}], "pluginData": {"unity": "Tag"}})
    count = s.text("Count", tag, 0, 0, "×32", display=True, size=28, fill=INK)
    s.add("node.set", {"ids": [{"$ref": count}], "pluginData": {"unity": "Text"}})

    # 25 skin onto a game grid + a missing art node (check_skin_grid, prefab SKIN_GRID_GAME). Grid: 6 cells (3 full + 3
    # empty, two masters) tagged `Cell`, one game template Grid/Cell cloned at run time: 0.1.52 copied cells 2..6 as
    # decor over the clones; now they only measure the GridLayoutGroup (cell 100, spacing 10, 3 columns). Grid2: the
    # same cells untagged, only their Icon tagged (a bag whose cells carry relative child tags): no decor from cells
    # 2..6 either. Doll/Lord: an art instance tagged `skin: rect` onto a node the game lacks: 0.1.52 made an empty
    # RectTransform; the made node takes the art (skinned twice: the second run keeps it).
    f = frame(s, "Reg-SkinGrid", 25, h=520)
    s.add("node.set", {"ids": [{"$ref": f}], "pluginData": {"unity": SKIN_GRID_GAME}})
    for gname, gy, tag_cells in (("Grid", 20, True), ("Grid2", 270, False)):
        grid = s.node("frame", gname, f, 20, gy, 340, 230, {"fills": [], "clip": False})
        s.add("node.set", {"ids": [{"$ref": grid}], "pluginData": {"unity": gname}})
        for k in range(6):
            master = cells["Reg-Cell" if k < 3 else "Reg-CellEmpty"]
            ref = f"{gname}c{k}"
            s.add("instance.create", {"component": {"$ref": master}, "parent": {"$ref": grid},
                                      "x": 10 + (k % 3) * 110, "y": 10 + (k // 3) * 110},
                  ref)
            if tag_cells:
                s.add("node.set", {"ids": [{"$ref": ref}], "pluginData": {"unity": "Cell"}})
    doll = s.node("frame", "Doll", f, 400, 20, 180, 380, {"fill": "#2A1E14", "cornerRadius": 16})
    s.add("node.set", {"ids": [{"$ref": doll}], "pluginData": {"unity": "Doll"}})
    s.add("instance.create", {"component": {"$ref": am}, "parent": {"$ref": doll}, "x": 10, "y": 90}, "lord")
    s.add("node.set", {"ids": [{"$ref": "lord"}], "pluginData": {"unity": "Lord", "skin": "rect"}})
    parity.frames(s, frame, parity_refs, art, 26)
    s.wrap_leaves()
    return s.steps


def lib_steps():
    """Small library for Reg-LibHidden: a master with a pair of identical layers, one shown and one hidden."""
    s = Steps(DISPLAY_FONT, BODY_FONT)
    s.add("file.rename", {"name": LIB_NAME})
    s.add("page.rename", {"id": 1, "name": "Components"})
    btn = s.node("frame", "Reg-LibButton", None, 0, 0, 320, 140, {"fills": [], "clip": False})
    s.node("rectangle", "Face", btn, 10, 10, 300, 120, {"fill": "#8C5A1F", "cornerRadius": 22})
    for vis in ("Shown", "Hidden"):
        s.node("rectangle", f"Stroke-{vis}", btn, 4, 4, 312, 132,
               {"fills": [], "stroke": "#E04030", "strokeWeight": 6, "strokeAlign": "inside", "cornerRadius": 26,
                "opacity": 0.8, "visible": vis == "Shown"})
    s.add("component.create", {"ids": [{"$ref": btn}]})
    s.add("library.publish", {})
    return s.steps


def figcraft_run(steps, out):
    tmp = out + ".steps.json"
    new = out[:-len(".figcraft")] + ".new.figcraft"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(steps, fh, ensure_ascii=False, indent=1)
    try:
        r = subprocess.run([fi.find_cli(), "run", tmp, "--out", new], capture_output=True, text=True, timeout=180)
    finally:
        os.remove(tmp)
    bad = [line for line in r.stdout.splitlines() if line.startswith("{") and '"ok":false' in line]
    if r.returncode != 0 or bad:
        die(2, "figcraft-cli run failed:\n" + "\n".join(bad or [r.stderr.strip()[-800:]]))
    os.replace(new, out)


def fixture_key(args):
    script = hashlib.sha256()
    for path in (os.path.abspath(__file__), parity.__file__):
        with open(path, "rb") as fh:
            script.update(fh.read())
    art = ""
    if args.panel_art:
        with open(args.panel_art, "rb") as fh:
            art = hashlib.sha256(fh.read()).hexdigest()[:12]
    return {"version": FIXTURE_VERSION, "display": args.display_font, "body": args.body_font, "bodyStyle": args.body_style, "displayStyle": args.display_style,
            "panelArt": art,
            "script": script.hexdigest()[:12]}


def build_fixture(project, args, force=False):
    """Build the fixture + its library into FIXTURE_DIR when missing or built from other inputs; returns its path."""
    folder = os.path.join(project, args.fixture_dir)
    out = os.path.join(folder, FIXTURE_NAME)
    key = fixture_key(args)
    stamp = os.path.join(folder, "fixture.json")
    if not force and os.path.exists(out) and fi.read_json(stamp) == key:
        return out
    os.makedirs(folder, exist_ok=True)
    art = os.path.abspath(args.panel_art) if args.panel_art else panel_art(os.path.join(folder, "panel.png"))
    lib = os.path.join(folder, LIB_FILE)
    figcraft_run(lib_steps(), lib)
    near_w = near_box_width(args.body_font)
    figcraft_run(build_steps(art, lib, args.display_font, args.body_font, near_w), out)
    with open(stamp, "w", encoding="utf-8") as fh:
        json.dump(key, fh, indent=1)
    log(f"fixture built: {out} (display {args.display_font}, body {args.body_font}, near-wrap box {near_w})")
    return out


# ---------------------------------------------------------------- run

def editor_holds(lock):
    """An open Editor holds Temp/UnityLockfile: lsof finds it on macOS / Linux; Windows has no lsof, but the Editor
    opens the file without sharing, so opening it fails while the Editor runs."""
    if not os.path.exists(lock):
        return False
    if os.name == "nt":
        try:
            open(lock, "a").close()
            return False
        except OSError:
            return True
    return bool(subprocess.run(["lsof", "-t", lock], capture_output=True, text=True).stdout.strip())


def check_project(project):
    if not os.path.isdir(os.path.join(project, "Assets")) or not os.path.isdir(os.path.join(project, "ProjectSettings")):
        die(2, f"{project} is not a Unity project root (pass --project)")
    lock = os.path.join(project, "Temp", "UnityLockfile")
    if editor_holds(lock):
        die(2, "an Editor is open on this project: close it first (the import runs Unity in batch on it)")
    # TMP Essential Resources live under Assets, or come from a package's Resources (embedded or in the cache)
    tmp = [p for root in ("Assets", "Packages", os.path.join("Library", "PackageCache"))
           for p in glob.glob(os.path.join(project, root, "**", "TMP Settings.asset"), recursive=True)
           if "Samples~" not in p]
    if not tmp:
        die(2, "no TMP Settings.asset under Assets or a package: import TMP Essential Resources first (the bridge "
               "refuses to import without them)")
    if git("status", "--porcelain", "--", "Packages", cwd=project).strip():
        die(2, "Packages/ has uncommitted changes: commit or revert them first (the run writes the manifest and puts it "
               "back from git)")
    sha = git("rev-parse", "HEAD", cwd=project).strip()
    git("clean", "-fdq", "--", OUT_ROOT, OUT_ROOT + ".meta", cwd=project, check=False)
    return sha


def set_bridge(project, spec):
    path = os.path.join(project, "Packages", "manifest.json")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    if os.path.isdir(spec):
        pkg = os.path.abspath(spec)
        with open(os.path.join(pkg, "package.json"), encoding="utf-8") as fh:
            version = json.load(fh)["version"]
        ref, label = "file:" + pkg, f"{version}-local"
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=pkg, capture_output=True, text=True)
        if r.returncode == 0:
            dirty = git("status", "--porcelain", "--", ".", cwd=pkg, check=False).strip()
            label = f"{version}-{r.stdout.strip()}" + ("-dirty" if dirty else "")
    elif re.fullmatch(r"\d+\.\d+\.\d+(-[\w.]+)?", spec):
        ref, label = spec, spec
    else:
        die(2, f"bridge '{spec}' is neither a version (0.1.48) nor a package folder")
    new, n = re.subn(r'("com\.ezg\.figcraft-bridge"\s*:\s*)"[^"]*"', lambda m: m.group(1) + json.dumps(ref), text)
    if n != 1:
        die(2, f"the manifest has no {PACKAGE}")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(new)
    return ref, label


def unity_flags(args):
    flags = []
    if args.unity:
        flags += ["--unity", args.unity]
    if args.build_target:
        flags += ["--build-target", args.build_target]
    if args.settings:
        flags += ["--settings", args.settings]
    for p in args.restore:
        flags += ["--restore", p]
    for p in args.clean:
        flags += ["--clean", p]
    return flags


def bridge_script(project, args, name):
    """Tools~/<name> of the bridge the manifest names now: its `file:` folder, or Library/PackageCache (when missing,
    one Unity batch run lets the Package Manager fetch it)."""
    with open(os.path.join(project, "Packages", "manifest.json"), encoding="utf-8") as fh:
        ref = json.load(fh)["dependencies"].get(PACKAGE, "")
    if ref.startswith("file:"):
        folder = ref[5:]
        if not os.path.isabs(folder):
            folder = os.path.join(project, "Packages", folder)
        path = os.path.join(folder, "Tools~", name)
        return path if os.path.exists(path) else die(2, f"no {path}")

    def cached():
        for folder in glob.glob(os.path.join(project, "Library", "PackageCache", PACKAGE + "@*")):
            if fi.read_json(os.path.join(folder, "package.json")).get("version") == ref:
                path = os.path.join(folder, "Tools~", name)
                if os.path.exists(path):
                    return path
        return None

    path = cached()
    if path is None:
        log(f"bridge {ref} is not in Library/PackageCache: one Unity batch run to fetch it")
        cwd = os.getcwd()
        os.chdir(project)
        try:
            clean_before = fi.dirty(args.restore)
            cmd = [fi.unity_binary(args.unity), "-batchmode", "-quit", "-projectPath", project,
                   "-logFile", os.path.join(project, fi.LOG_DIR, "regress-resolve.log")]
            if args.build_target:
                cmd += ["-buildTarget", args.build_target]
            os.makedirs(os.path.join(project, fi.LOG_DIR), exist_ok=True)
            subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
            fi.restore(args.restore, clean_before)
        finally:
            os.chdir(cwd)
        path = cached()
    return path or die(2, f"bridge {ref} has no Tools~/{name}")


def run_import(project, args, fixture, report_json):
    script = bridge_script(project, args, "figcraft_import.py")
    log(f"import script: {script}")
    t = time.time()
    code = subprocess.run([sys.executable, script] + unity_flags(args) +
                          ["--all", "--file", fixture, "--json", report_json], cwd=project).returncode
    return code, time.time() - t


def sheet(rows, out):
    """One row per frame: FigCraft | Unity | diff, label in a strip above."""
    from PIL import Image, ImageDraw, ImageFont
    cells, width = [], 0
    for _, label, folder in rows:
        imgs = []
        for part in ("figcraft", "unity", "diff"):
            p = os.path.join(folder or "", part + ".png")
            imgs.append(Image.open(p).convert("RGB") if folder and os.path.exists(p) else None)
        if not any(imgs):
            continue
        h = max(i.height for i in imgs if i)
        w = sum((i.width if i else 0) for i in imgs) + 16 * 2
        cells.append((label, imgs, w, h))
        width = max(width, w)
    if not cells:
        return None
    strip = 34
    total = sum(h + strip + 12 for _, _, _, h in cells) + strip
    canvas = Image.new("RGB", (width, total), (24, 24, 24))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 20)
    except OSError:
        font = ImageFont.load_default()
    draw.text((8, 6), "Bridge regress - columns: FigCraft | Unity | diff", fill=(240, 240, 240), font=font)
    y = strip
    for label, imgs, _, h in cells:
        draw.text((8, y + 6), label, fill=(240, 220, 120), font=font)
        x = 0
        for im in imgs:
            if im:
                canvas.paste(im, (x, y + strip))
                x += im.width + 16
        y += h + strip + 12
    os.makedirs(os.path.dirname(out), exist_ok=True)
    canvas.save(out, "WEBP", quality=88)
    return out


def dirty_fonts(project):
    """TMP font assets (files with `m_FontFeatureTable`) the import just changed: the bridge must not write into a
    project's fonts."""
    out = []
    for p in git("diff", "--name-only", "--", "*.asset", cwd=project, check=False).splitlines():
        try:
            with open(os.path.join(project, p), encoding="utf-8", errors="ignore") as fh:
                if "m_FontFeatureTable:" in fh.read():
                    out.append(p)
        except OSError:
            pass
    return out


def find_prefab(project, match):
    for base, _, files in os.walk(os.path.join(project, "Assets")):
        for f in files:
            if match(f):
                return os.path.join(base, f)
    return None


def split_yaml(path):
    with open(path, encoding="utf-8") as fh:
        docs = re.split(r"^--- !u!(\d+) &(-?\d+).*$", fh.read(), flags=re.M)
    return [(docs[i], docs[i + 1], docs[i + 2]) for i in range(1, len(docs) - 2, 3)]


def check_hidden_twins(project):
    """Reg-HiddenState: each <X>-Shown / <X>-Hidden pair has the same sprite (pixels), Image colour, CanvasGroup alpha."""
    return twins(project, lambda f: f == "Reg-HiddenState.prefab", "Reg-HiddenState", ("Plate", "Tag"))


def check_lib_hidden(project):
    """Reg-LibHidden: component prefab of the library master - Stroke-Hidden has the sprite / colour of Stroke-Shown."""
    return twins(project, lambda f: f.endswith(".prefab") and "Reg-LibButton" in f, "Reg-LibButton", ("Stroke",))


def check_slot_shape(project):
    """Reg-SlotShape: stroke-only rims in an instance slot - Rim-Shown / Rim-Hidden have a sprite (0.1.43: both empty,
    the twins still equal)."""
    return twins(project, lambda f: f == "Reg-SlotShape.prefab", "Reg-SlotShape", ("Rim",), need_sprite=True)


def twins(project, match, label, parts, need_sprite=False):
    path = find_prefab(project, match)
    if not path:
        return [f"no prefab {label}"]
    names, comps = {}, {}
    for cls, fid, body in split_yaml(path):
        if cls == "1":
            m = re.search(r"^\s*m_Name: (.*)$", body, re.M)
            names[fid] = m.group(1).strip() if m else ""
            continue
        go = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", body)
        if not go:
            continue
        if "m_Sprite:" in body and "m_Color:" in body:
            sprite = re.search(r"m_Sprite: \{fileID: (-?\d+)(?:, guid: (\w+))?", body)
            color = re.search(r"m_Color: \{r: ([\d.e-]+), g: ([\d.e-]+), b: ([\d.e-]+), a: ([\d.e-]+)\}", body)
            comps.setdefault(go.group(1), {})["image"] = (sprite.group(2) if sprite else None,
                                                         tuple(round(float(v), 3) for v in color.groups()) if color else None)
        elif re.search(r"^\s*m_Alpha: ", body, re.M) and "m_Interactable" in body:
            comps.setdefault(go.group(1), {})["group"] = round(float(re.search(r"m_Alpha: ([\d.e-]+)", body).group(1)), 3)
    by_name = {n: comps.get(fid, {}) for fid, n in names.items()}

    def pixels(guid):
        if not guid:
            return None
        for base, _, files in os.walk(os.path.join(project, "Assets")):
            for f in files:
                if f.endswith(".png.meta"):
                    p = os.path.join(base, f)
                    with open(p, encoding="utf-8", errors="ignore") as fh:
                        if f"guid: {guid}" in fh.read(2000):
                            from PIL import Image
                            im = Image.open(p[:-5]).convert("RGBA")
                            # premultiply: the colour of a fully clear pixel does not count
                            return im.size, [tuple(c * a // 255 for c in px[:3]) + (a,) for px in im.getdata() for a in (px[3],)]
        return "missing"

    def same(pa, pb):
        # a linear alpha curve measured on screen can differ by 1-3 levels between two layers at different places
        if not isinstance(pa, tuple) or not isinstance(pb, tuple) or pa[0] != pb[0]:
            return pa == pb
        return all(abs(x - y) <= 4 for u, v in zip(pa[1], pb[1]) for x, y in zip(u, v))

    bad = []
    for part in parts:
        a, b = by_name.get(f"{part}-Shown", {}), by_name.get(f"{part}-Hidden", {})
        ia, ib = a.get("image"), b.get("image")
        if not ia or not ib:
            bad.append(f"{part}: Image Shown {bool(ia)} / Hidden {bool(ib)}")
            continue
        if need_sprite and not (ia[0] and ib[0]):
            bad.append(f"{part}: no sprite (Shown {ia[0]} / Hidden {ib[0]})")
            continue
        if ia[1] != ib[1]:
            bad.append(f"{part}: colour Shown {ia[1]} != Hidden {ib[1]}")
        pa, pb = pixels(ia[0]), pixels(ib[0])
        if not same(pa, pb):
            bad.append(f"{part}: sprite Shown {ia[0]} != Hidden {ib[0]}" + (" (Hidden has no sprite)" if not ib[0] else ""))
        if a.get("group") != b.get("group"):
            bad.append(f"{part}: CanvasGroup alpha Shown {a.get('group')} != Hidden {b.get('group')}")
    return bad


GO_YAML = """--- !u!1 &{go}
GameObject:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  serializedVersion: 6
  m_Component:
{comps}  m_Layer: 5
  m_Name: {name}
  m_TagString: Untagged
  m_Icon: {{fileID: 0}}
  m_NavMeshLayer: 0
  m_StaticEditorFlags: 0
  m_IsActive: 1
--- !u!224 &{rt}
RectTransform:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: {go}}}
  m_LocalRotation: {{x: 0, y: 0, z: 0, w: 1}}
  m_LocalPosition: {{x: 0, y: 0, z: 0}}
  m_LocalScale: {{x: 1, y: 1, z: 1}}
  m_ConstrainProportionsScale: 0
  m_Children:
{children}  m_Father: {{fileID: {father}}}
  m_LocalEulerAnglesHint: {{x: 0, y: 0, z: 0}}
  m_AnchorMin: {{x: {amin}, y: {amin}}}
  m_AnchorMax: {{x: {amax}, y: {amax}}}
  m_AnchoredPosition: {{x: 0, y: 0}}
  m_SizeDelta: {{x: {w}, y: {h}}}
  m_Pivot: {{x: 0.5, y: 0.5}}
"""

IMAGE_YAML = """--- !u!222 &{cr}
CanvasRenderer:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: {go}}}
  m_CullTransparentMesh: 1
--- !u!114 &{img}
MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: {go}}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: 11500000, guid: {guid}, type: 3}}
  m_Name:
  m_EditorClassIdentifier:
  m_Material: {{fileID: 0}}
  m_Color: {{r: 1, g: 1, b: 1, a: 1}}
  m_RaycastTarget: 1
  m_RaycastPadding: {{x: 0, y: 0, z: 0, w: 0}}
  m_Maskable: 1
  m_OnCullStateChanged:
    m_PersistentCalls:
      m_Calls: []
  m_Sprite: {{fileID: 0}}
  m_Type: 0
  m_PreserveAspect: 0
  m_FillCenter: 1
  m_FillMethod: 4
  m_FillAmount: 1
  m_FillClockwise: 1
  m_FillOrigin: 0
  m_UseSpriteMesh: 0
  m_PixelsPerUnitMultiplier: 1
"""


def write_skin_game(project):
    """Minimal game prefab for Reg-SkinIgnore: stretched root + child `Plate` (Image). No .meta: Unity gives a GUID."""
    root = GO_YAML.format(go=100, rt=101, name="Reg-SkinIgnore", comps="  - component: {fileID: 101}\n",
                          children="  - {fileID: 201}\n", father=0, amin=0, amax=1, w=0, h=0)
    plate = GO_YAML.format(go=200, rt=201, name="Plate",
                           comps="  - component: {fileID: 201}\n  - component: {fileID: 202}\n  - component: {fileID: 203}\n",
                           children="", father=101, amin=0.5, amax=0.5, w=300, h=160)
    plate = plate.replace("  m_Children:\n  m_Father", "  m_Children: []\n  m_Father")
    text = "%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n" + root + plate + IMAGE_YAML.format(cr=202, img=203, go=200,
                                                                                             guid=UI_IMAGE_GUID)
    path = os.path.join(project, SKIN_GAME)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


MONO_YAML = """--- !u!114 &{id}
MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: {go}}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: 11500000, guid: {guid}, type: 3}}
  m_Name:
  m_EditorClassIdentifier:
{fields}"""
# uGUI HorizontalLayoutGroup, ContentSizeFitter, LayoutElement, TextMeshProUGUI (com.unity.ugui 2.x)
HLG_GUID, CSF_GUID, LE_GUID, TMP_GUID = ("30649d3a9faa99c48a7b1166b86bf2a0", "3245ec927659c4140ac4f8d17403cc18",
                                         "306cc8c2b49d7114eaa3623786fc2126", "f4688fdb7df04437aeb418b961361dc5")


def hlg(pad):
    return (f"  m_Padding:\n    m_Left: {pad}\n    m_Right: {pad}\n    m_Top: 0\n    m_Bottom: 0\n  m_ChildAlignment: 4\n"
            "  m_Spacing: 10\n  m_ChildForceExpandWidth: 0\n  m_ChildForceExpandHeight: 0\n  m_ChildControlWidth: 1\n"
            "  m_ChildControlHeight: 1\n  m_ChildScaleWidth: 0\n  m_ChildScaleHeight: 0\n  m_ReverseArrangement: 0\n")


def layout_element(w, h):
    return (f"  m_IgnoreLayout: 0\n  m_MinWidth: -1\n  m_MinHeight: -1\n  m_PreferredWidth: {w}\n  m_PreferredHeight: {h}\n"
            "  m_FlexibleWidth: -1\n  m_FlexibleHeight: -1\n  m_LayoutPriority: 1\n")


def write_prefab(path, nodes):
    """nodes: (name, parent index | None, width, height, [(script guid, YAML fields)]) -> UI prefab; Image / TMP get a
    CanvasRenderer."""
    out = "%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n"
    for i, (name, parent, w, h, comps) in enumerate(nodes):
        go, rt = 1000 + i * 100, 1001 + i * 100
        ids = [rt]
        body = ""
        for k, (guid, fields) in enumerate(comps):
            if guid in (UI_IMAGE_GUID, TMP_GUID) and 1002 + i * 100 not in ids:
                ids.append(1002 + i * 100)
                body += IMAGE_YAML.split("--- !u!114")[0].format(cr=1002 + i * 100, go=go)
            cid = 1010 + i * 100 + k
            ids.append(cid)
            if guid == UI_IMAGE_GUID:
                body += "--- !u!114" + IMAGE_YAML.split("--- !u!114")[1].format(img=cid, go=go, guid=guid)
            else:
                body += MONO_YAML.format(id=cid, go=go, guid=guid, fields=fields)
        kids = "".join(f"  - {{fileID: {1001 + j * 100}}}\n" for j, n in enumerate(nodes) if n[1] == i)
        root = parent is None
        node = GO_YAML.format(go=go, rt=rt, name=name, comps="".join(f"  - component: {{fileID: {c}}}\n" for c in ids),
                              children=kids, father=0 if root else 1001 + parent * 100,
                              amin=0 if root else 0.5, amax=1 if root else 0.5, w=0 if root else w, h=0 if root else h)
        if not kids:
            node = node.replace("  m_Children:\n  m_Father", "  m_Children: []\n  m_Father")
        out += node + body
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(out)


def write_skin_line_game(project):
    """Game prefab for Reg-SkinLine: Row (horizontal, centred, hugging) = Icon + Value (untagged, 200 wide);
    Tag (horizontal pill, padding 12, hugging) = Text (TMP)."""
    fit = "  m_HorizontalFit: 2\n  m_VerticalFit: 0\n"
    write_prefab(os.path.join(project, SKIN_LINE_GAME), [
        ("Reg-SkinLine", None, 0, 0, []),
        ("Row", 0, 300, 60, [(HLG_GUID, hlg(0)), (CSF_GUID, fit)]),
        ("Icon", 1, 40, 40, [(UI_IMAGE_GUID, ""), (LE_GUID, layout_element(40, 40))]),
        ("Value", 1, 200, 40, [(UI_IMAGE_GUID, ""), (LE_GUID, layout_element(200, 40))]),
        ("Tag", 0, 100, 44, [(UI_IMAGE_GUID, ""), (HLG_GUID, hlg(12)), (CSF_GUID, fit)]),
        ("Text", 4, 60, 40, [(TMP_GUID, "  m_text: x7\n  m_fontSize: 28\n  m_fontSizeBase: 28\n")]),
    ])


GRID_GUID = "8a8695521f0d02e499659fee002a26c2"  # uGUI GridLayoutGroup


def write_skin_grid_game(project):
    """Game prefab for Reg-SkinGrid: Grid / Grid2 (GridLayoutGroup cell 80, spacing 0, 2 columns) each = one template
    Cell (Image) > Icon (Image); Doll (Image) without the Lord the design tags."""
    grid = ("  m_Padding:\n    m_Left: 0\n    m_Right: 0\n    m_Top: 0\n    m_Bottom: 0\n  m_ChildAlignment: 0\n"
            "  m_StartCorner: 0\n  m_StartAxis: 0\n  m_CellSize: {x: 80, y: 80}\n  m_Spacing: {x: 0, y: 0}\n"
            "  m_Constraint: 1\n  m_ConstraintCount: 2\n")
    write_prefab(os.path.join(project, SKIN_GRID_GAME), [
        ("Reg-SkinGrid", None, 0, 0, []),
        ("Grid", 0, 340, 230, [(GRID_GUID, grid)]),
        ("Cell", 1, 80, 80, [(UI_IMAGE_GUID, "")]),
        ("Icon", 2, 40, 40, [(UI_IMAGE_GUID, "")]),
        ("Grid2", 0, 340, 230, [(GRID_GUID, grid)]),
        ("Cell", 4, 80, 80, [(UI_IMAGE_GUID, "")]),
        ("Icon", 5, 40, 40, [(UI_IMAGE_GUID, "")]),
        ("Doll", 0, 180, 380, [(UI_IMAGE_GUID, "")]),
    ])


def prefab_tree(path):
    """{GameObject fileID: (name, parent GameObject fileID or None, [component YAML bodies])} of a prefab."""
    names, comps, rt_go, father = {}, {}, {}, {}
    for cls, fid, body in split_yaml(path):
        if cls == "1":
            m = re.search(r"^\s*m_Name: (.*)$", body, re.M)
            names[fid] = m.group(1).strip() if m else ""
            continue
        go = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", body)
        if not go:
            continue
        comps.setdefault(go.group(1), []).append(body)
        if cls in ("224", "4"):
            rt_go[fid] = go.group(1)
            f = re.search(r"m_Father: \{fileID: (-?\d+)\}", body)
            father[go.group(1)] = f.group(1) if f else "0"
    return {g: (n, rt_go.get(father.get(g, "0")), comps.get(g, [])) for g, n in names.items()}


def has_sprite(bodies):
    return any(UI_IMAGE_GUID in b and re.search(r"m_Sprite: \{fileID: -?\d+, guid: [0-9a-f]{32}", b) for b in bodies)


def check_skin_grid(project, code, report, code2, report2):
    """Reg-SkinGrid after the first and the second skin: no decor from the repeated cells (Grid: only the template's
    fc_Gem; Grid2: at most the template's own face and fc_Gem), Grid's GridLayoutGroup measured from the 6 cells (cell
    100, spacing 10, 3 columns); Doll/Lord made and drawn (an Image with a sprite on it or on a decor child), not made
    twice."""
    bad = [f"skin exit {code}"] if code else []
    bad += [f"second skin exit {code2}"] if code2 else []
    for label, r in (("first", report), ("second", report2)):
        bad += [f"{label} skin: not found {u}" for u in r.get("unresolved") or []]
    if not (report2.get("counts") or {}).get("matchedById"):
        bad.append("second skin matched no node by its layer id")
    if any("Lord" in c for c in report2.get("created") or []):
        bad.append("second skin made Doll/Lord again")
    path = os.path.join(project, SKIN_GRID_GAME)
    if not os.path.exists(path):
        return bad + ["no game prefab Reg-SkinGrid"]
    tree = prefab_tree(path)

    def under(name):
        """(top node `name` under the root, every GameObject below it)"""
        top = next((g for g, (n, parent, _) in tree.items()
                    if n == name and parent is not None and tree[parent][0] == "Reg-SkinGrid"), None)
        out = []
        for g in tree:
            p = tree[g][1]
            while p is not None and p != top:
                p = tree[p][1] if p in tree else None
            if top is not None and p == top:
                out.append(g)
        return top, out

    grid, nodes = under("Grid")
    decor = sorted(tree[g][0] for g in nodes if tree[g][0].startswith("fc_"))
    if decor != ["fc_Gem"]:
        bad.append(f"Grid decor {decor} (only the template cell's fc_Gem: the repeated cells add none)")
    body = next((b for b in tree[grid][2] if GRID_GUID in b), "") if grid else ""
    cell = re.search(r"m_CellSize: \{x: ([\d.]+), y: ([\d.]+)\}", body)
    spacing = re.search(r"m_Spacing: \{x: ([\d.]+), y: ([\d.]+)\}", body)
    count = re.search(r"m_ConstraintCount: (\d+)", body)
    got = (cell.groups() if cell else None, spacing.groups() if spacing else None, count.group(1) if count else None)
    if got != (("100", "100"), ("10", "10"), "3"):
        bad.append(f"Grid cell / spacing / columns {got} (from the 6 FigCraft cells: 100, 10, 3)")
    _, nodes2 = under("Grid2")
    decor2 = sorted(tree[g][0] for g in nodes2 if tree[g][0].startswith("fc_"))
    if len(decor2) > 2 or any("Empty" in n or "Hole" in n for n in decor2):
        bad.append(f"Grid2 decor {decor2} (cells 2..6 add none: at most the template's face and fc_Gem)")
    _, nodes3 = under("Doll")
    lord = [g for g in nodes3 if tree[g][0] == "Lord"]
    if len(lord) != 1:
        bad.append(f"Doll has {len(lord)} Lord node(s) (one made by the skin)")
    elif not has_sprite(tree[lord[0]][2]) and not any(tree[g][1] == lord[0] and has_sprite(tree[g][2]) for g in tree):
        bad.append("Doll/Lord has no art (no Image with a sprite on it or a child): skin rect kept nothing")
    return bad


def components_by_node(path):
    """{GameObject name: [YAML body of each component]} of a prefab."""
    names, comps = {}, {}
    for cls, fid, body in split_yaml(path):
        if cls == "1":
            m = re.search(r"^\s*m_Name: (.*)$", body, re.M)
            names[fid] = m.group(1).strip() if m else ""
            continue
        go = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", body)
        if go:
            comps.setdefault(go.group(1), []).append(body)
    return {names[g]: c for g, c in comps.items() if g in names}


def check_skin_line(project, report):
    """Reg-SkinLine: Row keeps padding 0 + warns about Value; Tag/Text LayoutElement min / preferred width -1; Tag
    (hugging) left / right padding = FigCraft's 18, 18."""
    path = os.path.join(project, SKIN_LINE_GAME)
    if not os.path.exists(path):
        return ["no game prefab Reg-SkinLine"]
    by = components_by_node(path)
    bad = []
    row = next((b for b in by.get("Row", []) if "m_ChildControlWidth" in b), "")
    pad = re.search(r"m_Left: (-?\d+)\s+m_Right: (-?\d+)", row)
    if not pad or pad.groups() != ("0", "0"):
        bad.append(f"Row padding left / right {pad.groups() if pad else '?'} (must stay 0, 0: Value is untagged)")
    if not any("Row" in w and "Value" in w for w in report.get("warnings") or []):
        bad.append("no warning that Row lays out Value")
    le = next((b for b in by.get("Text", []) if "m_PreferredWidth" in b), "")
    widths = re.search(r"m_MinWidth: (-?[\d.]+)[\s\S]*m_PreferredWidth: (-?[\d.]+)", le)
    if not widths or float(widths.group(1)) != -1 or float(widths.group(2)) != -1:
        bad.append(f"Tag/Text LayoutElement width min / preferred {widths.groups() if widths else '?'} (hug text: -1, -1)")
    tag = next((b for b in by.get("Tag", []) if "m_ChildControlWidth" in b), "")
    pad = re.search(r"m_Left: (-?\d+)\s+m_Right: (-?\d+)", tag)
    if not pad or pad.groups() != ("18", "18"):
        bad.append(f"Tag padding left / right {pad.groups() if pad else '?'} (hugging pill: FigCraft's 18, 18)")
    return bad


def check_resized_pill(project):
    """Reg-ResizedPill: the screen prefab sets no m_Sprite override to empty (0.1.44: the resized pill lost its sprite)."""
    path = find_prefab(project, lambda f: f == "Reg-ResizedPill.prefab")
    if not path:
        return ["no imported prefab Reg-ResizedPill"]
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    empty = re.findall(r"propertyPath: m_Sprite\s+value:\s*\n\s+objectReference: \{fileID: 0\}", text)
    return [f"{len(empty)} m_Sprite override(s) set to empty (the pill becomes a flat square)"] if empty else []


def zero_rect_images(path):
    """Nodes with a sprite Image whose rect is 0 wide or tall (equal anchors on that axis, sizeDelta 0): draws nothing."""
    names, rects, sprites = {}, {}, set()
    vec = r"\{{x: ([-\d.e]+), y: ([-\d.e]+)\}}"
    for cls, fid, body in split_yaml(path):
        if cls == "1":
            m = re.search(r"^\s*m_Name: (.*)$", body, re.M)
            names[fid] = m.group(1).strip() if m else ""
            continue
        go = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", body)
        if not go:
            continue
        if cls == "224":
            rects[go.group(1)] = {k: tuple(float(v) for v in re.search(rf"m_{k}: " + vec.format(), body).groups())
                                  for k in ("AnchorMin", "AnchorMax", "SizeDelta")}
        elif re.search(r"m_Sprite: \{fileID: [1-9]", body):
            sprites.add(go.group(1))
    bad = []
    for go in sprites & set(rects):
        r = rects[go]
        flat = [axis for a, axis in ((0, "w"), (1, "h"))
                if abs(r["AnchorMax"][a] - r["AnchorMin"][a]) < 1e-6 and abs(r["SizeDelta"][a]) < 0.5]
        if flat:
            bad.append(f"{names.get(go, go)} ({'/'.join(flat)} 0)")
    return sorted(bad)


def check_zero_line(project):
    """Reg-ZeroLine: both lines have an Image (a line layer had none), and no sprite Image is 0 tall or wide."""
    path = find_prefab(project, lambda f: f == "Reg-ZeroLine.prefab")
    if not path:
        return ["no imported prefab Reg-ZeroLine"]
    speakers, images = set(), set()
    for cls, fid, body in split_yaml(path):
        if cls == "1" and re.search(r"^\s*m_Name: Speaker$", body, re.M):
            speakers.add(fid)
        elif cls == "114" and re.search(r"m_Sprite: \{fileID: [1-9]", body):
            images.add(re.search(r"m_GameObject: \{fileID: (-?\d+)\}", body).group(1))
    bad = [f"{len(speakers & images)} of 2 lines have a sprite"] if len(speakers & images) != 2 else []
    return bad + [f"sprite Image with rect {n}" for n in zero_rect_images(path)]


def check_text_opacity(project):
    """Reg-TextOpacity: Faded-Body / Faded-Display have CanvasGroup alpha < 1, Faded-Hidden is off (m_IsActive 0)."""
    path = find_prefab(project, lambda f: f == "Reg-TextOpacity.prefab")
    if not path:
        return ["no imported prefab Reg-TextOpacity"]
    names, active, alpha = {}, {}, {}
    for cls, fid, body in split_yaml(path):
        if cls == "1":
            m = re.search(r"^\s*m_Name: (.*)$", body, re.M)
            names[fid] = m.group(1).strip() if m else ""
            a = re.search(r"^\s*m_IsActive: (\d)", body, re.M)
            active[fid] = a is None or a.group(1) == "1"
        elif cls == "225":
            go = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", body)
            if go:
                alpha[go.group(1)] = float(re.search(r"m_Alpha: ([\d.e-]+)", body).group(1))
    by_name = {n: fid for fid, n in names.items()}
    bad = []
    for name in ("Faded-Body", "Faded-Display"):
        fid = by_name.get(name)
        if fid is None:
            bad.append(f"no {name}")
        elif alpha.get(fid, 1.0) >= 0.99:
            bad.append(f"{name} has no CanvasGroup alpha < 1 (opacity 0.45 lost)")
    fid = by_name.get("Faded-Hidden")
    if fid is None:
        bad.append("no Faded-Hidden")
    elif active[fid]:
        bad.append("Faded-Hidden (hidden in FigCraft) is on")
    return bad


def prefab_names(path):
    with open(path, encoding="utf-8") as fh:
        return re.findall(r"^\s*m_Name: (.+)$", fh.read(), re.M)


def run_skins(project, args, fixture, out_dir, frames="Reg-SkinIgnore,Reg-SkinLine,Reg-SkinGrid", name="skin",
              write=True):
    """Skin the skin frames onto prepared game prefabs in one Unity pass -> (exit code, {frame: report}); write=False
    skins the prefabs the last pass saved once more."""
    if write:
        write_skin_game(project)
        write_skin_line_game(project)
        write_skin_grid_game(project)
    script = bridge_script(project, args, "figcraft_skin.py")
    result_json = os.path.join(out_dir, name + ".json")
    if os.path.exists(result_json):
        os.remove(result_json)
    code = subprocess.run([sys.executable, script] + unity_flags(args) +
                          [frames, "--art-folder", SKIN_ART, "--file", fixture, "--no-import",
                           "--json", result_json], cwd=project).returncode
    reports = fi.read_json(result_json).get("reports") or {}
    return code, reports


def check_skin_ignore(project, code, reports):
    """Reg-SkinIgnore: fails when the skin exits non-zero, a layer is not found (unresolved), or the game prefab got a
    node of the "[ignore]" group."""
    report = reports.get("Reg-SkinIgnore") or {}
    bad = [f"skin exit {code}"] if code else []
    bad += [f"layer not found: {u}" for u in report.get("unresolved") or []]
    path = os.path.join(project, SKIN_GAME)
    if os.path.exists(path):
        bad += [f"game prefab has a node of the [ignore] group: {n}" for n in prefab_names(path)
                if "ghost" in n.lower() or "[ignore]" in n.lower()]
    return bad


def compare(now, baseline, out_dir):
    """Regression = a container that passed at the baseline and fails now, or fell more than DROP; containers failing
    at the baseline are only listed."""
    path = os.path.join(out_dir, f"{baseline}.json")
    base = fi.read_json(path).get("containers")
    if base is None:
        die(2, f"cannot read baseline {path}: run `figcraft_bridge_regress.py {baseline}` first")
    worse, known, gone = [], [], []
    for p, b in sorted(base.items()):
        n = now.get(p)
        if n is None:
            gone.append(p)
        elif b["score"] >= b["pass"] and (n["score"] < n["pass"] or b["score"] - n["score"] > DROP):
            worse.append(f"{p} {b['score']:.3f} -> {n['score']:.3f}")
        elif b["score"] < b["pass"]:
            known.append(f"{p} {b['score']:.3f} -> {n['score']:.3f} (failing at the baseline)")
    log(f"against baseline {baseline}: {len(base)} containers, {len(worse) + len(gone)} regression(s)")
    for line in worse + [f"{p}: gone in the new version" for p in gone] + known:
        print(f"    {line}")
    return not worse and not gone


def report_checks(name, bad, ok_text):
    for line in bad:
        log(f"FAIL {name}: {line}")
    if not bad:
        log(f"PASS {name}: {ok_text}")


def cmd_run(project, args):
    if not shutil.which("figcraft-cli") and not os.path.exists(os.path.expanduser("~/.local/bin/figcraft-cli")):
        die(2, "figcraft-cli not found")
    t_all = time.time()
    fixture = build_fixture(project, args)
    sha = check_project(project)
    ref, label = set_bridge(project, args.bridge)
    log(f"project {project} @ {sha[:8]}, bridge {ref}")

    out_dir = os.path.join(project, OUT_DIR)
    os.makedirs(out_dir, exist_ok=True)
    report_json = os.path.join(out_dir, f"{label}.json")
    # images imported from the fixture by an earlier run: one left on disk hides a defect that shows only when the
    # image is drawn anew (Reg-ResizedPill)
    stem = os.path.splitext(FIXTURE_NAME)[0]
    for base, dirs, _ in os.walk(os.path.join(project, "Assets")):
        if os.path.basename(base) == "Sprites" and stem in dirs:
            shutil.rmtree(os.path.join(base, stem))
            if os.path.exists(os.path.join(base, stem + ".meta")):
                os.remove(os.path.join(base, stem + ".meta"))
            dirs.remove(stem)
    try:
        code, _ = run_import(project, args, fixture, report_json)
        result = fi.read_json(report_json)
        report = result.get("report") or {}
        screens = report.get("screens") or []

        print()
        log(f"bridge {report.get('bridgeVersion') or label} ({ref}), fixture {fixture}")
        rows = []
        for s in screens:
            word = "PASS" if s.get("passed") else "FAIL"
            score = f"{s['minScore']:.3f}" if s.get("checkedVisual") else "-"
            print(f"  {word}  {s['name']:<16} min {score}" + (f"  {s['error']}" if s.get("error") else ""))
            for f in s.get("failing", [])[:6]:
                print(f"        {f}")
            folder = os.path.join(project, s["folder"]) if s.get("folder") else None
            rows.append((s["name"], f"{s['name']}  {word}  min {score}", folder))
        passed = sum(1 for s in screens if s.get("passed"))
        if report.get("error"):
            log(f"error: {report['error']}")
        if not screens:
            code = code or 1
            log(f"no frame report (the import did not run: see {fi.LOG_DIR} in the project)")

        containers = {}
        for s in screens:
            try:
                with open(os.path.join(project, s["folder"], "report.json"), encoding="utf-8") as fh:
                    containers.update({c["path"]: {"score": round(c["score"], 4), "pass": c["passScore"]}
                                       for c in json.load(fh).get("containers", [])})
            except (KeyError, OSError, ValueError):
                pass

        fonts = dirty_fonts(project)
        for p in fonts:
            log(f"FAIL font asset written by the import: {p}")
        twin_bad = check_hidden_twins(project) + check_lib_hidden(project) + check_slot_shape(project)
        for line in twin_bad:
            log(f"FAIL hidden layer differs from the shown one: {line}")
        skin_code, skin_reports = run_skins(project, args, fixture, out_dir)
        skin_bad = check_skin_ignore(project, skin_code, skin_reports)
        report_checks("skin Reg-SkinIgnore", skin_bad, "the [ignore] group stays out of the job, no node added")
        line_bad = check_skin_line(project, skin_reports.get("Reg-SkinLine") or {})
        report_checks("skin Reg-SkinLine", line_bad, "row with game text keeps its padding, hug text width -1")
        grid_code, grid_reports = run_skins(project, args, fixture, out_dir, "Reg-SkinGrid", "skin-again", write=False)
        grid_bad = check_skin_grid(project, skin_code, skin_reports.get("Reg-SkinGrid") or {}, grid_code,
                                   grid_reports.get("Reg-SkinGrid") or {})
        report_checks("skin Reg-SkinGrid", grid_bad,
                      "repeated cells add no decor and measure the grid; the made art node keeps its art when skinned again")
        pill_bad = check_resized_pill(project)
        report_checks("Reg-ResizedPill", pill_bad, "the resized pill keeps its sprite")
        zero_bad = check_zero_line(project)
        report_checks("Reg-ZeroLine", zero_bad, "both lines have a sprite, none is 0 tall or wide")
        opacity_bad = check_text_opacity(project)
        report_checks("Reg-TextOpacity", opacity_bad, "faded text has a CanvasGroup, hidden text is off")

        parity_bad = parity.check_deep_override(project) + parity.check_text_runs(project)
        report_checks("Reg-DeepOverride, Reg-TextRuns", parity_bad, "nested override kept, runs become tags")
        first = parity.object_ids(project)
        run_import(project, args, fixture, os.path.join(out_dir, "repeat.json"))
        repeat_bad = parity.check_repeat(first, parity.object_ids(project))
        report_checks("repeat import", repeat_bad, "every prefab keeps its object ids")

        proof_dir = args.proof_dir if os.path.isabs(args.proof_dir) else os.path.join(project, args.proof_dir)
        proof = sheet(rows, os.path.join(proof_dir, f"{label}.webp"))
        result.update({"bridge": ref, "label": label, "commit": sha, "project": project, "fixture": fixture,
                       "fixtureKey": fixture_key(args), "passed": passed, "total": len(screens),
                       "containers": containers, "dirtyFonts": fonts, "hiddenTwins": twin_bad, "skinIgnore": skin_bad,
                       "skinLine": line_bad, "skinGrid": grid_bad, "resizedPill": pill_bad, "zeroLine": zero_bad, "textOpacity": opacity_bad,
                       "parity": parity_bad, "repeatImport": repeat_bad,
                       "proof": proof, "seconds": round(time.time() - t_all, 1)})
        with open(report_json, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=1)
        ok = code == 0 and bool(screens) and passed == len(screens)
        log(f"{'PASS' if ok else 'FAIL'} {passed}/{len(screens)} frames · {time.time() - t_all:.0f} s · JSON {report_json}"
            + (f" · sheet {proof}" if proof else ""))
        if args.baseline and screens:
            ok = compare(containers, args.baseline, out_dir)
        ok = ok and not (fonts or twin_bad or skin_bad or line_bad or grid_bad or pill_bad or zero_bad or opacity_bad
                         or parity_bad or repeat_bad)
    finally:
        if not args.keep_manifest:
            git("checkout", "-q", "-f", "--", "Packages", cwd=project, check=False)
            git("clean", "-fdq", "--", OUT_ROOT, OUT_ROOT + ".meta", cwd=project, check=False)
    return 0 if ok else 1


def main():
    global BODY_STYLE, DISPLAY_STYLE
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bridge", help="`build`, a registry version, or a com.ezg.figcraft-bridge package folder")
    ap.add_argument("--baseline", help="label of a baseline run (e.g. 0.1.48): exit 0 when no container got worse")
    ap.add_argument("--project", help="Unity project root, a git repo (default: the git top of the current folder)")
    ap.add_argument("--keep-manifest", action="store_true", help=f"leave the manifest and {OUT_ROOT} as this run left them")
    ap.add_argument("--display-font", default=DISPLAY_FONT, help=f"display font family (default {DISPLAY_FONT})")
    ap.add_argument("--display-style", default=DISPLAY_STYLE, help=f"display font weight (default {DISPLAY_STYLE})")
    ap.add_argument("--body-font", default=BODY_FONT, help=f"body font family (default {BODY_FONT})")
    ap.add_argument("--body-style", default=BODY_STYLE, help=f"body font weight (default {BODY_STYLE})")
    ap.add_argument("--panel-art", help="72 px 9-slice panel image, border 24 (default: one drawn by this script)")
    ap.add_argument("--fixture-dir", default=FIXTURE_DIR, help=f"where the fixture is built (default {FIXTURE_DIR})")
    ap.add_argument("--proof-dir", default=OUT_DIR, help=f"folder of the FigCraft | Unity | diff sheet (default {OUT_DIR})")
    ap.add_argument("--settings", help="bridge settings asset passed to the import and skin scripts")
    ap.add_argument("--unity", help="Unity binary (default: UNITY_PATH, else the Hub path of ProjectVersion.txt)")
    ap.add_argument("--build-target", help="-buildTarget for Unity (keep the project's target to avoid a switch)")
    ap.add_argument("--restore", action="append", default=[], help="path Unity rewrites on open: put back from git")
    ap.add_argument("--clean", action="append", default=[], help="path deleted before and after each Unity run")
    args = ap.parse_args()
    BODY_STYLE = args.body_style
    DISPLAY_STYLE = args.display_style
    project = os.path.abspath(args.project) if args.project else git("rev-parse", "--show-toplevel").strip()
    if args.bridge == "build":
        build_fixture(project, args, force=True)
        print(subprocess.run([fi.find_cli(), "info", os.path.join(project, args.fixture_dir, FIXTURE_NAME)],
                             capture_output=True, text=True).stdout)
        return 0
    return cmd_run(project, args)


if __name__ == "__main__":
    sys.exit(main())
