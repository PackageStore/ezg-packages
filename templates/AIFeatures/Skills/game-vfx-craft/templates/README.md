# Mẫu — đọc để lấy ý + số, chép phần cần, đổi lớp nối theo project

Code mẫu là file thật đã chạy trong một game thật, để đuôi `.txt` cho khỏi bị Unity / IDE biên dịch. Chúng phụ thuộc kiểu của dự án gốc
(`FxHost` partial, `UlFx`, `Art`, `FxDepth`, pool `RentSr / ReturnSr`) — khi chép: giữ toán học / số / thứ tự lớp, thay pool, sorting, hệ toạ
độ sân, cách lấy sprite theo project mới. Không chép comment có tên nhân vật của dự án gốc sang game khác.

## shaders/ (Built-in RP, target 3.0, premultiplied `Blend One OneMinusSrcAlpha`, `_Additive` 0 alpha / 1 cộng, global `_FxCaptureTime`)
| File | Dùng cho |
|---|---|
| `FX_SH_CelParticle.shader` | cel 4 tông, viền sticker, cắt cứng, dissolve có mép, SCROLL, DISTORT, REVEAL, WATER — ParticleSystem (stream) + SpriteRenderer (MPB) |
| `FX_SH_Shape.shader` | làm sống hình vẽ đúng tính chất: RAMP, FLOW, DISTORT, APPEAR / TAIL, STREAK, ERODE (sợi xé / vết cắn tròn), DISSOLVE |
| `FX_SH_Ring.shader` | vòng toả HEAL / WATER / SHOCK / SPIRAL, đế không đen |
| `FX_SH_Water.shader` | khối nước chạy: caustic tế bào, viền fresnel, đáy đậm, bọt mép |
| `FX_SH_Proc.shader` | thủ tục RING / SWIRL / FLOW / BEAM / BLOB / FIRE (bù chỗ texture không ra; BLOB / BEAM / FIRE trơn chỉ dùng ngắn đời) |

## code/
| File | Nội dung |
|---|---|
| `FkRun.example.cs.txt` + `FxKit2.example.cs.txt` | runner bước lớp + kit chung: bảng 4 tông `FkPal`, vòng `FkRing*` 6 kiểu, `FkWaterBurst` (nước nổ vẽ code đã chốt), `FkSparkle` / `FkSparkleRise` (lấp lánh tự nhiên), mask vẽ code |
| `BasicHitStar.example.cs.txt` | cú trúng đòn thường đã chốt (sao màu thân, đế 2 lớp + cộng + lõi, quầng, vòng, ✦, bóng đất khi bay) |
| `UlFx.example.cs.txt` | runner + hàm dựng lớp cho đại chiêu (SpriteRenderer pool, shader Shape / Proc, prewarm) |
| `UltChargeMuzzle.example.cs.txt` | tụ cầu xoáy 2 lớp, hút vật liệu, muzzle quạt lửa một khối, luồng phun một khối, lửa đáy tròn erosion lên, lửa đất châm theo mũi luồng |
| `UltSuckTrails.example.cs.txt` | trail hút mềm xoắn ốc (`StTrailSp`, `StSuckTrails`), sóng nước nằm sân |
| `capture_preview_scene*.example.cs.txt` | thân `unity_execute_code` quay preview scene (2.5D cute / phòng top-down) |
| `FxScenes.BeforeAfter.cs.txt`, `FxScenes.LabUlt.cs.txt` | cảnh quay Trước | Sau / Lab đại chiêu cho runner kiểu FxRec |
