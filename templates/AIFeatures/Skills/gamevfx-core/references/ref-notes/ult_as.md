# Ref đại chiêu cartoon top-down (2 bộ tham khảo)

Mã file A../B.. là mã nội bộ (không ghi tên). Bộ B dưới, bộ A thêm sau.

Nguồn: 10 GIF chiêu cuối B01u–B10u (mỗi frame 30 ms, khung 1117x482, nửa trái = skin xanh, nửa phải = skin hồng cùng FX khác màu). Đã xem toàn bộ tờ ghép, phóng to frame then chốt (thư mục zoomB/), đo bằng Pillow (đếm px FX, bbox, hex lượng tử 16 mức). Số đo FX tính theo px trên nửa trái 558x482, thân nhân vật ≈ 40–55 px. Số "ước" ghi rõ là ước. Camera có chỗ trôi nên chỉ đo trên cảnh tĩnh (B02, B06, B07).

Mã: B01u dậm-nhảy xuống · B02u quả cầu mực vùng đất · B03u nhát chém bay (mũi tên) · B04u khiên tinh thể · B05u cầu gai lăn · B06u vòng xoáy vàng quanh người · B07u lao rồi dậm nứt đất · B08u mũi tên bắn rồi nổ nước · B09u xoáy cánh + 2 xoáy sàn · B10u đạn gai bắn ra.

---
## 1. Nhịp từng pha (mỗi frame 30 ms)

| Mã | Tổng | Tụ / cast | Impact | Dư âm | Tan | Loé trắng? | Hold |
|---|---|---|---|---|---|---|---|
| B01u | 2730 | 0–90 ms bóng bụi vàng nhỏ dưới chân; bay 120–1020 (900 ms) kèm vệt lấp lánh + bokeh tím | 1080–1110: 1 frame đốm đen trên địch (hit-spot) rồi 1110–1170 bóng vàng + 6 tia | 1230–1650: mây xanh-lục phồng (3 frame 1230→1290), xoáy trắng ở đỉnh 1350–1740, nứt đất tím 1200–2200 | 1650–2300 (~650 ms) mờ dần, hạt trôi lên | Có (1080–1110, 2 frame) | Nứt đất nằm ~1000 ms (mờ dần) |
| B02u | 5850 | 0–120 cầu sao xanh nhỏ; bay 120–1080 (960 ms), vệt mực mọc dần theo đường bay | 1080–1110 tròn trắng ~150 px (2 frame), 1110 thêm 4 gai trắng, 1140 sao 4 cánh cyan, 1200 ngọn lửa/xoáy aqua | Vũng mực nở 1080→2100, giữ 2100→4200 (~2 s), 3840–4290 dải ruy-băng xanh quét về tâm | 4500→5280 co 56.8k→2k px trong ~780 ms, còn khói xám + chấm | Có, 60 ms trắng thuần | Hold ~2.1 s (vũng ~61k px ổn định nhưng lỗ bọt đen nhấp nháy) |
| B03u | 1170 | 0–150 đứng; 180 loé sao trắng + cung xanh | 570–600 trúng: tim/sao đỏ hồng trên địch + 2 vệt vàng bên người ném | — | Đuôi tan 600–1000 | Có nhẹ (180 ms) | Không hold |
| B04u | 1800 | Khiên đã bật sẵn (hold) | Mỗi cú trúng: ✦ + loé + 3 tia vàng ở mép khiên, 3–4 frame | — | — | Có nhỏ ở điểm trúng | Hold suốt, mặt tinh thể có spark chạy |
| B05u | 2430 | 150–180 bong bóng cầu gai bật ra | 780–900 trúng + số; 1020–1080 đốm đen + nổ cam trên địch | 1080–1500 vầng xanh-ngọc bám địch | 1500→1650 tan nhanh | Đốm đen = khung nhấn 1–2 frame | Cầu lăn ~600 ms rồi hết |
| B06u | 2250 | 390: đĩa trắng-vàng dưới chân + vòng trắng (1 frame, báo trước) | 420: vòng elip khổng lồ bật 1 frame (px FX 29k→147k) | 420–1620 xoáy lưỡi liềm quay + ✦ + lá | 1620–1740 (4 frame, ~120 ms) mờ vòng | Không trắng, nhưng pop 1 frame | Hold ~1.2 s, luôn quay |
| B07u | 2760 | 330–1320 (~1 s) lao: năng lượng tím dưới chân + giọt tối rơi | 1320 đĩa trắng 1 frame; 1350 đĩa to xanh nhạt + sao; 1380–1410 vòng sóng + 8 tia | 1440–1800 nứt đất lưới + cục đá tối + quầng tím | 1800–2100 tan (px FX 111k→51k) | Có: 1320 trắng, 1350 gần trắng | Nứt giữ ~700 ms |
| B08u | 5310 | 180–1140 mũi tên bắn đi (~960 ms) vệt ✦ vàng | 1170–1200 mây nổ vàng 2 frame + lõi trắng nhọn | 1230 đổi xanh-lục, 1260 xanh dương (cel nước); 1320–1740 mũ ma xanh bay | 1500–1740 | Có 1170 | Pha sau (2200+ ms) là vùng + cube nhặt, ngoài phạm vi |
| B09u | 3630 | 30–120 xoáy cung elip quay quanh người | 360–720 hai đĩa xoáy sàn bật ra | 720→3300 đĩa quay chậm | cuối ~3300+ | Không | Hold ~2.5–2.7 s, xoáy quay liên tục |
| B10u | 1860 | 120 loé trắng-cyan ở nòng + giọt nước | 180 cú toé nón gai cyan; 270 cầu gai bay | 360–1000 cầu gai xanh + đuôi, 840 mảnh cyan | 1000→1320 mờ co | Có 120 | Không |

Nhận xét chung: loé trắng/impact frame luôn 1–2 frame (30–60 ms), bật mạnh rồi đổi hình ngay. Pha dư âm mới là chỗ dài, nhưng KHÔNG đứng: luôn có thứ quay/trôi/co.

---
## 2. Chuyển động (chỗ FX của tôi hay bị chê)

- **Xuất hiện không ease dần, bật 1 frame ở gần cỡ đầy**: vòng elip B06u đi từ 29k px lên 147k px trong 1 frame (30 ms), cỡ ~9 lần thân người; vòng sóng B07u 52k→88k→102k→107k→111k px qua 4 frame (ease-out: +68%, +16%, +5%, +4%). Đỉnh gần như đạt sau 90–120 ms, 80% cỡ ở frame đầu.
- **Overshoot** (ước): mây B01u 0→~120% rồi lắng ~100% trong 3–4 frame; sao nhọn trắng ở lõi B08u bung rồi co trong 2 frame. Không có "scale ra rồi đứng": sau đỉnh luôn có quay, trôi lên, co hoặc đổi màu.
- **Sau đỉnh làm gì**:
  - B01u: mây phồng trôi lên (~nửa thân trong 300 ms) + xoáy trắng ở đỉnh quay; 8–10 cánh bầu dục xanh-lục bắn toả quanh chân rồi rơi/co (nhỏ dần, không mờ).
  - B06u: 2 lưỡi liềm vàng quay quanh tâm ~1 vòng/1.1 s (~330°/s), đuôi cyan; ✦ nhấp nháy, lá vàng bay quỹ đạo; vòng ngoài giữ nguyên nhưng mặt trong luôn chuyển động.
  - B07u: tia xoè 8 hướng + cục đá tối bay lên rồi rơi; nứt lưới nằm yên nhưng quầng tím đập (pulse) và mờ dần.
  - B02u: vũng mực nở ease-out (18.5k→33.7k px trong 120 ms, →49k trong 360 ms, →55k trong 600 ms, →61k ở ~1 s); bọt/lỗ đen sinh rồi tắt, mép lổm nhổm.
  - B09u: xoáy sàn xoay đều, mép vàng đứng nhưng bên trong xoay, nên không bệt.
- **Tan**: không thấy fade alpha thuần. Các kiểu gặp:
  1. Co mép + ăn mòn (B02u 56.8k→43k→13.6k→2k px trong 780 ms, co tăng tốc: 4500→4800 mất 25%, 4800→5040 mất 68%) rồi để lại khói xám đen + chấm.
  2. Mảnh nhỏ rơi + nhỏ dần (cánh, giọt nước, đá): co về 0 chứ không mờ.
  3. Vòng lớn đã hold thì mờ trong 4 frame (~120 ms) (B06u).
  4. Đổi màu nhanh rồi mờ (B08u: vàng→lục→xanh trong 90 ms).
- **Hạt bắn ra** (đọc từ B01u/B07u/B08u, ước): tốc đầu rất nhanh (nửa quãng đường trong 2–4 frame đầu), hãm mạnh sau ~150 ms; trọng lực nhẹ với mảnh nặng (đá, cánh), quỹ đạo cong; mảnh nhỏ xoay; cỡ giảm 100%→0% theo đời; không hạt nào đứng yên quá 2–3 frame mà không co/xoay.
- **Vòng sóng**: nở nhanh rồi chậm (B07u), dày mỏng dần, rìa trong tan trước rìa ngoài; tia xoè đi cùng vòng chứ không thay vòng.

---
## 3. Màu + vật liệu

**Cấu trúc lớp (đỉnh)**: (a) đế tối bão hoà alpha-blend; (b) thân màu chủ đạo cel có tông; (c) lớp cộng sáng ở lõi + glow ngoài rìa; (d) lõi trắng nóng; (e) hạt nhỏ ✦ và giọt.
- Đế tối lệch hue so với màu chủ đạo (không chỉ đậm hơn): B02u vũng mực chàm #382888 (xanh tím) dưới lõi aqua; lõi mực quanh sao #26215E, quầng viền tím #322980. Aqua sáng ở lõi, đế chàm ở ngoài.
- B07u: ánh tím #B878F8 / #A868D8 trên nền nứt #986888 (hồng xám = màu sàn); cục đá gần chàm đen.
- B06u: vòng ngoài tím-xanh #807FE7 viền cyan sáng, mặt trong gradient vàng cam #FDB955 → #FEE36B ở tâm, lưỡi liềm có rìa cyan nhạt #BBF6CF (rìa đổi hue, tạo ánh).
- B08u nổ: lõi #FEFEFC, viền vàng #F8F868 / #F8D838; đổi sang xanh lục nhạt #C8E8A8 / #B8F8B8, rồi nước #2898F8 (thân), #38B8F8 (sáng), #1898F8 (đế).
- B01u: mây vàng #F8F888 → xanh-lục phấn #C8E898; vàng kem #F8E898 / #F8D878 phía trên; xoáy trắng ở đỉnh.
- B05u: bóng ngọc #58F8B8 / #68F8C8, đế lục #28A828, viền xanh #2898D8.
- B09u: xoáy teal #288878 / #287868, sáng #58C8A8, viền vàng ornament.
- B10u: gai xanh #0848A8 (đế) → #2888F8 → #3878F8, lõi cyan.
- Glow mềm ngoài rìa: CÓ, rộng ≈ 15–30% bán kính vật (B01u quầng cam-hồng quanh xoáy trắng, B07u quầng tím quanh nứt, B06u quầng tím trong vòng). Là lớp cộng, không viền.
- Gradient: bên trong một mảng thường 2–3 tông cel có ranh rõ (B08u nước 3 tông; B01u mây 2–3 tông), KHÔNG gradient mượt; nhưng quầng ngoài là gradient mềm. Tức: thân cel + glow mềm.
- **Chất liệu**: nước (B08u, B10u): mảng bầu dục/giọt nhiều thuỳ + lưỡi liềm sáng (highlight) + chấm nước tách rời; B10u toé nón gai + giọt li ti. Mực/vũng (B02u): mép lổm nhổm, bọt/lỗ đen nhấp nháy, noise ăn mòn khi co. Khói/mây (B01u): 3–4 thuỳ tròn chồng + bong bóng sáng. Năng lượng: sao 4 cánh + vệt cung. Nứt đất: lưới đường mảnh tối + quầng tím (B01u, B07u).
- **Nước "ra nước" (B08u f42–50)**: (1) 3–4 khối to lệch tâm, mỗi khối là cụm 2–3 thuỳ tròn; (2) 3 tông xanh phẳng + 1 lưỡi liềm sáng làm highlight; (3) cùng lúc 6–8 giọt tách rời rơi xuống rồi co; (4) đuôi chảy dạng móc/lưỡi liềm; (5) màu xuất hiện qua dải đổi vàng→lục→xanh trong 90 ms, nên "nước" hiện ra từ cú nổ chứ không bật từ trống.

---
## 4. Tụ chiêu (charge/cast)

Mỗi chiêu tụ khác nhau nhờ **hình đặc trưng của vật tụ** và **trục lao**:
- B01u: bóng bụi vàng nở ở chân, bay vòng cung + vệt lấp lánh + bokeh tím; dậm có tia + đốm đen.
- B02u/B08u/B03u: ném/bắn, tụ rất ngắn (≤150 ms) nhưng vật bay có đuôi dài 700–960 ms (vệt mực mọc, vệt ✦, đuôi chữ rune).
- B06u: tụ chỉ 1 frame (đĩa + vòng trắng) rồi nổ; cảm giác "nín" nhờ 330 ms đứng yên trước đó.
- B07u: tụ dài ~1 s lao đi, tím + giọt tối rơi dọc đường; trước impact 1 frame trắng.
- B05u: nở bong bóng cầu gai quanh người (gai tam giác), lăn.
- B09u: xoáy cung elip quanh người (xoay tại chỗ).
- B10u: loé nòng + toé giọt, rồi cầu gai quay thật.
Không chiêu nào "hút hạt vào" dài; tụ = một hình tín hiệu ngắn rồi hành động.

---
## 5. Impact trên kẻ địch
- Khung nhấn: đốm đen tròn 1–2 frame (B01u 1080 ms, B05u 1080 ms) + chớp trắng thân địch 1–3 frame.
- Số sát thương to bật ngay, cỡ ~ nửa thân.
- Sao nổ/tia: 3–6 tia vàng mảnh dài ~1–1.5 thân, bắn xuyên điểm trúng (B01u, B05u, B03u).
- Mảnh/giọt bám thân (B08u mũ ma bay 400 ms, B05u vầng bám 400 ms).
- Cỡ so với thân: FX trúng ~1.5–3x thân (B01u mây ~2.3x chiều cao thân; B07u đĩa+vòng ≥ 6x thân; B08u nước ~2.5x).
- Nhịp: loé 30–60 ms, khối chính 90–150 ms, dư 300–700 ms.

---
## 6. Shape language
- Sao 4 cánh nhọn (✦) ở mọi chiêu: lõi impact, chấm nhỏ trang trí.
- Vòng elip dẹt (khớp góc nhìn trên xuống) + vòng đôi (B06u, B07u).
- Liềm/lưỡi liềm quay (B06u, B09u), cung chém đuôi nhọn (B03u).
- Mây thuỳ tròn (B01u), giọt nhiều thuỳ (B08u), nón gai cyan (B10u), gai tam giác quanh quả cầu (B05u, B10u).
- Mảnh răng cưa / lưới nứt (B07u, B01u).
- Theo chủ đề: nước = thuỳ + giọt + lưỡi liềm; mực = vũng lổm nhổm + bọt; tinh thể = mặt cắt phẳng + sáng chạy; gió/cánh = lưỡi liềm quay + lá.

---
## 7. Mật độ / số lớp / vùng sàn
- Khung đỉnh: 5–8 lớp đồng thời (đế alpha, thân cel, cộng sáng, lõi trắng, 1–2 vòng, hạt, tia, nứt/ground, glow ngoài).
- Số hạt ở đỉnh (ước): 8–14 mảnh lớn (cánh/giọt/đá) + 10–20 chấm sáng + 6–10 tia.
- Cỡ vùng FX / thân: 2–3x (nổ trúng), 6–9x (vòng B06u, ~470 px bề ngang vs thân ~50), vũng B02u ~5–6x thân (61k px).
- Vùng sàn không thành mảng bệt nhờ: (a) hai tầng, đế tối alpha + lõi sáng nhỏ chuyển động bên trong (lõi aqua B02u, lỗ bọt nhấp nháy); (b) mép lổm nhổm sống + noise ăn mòn; (c) xoáy quay (B06u, B09u); (d) nứt + quầng đập (B07u); (e) luôn có ✦/lá/hạt bay trên mặt.

---
## 8. 15 luật làm được

1. **Pop 1 frame ở ≥80% cỡ đỉnh, rồi ease-out ~+16% / +5% / +4% trong 3 frame (90 ms).** Không nở tuyến tính; vòng sóng đạt đỉnh ở 90–120 ms. Sửa lỗi "scale ra rồi đứng".
2. **Không vật nào đứng yên.** Mọi lớp ở pha dư âm phải có ít nhất một chuyển động: xoay (~330°/s cho lưỡi liềm), trôi lên, co, hoặc đập (pulse). Không chuyển động thì tan ngay.
3. **Impact frame**: 30–60 ms trắng thuần (hoặc đốm đen 1–2 frame ở địch), rồi đổi hình luôn (tròn trắng → sao 4 cánh → khối màu). Không giữ trắng quá 2 frame.
4. **Hạt bắn**: tốc đầu ≈ 2x tốc trung bình, hãm còn ≈10% sau ~150 ms, đồng thời co về 0; mảnh nặng (đá/cánh) có trọng lực nhẹ + xoay; không hạt nào sống mà không co.
5. **Tan = co + ăn mòn, không fade alpha thuần.** Đường co tăng tốc (vũng B02u mất 25% rồi 68% mỗi 240 ms). Vòng lớn đã hold thì mờ nhanh trong ~120 ms (4 frame).
6. **Màu 4 lớp**: đế tối lệch hue sang tím/chàm (vd #382888 dưới aqua), thân cel 2–3 tông, cộng sáng + quầng ngoài 15–30% bán kính, lõi trắng. Rìa trong của mảng đổi hue nhẹ (cyan nhạt trên vàng).
7. **Nước = nhiều thuỳ + 3 tông xanh phẳng (#1898F8 / #2898F8 / #38B8F8) + lưỡi liềm sáng + 6–8 giọt tách rời rơi rồi co + đuôi móc.** Cho nó "ra nước" bằng cách hiện từ cú nổ (đổi màu vàng→lục→xanh trong 90 ms), không bật từ trống. Hình khối đổi mỗi 2–3 frame, không flipbook đều nhịp cứng.
8. **Vùng sàn 2 tầng**: đế mực alpha + lõi sáng nhỏ chuyển động; mép lổm nhổm có noise ăn mòn; bọt/lỗ tối nhấp nháy; hold ≤ 2 s rồi co theo luật 5.
9. **Tụ riêng từng nhân vật bằng hình tín hiệu ngắn (≤150 ms) + vật bay có đuôi dài 700–960 ms** (vệt mực mọc / vệt ✦ / đuôi rune / giọt tối rơi): đuôi mới là chữ ký, không phải vòng hút hạt giống nhau.
10. **Impact trên địch gồm 4 thứ cùng lúc**: đốm đen/chớp thân (1–3 frame) + 3–6 tia dài ≈1–1.5 thân + khối FX cỡ 2–3x thân + số sát thương bật ngay; mảnh bám thân 300–400 ms.
11. **Vòng đôi + tia xoè 8 hướng đi cùng vòng sóng**; vòng nở ease-out, mỏng dần, rìa trong tan trước; đặt sau 1 frame đĩa trắng.
12. **Nứt đất = lưới mảnh tối + quầng tím đập, nằm 700–1000 ms, mờ dần**; cục đá tối bắn lên rồi rơi, nhỏ dần.
13. **Mật độ đỉnh 5–8 lớp, 8–14 mảnh lớn, 10–20 chấm sáng**; FX trúng ≥ 2x thân, chiêu nộ lớn 6–9x. Tránh một khối to + 3 hạt.
14. **Hình đặc trưng theo chủ đề**: ✦ cho mọi lõi/chấm, liềm quay cho gió/cánh, thuỳ tròn cho khói/nước, gai cho đạn, nứt cho đất. Mỗi nhân vật chọn 1 hình chủ + ✦, không trộn đều.
15. **Hold ổn định chỉ cho zone/khiên và bắt buộc có thứ quay bên trong** (xoáy sàn quay, tinh thể có spark chạy) + 2–4 hạt/✦ bay trên mặt; zone hold 1.2–2.7 s rồi tan theo luật 5.

---
## Ảnh zoom (thư mục zoomB/)
- B01u_impact.png: nhịp impact dậm (đốm đen → bóng vàng + tia → mây phồng xanh-lục → xoáy trắng + nứt đất + cánh bắn).
- B08u_water.png: nước cel đổi màu vàng→lục→xanh trong 90 ms, giọt rơi co dần.
- B02u.png: vũng mực (trắng loé → sao cyan → lõi aqua trên đế chàm → co).
- B06u.png: vòng xoáy bật 1 frame, lưỡi liềm quay, mờ cuối.
- B07u.png: đĩa trắng → vòng sóng + 8 tia + nứt lưới + đá tối.
- B09u.png / B10u.png: xoáy cung + xoáy sàn; đạn gai và toé nước nón.

---
# Bộ A
# Notes A — công thức FX chiêu cuối (nhóm A01u…A15a)

Quy ước: mỗi GIF 960x400 = 2 nửa (trái = phe xanh dương, phải = phe hồng/đỏ), cùng một FX đổi bảng màu theo phe. Frame ~30–40 ms. Ms ghi theo nhãn tờ ghép. "Ước lượng" = đọc bằng mắt từ tờ ghép + ảnh zoom (đo tự động đường cong scale thất bại vì nền có vòng vùng lớn + camera trượt, nên không có số scale chính xác, chỉ có thứ tự frame). Hex lấy bằng quantize pixel thay đổi ở khung impact.
Ảnh zoom: scratchpad/ref_as/zoomA/

## 1. Nhịp từng pha (ms)

- **A01u** (quả cầu từ trượng nhạc, 1560): tụ 120–480 (360, cầu to dần ~3x + vạch nối trượng) → lao 490–760 (2 vòng co + chấm vàng) → impact 790–890 (3 khung: vòng tia vàng, loé trắng, vòng trắng to; ~100 ms) → dư âm 920–1290 (~370: vòng bong bóng viền sáng đuôi nhọn, co nhẹ + mờ) → tan 1320–1520 (~200).
- **A02u** (thanh lăng kính, kênh dài, 3490): tụ 130–490 (360, khối trắng-cyan dài ra từ nhân vật) → không loé, chỉ phình sáng → giữ 530–3100 (~2,5 s, luôn lấp lánh, chùm sáng bốc lên, bong bóng nổi, sao nhỏ) → tan 3190–3490 (~300, sáng trắng rồi co thành mảnh).
- **A03u** (kẹo gậy rơi, vùng, 3420): bay 790–1290 (500, vật nhỏ trượt dọc tia sáng mảnh dọc xuống + hạt) → impact 1420: 1 khung trắng sao tia + quầng đào cực lớn, 1460 bung hồng + mảng đỏ sẫm bắn tung → 1490–2120 đĩa elip magenta chuyển tím, hiện ký hiệu tia sét/cây, đập nhịp → LẶP: nổ lại 2190 và 2930 (cách ~750 ms), mỗi lần 1 khung loé rồi đĩa → hết ~3400.
- **A04u** (lao vòng cung + bông tuyết, 2700): bật 80–190 (vệt băng cyan/hồng) → bay vòng cung 190–1230 (~1 s, vệt khói mảnh) → 1260 chấm đen 1 khung (hit-stop) → 1300 khối mây trắng hình thân + nhánh san hô hồng, 1330 quầng vàng → bông tuyết tia trắng + sao bay lên 1530–2000 (~470 hold) → mờ 2060–2430, bokeh tròn.
- **A04v** (phần 2, đạn sao, 1180): bay 160–640 (kéo hạt 6 màu) → impact 650–780 (sao + bùng cầu) → vòng xanh nhạt mờ 820–1180.
- **A05u** (mũi tên tim, 2 tầng, 4960): bay 120–1100 (~1 s, mũi tên nhỏ + tim) → 1160 loé vàng, 1190–1320 mây hạt nhiều màu → hạt rơi 1400–1900 → vòng xanh/đỏ đập nhịp ~0,5 s + tim nhỏ 1990–3100 → tầng 2: 3090 sao 8 cánh 1 khung → 3260 vòng vàng + mây tim → đập tiếp tới 4590 → chớp kết 4590–4760.
- **A06u** (2 đồng hồ cát khoá thời gian, 3640): 210 hai cục trắng loé ~300 ms mọc cùng lúc 2 điểm → 410–3640 đĩa xanh đậm viền vàng, đổi pha xanh → lục nứt → xanh mỗi ~1 s → kết thúc cắt (không có impact lớn).
- **A07u** (hộp quà ném, 2110): ném 140–1280 (~1 s vòng cung, sao nhỏ) → 1310–1410 TRẮNG TRÀN 4 khung (~130 ms), 1350 cam-vàng nở + gai đỏ → 1410–1580 mảnh liềm đỏ sẫm + tim → tan ~500 (liềm co + chấm bắn ra).
- **A07v** (phần 2, bầy lính vây, 5760): vòng xoáy bắn 100–460, quả cầu xanh bay 460–1190 → 1230 đĩa trắng + chấm đen + gai (1 khung), 1260–1300 sao vàng, 1330 bung mảnh nâu → vòng hào quang quanh bầy 1400–4700 (~3,3 s) → 4790 chớp sao cyan lần 2 → mờ.
- **A08u** (cánh pha lê, 1590): mọc 460–730 (~270, từng mảnh pha lê từ nhỏ) → giữ + sáng 760–960 → quầng nhấp nháy + vạch ngang trắng 990–1430 → vỡ thành vạch/ô chữ nhật bay 1460–1560 (~100). Không loé.
- **A09u** (tường khối vuông, 1620): vệt nhuộm đầu 30–120 → chùm khối bậc thang bay thẳng 150–620 (~470) → loé trắng + vạch vàng 650–880 → khung khối vuông viền rơi/xoay mờ 920–1550 (~630).
- **A10u** (gọi sinh vật, vòng vùng, 2290): vòng nửa xanh/nửa đỏ quay 0–150, cầu nhỏ bay vòng cung 160–1000 → 1090–1120 sao hồng-trắng 2 khung (~70 ms) → thân sinh vật + vòng hồng 1160–1290 → dung tan thành cục 1320–1560.
- **A11u** (cột sáng + nứt đất, 1980): vòng sáng đất 30–130, cột sáng 130–390, bay 390–780 → đĩa nở + hoa nhỏ 910–1170 → nứt đất tím có tia điện 1210–1570 (hold ~360) → ~300 tan.
- **A12u** (viên đá nhiều tia, 3620): chớp mảnh 90–390, tinh thể bay 650–1320, hoá cột hoa 1390–1550, rồi đánh lặp nhiều nhịp 2380–3590 (60–100 ms/phát, số sát thương chồng).
- **A13u** (chém + lướt mũi tên, 2010): liềm xanh lục 3 khung + cột sáng 50–310 → cột + khối lập phương dây điện cung 340–780 → chém 2 nhịp tia cam 810–1180 → vệt chevron lớn xếp chuỗi mờ dần 1210–1980 (~770).
- **A14a** (đòn thường, sao 4 cánh, 1560): hàng 3–4 ngôi sao bay thành chuỗi 190–760 → hợp thành cầu 920–1050 → quầng mờ tới 1560.
- **A15a** (đòn thường, mũi tên, 1680): bay 180–810 (~630, vệt màu) → chớp trắng-vàng + mây hồng + tim 840–1000 → hạt + mảnh bánh răng rơi 1040–1610.

Khung impact trắng có ở hầu hết chiêu: 1 khung (30 ms: A03u, A07v), 2 khung (A10u ~70 ms), tới 4 khung (~130 ms: A07u). KHÔNG chiêu nào giữ trắng dài hơn ~130 ms. Hold dư âm thường 350–500 ms; chiêu kênh/buff giữ 2–3,5 s nhưng luôn có chuyển động bên trong (nhấp nháy, hạt bốc lên, vòng đập ~0,5 s).
Chấm đen 1 khung (hit-stop) ngay trước loé: thấy ở A04u (f36), A03u, A05u, A07v (quanh f37).

## 2. Chuyển động

- **Xuất hiện:** không vật nào "bật" rồi đứng. Cầu/ánh sáng lớn từ nhỏ (~1/3) lên đủ trong ~300 ms (A01u 360 ms; A08u cánh ~270 ms, từng mảnh mọc lệch vài khung) rồi nhấp sáng ở đỉnh. Vòng/đĩa tại impact xuất hiện LỚN ngay khung 1 rồi co nhẹ hoặc nở chậm, không nở đều từ 0.
- **Sau đỉnh:** (a) vòng/đĩa: co ~10–15 % + mờ trong 300–400 ms, bông tuyết co nhẹ + xoay nhẹ (A04u); (b) mây/khối: dâng lên rồi vỡ thành chấm tròn bay lên (A04u, A05u, A10u); (c) sao/tim nhỏ trôi LÊN, cỡ nhấp nháy; (d) nền nổi bokeh tròn mờ chậm; (e) vòng vùng đập nhịp lặp ~0,5–0,75 s.
- **Tan:** 4 kiểu: mờ alpha + co (vòng); vỡ mảnh chữ nhật/ô bay xoay 100–600 ms (A08u, A09u); dung thành cục tròn tối dần (A10u: mép hồng đậm → hồng nhạt → chấm); rút về nguồn (A02u). Không có kiểu "đứng nguyên rồi biến mất".
- **Hạt (ước lượng bằng mắt):** tốc đầu cao, sau ~6 khung còn ≤15 %; mảnh bắn tung (liềm đỏ sẫm A07u) ra nhanh ~100 ms rồi chậm và co về 0 trong 300–500 ms; sao/chấm bay lên có lệch ngang; quỹ đạo cong ở đạn lớn (A04u, A05u, A07u). Không thấy rõ trọng lực mạnh, chỉ thấy mảnh rơi nhẹ ở A09u/A05u.
- **Vòng sóng:** loé đầu có VÒNG KÉP (trắng viền mỏng + màu dày), nở nhanh vài khung rồi chậm hẳn, mỏng dần, tan bằng mờ alpha (A01u, A07v).
- **Vật bay:** luôn kéo vệt đuôi (hạt màu, vệt sáng mảnh) + sao lấp lánh nhỏ tách khỏi vệt.

## 3. Màu + vật liệu

Cấu trúc lớp (từ dưới lên, đo ở khung impact):
1. Đế tối bão hoà alpha-blend: phe hồng #BF313A, #A84485, #C725DB, #5B3346; phe xanh #4C50D2, #5E3792, #276DF4 (kèm #4A9A82 lục ngọc điểm nhấn). Đế LỆCH HUE về tím/chàm so với màu chủ (hồng → đỏ-magenta; xanh → chàm/tím), không chỉ tối hơn.
2. Lớp giữa bão hoà phẳng cel: hồng #FE6A8D / #FF5892 / #FB4474 / #ED33D1; xanh #2FDCFD / #4080E9 / #56E7F7.
3. Lớp cộng sáng (glow mềm): #FEC2F6 / #FFD5D2 (hồng), #98E1FC / #B4FEFD (xanh); quầng ngoài rộng ~15–30 % cỡ lớp chính, mềm, không viền.
4. Lõi trắng gần thuần: #FFFDFE / #F5FFFB / #FFFFEB, chiếm ~15–25 % diện tích khung impact.
5. Điểm nhấn ấm chung cho cả hai phe: vàng #FFE082 / cam đào #FFBE9F (tia vàng A01u, vòng vàng A05u).

Mẫu theo chiêu: A01u hồng #FE8BCC + #DD628E + lõi #FFFDFE | A04u hồng #FD6889/#FE8A9D lõi #FCF9EC, xanh #5FBBEA/#80F4F9/#7286C8 | A07u đỏ #FF637B/#BF313A/#FB4474 + #F8D4E6 | A13u lục-vàng #B0FE3E/#90F933/#47B63A | A09u magenta #ED33D1/#9B3187/#FB80F5, xanh #6E86F9/#8A84F0.
Gradient: trong mảng chủ yếu phẳng cel; gradient chỉ ở glow ngoài và lõi (trắng → màu trong ~2 lớp). Mép: bờ rõ, răng cưa nhẹ ở mảng nổ đỏ sẫm, sao 4/8 cánh bờ cứng.
Chất liệu: nước/mây = cụm tròn xếp chồng bờ sẫm hơn; lửa = cụm giọt nhọn vàng → cam → đỏ theo thời gian; năng lượng = vòng viền trắng mảnh + glow; tinh thể = khối nhiều mặt nhiều tông + vạch trắng; điện = zigzag trắng mảnh + glow. Không thấy noise ăn mòn rõ; tan chủ yếu là mảnh vỡ / mờ alpha.

## 4. Tụ chiêu riêng

- A01u: cầu sáng trước trượng + ký hiệu nhạc nhỏ, cầu to dần.
- A02u: khối lăng kính dài ra từ người (kiểu "phóng dải").
- A03u: tia sáng thẳng đứng + vật nhỏ trượt dọc, đánh dấu điểm đất.
- A04u: bật nhảy có vệt băng đổi màu hồng/cyan, bay vòng cung.
- A05u: mũi tên nhỏ + tim bay chậm ~1 s — phần "tụ" nằm ở lúc bay.
- A06u: không tụ, 2 cục trắng loé cùng lúc hai điểm rồi hoá đồng hồ.
- A07u: ném hộp vòng cung ~1 s, nhả sao nhỏ.
- A08u: cánh pha lê mọc tại chỗ.
- A09u: bắn vệt nhuộm đầu → khối bậc thang lao.
- A10u: vòng vùng nửa xanh/nửa đỏ quay + cầu nhỏ bay.
- A11u: vòng sáng đất + cột sáng.
- A13u: chém liềm xoáy + cột sáng ở đất.
Điểm làm tụ RIÊNG: (1) đồ vật theo chủ đề (nốt nhạc, tim, kẹo gậy, hộp quà); (2) chỗ xuất phát (trượng, đất, vòng quanh người, ném); (3) thời lượng bay khác nhau 0,3–1,2 s; (4) ký hiệu phụ nhỏ. Không chiêu nào dùng chung một vòng co.

## 5. Impact trên kẻ địch

- Khung 1: loé trắng (sao nhiều cánh hoặc đĩa) che toàn thân địch, cỡ ~1,5–2x thân (A07u/A04u quầng tới ~3x).
- Tiếp: bung màu chủ ôm thân + cụm mảnh tung (liềm/cục/sao nhỏ) + vòng kép dưới chân; số sát thương hiện ngay sau khung loé.
- Thân địch nhuộm sáng ~100–200 ms; vòng/quầng dưới chân còn 300–500 ms.
- Chấm đen hit-stop 1 khung ngay trước loé (A04u, A05u, A07v).

## 6. Shape language

- Sao nhiều cánh (4/8/vòng tia) cho khung loé; vòng viền trắng mảnh + glow cho năng lượng.
- Theo chủ đề: tim → mũi tên + tim + mây hạt hình tim (A05u, A15a); nhạc → vòng bong bóng thoại đuôi nhọn + nốt nhạc (A01u); kẹo → gậy kẹo, ellipse magenta + ký hiệu cây (A03u); khối → khối vuông/lập phương dây điện (A09u, A13u); đồng hồ → vòng vàng + tam giác (A06u); pha lê → cánh nhiều mảnh nhọn (A08u); băng → bông tuyết tia (A04u); hướng đi → chuỗi chevron (A13u).
- Liềm/giọt đỏ sẫm quanh impact (A07u); mây = cụm tròn xếp chồng.

## 7. Mật độ / số lớp

- Khung đỉnh impact ~8–12 lớp: loé trắng, sao/tia, vòng viền trắng, vòng màu dày, đĩa/mây, quầng cộng, mảnh tung, hạt + sao lấp lánh, đĩa đất, số sát thương.
- Hạt: ~10–20 ở nhịp đầu impact, ~20–40 cả hiệu ứng (ước lượng).
- Cỡ vùng: impact 2–3x thân địch; chiêu vùng (A03u, A07v) 3–4 thân; đạn 0,5–1 thân + vệt 2–3 thân.
- Chiêu kênh/buff (A02u, A07v): 5–7 lớp chạy liên tục (sao, bong bóng, chùm sáng, vòng nhấp).

## 8. 15 luật làm được

1. Mọi impact: khung 1 trắng 30–60 ms (tối đa 130 ms), trước đó chèn chấm đen hit-stop 1 khung ở điểm trúng.
2. Khung loé = sao nhiều cánh/đĩa trắng lõi #FFFDFE cỡ 1,5–2,5x địch; khung 2 hạ ngay xuống màu chủ, không giữ trắng quá 130 ms.
3. Mọi mảng/vòng ra LỚN ngay khung 1 rồi co ~10–15 % + mờ trong 300–400 ms; không scale từ 0 đều rồi đứng.
4. Sau đỉnh không thứ nào đứng yên: mỗi lớp có ít nhất một chuyển động (trôi lên, xoay chậm, co, nhấp sáng, vỡ mảnh); không chuyển động được thì tan ngay.
5. Vòng sóng luôn kép (trắng mảnh + màu dày), nở nhanh vài khung rồi chậm, dày → mỏng, mờ alpha.
6. Hạt bắn: tốc đầu cao, hãm còn ≤15 % sau ~150 ms, đồng thời co về 0 trong 300–500 ms; sao/chấm có thành phần bay lên + lệch ngang; mảnh lớn xoay.
7. Màu 4 tầng: đế tối lệch hue (hồng → #BF313A/#5B3346, xanh → #4C50D2/#5E3792), giữa bão hoà phẳng cel, glow cộng mềm rộng 15–30 %, lõi trắng gần thuần; thêm 1 điểm nhấn vàng #FFE082.
8. Mảng trong phẳng cel, gradient chỉ ở glow và lõi; bờ rõ, răng cưa nhẹ ở vết nổ; không bệt một tông.
9. Tan phải có KIỂU theo chất liệu: vỡ mảnh chữ nhật bay xoay (vật cứng), dung thành cục tròn tối dần (chất lỏng), mờ alpha + co (vòng), rút về nguồn (kênh). Cấm "đứng rồi mất".
10. Đạn/vật bay: quỹ đạo cong, vệt đuôi hạt màu + sao lấp lánh tách khỏi vệt, bay 0,3–1,2 s tuỳ nhân vật.
11. Tụ chiêu riêng: đồ vật chủ đề + vị trí xuất phát khác + ký hiệu phụ nhỏ; không dùng chung vòng co.
12. Impact trên địch: sao + vòng kép dưới chân + 8–14 mảnh tung (liềm/cục/sao) + số sát thương ngay sau loé; thân nhuộm sáng 100–200 ms.
13. Chiêu vùng/buff dài (>1 s): đập nhịp ~0,5–0,75 s (mỗi nhịp loé lại 1 khung + đĩa), hạt bốc lên + sao nhấp nháy; kết bằng chớp nhỏ rồi co/mờ ~300 ms.
14. Khung đỉnh đạt 8–12 lớp, vùng 2–3x thân địch (xem mục 7).
15. Hình dạng bám chủ đề (tim/nốt/kẹo/khối/tinh thể/băng) cho mảnh tung, vòng và ký hiệu, nhưng khung loé luôn là sao nhiều cánh để đọc ra "lực"; đổi hình chứ không đổi nhịp loé → màu → mảnh → hold → tan.

## Ảnh zoom (zoomA/)
A01u_impact.png (loé → vòng bong bóng), A04u_impact.png (hit-stop + mây trắng bung), A04u_tail.png (bông tuyết hold + sao bay + bokeh), A05u_heart.png (sao 8 cánh → đĩa vàng → mây tim), A03u_charge_impact.png (tia dọc → loé → đĩa magenta), A07u_impact_R.png (trắng tràn → vàng → liềm đỏ sẫm), A10u_summon.png (loé → thân sinh vật → dung tan), A13u_dash.png (chém liềm → vệt chevron).
