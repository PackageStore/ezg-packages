> Ghi chú gốc làm cho một game cute nền pastel; chỗ ghi "game cute" là ví dụ áp dụng — game khác đổi motif / màu theo nhân vật của game đó.

# Học từ bộ ref VFX cartoon / casual

**Nguồn:** 4 trang portfolio VFX của một studio VFX game (dev gửi link). Phong cách: game bắn góc nhìn trên-xuống, cartoon tươi,
dễ thương. Tổng: **109 GIF · 13.718 frame · ~396 s** + **34 tờ concept breakdown**. Không ghi tên game / studio / nhân vật ở đây;
GIF gọi bằng mã `A001…D147` (A–D = 4 trang). Ảnh gốc chỉ nằm trong scratchpad phiên tạo skill, **không** chép vào skill / repo.

**Cách xem:** mỗi GIF tách MỌI frame (không lấy mẫu) thành tờ 3 × 6 có nhãn `#frame ms`, crop theo vùng chuyển động
(`scripts/ref_sheets.py`), kèm đường cong hoạt động mỗi frame; agent mỗi nhóm ~14 GIF xem hết tờ, lấy hex bằng PIL ở frame mạnh nhất;
nhóm 2 được xem lại trực tiếp toàn bộ frame trên tờ dày 8 × 9; 34 tờ concept xem trực tiếp. Ghi chú từng GIF: `ref-notes/g0…g7.md`
(đã bỏ tên, mã GIF chỉ còn `A040`, `D135`…). Video shape design: `ref-notes/yt_v01.md` (mọi khung có thay đổi trên vùng vẽ + lời thoại).

## 1. Cách họ tổ chức một FX (từ tờ concept)
- **Breakdown theo pha gameplay**: Đòn thường = Projectile → Reached (hết tầm, không trúng) → Hit (trúng); Chiêu mạnh = Projectile /
  Impact → AoE → **Impression** (dấu nằm lại) ; thêm Spawn, Kill, Return, Respawn, Shield, Loop. Mỗi pha một hình riêng, cùng ngôn ngữ.
  → game cute nên tách: Ra tay · Bay · **Hụt / hết tầm** · Trúng · Vùng · Dấu · Chết · Xuất hiện.
- **Motif lấy từ bản vẽ nhân vật** đặt ngay cạnh (họa tiết áo, phụ kiện, con vật nhỏ, đồ cầm tay): ma có mặt, chim con, bạch tuộc,
  hoa anh đào, trứng, bướm, ngọc, cánh, hào quang, sao/trăng. → game cute: motif = **món ăn + phụ kiện theo sao** của nhân vật.
- **Ảnh vật thật làm ref hình** (ruy băng giấy bung từ vỏ trứng, trứng sô-cô-la vỡ) rồi cách điệu → game cute: chụp / tả món thật
  (dưa vỡ, kem chảy, bỏng ngô nổ) rồi cách điệu theo §M.
- **Tách lớp đạn**: (1) đầu (head) · (2) vệt mảnh pha lê · (3) vệt lấp lánh · (4) dải gradient — mỗi lớp một chuyển động.
- **Lửa 2 lớp**: lớp 1 sẫm cao nhọn phía sau, lớp 2 sáng thấp phía trước; theo thời gian ngọn **đổi dáng + co nhỏ dần** (scale down),
  chóp ngọn cuộn móc.
- **Kiểu tan được đặt tên**: "kiếm tan" (liềm tan từ đuôi, đổi màu vàng → cyan → lam khi mỏng dần), "xoáy tan" (vòng đứt thành cung
  mảnh), "dissolve before" (vật hoá đen viền sáng rồi vỡ), "đổi màu khi tan" (cánh hoa đổi hue), "thu nhỏ".
- **Hit 2 lớp kẹp mục tiêu**: lớp sau (back) + lớp trước (front) quanh mục tiêu → cú trúng có chiều sâu.
- **Ground point trail**: vệt chấm / cánh hoa rơi trên đất dọc đường đạn; vùng "ao" nằm sân có cá / bong bóng nhỏ chuyển động trong.

## 2. Nhịp tổng hợp (ms thật, 30 ms / frame ở đa số GIF)
| Pha | Khoảng | Chứng (GIF #frame) |
|---|---|---|
| Nạp đòn nhỏ | 60–200 | A024 #1–5 · A033 #3–5 · B086 #10–14 |
| Báo trước chiêu lớn | 600–700 (vòng elip mảnh nằm sân) | A021 #0–22 · A023 #2–31 |
| Muzzle | 30–150 (3–6 hình đổi dạng) | A001 #3–8 · B060 #4–5 · B076 #9–14 |
| Đạn thẳng | 210–540 tốc đều | A024 #8–15 · A032 #8–17 · A036 #57–72 |
| Đạn lob | 570–930 + bóng đất + vòng chỉ điểm | A007 #5–30 · A011 #9–28 · A012 #9–40 |
| Impact frame | 30 (1 khung), 1 lần / chiêu | A007 #31 · A021 #42–43 · B073 #45 · C099 #4 |
| Giữ đỉnh | 60–150 | A008 #40–43 · B060 #17–19 |
| Bung khói / vòm | 120–300 | A007 #32–36 · A011 #30–33 |
| Tan | 150–400 | A008 #44–52 · B068 #8–13 |
| Dấu nằm đất | 400–1100 (vùng: 1–4 s) | A003 #15–52 · A039 #1–41 · B073 #47–65 · C093 #4–149 |
| Hạt đuôi | 300–600 | B077 #150–176 · B079 #116–131 |
| Tổng đòn thường | 1050–1900 | A024 · A032 · A036 |
| Tổng chiêu mạnh | 1500–2800 | A037 · A033 · A021 · A029 |

## 3. Màu tổng hợp (hex đo ở frame mạnh nhất — làm ramp tham chiếu, KHÔNG chép nguyên)
| Vai | Họ lạnh | Họ ấm | Chứng |
|---|---|---|---|
| Lõi trắng nóng | `#FCFEFD` `#FFFEFF` | `#FEFDC9` `#FFFEED` kem | A021 · A028 · A012 |
| Thân sáng | cyan `#4FFCFD` mint `#29FDC3` | vàng `#FEE204` `#FDED04` | A020 · A037 · A039 |
| Thân chính | cobalt `#1767FD` | hồng `#FB57AC` `#FE4FCD` | A020 · A021 · A008 |
| Mép tối cùng hue | chàm `#3F23B2` → `#210B82` | magenta `#AB0147`, mận `#79366F`, nâu cháy `#43171A` | A023 · A008 · A039 |
| Quầng | tím `#8763B4` `#CB95FA` | hồng nhạt `#FBB5F8` | A021 · A024 |
| Nhấn ấm chung | sao vàng `#FDE211` `#F1B27E` | cam `#FBA406` | A024 · B060 · A039 |
| Lửa cel 3 tầng | — | `#FEFC08` → `#F49511` → `#D64020` (đỏ-cam: game cute để dành địch) | B063 · B067 |
| Bụi / mây | trắng kem `#F8F1EA`, bóng `#C4C0C1` | — | A035 · A031 |
Chuỗi nhiệt ví dụ: `#FFFFFD` → `#FE4FCD` → `#79366F` (A008 #38 → #40 → #46).

## 4. Material suy ra
- **Cộng sáng**: loé, sao 4 cánh, rim, vòng mảnh, tia / beam, lõi nóng, quầng thở.
- **Alpha phẳng**: thân đạn vật thể, khói / bụi / mây, ngọn lửa cel (nhiều tầng mép cứng — vẫn đọc trên nền sáng), mảnh vỡ, vùng
  (alpha 0,55–0,75 trên nền tối của họ → game nền sáng dùng 0,35–0,5).
- **Multiply / tối**: vết nằm đất (nứt, cháy, vũng mực).
- **Fresnel giả**: cầu, vòm, khiên trong suốt (vành sáng, thân alpha ~0,55).
- Gần như **không dùng noise scroll / dissolve noise**: tan = co + mờ hoặc cắt cứng; flipbook + tint + scale là chính → rẻ cho mobile.
  game cute vẫn có dissolve cel (shader) cho vật nằm đất / vật rắn khi cần "tan thành mảnh".

## 5. Mười lăm điều đáng học nhất (đã đưa vào style-rules)
1. Tích → **chớp trắng 1 khung** → toả; một chớp toàn cảnh / chiêu. (A004 #31, A007 #31, B073 #45)
2. Đỉnh ngắn – **đuôi dài 2–8×**; dấu nằm đất là "chữ ký" chiêu mạnh. (A029, A021, A003)
3. Màu theo nhiệt độ thời gian, đổi hue đi qua trắng. (A008, C091, C097)
4. ≤ 3 hue + trắng + 1 nhấn vàng; một prefab hai bảng màu theo phe, ruột trung tính giữ nguyên. (A021, B080, B060)
5. FX **không viền đen**; rim sáng + ruột đậm hơn nền; vật có thân mới viền tối mảnh. (B057, A028, C089)
6. Nền sáng phải có **mảng tối bão hoà**, không dựa vào cộng sáng. (B085, C093, C099)
7. Khói nổ = ụ mép cứng alpha phẳng 2 tông trên vòm sáng; bụi nở → vỡ 2–3 mảnh → co. (A007, B088, C097)
8. Đạn: đầu tròn + chấm sáng + đuôi 3–4 khung; rụng mảnh dọc đường; đổi chất liệu theo đời. (A001, B064, C093)
9. Lob có **bóng đất tách khỏi vật** + vòng chỉ điểm. (A007, A012)
10. Báo trúng **hai đầu**: mục tiêu nháy trắng-hồng + người bắn nhận tia vàng ngược; số hiện cùng khung chạm. (A001, A020, A036)
11. Vùng hiện đủ cỡ rồi "thở" bằng 2–3 chuyển động độc lập 350–750 ms; sắp hết viền sáng lên 1 nhịp. (B069, B080, C093)
12. Sao 4 cánh bất đối xứng làm dấu chạm; hạt ≤ 12, vòng đời hình chuông, tan bằng co. (A024, B060, C097)
13. Kết chiêu lớn bằng "hồn" có mặt lộ ra giữa tàn khói. (A008, A012)
14. Build-up 2 nhịp: nổ nhỏ → rải điểm → nổ đồng bộ 1 khung ở mọi điểm. (A012 #20–73)
15. Hạ gục = vật nằm lại và chồng thêm, không phát lại cả hiệu ứng; khoảng lặng giữa các nhấn là công cụ. (C089, C090, A006)

## 6. Ghi chú theo nhóm
`ref-notes/g0.md` A001–A019 · `g1.md` A020–A039 · `g2.md` + `g2_summary.md` A040–B056 · `g3.md` B057–B080 · `g4.md` B081–C099 ·
`g5.md` C100–C118 · `g6.md` + `g56_extra.md` C119–D134 · `g7.md` D135–D147 · `yt_v01.md` video shape design.
Điểm riêng đáng nhớ từ nhóm 2 (`g2_summary.md`): impact frame dạng **chấm đen đặc 1 khung**; vật đặt xuống bật cột sáng + đĩa sân;
hồ tối bão hoà trên nền sáng vỡ thành mảnh + muội; cú dậm = mây 2 thuỳ tô màu phe + vết nứt + biểu tượng tâm. Mỗi GIF 8 mục (pha + ms, hình, màu hex, material, motion, hạt, lớp, áp vào game)
+ tổng hợp nhóm. Tra khi làm một hệ cụ thể (vd khói nổ → grep "khói" trong ref-notes).
Đại chiêu: `ref-notes/ult_as.md` (2 bộ chiêu cuối top-down: nhịp, độ phủ, lớp) · `ult_water_wave.md` (sóng nước khối → shader Water) ·
`ult_fire_erosion.md` (lửa đáy tròn, vết cắn cuộn lên, quầng mềm).
