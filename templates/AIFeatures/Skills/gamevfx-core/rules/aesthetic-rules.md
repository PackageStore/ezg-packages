# Luật thẩm mỹ VFX chung — đúc kết từ nhiều dự án mobile (hướng mực tối, hướng cute sáng) + bộ ref cartoon

Số liệu là **mặc định để bắt đầu**; style pack của game ghi khác thì theo style pack. "Chứng" = lần dev chốt / chê hoặc ref đã xem đủ frame
(`references/reference-study.md`). Cụm trong ngoặc kép là triệu chứng hay gặp khi duyệt.

## A. Tính chất trước, màu sau
1. **Chất liệu phải đọc ra ngay**: băng ra băng (cầu fresnel, nứt, sương), nước ra nước (trong, vành sáng, chảy), sét ra sét (gãy khúc, lõi
   trắng, chớp), đất ra đất (đá nằm hố, không lơ lửng), lửa ra lửa (bốc lên, đáy tròn sáng). "Chỉ có màu là được" = fail.
2. **Đúng tính chất nhân vật + độ hiếm**: motif lấy từ chính nhân vật (đồ cầm, món, phụ kiện, họa tiết) và lặp suốt chiêu, kể cả mảnh vỡ;
   cấp cao hơn → nhiều lớp hơn, to hơn, có khoảnh khắc riêng (§L).
3. **Hai họ ngôn ngữ hình**, chọn theo chất liệu:
   - *Cel có viền* (vật rắn / có khối: món, đá, gai, xu, vỏ, mảnh vỡ): mảng phẳng 3–4 bậc tông, ranh cứng, viền cùng họ (đồ vật: viền mực
     như sticker), tan bằng dissolve noise mép màu viền.
   - *Mềm trong* (nước, ánh sáng, khí, lửa): không viền, mép tan mềm, thân trong, vành sáng (fresnel giả), thêm lớp cộng sáng cùng dáng.
     Dev nói "cục / dày / không thanh thoát / cần mờ mờ" → chuyển sang họ này.

## B. Màu
1. **Bảng theo vai, ≤ 3 hue + trắng + 1 nhấn** (thường vàng): lõi trắng / kem nóng → thân bão hoà → mép tối **cùng hue** (không đen thuần)
   → quầng. Nhấn chiếm 5–15 % diện tích.
2. **Nhiệt độ theo thời gian không đảo**: trắng cháy → sáng → đậm → mép lệch lạnh → trong. Mỗi bậc 60–210 ms. Đổi hue thì đi qua trắng.
3. **Màu theo nhân vật, không theo độ hiếm**: thân FX = màu hệ / màu món / màu nhân vật; hình chạm đòn thường lấy **màu thân nhân vật đo
   từ sprite** (không dùng một sao vàng chung cho mọi nhân vật). Một prefab xám
   tô màu lúc chạy cho nhiều hệ.
4. **Tách phe bằng màu**: FX phe mình không lấy màu thân quái làm thân; đỏ-cam dành cho cảnh báo / nguy hiểm của địch. Màu chức năng cố
   định (hồi lục / tim, cảnh báo vàng-đỏ, thưởng vàng xu, số trắng viền đen).
5. **4 lớp màu, luôn có đế alpha dưới lớp cộng**: đế sâu alpha (lệch hue về chàm / tím nhẹ, không chỉ đậm hơn) · thân cel 2–3 tông phẳng ·
   cộng sáng (lõi + quầng mềm 15–30 % bán kính) · lõi trắng. Lớp cộng một mình **mất trên nền sáng** (thành mảng kem nhạt / trắng xoá).
   FX bệt, thiếu sức sống → kiểm lại đế alpha dưới lớp cộng trước tiên.
6. **Không vệt / mảng đen**: đế alpha dùng màu thân đậm vừa, không deep gần đen; mép mềm; shader vòng trộn deep với body (deepS =
   lerp(deep, body, 0.5)). Vòng toả thỉnh thoảng ra màu đen là lỗi này.
7. **Mép tan / bọt / rim không trắng** khi chất liệu có màu: dùng màu chất liệu đậm hơn (mật → hổ phách sẫm). Lớp cộng ≤ ⅓ diện tích — nhiều hơn thì sáng, bóng quá so với art.
8. Bóng / tông sẫm ngả lạnh nhẹ thay vì chỉ tối đi; vết nằm đất dùng màu bóng của map, không chàm đậm.
9. Nền sáng (pastel) → FX phải có **mảng tối bão hoà** (ruột vùng, đuôi đạn, mép); nền tối → lớp cộng đọc tốt nhưng vẫn cần đế.

## C. Glow — chất liệu quyết định CÓ / KHÔNG, cấp quyết định MẠNH / NHẸ
| Chất liệu | Glow |
|---|---|
| Món, sốt, khói, bụi, đất, đá, vụn, vết nằm đất | Không (alpha phẳng; sáng bằng tông sáng + lõi trắng vẽ phẳng) |
| Ánh sáng, ✦, hồi, buff, khiên năng lượng, tia, sét, năng lượng chiêu, loé chạm | Có |
| Lửa | Thân cel không glow; cấp cao thêm **quầng cộng tròn mềm to** bao quanh (không lấy bản cộng chép hình làm glow) |
- Glow **bám hình** (quầng theo dáng lõi, quầng sét đi theo lõi gãy khúc), không đĩa tròn mờ vô nghĩa; glow nằm dưới vỏ = vô dụng.
  "glow hơi quá", loé "bệt trắng" = lỗi.
- Impact frame toàn trắng **một lần mỗi chiêu**, 1 khung (~30 ms; ≤ 2 khung kèm gai). Hoặc chính hình hoá ĐEN viền sáng 2–3 khung lúc mạnh nhất.

## D. Viền
| Chất liệu | Viền |
|---|---|
| Đồ vật / món (mảnh, vỏ, xương, đá, gỗ, kẹo) | Viền mực dày như sticker, cùng ngữ pháp art nhân vật |
| Hình hiệu ứng rắn (sao, tinh thể, gai, mảnh sáng) | Viền sẫm cùng họ, mảnh hơn; hoặc rim sáng hơn thân |
| Lỏng, khí, ánh sáng, lửa | Không viền: tách bằng chênh tông, rim sáng, lõi trắng |
- FX **nhẹ hơn thân nhân vật**: nhân vật viền đậm nhất màn hình; FX không viền đen phủ lên nhân vật. Mép tan của vật có viền = màu viền.

## E. Mặt cute trên FX (chỉ game có hướng cute, có chừng mực)
Ngữ pháp như nhân vật (mắt hạt đậu + chấm sáng, má hồng, không miệng); chỉ trên vật to sống ≥ 0,3 s (ụ khói nổ chiêu, giọt / bong bóng
chiêu, "hồn" kết chiêu); ≤ 1–3 mặt / FX; không trên hạt, đòn thường, vết đất, vùng.

## F. Nhịp (ms thật, không đếm khung)
| Pha | Mặc định |
|---|---|
| Nạp đòn nhỏ | 60–200 |
| Báo trước chiêu lớn (vòng / elip mảnh nằm sân) | 300–700 |
| Muzzle | 30–150, 3–6 hình đổi dạng (không scale mượt) |
| Đạn thẳng | 210–540, tốc đều |
| Đạn ném vồng | 570–930, xoay đều, bóng đất tách khỏi vật + vòng chỉ điểm |
| Impact frame | 30, 1 lần / chiêu |
| Nở | 60–180 ease-out; vòng overshoot ≤ 5 % |
| Giữ đỉnh | 60–150 (đòn thường); đại chiêu KHÔNG giữ tĩnh (§N1) |
| Tan / co | 150–400 ease-in |
| Dư âm nằm đất | 400–1100 (vùng: đúng thời gian hiệu lực) |
| Hạt đuôi | 300–600 |
- **Đỉnh ngắn – đuôi dài** (sau đỉnh dài 2–8× trước đỉnh). Khoảng nghỉ 100–240 ms giữa các nhịp là công cụ, không phải lỗi.
- Easing: nở easeOut, bật easeOutBack, rơi / lao có tốc ngay từ đầu (không ease-in chậm đầu). Vùng / khiên hiện ngay đủ cỡ rồi "thở"; chỉ vòng
  sóng mới nở dần.
- **FX khớp nhịp gameplay**: đọc thời gian bay, lúc trúng, bật lùi, thời lượng vùng trong code; FX trúng chạy theo cú bật lùi của mục tiêu.
  Thứ do đòn khác gây ra (lửa đất do luồng phun, nứt do sóng) **hiện theo mũi đòn tới đâu hiện tới đó**, trễ ≤ ~0,1 s.
- Rung chỉ cho khoảnh khắc lớn; hit-stop theo luật owner từng game (có game bỏ hẳn).

## G. Hình (chi tiết: texture-design §1)
1. 9 nguyên tắc tương phản: dày–mảnh, ngắn–dài, thẳng–cong, chuyển hướng rõ + cong ngược, bất đối xứng, nhỏ–vừa–lớn, tính hướng, khoảng
   cách so le, hình dương–âm. **Khác cho rõ**, khác chút ít là không đủ.
2. **Không gì đều nhau** — nhưng không random quá tay ("giống nhau quá / random quá" đều bị chê).
3. Dấu chạm = sao 4 cánh bất đối xứng (2 dài xiên, 2 ngắn), **to cỡ thân mục tiêu**, chỉ nảy → giữ → co, **không xoay**; góc theo hướng đòn rồi giữ.
4. Khói nổ cartoon = khối mép cứng 3–7 ụ, alpha phẳng 2 tông, nở → vỡ 2–3 mảnh → co. Bụi / mây 2 tông, mép bo, không viền, không glow.
5. Vệt chém = liềm hai đầu nhọn: wipe-in 1–2 khung, giữ 1–2, co về đầu 3–5; chồng 2–3 liềm lệch pha. Vết cào = 3 vệt song song (đế mực +
   thân sáng + lõi trắng), góc ngẫu nhiên.
6. **Hình không chạm mép quad / khung flipbook** (cạnh thẳng lộ ra); noise quanh vòng lấy mẫu trên vòng tròn (không vệt nối ±180°).
7. Không noise vụn / "giấy ráp" / "real quá": noise mượt 2 tầng, ô to, hiện theo mảng thưa. Caustic sin lặp lưới, ridge noise → bị bác.
8. Đạn đổi chất liệu theo đời: đặc có viền (rời tay) → bay có vệt / rụng mảnh → vỡ đúng chất liệu. Rụng mảnh dọc đường rẻ và tự nhiên hơn đuôi dài.
9. Vật thật của nhân vật (rau trên đầu, vũ khí) xuất hiện trong FX phải **cùng style** sprite — lấy từ chính sprite nếu được. Màu theo món thật
   (bắp rang bơ = kem bơ + vàng bơ + caramel, không trắng tinh).
10. Vật **mở ra** (vỏ sò, hộp, trứng): không tách đôi hình phẳng lật như bản lề — một khối liền nảy mở bằng hoạt hoạ (hydra / sprite-gen) hoặc
    shader mọc, thêm flare lúc mở (recipes §9).

## H. Lớp + sân 2.5D
1. **3–6 lớp, mỗi lớp một việc**, khác màu / nhịp: dấu / vòng / vũng nằm sân → đuôi + bụi → thân → loé + sao + vòng chạm → hạt → số. Chiêu
   vùng tách theo tuổi thọ: đòn (30–420 ms) → vùng (= thời gian hiệu lực) → vết (nằm lại 500–900 ms).
2. Lớp nằm sân **nằm trên mặt sân nghiêng** dưới thân nhân vật / quái (sorting layer sàn); thân + loé trên; số / loé màn trên cùng. Vạch cảnh
   báo trên sàn, dưới thân; FX phe mình không che cảnh báo của địch.
3. **Vật bay / rơi có bóng đất** elip màu bóng của map, co / dãn theo độ cao; chạm đất bẹt + bóng tiếp đất — không "lơ lửng".
4. Vòng / sóng nằm sân **chỉ xoay trục đứng trong mặt sân** (quanh người), nằm phẳng theo góc sân cố định; không lật / nghiêng / đổi tỉ lệ x–y
   theo thời gian.
5. Vật mọc từ đất (rừng, gai, hoa): gốc ở mặt sân chỗ chân mục tiêu, trải theo chiều sâu (sau + trước cụm), **ít mà to, cách đều**, không
   dồn lên trên đầu quái, không nhỏ vụn chồng nhau.
6. Kẹp mục tiêu giữa lớp sau + lớp trước khi cần chiều sâu (bong bóng, vỏ, hit 2 lớp).

## I. Hạt
1. Đòn thường **ít mà đúng chỗ** (≤ 12 hạt / hiệu ứng); 3 cỡ nhỏ–vừa–lớn (≈ 4 : 2 : 1); vòng đời hình chuông; biến mất bằng co / tách nhỏ.
2. **Hạt có lực**: tốc đầu ≈ 2× tốc trung bình, hãm còn ~10 % sau ~150 ms, vừa bay vừa co; mảnh nặng có trọng lực + xoay; tia kéo dãn theo tốc.
3. **Sparkle tự nhiên**: cỡ / tốc / trễ / hướng lệch nhiều, ít hạt to + nhiều hạt nhỏ, hãm
   và rơi khác nhau, nháy lệch pha, không toả tròn đều (recipes §7).
4. Mảnh vụn = đúng loại vật / món, có trọng lực, toả theo tia từ điểm chạm; mảnh cắt từ sprite phải có mép cắt viền mực + ruột màu món,
   không cắt 4 góc vuông.
5. Sinh vật / vật có hướng (ong, chim, cá, lông) **quay đầu theo vận tốc**, bay đường cong có lượn, cánh vỗ / thân nhấp nhô — không trượt
   tịnh tiến như tấm ảnh phẳng bị kéo đi.

## J. Tan
- Hình rắn / hạt đặc: co, đổi hình, cắt gọn 1 khung, hoặc dissolve cel (giữ màu đặc, co từ mép, mép màu viền). Chỉ ánh sáng / khói mới mờ alpha.
- **Tan có thứ tự**: lớp sinh sau tan trước / nền tan cuối; trong khối thì đục lỗ từ giữa rồi vỡ mảng, hoặc mòn gốc → ngọn.
- **Không xoá cùng lúc cả nhóm vật** khi hết đời: 25–30 % cuối mỗi vật toả + co + mờ, lệch nhịp — không để vật đột ngột biến mất.
- Khung cuối flipbook phải đã tan. Vật rắn nằm đất tối hơn một bậc + bóng, nằm ~0,8 s rồi mới mất.
- **Không khung đứng khựng**: hạt / hình dừng lại thì phải đang tan.

## K. Đọc gameplay
- Báo trúng **hai đầu**: mục tiêu nháy trắng 2–6 khung + bẹp / nảy; người bắn nhận tia nhỏ toả ngược; số sát thương cùng khung impact.
- Vùng FX = đúng bán kính tác dụng; vòng sắc ở đúng bán kính sát thương là ngoại lệ được phép.
- Đọc bằng **hình khối chính**, không bằng số hạt; thu về 40–110 px vẫn đọc ra. **Soi ở cỡ màn điện thoại**, không soi crop phóng to
  (chiêu nộ cấp thấp hay bị quá bé trên màn điện thoại).

## L. Cấp độ hiếm
| Cấp | Lớp | Thêm |
|---|---|---|
| Đòn thường | 3–5 | vật + vệt ngắn + bóng đất + cú trúng (recipes §1) |
| Chiêu nộ Thường / Hiếm | 3–4 | TÍCH ngắn → NỔ có sao / vòng → DƯ CHẤN; vật bay ≈ 1,6–2× đòn thường, mỗi phát có impact, cú kết to hẳn |
| Sử thi | 4–5 | + vòm / quầng cộng ở pha nổ, tia toả, khói ụ, hạt sáng dư âm |
| Huyền thoại | 5–6 | + build-up 2 nhịp, ✦ vàng, loé màn 1 nhịp, kết riêng |
| Nhân vật hợp thể / tối thượng / đại chiêu | 5–8 + lớp môi trường | §N |
- **Chiêu nộ phải hoành tráng hơn đòn thường rõ rệt**: mỗi phát ≥ cỡ đòn thường, phát kết có khoảnh khắc riêng (loé 1 khung, hình chạm 2×,
  tia toả, vòng kép, sóng sàn kép, vũng dư chấn). Chép đòn thường thu nhỏ = bị chê.
- Cấp cao: cách "img-gen → hydra → shader" (texture-design §4b) để dành cho Sử thi trở lên / đòn kết; cấp thấp vẽ code.

## M. Chiêu hỗ trợ (hồi / khiên / buff) — ngữ pháp khác cú trúng
- Không loé trắng, không sao nổ tia ngang trên đồng đội: quầng mềm sau thân nở → thở → tan (đế alpha + cộng), đĩa sáng nằm sân, vệt sáng dọc thon bay lên từ chân lệch nhịp, ✦ trôi lên,
  vòng sàn **mềm** (recipes §2–§3).
- Vật trang trí quanh đồng đội (lá, cành, món) phải chuyển động (đung đưa, xoắn bay lên, mọc rồi rút); cột sáng flipbook đứng thẳng = "cứng".

## N. Đại chiêu hoành tráng (Huyền thoại / nhân vật hợp thể / tối thượng)
1. **Không lớp nào đứng yên**: hiện ≥ 80 % cỡ đỉnh ngay khung đầu
   → vượt ~1,2× trong 60–90 ms → lắng nhưng vẫn nở (+15–20 %/s) / trôi / xoay; hết chuyển động là tan (erosion mép sáng hoặc co). Vòng,
   cung, dải, vũng: bên trong có thứ chạy. Soát: không lớp nào đổi < 3 % trong 150 ms liên tiếp.
2. **Texture không bao giờ dùng đứng yên** — mỗi texture có: xuất hiện (reveal / pop OutBack) · chuyển động (nảy giãn, lướt, flipbook) · tính
   chất bằng shader (nước distort chảy, lửa erosion lên, khói co mép) · tan (dissolve noise mép màu). Hydra / flipbook cứng → chạy qua shader
   + motion transform, hoặc thay bằng shader thủ tục.
3. **Shape đúng tính chất rồi mới chạy shader**: cấm dải / tia thủ tục đều bề như ống, lượn như giun; cấm vòng xoáy thủ tục dưới chân làm pha tụ.
   Tia / lửa / mật / nước / gió vẽ shape đúng (liềm đầu nhọn, lưỡi lửa, giọt nhớt, lưỡi nước) rồi noise cuộn + distortion + dissolve + appear.
4. **"Noise tan chạy ngược"** = erosion alpha cuộn về phía đuôi theo thời gian, ăn mạnh dần về đuôi → thân tia / giáo / liềm xé thành mảnh tủa
   về sau liên tục. Không phải cộng noise sáng vào màu. Ô tan to, mép tan màu thân, không xé vụn li ti mép trắng.
5. **Lửa**: erosion đi LÊN (về ngọn), một lớp; đáy là khối tròn sáng (kem → vàng → cam → cam đỏ ngọn), quầng cộng tròn mềm to, quầng ấm nằm
   sân che gốc; nhiều lưỡi hoà thành một khối; không bóng men (recipes §5).
5b. **Lửa PHUN từ nhiều cục bay**: mỗi cục = khối lửa TRÒN không hướng (không dùng ngọn lửa đứng có ngọn), sheet chạy
   MỘT lượt theo tuổi cục (không lặp suốt đường bay): trắng-vàng nóng → cam → đỏ → nguội thành khói, màu hoà dần; thêm lớp khói mờ bay sau / to
   hơn / chậm hơn.
5d. **Khói của luồng phun = LỚP ĐỆM DƯỚI chính cục lửa**: dựng khói từ alpha của chính sheet lửa (nở ~1,2×, mềm mép), cùng
   chỗ / góc xoay / nhịp bay, vẽ ngay dưới lửa (lùi z), màu sẫm ấm; khi lửa vỡ vụn thì khói còn liền khối rồi tan. Không bắn khói theo đường /
   trễ riêng, không vệt theo đầu lửa. Cột sáng / cột năng lượng: mép blur mềm, ngọn tan dài, không cạnh cắt cục.
   Vòng sóng toả ra: lõi trắng mảnh + glow màu chủ (đế alpha + cộng sáng), không vòng màu phẳng.
5c. **FX lặp / hay gặp không được "low fps"** (cùng ngày: aura 12 khung @6 fps, xoáy 18 khung "bị giật"): vòng lặp ≥ 24 khung ở ≥ 24 fps nối
   liền đầu–cuối (noise tuần hoàn theo thời gian, xoay đúng một chu kỳ đối xứng); bùng / triệu hồi ≥ 30 khung. FX ra quân phải đọc ra đúng việc
   (triệu hồi quái: khe / cổng mở, hồn trồi lên), không chỉ là vòng xoáy chung.
6. **Khối to (luồng phun, muzzle, quạt, bão) = MỘT hình liền chạy shader**; nhiều tấm chồng có mép riêng trông như nhiều ảnh chồng lên nhau.
7. **Tụ chiêu + muzzle** (recipes §6): khối tụ là hình tụ (cầu / khối nén xoáy vào tâm), không dùng hình ngọn lửa đứng; to dần ~1,5–1,8 thân;
   neo đúng miệng / tay; vật bị hút vào là **trail mềm** chạy shader uốn xoắn (không que / mảnh thẳng, không nguyên tấm ảnh); muzzle cùng chất
   liệu, ~2–2,5 thân, mở theo hướng đòn; khối tụ vỡ thành muzzle không đứt quãng. Đó là **mức chất lượng, không phải khuôn hình**: nhân vật nhảy vồ
   → lửa toả tròn tại chỗ cất cánh / vệt theo đường phi, không nón phun. Mỗi con một tụ riêng.
8. **Vị trí**: trục chính chạy ngang giữa thân nhân vật + giữa cụm quái như bản hiện tại (đo trọng tâm). Vùng FX ≥ vùng bản hiện tại (đo),
   dày bằng nhiều lớp đè, không bằng texture dày. Chiêu bom nhiều phát giữ nhịp nổ lần lượt.
9. **Impact trên từng quái trúng** (cùng khung số): chớp thân 1–3 khung + gai trắng 1–2 khung + khối FX 1,5–3× thân + 3–6 tia + 4–8 mảnh văng có hãm.
10. Mật độ đỉnh 5–8 lớp, 8–14 mảnh lớn, 10–20 chấm sáng; kết 6–9× thân — vẫn trong ngân sách mobile (≈ ≤ 300 hạt, ≤ 60 sprite cộng, ≤ 6 material).
11. Diện rộng: thêm **lớp môi trường toàn màn** (tông màn đổi theo chiêu, vật rơi / bay khắp sân, sóng / nứt phủ sân) — ngắn đời, không che số.
    Tối màn: lên 0,1 s · giữ ≤ 0,25 s · nhả ≤ 0,3 s; không loé trắng cả màn quá 1–2 khung.
12. Liềm / vật bay cần **trail tan mềm** phía sau và đầu lưỡi cộng sáng. Cầu vồng = dải / tia sáng mềm chuyển màu + flare, không dải đặc như kẹo.
13. Vũng chất lỏng nằm đất: có chảy, không đặc đứng yên; nước nằm sân dưới nhân vật và quái; mép tiếp đất có bọt chạy che vết cắt.

## O. Vòng toả (rất hay bị lạm dụng)
- **Dấu báo hiệu ra chiêu (ult) dùng chung của game cũng phải thay theo từng hero**: làm FX mới mà quên tắt / thay vòng + tia trắng chung của hệ là bị chê; soát mọi lớp vẽ code cũ còn chạy cùng lúc.
- **Sét flipbook phải CHẠY khung** (không giữ một khung), có lớp sáng mảnh trên đế màu (không xỉn), các tia **lệch thời điểm ngẫu nhiên** + **lật trái/phải ngẫu nhiên** — đánh cùng lúc trông đều và giả.
- **Cấm một kiểu vòng nét đều cứng cho mọi con**; không phải đòn nào cũng cần vòng. Mỗi chất liệu / vai một kiểu: hồi = vòng mềm mép tan +
  lá / cánh / ánh sáng; đập đất = vòng vỡ bụi đất; nước = vành lổm nhổm đứt cung + bong bóng; năng lượng = sóng mảnh; cánh hoa; xoắn.
- Vòng bung **nhanh có lực**: nở out-expo / out-cubic ~0,2 s, đời ngắn ~0,4 s, **tan từ trước khi chạm max**, mép trước cộng sáng; vòng nở
  chậm / đứng lâu = "yếu". Có khi chỉ cần scale ra, không xoay (hỏi dev trước khi thêm xoay).
- Vòng ra **chất liệu của nhân vật** (mật = dải mật sệ rỏ giọt, bắp = bỏng ngô nổ), không mảng trắng vàng cộng sáng bóng loáng; vòng to quá thì
  thu lại vừa cụm quái. Vòng chung đã dùng nhiều → chiêu mới vẽ vòng riêng (recipes §4, shader Ring).
- Vòng trắng chung lúc tung chiêu (dấu chung của hệ) giữ nếu dev đã duyệt — chỉ thay vòng của từng chiêu.
- **Vòng glow trơn lặp ở mọi con cũng là lỗi**: vòng toả của mỗi hero mang hoạ tiết riêng theo motif (gió xoáy, rune, răng cưa, lông, vệt chém…), vẫn dày + glow.

- **Vòng toả tan dần ra mép, không cắt thành cung**: lúc tan, vệt phía trong co dần về mép ngoài + mờ đều; vòng đứt từng cung bằng noise = "cắt ra". Vòng tô quầng cộng thì giữ glow vừa, đế alpha cùng hue bên dưới. Texture vòng cel mép cứng, dày, không có quầng cộng mờ = "bệt".
- **Nhiều cú nổ lặp ở cùng chỗ** (vd 2 nhịp trống): mỗi cú phải có motion (bật vượt cỡ ~1,25 → lắng, giãn nhẹ lúc bật) và random xoay / cỡ / lật /
  lệch tâm — đứng yên, cùng cỡ cùng góc thì trông như ảnh dán chồng, thiếu lực.

## P. Lực + cảm giác học từ các vòng chê — học CẢM GIÁC, không đúc lại mẫu
Ảnh / video dev đưa là để cảm motion, feeling, visual; không chép hình. Áp chung mọi game:
- **Mỗi hình = thân + quầng mềm + đế alpha đậm cùng hue**: mảng phẳng mép cứng không quầng = "ảnh dán". Quầng nướng sẵn trong texture; trên nền sáng quầng
  phải che nền một phần để ra đúng màu chất liệu (cộng thuần → ngả trắng / vàng chanh). Cộng sáng chỉ cho lõi nóng nhỏ trên một đế alpha to hơn.
- **Impact: loé sáng có glow 1–2 khung, nở nhanh (0,35 → 1 trong ~40 ms) rồi tắt, không co nhỏ** — co lại = mất lực. Bỏ loé sáng = mất cú impact.
- **Không che nhân vật**: khối / bông đặc to phủ kín tâm, vật văng quá xa, tồn tại quá lâu đều che quái phía sau. Nổ = phun LÊN / toả mảnh, tâm còn thấy được.
- **Khói = ụ tròn mềm, một tông màu, không viền / stroke dày**; sáng tối tính theo hướng sáng màn hình để xoay random vẫn đúng. Không pha 2 màu chất liệu.
- **Noise / erosion trôi liền theo thời gian thật** (không theo tuổi từng hạt đời ngắn) → không nháy; đỉnh ngọn tan dần thành cục bứt lên, không cụt mép ô.
- **Hình liền một khối** (không vụn nhiều cục chồng nhau); lớp phải hoà, nối quầng với nhau.
- **Đường cong / hút xoáy = trail thật**; ảnh vệt dài phải có hướng (stretched theo vận tốc). **Vật mọc từ đất mọc lần lượt từ chân**, chân luôn có lớp che
  (tuyết / vũng / quầng / đế) — không cắt lẹm vào đất. **Sắp theo trục y**, mảnh sau chân quái vẽ sau quái. **Random mọi thứ random được** (xoay, cỡ, nhịp).
- **Chiêu cuối có phần tụ ở hero** (hạt hút về bằng trail, vòng sân sáng dần, loé phát); độ hiếm càng cao diễn càng dài.
- **Loé mở đầu không bao giờ chỉ có lớp cộng sáng (additive)**: additive đứng một mình ở khung đầu rất chói, cháy trắng, texture mất màu + mất chi tiết
  (trên nền sáng còn ngả vàng chanh). Luôn đè một **lớp đệm alpha-blend cùng hình, cùng hue, bão hoà + đậm hơn một bậc Ở DƯỚI** lớp cộng: đệm to bằng
  hình loé, che nền, giữ màu chất liệu; lớp cộng thu nhỏ (~0,7× đệm) + yếu (alpha ~0,35–0,5), chỉ đánh sáng lõi. Đệm sống lâu hơn lớp cộng ~40 ms để
  lúc tắt còn màu. Trắng chỉ còn ở tâm nhỏ của hình va chạm. Muốn "bớt chói" thì hạ lớp cộng + thêm đệm, không hạ cỡ / bỏ loé (mất lực).
- **Hạt văng ra (tia lửa, vụn, tàn, đốm chân) dùng chung ramp màu với thân chính**: cùng 4 khoá màu + cùng ngưỡng, chỉ khác độ nguội theo đời. Hạt
  lệch tông (thân cam đỏ mà hạt vàng chanh / kem) đọc thành hai hiệu ứng rời. Kiểm bằng tờ khung: đặt hạt cạnh thân, phải cùng họ màu.
- **Mở đầu cú va chạm đi từ TRẮNG rồi mới sang màu**: khung đầu của lõi va chạm (và cả đệm alpha + lớp cộng của quầng loé quanh nó) ngả trắng / kem,
  rồi chuyển **từ từ** sang màu chất liệu (lửa: trắng kem → vàng → cam) theo tuổi hạt — dùng dịch ramp theo tuổi (tone trừ dần theo age), không tô
  cứng một màu vàng từ khung 0 và cũng không nhảy bậc. Bậc sáng nhất của ramp để gần trắng, các bậc dưới giữ màu chất liệu;
  trắng chỉ chiếm phần lõi, rìa vẫn có màu ngay từ khung đầu. Kiểm: cắt khung 0 → 3 đặt cạnh nhau, tâm phải trắng → vàng → cam liền mạch.

- **Vệt chém năng lượng / kiếm khí dạng tia = KIM SÁNG MỀM, không cel**: bề ngang hình
  thấu kính (phình giữa, nhọn hai đầu), lõi trắng cháy rộng + quầng gauss màu chất liệu, KHÔNG viền / đế alpha sẫm bao ngoài (đọc thành stroke)
  / mảng tông cứng / tan noise. Nhịp: hiện ĐỦ dài ngay 1 khung (không quét), béo ~55 ms (3–4 khung 60 fps) → CO LIỀN MỘT MẠCH tới bề ngang 0
  (~150 ms), giữ nguyên chiều dài — KHÔNG để pha sợi chỉ đứng lại. Thêm vân năng lượng chạy dọc thân + bụi sáng bong dọc thân cho "hoành tráng". Chỗ chạm: loé trắng mềm cùng khung kim
  hiện, impact bung trễ ~70 ms. Kết lớn: trắng xoá 2–3 khung. Slow-mo bật SAU lớp loé (bật cùng lúc kéo loé thành màn xám).
- **Camera gần ngang (side-view, nghiêng ~8°) → KHÔNG đặt lớp nằm đất** (vòng / vành / vệt sáng dẹt dưới chân): impact đặt tại thân
  mục tiêu, nổ lớn quay mặt camera. Impact phải nhiều lớp + sáng: loé cộng nhỏ + đế alpha vàng
  nhạt MỎNG (đế to alpha đậm = "quả cầu cam / hành tinh"), sao nổ, tia sáng toả thon dài co nhanh, sao lấp lánh 4 cánh bắn ra có hãm + rơi,
  tia lửa kéo vệt, loé ngang. Tránh vòng tròn đều to (che quái, lặp).
- **Impact của đòn chém có lực = KHÔNG ĐỀU + CÓ HƯỚNG**: sao nổ
  kiểu đĩa lõi tròn cứng + gai đều toả 360° là "đều / yếu". Thay bằng texture glow mềm (không đĩa cứng): sao loé LỆCH (1 kim chính dài đặt theo
  hướng chém ±25°, 1–2 kim phụ dài vừa lệch góc, nhiều kim ngắn lộn xộn), quạt tia bung TỚI TRƯỚC theo hướng chém (gốc quạt ở thân mục tiêu,
  đầu quạt chạy tới), tia sáng / sao lấp lánh / tia lửa phun theo nón hướng chém (~70%) + ít ngược lại; xoay / cỡ / biến thể ngẫu nhiên mỗi
  lần. Nhiều mục tiêu trúng cùng lúc thì mỗi cái nhỏ + sáng vừa (nhiệt thấp để còn màu): cộng sáng chồng 5 cái to = mảng trắng mất hết hình.
  Vòng cung sốc nhỏ chồng nhiều cái đọc thành vạch trắng dựng đứng như lỗi hình → chỉ dùng 1–2 cái ở khoảnh khắc lớn (bung tụ, đầu kim).
  Quầng mềm rộng bao quanh kim chém mà sáng > ~0.15 → thanh trắng béo che quái.
- **Kim chém = mũi giáo, MỌC từ 0 tới max**: bề ngang đuôi thon dài (mũ ~1.7), dày nhất ~80%
  về đầu, mũi nhọn (mũ ~1.25, không có nắp tròn); quầng hẹp (sigma ≈ 0.35 nửa bề ngang mesh). Đuôi đứng yên, đầu lao tới trong ~85 ms
  ease-out bậc 3 (≈ 50 / 80 / 94% qua 3 khung 60 fps) — 55 ms bậc 4 thì khung đầu đã 76% = "hiện luôn". Sparkle bắn ra = glow blur mềm
  (lõi gauss + cánh mờ dần + quầng), không sao 4 cánh nét cứng.
- **Lớp ĐỆM TỐI alpha-blend dưới lớp sáng**: dưới kim chém / impact / tụ / nổ kết đặt một lớp khói tối (alpha blend, KHÔNG cộng) cùng dáng nhưng rộng
  hơn lõi sáng rõ (~1.5×) để lộ viền tối quanh phần sáng, mép rách bằng noise chạy dọc thân, lòng có vân khói, tan bằng ăn mòn sau khi lớp
  sáng tắt (~0.15 s). Màu: tông sâu của cùng họ (vàng → nâu cháy) hoặc lệch sang đỏ thẫm / tím cho tương phản mạnh hơn. Hẹp ≈ bằng quầng
  sáng thì lúc sáng nhất không thấy gì. **Khói phải tan MƯỢT**: mép ăn mòn mềm rộng
  (soft ~0.38, không 0.12–0.16), ăn mòn ease-in-out chỉ tới ~0.85–0.9 (không ăn hết) và độ đục giảm dần cùng lúc về 0 đúng lúc hết đời,
  đời khói ~2× lớp sáng (~0.3–0.7 s), khói nở chậm + trôi nhẹ lên khi tan. Lớp vẽ trên mesh có đời riêng thì alpha phải về 0 trước khi
  mesh tắt, không thì phần còn lại biến mất trong 1 khung. Đo: diện tích khói mỗi khung, mất ≤ ~18%/khung, xuống 10% trong ~0.9 s.
  **Thứ tự lớp phải ép bằng sortingOrder**: khói đệm order thấp
  hơn MỌI lớp sáng (kể cả kim / ribbon); đừng trông vào z để Unity tự sắp — camera phối cảnh nhìn chéo sắp theo khoảng cách tâm bounds,
  nên hai pool cùng order sẽ đè nhau lung tung.
- **FX không được lẹm vào đất**: sprite impact / vòng / quả cầu tụ đặt quanh thân mục tiêu mà dùng ZTest LEqual thì mặt sàn 3D cắt nửa dưới → vẽ đè lên sàn
  (ZTest Always / queue trên sàn). Soi cận khung có crop xuống dưới mép sàn để thấy dải bị cắt.
- **Tàn ảnh trên người khi lao chém**: chụp tư thế mỗi ~2
  khung thành bóng cộng màu chất liệu, sống ~0.18 s; màu HDR quá sáng thì thành bóng trắng.

## Q. Vẽ hình va chạm toả gai (impact burst) — sửa các lỗi gai béo, sai hướng, tia méo
Số đo lấy từ các mẫu va chạm toả đều dev chọn (đo bằng script đo gai: lõi, dài, rộng đáy, rộng giữa, độ lệch trục). Áp cho mọi hình sao / gai / kim toả:
1. **Mọi trục gai đi qua đúng MỘT tâm, thẳng tuyệt đối.** Gai cong, gai lệch tâm, gai xiên so với hướng bán kính = "tia méo". Lệch trục cho phép ≤ ~2°.
2. **Vẽ từng gai trong hệ toạ độ riêng của nó** (dọc trục / ngang trục), nửa rộng = `hw · (1 − s)^q` với s = vị trí dọc gai 0..1. **Không** vẽ sao bằng
   hàm bán kính theo góc (polar): cách đó làm gai phình ở giữa thân = "béo", và mép gai không thẳng.
3. **Cạnh gai lõm vào** (q ≈ 2,0–2,4): rộng ở giữa gai / rộng ở đáy ≈ 0,26–0,45. 0,5 = tam giác cạnh thẳng (đã hơi thô), > 0,5 = phình béo. Mũi nhọn hẳn.
4. **Lõi nhỏ**: bán kính lõi ≈ 0,27–0,33 × gai dài nhất. Lõi ≥ 0,36 + gai ngắn → thành cục tròn có răng cưa.
5. **Thứ bậc độ dài**: 2–4 gai dài + vài gai vừa + gai ngắn; ngắn nhất ≈ 0,4–0,55 gai dài nhất; hai gai dài không nằm cạnh nhau. Gai đều nhau = bông hoa.
6. **Khe góc không đều nhưng phủ đủ vòng**: khe nhỏ nhất ≥ ~13°, lớn nhất tới ~75°; không để trống hẳn một phía (trừ impact có hướng — xem 10).
7. **2–3 bậc tông lồng nhau cùng dáng**: hình trắng bên trong lặp lại đúng dáng sao bên ngoài, nhỏ hơn — không phải đĩa tròn trắng đặt giữa sao màu.
8. **Mảnh rời / vạch rời** nằm đúng trên đường bán kính, ngoài mũi gai, mảnh và ít (2–5), hai đầu nhọn; không rải lệch hướng.
9. **Hình va chạm = MỘT texture đơn, không vẽ flipbook từng khung**. Công sức dồn vào cho MỘT dáng thật đẹp; đời sống của nó do engine lo, trên chính texture đó:
   nở cỡ nhanh rồi nở chậm (0,7 → 1 trong ~25 % đời → ~1,1; không co) · màu dịch theo tuổi (trắng → màu chất liệu, §P) · **ăn mòn theo một kênh bản đồ
   vẽ sẵn trong texture** (lõi + mép gai tan trước, trục gai nửa ngoài + mảnh rời tan sau → cuối đời còn kim mảnh đứng đúng trục cũ) · mờ ở ~nửa sau.
   Xoay ngẫu nhiên mỗi lần bắn để một texture không lặp. Bản đồ ăn mòn: không để tâm tan sau cùng (thành chấm) và không khoét rỗng tâm thành "con mắt".
   Flipbook chỉ dùng khi dev yêu cầu rõ; khi đó mọi khung giữ nguyên bộ trục.
10. **Impact có hướng**: kéo dài các gai phía hướng bay + rút ngắn phía ngược lại; không bóp méo / nghiêng cả hình.
11. Loé mềm đặt dưới sao cũng theo cùng bộ trục (sao kim mờ), không dùng sao 4 cánh đều lệch góc với gai.
12. **Tự kiểm bằng số trước khi dựng**: đo lại texture vừa vẽ — lõi/gai dài, giữa/đáy, |lệch| TB, dài min, khe góc — rồi so với dải ở trên; lệch dải thì sửa
    bộ vẽ, không sửa bằng xoay / scale trong engine.
13. **Giữ một THƯ VIỆN kiểu dáng va chạm, mỗi kiểu một texture** — đừng chỉ có một ngôi sao. Các kiểu rút từ mẫu dev chọn (tả theo nguyên tắc):
    - **Sao hai tông**: ~8 gai tam giác lõm (4 dài xếp chữ X lệch + 4 ngắn xen), màng lõm sâu giữa các gai, 2 bậc tông phẳng (viền màu + sao trắng lồng trong).
      Đọc rõ nhất ở cỡ nhỏ → đòn thường, đòn nhẹ.
    - **Vết văng lệch**: lõi là một khối không tròn, MỘT gai rất dài mảnh áp đảo + vài gai vừa / ngắn lệch nhau + 5–6 mảnh rời. Có hướng, "bẩn" → đòn chém,
      đòn có hướng bay, chất lỏng / lửa văng.
    - **Nổ gai răng cưa**: lõi trắng to (~0,35–0,4), ~8 gai dài gần bằng nhau, mỗi gai có một ngạnh / khúc gãy, mảnh rời quanh. Dữ, giòn → đòn mạnh, nổ, sét.
    - **Lõi tròn kim dài**: lõi tròn rõ (~0,3–0,36) + 12–14 kim dài mảnh + vòng răng ngắn sát lõi + chấm vụn. Sáng, "nắng" → nổ năng lượng, đòn phép, chí mạng.
    - **Chùm kim mảnh**: lõi nhỏ (~0,2–0,27) + 15–18 kim mảnh như sợi tóc, 2 kim dài nhất gần đối nhau. Nhanh, sắc → đòn nhanh, đâm, băng, tia.
    Lõi to chỉ được phép khi gai là kim dài mảnh (dòng 4 cấm lõi to + gai ngắn). Kiểu nào cũng phải qua số đo dòng 12 (trục thẳng, cạnh lõm, thứ bậc độ dài).

## R. Màn điện thoại nhỏ — chi tiết phải to, không vụn
Màn điện thoại khá bé: hạn chế chi tiết bé và vụn, làm to hơn.
- Soi ở **cỡ hiển thị thật** (khung trận thu về cỡ màn điện thoại), không chỉ ở cận cảnh phóng to: chi tiết nào < ~1/6 ô bàn hoặc chỉ thấy ở cận cảnh thì bỏ hoặc phóng to.
- Ít mảnh to hơn nhiều mảnh nhỏ: mảnh vụn / lá / lông / sao choáng / tia lửa — gộp còn vài cái, cỡ lớn, tương phản rõ với nền sáng lẫn tối.
- Motif của hero phải đọc ra được ở cỡ thật; nét mảnh như sợi tóc chỉ dùng cho lớp phụ đi kèm hình chính to.

## S. Tụ chiêu + vòng phẳng
Đòn tụ trước khi ra chiêu phải đẹp và có lực: kết hợp hình vòng, sparkle có hướng, trail tụ lại, thêm shader khi hợp. Tụ băng = các trail băng mờ (trail thật,
mượt, có hướng) lần lượt hút vào người cùng các lớp bông tuyết.
- **Tụ chiêu = 3 thứ cùng chạy, lệch nhịp**: vòng CO vào (2–3 vòng, khác cỡ / khác lúc), sparkle KÉO DÀI theo vận tốc bay vào tâm (stretched, không
  chấm tròn đứng yên), trail THẬT (Trails module / TrailRenderer, mượt, có hướng) từng đợt hút vào người + motif của hero (bông tuyết, xu, lá…).
  Sáng dần, lõi tụ trắng ngả sang màu hero, kết bằng một loé + vòng sốc lúc bung. Có thể thêm shader xoáy / hút toả tia (polar) cho dày lớp.
- **Vòng không được nghiêng 3D lung tung**: chỉ 2 cách — (1) nằm đúng mặt đất theo
  góc game (dẹt theo tỉ lệ đất của game) và chỉ xoay trục Z; (2) quay mặt camera (billboard tròn). Không startRotation3D ngẫu nhiên cho vòng.
- **Khói / sương độc**: glow cộng vừa phải — dev chê khói xanh "bớt glow" → khói chủ yếu alpha-blend, cộng sáng chỉ ở mép / lõi nhỏ.
- **Nguồn tia (beam) phải từ đúng vật phát** (đèn lồng, gậy, tay…) đo trên sprite, không từ đỉnh đầu; tia mỏng dẹt, không thành cột béo.
- **Sử thi không được giống bản thường cùng nguyên tố**: khác hình, nhiều lớp hơn, màu sáng trong hơn.
- **Mảnh vỡ không đều tăm tắp**: cỡ / tốc / góc / thời điểm ngẫu nhiên mạnh, vài mảnh to dẫn + nhiều mảnh vừa; texture mảnh vỡ phải có chất liệu (mặt
  sáng tối, cạnh sắc), không hình đều.
- **Tia lửa / mảnh văng của cú trúng bay GẦN**: tầm văng ~0,4–0,8 ô quanh điểm trúng, hãm mạnh +
  trọng lực rơi xuống gần, tốc / cỡ / góc ngẫu nhiên, kéo dài theo vận tốc lúc đầu rồi co lại khi chậm. Không bắn thẳng ra xa khỏi mục tiêu.

## T. Góc 2.5D + vật mọc + texture cấp cao
Các lỗi hay gặp ở cấp cao: texture chưa đẹp; vật sinh bằng img-gen đứng yên; pha lê xỉn; đòn tụ kém sáng và lực hơn cấp dưới; vòng / gai lệch góc 2.5D;
gai rơi từ trên xuống thay vì mọc lên.
- **Mọi texture có hướng phải đúng góc camera 2.5D nhìn chéo từ trên**: (1) vật NẰM ĐẤT (vòng, vết nứt, mảng cát, ma trận, bóng) = dẹt theo tỉ lệ đất
  (vd Y×0,78), chỉ xoay Z quanh pháp tuyến đất; (2) vật ĐỨNG (gai, pha lê, rễ, cột, ván dựng) = thẳng đứng hướng lên màn hình, gốc chạm đất, nghiêng
  tối đa ±10–15°, không startRotation ngẫu nhiên 360°, không xoay 3D tự do; (3) mảnh vỡ / hạt bay thì được xoay. Hạt Mesh dựng đứng cũng theo (2).
  Soi từng lớp trên khung quay: cái gì "lệch góc" là lỗi chặn, không gửi.
- **Vật mọc (gai, pha lê, rễ, cột đá) MỌC TỪ ĐẤT LÊN, lần lượt**: pivot ở gốc, scale Y 0 → vượt 1,1 → 1 (hoặc shader reveal từ đáy), nứt đất + bụi ở
  chân mở trước 1–2 khung, từng cái lệch nhịp theo khoảng cách / thứ tự lan. Không bao giờ cho vật đứng rơi từ trên xuống (rơi chỉ dành cho vật thật sự
  bị thả: ván cầu, thiên thạch…). Lúc hết: chìm xuống / vỡ / tan từ ngọn, không biến mất cái phụp.
- **Vật lớn sinh bằng img-gen không được đứng yên**: mọc lên (scale / reveal), rồi idle sống (hydra loop đung đưa / co bóp, hoặc shader sway + UV flow +
  glow thở), có hạt phụ (lá, bụi, tàn sáng) quanh nó.
- **Texture cấp cao (huyền thoại) phải đẹp ngang art game**: vẽ code chỉ dùng cho hình đơn giản (vòng, quầng, tia, hạt); vật có chất liệu (pha lê, đá,
  gỗ, rễ, bánh răng, cát) mà vẽ code thấy xấu → img-gen theo đúng tính chất nhân vật (dùng sprite hero làm style ref, nền trong/đen để tách alpha).
  Pha lê phải SÁNG, trong, có mặt cắt sáng / cạnh trắng / lõi màu bão hoà — không xỉn, không xám đục.
- **Tụ chiêu cấp cao phải sáng + lực hơn cấp dưới rõ ràng**: đặt cạnh tụ của bản cấp dưới tốt nhất đã ship rồi so trên khung quay (độ sáng lõi, số lớp,
  tốc hút, cỡ vòng, loé bung) — không hơn thì chưa xong. Thêm lớp: shader polar hút tia + vòng co lệch nhịp + trail thật + sparkle kéo dài + motif
  nhân vật + rung nhẹ cuối tụ + loé bung có đế alpha.
- pha lê / gai PHẢI giữ chân
  cố định trên đất, ngọn đi lên. Kiểm bằng số: đo y chân + y ngọn qua từng khung — chân đứng yên, ngọn tăng dần. Pivot sprite/mesh ở đáy, không gravity,
  không startPosition cao hơn đất, reveal shader quét từ đáy lên.
- tụ = Trails module / TrailRenderer thật bay xoắn ốc
  vào tâm, từng đợt lệch nhịp; không dùng texture vệt cong scale nhỏ dần.
- Pha lê / thạch anh cần shader lấp lánh: ánh chớp quét mặt cắt + sao nhỏ nhấp nháy theo thời gian trên mặt pha lê.
- Vật mọc của đòn thường phải "lực và dứt khoát": bật lên nhanh (~0,06–0,1 s, vượt ~1,2 rồi về 1), bụi + nứt ở chân cùng khung, không vươn lên chậm rề rà.
- Texture vật trong VFX ít chi tiết hơn art minh hoạ: mảng phẳng, ít nét nhỏ — ảnh img-gen nhiều chi tiết thì đơn giản hoá (posterize / làm mờ chi tiết nhỏ).
- Trail đạn: không bao giờ to hơn đầu đạn; mang đúng chất liệu (cát = hạt + dải mềm màu cát), không vệt trắng.
- Cát / gió bay phải mềm, tinh tế: UV offset / noise flow trên dải mỏng, hạt mịn — không mảnh png cứng bay ngang.
- Vật cắm (đinh, cọc) rơi phải lực: tăng tốc rơi nhanh, cắm thẳng, ngập nửa thân vào đất, có hố / vành đất bật quanh chân, rung nhẹ; không lơ lửng.
- img-gen vật của hero phải theo style art game + đúng bảng màu của hero (đính sprite hero làm ref style + màu).
- Vật FX chỉ xuất hiện ĐÚNG chỗ cơ chế gây tác dụng (tường có gai, tảng đá, ô cầu trên đường, chân quái trúng) — không rải
  vật "trang trí" trên sàn trống: người chơi đọc nó là vùng sát thương.
- Cụm pha lê img-gen một khối nhìn thô: tách thành từng gai đơn, mọc lần lượt lệch nhịp, rải ngẫu nhiên quanh quái (kiểu vòng mảnh băng của sử thi
  băng); chân mỗi gai phải có thứ che (ụ đất / nứt / bụi / bóng tiếp đất) — không thì trông lơ lửng.
- Trail đạn: không hình tam giác trắng, phải mượt + đúng chất hero; cũng không được quá bé tới mức không thấy (bề ngang ~0,7–1× đầu đạn).
- Cụm gai / pha lê mọc quanh quái phải ĐỦ DÀY và đa dạng: nhiều gai hơn (~7–12 mỗi cụm), cỡ ngẫu nhiên rõ (có 1–2 gai to
  làm trục, quanh là vừa + nhỏ), góc nghiêng ngẫu nhiên toả ra từ tâm cụm — nhìn như một khối băng / pha lê trồi lên, vẫn mọc LẦN LƯỢT. Thưa + đều cỡ +
  lệch một phía là lỗi.
- Lốc / xoáy không được là một ảnh đặc xoay: dựng bằng shader (UV xoắn + noise flow, mép mờ, nhiều lớp mỏng lệch tốc) cho chuyển động uyển chuyển; tan
  = gió cuốn đi (dissolve noise + kéo dãn / trôi theo chiều xoáy, mỏng dần), không thu nhỏ scale như ảnh co lại.
- Vật rơi lần lượt (đinh, cọc) nên có trail đúng màu / chất của hero theo sau mỗi vật và rơi đủ chậm ở đầu (đọc được đường rơi) rồi mới tăng tốc cắm —
  rơi quá nhanh thì người chơi không thấy chuyển động.
- Texture pha lê / ngọc trong VFX: ÍT chi tiết hơn nhưng LỘNG LẪY hơn — vài mặt cắt phẳng lớn, highlight trắng to + cạnh sáng,
  lõi màu bão hoà phát sáng, lấp lánh; bỏ nét vân nhỏ / đá vụn chi tiết (nhiều chi tiết = lệch style art game). Chân vật mọc cũng phải đẹp theo style
  (vành nứt gọn, mảnh vụn ít mà to, quầng sáng đất), không ụ đất lổn nhổn.
- Hero mang chất "ngọc": tụ + bung chiêu phải đọc ra NGỌC — viên ngọc giác cắt (mặt cắt rõ, đặc, không rỗng / viền trống), ánh quét qua mặt cắt, lấp lánh
  sao, chút tán sắc nhẹ, ánh sáng xuyên; bung = ngọc vỡ / toả tia theo mặt cắt. Vật hiện trên đầu hero lúc ra chiêu không được là viền rỗng.
- Lớp flipbook (sheet nhiều khung) phải THẬT SỰ chạy: soi trên khung quay khung có đổi không; flipbook đứng một khung = TSA tắt / sai
  ô / shader bỏ UV TSA / renderer không phải PS. Quét mọi prefab chọn trước khi gửi.
- Lớp nằm đất (vòng toả, vành nứt) phải nằm TRÊN mặt bàn / ô / khối, chỉ dưới nhân vật — không bị lớp màn chơi che.
- Vật trồi từ đất (pha lê, gai): nhịp đúng = đất / vành nứt scale toả ra NHANH trước (~0,06–0,1 s) → rồi vật mới mọc lên, lúc mọc có cụm khói / bụi bật
  ra quanh chân cho lực. Vành đất nằm đất phải đúng góc (Y×0,78, chỉ xoay Z), không méo.
- Mảnh đá / ngọc vụn dưới chân của hero chất ngọc phải sáng, trong như ngọc — không xỉn xám.
- Flipbook phải đủ nhịp khung (~24–30 fps hiển thị): sheet ít khung thì rút ngắn thời gian chạy, đừng kéo dài cho giật khựng.
- Vật cùng loại xuất hiện cùng lúc không được chênh cỡ quá xa (cây bé tí cạnh cây to đùng = giả): cỡ ngẫu nhiên trong dải hẹp
  (~±15 %). Vật mọc biến mất bằng shader (dissolve / mờ nhoè / chìm vào đất) — không thu nhỏ scale, nhìn giả.
- Tan của vật mọc nên có nhịp: vươn lên nhẹ (~1,08–1,1) rồi nhún xuống, và dissolve / blur xong khi mới nhún ~30 % — giữ cảm
  giác thu vào mà không lộ cảnh thu nhỏ bẹp. Tan quá nhanh (~0,45 s) bị chê; ~0,7 s, ngọn tan trước, đầu chậm.
- Đòn đập đất: đá / gai mọc quanh một tâm (hero, chỗ đập) phải CHĨA THEO BÁN KÍNH: trục gai nằm trên đường thẳng qua tâm,
  đỉnh xa tâm, đế gần tâm — gai trên chĩa lên, gai chéo chĩa chéo; nghiêng chỉ theo dấu x là sai. Đế gai mọc SÁT mép bục / khối hero (0–0,1 ô), xếp
  quanh cả góc. Đá mọc cùng bảng màu đá của map (đo từ sprite khối đá), dáng khối vỡ mập thấp — không nón nhọn đều xám nhạt.
- Vết nứt dưới đất phải nằm DƯỚI mọi vật thể (khối, đá vẽ sẵn trong nền, nhân vật). Muốn thấy lực ngay chỗ hero đứng thì thêm một
  vết nứt NHỎ vừa đúng ô của hero vẽ trên bục, dưới chân hero.

## U. Bổ sung: vũ khí cận chiến + impact
- **Tụ vào chính vũ khí, không tụ thành quả cầu**; vung xong phần tụ tắt hẳn. Lưỡi chỉ glow dọc lưỡi, mũi giữ nhọn (flare ở đầu làm mũi kiếm bị tròn).
- **Trail vũ khí tự dựng, không dùng trail mặc định**: lấy mẫu dày (dưới khung), lưỡi quay > 3° thì chèn điểm bằng quay quanh chân lưỡi (slerp), mỗi điểm có tuổi riêng, chỉ ghi khi lưỡi quét nhanh; texture dày, sáng viền, đuôi như slash; tan cùng nhịp đòn (tan lâu sau đòn = lỗi).
- **Kiếm khí bay**: đầu bán nguyệt dày sáng, trail sát sau đầu, distortion chỉ ở đuôi; không đứng yên; đuôi mờ gradient, không lộ hình giọt nước.
- **Impact đòn thường**: đặt đúng chỗ chém / giữa thân; random xoay + cỡ + đời; ring mỏng OutCubic mỏng dần về mép tới khi mất, không dùng noise vụn, lõi trắng mỏng + glow màu ngoài, ring tắt trước impact; mọi lớp nở dần, không đứng yên như nhãn dán. Quái đánh hero: cùng bộ, đỏ, ×0,62, đế alpha đỏ đậm.
- **Impact frame chốt**: chuỗi đen-trắng → trắng-đen nháy, có blur toả từ tâm, hình có khoảng âm (không đen 1 cục), tổng ~7 khung.
- **Rung camera**: chỉ lúc vung, không lúc tụ; nhẹ.
- **Đá / mảnh / sao bắn ra theo world space**, không bám local hero. Vết nứt đất gấp khúc mạnh, không cần nhiều. FX bổ trợ cú nhảy / dậm scale từ dưới lên theo nhịp anim.
- **Impact vũ khí bay**: slash dài scale to rồi dẹt lại. Scale ngang, đừng cao quá chọc lên nền. Distortion nhẹ, fresnel bo sát viền.
- Thêm lớp = chỉ THÊM, không thu nhỏ / hạ sáng lớp cũ. Ref dev đưa được bám sát — ở game dev cho phép thì theo dev.
- Quay gửi dev: **tốc độ thật, toàn màn hình chơi, không zoom, không slow-mo**; ghi tên bản lên video; mỗi chiêu một mục.
- Đất đá mọc lên phải có lực và mọc tại chỗ: đá trồi = mesh đá nhiều mặt (đổ bóng phẳng, mặt trên sáng), gốc ở đất, bật lên tại chỗ vượt ~1,2 trong ~85 ms rồi lắng; lan dọc dải thì lan RẤT nhanh (đọc là cả dải bật lên), mỗi cụm có bụi cel + đá vụn + nứt chân ngay khung mọc. Khe "chạy ra" sweep chậm = sai ý.
- Combo: impact đòn thường cần nhiều lớp — sao gai + lõi chớp + vạch cắt + sao chéo 2 gai dài (ref) + vòng alpha sẫm nở + 9–15 tia lửa trọng lực + đốm sáng còn ~0,5 s.
- (cùng) "mesh slash 3D xoay 1 vòng … texture shader cũng như noise chạy đẹp": chiêu xoay = mesh liềm 3D quét ĐỦ 360° quanh người (đầu dày sáng, đuôi thon mờ, mép sắc), quét lộ đầu + ăn đuôi, noise sọc chạy ngược về đuôi, đế tối nằm lại sau phần sáng ~120 ms, sao chéo ở đầu lưỡi lúc trúng.
- Chiêu mạnh nhất: nổ nặng theo ref đòn nặng — chớp trắng 1–2 khung + sao 8–12 gai + vệt loé ngang, đĩa hoa cộng sáng nằm sân, vòng bụi alpha nở chậm, nứt toả mảnh, hố + gờ đá vỡ dựng, đá tối văng, rung mạnh.
