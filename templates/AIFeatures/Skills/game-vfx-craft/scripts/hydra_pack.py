"""Sheet hydra (sprite-gen) → flipbook FX dùng được: chọn khung, ép N màu phẳng theo bảng (màu gần nhất), gộp mảng (median),
xoá đốm sáng bóng nhỏ, cắt mọi khung theo MỘT hộp chung (giữ đáy đúng chỗ, cân giữa trục x), cạnh khung ≤ max, sheet cols × rows.

python -I hydra_pack.py <sheet.webp> <ra.png> --grid 4x4 --frames 1-10 --pal 478FE0,80C0F0,F0FAFF [--speck 220] [--max 256] [--out 4x4] [--edgefade 0.14]
- --frames: khung giữ (đếm từ 0, trái → phải, trên → dưới). Bỏ khung 0 nếu khác dáng ảnh gốc, bỏ khung cuối mờ / khói hỏng (hay gặp).
- --pal: màu phẳng theo thứ tự đậm → nhạt; màu CUỐI coi là "trắng / bóng" — mảng của nó nhỏ hơn --speck px thì đổi sang màu áp chót.
- Không ép màu theo độ sáng (ngưỡng luminance → vệt loang lổ); luôn ép theo màu gần nhất rồi median 5.
Xem texture-design §4."""
import argparse
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("dst")
ap.add_argument("--grid", default="4x4"); ap.add_argument("--frames", default="0-15")
ap.add_argument("--pal", default=""); ap.add_argument("--speck", type=int, default=220)
ap.add_argument("--max", type=int, default=256); ap.add_argument("--out", default="4x4")
ap.add_argument("--edgefade", type=float, default=0.0)  # phần cạnh khung nguồn (trên / trái / phải) mờ dần về 0: vật bay chạm mép canvas hydra bị cắt thẳng
a = ap.parse_args()
gc, gr = map(int, a.grid.split("x")); oc, orow = map(int, a.out.split("x"))
lo, hi = map(int, a.frames.split("-"))
im = Image.open(a.src).convert("RGBA")
cw, ch = im.width // gc, im.height // gr
cells = [im.crop((c * cw, r * ch, c * cw + cw, r * ch + ch)) for r in range(gr) for c in range(gc)][lo:hi + 1]
pal = np.array([[int(h[i:i + 2], 16) for i in (0, 2, 4)] for h in a.pal.split(",")], np.float32) if a.pal else None
out = []
for f in cells:
    px = np.asarray(f).astype(np.float32)
    m = px[..., 3] > 100
    if a.edgefade > 0:  # texture bị cắt ở mép canvas — lá bay chạm mép canvas hydra: mờ dần thay vì cạnh thẳng
        hh, ww = m.shape
        yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
        e = a.edgefade
        f = np.clip(yy / (e * hh), 0, 1) * np.clip(xx / (e * ww), 0, 1) * np.clip((ww - 1 - xx) / (e * ww), 0, 1)
        px[..., 3] *= f * f * (3 - 2 * f)
        m = px[..., 3] > 100
    if pal is not None:
        idx = ((px[..., None, :3] - pal[None, None]) ** 2).sum(-1).argmin(-1)
        idx = ndimage.median_filter(idx, 5)
        last = len(pal) - 1
        wl, n = ndimage.label(idx == last)
        if n and last > 0:
            sz = ndimage.sum(np.ones_like(idx), wl, range(1, n + 1))
            small = np.zeros(n + 1, bool)
            small[1:] = sz < a.speck
            idx[small[wl]] = last - 1
        rgb = pal[idx]
    else:
        rgb = px[..., :3]
    alpha = m * 255.0 if a.edgefade <= 0 else np.where(px[..., 3] > 8, px[..., 3], 0)  # có mờ mép: giữ alpha mờ dần, không cắt nhị phân
    g = Image.fromarray(np.dstack([rgb, alpha]).astype(np.uint8), "RGBA")
    g.putalpha(g.getchannel("A").filter(ImageFilter.GaussianBlur(0.8)))
    out.append(g)
box = None
for f in out:
    bb = f.getchannel("A").getbbox()
    if bb:
        box = bb if box is None else (min(box[0], bb[0]), min(box[1], bb[1]), max(box[2], bb[2]), max(box[3], bb[3]))
cx = cw // 2
half = max(cx - box[0], box[2] - cx) + 4
box = (cx - half, box[1] - 4, cx + half, min(ch, box[3] + 6))
w, h = box[2] - box[0], box[3] - box[1]
k = min(1.0, a.max / max(w, h))
fw, fh = round(w * k), round(h * k)
sheet = Image.new("RGBA", (fw * oc, fh * orow), (0, 0, 0, 0))
for i, f in enumerate(out[:oc * orow]):
    sheet.paste(f.crop(box).resize((fw, fh), Image.LANCZOS), ((i % oc) * fw, (i // oc) * fh))
sheet.save(a.dst)
print(a.dst, sheet.size, len(out), "khung", (fw, fh))
