"""Tờ soi nhiều bản trước khi gửi video: mỗi hàng một thư mục khung (một bản), N khung cách đều, nhãn tên bản.
python -I lab_grid.py <out.png> <dir1> [<dir2> ...] [--start 10] [--step 6] [--n 6] [--w 320]
Soi bằng Read: từng ý dev đã sửa chưa, có khung đứng khựng, vệt đen, cạnh cắt, FX nhỏ hơn bản hiện tại không."""
import os, sys
from PIL import Image, ImageDraw, ImageFont


def opt(name, default):
    if name in sys.argv:
        i = sys.argv.index(name); v = sys.argv[i + 1]; del sys.argv[i:i + 2]; return int(v)
    return default


st, step, n, w = opt("--start", 10), opt("--step", 6), opt("--n", 6), opt("--w", 320)
out, dirs = sys.argv[1], sys.argv[2:]
try:
    fnt = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 18)
except Exception:
    fnt = ImageFont.load_default()
rows = []
for d in dirs:
    fs = sorted(f for f in os.listdir(d) if f.lower().endswith((".jpg", ".png")))
    rows.append((os.path.basename(d.rstrip("/\\")), [os.path.join(d, fs[i]) for i in range(st, min(len(fs), st + n * step), step)]))
W, H = Image.open(rows[0][1][0]).size
h = int(H * w / W)
sheet = Image.new("RGB", (w * n, (h + 26) * len(rows)), (22, 21, 28))
dr = ImageDraw.Draw(sheet)
for r, (name, fs) in enumerate(rows):
    y = r * (h + 26)
    dr.text((6, y + 3), name, font=fnt, fill=(255, 255, 255))
    for c, f in enumerate(fs):
        sheet.paste(Image.open(f).convert("RGB").resize((w, h)), (c * w, y + 26))
sheet.save(out)
print(out, sheet.size)
