"""Ghép nhiều thư mục khung PNG (f0000.png …) thành khung cạnh nhau có nhãn — đầu vào cho ffmpeg.

python compose.py "dirA,dirB,dirC" "Nhãn A|Nhãn B|Nhãn C" outDir [--cell 270x600] [--crop x0,y0,x1,y1]
- Thư mục ngắn hơn giữ khung cuối. Mặc định cell = 720x1600 (2 cột) hoặc ×0,62 khi > 2 cột.
- Sau đó:
  realtime GIF : ffmpeg -y -framerate 60 -i out/f%04d.png -vf "fps=30,split[a][b];[a]palettegen=max_colors=160[p];[b][p]paletteuse=dither=bayer:bayer_scale=4" x.gif
  chậm ~0,3×   : ffmpeg -y -framerate 18 -i out/f%04d.png -vf "split[a][b];[a]palettegen=max_colors=160[p];[b][p]paletteuse=dither=bayer:bayer_scale=4" x_slow.gif
  mp4 artifact : ffmpeg -y -framerate 60 -i out/f%04d.png -vf "scale=1080:1194:flags=lanczos,format=yuv420p" -c:v libx264 -crf 22 -preset slow -movflags +faststart X_cmp.mp4
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont


def font(size):
    for f in ("C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def compose(names, labels, cell, out, crop=None):
    fnt = font(max(16, cell[0] // 12))
    frames = [sorted(x for x in os.listdir(d) if x.endswith('.png')) for d in names]
    n = max(len(f) for f in frames)
    os.makedirs(out, exist_ok=True)
    w, h = cell
    for f in range(n):
        canvas = Image.new('RGB', (w * len(names) + 6 * (len(names) - 1), h), (12, 10, 16))
        for i, (d, lab) in enumerate(zip(names, labels)):
            fr = frames[i]
            im = Image.open(os.path.join(d, fr[min(f, len(fr) - 1)])).convert('RGB')
            if crop:
                im = im.crop(crop)
            im = im.resize((w, h), Image.LANCZOS)
            dr = ImageDraw.Draw(im)
            tw = dr.textlength(lab, font=fnt)
            dr.rectangle([0, 0, tw + 20, fnt.size + 16], fill=(12, 10, 16))
            dr.text((10, 6), lab, font=fnt, fill=(236, 232, 243))
            canvas.paste(im, (i * (w + 6), 0))
        canvas.save(os.path.join(out, 'f%04d.png' % f))


if __name__ == '__main__':
    a = sys.argv[1:]
    names = a[0].split(',')
    labels = a[1].split('|')
    out = a[2]
    cell = None
    crop = None
    i = 3
    while i < len(a):
        if a[i] == '--cell':
            cell = tuple(int(x) for x in a[i + 1].split('x'))
            i += 2
        elif a[i] == '--crop':
            crop = tuple(int(x) for x in a[i + 1].split(','))
            i += 2
        else:
            i += 1
    if cell is None:
        first = Image.open(os.path.join(names[0], sorted(os.listdir(names[0]))[0]))
        cw, ch = (crop[2] - crop[0], crop[3] - crop[1]) if crop else first.size
        sc = 1.0 if len(names) <= 2 else 0.62
        cell = (int(cw * sc) // 2 * 2, int(ch * sc) // 2 * 2)
    compose(names, labels, cell, out, crop)
