# Thiết kế + làm texture VFX — dùng cho mọi dự án

Nguồn: video hướng dẫn "shape style guide" cho texture VFX 2D vẽ tay (xem đủ mọi frame + lời thoại, ghi chú `ref-notes/yt_v01.md`), bộ ref
cartoon (reference-study.md), bộ vẽ code của các dự án trước. Mọi texture FX qua checklist §5 trước khi dùng.

## 1. Chín cặp nguyên tắc hình (xấu → tốt) — gốc chung là TƯƠNG PHẢN
Video so 9 cặp hình (hàng trên xấu, hàng dưới tốt), mỗi cặp đi kèm **một ví dụ VFX vẽ ngay cạnh**: tia sét (dày–mảnh, ngắn–dài,
thẳng–cong), ụ khói cel 2 tông — thân + dải bóng sẫm ở đáy (chuyển hướng rõ, bất đối xứng, nhỏ–vừa–lớn), vết nứt đất (tính hướng,
khoảng cách so le, hình dương–âm), cuối cùng vũng nhầy bắn toé có lỗ âm. Câu chốt: *"mọi nguyên tắc quy về tương phản: chỗ nào
trong hình đang giống nhau thì làm cho khác đi — và khác cho rõ, khác một chút là không đủ."* Tên mục trên slide: Thick and Thin ·
Short and Long · Straight and Curved · Clear Transitions · Asymmetry · Small, Medium, Large · Directionality · Staggered Spacing ·
Positive and Negative Shapes. Tác giả soát hình bằng cách **vẽ đè** lên ví dụ: kẻ đường thẳng đo bề dày, khoanh elip đo cỡ ụ, mũi tên
chỉ chỗ đổi hướng, tô tím vùng âm.

| # | Nguyên tắc | Xấu | Tốt | Áp vào FX |
|---|---|---|---|---|
| 1 | **Dày – mảnh** | Tia sét / nét cùng bề dày từ đầu tới cuối (chữ nhật) | Đầu rất dày, thon nhọn dần về đuôi (nêm) | Vệt đạn, tia, nét chém, cánh hoa văng, giọt kéo đuôi: luôn dày đầu – nhọn đuôi; vòng sóng dày phía trước mỏng phía sau |
| 2 | **Ngắn – dài** | Hai nhánh gãy dài bằng nhau | Một nhánh dài, một nhánh ngắn | Tia toả, mảnh văng, tua nổ: dài – vừa – ngắn xen kẽ |
| 3 | **Thẳng – cong** | Ziczac toàn đoạn thẳng | Đoạn thẳng gặp đoạn cong | Sét cute, tia sốt: đoạn thẳng lao + móc cong cuối; mây khói: cạnh cong gặp chỗ cắt thẳng |
| 4 | **Chuyển hướng rõ** (clear transitions) + đường cong ngược | Đốm mây uốn lượn lờ đờ, đổi hướng nhẹ | Đổi hướng gắt, có khuyết cắt vào rồi móc ngược lại (counter curve: cong chiều này rồi chiều kia) | Ụ khói, viền vũng sốt, mép toé: mỗi ụ có 1 khía cắt + móc ngược, không là bong bóng tròn đều |
| 5 | **Bất đối xứng** | Hình gần đối xứng (khác chút ít — vẫn là đối xứng) | Lệch hẳn: khối to lệch một bên, khối nhỏ bên kia, đỉnh lệch tâm | Khói 3 ụ: 1 to lệch + 1 vừa + 1 nhỏ; mặt cute trên khói đặt lệch tâm |
| 6 | **Nhỏ – vừa – lớn** | Ba chấm cùng cỡ cách đều | Một nhỏ, một to, một vừa | Hạt sao / giọt / vụn món mỗi lần nổ: luôn có 3 cỡ, đếm tỉ lệ ~ 1 lớn : 2 vừa : 4 nhỏ |
| 7 | **Tính hướng** (vết nứt, toả) | Nhánh lang thang mọi hướng | Mọi nhánh toả thẳng ra từ tâm va chạm; chỗ nào nét đi ngang thì "quấn" nhẹ theo vòng | Vết nứt dậm đất, nổ sao, toé sốt: toả từ đúng điểm chạm; mảnh văng theo tia; sóng nằm sân đồng tâm |
| 8 | **Khoảng cách so le** | Ba vạch cách đều | Khe to – khe nhỏ – khe nhỏ – khe to, chia khe to bằng một vạch nhỏ | Vạch tốc độ, gai, răng cưa vụ nổ, giọt trong vệt: khoảng cách không đều |
| 9 | **Hình dương – hình âm** | Chỉ lo hình dương, khoảng trống giữa các hình "ra sao thì ra" | Thiết kế luôn khoảng trống: chừa khe, chỉ gợi góc, để mảnh âm đọc ra | Vết nứt: vẽ nứt (dương), mảnh đất là hình âm — chừa khe để mảnh đọc ra. Vũng sốt / chất nhầy: khoét lỗ âm có chủ đích trong mảng |

**Vết nứt đất theo video:** dựng lưới trước (vòng tròn đồng tâm + tia từ tâm, ở lớp riêng, căn giữa) → nét nứt đi theo tia toả ra; nét
nào bẻ sang ngang thì bám theo vòng (quấn nhẹ) → tăng cảm giác hướng; nét dày ở gần tâm, mảnh dần ra ngoài; có nét chỉ chấm góc
(notch) và chừa khe hở để mảnh đất (hình âm) "tự tìm chỗ". Nhìn tổng thể: ít nét mà rõ, không nứt đều khắp mặt.
Đoạn cuối (8:05–10:03) tác giả phóng to vết nứt tốt và **khoanh từng mảnh đất âm**: mảnh là hình nêm / quạt bo góc theo tia (mảnh
ngoài to, mảnh gần tâm nhỏ, mảnh nhỏ chen giữa mảnh to), lấp kín vòng tròn — tức là mỗi khe nứt thiết kế để sinh ra mảnh có dáng
đẹp. Ví dụ vũng nhầy (10:04–10:18): mảng dương hữu cơ (nhiều thuỳ như ngón) rồi **khoét 2–3 lỗ âm** bên trong + vài giọt rời nhỏ
bên cạnh → đọc ra chất nhầy bắn toé. Áp cho vũng sốt / chất nhầy / nước.
Mảnh đất vỡ trong FX dậm đất / nổ: vẽ chính các mảnh nêm này (cel + viền), văng ra theo tia, to văng chậm nhỏ văng xa.

## 2. Luật hình theo hướng game
- **Hướng cute / casual**: khối tròn mềm là chính, nhọn là điểm nhấn (đầu tia, gai sao, mũi vệt); không răng cưa dày, không nét run.
- **Hướng mực / dark**: cel 3–4 bậc + viền mực cùng họ cho vật rắn; nước / ánh sáng mềm trong không viền; nổ răng cưa răng nhọn không đều 5–9 răng.
- **Đọc ở 40–110 px**: 1 hình chính rõ silhouette + ≤ 2 chi tiết phụ; chi tiết < ~4 px ở cỡ trận → bỏ.
- **Motif từ nhân vật** (món, vũ khí, phụ kiện, họa tiết, con vật nhỏ) lặp suốt chiêu, kể cả mảnh vỡ.
- **Tông**: 3–4 bậc phẳng (sâu · thân · sáng · lõi trắng), ranh cứng; bóng ngả lạnh nhẹ. Không gradient airbrush trong thân (gradient chỉ ở quầng).
- **Viền** theo chất liệu (aesthetic §D).
- **Texture FX ít màu, ít chi tiết**: nước / khói / lửa = 2 tông phẳng + 1 lõi trắng, ≤ 6–8 hạt rời 3 cỡ, không bóng gloss / bọt li ti.

## 3. Vẽ bằng code (nguồn ưu tiên — rẻ, sửa được, không dính IP)
- Pillow / numpy, canvas chuẩn hoá [-1, 1], vẽ siêu mẫu (SS) rồi thu; `solid_mask`, `dilate` = viền tròn. Python ghi file dự án giữ đúng kiểu
  xuống dòng của repo (`scripts/crlf.py`). Bộ vẽ flipbook sẵn có của EZG: `.claude/skills/game-vfx/scripts/fxpaint.py`, `vfx_recipes.py`.
- Hoặc vẽ mask bằng code trong C# (`Texture2D` sinh lúc chạy) rồi chạy shader — cách làm vòng, lưỡi nước, lửa đáy tròn.
- Công thức hình từ §1:
  - Nét thon: polygon theo đường giữa, bề rộng `w(s) = w0 * (1 - s) ** p` (p 0,6–1,2); đầu tròn, đuôi nhọn.
  - Toả có hướng: góc tia `2π·i/n + jitter(±0,35·2π/n)`; dài `L·choice([1, 0.7, 0.45])` không lặp liền; khoảng cách so le.
  - Cỡ nhỏ-vừa-lớn: tập {0,35; 0,6; 1,0} theo tỉ lệ 4 : 2 : 1, xáo trộn, không để 2 cỡ to cạnh nhau.
  - Ụ khói / mây: 3–5 đĩa SDF gộp mềm (`smin`), 1 to lệch + vừa + nhỏ; khoét 1–2 khía (hình âm); xoay lệch.
  - Vết nứt: lưới vòng + tia (ẩn) → bước dọc tia lệch nhỏ, rẽ ngang thì bám vòng; nét thon từ tâm ra; chừa khe → mảnh đất nêm đọc ra.
  - Mép alpha cho viền shader: mặt nạ cứng → `GaussianBlur(3–5 px)` alpha → dải gradient 6–10 px.
- Flipbook: 8–16 khung cho one-shot ≤ 0,6 s, ≥ 25 fps cho FX dài; khung cuối đã tan, hoặc để shader DISSOLVE lo pha tan (ít khung, mượt hơn).
- Tên `FX_TX_<Tên>_<cột>x<hàng>.png`; sheet ≤ 1024 px; nén ASTC trên Android.
- **Mảnh vỡ từ sprite**: không cắt 4 góc chữ nhật. 4 đường nứt toả từ tâm lệch, gãy khúc dài–ngắn so le, thử nhiều bộ chọn bộ mảnh cân nhất;
  mép cắt viền mực cùng màu viền art (~0,7 viền ngoài) + dải ruột màu theo vật (bảng màu ruột theo món).

## 4. Nguồn ngoài code
### img-gen `generate_images` (hình khó vẽ code: đạo cụ, món cách điệu, biểu tượng)
- Kiểm `list_capabilities` trước. Nền trong: model hỗ trợ `background: transparent` (quality ≤ medium); `quantity 2`, chọn bản rõ luật hơn.
- Ảnh style: CHỈ art của chính game (sprite nhân vật, vật, 1 sheet FX đã duyệt) — `upload_reference_image`; không đính ảnh game khác, không
  đính ảnh VFX Library làm style.
- Khuôn prompt (tiếng Anh, tả bằng nguyên tắc, không tên game): `2D game VFX sprite of <vật>, <cute casual | dark ink> mobile style, flat cel
  shading with <2-3> hard tone steps, <thick dark outline | no outline, hard clean edges>, bold simple silhouette readable at 64 px, <hex chính>,
  white hot core, isolated on transparent background, no text, no gradient airbrush, no realistic texture` + luật §1 bằng lời ("thick-to-thin
  tapering", "asymmetric clusters of small, medium and large shapes", "radiating from the impact point", "one designed negative-space notch").
- Hậu kỳ: alpha < 16 → 0, cắt sát + lề 6 px, cạnh dài ~384; chuyển xám tô màu được khi cần nhiều màu hệ. **Ảnh gen chỉ là nguyên liệu** —
  luôn chạy bằng shader + motion (aesthetic §N2).

### 4b. img-gen → hydra → shader (cấp cao / đòn kết — hỏi dev trước theo style pack)
1. **Khung đầu img-gen theo luật texture** viết thành lời: "only 2 flat tones (<thân hex>, <đậm hex> one shadow band on one side) plus one white
   core streak · NO outline, no gradients, no glossy highlights, no bubbles, no small details · thick-to-thin · straight section meeting a curve ·
   clearly asymmetric · 3 lobes big / medium / small · one designed negative-space notch · exactly 6 droplets in 3 sizes at staggered spacing ·
   bold silhouette readable at 48 px · base at bottom center".
2. **hydra** (`generate_sprite`, `sprite-vfx`): **36 khung**, ~3 s, `loop false`; gen **3–4 bản** (2 khung đầu × 2 motion prompt) rồi chọn — 16 khung
   = nhảy cóc, khựng. Motion prompt: "smooth continuous … evenly paced with no pauses and no held frames", nói rõ pha, "keep exactly the same simple
   flat style … no new small details", camera cố định, đáy neo giữa. **Chọn bằng đo** chênh alpha khung kề: bỏ bản có chuỗi ≈ 0 (khựng) hay vọt
   > 10 % (nhảy); cắt trước khung khói xám hỏng (hay ở 4–8 khung cuối).
3. **Đóng sheet**: `scripts/hydra_pack.py <sheet> <ra.png> --grid 6x6 --frames 1-24 --pal <đậm>,<thân>,<trắng> [--edgefade 0.18]` — ép màu theo
   **màu gần nhất** + median (không theo ngưỡng sáng → loang lổ), xoá đốm bóng nhỏ, hộp chung (giữ đáy), cạnh ≤ 256; `--edgefade` khi vật bay ra
   khỏi khung (hydra cắt thẳng ở mép canvas).
4. **Chạy bằng shader + motion**: CelParticle REVEAL (mọc từ đáy 15 % đời) + DISTORT (nước 0,02) + DISSOLVE (từ 70 % đời, thay khung tan của hydra) +
   nảy giãn transform (dọc 0,55 → 1,12 OutBack, ngang ngược lại), pivot đáy giữa; nước thêm WATER (thân trong, mép đặc bắt sáng).
5. Hydra chỉ là 1 lớp chính của khoảnh khắc lớn, kết hợp lớp vẽ code của nhân vật (sao, tia, vòng, sóng sàn).

### VFX Library `search_vfx` / `get_vfx`
- Tìm theo `element`, `function` (impact, explosion, smoke, splash, ring, spark, trail, crack…), `shape`, tag `style:cel`, `dissolve:*`, `glow:*`,
  `anchor:ground`, `detail ≤ 3`.
- **Mỗi lần dùng: tải thumb / preview, gửi dev (`SendUserFile`), hỏi có dùng không — chờ trả lời.** Phần lớn item là asset game thương mại →
  không bao giờ ghi `fileName` / `metaSource` / tên hãng vào repo; chỉ ghi id.
- Tốt nhất làm **tham khảo hình + nhịp**; dùng thẳng thì ép về style game: `scripts/lib_flat.py <png> <cột> <hàng> <số khung> <ra> <cột ra> <hàng ra>
  <px> 0.2 0.85 --pal <đậm>,<thân>,<trắng>` (kênh min, làm mượt trước khi phân tông, xoá mảng vụn) rồi chạy như §4b bước 4.
- Đã thử cho nước nổ: thư viện ép màu · hydra · vẽ code → dev chọn **vẽ code** (recipes §8).

## 5. Checklist texture (một câu "không" là phải sửa)
1. Có dày – mảnh (đầu to đuôi nhọn)?
2. Dài – vừa – ngắn xen kẽ, không hai nhánh dài bằng nhau cạnh nhau?
3. Đoạn thẳng gặp đoạn cong ở chỗ đổi hướng?
4. Bất đối xứng rõ (không "gần đối xứng")?
5. 3 cỡ nhỏ – vừa – lớn trong cụm hạt / mảnh?
6. Mọi tia / mảnh / nứt toả từ đúng điểm chạm?
7. Khoảng cách so le?
8. Hình âm (khe, lỗ) được thiết kế và đọc ra?
9. Thu về 40–64 px trên nền sáng nhất + tối nhất của game vẫn đọc ra?
10. Tông 3–4 bậc phẳng, ranh cứng, không airbrush trong thân?
11. Viền đúng chất liệu? Mép alpha đủ gradient nếu dùng viền shader?
12. Màu không lẫn màu quái (FX phe mình) / đỏ-cam cảnh báo dành cho địch?
13. Khung cuối flipbook đã tan? Không chạm mép khung?
14. Nguồn: code / img-gen (ref chỉ art của mình) / hydra / thư viện (đã hỏi dev, chỉ ghi id)?
