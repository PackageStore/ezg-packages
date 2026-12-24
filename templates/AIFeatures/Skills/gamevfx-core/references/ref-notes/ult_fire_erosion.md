# Ref lửa tan → lửa đáy tròn + erosion cuộn lên

Kỹ thuật lửa tan lấy theo ref này. Đã xem đủ mọi frame (tờ zoom 16 khung), GIF loop + ảnh material của tác giả.

## Đọc được gì
- **Đáy lửa là khối tròn sáng**: lõi kem gần trắng, đáy BO TRÒN — lửa mọc từ một quả cầu sáng, không có cạnh cắt thẳng; ngọn nhọn cam ở trên.
- **Màu chuyển mềm**: kem / trắng ấm ở đáy-giữa → vàng → cam → cam đỏ ở mép / ngọn; lõi sáng chiếm nhiều diện tích nửa dưới.
  Phẳng, không bóng men / highlight trắng như kẹo.
- **Tan = vết cắn tròn** (ô voronoi tròn) ăn vào hình từ mép, **cuộn LÊN** theo thời gian, ăn mạnh ở ngọn → ngọn tách thành cục rời;
  chấm tròn tách khỏi ngọn bay lên rồi tắt.
- **Quầng glow cộng sáng nhẹ, to, mềm** bao quanh cả ngọn (vòng đồng tâm mờ) — chính lớp này làm lửa hoà vào nền.

## Dev sửa thêm khi áp vào game
- Erosion lửa **phải đi lên** (shader mặc định cuộn về đuôi = đi xuống với lửa → `_Erode.z` âm + `_Streak.z` âm + `E.flow = UlFx.FlameRise`).
  Kiểm bằng `scripts/fire_flow.py` (tỉ lệ pixel đi lên ≥ 0,6), không đoán trên ảnh tĩnh.
- Chỉ một lớp erosion chạy lên — bỏ lớp sọc noise chạy chồng thêm.
- Gốc lửa phải hoà vào đất: **quầng ấm nằm sân** dưới chân, rộng hơn gốc; không dùng lớp xám / đen (trông như vết bẩn).
- Nhiều lưỡi chồng nhau phải hoà thành khối: một quầng chung, lưỡi to giữa + nhỏ 2 bên, không viền tối riêng từng lưỡi.
- Không lấy bản cộng chép hình làm glow — dùng quầng tròn mềm to.
- Luồng phun / muzzle: **một khối liền chạy shader** (mask vẽ code + noise + vết cắn cuộn về mũi + ramp) — chồng nhiều tấm trông "như ảnh đè".
- Khối tụ năng lượng là **cầu tròn xoáy**, không dùng hình ngọn lửa đứng.

## Đã làm
Một đại chiêu lửa: hình lửa đáy tròn vẽ bằng code (quả cầu sáng ở đáy + 3 lưỡi nhọn) chạy `VfxCore/FX/Shape`, ramp kem →
cam đỏ, vết cắn cuộn lên, quầng thuôn dọc + quầng ấm nằm sân. Đại chiêu phun lửa (`UltCast.FireBurst.cs`, `GBFire`): cùng kiểu lửa cho lửa đất,
luồng phun + muzzle quạt nón mỗi thứ một khối liền, tụ cầu lửa tròn 2 lớp xoáy ngược chiều, lửa đất châm theo mũi luồng.
