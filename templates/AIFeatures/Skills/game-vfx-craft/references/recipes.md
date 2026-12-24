# Công thức đã chốt — kèm code mẫu chạy thật

Mọi công thức ở đây dev đã duyệt trong game thật. Code mẫu ở `templates/code/*.cs.txt` dùng kiểu của dự án gốc (`FxHost` partial,
`SpriteRenderer` mượn pool, bước tay trong một runner, shader `VfxCore/FX/*`) — **chép ý + số, đổi lớp nối** (pool, sorting, hệ toạ độ sân)
theo project mới. Số là mặc định để bắt đầu, vẫn làm ≥ 3 bản quanh nó.

Cấu trúc nền dùng lại được cho mọi game 2D / 2.5D:
- **Một runner bước mọi lớp FX trong một vòng Update** (`FkRun.example`, `UlFx.example`): mỗi lớp là struct / class nhỏ (vị trí, vận tốc, cỡ,
  đời, trễ, đường cong scale / alpha, mốc tan), SpriteRenderer mượn pool (Rent / Return) — không tạo GameObject, không closure mỗi cú.
- **Bảng màu 4 tông** `deep · body · light · hot` (struct `FkPal`): đế alpha = deep (lùi 40 % về body để khỏi đen), thân = body, cộng sáng =
  light, lõi = hot (trắng). Một bảng cho mỗi nhân vật / món; chất liệu chung (nước, đất, hồi ấm) có bảng sẵn.
- **Toạ độ sân 2.5D**: hàm `Ground(góc, r)` trả điểm trên elip phối cảnh (dẹt ~0,5 × độ dẹt sân) — lớp nằm sân đặt bằng hàm này.

## 1. Cú trúng đòn thường có lực (mẫu `BasicHitStar.example`)
| Pha | Lớp | Nhịp |
|---|---|---|
| Bay | bóng đất elip màu bóng map (nhỏ + nhạt khi cao) · giọt màu đậm rỏ mỗi ~50 ms · vệt ngắn màu thân | suốt đường bay |
| Chạm | vật giãn bẹp húc vào mục tiêu | 3 khung |
| Mở | chấm màu đậm (đĩa ~0,5 cỡ) | 1 khung |
| Sao | đế alpha 2 lớp (mép đậm to sau, thân trước) → sao cộng sáng màu thân nhân vật → lõi trắng cộng nhỏ hơn (0,5–0,85 cạnh đế); cạnh ≈ 2,7 × cỡ trúng | nảy OutBack 18 % → giữ tới ~33 % (~90 ms) → co InQuad; đời 0,26–0,3 s; **không xoay** |
| Quầng | soft cộng sáng màu mép đậm α 0,45, to dần nhẹ | 0,28 s |
| Vòng / toé | vòng hoặc toé theo chất liệu (§4), nhỏ | 0,25–0,3 s |
| Dư âm | ✦ tự nhiên (§7) cộng sáng + lõi alpha trắng trôi lên, lệch nhịp 30–180 ms | 0,35–0,6 s, chỉ co |
| Kết | vật bật ngược ra sau, xoay tít, co dần | 0,5 s |
Đã bị bác: "tinh tế, ≤ 12 hạt, không glow" (thiếu lực) · sao màu chung không theo nhân vật · sao bé · sao xoay · tia dài 4 hướng.

## 2. Hào quang hỗ trợ (hồi / buff / khiên)
Quầng mềm sau thân nở → thở → tan (đế alpha + cộng) · đĩa sáng nằm sân nở rộng · 4–7 vệt sáng dọc thon bay lên từ chân (dài / ngắn so le, lệch
nhịp) · ✦ trôi lên (`FkSparkleRise`) · vòng hồi mềm (§4 HEAL). Không loé trắng, không sao nổ. Vật trang trí quanh đồng đội phải đung đưa /
xoắn bay lên / mọc rồi rút, tan lệch nhịp.

## 3. Hồi dây chuyền / tăng tốc
Vòng hồi mềm ở mỗi người nhận, trễ theo thứ tự nhận; vật chủ đề (lá, cánh hoa, quả) nhảy sang người kế theo đường vồng có bóng; tăng tốc =
vệt tốc mảnh ngang thân + vòng xoắn (§4 SPIRAL) ngắn đời.

## 4. Vòng toả theo chất liệu (shader `FX_SH_Ring` + `FxKit2.example` → `FkRing*`)
Chung: vòng nằm sân (elip phối cảnh), nở out-cubic chậm dần, dày → mỏng, **chạm max là tan dọc vành**; xoay chỉ trục đứng trong mặt sân;
bán kính / bề dày / ngưỡng tan đặt mỗi khung qua MaterialPropertyBlock, shader lo hình.
| Kiểu | Hàm | Hình |
|---|---|---|
| HEAL | `FkRingHeal(feet, pal, r, life 0.95, delay, leaf, nLeaf 5)` | dải sáng mềm gradient (không nét cứng), bề dày lệch theo noise quanh vòng, mép tan noise trôi, ánh sáng chạy dọc vành, vòng vọng nhỏ trễ 0,12 s, lá + ✦ trôi dọc vành rồi tách bay lên |
| WATER | `FkRingWater(feet, pal, r, life 1.05, delay, bubbles)` | vành nước lổm nhổm dày mỏng như thừng nước, 2–3 gợn đồng tâm khác tốc phía trong, lòng vũng trong, đứt cung khi tan, bong bóng nổ lách tách |
| DUST | `FkRingDust(feet, pal, r, life 0.8, delay, n 12)` | cụm bụi 2 tông nở theo vòng + mảnh đá văng, không glow |
| SHOCK | `FkRingShock(p, pal, r, life 0.28, delay, ground)` | sóng mảnh tán sắc nhanh (năng lượng / va chạm), out-expo, tan trước khi max |
| PETAL | `FkRingPetal(feet, pal, sprite, r, n 8, life 1, delay, spin 140)` | vòng hình chủ đề (cánh hoa, lá, lông) xoay rồi bung ra |
| SPIRAL | `FkRingSpiral(feet, pal, r, life 0.6, delay, arms 3, dir)` | 2–4 cung xoáy (tăng tốc, gió) |
Không phải đòn nào cũng cần vòng. Vòng bung lúc nổ: ~0,2 s nở, đời ~0,4 s, mép trước cộng sáng.

## 5. Lửa đáy tròn, erosion đi lên (shader `FX_SH_Shape`; mẫu `UltChargeMuzzle.example` lửa đất)
- Hình vẽ code: quả cầu sáng ở đáy + 3 lưỡi nhọn (to giữa, nhỏ 2 bên), một mask liền.
- Ramp: kem gần trắng (đáy, giữa) → vàng → cam → cam đỏ (ngọn). Phẳng, không highlight men.
- Erosion: vết cắn tròn (ô voronoi tròn) ăn từ mép, **cuộn LÊN**, ăn mạnh ở ngọn → ngọn tách cục rời bay lên rồi tắt. Shader mặc định cuộn về
  đuôi (−hướng xuất hiện) → với lửa phải đảo dấu (vd `_Erode.z`, `_Streak.z` âm). Chỉ một lớp erosion. **Đo `fire_flow.py` ≥ 0,6.**
- Quầng cộng tròn mềm to bao quanh + quầng ấm nằm sân rộng hơn gốc (che vết cắt đáy). Nhiều lưỡi chồng → một quầng chung, không viền riêng.
- Lửa nằm đất do luồng phun gây ra: châm theo mũi luồng tới đâu cháy tới đó (trễ ≤ 0,1 s).
- Ref ghi chú: `ref-notes/ult_fire_erosion.md`.

## 6. Tụ chiêu + muzzle (mẫu `UltChargeMuzzle.example`: `BgCharge`, `BgOrb`, `BgSuck`, `BgMuzzle`, `BgOrbBurst`)
- **Tụ**: cầu / khối nén đúng chất liệu, 2 lớp xoáy ngược chiều vào tâm, lớn dần ~1,5–1,8 thân; vật liệu hút vào từ ~2 thân; quầng cộng ~2× khối +
  quầng sân sáng dần; neo đúng miệng / tay / sừng; chớp tròn mềm trước khi bung.
- **Muzzle**: cùng chất liệu với đòn (lửa → quạt nón lửa đáy tròn + ramp + quầng), ~2–2,5 thân, mở theo hướng đòn, **một khối liền chạy shader**,
  bung nhanh + vòng sóng + tàn văng; khối tụ vỡ thành muzzle không đứt quãng; che thân ≤ 3 khung.
- Luồng phun: một khối liền (mask vẽ code + noise + vết cắn cuộn về mũi + ramp).
- Biến thể theo bản chất chiêu: nhảy vồ → lửa toả tròn tại chỗ cất cánh / vệt theo đường phi; húc → bụi cuộn + vệt; ném → tụ trên tay rồi vật bay.

## 7. Trail hút + sparkle tự nhiên
- **Trail hút** (`UltSuckTrails.example` → `StTrailSp`, `StSuckTrails`): chuỗi đốt chạy shader uốn xoắn ốc vào tâm, đầu dày sáng → đuôi mảnh tan
  noise, nhiều dải lệch nhịp. Sinh vật bay vào quay đầu theo vận tốc, cánh vỗ. Không que / mảnh thẳng, không tấm ảnh trượt.
- **Sparkle** (`FkSparkle(p, pal, n 9, power, dir, delay)`): 1–2 hạt to + ~30 % vừa + còn lại nhỏ; tốc lệch mạnh (đa số chậm, vài hạt rất
  nhanh: `pow(rand, 1.6)`), trễ 0–0,12 s lệch, hướng theo nón dồn về giữa (`rand + rand − 1`), hãm 2,8–6,5 và trọng lực khác nhau, nháy co giãn
  lệch pha, đời khác nhau; mỗi hạt có đế alpha màu sâu-mềm phía sau + ✦ cộng; hạt to thêm quầng. Bay lên cho hồi: `FkSparkleRise`.

## 8. Nước nổ toả vẽ code (`FkWaterBurst(feet, pal, size, delay)` — dev chốt bản vẽ code, thắng hydra và texture thư viện)
Theo ref `ref-notes/water_radial_splash.md` (~1,4 s): gom 0,07 s (giọt lao vào tâm + chấm sâu) → gai cộng sáng dẹt theo sân, dài ngắn lệch, tán
sắc mỏng + loé trắng 1–2 khung → **vương miện là MỘT tấm nước liền** (thành sau + thành trước), mép gợn thành lưỡi tròn, ngọn bầu tròn tách giọt,
toé ra rồi sụp loang → giọt tròn 3 cỡ bay vồng có bóng, chạm sân toé nhỏ → vành loang (§4 WATER) + vết ướt. `size` 1 = đòn thường, 1,6–2 = chiêu
nộ. Màu theo bảng nước của món (nước, soda, dưa, mía, kiwi, dứa…). Cấm: flipbook nước chiếu đều (màu bệt, cứng), gai cứng như băng.

## 9. Vật mở ra + flare (vỏ sò / hộp / trứng)
Một khối liền (img-gen ảnh vỏ đóng → hydra hoạt hoạ mở, `hydra_pack.py` ép màu phẳng, hộp chung) nảy mở; lúc mở: quầng sáng trào từ khe, loé chữ
thập, 4–6 tia, ✦; vật quý (ngọc trai) trồi lên có flare + highlight bóng. Không tách 2 nửa hình phẳng lật bản lề.

## 10. Đại chiêu diện rộng (khung)
TÍCH (tụ riêng từng con §6) → BUNG (muzzle / loé 1 khung / vòng bung nhanh) → ĐÒN CHÍNH (một khối liền chạy shader, đúng trục thân–quái) → TRÚNG
(impact trên từng quái: chớp thân, gai trắng, khối 1,5–3× thân, tia, mảnh) → LAN (thứ phụ hiện theo mũi đòn) → DƯ CHẤN (vũng / vết / ✦, tan có thứ
tự) + lớp môi trường toàn màn ngắn đời. Đo độ phủ ≥ 1,2× bản hiện tại, trọng tâm, ngân sách.

## 11. Đổi một bộ chung mới cho cả loạt
Bộ chung (kit) đặt trong một file riêng tiền tố riêng (`Fk*`), chỉ được gọi từ code của nhân vật đang làm. Áp ngược cho nhân vật cũ chỉ khi dev cho
phép đích danh, chỉ đúng phần được phép (vd chỉ đổi nước, giữ cột nước hydra đã duyệt).
