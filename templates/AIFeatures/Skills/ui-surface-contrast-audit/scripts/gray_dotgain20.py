#!/usr/bin/env python3
"""Gray Dot Gain 20% value-check sheet (ICC profile conversion, not naive desaturate).

Converts an sRGB UI capture through an ICC v2 Dot Gain 20% grayscale profile (matching
Photoshop Edit > Convert to Profile > Dot Gain 20%) via Pillow ImageCms, then maps back
to sRGB for side-by-side value & contrast inspection.

Usage:
    python3 ~/.claude/skills/ui-surface-contrast-audit/scripts/gray_dotgain20.py <in_img> <out.webp> [--label "text"] [--quarter]
"""
from __future__ import annotations

import argparse
import io
import struct
import sys

from PIL import Image, ImageCms, ImageDraw, ImageFont

GAIN = 0.20
BLACK_Y = 0.014
CURVE_POINTS = 1024
D50 = (0.9642, 1.0, 0.8249)


def _s15(v: float) -> bytes:
    return struct.pack(">i", int(round(v * 65536)))


def _pad(b: bytes) -> bytes:
    return b + b"\0" * (-len(b) % 4)


def dot_gain_profile() -> ImageCms.ImageCmsProfile:
    """Build an ICC v2 gray monitor profile with a 20% dot-gain tone reproduction curve."""
    curve = []
    for i in range(CURVE_POINTS):
        g = i / (CURVE_POINTS - 1)
        t = 1.0 - g
        cover = min(1.0, t + 4.0 * GAIN * t * (1.0 - t))
        y = 1.0 - cover * (1.0 - BLACK_Y)
        curve.append(int(round(max(0.0, min(1.0, y)) * 65535)))
    name = b"Dot Gain 20% Value Audit"
    desc = (
        b"desc" + b"\0" * 4 + struct.pack(">I", len(name) + 1) + name + b"\0"
        + struct.pack(">II", 0, 0) + struct.pack(">HB", 0, 0) + b"\0" * 67
    )
    wtpt = b"XYZ " + b"\0" * 4 + b"".join(_s15(v) for v in D50)
    ktrc = b"curv" + b"\0" * 4 + struct.pack(">I", len(curve)) + b"".join(struct.pack(">H", v) for v in curve)
    cprt = b"text" + b"\0" * 4 + b"No copyright\0"
    tags = [(b"desc", desc), (b"wtpt", wtpt), (b"kTRC", ktrc), (b"cprt", cprt)]
    offset = 128 + 4 + 12 * len(tags)
    table, data = b"", b""
    for sig, body in tags:
        table += sig + struct.pack(">II", offset + len(data), len(body))
        data += _pad(body)
    body = struct.pack(">I", len(tags)) + table + data
    size = 128 + len(body)
    header = (
        struct.pack(">I", size) + b"\0" * 4 + struct.pack(">I", 0x02100000) + b"mntrGRAYXYZ "
        + b"\0" * 12 + b"acsp" + b"\0" * 4 + struct.pack(">I", 0) + b"\0" * 8 + b"\0" * 8
        + struct.pack(">I", 0) + b"".join(_s15(v) for v in D50) + b"\0" * 4 + b"\0" * 16 + b"\0" * 28
    )
    assert len(header) == 128
    return ImageCms.ImageCmsProfile(io.BytesIO(header + body))


def to_gray(img: Image.Image) -> Image.Image:
    srgb = ImageCms.createProfile("sRGB")
    gray = dot_gain_profile()
    rgb = img.convert("RGB")
    k = ImageCms.profileToProfile(
        rgb, srgb, gray, renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC, outputMode="L"
    )
    return ImageCms.profileToProfile(
        k, gray, srgb, renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC, outputMode="RGB"
    )


def _font(size: int) -> ImageFont.ImageFont:
    for p in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


def sheet(src: str, label: str, quarter: bool) -> Image.Image:
    color = Image.open(src).convert("RGB")
    gray = to_gray(color)
    w, h = color.size
    rows = [(color, gray)]
    if quarter:
        q = (max(1, w // 4), max(1, h // 4))
        rows.append((color.resize(q, Image.LANCZOS), gray.resize(q, Image.LANCZOS)))
    strip = 48
    total_h = strip + sum(strip + r[0].height for r in rows)
    out = Image.new("RGB", (w * 2 + 8, total_h), (60, 60, 60))
    d = ImageDraw.Draw(out)
    d.rectangle((0, 0, out.width, strip), fill=(0, 0, 0))
    d.text((12, 10), label, fill=(255, 220, 80), font=_font(26))
    y = strip
    for i, (c, g) in enumerate(rows):
        tag = "100%" if i == 0 else "25% (phone size)"
        d.rectangle((0, y, out.width, y + strip), fill=(20, 20, 20))
        d.text((12, y + 10), f"Colour, {tag}", fill=(255, 255, 255), font=_font(22))
        d.text((w + 20, y + 10), f"Gray Dot Gain 20% (ICC), {tag}", fill=(255, 255, 255), font=_font(22))
        y += strip
        out.paste(c, (0, y))
        out.paste(g, (w + 8, y))
        y += c.height
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Build side-by-side Colour | Gray Dot Gain 20% .webp value sheet.")
    ap.add_argument("src", help="Input image (.png/.webp/.jpg)")
    ap.add_argument("out", help="Output .webp path")
    ap.add_argument("--label", default="", help="Header label placed outside the frame")
    ap.add_argument("--quarter", action="store_true", help="Include 25%% phone-size row")
    a = ap.parse_args()
    if not a.out.lower().endswith(".webp"):
        sys.exit("Output file must end with .webp")
    sheet(a.src, a.label or a.src, a.quarter).save(a.out, "WEBP", quality=90)
    print(a.out)


if __name__ == "__main__":
    main()
