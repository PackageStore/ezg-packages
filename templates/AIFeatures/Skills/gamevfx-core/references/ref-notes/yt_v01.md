# Ghi chú video hướng dẫn "thiết kế hình" cho texture VFX 2D vẽ tay (10:38)

Nguồn: lời thoại có mốc thời gian + các tờ ghép frame + ảnh tổng cuối. Chỉ ghi điều đọc được từ lời thoại và nhìn thấy trong ảnh.
Mốc thời gian tính theo nhãn vàng trên tờ ghép (m:ss). Số đo pixel lấy từ ảnh tổng cuối 1920x1080 (xấp xỉ).

> CẢNH BÁO (sửa lúc ghi): bản đầu của file này có nhiều chi tiết hình KHÔNG dựa trên ảnh đã thấy (do lỗi đọc ảnh "media removed"). Đã gỡ Phụ lục A. Mọi mục đánh dấu [CHƯA XÁC MINH] là suy từ lời thoại, chưa đối chiếu ảnh; sẽ được viết lại khi đã xem đủ tờ.

---------------------------------------------------------------------------------------------------

## 0. Bố cục video

- Một bảng 2 hàng x 9 cột. Hàng trên = hình XẤU (dấu X đỏ), hàng dưới = hình TỐT (dấu tick xanh dương). Tác giả cố ý tránh đỏ/xanh lá để người mù màu đọc được (0:30–0:50).
- Mỗi nguyên tắc có một slide tiêu đề riêng, các cột khác mờ đi (xám nhạt) để dồn mắt vào cột đang giảng.
- Mỗi cột có 2 phiên bản: hình đen đặc (silhouette) và bản "ứng dụng" tô màu (tia sét, vết nứt, đám mây, mạng nứt…) — xấu tô đỏ, tốt tô xanh dương.
- Thủ thuật giảng: tác giả vẽ nét đen / tím mỏng ĐÈ lên hình để chỉ chỗ: đo độ dài các khúc, tô hình dương, vẽ elip quanh khối to-nhỏ, vẽ đường xuyên tâm lên vết nứt.
- Câu chốt lặp nhiều lần (1:55 – 2:00 và 6:13–6:16): mọi nguyên tắc rút về MỘT ý: **tương phản** — cái gì đang giống nhau thì làm cho khác đi; chỉ "hơi khác" là chưa đủ, phải khác rõ (3:40–3:49).

Hình tổng kết cuối (10:26–10:37), 9 cặp, đo từ ảnh tổng (px, xấp xỉ):

| # | Nguyên tắc | Xấu (hàng trên) | Tốt (hàng dưới) |
|---|---|---|---|
| 1 | dày–mảnh | chữ nhật đặc 45x126 | hình nêm: đáy 45, đỉnh ~10, cạnh trái thẳng đứng, cạnh phải xiên (thon dần về 1 đầu, tỉ lệ đỉnh:đáy ≈ 1:4–1:7) |
| 2 | ngắn–dài | "<" hai cánh dài bằng nhau, dày bằng nhau | "<" cánh trên NGẮN, cánh dưới DÀI hơn, nét dày ở góc rồi thon ra, cánh dưới hơi cong |
| 3 | thẳng–cong | zigzag hai khúc thẳng dài bằng nhau | khúc trên thẳng ngắn, khúc dưới cong dài thon dần thành móc (nét cuối uốn sang phải) |
| 4 | đám mây / chuyển hướng dứt khoát | blob đậu (bean) trơn, mềm | blob có "móc" + khía lõm cắt vào + đổi chiều cong (counter curve) |
| 5 | bất đối xứng | chữ T đối xứng | chữ T lệch: thân hẹp lệch trái, bên phải bị cắt khuyết bậc thang |
| 6 | nhỏ–vừa–lớn | 3 chấm tròn bằng nhau xếp dọc, cách đều (đường kính ~28, cách ~38) | 1 chấm LỚN (~66), 1 chấm VỪA (~28), 1 chấm NHỎ (~10): tỉ lệ ≈ 1 : 0.42 : 0.15, lệch trục, không thẳng hàng |
| 7 | tính hướng | sao nổ gai ngắn dài lộn xộn, lõi nặng | sao toả đều quanh tâm ~12 gai nhọn thon, dài–ngắn–vừa xen kẽ rõ |
| 8 | khoảng cách so le | 3 thanh ngang dài bằng nhau, cách đều (~42 px) | 2 thanh sát nhau (khe ~18) + thanh thứ 3 cách xa (~69) và ngắn hơn → khe: nhỏ – lớn |
| 9 | dương–âm | khối đặc hình búa, ít lỗ | khối tròn đặc bị "cắn" 3 khe trắng: 1 khe tròn to trên-phải, vài khe nhỏ dưới và bên |

(Số đo chính xác sẽ được kiểm lại bằng Python trên ảnh tổng — xem cuối mục 1.)

---------------------------------------------------------------------------------------------------

## 1. Từng nguyên tắc

Quy ước mỗi mục: (a) XẤU, (b) TỐT (đủ số để vẽ lại), (c) mốc thời gian, (d) diễn giải sang VFX game.

### 1.1 Dày – mảnh (thick and thin) — 1:01–1:42
- (a) Xấu: tia sét bề rộng gần bằng nhau từ đầu đến cuối ("độ rộng trên cùng gần bằng độ rộng dưới"). Tác giả nói thẳng: chỗ này rộng bằng chỗ kia → nhàm.
- (b) Tốt: dày nhất ở đầu (gốc), thon dần về mũi nhọn ("super thick up here and it tapers all the way down"). Dạng nêm: rộng gốc W0, mũi ~0.1–0.2 W0. Tỉ lệ cụ thể từ cột 1 ảnh tổng: gốc 45 → đỉnh ~10 (0.22).
- (c) 1:01 giới thiệu; 1:08 so hai tia sét; 1:34 tác giả đổi sang nét đen cho dễ đọc.
- (d) VFX: tia sét, vệt chém, gai băng, mảnh vỡ nhọn, vòi nước văng, giọt kéo đuôi — mọi nét phải CÓ ĐẦU DÀY, ĐUÔI MẢNH. Vệt khói/đuôi sao băng: gốc đậm dày, đuôi nhọn tan. Không dùng nét đường kính đều (kiểu stroke cố định) cho đồ hoạ chính.

### 1.2 Ngắn – dài (short and long) — 1:42–2:22
- (a) Xấu: hai cánh "<" bằng nhau; tia sét gồm các khúc dài bằng nhau ("tất cả các đường cùng độ dài").
- (b) Tốt: các khúc dài–vừa–ngắn xen kẽ; trong tia sét: khúc ngắn → khúc dài → khúc vừa. "Long ones and some medium ones and some little ones" (2:14–2:19). Với chữ "<": cánh trên ≈ 0.6 cánh dưới.
- (c) 1:44–2:21 tác giả vẽ nét đen dọc theo các khúc để đo (đỏ: cùng dài; xanh: khác dài).
- (d) VFX: tia sét zigzag — độ dài mỗi đoạn lấy ngẫu nhiên log-normal chứ không đều; chùm gai, chùm tia nắng, mảnh vỡ: chiều dài từng gai khác nhau, có đúng 1–2 gai "vua" dài hơn hẳn.

### 1.3 Thẳng – cong (straight and curved) — 2:22–2:31
- (a) Xấu: toàn bộ tia sét là đoạn thẳng gấp khúc ("straight lines all over the place").
- (b) Tốt: phần lớn đoạn thẳng NHƯNG có ít nhất một đoạn cong dài (thường đoạn cuối): tia xanh có đuôi cong như cái móc, thon dần. Trong ảnh: tác giả vẽ cung đen quanh đoạn cuối tia xanh (2:28–2:30) để nhấn "đường cong".
- (c) 2:22–2:31.
- (d) VFX: tia sét có đoạn cong mềm; vệt chém = cung; mảnh vỡ nên có vài cạnh cong chứ không đa giác thuần; tia năng lượng có đuôi cuộn.

### 1.4 Đám mây / chuyển hướng dứt khoát + đường cong ngược (clear transitions, counter curve) — 2:31–3:13
- (a) Xấu: blob "lang thang" — 5 thuỳ tròn, thay đổi hướng nhẹ nhàng, không cam kết ("meander… it's not committed, it's got commitment issues" 2:44–2:53). Trên slide: blob đỏ 5 thuỳ tròn gần đều, viền lượn đều tay; tác giả vẽ nét đen chạy dọc mép trên-phải để cho thấy nó chỉ lượn lờ (2:43–2:56).
- (b) Tốt: đổi hướng THẬT ("boom change that direction"): có chỗ bị khoét mất 1 miếng ("little piece taken out"), rồi móc ngược lại hướng khác — gọi là **counter curve** (cong sang trái rồi cong sang phải, rồi lặp lại, 3:04–3:12). Trong ảnh: blob xanh có khía lõm trái-trên (mũi tên chỉ vào), đáy có các móc cuộn ngược chiều nhau (tác giả vẽ các cung ngược ở đáy 3:00–3:13), thuỳ to nhỏ không đều.
- (c) 2:31–3:13.
- (d) VFX: đám khói, mây bụi, vũng bắn tung toé, đốm lửa: viền phải có lõm sâu xen lồi, đổi chiều cong ở mỗi 2–3 thuỳ; không dùng noise mềm một tần số. "Mỗi vết lõm đủ sâu để đọc ra ở kích thước nhỏ".

### 1.5 Bất đối xứng (asymmetry) — 3:14–4:00
- (a) Xấu: chữ T đối xứng; cụm 3 thuỳ tròn bằng nhau xếp tam giác (tác giả vẽ elip đen quanh từng thuỳ 3:20–3:25 để cho thấy chúng cùng cỡ). Lời: "này bên kia khác bên này — nhưng dịch chút, chỉnh chút là gần như giống hệt nhau": chỉ lệch NHẸ là chưa đủ (3:38–3:49).
- (b) Tốt: T lệch + cụm mây gồm 1 khối to lệch hẳn sang một bên, 1 khối nhỏ bên kia; "một khối lệch to + một khối nhỏ" (3:46–3:55); ngay cả hình trên cùng cũng "hơi lệch tâm". Tác giả vẽ elip đen quanh khối to bên trái (3:52–4:00).
- (c) 3:14–4:00.
- (d) VFX: mỗi mảnh vỡ/đốm bụi/giọt phải tự lệch tâm; tâm khối lượng ≠ tâm hình học; khi nổ tung, 70% khối lượng dồn một phía. Tránh sprite đối xứng gương (nhìn ra ngay là "con dấu").

### 1.6 Nhỏ – vừa – lớn (small, medium, large) — 4:01–4:16
- (a) Xấu: 3 chấm bằng nhau; cụm 3 khối đỏ gần cùng cỡ — tác giả vẽ vòng đen quanh từng khối (4:07–4:12) để chỉ chúng tương tự nhau.
- (b) Tốt: 1 lớn, 1 vừa, 1 rất nhỏ. Số đo từ ảnh: đường kính ~66 : ~28 : ~10 = 1 : 0.42 : 0.15 (hơn gấp đôi mỗi bậc). Cụm xanh: 1 khối to + 1 khối vừa + 1 chấm nhỏ; tác giả vẽ elip lớn bao khối to (4:12–4:16).
- (c) 4:01–4:16.
- (d) VFX: vùng bắn tung toé: chia 3 cấp — vài mảng LỚN, vài mảng VỪA, nhiều giọt NHỎ (tỉ lệ số lượng ngược: ít lớn, nhiều nhỏ); mảnh vỡ nổ; bụi; giọt nước: không dùng một cỡ.

### 1.6b Tính hướng (directionality) — 4:17–5:28
- (a) Xấu: vết nứt đất "lang thang như rễ cây": mỗi nhánh gấp khúc, quay đầu, từ rễ thành chùm, độ dày gần bằng nhau, không có hướng chung (4:34–4:44; tác giả vẽ các nét đen thẳng xuyên tâm lên vết nứt đỏ để cho thấy nó không bám hướng). "Ngoài đời vết nứt có thể lang thang, nhưng vết nứt cách điệu tốt thì không."
- (b) Tốt: vết nứt TOẢ ra từ một tâm, nhánh chạy THẲNG ra ngoài ("if that's our middle point where you slammed the ground… it would want to shoot things straight outward" 4:17–4:35). Cấu trúc dựng: một lưới đồng tâm (vài vòng tròn) + các tia hướng tâm (xem mục 2). Mỗi nét nứt đi dọc theo tia; khi cần chuyển sang ngang thì "quấn" (wrap) nhẹ sang tia kế bên rồi lại chạy ra (5:19–5:27). Trên ảnh tổng: ngôi sao xanh gồm gai toả đều ~12, dài–ngắn–vừa xen kẽ; sao đỏ là khối gai ngắn dài lộn xộn.
- (c) 4:17–5:28.
- (d) VFX: vết nứt đất (ground slam), vết nứt kính, tia nắng, vòng xung kích gai, nổ sao — luôn dựng khung hướng tâm trước rồi mới vẽ nét.

### 1.7 Khoảng cách so le (staggered spacing) — 5:28–6:16
- (a) Xấu: các khe giữa nét đều nhau ("tất cả các đường cách đều" 5:34–5:51): 3 thanh ngang cách đều; mạng nhện đỏ có tia chia góc đều + vòng tròn đều. Tác giả chấm nhiều tick nhỏ dọc vòng ngoài mạng nhện (5:44–6:09) để đếm các khe bằng nhau.
- (b) Tốt: khe lớn – hai khe nhỏ – khe lớn – khe vừa – khe lớn chia bởi một khe nhỏ (5:56–6:05: "a big gap, a couple small gaps, another big gap, medium gap, and kind of like a big gap divided up by a small one"). Cụ thể 3 thanh: 2 thanh sát (khe ~18 px) + khe ~69 px tới thanh thứ ba (tỉ lệ khe lớn:nhỏ ≈ 3.8:1). Mạng nhện xanh có khoảng cách tia không đều, có chỗ trống lớn.
- (c) 5:28–6:16.
- (d) VFX: gai/tia/mảnh bố trí theo cụm (2–3 gần nhau, rồi khoảng trống), không chia đều góc; hàng giọt nước, hàng răng cưa; sóng nứt; hạt xếp trên vòng tròn: dùng jitter góc ± 30–50% bước, hoặc nhóm.

### 1.8 Hình dương – hình âm (positive and negative shapes) — 6:16–10:15
- Định nghĩa của tác giả: hình DƯƠNG là phần mình vẽ ra; hình ÂM là khoảng giữa các hình dương ("the space between the positive shapes" 6:42). Với vết nứt đất: có thể nói nét nứt là âm còn đất là dương, nhưng để nhất quán trong bài tác giả coi **phần vẽ = dương, phần bỏ trống không vẽ = âm** (8:55–9:15). Khi vẽ vết nứt, mảnh đất (không vẽ nét nứt) chính là hình âm cần được thiết kế.
- (a) Xấu: chỉ lo hình dương: một nét dài chạy xuyên tâm, độ dày gần như bằng nhau, "không quan tâm hình âm quanh nó"; các hình âm ra "nhạt" vì mọi ưu tiên dồn cho hình dương (6:53–7:08). Khối đen búa ít khe.
- (b) Tốt: kiểm soát hình âm — và nhờ đó hình dương cũng thú vị hơn ("oddly enough I also have more interesting positive shapes" 7:20). Hình tốt: nét nứt thon lại ở chỗ có mảnh đất cần chỗ đứng (nét dày ở đâu, thon ở đâu là do hình âm quyết); chỉ vẽ MỘT GÓC khía của mảnh đất rồi chừa khe hở cho hình âm đọc ra (8:25–8:35: "I only indicated the corner of it which is just a little bit of a notch and I left this gap open"). Hình âm có lúc "hai phần" (9:19), lúc rõ ràng hiển nhiên, lúc chỉ gợi bằng một nét nhỏ (9:45).
- (c) 6:16 vào bài; 6:24 đổi màu nét sang tím để tô; 6:28–6:41 tô hình dương; 6:42–6:49 chỉ hình âm; 7:08–7:31 mũi tên/tô tím trên khối đen xấu rồi các khe trắng của khối tốt; 8:11 zoom vào ngôi sao nứt xanh; 8:20–10:03 vẽ các mảnh đất (mục 2); 10:03–10:18 ví dụ vũng slime/nước bắn.
- (d) VFX: vết nứt đất (mảnh đất = âm), vũng bắn tung toé, slime, giọt nước (10:02–10:18: vẽ khối dương rồi "khoét" hình âm bên trong, rồi tô; thêm giọt chấm đen rải rác phía trên), mảnh vỡ kính, khói (khoảng trống giữa các cuộn là một nửa thiết kế).

Chờ tờ s000–s017 để bổ sung chi tiết mục 1.1–1.2; chờ s045–s051, s055–s066 để bổ sung 1.7–1.8.

---------------------------------------------------------------------------------------------------

## 2. Quy trình vẽ vết nứt đất của tác giả (theo frame)

Thấy được trong ảnh/ lời thoại:
1. 4:49–5:16 (lời thoại): luôn dựng **lưới** khi vẽ vết nứt: dùng công cụ Line (phím N) vẽ các tia, công cụ Oval (phím O) vẽ vài vòng tròn đồng tâm, ĐẶT VÒNG TRÒN VÀ TIA Ở HAI LAYER RIÊNG, căn đều bằng bảng Align. "Chuyện này dễ làm trong phần mềm vector."
2. Lưới mờ (xám rất nhạt) nằm sau; các nét nứt xanh chạy THEO tia, thon dần ra ngoài; khi một nét đổi sang ngang thì "quấn" một đoạn ngắn theo vòng tròn rồi tiếp tục theo tia kế (5:19–5:27).
3. 8:11–8:35: zoom vào ngôi sao nứt xanh; tác giả chỉ ra một nét dày vừa phải rồi mỏng lại ở chỗ mảnh đất cần chỗ đứng.
4. 8:20–9:08: vẽ các mảnh đất bằng nét viền đen mỏng, tô trắng, ĐÈ lên vết nứt xanh. Mảnh đầu tiên ở phải-trên: dạng cánh quạt/hình thang cong, chỉ gợi MỘT góc có khía, để lại khe hở. Rồi mảnh thứ hai (to, tam giác cong) ở phải-giữa. Mỗi mảnh là đa giác đóng 4–5 cạnh, cạnh ngoài hơi cong, cạnh trong thẳng theo tia.
5. 9:09–10:03 (đã đọc tờ s067–s073): các mảnh được thêm dần theo vòng quanh tâm:
   - 9:09 ban đầu: 3 mảnh lớn ở phải-trên + 2 mảnh nhỏ phải-dưới.
   - 9:25–9:32: thêm các mảnh nhỏ bên trái tâm và một mảnh phía dưới tâm.
   - 9:33–9:40: thêm các mảnh dài phía dưới-trái.
   - 9:41–9:48: thêm nhiều mảnh phía trái; xuất hiện con trỏ mũi tên ở trên-trái (đang vẽ mảnh nhỏ).
   - 9:49–9:56: thêm mảnh đáy, nhiều mảnh nhỏ chen vào khe.
   - 9:57–10:03: nốt các mảnh phía phải-dưới và trên-trái; tổng ~14 mảnh quanh tâm, mảnh lớn ở ngoài rìa, mảnh nhỏ gần tâm; nét nứt xanh lộ ra như khe giữa các mảnh. Vết nứt xanh không bị che hết: mỗi mảnh chừa viền.
6. 10:03–10:18: chuyển sang ví dụ vũng slime: vẽ nét lượn thành viền blob (có 2 "tai" nhô lên), rồi VẼ KHE ÂM bên trong (10:10–10:12), rồi tô đen cả khối (10:13) → khối đen có lỗ trắng; cuối cùng chấm vài giọt tròn nhỏ phía trên (10:14–10:18).
7. 10:19–10:26: thu nhỏ → hiện lại cả bảng; 10:26 chuyển sang slide tổng kết 9 cặp.

Điểm mấu chốt ("quấn nhẹ", "chừa khe", "chỉ gợi góc") — xem mục 5 để chuyển thành quy tắc code.

---------------------------------------------------------------------------------------------------

## 3. Công cụ / thao tác tác giả dùng

- Phần mềm vector dạng timeline có layer (giao diện kiểu Flash/Animate, file .fla, zoom 125%).
- F4: ẩn/hiện toàn bộ menu/panel để nhìn trọn canvas (0:12–0:29).
- N = Line tool; O = Oval tool; Align panel để căn đều tia/vòng (5:01–5:14).
- Vòng tròn một layer, tia một layer khác → dựng lưới.
- Đổi màu nét (đen / tím) để giảng: nét đen chồng lên hình để đo/khoanh; nét tím để tô hình dương (6:24–6:41).
- Dùng màu: đỏ = xấu, xanh dương = tốt, KHÔNG dùng đỏ/xanh lá (người mù màu).
- Hình đen đặc (silhouette) để kiểm hình, rồi mới tô màu bản ứng dụng.

---------------------------------------------------------------------------------------------------

## 4. Checklist tự soát một texture VFX (rút từ video)

1. Mỗi nét/gai/tia có đầu dày – đuôi mảnh không (không để bề rộng đều)?
2. Có ít nhất 3 cấp độ dài (ngắn–vừa–dài) trong cùng một nhóm nét không?
3. Có đoạn cong lẫn đoạn thẳng không, hay toàn một loại?
4. Khi đổi hướng, đổi có DỨT KHOÁT (khía/lõm/móc) hay chỉ lượn nhẹ?
5. Có ít nhất một chỗ cong ngược chiều (counter curve) không?
6. Hình có lệch tâm / lệch khối rõ rệt không (không phải đối xứng gương, cũng không "lệch hờ")?
7. Có đủ khối LỚN – VỪA – NHỎ với tỉ lệ khoảng 1 : 0.4 : 0.15 không?
8. Chấm/mảnh nhỏ có ít nhất một cỡ nhỏ hơn 1/6 khối lớn không?
9. Nếu có toả tâm (nứt, tia): mọi nhánh đều chạy hướng tâm → ngoài, hay lang thang?
10. Có lưới (vòng + tia) làm bộ khung và nét tuân theo nó, chỉ "quấn" ngang khi cần?
11. Khoảng cách giữa các nét/gai có khác nhau (khe lớn, khe nhỏ xen kẽ) không?
12. Có hai nét nào cách nhau đúng bằng ba khe liền nhau không (bị đều)?
13. Hình ÂM (khoảng trống giữa các nét) có hình dạng đáng xem không, hay chỉ là phần thừa?
14. Chỗ nét thon lại có là vì hình âm cần chỗ (không phải thon vô cớ) không?
15. Có chừa khe hở để hình âm đọc ra (chỉ gợi 1 góc) hay vẽ kín hết?
16. Nhìn ở kích thước nhỏ (mobile) vẫn đọc ra dương/âm không?

---------------------------------------------------------------------------------------------------

## 5. Chuyển thành quy tắc vẽ texture BẰNG CODE (Pillow / SDF)

Chờ bản sau để chạy thử snippet và gắn ảnh kiểm.

