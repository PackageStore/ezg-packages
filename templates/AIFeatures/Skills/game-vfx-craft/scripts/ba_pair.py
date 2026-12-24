"""Ghép clip Trước | Sau (2 ô cạnh nhau: trái Trước · phải Sau) từ 2 thư mục khung — dùng cho mọi dự án.

python -X utf8 -I ba_pair.py --before <dir khung trước> --after <dir khung sau> --out <file.mp4>
    [--fps 60] [--pattern f%04d.jpg] [--label "map sáng"] [--crop x,y,w,h] [--width 700] [--start 1]
python -X utf8 -I ba_pair.py --root <ba_root> --out-dir <dir> --suffix _thu [--label "map sáng"] id1 id2 ...
    → tìm <ba_root>/before|after/fx_<id>_<kind><suffix>/ cho mọi kind, ghi <out-dir>/ba_<id>_<kind>.mp4

- fps: lấy từ meta.json ("fps" hoặc "step": 1 = 60 fps, 2 = 30 fps) nếu có, không thì --fps. Clip phải đúng TỐC ĐỘ THẬT.
- Số khung = ít hơn trong 2 ô. Cần ffmpeg; drawtext luôn truyền fontfile tường minh (để ffmpeg tự dò font thì fontconfig hay crash trên Windows).
"""
import argparse, json, os, re, subprocess, sys

FONTS = ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
         "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
BAR = 28


def font():
    for f in FONTS:
        if os.path.exists(f):
            return f.replace(":", "\\:") if os.name == "nt" else f
    return None


def meta_fps(d, default):
    try:
        m = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
        if "fps" in m:
            return int(m["fps"])
        return 60 // max(1, int(m.get("step", 1)))
    except Exception:
        return default


def count(d, pattern):
    ext = os.path.splitext(pattern)[1]
    return len([f for f in os.listdir(d) if f.endswith(ext)])


def pair(before, after, out, a):
    fps = meta_fps(after, a.fps)
    n = min(count(before, a.pattern), count(after, a.pattern))
    if n == 0:
        print("không có khung:", before, after)
        return False
    ff = font()
    args = ["ffmpeg", "-loglevel", "error", "-y"]
    flt = []
    for i, (side, d) in enumerate((("before", before), ("after", after))):
        args += ["-framerate", str(fps), "-start_number", str(a.start), "-i", os.path.join(d, a.pattern)]
        crop = f"crop={a.crop.replace(',', ':')}," if a.crop else ""
        label = ("TRƯỚC" if side == "before" else "SAU") + (f" · {a.label}" if a.label else "")
        col = "0xF2A0A0" if side == "before" else "0x7FE0A0"
        txt = f",drawtext=fontfile='{ff}':text='{label}':x=8:y=5:fontsize=17:fontcolor={col}" if ff else ""
        flt.append(f"[{i}:v]trim=end_frame={n},{crop}scale={a.width}:-2,pad=iw:ih+{BAR}:0:{BAR}:0x16151C{txt}[c{i}]")
    flt.append("[c0][c1]xstack=inputs=2:layout=0_0|w0+4_0:fill=0x16151C[v]")
    args += ["-filter_complex", ";".join(flt), "-map", "[v]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24",
             "-preset", "medium", "-movflags", "+faststart", out]
    r = subprocess.run(args, capture_output=True, text=True)
    print(os.path.basename(out), n, "khung", fps, "fps", "ok" if r.returncode == 0 else r.stderr[-400:])
    return r.returncode == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before"); ap.add_argument("--after"); ap.add_argument("--out")
    ap.add_argument("--root"); ap.add_argument("--out-dir"); ap.add_argument("--suffix", default="")
    ap.add_argument("--fps", type=int, default=60); ap.add_argument("--pattern", default="f%04d.jpg")
    ap.add_argument("--label", default=""); ap.add_argument("--crop", default="")
    ap.add_argument("--width", type=int, default=700); ap.add_argument("--start", type=int, default=1)
    ap.add_argument("ids", nargs="*")
    a = ap.parse_args()
    if a.before and a.after and a.out:
        sys.exit(0 if pair(a.before, a.after, a.out, a) else 1)
    if not (a.root and a.out_dir and a.ids):
        ap.error("cần --before/--after/--out hoặc --root/--out-dir + id")
    os.makedirs(a.out_dir, exist_ok=True)
    for hid in a.ids:
        kinds = sorted({m.group(1) for side in ("before", "after") if os.path.isdir(os.path.join(a.root, side))
                        for f in os.listdir(os.path.join(a.root, side))
                        for m in [re.match(rf"fx_{re.escape(hid)}_(\w+?){re.escape(a.suffix)}$", f)] if m})
        for kind in kinds:
            b, af = (os.path.join(a.root, s, f"fx_{hid}_{kind}{a.suffix}") for s in ("before", "after"))
            if os.path.isdir(b) and os.path.isdir(af):
                pair(b, af, os.path.join(a.out_dir, f"ba_{hid}_{kind}.mp4"), a)
            else:
                print("thiếu", hid, kind)


if __name__ == "__main__":
    main()
