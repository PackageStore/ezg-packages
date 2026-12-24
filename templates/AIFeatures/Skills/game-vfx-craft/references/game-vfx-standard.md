# Quy chuẩn VFX EZG (game-vfx) — tóm + đường nối

Project EZG nào cũng có sẵn skill `game-vfx` ở `.claude/skills/game-vfx/` (được ship sẵn trong `DefaultSetup` và có mặt trên Feature Hub ở mục `Skills/game-vfx`) — **luôn dùng trực tiếp bản trong project** để khớp đúng phiên bản module `GameVFX` của project đó.

## Tài liệu trong `.claude/skills/game-vfx/`
| File | Nội dung |
|---|---|
| `docs/GameVFX_QuyChuan.md` | Quy chuẩn: cấp, timing, texture, màu, ngân sách mobile, prefab, tên, checklist duyệt, gate |
| `docs/GameVFX_NguyenLy.md` | Lý do của từng luật |
| `docs/GameVFX_ThuVien.md` + `Previews~/` | Thư viện hiệu ứng module (FXEffect, pool, UIParticle) + ảnh xem trước |
| `reference/` | Bộ tạo flipbook: style-guide, recipes (19 recipe × 9 nguyên tố), painter-api, unity-integration |
| `scripts/` | `make_vfx.py` (tạo spec + QA), `vfx_new.mjs` (khung prefab), `vfx_scan.mjs` + `report.cjs` + `tex_report.cjs` (quét nợ VFX) |
| `unity/` | `GameVfxPrefabBuilder.cs` (dựng prefab từ spec, render khung), `GameVfxShowcaseLoop.cs` |

## Bảy nguyên tắc gốc (QuyChuan §0)
1. Gameplay trước, đẹp sau — VFX nói đúng: chuyện gì, ở đâu, khi nào, của ai.
2. To nhỏ theo tầm quan trọng (cấp 2.1). 3. Một tiêu điểm — một yếu tố chính, còn lại phụ.
4. Thứ bậc sáng và đậm: UI > VFX > nhân vật > môi trường; VFX không trắng tinh / đen tinh diện rộng.
5. Vào nhanh, tan gọn. 6. Đọc được trên máy thật (màn nhỏ nhất, máy yếu nhất, lúc đông nhất). 7. Ngân sách là luật.

## Trần theo cấp *(đề xuất, tier Vừa)*
| Cấp | System | Hạt đỉnh | Material | Texture số / cạnh | Phủ màn | Thời gian |
|---|---|---|---|---|---|---|
| Basic | ≤ 3 | ≤ 20 | ≤ 2 | ≤ 2 / 256 | ≤ 3 % | ≤ 0,5 s |
| Support | ≤ 4 | ≤ 30 | ≤ 2 | ≤ 3 / 512 | ≤ 10 % | vào ≤ 0,5 s |
| Damage | ≤ 5 | ≤ 60 | ≤ 3 | ≤ 4 / 512 | ≤ 20 % | ≤ 1,5 s |
| Major | ≤ 6 | ≤ 100 | ≤ 4 | ≤ 5 / 1024 | ≤ 35 % | ≤ 2 s |
| Ultimate | ≤ 8 | ≤ 150 | ≤ 5 | ≤ 6 / 1024 | ≤ 60 %, ≤ 0,5 s | ≤ 3 s |
Cả màn: ≤ 300 hạt sống tier Thấp, ≤ 600 tier Vừa / Cao. FX vẽ code bằng SpriteRenderer pool tự đặt trần tương đương (vd ≤ 180 sprite,
≤ 60 cộng, ≤ 6 material cho đại chiêu) và ghi vào style pack.

## Khi nào đi đường nào
| Việc | Đường |
|---|---|
| Prefab ParticleSystem flipbook theo khuôn EZG (impact, muzzle, explode, cast, slash, orb, aura, buff, heal, shield, meteor…) | bộ tạo `make_vfx.py` → spec → `GameVfxPrefabBuilder.Build` (GUIDE §4) |
| FX vẽ code / shader thủ tục / hydra theo style của game | skill này (recipes, shader-cookbook) — vẫn giữ luật prefab / pool / trần của quy chuẩn |
| Duyệt / tối ưu prefab có sẵn, quét nợ cả project | GUIDE §1, §5, §6 |

## Luật prefab hay quên (QuyChuan §7–§8)
- Root điều khiển → `containers` → lớp `<vai>_<ab|add>`; lớp `_ab` là nền (đọc được trên nền sáng lẫn tối), `_add` chỉ phủ thêm. Không hiệu ứng toàn add.
- Root Stop Action: `Callback` khi có `FXEffect` (pool thu khi Finished), không có thì `Disable`. Phát bằng bật object / `Play()`, không hẹn giờ tắt.
- `maxParticles` không để 1000; không prewarm / Always Simulate cho one-shot; sorting layer không để `Default`; texture override Android ≤ trần.
- Tên `fx_[<subject>_]<nhóm>_<tên>`, texture `FX_TX_<Tên>_<cột>x<hàng>`. Prefab không trong `Resources/` trừ khi game nạp thật.
- Bẫy ParticleSystem: `Frame over Time` trải 0–1 trên cả sheet (khung i của n = `(i + 0.5) / n`); `Max Particle Size` cắt cụt hạt to (giảm Start
  Size thật); `randomSeed` nằm trên `ParticleSystem`; module là struct (`var m = ps.main; m.startSize = …`).
