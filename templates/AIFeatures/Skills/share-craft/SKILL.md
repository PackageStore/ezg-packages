---
name: share-craft
description: >-
  Submit reusable 3D, FigCraft UI, VFX, or Director lessons learned during real game production to
  EZG's shared Hive Mind knowledge base via ezg MCP (`craft_propose`), with automatic game/secret
  redaction and Discord Art review notification. Use when an artist says `/share-craft`,
  "đẩy bài học lên hive mind", "chia sẻ kinh nghiệm 3D / FigCraft / VFX", or after catching a repeated
  AI mistake, tool trap, or verified budget.
---

# Share Craft — đóng góp tri thức lên Hive Mind (3D / FigCraft UI / VFX / Director)

Biến bài học thực chiến trong dự án game thành quy tắc dùng chung cho toàn team mà **không cần GitHub account hay git push** (chỉ cần đã đăng nhập MCP `ezg` bằng tài khoản `@easygoing.vn`).

## Khi nào nên đóng góp (và khi nào KHÔNG)

| Đưa lên Hive Mind | Giữ lại trong project game (KHÔNG đưa lên) |
| --- | --- |
| Lỗi AI lặp lại và cách sửa dứt điểm (`trap`) | Màu sắc, palette, gu riêng của một game (`ArtStyle.md`) |
| Quy trình / mẹo dựng mesh, rig, anim, FigCraft, import Unity hiệu quả (`rule`, `method`) | Tên nhân vật, màn hình, danh sách unit riêng của game |
| Sự thật theo phiên bản tool (`tool-fact`: Blender 5.2, FigCraft 0.18.x, Tripo...) | Đường dẫn máy cá nhân (`/Users/...`, `C:\Users\...`) |
| Trần ngân sách đã đo thực tế (`budget`: tris, draw calls, texture, LOD) | Secret, API key, token, thông tin nội bộ dự án |

## Quy trình 5 bước

1. **Rút trích bài học** từ cuộc hội thoại hiện tại, file brief/ledger của repo (`.claude/directors.mjs`, brief của `three-d-artist` / `animator` / `ui-artist` / `ui-director` / `vfx-director`), hoặc mô tả trực tiếp của artist:
   - `domain`: `3d` | `figcraft` | `vfx` | `director`
   - `key`: định danh ngắn dạng `kebab-case` cố định (vd `glb-export-axis`, `figcraft-variant-holes`, `vfx-capture-time-freeze`)
   - `kind`: `rule` | `method` | `tool-fact` | `trap` | `budget`
   - `lens`: tên lens tương ứng trong `game-mesh-craft`, `game-animation-craft`, `game-ui-craft`, `game-ui-art-craft`, hoặc `game-vfx-craft` (nếu có)
   - `lesson`: **1 câu mệnh lệnh hành động rõ ràng**, kèm số đo cụ thể nếu có (10–1000 ký tự)
   - `why`: tác động lên người chơi hoặc chi phí kỹ thuật (1 vế)
   - `tags`: tag `game-profile` nếu chỉ đúng với một số dòng game (bỏ trống nếu đúng cho mọi game)
   - `tool_info`: tên tool + version + ngày kiểm chứng (vd `Blender 5.2 (2026-12)`, `FigCraft 0.18.1 (2026-12)`)
   - `evidence`: bằng chứng đã ẩn tên game (vd `2 repos, 3 sessions; artist sửa 2 lần`)
   - `strength`: `strong` (≥ 2 game hoặc sửa lặp ≥ 2 lần) | `seen` (1 game đã kiểm chứng) | `weak` (mới thấy 1 lần)
   - `target_file`: gợi ý file đích trong `templates/AIFeatures/Skills/...` (nếu biết)
   - `conflict_note`: ghi rõ nếu mâu thuẫn với một rule/house rule hiện có

2. **Ẩn danh & quét rò rỉ (BẮT BUỘC):**
   - Thay mọi tên game/client bằng `P1`, `P2`…
   - Xóa tuyệt đối `/Users/...`, `C:\Users\...`, token (`glpat-`, `ghp_`, `sk-`, `AKIA`, `Bearer`), email/URL nội bộ. (`craft_propose` trên server cũng tự chặn nếu sót.)

3. **Kiểm tra trùng lặp trên Hive Mind:**
   - Gọi MCP `ezg` → `craft_inbox` (`domain`, `q` hoặc `key`, `status: "all"`).
   - Nếu đã có đề xuất cùng ý nghĩa, **dùng lại đúng `key` đó** để server tăng điểm xác nhận (`corroborations`) cho curator dễ chốt lên `strong`.

4. **Xác nhận nhanh với artist:**
   - In bảng ngắn gọn các bài học sắp gửi (`domain`, `key`, `kind`, `strength`, `lesson`, `conflict_note`) để artist gật đầu (hoặc chỉnh 1 câu nếu cần).

5. **Gửi lên Hive Mind:**
   - Gọi MCP `ezg` → `craft_propose` cho từng bài học đã duyệt.
   - Báo lại mã `#id`, số lượt xác nhận (`corroborations`), và xác nhận đã bắn thông báo lên kênh Discord Art review để curator chạy `/merge-craft`.
