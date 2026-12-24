"""Ghép tờ soát: mỗi hàng một bản, mỗi cột một mốc khung — nhìn nhanh trước khi quay / trước khi gửi.

python stills_sheet.py <outPng> <cellW>x<cellH> <khung,khung,...> <dir1> [<dir2> ...]
  vd: python stills_sheet.py sheet.png 180x240 14,20,26,32,38,44 cu/v9 cu/z11
Đọc ảnh bằng Read tool sau khi ghép.
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows cp1252 không in được tiếng Việt
except Exception:
    pass

from PIL import Image

out = sys.argv[1]
cw, ch = (int(x) for x in sys.argv[2].split('x'))
idx = [int(x) for x in sys.argv[3].split(',')]
dirs = sys.argv[4:]
sheet = Image.new('RGB', (cw * len(idx), ch * len(dirs)))
for r, d in enumerate(dirs):
    for c, f in enumerate(idx):
        sheet.paste(Image.open('%s/f%04d.png' % (d, f)).convert('RGB').resize((cw, ch)), (c * cw, r * ch))
sheet.save(out)
print(out)
