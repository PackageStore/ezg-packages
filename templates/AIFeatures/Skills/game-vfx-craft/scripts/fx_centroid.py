"""Vị trí FX so với bản hiện tại (bắt lỗi FX bị lệch lên trên): trọng tâm vùng pixel đổi so với khung 2.
python -I fx_centroid.py <thư mục khung bản 0> <thư mục khung bản mới> [khung đầu=20] [khung cuối=100] [bước=10]
In (khung, y, x) trọng tâm của từng bản; |Δy| giữa 2 bản lúc chiêu bung ≤ 40 px quay (SuperSize 2 ≈ 20 px màn). Lửa đứng cao tự nhiên
kéo y lên — khi đó soát GỐC lửa có ở mặt sân chỗ quái đứng không."""
import os, sys
import numpy as np
from PIL import Image


def cy(d, frames):
    base = np.asarray(Image.open(os.path.join(d, "f0002.jpg")).convert("L"), float)
    out = []
    for f in frames:
        p = os.path.join(d, f"f{f:04d}.jpg")
        if not os.path.exists(p):
            continue
        a = np.asarray(Image.open(p).convert("L"), float)
        ys, xs = np.nonzero(np.abs(a - base) > 40)
        if len(ys) > 500:
            out.append((f, int(ys.mean()), int(xs.mean())))
    return out


a, b = sys.argv[1], sys.argv[2]
f0 = int(sys.argv[3]) if len(sys.argv) > 3 else 20
f1 = int(sys.argv[4]) if len(sys.argv) > 4 else 100
st = int(sys.argv[5]) if len(sys.argv) > 5 else 10
fr = range(f0, f1, st)
ra, rb = dict((f, (y, x)) for f, y, x in cy(a, fr)), dict((f, (y, x)) for f, y, x in cy(b, fr))
for f in fr:
    if f in ra and f in rb:
        print(f"f{f}: v0 y {ra[f][0]} · mới y {rb[f][0]} · Δy {rb[f][0] - ra[f][0]:+d}")
