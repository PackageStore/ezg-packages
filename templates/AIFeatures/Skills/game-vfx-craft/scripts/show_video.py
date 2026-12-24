"""Video xem hiệu ứng CẮT ĐÚNG TÂM điểm trúng (không cắt giữa khung quay), ô to, có đoạn chạy chậm.
  seq  : từng bản một, hai map cạnh nhau (ô to nhất) — tốc độ thật x2 rồi chậm
  grid : lưới 3 x 2 một map để so các bản cùng lúc — tốc độ thật x2 rồi chậm, lần lượt từng map
python -I -X utf8 show_video.py <seq|grid> <recRoot> <fx> <out.mp4> <cx> <cy> <crop> <cell> <f0> <f1> <s0> <s1> <hold> "<nhãn0|nhãn1|…>"
        ["<thưMục:TênHiện,…>" [khungTrúng]]
Khung nguồn: <recRoot>/<fx>_<thưMục map>/<v0, v1, …>/f%04d.jpg (mỗi bản một thư mục bắt đầu bằng "v"; .png cũng nhận).
  cx cy crop : tâm + cạnh ô vuông cắt trên khung nguồn (đo hộp bao hiệu ứng trước: hiệu khung trúng − khung 0)
  cell       : cạnh ô trong video (seq 640, grid 480) · f0–f1 đoạn tốc độ thật · s0–s1 đoạn chạy chậm · hold số lần giữ mỗi khung
  map        : mặc định "forest:Rừng,volcano:Núi Lửa" (map sáng nhất + map tối nhất của game đang làm) · khungTrúng mặc định 20 """
import os, subprocess, sys, shutil
from PIL import Image, ImageDraw, ImageFont

mode, root, fx, out = sys.argv[1:5]
cx, cy, crop, cell, f0, f1, s0, s1, hold = [int(v) for v in sys.argv[5:14]]
labels = sys.argv[14].split("|")
maps = [tuple(m.split(":", 1)) for m in (sys.argv[15] if len(sys.argv) > 15 else "forest:Rừng,volcano:Núi Lửa").split(",")]
HIT = int(sys.argv[16]) if len(sys.argv) > 16 else 20
FONTS = ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
         "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
FONT = next((f for f in FONTS if os.path.exists(f)), None) or sys.exit("không tìm thấy font nào trong FONTS")
F1 = ImageFont.truetype(FONT, max(18, cell // 18))
F2 = ImageFont.truetype(FONT, max(14, cell // 26))
vers = sorted(v for v in os.listdir(os.path.join(root, fx + "_" + maps[0][0])) if v.startswith("v"))
GAP = 4
cache = {}


def cellimg(m, v, i):
    key = (m, v, i)
    if key not in cache:
        fp = os.path.join(root, fx + "_" + m, v, "f%04d.jpg" % i)
        im = Image.open(fp if os.path.exists(fp) else fp[:-3] + "png").convert("RGB")
        cache[key] = im.crop((cx - crop // 2, cy - crop // 2, cx + crop // 2, cy + crop // 2)).resize((cell, cell), Image.LANCZOS)
    return cache[key]


def tag(dr, x, y, txt, font, fill=(255, 255, 255), bg=(0, 0, 0)):
    w = dr.textlength(txt, font=font)
    dr.rectangle([x, y, x + w + 12, y + font.size + 8], fill=bg)
    dr.text((x + 6, y + 2), txt, font=font, fill=fill)


tmp = out + "_frames"
shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
k = 0


def emit(img, n=1):
    global k
    p = os.path.join(tmp, "f%05d.png" % k); img.save(p); k += 1
    for _ in range(n - 1):
        shutil.copyfile(p, os.path.join(tmp, "f%05d.png" % k)); k += 1


def plan():                      # (khung nguồn, số lần giữ, chú thích)
    seqs = []
    for _ in range(2):
        seqs += [(i, 1, "tốc độ thật") for i in range(f0, f1 + 1)]
    seqs += [(i, hold, "chậm %d lần · khung %+d" % (hold, i - HIT)) for i in range(s0, s1 + 1)]
    return seqs


if mode == "seq":
    HEAD = F1.size + 22
    W, H = len(maps) * (cell + GAP) - GAP, HEAD + cell
    for c, v in enumerate(vers):
        for i, n, note in plan():
            img = Image.new("RGB", (W, H), (22, 22, 26)); dr = ImageDraw.Draw(img)
            dr.text((10, 8), labels[c], font=F1, fill=(255, 230, 120) if c else (210, 210, 210))
            w = dr.textlength(note, font=F2); dr.text((W - w - 10, 12), note, font=F2, fill=(200, 200, 200))
            for r, (m, mname) in enumerate(maps):
                img.paste(cellimg(m, v, i), (r * (cell + GAP), HEAD))
                tag(dr, r * (cell + GAP), HEAD, mname, F2)
            emit(img, n)
        cache.clear()
else:
    HEAD = F1.size + 22
    cols = 3; rows = (len(vers) + cols - 1) // cols
    W, H = cols * (cell + GAP) - GAP, HEAD + rows * (cell + GAP) - GAP
    for m, mname in maps:
        for i, n, note in plan():
            img = Image.new("RGB", (W, H), (22, 22, 26)); dr = ImageDraw.Draw(img)
            dr.text((10, 8), "Map " + mname, font=F1, fill=(255, 255, 255))
            w = dr.textlength(note, font=F2); dr.text((W - w - 10, 12), note, font=F2, fill=(200, 200, 200))
            for c, v in enumerate(vers):
                x, y = (c % cols) * (cell + GAP), HEAD + (c // cols) * (cell + GAP)
                img.paste(cellimg(m, v, i), (x, y))
                tag(dr, x, y, labels[c], F2, fill=(255, 230, 120) if c else (210, 210, 210))
            emit(img, n)
        cache.clear()

subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", os.path.join(tmp, "f%05d.png"),
                "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", out], check=True)
shutil.rmtree(tmp, ignore_errors=True)
print(out, k, "khung", "%.1f s" % (k / 30), (W, H))
