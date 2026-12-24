#!/usr/bin/env python3
"""Build a labelled .webp stills contact sheet (rows = variants, cols = frame/age indices).

Usage:
  vfx-stills-sheet.py <out.webp> <cellW>x<cellH> <f0,f1,...> <src1> [<src2> ...]
                      [--labels "Before|Var A|Var B"] [--quality 90]

Each <src> may be a directory of frame images (.webp/.png) or an animated .webp file.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

IMG_EXTS = (".webp", ".png")
FONT_CANDIDATES = (
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
)


def load_font(size: int) -> ImageFont.ImageFont:
    for fp in FONT_CANDIDATES:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except OSError:
                continue
    return ImageFont.load_default()


def read_frame(src: str, idx: int) -> Image.Image:
    path = Path(src)
    if path.is_dir():
        files = sorted(p for p in path.iterdir() if p.suffix.lower() in IMG_EXTS and p.is_file())
        if not files:
            raise ValueError(f"no frames in {src}")
        return Image.open(files[min(idx, len(files) - 1)]).convert("RGB")
    if path.is_file():
        im = Image.open(path)
        n = getattr(im, "n_frames", 1)
        im.seek(min(idx, max(0, n - 1)))
        return im.convert("RGB").copy()
    raise ValueError(f"source not found: {src}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Assemble VFX stills contact sheet as .webp.")
    ap.add_argument("out", help="Output .webp path")
    ap.add_argument("cell", help="Cell size WxH (e.g. 240x320)")
    ap.add_argument("frames", help="Comma-separated frame indices (e.g. 0,10,20,30,45)")
    ap.add_argument("sources", nargs="+", help="Variant directories or animated .webp files")
    ap.add_argument("--labels", help="Pipe-separated row labels matching sources")
    ap.add_argument("--quality", type=int, default=90, help="WebP quality (default: 90)")
    args = ap.parse_args()

    out_path = Path(args.out)
    if out_path.suffix.lower() != ".webp":
        print("ERROR: output path must end with .webp", file=sys.stderr)
        return 2

    try:
        cw, ch = (int(x) for x in args.cell.lower().split("x"))
        indices = [int(x) for x in args.frames.split(",") if x.strip()]
    except ValueError as exc:
        print(f"ERROR: invalid cell or frame list: {exc}", file=sys.stderr)
        return 2

    labels = args.labels.split("|") if args.labels else [Path(s).name for s in args.sources]
    if len(labels) < len(args.sources):
        labels.extend(Path(s).name for s in args.sources[len(labels):])

    gap = 4
    header_h = max(24, ch // 12)
    fnt = load_font(max(13, min(20, cw // 11)))
    total_w = cw * len(indices) + gap * max(0, len(indices) - 1)
    row_h = ch + header_h
    total_h = row_h * len(args.sources) + gap * max(0, len(args.sources) - 1)

    sheet = Image.new("RGB", (total_w, total_h), (16, 15, 22))
    draw = ImageDraw.Draw(sheet)

    for r, src in enumerate(args.sources):
        y0 = r * (row_h + gap)
        for c, fidx in enumerate(indices):
            x0 = c * (cw + gap)
            try:
                cell_im = read_frame(src, fidx).resize((cw, ch), Image.Resampling.LANCZOS)
            except Exception as exc:
                print(f"ERROR: {exc}", file=sys.stderr)
                return 2
            tag = f"{labels[r]} · f{fidx}" if c == 0 else f"f{fidx}"
            draw.rectangle([x0, y0, x0 + cw - 1, y0 + header_h - 1], fill=(24, 22, 34))
            draw.text((x0 + 6, y0 + 4), tag, font=fnt, fill=(235, 232, 245))
            sheet.paste(cell_im, (x0, y0 + header_h))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="WEBP", quality=args.quality, method=4)
    print(str(out_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
