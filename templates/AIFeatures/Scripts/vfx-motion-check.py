#!/usr/bin/env python3
"""Measure VFX motion between frames (frame dir or animated .webp) before review.

Usage:
  vfx-motion-check.py <frames_dir_or_webp> [--box x0,y0,x1,y1] [--frames 12,24,36]
                      [--step 2] [--min-diff 0.5] [--polar cx,cy,r0,r1]
  vfx-motion-check.py <actual_dir_or_webp> --ref <ref_dir_or_webp> [--box x0,y0,x1,y1] [--step 3]

Exit codes: 0 = pass / measured; 1 = below --min-diff threshold (frozen/stalled); 2 = bad input.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

IMG_EXTS = (".webp", ".png")


def load_frames(src: str) -> list[Image.Image]:
    path = Path(src)
    if path.is_dir():
        files = sorted(p for p in path.iterdir() if p.suffix.lower() in IMG_EXTS and p.is_file())
        if not files:
            raise ValueError(f"no frame images (.webp/.png) found in {src}")
        return [Image.open(p).convert("RGB") for p in files]
    if path.is_file():
        im = Image.open(path)
        n = getattr(im, "n_frames", 1)
        out: list[Image.Image] = []
        for idx in range(n):
            im.seek(idx)
            out.append(im.convert("RGB").copy())
        return out
    raise ValueError(f"source not found: {src}")


def parse_box(raw: str | None) -> tuple[int, int, int, int] | None:
    if not raw:
        return None
    parts = [int(x) for x in raw.split(",")]
    if len(parts) != 4:
        raise ValueError("--box expects x0,y0,x1,y1")
    return parts[0], parts[1], parts[2], parts[3]


def crop_opt(im: Image.Image, box: tuple[int, int, int, int] | None) -> Image.Image:
    return im.crop(box) if box else im


def polar_profile(im: Image.Image, cx: float, cy: float, r0: float, r1: float, bins: int = 72) -> list[float]:
    gray = im.convert("L")
    w, h = gray.size
    px = gray.load()
    rings = max(4, int(round((r1 - r0) / 3)))
    prof: list[float] = []
    for b in range(bins):
        ang = (2.0 * math.pi * b) / bins
        ca, sa = math.cos(ang), math.sin(ang)
        acc = 0.0
        cnt = 0
        for ri in range(rings):
            r = r0 + (r1 - r0) * (ri + 0.5) / rings
            x = int(round(cx + ca * r))
            y = int(round(cy + sa * r))
            if 0 <= x < w and 0 <= y < h:
                acc += px[x, y]
                cnt += 1
        prof.append(acc / cnt if cnt else 0.0)
    mean = sum(prof) / len(prof)
    return [v - mean for v in prof]


def rotation_deg(a: Image.Image, b: Image.Image, polar: tuple[float, float, float, float], bins: int = 72) -> float:
    pa = polar_profile(a, *polar, bins=bins)
    pb = polar_profile(b, *polar, bins=bins)
    norm_a = math.sqrt(sum(v * v for v in pa))
    norm_b = math.sqrt(sum(v * v for v in pb))
    if norm_a < 1e-6 or norm_b < 1e-6:
        return 0.0
    best_shift = 0
    best_corr = -2.0
    for shift in range(bins):
        corr = sum(pa[i] * pb[(i + shift) % bins] for i in range(bins)) / (norm_a * norm_b)
        if corr > best_corr:
            best_corr = corr
            best_shift = shift
    if best_shift > bins // 2:
        best_shift -= bins
    return round(best_shift * (360.0 / bins), 2)


def main() -> int:
    ap = argparse.ArgumentParser(description="Measure VFX frame-to-frame motion or reference parity.")
    ap.add_argument("source", help="Directory of frames (.webp/.png) or animated .webp file")
    ap.add_argument("--box", help="Crop ROI: x0,y0,x1,y1")
    ap.add_argument("--frames", help="Comma-separated frame indices (default: 4 evenly spaced mid-life frames)")
    ap.add_argument("--step", type=int, default=2, help="Frame delta for motion diff (default: 2)")
    ap.add_argument("--min-diff", type=float, default=None, help="Fail (exit 1) if max measured diff < threshold")
    ap.add_argument("--polar", help="Measure angular rotation (deg/step): cx,cy,r0,r1")
    ap.add_argument("--ref", help="Reference frame dir or animated .webp for parity diff")
    args = ap.parse_args()

    try:
        frames = load_frames(args.source)
        box = parse_box(args.box)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.ref:
        try:
            ref_frames = load_frames(args.ref)
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        n = min(len(frames), len(ref_frames))
        if n == 0:
            print("ERROR: no overlapping frames to compare", file=sys.stderr)
            return 2
        step = max(1, args.step)
        vals = [
            sum(ImageStat.Stat(ImageChops.difference(crop_opt(frames[i], box), crop_opt(ref_frames[i], box))).mean) / 3.0
            for i in range(0, n, step)
        ]
        print(f"parity_diff frames={len(vals)} avg={sum(vals)/len(vals):.2f} max={max(vals):.2f}")
        return 0

    step = max(1, args.step)
    if len(frames) <= step:
        print(f"ERROR: need > {step} frames (got {len(frames)})", file=sys.stderr)
        return 2

    if args.frames:
        indices = [int(x) for x in args.frames.split(",") if x.strip()]
    else:
        lo = max(0, len(frames) // 5)
        hi = max(lo + 1, len(frames) - step - 1)
        span = hi - lo
        indices = sorted({lo + (span * k) // 4 for k in range(4)})

    diffs: dict[int, float] = {}
    rots: dict[int, float] = {}
    polar = tuple(float(x) for x in args.polar.split(",")) if args.polar else None
    if polar is not None and len(polar) != 4:
        print("ERROR: --polar expects cx,cy,r0,r1", file=sys.stderr)
        return 2

    for idx in indices:
        if idx < 0 or idx + step >= len(frames):
            continue
        a = crop_opt(frames[idx], box).convert("L")
        b = crop_opt(frames[idx + step], box).convert("L")
        diffs[idx] = round(ImageStat.Stat(ImageChops.difference(a, b)).mean[0], 2)
        if polar is not None:
            rots[idx] = rotation_deg(frames[idx], frames[idx + step], polar)

    if not diffs:
        print("ERROR: no valid frame indices in range", file=sys.stderr)
        return 2

    max_diff = max(diffs.values())
    avg_diff = round(sum(diffs.values()) / len(diffs), 2)
    print(f"motion_diff step={step} avg={avg_diff} max={max_diff} frames={diffs}")
    if rots:
        print(f"polar_rot_deg step={step} frames={rots}")
    if args.min_diff is not None and max_diff < args.min_diff:
        print(f"FAIL: max motion diff {max_diff} < min_diff {args.min_diff} (frozen/stalled)", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
