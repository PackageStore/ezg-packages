"""Sheet VFX Library (dev đã duyệt id) → sheet tô 3 màu phẳng của nhân vật / chiêu (đậm · thân · trắng) theo độ sáng kênh min
(phân vị trong mặt nạ), làm mượt trước khi phân tông, median gộp mảng, xoá mảng tông vụn, alpha cắt cứng + khử răng cưa, khung vuông
căn giữa, cạnh khung px. Chỉ ghi id thư viện (không tên file / nguồn).
python -I lib_flat.py <png nguồn> <cột> <hàng> <số khung dùng> <ra.png> <cột ra> <hàng ra> <px> [lo hi] [--pal 478FE0,80C0F0,F0FAFF]
Kênh min (không phải max): kênh max bão hoà ở màu xanh nên không phân tông được."""
import sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

pal = "478FE0,80C0F0,F0FAFF"
if "--pal" in sys.argv:
    i = sys.argv.index("--pal"); pal = sys.argv[i + 1]; del sys.argv[i:i + 2]
src, c, r, n, dst, oc, orow, px = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5], int(sys.argv[6]), int(sys.argv[7]), int(sys.argv[8])
lo, hi = (float(sys.argv[9]), float(sys.argv[10])) if len(sys.argv) > 10 else (0.35, 0.85)
PAL = np.array([[int(h[k:k + 2], 16) for k in (0, 2, 4)] for h in pal.split(",")], np.float32)
im = Image.open(src).convert("RGBA")
fw, fh = im.width // c, im.height // r
frames = [im.crop((i % c * fw, i // c * fh, (i % c + 1) * fw, (i // c + 1) * fh)) for i in range(c * r)][:n]
allv = np.concatenate([np.asarray(f)[..., :3].min(-1)[np.asarray(f)[..., 3] > 90] for f in frames if (np.asarray(f)[..., 3] > 90).any()])
t1, t2 = np.quantile(allv, lo), np.quantile(allv, hi)
s = max(fw, fh)
out = Image.new("RGBA", (px * oc, px * orow), (0, 0, 0, 0))
for i, f in enumerate(frames):
    a = np.asarray(f).astype(np.float32)
    m = a[..., 3] > 90
    m = ndimage.binary_opening(m, iterations=1)
    v = ndimage.gaussian_filter(a[..., :3].min(-1), 3.0)   # làm mượt mạnh trước khi phân tông → mảng to, không loang lổ
    idx = np.where(v < t1, 0, np.where(v > t2, 2, 1))
    idx = ndimage.median_filter(idx, 7)
    for tone in (0, 2):                                      # mảng tông nhỏ (vụn) → về thân
        lab, k = ndimage.label(idx == tone)
        if k:
            sz = ndimage.sum(np.ones_like(idx), lab, range(1, k + 1))
            small = np.zeros(k + 1, bool)
            small[1:] = sz < 260
            idx[small[lab]] = 1
    g = Image.fromarray(np.dstack([PAL[idx], m * 255.0]).astype(np.uint8), "RGBA")
    g.putalpha(g.getchannel("A").filter(ImageFilter.GaussianBlur(0.8)))
    sq = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    sq.paste(g, ((s - fw) // 2, (s - fh) // 2))
    out.paste(sq.resize((px, px), Image.LANCZOS), (i % oc * px, i // oc * px))
out.save(dst)
print(dst, out.size, round(float(t1)), round(float(t2)))
