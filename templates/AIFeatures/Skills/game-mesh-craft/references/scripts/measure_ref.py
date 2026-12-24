# measure_ref.py
# What it does: measures how well a model's silhouette matches a reference image.
#   The reference background is removed by flood fill from the image border; the render uses its
#   alpha channel (render with a transparent film). Both are cropped to their bounding box, scaled to
#   the same height and centred. Then: silhouette IoU, width/height ratio, and the width of 10
#   horizontal bands (divided by height). Overlay: red = reference has it and the model is missing it,
#   blue = the model has extra.
# Gate (blockout): IoU at least 0.85, every band within 0.05, W/H within 5 %.
# Inputs:  python -I measure_ref.py <ref.png> <render.png> <out_overlay.png> [height=256]
# Outputs: printed IoU, W/H, band deltas, gate result; <out_overlay.png>.
# Tool:    plain Python 3 + numpy + Pillow (no Blender).
# Origin:  an artist-built tool, redacted; comments translated to English.
import sys
import numpy as np
from PIL import Image
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
A = sys.argv[1:]; REF, REN, OUT = A[0], A[1], A[2]; HN = int(A[3]) if len(A) > 3 else 256


def ref_mask(path):
    im = np.asarray(Image.open(path).convert("RGBA")).astype(np.float32) / 255
    if im[..., 3].min() < 0.5: return im[..., 3] > 0.5
    rgb = im[..., :3]; border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]); bg = np.median(border, 0)
    near = np.linalg.norm(rgb - bg, axis=-1) < 0.07
    m = np.zeros(near.shape, bool); m[0] |= near[0]; m[-1] |= near[-1]; m[:, 0] |= near[:, 0]; m[:, -1] |= near[:, -1]
    while True:
        g = m.copy(); g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]; g &= near
        if (g == m).all(): break
        m = g
    return ~m


def largest(m):
    """Keep only the largest connected region: background noise specks widen the bounding box
    and shift the whole shape in the comparison."""
    H, W = m.shape; lab = np.zeros((H, W), np.int32); best, bl, cur = 0, 0, 0
    for y0, x0 in zip(*np.where(m)):
        if lab[y0, x0]: continue
        cur += 1; st = [(y0, x0)]; lab[y0, x0] = cur; n = 0
        while st:
            y, x = st.pop(); n += 1
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < H and 0 <= xx < W and m[yy, xx] and not lab[yy, xx]: lab[yy, xx] = cur; st.append((yy, xx))
        if n > best: best, bl = n, cur
    return lab == bl


def norm_mask(m):
    m = largest(m)
    ys, xs = np.where(m); m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = m.shape; W = max(1, round(w * HN / h))
    return np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((W, HN), Image.BILINEAR)) > 127, w / h


a, ra = norm_mask(ref_mask(REF)); b, rb = norm_mask(np.asarray(Image.open(REN).convert("RGBA"))[..., 3] > 127)
W = max(a.shape[1], b.shape[1])
pad = lambda m: np.pad(m, ((0, 0), ((W - m.shape[1]) // 2, W - m.shape[1] - (W - m.shape[1]) // 2)))
a, b = pad(a), pad(b)
iou = (a & b).sum() / max((a | b).sum(), 1)
bands = []
for k in range(10):
    r0, r1 = k * HN // 10, (k + 1) * HN // 10
    wa = a[r0:r1].any(0).sum() / HN; wb = b[r0:r1].any(0).sum() / HN; bands.append(wb - wa)
print("IoU %.3f | W/H ref %.3f model %.3f (off by %+.1f%%)" % (iou, ra, rb, 100 * (rb - ra) / ra))
print("bands (top to bottom, model - ref, / height):", " ".join("%+.2f" % x for x in bands))
ok = iou >= 0.85 and max(abs(x) for x in bands) <= 0.05 and abs(rb - ra) / ra <= 0.05
print("BLOCKOUT GATE:", "PASS" if ok else "FAIL")
ov = np.zeros((HN, W, 3), np.uint8); ov[a & b] = (200, 200, 200); ov[a & ~b] = (230, 60, 60); ov[~a & b] = (60, 170, 230)
Image.fromarray(ov).resize((W * 2, HN * 2), Image.NEAREST).save(OUT); print("OVERLAY", OUT)
