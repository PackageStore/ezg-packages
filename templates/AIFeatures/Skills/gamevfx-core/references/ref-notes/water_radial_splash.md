# Ref: nước nổ toả ra trên sân (ref tham khảo, đoạn cuối một clip sóng nước) — xem đủ mọi khung 304–357 @30 fps

Nhịp (≈ 1,8 s tổng):
1. **Gom (0,07 s)**: nước dồn về tâm, vài tia nhỏ — báo trước.
2. **Loé gai (5 khung ≈ 0,17 s)**: chùm GAI nhọn cộng sáng trắng toả theo MẶT SÂN (dài ngang, dẹt theo phối cảnh), lõi cháy trắng, viền
   tán sắc mỏng. Gai không đều: dài ngắn lệch, vài gai rất dài.
3. **Vương miện nước (≈ 0,27 s)**: gai đổi thành nước thật — nhiều LƯỠI / tấm nước mảnh vọt lên-ra, dài ngắn khác nhau, mép có highlight
   trắng, thân xanh lơ trong; giọt / cục nước rời bay theo đường cong rơi; mảnh vụn. Đồng thời dưới chân hình thành **vành nước dày** nằm sân.
4. **Vành loang (≈ 0,3 s)**: vương miện sụp, vành nước tiếp tục nở chậm dần (out-cubic). Vành KHÔNG phải nét đều: dày mỏng lổm nhổm như sợi
   thừng nước, mép ngoài gợn, có 2–3 gợn đồng tâm phía trong chạy chậm hơn; lòng vành là vũng nước trong (đậm dần về tâm).
   Màu ngả từ trắng-lơ sáng sang xanh mòng két đậm hơn theo thời gian.
5. **Tan (≈ 0,5 s)**: vành mảnh dần và **đứt thành cung** (ăn mòn dọc vành), trong suốt dần; vòng bong bóng nhỏ nổ lách tách trên sân; giọt cuối rơi.
6. **Dư âm (≈ 0,4 s)**: vết ướt mờ nằm sân tan hết.

Luật rút ra cho game cel cute nền sáng: nước toả = **lớp shader liên tục** (mask vành nằm sân + noise lổm nhổm + erosion đứt cung, out-cubic,
nhiều gợn khác tốc) + vương miện lưỡi nước lệch dài (shader Shape / Water, mọc từ đáy, tan noise) + gai cộng sáng 2–5 khung đầu (dẹt theo sân)
+ giọt có quỹ đạo rơi. Không dùng flipbook nước chiếu một lần đều đều; không một nét vòng đều cứng.
