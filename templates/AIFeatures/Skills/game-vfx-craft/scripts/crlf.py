"""Chuyển file sang CRLF (khi repo giữ CRLF cho .cs / .shader / .cginc). Write tool ghi LF → chạy sau khi tạo file mới.

python crlf.py <file> [<file> ...]
Sửa có kiểm trong python: đọc newline='' → .replace('\r\n','\n') → sửa → ghi newline='\r\n' (đừng dùng sed -i: Git Bash bỏ CR).
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows cp1252 không in được tiếng Việt
except Exception:
    pass

for p in sys.argv[1:]:
    s = open(p, encoding='utf-8', newline='').read().replace('\r\n', '\n')
    open(p, 'w', encoding='utf-8', newline='\r\n').write(s)
    print('CRLF', p)
