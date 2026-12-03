#!/usr/bin/env python3
"""Text clearance gate: measure every text inside its button / cell / container on UiCapture captures.

  python3 <bridge>/Tools~/figcraft_text_clearance.py Library/FigCraftBridge/capture/*.json [--json out.json] [--all]
          [--min-v 8] [--min-h 12] [--center 6] [--insets insets.json] [--rules rules.json] [--project .]

Reads UiCapture JSON captures (nodes with rect, image sprite / 9-slice, text with the real glyph ink box text.inkX/Y/W/H,
inkGlyph) and, for each visible text:
  * container = the smallest image / solid drawn BEFORE the text that holds the centre of its ink box (near full-screen
    backdrops are skipped);
  * text region = the container rect minus the sprite's own rim / bottom lip / shadow (measured on the sprite pixels:
    from the centre outwards, stop at the first colour jump or alpha < 200), mapped to screen px through the 9-slice
    (border x borderScale, shrunk when the borders are longer than the rect) or Simple (rect / sprite rect);
  * the four gaps between the ink box and the text region, optical centre offset (centred text), text outside its own
    box, text touching or covering an icon, a thin bar or another text.
Findings: top / bottom < --min-v, left / right < --min-h (negative = the text falls out of its region), offset >
--center on small containers, icon / bar / text overlap. Geometry is scaled to the design canvas (--design) first.

--insets (optional) overrides the measured rim per sprite name: {"sprite_name": [l, t, r, b], ...} in sprite px.
--rules (optional) sets other floors per path: [{"match": "<regex on text path + ' <' + container path>", "min_v": .., "min_h":
.., "center": true|false|"x", "icon_gap": .., "why": ".."}, ...]; the first match wins.

Exit 0 = no text breaks a rule, 1 = some do, 2 = bad input or Pillow missing. --all also prints the texts that pass.
"""
import argparse
import glob
import json
import os
import re
import sys
import unicodedata

sys.dont_write_bytecode = True

OPAQUE = 200
JUMP = 42.0
FULLSCREEN_SHARE = 0.85
CAP = 0.72  # cap height / font size (most display and text faces sit at 0.70-0.73)
BELOW = 0.12  # a dot below a capital (U+0323) / font size
THIN = 12  # an image thinner than 12 px is a bar / rule: the ink must keep >= BAR_GAP from it
BAR_GAP = 3
GHOST = 128  # a sprite whose highest alpha is under this is a hit area / glow, not a container
TIGHT_SHARE = 0.05  # only containers under 5 % of the design canvas (buttons, chips, cells) are checked for centring
TEXT_OVERLAP_SHARE = 0.05  # shared ink >= 5 % of the smaller text = two texts overlap (anti-aliased edge contact ignored)
INLINE_GAP = 24  # a price within 24 px of an icon on the same row = one label · icon · number block
SKIN_PREFIX = "fc_"  # decor nodes figcraft_skin adds under a tagged game node
DEFAULT_IGNORE = ["CheatMenu", "GameCheat", "/Cheat/"]

ROOT = os.getcwd()
DESIGN_W, DESIGN_H = 1080.0, 2400.0
DESIGN_AREA = DESIGN_W * DESIGN_H
Image = None
_inset_cache = {}
_art_cache = {}
_peak_cache = {}


def log(msg):
    print(f"[figcraft_text_clearance] {msg}", flush=True)


def die(code, msg):
    log(msg)
    sys.exit(code)


def _load_pillow():
    global Image
    try:
        from PIL import Image as pil_image
    except ImportError:
        die(2, "Pillow is missing: python3 -m pip install Pillow (it reads the sprite pixels)")
    Image = pil_image


def _asset_path(asset):
    return asset if os.path.isabs(asset) else os.path.join(ROOT, asset)


def _dist(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5


def _band(px, w, h, axis, i, lo, hi):
    """Mean colour of row / column i over the band [lo, hi) (smooths texture noise)."""
    acc = [0.0, 0.0, 0.0, 0.0]
    n = 0
    for j in range(lo, hi):
        p = px[i, j] if axis == "x" else px[j, i]
        for k in range(4):
            acc[k] += p[k]
        n += 1
    return [v / max(n, 1) for v in acc]


def _scan(px, w, h, axis, start, stop, step, lo, hi):
    """From the centre to the edge; returns the sprite px from the edge to the end of the face (rim + lip + shadow)."""
    prev = _band(px, w, h, axis, start, lo, hi)
    i = start
    while i != stop:
        nxt = i + step
        if nxt == stop:
            break
        cur = _band(px, w, h, axis, nxt, lo, hi)
        if cur[3] < OPAQUE or _dist(cur, prev) > JUMP:
            break
        prev = cur
        i = nxt
    edge_len = (start + 1) if step < 0 else (stop - start)
    return (i if step < 0 else (stop - 1 - i)) if edge_len else 0


def sprite_insets(img, overrides):
    """Rim / lip / shadow thickness (l, t, r, b) in sprite px; t / b in image order (top = top)."""
    name = os.path.splitext(os.path.basename(img.get("asset", "")))[0]
    if img.get("sprite") in overrides:
        return tuple(overrides[img["sprite"]]), "override"
    if name in overrides:
        return tuple(overrides[name]), "override"
    key = (img.get("asset"), img.get("rx"), img.get("ry"), img.get("rw"), img.get("rh"))
    if key in _inset_cache:
        return _inset_cache[key]
    res = ((0, 0, 0, 0), "none")
    asset = img.get("asset", "")
    path = _asset_path(asset)
    if (asset.startswith("Assets/") or os.path.isabs(asset)) and os.path.isfile(path):
        try:
            im = Image.open(path).convert("RGBA")
            fw, fh = im.size
            tw, th = img.get("texW") or fw, img.get("texH") or fh
            sx, sy = fw / tw, fh / th
            rw, rh = img.get("rw") or tw, img.get("rh") or th
            rx, ry = img.get("rx") or 0, img.get("ry") or 0
            box = (int(rx * sx), int((th - ry - rh) * sy), int((rx + rw) * sx), int((th - ry) * sy))
            im = im.crop(box)
            w, h = im.size
            px = im.load()
            cx, cy = w // 2, h // 2
            if px[cx, cy][3] < OPAQUE:
                # hollow frame (outline only): thickness = from the edge to the end of the first stroke
                def ring(axis, rng):
                    seen = 0
                    for k, i in enumerate(rng):
                        a = (px[i, cy] if axis == "x" else px[cx, i])[3]
                        if a >= OPAQUE:
                            seen = k + 1
                        elif seen:
                            return seen
                    return 0
                res = ((ring("x", range(w)) / sx, ring("y", range(h)) / sy, ring("x", range(w - 1, -1, -1)) / sx,
                        ring("y", range(h - 1, -1, -1)) / sy), "hollow")
            else:
                bx = max(1, w // 10)
                by = max(1, h // 10)
                l = _scan(px, w, h, "x", cx, -1, -1, cy - by, cy + by + 1)
                r = _scan(px, w, h, "x", cx, w, 1, cy - by, cy + by + 1)
                t = _scan(px, w, h, "y", cy, -1, -1, cx - bx, cx + bx + 1)
                b = _scan(px, w, h, "y", cy, h, 1, cx - bx, cx + bx + 1)
                res = ((l / sx, t / sy, r / sx, b / sy), "auto")
        except Exception as exc:  # psd or another format Pillow cannot read
            res = ((0, 0, 0, 0), "unreadable:" + type(exc).__name__)
    _inset_cache[key] = res
    return res


def art_box(q, box):
    """The visible part of an icon (transparent margin dropped, preserveAspect fitted) inside its clipped box `box`."""
    img = q.get("image") or {}
    asset = img.get("asset", "")
    key = (asset, img.get("rx"), img.get("ry"), img.get("rw"), img.get("rh"))
    if key not in _art_cache:
        frac = None
        path = _asset_path(asset)
        if asset.startswith("Assets/") and os.path.isfile(path):
            try:
                im = Image.open(path).convert("RGBA")
                fw, fh = im.size
                tw, th = img.get("texW") or fw, img.get("texH") or fh
                sx, sy = fw / tw, fh / th
                rw, rh = img.get("rw") or tw, img.get("rh") or th
                rx, ry = img.get("rx") or 0, img.get("ry") or 0
                im = im.crop((int(rx * sx), int((th - ry - rh) * sy), int((rx + rw) * sx), int((th - ry) * sy)))
                bb = im.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
                if bb:
                    frac = (bb[0] / im.width, bb[1] / im.height, bb[2] / im.width, bb[3] / im.height, im.width / max(1, im.height))
            except Exception:
                frac = None
        _art_cache[key] = frac
    frac = _art_cache[key]
    if not frac:
        return box
    x, y, w, h = q["x"], q["y"], q["w"], q["h"]
    if img.get("preserveAspect"):
        ar = frac[4]
        dw, dh = (w, w / ar) if w / h < ar else (h * ar, h)
        x, y, w, h = x + (w - dw) / 2, y + (h - dh) / 2, dw, dh
    a = (x + frac[0] * w, y + frac[1] * h, x + frac[2] * w, y + frac[3] * h)
    return max(a[0], box[0]), max(a[1], box[1]), min(a[2], box[2]), min(a[3], box[3])


def text_region(node, overrides):
    """Text region (x0, y0, x1, y1) in screen px (y down) of a container, and where its rim came from."""
    x, y, w, h = node["x"], node["y"], node["w"], node["h"]
    img = node.get("image") or {}
    if node.get("kind") != "image" or not img.get("sprite"):
        return (x, y, x + w, y + h), "rect"
    (l, t, r, b), src = sprite_insets(img, overrides)
    rw, rh = img.get("rw") or img.get("texW") or w, img.get("rh") or img.get("texH") or h
    if img.get("type") == "Sliced":
        bs = img.get("borderScale") or 1.0

        # a rim inside the 9-slice border is drawn x borderScale (shrunk when both borders exceed the rect); the part past
        # the border falls in the stretched middle
        def side(v, b1, b2, span_rect, span_px):
            k = min(1.0, span_rect / ((b1 + b2) * bs)) if b1 + b2 > 0 else 1.0
            if v <= b1 + 1e-6:
                return v * bs * k
            mid_px = span_px - b1 - b2
            stretch = (span_rect - (b1 + b2) * bs * k) / mid_px if mid_px > 0 else 0
            return b1 * bs * k + (v - b1) * stretch

        L = side(l, img["bl"], img["br"], w, rw)
        R = side(r, img["br"], img["bl"], w, rw)
        T = side(t, img["bt"], img["bb"], h, rh)
        B = side(b, img["bb"], img["bt"], h, rh)
    else:
        fx, fy = w / rw, h / rh
        if img.get("preserveAspect"):
            f = min(fx, fy)
            ox, oy = (w - rw * f) / 2, (h - rh * f) / 2
            L, R, T, B = ox + l * f, ox + r * f, oy + t * f, oy + b * f
        else:
            L, R, T, B = l * fx, r * fx, t * fy, b * fy
    return (x + L, y + T, x + w - R, y + h - B), src


def _contains(n, px, py):
    return n["x"] <= px <= n["x"] + n["w"] and n["y"] <= py <= n["y"] + n["h"]


def _clip_box(n, byid):
    """The rect left visible after every parent clip (Mask / RectMask2D); None = clipped away or a parent alpha of 0."""
    x0, y0, x1, y1 = n["x"], n["y"], n["x"] + n["w"], n["y"] + n["h"]
    cur = byid.get(n.get("parent"))
    if n.get("alpha", 1.0) <= 0.01:
        return None
    while cur:
        if cur.get("alpha", 1.0) <= 0.01:
            return None
        if cur.get("clip"):
            x0, y0 = max(x0, cur["x"]), max(y0, cur["y"])
            x1, y1 = min(x1, cur["x"] + cur["w"]), min(y1, cur["y"] + cur["h"])
            if x1 <= x0 or y1 <= y0:
                return None
        cur = byid.get(cur.get("parent"))
    return x0, y0, x1, y1


def _visible(n, byid):
    return _clip_box(n, byid) is not None


def _clip_contains(n, byid, px, py):
    b = _clip_box(n, byid)
    return b is not None and b[0] <= px <= b[2] and b[1] <= py <= b[3]


def _clipped(n, byid):
    b = _clip_box(n, byid)
    return b is not None and (b[0] > n["x"] + 1 or b[1] > n["y"] + 1 or b[2] < n["x"] + n["w"] - 1 or b[3] < n["y"] + n["h"] - 1)


def _covered(n, nodes, byid, ink):
    """The ink lies wholly under an opaque image / solid drawn later (a tray, a popup on top): the player never sees it."""
    for q in nodes:
        if q["id"] <= n["id"] or q["kind"] not in ("image", "solid") or _under(n, q["id"], byid):
            continue
        img = q.get("image") or {}
        if img.get("a", 1.0) < 0.95 or img.get("type") == "Filled":
            continue
        if q["kind"] == "image":
            peak = _peak_alpha(img)
            if peak is None or peak < OPAQUE:
                continue
        qb = _clip_box(q, byid)
        if qb and qb[0] <= ink[0] and qb[1] <= ink[1] and qb[2] >= ink[2] and qb[3] >= ink[3]:
            return True
    return False


def _under(n, anc_id, byid):
    while n:
        if n["id"] == anc_id:
            return True
        n = byid.get(n.get("parent"))
    return False


def _icons(nodes, byid, n, ink_area, plate, any_size=False):
    """Small images (icons) that are neither the container nor the text; any_size drops the 4 x ink area cap (short
    texts such as "0")."""
    for q in nodes:
        if q["id"] == n["id"] or q["kind"] != "image" or q is plate or not _visible(q, byid):
            continue
        qi = q.get("image") or {}
        if qi.get("type") not in ("Simple", "") or qi.get("a", 1) < 0.05 or (not any_size and q["w"] * q["h"] > 4 * ink_area):
            continue
        # a full-screen dim / blur layer of a popup is no icon, even under a large text block
        if q["w"] * q["h"] >= FULLSCREEN_SHARE * DESIGN_AREA:
            continue
        # covering >= 80 % of the container = its backing or drop shadow, not an icon
        if plate:
            ox = min(q["x"] + q["w"], plate["x"] + plate["w"]) - max(q["x"], plate["x"])
            oy = min(q["y"] + q["h"], plate["y"] + plate["h"]) - max(q["y"], plate["y"])
            if ox > 0 and oy > 0 and ox * oy >= 0.8 * plate["w"] * plate["h"]:
                continue
        yield q


def _peak_alpha(img):
    """Highest alpha of the sprite (0-255); None = unreadable."""
    asset = img.get("asset", "")
    key = (asset, img.get("rx"), img.get("ry"), img.get("rw"), img.get("rh"))
    if key not in _peak_cache:
        peak = None
        path = _asset_path(asset)
        if asset.startswith("Assets/") and os.path.isfile(path):
            try:
                peak = Image.open(path).convert("RGBA").getchannel("A").getextrema()[1]
            except Exception:
                peak = None
        _peak_cache[key] = peak
    return _peak_cache[key]


def _is_plate(n, frame_area, text=None, byid=None):
    if n["kind"] not in ("image", "solid"):
        return False
    img = n.get("image") or {}
    if img.get("a", 1.0) < 0.05 or img.get("raw"):
        return False
    # a clear hit area or a soft glow has no edge for the text to keep clear of
    peak = _peak_alpha(img) if n["kind"] == "image" else None
    if peak is not None and peak * img.get("a", 1.0) < GHOST:
        return False
    if n["kind"] == "image" and img.get("type") == "Filled":
        return False  # a fill bar is no container
    # a Slider's fill (FillArea/Fill: its rect follows the value) is a fill bar too: text on it is measured on the track
    if n["name"] == "Fill" and (byid or {}).get(n.get("parent"), {}).get("name") == "FillArea":
        return False
    # an aspect-kept image is usually an icon; it is a container only when the text is its child (name ribbon, label)
    if n["kind"] == "image" and img.get("preserveAspect") and not (text and byid and _under(byid.get(text.get("parent")), n["id"], byid)):
        return False
    return n["w"] * n["h"] < FULLSCREEN_SHARE * frame_area


def floors(path, rules, min_v, min_h):
    """Floors for this text from --rules (regex on the text path or the container path); else the defaults."""
    for r in rules:
        if re.search(r["match"], path):
            return r.get("min_v", min_v), r.get("min_h", min_h), r.get("why", ""), r.get("center", True), r.get("icon_gap", 0)
    return min_v, min_h, "", True, 0


def _to_design_px(cap):
    """Scale the geometry to design px: floors and the small-container share are in design px.
    A capture is in screen px (Overlay) or world units (Camera / World canvas); an Expand scaler keeps the canvas >= the
    design size on both axes, so at another aspect the scale follows the axis that is longer than the design frame."""
    fw, fh = cap.get("frameW", DESIGN_W), cap.get("frameH", DESIGN_H)
    if not fw or not fh:
        return
    k = max(DESIGN_W / fw, DESIGN_H / fh)
    if abs(k - 1) < 0.01:
        return
    cap["frameW"], cap["frameH"] = fw * k, fh * k
    for n in cap["nodes"]:
        for key in ("x", "y", "w", "h"):
            n[key] = n[key] * k
        t = n.get("text") or {}
        for key in ("inkX", "inkY", "inkW", "inkH", "inkDx", "inkDy"):
            if key in t:
                t[key] = t[key] * k


def measure(cap, overrides, min_v, min_h, center_tol, rules=()):
    _to_design_px(cap)
    nodes = cap["nodes"]
    byid = {n["id"]: n for n in nodes}
    frame_area = cap.get("frameW", DESIGN_W) * cap.get("frameH", DESIGN_H)
    rows = []
    inks = []
    for n in nodes:
        t = n.get("text") or {}
        if not t.get("chars", "").strip() or t.get("inkW", 0) <= 0 or n.get("kind") != "text":
            continue
        if not _visible(n, byid) or t.get("a", 1.0) <= 0.05:
            continue
        ix0, iy0 = t["inkX"], t["inkY"]
        ix1, iy1 = ix0 + t["inkW"], iy0 + t["inkH"]
        tb = _clip_box(n, byid)
        if min(ix1, tb[2]) <= max(ix0, tb[0]) or min(iy1, tb[3]) <= max(iy0, tb[1]):
            continue
        # scrolling text taller than its viewport: measure the vertical part left visible after the mask; text that
        # overflows sideways or sits off is still measured on its whole ink
        if iy1 - iy0 > tb[3] - tb[1]:
            iy0, iy1 = max(iy0, tb[1]), min(iy1, tb[3])
        if _covered(n, nodes, byid, (ix0, iy0, ix1, iy1)):
            continue
        icx, icy = (ix0 + ix1) / 2, (iy0 + iy1) / 2
        ink_area = (ix1 - ix0) * (iy1 - iy0)
        # containers count by their part left visible after the mask: a card scrolled out of the viewport is not the
        # container of a text outside it
        plates = [p for p in nodes if p["id"] < n["id"] and _is_plate(p, frame_area, n, byid) and _visible(p, byid)
                  and _contains(p, icx, icy) and _clip_contains(p, byid, icx, icy) and p["w"] * p["h"] >= 1.2 * ink_area]
        # a container cut by a mask (a list row half out of its scroll view): gaps / centre cannot be measured, note only
        if plates and _clipped(min(plates, key=lambda q: q["w"] * q["h"]), byid):
            plates = []
            n_note = "clipped-plate"
        else:
            n_note = None
        issues = []
        icon_gap = 0
        row = {"screen": cap.get("key"), "path": n["path"], "chars": t["chars"].replace("\n", " / "), "size": t.get("size"),
               "ink": [round(ix0), round(iy0), round(t["inkW"]), round(t["inkH"])], "glyph": t.get("inkGlyph", False)}
        if not t.get("inkGlyph"):
            issues.append("ink-textbounds")
        # ink outside its own text box: a note (the gap to the container is the rule); the text is drawn whole, not cut
        if ix0 < n["x"] - 1 or ix1 > n["x"] + n["w"] + 1 or iy0 < n["y"] - 1 or iy1 > n["y"] + n["h"] + 1:
            row["note"] = "overflow-rect"
        if plates:
            p = min(plates, key=lambda q: q["w"] * q["h"])
            (rx0, ry0, rx1, ry1), src = text_region(p, overrides)
            fv, fh, why, center_ok, icon_gap = floors(n["path"] + " <" + p["path"], rules, min_v, min_h)
            # an icon reaching over the container's left / right edge on the text's row (a currency icon on a number bar):
            # the text region starts after the icon's visible part (only icons of the same button as the text, wholly
            # outside its ink: an icon over the text is icon-overlap below)
            for q in _icons(nodes, byid, n, ink_area, p, any_size=True):
                if not _under(q, p.get("parent"), byid):
                    continue
                qx0, qy0, qx1, qy1 = art_box(q, _clip_box(q, byid))
                if min(iy1, qy1) - max(iy0, qy0) <= 0 or qy0 > ry1 or qy1 < ry0:
                    continue
                if qx0 < rx0 < qx1 <= ix0:
                    rx0, src = qx1 + icon_gap, src + "+icon-l"
                elif ix1 <= qx0 < rx1 < qx1:
                    rx1, src = qx0 - icon_gap, src + "+icon-r"
            gl, gt, gr, gb = ix0 - rx0, iy0 - ry0, rx1 - ix1, ry1 - iy1
            if why:
                row["rule"] = why
            row.update(container=p["path"], sprite=(p.get("image") or {}).get("sprite", ""), inset_src=src,
                       region=[round(rx0), round(ry0), round(rx1 - rx0), round(ry1 - ry0)],
                       gaps=[round(gl, 1), round(gt, 1), round(gr, 1), round(gb, 1)])
            if gt < fv or gb < fv:
                issues.append("v-gap")
            if gl < fh or gr < fh:
                issues.append("h-gap")
            # optical centre: only text placed to sit centred in its container (centred box whose centre is near the
            # region's); icons on the same row (x) / column (y) inside the region count as one block with the text.
            # An all-caps line is centred on its body (ink bottom up CAP x size): marks above capitals do not lift it.
            body_top, body_bot = iy0, iy1
            if t["chars"].upper() == t["chars"] and "\n" not in t["chars"] and not set(t["chars"]) & set("QJ,;()[]{}|/"):
                # a dot below a capital pulls the ink bottom down: body bottom = ink bottom - ~0.12 size
                below = any("̣" in unicodedata.normalize("NFD", ch) for ch in t["chars"])
                body_bot = iy1 - (BELOW * t.get("size", 0) if below else 0)
                body_top = max(iy0, body_bot - CAP * t.get("size", 0))
            ux0, uy0, ux1, uy1 = ix0, body_top, ix1, body_bot
            tight = p["w"] * p["h"] < TIGHT_SHARE * DESIGN_AREA and center_ok is not False
            owner = p.get("parent")
            # a container that is a skin decor layer: the text + icon block belongs to the node holding the decor
            while owner in byid and byid[owner]["name"].startswith(SKIN_PREFIX) and byid[owner].get("parent") in byid:
                owner = byid[owner]["parent"]
            for q in _icons(nodes, byid, n, ink_area, p) if tight else ():
                if not _under(q, owner, byid):
                    continue
                qx0, qy0, qx1, qy1 = q["x"], q["y"], q["x"] + q["w"], q["y"] + q["h"]
                if qx0 < rx0 - 2 or qx1 > rx1 + 2 or qy0 < ry0 - 2 or qy1 > ry1 + 2:
                    continue
                if min(iy1, qy1) - max(iy0, qy0) > 0:
                    ux0, ux1 = min(ux0, qx0), max(ux1, qx1)
                if min(ix1, qx1) - max(ix0, qx0) > 0:
                    uy0, uy1 = min(uy0, qy0), max(uy1, qy1)
            # one-row price button (label · icon · number): a number right after an icon already merged on the row is
            # part of the centred block
            for q in nodes if tight and (ux0, ux1) != (ix0, ix1) else ():
                qt = q.get("text") or {}
                if q is n or q.get("kind") != "text" or not qt.get("chars", "").strip() or qt.get("inkW", 0) <= 0:
                    continue
                if not _under(q, owner, byid) or not _visible(q, byid):
                    continue
                qx0, qy0 = qt["inkX"], qt["inkY"]
                qx1, qy1 = qx0 + qt["inkW"], qy0 + qt["inkH"]
                if min(iy1, qy1) - max(iy0, qy0) < 0.5 * min(iy1 - iy0, qy1 - qy0) or qx0 < rx0 - 2 or qx1 > rx1 + 2:
                    continue
                if 0 <= qx0 - ux1 <= INLINE_GAP or 0 <= ux0 - qx1 <= INLINE_GAP:
                    ux0, ux1 = min(ux0, qx0), max(ux1, qx1)
            rcx, rcy = (rx0 + rx1) / 2, (ry0 + ry1) / 2
            ah, av = str(t.get("alignH", "")), str(t.get("alignV", ""))
            tcx, tcy = n["x"] + n["w"] / 2, n["y"] + n["h"] / 2
            dx, dy = (ux0 + ux1) / 2 - rcx, (uy0 + uy1) / 2 - rcy
            row["offset"] = [round(dx, 1), round(dy, 1)]
            # a stacked block (label + price line) is measured on the real ink with its marks; keyed by container id,
            # since clones of one row share a path and grouping by path would merge every clone into one block
            row["_c"] = (p["id"], tight, [ux0, min(uy0, iy0), ux1, max(uy1, iy1)], [rx0, ry0, rx1, ry1], "Center" in ah, fv)
            if tight and "Center" in ah and abs(tcx - rcx) < 0.15 * (rx1 - rx0) and abs(dx) > center_tol:
                issues.append("off-center-x")
            if tight and center_ok != "x" and ("Middle" in av or "Center" in av) and abs(dy) > center_tol and (
                    abs(tcy - rcy) < 0.25 * (ry1 - ry0) or (uy0, uy1) != (body_top, body_bot)):
                issues.append("off-center-y")
        else:
            row["container"] = None
            if n_note:
                row["note"] = n_note
        # touching / covering an icon (the parts left visible after both clips)
        tb = _clip_box(n, byid)
        cx0, cy0, cx1, cy1 = max(ix0, tb[0]), max(iy0, tb[1]), min(ix1, tb[2]), min(iy1, tb[3])
        for q in _icons(nodes, byid, n, ink_area, min(plates, key=lambda z: z["w"] * z["h"]) if plates else None):
            qb = art_box(q, _clip_box(q, byid))
            ox = min(cx1, qb[2]) - max(cx0, qb[0]) + icon_gap
            oy = min(cy1, qb[3]) - max(cy0, qb[1]) + icon_gap
            if ox > 0 and oy > 0:
                issues.append("icon-overlap:" + q["name"])
        # a thin bar / rule (progress bar, divider) touching the ink, Filled included (neither icon nor container)
        for q in nodes:
            if q["id"] == n["id"] or q["kind"] not in ("image", "solid") or min(q["w"], q["h"]) > THIN:
                continue
            qb = _clip_box(q, byid)
            if qb is None or (q.get("image") or {}).get("a", 1) < 0.05:
                continue
            if qb[0] <= ix0 and qb[2] >= ix1 and qb[1] <= iy0 and qb[3] >= iy1:
                continue
            if min(cx1, qb[2]) - max(cx0, qb[0]) > 0 and min(cy1, qb[3]) - max(cy0, qb[1]) > -BAR_GAP:
                issues.append("bar-overlap:" + q["name"])
        row["issues"] = issues
        rows.append(row)
        inks.append((row, (cx0, cy0, cx1, cy1), t["chars"]))
    _text_overlap(inks)
    return _groups(rows, center_tol)


def _text_overlap(inks):
    """Two visible texts whose ink overlaps (a cell label over a group title, two labels in one cell): each gets
    text-overlap:<other text>. Pairs with the same text are skipped (a text shadow or an exact copy on top)."""
    for i, (row, a, chars) in enumerate(inks):
        for other, b, other_chars in inks[i + 1:]:
            if chars == other_chars:
                continue
            ox = min(a[2], b[2]) - max(a[0], b[0])
            oy = min(a[3], b[3]) - max(a[1], b[1])
            small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
            if ox > 0 and oy > 0 and ox * oy >= TEXT_OVERLAP_SHARE * small:
                row["issues"].append("text-overlap:" + other_chars[:24])
                other["issues"].append("text-overlap:" + chars[:24])


def _groups(rows, center_tol):
    """Several texts in one small container (a label over a price line): centring is checked on the merged block, not
    on each text."""
    by = {}
    for r in rows:
        c = r.get("_c")
        if c and c[1]:
            by.setdefault(c[0], []).append(r)
    for group in by.values():
        # merge stacked texts only: ink boxes overlapping on x, or on another row (a two-row card: label top left, value
        # bottom right) with at least one other text; a left label / right number on one row stay apart
        def stacked(a, b):
            return min(a[2], b[2]) > max(a[0], b[0]) or min(a[3], b[3]) <= max(a[1], b[1])

        group = [r for r in group if any(o is not r and stacked(r["_c"][2], o["_c"][2]) for o in group)]
        if len(group) < 2:
            continue
        # top / bottom gaps are measured on the whole block: the inner edge between the two lines is no margin
        for r in group:
            r["issues"] = [i for i in r["issues"] if not i.startswith("off-center") and i != "v-gap"]
        u = [min(r["_c"][2][0] for r in group), min(r["_c"][2][1] for r in group),
             max(r["_c"][2][2] for r in group), max(r["_c"][2][3] for r in group)]
        rx0, ry0, rx1, ry1 = group[0]["_c"][3]
        gt, gb = u[1] - ry0, ry1 - u[3]
        group[0]["group_gaps"] = [round(gt, 1), round(gb, 1)]
        if gt < max(r["_c"][5] for r in group) or gb < max(r["_c"][5] for r in group):
            group[0]["issues"].append("v-gap-group")
        dx, dy = (u[0] + u[2]) / 2 - (rx0 + rx1) / 2, (u[1] + u[3]) / 2 - (ry0 + ry1) / 2
        group[0]["group_offset"] = [round(dx, 1), round(dy, 1)]
        if all(r["_c"][4] for r in group) and abs(dx) > center_tol:
            group[0]["issues"].append("off-center-group-x")
        if abs(dy) > center_tol:
            group[0]["issues"].append("off-center-group-y")
    for r in rows:
        r.pop("_c", None)
    return rows


def _read_json(path, what):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        die(2, f"cannot read {what} {path}: {exc}")


def main():
    global ROOT, DESIGN_W, DESIGN_H, DESIGN_AREA
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("captures", nargs="+", help="UiCapture JSON files (globs are expanded)")
    ap.add_argument("--json", help="write every measured text row to this file")
    ap.add_argument("--all", action="store_true", help="also print the texts that pass")
    ap.add_argument("--min-v", type=float, default=8.0, help="top / bottom floor in design px (default 8)")
    ap.add_argument("--min-h", type=float, default=12.0, help="left / right floor in design px (default 12)")
    ap.add_argument("--center", type=float, default=6.0, help="optical centre tolerance in design px (default 6)")
    ap.add_argument("--design", default="1080x2400", help="design canvas WxH the floors are in (default 1080x2400)")
    ap.add_argument("--insets", help="json {sprite name: [l, t, r, b]} overriding the measured rim (sprite px)")
    ap.add_argument("--rules", help="json [{match, min_v, min_h, center, icon_gap, why}] floors per text / container path")
    ap.add_argument("--ignore", action="append", default=None,
                    help=f"skip texts whose path holds this string (repeatable; default: {', '.join(DEFAULT_IGNORE)})")
    ap.add_argument("--project", default=".", help="Unity project root the sprite paths (Assets/...) are read from")
    a = ap.parse_args()
    _load_pillow()
    ROOT = os.path.abspath(a.project)
    try:
        DESIGN_W, DESIGN_H = (float(v) for v in a.design.lower().split("x"))
    except ValueError:
        die(2, f"--design wants WxH, not {a.design}")
    DESIGN_AREA = DESIGN_W * DESIGN_H
    overrides = _read_json(a.insets, "--insets") if a.insets else {}
    rules = _read_json(a.rules, "--rules") if a.rules else []
    ignore = DEFAULT_IGNORE if a.ignore is None else a.ignore
    files = []
    for c in a.captures:
        files.extend(sorted(glob.glob(c)) or [c])
    allrows = []
    for f in files:
        try:
            with open(f, encoding="utf-8") as fh:
                cap = json.load(fh)
        except Exception as exc:
            print(f"! {f}: {exc}", file=sys.stderr)
            return 2
        rows = [r for r in measure(cap, overrides, a.min_v, a.min_h, a.center, rules)
                if not any(s in r["path"] for s in ignore)]
        allrows.extend(rows)
        bad = [r for r in rows if r["issues"]]
        print(f"## {cap.get('key')}  ({len(bad)}/{len(rows)} texts break a rule)")
        for r in rows if a.all else bad:
            g = r.get("gaps")
            gs = f"L{g[0]:+.0f} T{g[1]:+.0f} R{g[2]:+.0f} B{g[3]:+.0f}" if g else "no container"
            off = r.get("offset")
            offs = f" offset({off[0]:+.0f},{off[1]:+.0f})" if off else ""
            where = f"{r.get('container', '')} [{r.get('sprite', '')}:{r.get('inset_src', '')}]" if r.get("container") else ""
            print(f"  {'x' if r['issues'] else 'ok'} '{r['chars'][:36]}' sz{r['size'] or 0:.0f}  {gs}{offs}  {','.join(r['issues'])}")
            print(f"      {r['path']}  <- {where}")
    nbad = sum(1 for r in allrows if r["issues"])
    print(f"\nTotal: {nbad}/{len(allrows)} texts break a rule in {len(files)} capture(s) "
          f"(floors T/B {a.min_v:g}, L/R {a.min_h:g}, centre {a.center:g} px on a {DESIGN_W:g}x{DESIGN_H:g} canvas)")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(allrows, fh, ensure_ascii=False, indent=1)
    return 1 if nbad else 0


if __name__ == "__main__":
    sys.exit(main())
