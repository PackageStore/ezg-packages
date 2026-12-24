"""Lửa / khói có bốc LÊN không (đo, không đoán bằng ảnh tĩnh): optical flow vùng FX giữa các khung liên tiếp.
python -I fire_flow.py <thư mục khung> <khung đầu> <khung cuối> [x0 y0 x1 y1 theo tỉ lệ 0–1, mặc định 0.45 0.05 1 0.6]
In tỉ lệ pixel chuyển động đi lên (vy < 0). Lửa đạt khi ≥ 0,6 (erosion lửa phải đi lên).
Cần opencv-python. Chuyển động của cả thân lửa (vel) cũng được tính — so tương đối giữa 2 bản cùng cảnh."""
import os, sys
import cv2
import numpy as np

d, f0, f1 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
box = [float(v) for v in sys.argv[4:8]] if len(sys.argv) >= 8 else [0.45, 0.05, 1.0, 0.6]
ups = downs = 0
for f in range(f0, f1):
    a = cv2.imread(os.path.join(d, f"f{f:04d}.jpg"))
    b = cv2.imread(os.path.join(d, f"f{f + 1:04d}.jpg"))
    if a is None or b is None:
        continue
    h, w = a.shape[:2]
    y0, y1, x0, x1 = int(h * box[1]), int(h * box[3]), int(w * box[0]), int(w * box[2])
    ga = cv2.cvtColor(a[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    gb = cv2.cvtColor(b[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    fl = cv2.calcOpticalFlowFarneback(ga, gb, None, 0.5, 3, 9, 3, 5, 1.1, 0)
    vy = fl[..., 1][np.hypot(fl[..., 0], fl[..., 1]) > 1.0]
    ups += int((vy < -0.7).sum())
    downs += int((vy > 0.7).sum())
print(f"ratio_up {ups / max(1, ups + downs):.2f}  (up {ups} · down {downs})")
