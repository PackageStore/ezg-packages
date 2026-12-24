# Quy chuẩn VFX EZG (game-vfx) — tóm + cách dùng bản chép

`vendor/game-vfx/` là bản chép skill `game-vfx` của base EZG (kèm bản vá builder: layer `duration` one-shot + `rise`).
Project EZG nào cũng có skill này ở `.claude/skills/game-vfx` — **có bản trong project thì dùng bản đó** (đúng phiên bản module của project);
project ngoài EZG / chưa có thì dùng bản chép: đọc `vendor/game-vfx/GUIDE.md` (= SKILL.md gốc, `<skill>` trong đó = `vendor/game-vfx`).

## Tài liệu
| File | Nội dung |
|---|---|
| `vendor/game-vfx/docs/GameVFX_QuyChuan.md` | Quy chuẩn: cấp, timing, texture, màu, ngân sách mobile, prefab, tên, checklist duyệt, gate |
| `vendor/game-vfx/docs/GameVFX_NguyenLy.md` | Lý do của từng luật |
| `vendor/game-vfx/docs/GameVFX_ThuVien.md` + `Previews~/` | Thư viện hiệu ứng module (FXEffect, pool, UIParticle) + ảnh xem trước |
| `vendor/game-vfx/reference/` | Bộ tạo flipbook vẽ code: style-guide, recipes (19 recipe × 9 nguyên tố), painter-api, unity-integration |
| `vendor/game-vfx/scripts/` | `make_vfx.py` (vẽ + QA + spec), `vfx_new.mjs` (khung prefab), `vfx_scan.mjs` + `report.cjs` + `tex_report.cjs` (quét nợ VFX) |
| `vendor/game-vfx/unity/` | `GameVfxPrefabBuilder.cs` (dựng prefab từ spec, render khung), `GameVfxShowcaseLoop.cs` |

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
