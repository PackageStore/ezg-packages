"""Đo chuyển động giữa các khung — chạy TRƯỚC khi gửi bản có hình theo thời gian (xoáy, nước chảy, hạt bay).

python motion_check.py <dirKhung> [--box x0,y0,x1,y1] [--frames 24,30,36,42] [--step 2] [--ref <dirKhácĐểSo>]
  In trung bình |khung f − khung f+step| (thang 0–255) trong vùng box. ≈ 0 ở giữa đời = hình đứng yên (lỗi _Time đóng băng, hạt khựng).
  Mốc cuối đời gần 0 thì phải là lúc đã tan hết, không phải hình còn đứng.
python motion_check.py <dirA> --ref <dirB>      # so cùng khung hai bản (bản chính thức vs Lab): trung bình + max chênh lệch

Xoay (xoáy, đĩa): đổi ảnh sang toạ độ cực quanh tâm rồi tương quan theo trục góc giữa 2 khung → góc quay / khung (0 = không quay).
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows cp1252 không in được tiếng Việt
except Exception:
    pass

from PIL import Image, ImageChops, ImageStat


def arg(name, default=None):
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    return default


def frame(d, f):
    return os.path.join(d, 'f%04d.png' % f)


def main():
    d = sys.argv[1]
    box = arg('--box')
    box = tuple(int(x) for x in box.split(',')) if box else None
    ref = arg('--ref')
    if ref:
        n = len([x for x in os.listdir(d) if x.endswith('.png')])
        vals = []
        for f in range(0, n, 3):
            if not os.path.exists(frame(ref, f)):
                break
            a = Image.open(frame(d, f)).convert('RGB')
            b = Image.open(frame(ref, f)).convert('RGB')
            if box:
                a, b = a.crop(box), b.crop(box)
            vals.append(sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3)
        print('so khung: avg %.2f  max %.2f  (seed ngẫu nhiên khác nhau vẫn cho vài đơn vị — nhìn ảnh cạnh nhau để chốt)' % (sum(vals) / len(vals), max(vals)))
        return
    frames = [int(x) for x in arg('--frames', '24,30,36,42').split(',')]
    step = int(arg('--step', '2'))
    out = []
    for f in frames:
        a = Image.open(frame(d, f)).convert('L')
        b = Image.open(frame(d, f + step)).convert('L')
        if box:
            a, b = a.crop(box), b.crop(box)
        out.append(round(ImageStat.Stat(ImageChops.difference(a, b)).mean[0], 2))
    print('chuyển động', dict(zip(frames, out)))


if __name__ == '__main__':
    main()
