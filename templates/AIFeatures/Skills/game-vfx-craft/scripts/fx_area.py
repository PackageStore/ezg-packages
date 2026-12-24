"""Đo vùng FX: python -I area.py <rec_dir> <id1> [id2 ...]  → bề ngang / cao lớn nhất (px, phần màn đổi so với khung 1) + diện tích đổi lớn nhất (%).
Khung 1 = trước khi tung chiêu. Ngưỡng đổi 40/255 (bỏ rung nhẹ). Số sát thương cũng bị tính — so tương đối giữa các bản cùng cảnh."""
import sys, os
import numpy as np
from PIL import Image
R = sys.argv[1]
for k in sys.argv[2:]:
    d = os.path.join(R, k)
    fs = sorted(f for f in os.listdir(d) if f.endswith('.jpg'))
    b = np.asarray(Image.open(os.path.join(d, fs[0])).convert('L').resize((540, 400))).astype(int)
    mw = mh = 0; ma = 0.0
    for f in fs[1:]:
        a = np.asarray(Image.open(os.path.join(d, f)).convert('L').resize((540, 400))).astype(int)
        m = np.abs(a - b) > 40
        ma = max(ma, m.mean() * 100)
        ys, xs = np.where(m)
        if len(xs) > 200:
            x0, x1 = np.percentile(xs, [2, 98]); y0, y1 = np.percentile(ys, [2, 98])
            mw = max(mw, x1 - x0); mh = max(mh, y1 - y0)
    print(f"{k}: W {mw/540*100:.0f}% H {mh/400*100:.0f}% area {ma:.1f}%")
