#!/usr/bin/env python3
"""Audit UI button faces against their surrounding surface colour & value.

Reads every <frame>.png + <frame>.png.json (or .webp + .webp.json) pair in a directory.
For each interactive button (ignoring full-screen dim catchers > 50% area):
  - face    = dominant colour inside the button (inset 22% per edge to skip rims/labels)
  - surface = dominant colour in a 6..20 px ring around the button (excluding sibling buttons)
Measures CIEDE2000 (ΔE00), colour |ΔL*|, and Gray Dot Gain 20% |ΔL*|.
Default pass thresholds: ΔE00 >= 10.0, |ΔL*| >= 10.0, grey |ΔL*| >= 10.0.

Usage:
    python3 ~/.claude/skills/ui-surface-contrast-audit/scripts/button_surface_audit.py <dir> \
      [--out report.md] [--sheet flagged.webp] [--min-de 10] [--min-dl 10]
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import sys
from collections import Counter

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gray_dotgain20 as _gdg  # noqa: E402

SHRINK, RING_IN, RING_OUT = 0.22, 6, 20
FULLSCREEN_RATIO = 0.50
_GRAY_LUT: dict[tuple[int, int, int], int] = {}


def _lin(c: float) -> float:
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lab(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    r, g, b = (_lin(v) for v in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def de00(l1: tuple[float, float, float], l2: tuple[float, float, float]) -> float:
    L1, a1, b1 = l1
    L2, a2, b2 = l2
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    cm = (c1 + c2) / 2
    g = 0.5 * (1 - math.sqrt(cm ** 7 / (cm ** 7 + 25 ** 7)))
    a1p, a2p = a1 * (1 + g), a2 * (1 + g)
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360
    dl, dc = L2 - L1, c2p - c1p
    dh = h2p - h1p
    if c1p * c2p == 0:
        dh = 0.0
    elif dh > 180:
        dh -= 360
    elif dh < -180:
        dh += 360
    dH = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(dh / 2))
    lm, cpm = (L1 + L2) / 2, (c1p + c2p) / 2
    hs = h1p + h2p
    if c1p * c2p == 0:
        hm = hs
    elif abs(h1p - h2p) <= 180:
        hm = hs / 2
    else:
        hm = (hs + 360) / 2 if hs < 360 else (hs - 360) / 2
    t = (
        1 - 0.17 * math.cos(math.radians(hm - 30)) + 0.24 * math.cos(math.radians(2 * hm))
        + 0.32 * math.cos(math.radians(3 * hm + 6)) - 0.20 * math.cos(math.radians(4 * hm - 63))
    )
    sl = 1 + 0.015 * (lm - 50) ** 2 / math.sqrt(20 + (lm - 50) ** 2)
    sc, sh = 1 + 0.045 * cpm, 1 + 0.015 * cpm * t
    rt = -2 * math.sqrt(cpm ** 7 / (cpm ** 7 + 25 ** 7)) * math.sin(math.radians(60 * math.exp(-((hm - 275) / 25) ** 2)))
    return math.sqrt((dl / sl) ** 2 + (dc / sc) ** 2 + (dH / sh) ** 2 + rt * (dc / sc) * (dH / sh))


def dominant(px: list[tuple[int, int, int]]) -> tuple[float, float, float] | None:
    if not px:
        return None
    bins = Counter((r >> 4, g >> 4, b >> 4) for r, g, b in px)
    top = bins.most_common(1)[0][0]
    sel = [p for p in px if (p[0] >> 4, p[1] >> 4, p[2] >> 4) == top]
    return tuple(sum(c[i] for c in sel) / len(sel) for i in range(3))


def _inside(x: int, y: int, r: tuple[int, int, int, int]) -> bool:
    return r[0] <= x < r[2] and r[1] <= y < r[3]


def _gray_of(rgb: tuple[float, float, float]) -> int:
    key = tuple(int(round(v)) for v in rgb)
    if key not in _GRAY_LUT:
        im = Image.new("RGB", (1, 1), key)
        _GRAY_LUT[key] = _gdg.to_gray(im).getpixel((0, 0))[0]
    return _GRAY_LUT[key]


def measure(img: Image.Image, btn: dict, others: list[tuple[int, int, int, int]]) -> dict | None:
    w, h = img.size
    x0, y0, x1, y1 = int(btn["x"]), int(btn["y"]), int(btn["x"] + btn["rw"]), int(btn["y"] + btn["rh"])
    sx, sy = int(btn["rw"] * SHRINK), int(btn["rh"] * SHRINK)
    pix = img.load()
    face = [
        pix[x, y]
        for y in range(max(0, y0 + sy), min(h, y1 - sy), 2)
        for x in range(max(0, x0 + sx), min(w, x1 - sx), 2)
    ]
    surf = []
    for y in range(max(0, y0 - RING_OUT), min(h, y1 + RING_OUT), 2):
        for x in range(max(0, x0 - RING_OUT), min(w, x1 + RING_OUT), 2):
            if x0 - RING_IN <= x < x1 + RING_IN and y0 - RING_IN <= y < y1 + RING_IN:
                continue
            if any(_inside(x, y, o) for o in others):
                continue
            surf.append(pix[x, y])
    f, s = dominant(face), dominant(surf)
    if f is None or s is None:
        return None
    gf, gs = _gray_of(f), _gray_of(s)
    lf, ls = lab(f), lab(s)
    return {
        "face": f,
        "surface": s,
        "de": de00(lf, ls),
        "dl": abs(lf[0] - ls[0]),
        "gdl": abs(lab((gf, gf, gf))[0] - lab((gs, gs, gs))[0]),
    }


def hexc(c: tuple[float, float, float]) -> str:
    return "#%02X%02X%02X" % tuple(int(round(v)) for v in c)


def main() -> None:
    ap = argparse.ArgumentParser(description="Audit button face vs surrounding surface contrast (ΔE00 & Dot Gain 20%).")
    ap.add_argument("dir", help="Directory containing <frame>.(png|webp) and <frame>.(png|webp).json pairs")
    ap.add_argument("--out", help="Optional Markdown report path")
    ap.add_argument("--sheet", help="Optional .webp contact sheet of failed buttons")
    ap.add_argument("--min-de", type=float, default=10.0, help="Minimum ΔE00 threshold (default 10.0)")
    ap.add_argument("--min-dl", type=float, default=10.0, help="Minimum |ΔL*| threshold (default 10.0)")
    a = ap.parse_args()
    if a.sheet and not a.sheet.lower().endswith(".webp"):
        sys.exit("--sheet must end with .webp")

    json_files = sorted(set(glob.glob(os.path.join(a.dir, "*.png.json")) + glob.glob(os.path.join(a.dir, "*.webp.json"))))
    rows, crops = [], []
    for js in json_files:
        img_path = js[:-5]
        if not os.path.exists(img_path):
            continue
        data = json.load(open(js, encoding="utf-8"))
        img = Image.open(img_path).convert("RGB")
        fw = data.get("w") or img.width
        fh = data.get("h") or img.height
        screen = data.get("screen", os.path.basename(img_path))
        buttons = data.get("buttons", [])
        rects = [(int(b["x"]), int(b["y"]), int(b["x"] + b["rw"]), int(b["y"] + b["rh"])) for b in buttons]
        for i, b in enumerate(buttons):
            if b["rw"] * b["rh"] > FULLSCREEN_RATIO * fw * fh:
                continue
            others = [
                r for j, r in enumerate(rects)
                if j != i and not (r[0] <= rects[i][0] and r[2] >= rects[i][2] and r[1] <= rects[i][1] and r[3] >= rects[i][3])
            ]
            m = measure(img, b, others)
            if m is None:
                continue
            fail = m["de"] < a.min_de or m["dl"] < a.min_dl or m["gdl"] < a.min_dl
            rows.append((os.path.basename(img_path), screen, b, m, fail))
            if fail and a.sheet:
                pad = 40
                box = (
                    max(0, int(b["x"]) - pad),
                    max(0, int(b["y"]) - pad),
                    min(img.width, int(b["x"] + b["rw"]) + pad),
                    min(img.height, int(b["y"] + b["rh"]) + pad),
                )
                c = img.crop(box)
                c.thumbnail((420, 260))
                tile = Image.new("RGB", (440, 330), (24, 24, 24))
                tile.paste(c, (10, 10))
                d = ImageDraw.Draw(tile)
                btn_name = str(b.get("path", "")).split("/")[-1]
                btn_text = str(b.get("text", ""))[:18]
                d.text((10, 276), f"{screen} · {btn_name} '{btn_text}'", fill=(240, 240, 240))
                d.text((10, 296), f"face {hexc(m['face'])} on {hexc(m['surface'])} dE {m['de']:.1f} dL {m['dl']:.1f} gL {m['gdl']:.1f}", fill=(255, 200, 80))
                d.text((10, 314), os.path.basename(img_path), fill=(160, 160, 160))
                crops.append(tile)

    lines = [
        "| frame | screen | button | label | interact | face | surface | ΔE00 | |ΔL*| | grey |ΔL*| | verdict |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for fn, screen, b, m, fail in rows:
        btn_name = str(b.get("path", "")).split("/")[-1]
        btn_text = str(b.get("text", ""))[:24]
        inter = "yes" if b.get("interactable", True) else "no"
        lines.append(
            f"| {fn} | {screen} | `{btn_name}` | {btn_text} | {inter} | {hexc(m['face'])} | {hexc(m['surface'])} | {m['de']:.1f} | {m['dl']:.1f} | {m['gdl']:.1f} | {'FAIL' if fail else 'ok'} |"
        )
    text = "\n".join(lines) + "\n"
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)
    fails = sum(1 for r in rows if r[4])
    print(f"{len(rows)} buttons, {fails} fail")
    if a.sheet and crops:
        cols = 4
        sh = Image.new("RGB", (cols * 440, ((len(crops) + cols - 1) // cols) * 330), (0, 0, 0))
        for i, c in enumerate(crops):
            sh.paste(c, ((i % cols) * 440, (i // cols) * 330))
        sh.save(a.sheet, "WEBP", quality=85)


if __name__ == "__main__":
    main()
