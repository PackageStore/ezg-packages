# Vào một project — trước FX đầu tiên

## 1. Tìm thứ đã có (thứ tự ưu tiên khi mâu thuẫn: lời dev → style pack / ArtStyle của project → skill này)
- Style pack của game trong `styles/README.md`. Có thì nạp skill đó.
- Trong repo: `CLAUDE.md` / `CLAUDE_PROJECT.md` (quy ước, nhánh, không tên game khác), `.claude/docs/ArtStyle.md` (§6b VFX, §7 motion),
  `.claude/docs/PolishRules.md` §4, brief VFX (`GameVFXProject.md` hoặc chỗ project đã chọn), skill `game-vfx` của project.
- Code FX đang có: grep `ParticleSystem`, `Fx.Play`, pool, thư mục `VFX/`, shader `*.shader` có chữ FX / Vfx — tìm **đường spawn có sẵn** để
  nối vào, không viết đường thứ hai. Runner quay (Editor) có chưa.
- Memory của user cho project này (feedback cũ: map được quay, không commit cảnh quay…).

## 2. Đo
- Art nhân vật + vật cầm / món: màu thân, bụng, má, viền (PIL); cỡ thân trên màn (px) — cú trúng đòn thường phải to cỡ thân mục tiêu.
- Màu quái (tránh lấy làm thân FX phe mình), màu cảnh báo của địch.
- Map / nền: sáng nhất + đậm nhất (FX phải đọc được trên cả hai); màu bóng chân (cho bóng đất của vật bay).
- Camera: trực giao / phối cảnh, góc sân (2.5D → độ dẹt elip của lớp nằm sân), độ phân giải thiết kế.
- Nhịp gameplay: thời gian bay đạn, lúc trúng, bật lùi, hit-stop / rung (luật owner), thời lượng vùng.
- Render pipeline (Built-in / URP) — shader mẫu ở `templates/shaders/` là Built-in; URP phải chuyển.

## 3. Style pack cho game mới (khi chưa có)
Hỏi dev hướng VFX (cute / mực / realistic…, có viền không, glow mạnh hay nhẹ, có mặt cute không), rồi tạo **skill riêng** của game ở
`~/.claude/skills/gamevfx-<mã game>/` theo khung:
```
SKILL.md                 — tên game, repo, nhánh VFX, cổng Unity, đọc thứ tự, luật cứng riêng (tóm)
rules/style-rules.md     — luật riêng game (chỉ phần KHÁC hoặc CỤ THỂ HOÁ game-vfx-craft: bảng màu, glow / viền đã chốt, map quay…)
references/environment.md— game trông thế nào, đường phát FX, sorting, shader có sẵn, runner quay, owner đã nói gì
references/workflow.md   — đường dẫn Lab / builder / catalog / artifact cụ thể (khung chung ở game-vfx-craft workflow)
references/fx-log.md     — sổ chốt: mỗi FX bản nào, ngày, câu chốt nguyên văn, bị bác gì
```
Không chép lại luật chung của `game-vfx-craft` vào skill riêng — chỉ ghi phần khác + lý do, kèm dòng "nạp game-vfx-craft trước".

## 4. Chuẩn bị máy
- Python: `numpy pillow scipy` (+ `opencv-python` cho `fire_flow.py`); ffmpeg; Node 18+ (quét VFX của game-vfx).
- Unity MCP: `unity_list_instances`; nhiều Editor → hỏi dev chọn, luôn truyền `port`.
- img-gen / hydra / VFX Library: `whoami` + `list_capabilities` trước khi dùng; hỏi dev theo luật dùng nguồn ngoài.
