---
description: Full-screen uncropped UI proof standard, 1080x2400 mobile dev resolution, Device Simulator safe-area captures, and 1:1 visual blockouts.
---

# UI proof captures & mobile resolution standard

Applies to every UI mockup, capture, verification, and review (alongside `rules/discord-and-images.md` and `rules/ui-safe-area.md`).

- **Full-screen uncropped proof is mandatory:** capture the complete screen the user actually sees — never crop away the screen context to show only a small widget corner. When close inspection helps, place aligned 2× zoom strips **below** the full-screen frames, never instead of them.
- **Dev resolution (`1080 × 2400`):** prioritize **`1080 × 2400`** during normal mobile UI development (do not prioritize outdated `1080 × 1920`).
- **Device Simulator for safe area:** every safe-area capture MUST come from **Unity Device Simulator** (showing the device frame/cutout), never plain Editor Game View.
- **Multi-screen on request only:** do not run foldable multi-screen sweeps (e.g. Z Fold2 Phone `960 × 2658` + Tablet `1768 × 2208`) during normal dev; run them only when the owner asks `"check multi-screen"` (or equivalent).
- **No UI choice in text alone:** whenever asking the owner to pick among UI approaches, attach a labelled 1:1 full-screen visual blockout (`TODAY` + Option A/B/C + 2× zoom strips).

Owner words (2026-12-11, 2026-12-14 & 2026-12-20): "always use 1080x2400 for development. ... Do not priority development on 1080x1920" / "tất cả các màn test safe area bắt buộc phải chụp từ simulator của unity, không được phép chụp như màn editor" / "Cái tao cần là chụp đúng những cái gì mà user nhìn thấy, chứ không phải là bị cắt gọn đi như thế này." / "Đừng chỉ cho tao mỗi chữ, đưa phương án hình ảnh block out đi."
