"""Tách MỌI frame của từng GIF -> tờ ghép (cols x rows), crop theo vùng có chuyển động, nhãn số frame + ms.
python gifsheets.py <dirGif> <outDir> [cols rows cellW]"""
import sys, os, json
from PIL import Image, ImageDraw, ImageChops, ImageFont
src, out = sys.argv[1], sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 3
rows = int(sys.argv[4]) if len(sys.argv) > 4 else 6
cw = int(sys.argv[5]) if len(sys.argv) > 5 else 372
try: fnt = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 13)
except Exception: fnt = ImageFont.load_default()
meta = {}
only = set(sys.argv[6].split(',')) if len(sys.argv) > 6 else None
for f in sorted(os.listdir(src)):
    if not f.endswith('.gif'): continue
    key = f[:-4]
    if only and key not in only: continue
    im = Image.open(os.path.join(src, f))
    frames, durs = [], []
    try:
        while True:
            frames.append(im.convert('RGB')); durs.append(im.info.get('duration', 30)); im.seek(im.tell() + 1)
    except EOFError: pass
    W, H = frames[0].size
    # vùng có chuyển động: hợp các diff giữa frame liên tiếp (lấy mẫu) + bám diff với frame đầu
    acc = Image.new('L', (W, H), 0)
    for i in range(1, len(frames)):
        d = ImageChops.difference(frames[i], frames[i-1]).convert('L').point(lambda v: 255 if v > 24 else 0)
        acc = ImageChops.lighter(acc, d)
    bb = acc.getbbox() or (0, 0, W, H)
    pad = 16
    x0, y0, x1, y1 = max(0, bb[0]-pad), max(0, bb[1]-pad), min(W, bb[2]+pad), min(H, bb[3]+pad)
    cw_, ch_ = x1 - x0, y1 - y0
    sc = min(cw / cw_, 1.6)
    tw, th = int(cw_ * sc), int(cw_ and ch_ * sc)
    # hoạt động mỗi frame (độ đổi so với frame trước, 0-255)
    act = [0.0] + [round(sum(ImageChops.difference(frames[i], frames[i-1]).crop((x0,y0,x1,y1)).convert('L').resize((64, max(1,int(64*ch_/cw_)))).getdata()) / (64*max(1,int(64*ch_/cw_))), 1) for i in range(1, len(frames))]
    od = os.path.join(out, key); os.makedirs(od, exist_ok=True)
    per = cols * rows; t = 0; times = []
    for d in durs: times.append(t); t += d
    nsheet = 0
    for s in range(0, len(frames), per):
        chunk = list(range(s, min(len(frames), s + per)))
        r = (len(chunk) + cols - 1) // cols
        sheet = Image.new('RGB', (cols * (tw + 4), r * (th + 4)), (30, 30, 30))
        for k, i in enumerate(chunk):
            fr = frames[i].crop((x0, y0, x1, y1)).resize((tw, th), Image.LANCZOS)
            dr = ImageDraw.Draw(fr); lab = '#%d %dms' % (i, times[i])
            dr.rectangle([0, 0, 92, 16], fill=(0, 0, 0)); dr.text((3, 1), lab, font=fnt, fill=(255, 255, 0))
            sheet.paste(fr, ((k % cols) * (tw + 4), (k // cols) * (th + 4)))
        sheet.save(os.path.join(od, 's%03d.png' % nsheet)); nsheet += 1
    meta[key] = dict(frames=len(frames), ms=t, fps=round(len(frames) * 1000 / max(t, 1), 1), crop=[x0, y0, x1, y1], cell=[tw, th], sheets=nsheet, activity=act)
    print(key, len(frames), 'fr ->', nsheet, 'sheets, crop', (x0, y0, x1, y1), 'cell', (tw, th), flush=True)
json.dump(meta, open(os.path.join(out, '_meta%s.json' % ('' if not only else '_' + str(abs(hash(tuple(sorted(only)))) % 9999))), 'w'))
