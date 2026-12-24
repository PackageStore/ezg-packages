# Quay, soát, ghép, đo — dùng cho mọi dự án Unity

Mọi lệnh Unity MCP truyền `port` khi có nhiều Editor. Ảnh / video quay để scratchpad, không vào repo.

## A. Quay preview scene (Lab, chưa nối vào game; không Play, không đụng scene đang mở)
- Mẫu: `templates/code/capture_preview_scene.example.cs.txt` (2.5D cute, sân + nhân vật + quái + nhịp trúng / bật lùi) và
  `capture_preview_scene_ink.example.cs.txt` (phòng top-down, đẩy quái). Dán thân vào `unity_execute_code`, sửa chỗ ★: thư mục ra, nền (map sáng
  nhất + đậm nhất), sprite nhân vật / quái, danh sách bản, nhịp (`T0`, lúc trúng, bật lùi), màu tô.
- Cách làm: scene preview riêng (additive / `EditorSceneManager.NewPreviewScene`), camera ortho, sprite thật, mỗi khung
  `ParticleSystem.Simulate(dt, true, false, false)` cho mọi FX đang sống → Render → PNG.
- **Bắt buộc** `Shader.SetGlobalFloat("_FxCaptureTime", t)` mỗi khung + trả 0 trong `finally`.
- Khung chuẩn: `rt` cả cụm (GIF realtime) · `ch` cận 1 mục tiêu · `cu` cận lúc tung. Đỉnh sóng chạy nhanh — cận cảnh phải đặt đúng chỗ / khung.
- Ảnh tĩnh nhanh: `Simulate(age, true, true, false)` nhảy thẳng tới tuổi, vài mốc × vài bản → `.claude/scripts/vfx-stills-sheet.py` (xuất `.webp`) → Read.

## B. Quay trong Play (đúng game: camera phối cảnh, bóng, tô màu, nhịp thật)
- Nếu project có runner quay (vd FxRec — `Time.captureFramerate = 60`, kịch bản `IEnumerator` gắn attribute, `Run(dir, "id1,id2" |
  "group:x")`, khung `.jpg` + `meta.json` ghi sau cùng) thì dùng; chưa có thì dựng một runner tương tự trong thư mục Editor (đề xuất với dev).
- **Runner phải**: bước giờ game đều 1/60 s mỗi khung; tuỳ chọn chụp mỗi N khung (Step 2 = 30 fps, nhanh ~2×, ghép 30 fps vẫn tốc độ thật);
  mã hoá JPG trên luồng nền; `meta.json` ghi cuối = clip đủ khung (chờ bằng vòng `until [ -f <dir>/<id>/meta.json ]`); không ghi save thật;
  seed cố định mỗi cảnh; crop vùng px + render ×2.
- Đòn thường: crop sát cụm nhân vật + quái, bỏ phần bàn / UI. Đại chiêu: zoom xa đủ cả sân.
- Runner chỉ chạy khi đang Play — vào Play trước. Quay xong trả timeScale / thoát Play.
- Cảnh quay mới tạo (Lab, Trước | Sau) **không commit** — để untracked hoặc xoá.

## C. Ghép video
- **Hiệu ứng lệch tâm khung quay / cần soi dáng / hiệu ứng ngắn**: `scripts/show_video.py <seq|grid> <recRoot> <fx> out.mp4 <cx> <cy> <crop> <cell>
  <f0> <f1> <s0> <s1> <hold> "<nhãn|…>" ["<thưMục:Tên,…>" [khungTrúng]]` — cắt quanh tâm hiệu ứng, `seq` từng bản (các map cạnh nhau, ô 640) / `grid`
  lưới ≤ 3 cột (ô 480), tốc độ thật 2 lần rồi chạy chậm. Luật khung hình: working-rules §A.3. `compose.py` cắt giữa khung — chỉ dùng khi hiệu ứng
  nằm giữa khung quay và ≤ 3 cột.
- Lưới nhiều bản có nhãn: `scripts/compose.py "dirA,dirB,dirC" "Nhãn A|Nhãn B|Nhãn C" <out> --cell 270x300` → ffmpeg.
- Trước | Sau: `scripts/ba_pair.py --before <dir> --after <dir> --out x.mp4 --label "<map>"` (hoặc `--root … --suffix _<map> id…`); fps theo `meta.json`.
- mp4: `ffmpeg -framerate 60 -i f%04d.png -c:v libx264 -crf 20 -pix_fmt yuv420p -movflags +faststart x.mp4`. GIF realtime:
  `-framerate 60 … -vf "fps=30,split[a][b];[a]palettegen=max_colors=160[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"`; chậm ~0,3× `-framerate 18`.
- `drawtext` luôn truyền `fontfile` tường minh (`C\\:/Windows/Fonts/segoeuib.ttf`) — để ffmpeg tự dò font thì fontconfig crash. Python tiếng
  Việt chạy `-X utf8`. Font Arial không có ★ — viết "sao".
- Gửi `SendUserFile(display: "render")`, caption nêu thứ tự cột; bản hiện tại cột đầu.

## D. Đo (trước khi gửi)
| Đo | Lệnh | Ngưỡng |
|---|---|---|
| Chuyển động / đứng khựng | `.claude/scripts/vfx-motion-check.py <dir_or_webp> --frames 16,20,26,34,50 --step 2 [--box …] [--polar …]` | giữa đời ≈ 0 = đứng khựng / `_Time` đóng băng |
| Bản chính thức vs Lab | `.claude/scripts/vfx-motion-check.py <chính thức> --ref <Lab>` | khác chỉ do seed (≈ < 1 / 255 mỗi khung) |
| Độ phủ màn | `fx_area.py <rec> <id_hiện tại> <id_mới>` | đại chiêu ≥ 1,2× bản hiện tại (đo theo xám: lửa vàng trên nền be bị đếm thiếu) |
| Trọng tâm dọc | `fx_centroid.py <dir_hiện tại> <dir_mới>` | lệch ≤ ~20 px màn |
| Lửa / khói đi lên | `fire_flow.py <dir> <f0> <f1> [box]` (opencv) | tỉ lệ pixel đi lên ≥ 0,6 |
| Tờ soi nhiều bản | `lab_grid.py out.png <dir1> <dir2> … --start 10 --step 6` | soi bằng mắt từng ý dev |
| Mất đột ngột | đếm điểm viền tối mỗi khung, tìm bước tụt lớn nhất | tụt lớn giữa đời = cả nhóm vật bị xoá cùng lúc |
| Màu | PIL `getpixel` ở 2–3 khung mạnh nhất | so bảng màu + tương phản với nền |
| Xoay | tương quan ảnh toạ độ cực giữa 2 khung | góc / khung ≠ 0 |

## E. Tách lớp tìm thủ phạm
Instantiate prefab, `foreach (var r in GetComponentsInChildren<Renderer>(true)) r.enabled = r.name == only;` render từng lớp (nền xám 0,2 dễ thấy
lớp mờ), kèm FX khác cùng lúc vì lỗi có thể chỉ hiện khi chồng. Cùng lệnh in `shaderKeywords`, `maxParticles`, `maxParticleSize`, sorting, stream.
Prefab người khác sửa tay: in **mọi** module đang bật của từng system (hoặc so YAML), không in theo danh sách tự chọn.

## F. Soi ref (dev gửi video / GIF / link)
- Xem **đủ mọi frame**, không lấy mẫu, không cắt bớt.
- GIF: `scripts/ref_sheets.py <thưMụcGif> <out> 3 6 372` — mọi frame thành tờ 3 × 6 có nhãn `#frame ms`, crop vùng chuyển động, `_meta*.json`.
- Video: `ffmpeg -i ref.mp4 -vf "mpdecimate,setpts=N/FRAME_RATE/TB" f%04d.png` giữ mọi khung có thay đổi; hoặc đoạn ngắn
  `-vf "fps=<fps gốc>,scale=300:-1,tile=6x7"`. Dài thì chia nhiều agent, mỗi agent đọc hết tờ phần mình.
- Trang chặn tải (403): mở trong browser pane, lấy JSON / URL media bằng JS rồi `curl`.
- Ghi `ref-notes/<chủ đề>.md`: nhịp ms từng pha, lớp, màu hex, motion, luật rút ra cho game. Không tên game / studio / nhân vật; ảnh ref để scratchpad.
