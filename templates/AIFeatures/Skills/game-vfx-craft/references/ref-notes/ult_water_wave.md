# Ref sóng nước khối → shader `VfxCore/FX/Water`

Mục tiêu: sóng nước chạy như ref, đổi theo màu của game. Đã xem đủ mọi frame + tờ breakdown của tác giả.

## Đọc được gì
- **Thân sóng = một khối vòm trượt trên sân** (không phải nhiều hạt): mép trên bo cong, đáy chạm đất, trượt từ nguồn tới đích, nhấp nhô
  lên xuống nhẹ trong lúc trượt.
- **Vân caustic dạng lưới tế bào** (voronoi F2−F1) sáng trắng, **chạy ngược hướng sóng** liên tục → thấy được dòng chảy dù khối đứng
  hình; vân có quầng mềm (phát sáng, không như vết nứt kính), đứt quãng, ô nhỏ (ô to = trông như kính vỡ — đã bị chê nội bộ).
- Thân hơi trong (đục ~0,8), **viền sáng ở mép trên** (fresnel giả theo độ mềm alpha), **đáy đậm dần** về xanh sâu.
- **Bọt / toé trắng ở mũi sóng** và ở chỗ sóng chạm vật; khi qua mỗi mục tiêu có toé vương miện + giọt.
- **Vệt nước để lại phía sau** sóng đi qua: nằm sân, sẫm dần rồi tan noise.
- Cuối đời: khối **sẫm lại rồi tan bằng noise** có mép sáng, không mờ đều.

## Dev sửa thêm khi áp vào game
- Mép tiếp đất bị cắt thẳng → **dải bọt trắng chạy dọc chân sóng** (mép trên lổm nhổm, tròn trịa, chạy theo hướng sóng) che vết cắt.
- Nhấp nhô **mạnh hơn** (biên độ ~0,11, tần số ~9).
- Thêm phương án **nước nằm sân theo phối cảnh** (tấm nước trượt sát mặt sân, mép trước dày bo cong + bọt) — vẽ dưới quân.
- Nước nằm sân / vũng luôn **dưới** nhân vật + quái.
- Màu theo game (xanh nước + nhấn chanh / cherry cho soda), không lấy màu của ref.

## Đã làm
`Assets/_Game/Shaders/FX_SH_Water.shader` (`_Cell` cỡ · chạy/s · méo · dày vân, `_Flow` hướng sóng, `_Body` đục thân / viền / rộng viền / đậm đáy,
`_Foam` bọt mép trước + cao dải bọt chân, `_DisFrom` bắt đầu tan) + `UlFx.WaterWave / WaterSheet / Puddle` (`UlFx.Kit3.cs`), mask vòm vẽ bằng code.
3 làn × đoàn 3 sóng trượt xuyên cụm, mỗi quái sóng qua (đợi mũi sóng tới) có gai trắng · toé vương miện · tia bọt · vòng · giọt.
