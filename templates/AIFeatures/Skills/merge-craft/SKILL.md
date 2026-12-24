---
name: merge-craft
description: >-
  Curator workflow to review pending Hive Mind craft proposals from ezg MCP (`craft_inbox`),
  merge approved 3D / FigCraft UI / VFX / Director lessons in-place into `PackageStore/ezg-packages`,
  publish to EZG Feature Hub via git push `main`, and broadcast the upgrade changelog to Discord
  via `craft_decide`. Use when owner or curator says `/merge-craft`, "duyệt hive mind", or
  "merge craft".
---

# Merge Craft — duyệt & gộp tri thức Hive Mind vào EZG Feature Hub

Dành cho **Owner / Admin / Curator** (được cấu hình trong `craft_config`). Biến các đề xuất từ `craft_propose` thành bản nâng cấp chính thức của các bộ skill `3D Director`, `FigCraft UI`, `VFX Director`, và `Director Core` trên Feature Hub.

## Quy trình 6 bước

1. **Kéo hàng đợi Hive Mind:**
   - Gọi MCP `ezg` → `craft_inbox` (`status: "pending"`, có thể lọc `domain: "3d" | "figcraft" | "vfx" | "director"`).
   - Gom nhóm theo `(domain, key)`, ưu tiên các mục có `corroborations >= 2` hoặc `strength == "strong"`.

2. **Chuẩn bị nguồn sự thật (`PackageStore/ezg-packages`):**
   - Tìm clone local (`~/Projects/ezg-packages` hoặc `~/ezg-packages`, chưa có thì clone `git@github.com:PackageStore/ezg-packages.git`).
   - Chạy `git checkout main && git pull --rebase` để đồng bộ `index.json` do CI tạo.
   - Đọc các file đích liên quan trong `templates/AIFeatures/Skills/` (`game-mesh-craft`, `game-animation-craft`, `game-ui-craft`, `game-ui-art-craft`, `game-vfx-craft`, `ezg-figcraft-bridge`, `figcraft-*`, `director-review`, `game-profile`).

3. **Phân loại & lập bản nháp gộp (CHƯA ghi file vội):**
   - **Đã có trong craft:** chỉ cập nhật số liệu xác nhận (`· N repos`) hoặc mở rộng `when`/tag khi bằng chứng mới bao phủ thêm game; không hạ thấp count.
   - **Mới và `strong` (hoặc ≥ 2 đề xuất khớp nhau):** soạn 1 dòng gọn gàng viết thẳng vào đúng lens / file reference (rewrite in-place, không nối thêm câu đính chính cạnh chữ cũ; giữ `SKILL.md` ≤ 25 KB, chi tiết đưa sang `references/`).
   - **Chỉ `seen` hoặc `weak`:** đưa vào danh sách hỏi curator (giữ `pending`, gắn `maybe`, hoặc `rejected` nếu là gu riêng 1 game).
   - **Có `conflict_note` hoặc đụng house rule:** liệt kê đủ 2 phía kèm bằng chứng — **không tự ý quyết thay curator**.
   - **Kiểm tra sạch:** không có tên game, client, tên cá nhân, path `/Users/`, secret trong mọi file thuộc `ezg-packages`.

4. **Trình curator duyệt:**
   - Báo ngắn gọn bằng tiếng Việt: bảng các `#id` đề xuất gộp, bản diff dự kiến theo từng file, danh sách mục yếu / xung đột / đề xuất từ chối.
   - Chờ curator xác nhận.

5. **Áp dụng, kiểm thử & publish Feature Hub:**
   - Ghi các thay đổi đã duyệt vào `templates/AIFeatures/...`.
   - Chạy kiểm thử:
     - `node --test` trên thư mục test của skill bị sửa (vd `Skills/director-review/scripts/lessons.test.mjs`, `Skills/figcraft-hygiene/tests/*.test.mjs`, `Skills/figcraft-to-unity/tests/*.test.mjs`).
     - `cd scripts && node upload-unity-template-ai.mjs --dry-run` (hoặc `--local-out /tmp/ezg-ai-check`) để kiểm chứng pack/catalog sạch lỗi.
   - Commit & push lên `main` (`feat(ai): merge hive mind craft updates (#...)`) → GitHub Actions `publish-ai.yml` tự động đẩy lên R2 cho Feature Hub.

6. **Chốt trạng thái & phát thông báo lên Discord Art:**
   - Gọi MCP `ezg` → `craft_decide`:
     - Với các mục đã gộp: `ids: [...]`, `status: "merged"`, `merged_commit: "<sha>"`, `changelog: "<tóm tắt 1–3 dòng những gì vừa nâng cấp>"`.
     - Với các mục bị từ chối: `ids: [...]`, `status: "rejected"`, `review_note: "<lý do rõ ràng để artist hiểu>"`.
   - Server tự gửi embed thông báo bản mới lên kênh Discord Art kèm nhắc cả team bấm **↻** trong Feature Hub hoặc chạy `/update-ai`.
