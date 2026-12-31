---
name: vfx-glow-anatomy
description: >-
  Complete anatomy, know-how, presets, 10-point QA checklist, and unified 1-draw-call
  Unity shader (`FX_SH_GlowRadiant.shader`) for Soft Gradient, Hard-Edge Gradient,
  and Hybrid radiant VFX glows (back & front sandwich). Use whenever building, tuning,
  or reviewing glow effects on item icons/cards, shop pack banners, drops on floor /
  loot pickups, gacha/chest reveals, world objects/auras, or CTA buttons across any
  mobile game repo.
---

# VFX Glow Anatomy — Soft · Hard-Edge · Hybrid

Chuẩn anatomy và know-how làm VFX glow dùng chung cho mọi repo game mobile (Unity UI Canvas + 2D/2.5D/3D World; phần anatomy & toán học áp dụng được cho mọi engine).

Mục tiêu: thay thế "đĩa tròn mờ additive cháy trắng" và "chong chóng đều xoay nhức mắt" bằng **hệ thống glow 5 lớp kẹp Back → Object → Front** giữ màu đẹp trên cả nền tối lẫn nền sáng, đọc sắc nét trên màn điện thoại nhỏ, và gộp gọn **1 draw call** cho mobile.

- **Shader dùng chung:** `templates/shaders/FX_SH_GlowRadiant.shader` (`VfxCore/FX/GlowRadiant`, Built-in RP + Unity UI `RectMask2D`/Stencil + Sprite/World, PMA 1 pass, 8-bit dither, `_FxCaptureTime`).
- **Bộ thông số preset & bảng màu sẵn:** `references/presets-and-math.md`.
- **Bảng ảnh mẫu duyệt chuẩn (`.webp`):** `assets/G1_soft_anatomy.webp` (Soft 5 lớp & M1–M4) · `assets/G4_hard_edge_anatomy.webp` (Hard-Edge `H1`/`H2`/`H4`/`HC3` & HB1–HB3).

---

## 1. Hai họ Glow chính + Họ Lai

Chọn họ glow theo art direction của game:

| Họ Glow | Ngôn ngữ cạnh & gradient | Phù hợp với |
|---|---|---|
| **Họ 1 — Soft Gradient Glow** (`_MODE_SOFT`) | Mềm mịn cả trục góc lẫn trục bán kính; falloff inverse-square + 2 tầng tia bất đều counter-drift chậm | RPG, Fantasy, Atmospheric, UI tối/sang, Shop Banner |
| **Họ 2 — Hard-Edge Gradient Glow** (`_MODE_HARDRAYS` · `_MODE_CELSTEPPED` · `_MODE_LOOTBEAM`) | **Mép cạnh sắc nét (anti-aliased)** nhưng **bên trong vẫn có gradient sáng & alpha tan mượt về 0**: `H1` Tia nêm cạnh sắc + gradient dọc · `H2` Quầng cel 2–3 bậc có gradient lòng · `HC3` Cột loot drop cạnh sắc tan 2 đầu + vòng sàn sắc | Casual, Cartoon, Cel-shaded, Arcade, đọc rõ ở kích thước nhỏ |
| **Họ Lai — Hybrid** (`_MODE_HYBRID`) | **Soft Radial Halo** (nối khối) + **Hard-Edge Uneven Gradient Rays** (đọc sắc ở 48–64 px) + **Front Light Wrap** + **Sao 4 cánh sắc cạnh** | Công thức đa dụng vừa sang vừa sắc nét trên mobile |

### Các kiểu BỊ LOẠI (cấm dùng làm preset)
- **Luồng sọc chéo song song (slanted diagonal stripe bars):** thanh sọc thẳng chạy chéo qua banner/object làm rối bố cục và lệch hướng tâm.
- **Quầng cel tròn bậc cứng nhồi vào ô item vuông nhỏ:** gây nặng và cứng khi bị bó trong khung slot chật (`H2` chỉ dùng cho huy hiệu/reveal có khoảng thở).
- **Chong chóng tia đều xoay nhanh:** chia quạt đều tăm tắp, xoay gắt, không có quầng nối.

---

## 2. Anatomy 5 lớp Sandwich (Back → Object → Front)

| Tầng | Tên lớp | Vị trí | Nhiệm vụ cốt lõi |
|---|---|---|---|
| **L1** | **Back Contrast Backing** | Sau object | Đế alpha-blend / PMA cùng hue (sẫm 1 bậc, **không đen thuần**), rộng `~1.1–1.3×` halo. Bắt buộc trên nền sáng (sàn sáng, UI sáng, banner sáng) để glow không bị mất màu hay bệt vàng chanh/trắng xoá. |
| **L2** | **Radial Halo** *(Soft hoặc Cel Stepped)* | Sau object | Quầng chính dùng falloff phi tuyến (`1 / (1 + k·r²)` × outer fade về `0` trước `r = 0.96`), đi qua color ramp 3 bậc dịch hue tạo chiều sâu. |
| **L3** | **Radiant Rays** *(Soft hoặc Hard-Edge)* | Sau object | Tia toả tuân 9 luật tương phản hình: **dày–mảnh bất đều, dài–vừa–ngắn xen kẽ, khoảng cách so le**, 2 tầng counter-drift chậm (`3–10°/s`), **fade mềm cả tâm lẫn ngọn**. |
| **L4** | **Hugged Rim / Core Bloom** | Sát silhouette | Quầng/viền ôm đúng silhouette object (hoặc fresnel rim 3D) để vật trông như *tự phát sáng*, không phải dán sticker lên bóng đèn tròn. |
| **L5** | **Front Light Wrap Veil** *(+ Motes / Glint)* | **TRƯỚC** object | Phủ cực mềm alpha thấp (**8–22%**, ưu tiên mạnh ở mép ngoài vật, dịu ở tâm để giữ chi tiết sắc nét) + 2–6 đốm bụi sáng / sao 4 cánh 3 cỡ S/M/L. Tạo cảm giác ánh sáng từ sau tràn bọc qua mép vật. **Luôn nhường chữ, giá tiền, số lượng.** |

---

## 3. Toán học & Cảm quan ánh sáng

### 3.1. Falloff phi tuyến + chạm 0 trước mép
- **Cấm Linear (`1 - r`):** đục như sương mù, thiếu điểm nhấn lõi, hay lộ cạnh vuông.
- **Chuẩn:**
  ```hlsl
  half invSq = 1.0 / (1.0 + _HaloK * r * r);               // _HaloK = 6.5..11.0
  half edge  = pow(1.0 - smoothstep(0.45, 0.96, r), 1.85); // strict 0 trước r=0.96
  half halo  = saturate(invSq * edge);
  ```

### 3.2. Color Ramp 3 bậc có dịch Hue (không tint 1 màu phẳng)
- **`_ColDeep` (L1 Backing):** tông sâu bão hoà của cùng họ (pha ~25% về `_ColOuter` để không bết đen).
- **`_ColOuter` (Rìa):** dịch nhẹ hue sang tông sâu/lạnh hơn 1 bậc (vàng → cam hổ phách; xanh ngọc → lam đậm; tím hồng → tím chàm).
- **`_ColMid` (Thân):** đúng màu vật / màu rarity bão hoà cao.
- **`_ColCore` (Lõi ≤ 25% bán kính):** kem/trắng ấm (không để lõi phình 80% làm cháy trắng mất màu rarity).

### 3.3. Blend Mode theo nền & Chống Banding
- **Nền tối:** Premultiplied Alpha (`Blend One OneMinusSrcAlpha`) hoặc Additive (`One One`).
- **Nền sáng / UI sáng / Sàn pastel:** **bắt buộc PMA / Dual-Layer (L1 Alpha Backing + L2/L3 Glow)**. Cấm Additive đứng một mình (bị trắng bệt/vàng chanh) và cấm Straight Alpha chưa premultiply (viền xám bẩn khi lọc bilinear).
- **Chống Banding 8-bit mobile:** render Linear Color Space + tính procedural trong shader (0 artifact nén ASTC/ETC2) + cộng **screen-space dither `±0.5/255`**.

---

## 4. Luật thiết kế Radiant Rays (Soft & Hard-Edge)

1. **Dày–mảnh & Khoảng cách so le:**
   - *Soft:* bóp méo góc cực `a = theta + 0.36*sin(2*theta) + 0.22*sin(5*theta)` + ghép đa sóng hài; cấm `sin(N*theta)` đều tăm tắp.
   - *Hard-Edge:* 8–10 nêm tia có góc, bề rộng (`4°–13°`) và chiều dài (`0.65–0.96`) khác nhau rõ rệt; cạnh bên anti-aliased bằng `smoothstep(hw - aa, hw + aa, da)`.
2. **Gradient dọc bắt buộc (kể cả Hard-Edge):** cạnh bên sắc nhưng **dọc chiều dài tia vẫn tan mượt về 0** (`pow(1 - smoothstep(0.10, rLen, r), 1.45)`) — cấm cắt cụt tròn cứng như giấy dán.
3. **Fade 2 đầu (Inner + Outer):** dịu gần tâm (`smoothstep(0.05, 0.20, r)`) để không tụ cục trắng gắt, chạm 0 trước `r = 0.96`.
4. **Ambient Halo nối khối:** Hard-Edge Rays luôn kèm Soft Halo nhẹ phía sau (`50–85%`) để các tia liền khối.
5. **Counter-Drift cực chậm:** 2 tầng tia lệch góc xoay ngược chiều `3–10°/s` (`0.05–0.17 rad/s`) hoặc thở tĩnh — cấm xoay nhanh.
6. **Không vệt nối `±180°`:** dùng khoảng cách góc tuần hoàn `abs(atan2(sin(a - b), cos(a - b)))`.

---

## 5. Catalog 6 Context Preset (dùng ngay cho mọi game)

| # | Context | Họ khuyên dùng | Cấu hình lớp | Quy tắc bắt buộc |
|---|---|---|---|---|
| **C1** | **Item Icon / Inventory Slot** | Soft hoặc Hybrid | Back: L1 + L2 ôm khung + L3 mờ (từ Rare+) · Front: L5 veil `8–12%` + rim thở êm | Chữ/số (`x12`, level) luôn nằm tầng trên cùng; không spam hạt trong lưới nhiều ô; không dùng `H2` cel cứng trong ô nhỏ |
| **C2** | **Shop Pack / Offer Banner** | Soft hoặc Hybrid | Back: Elliptical glow (`_Layout.x = W/H`) lệch tâm sau hero art + 2 tầng ray chậm · Front: light wrap mép art + 1 sheen quét | Mask gọn theo bo góc card; giữ sạch vùng tiêu đề/giá/nút mua; **cấm sọc chéo song song** |
| **C3** | **Drop on Floor / Loot Pickup** | Soft (`C3`) hoặc Hard Beam (`HC3`) | Ground Pool elip đúng góc 2.5D (hoặc vòng cel + lòng gradient) + Vertical Pillar (`_MODE_LOOTBEAM`) + Front veil + rising motes | Pillar **fade mềm cả đáy lẫn đỉnh** (không cắt ngang sàn); sàn sáng bắt buộc bật L1 backing đậm |
| **C4** | **Ceremony / Gacha Reveal** | Soft, Hard (`H1`) hoặc Hybrid (`H4`) | Full L1–L5 + 2 tầng ray counter-drift + sao 4 cánh / motes | 3 pha: **Build-up** nén (`0.25–0.4s`) → **Ignition Pop** có backing (`≤ 0.15s`, không cháy trắng) → **Sustain** thở êm |
| **C5** | **World Object / Aura / Shrine** | Soft hoặc Hybrid | Kẹp Back Halo + Object + Front Light Wrap + motes nhẹ | Ép `sortingOrder` rõ (`Back < Object < Front`), tắt `ZWrite`; 3D thêm soft depth fade tránh cắt sàn/tường |
| **C6** | **CTA Button / Badge** | Soft Ambient | Outer ambient bleed elip ôm sát biên nút + inner rim + 1 diagonal sheen (`~3s`) | Tối đa **1 CTA sheen/màn hình**; mask sheen theo đúng bo góc nút; tắt khi disable / Reduced Motion |

*(Thông số shader + bảng màu từng preset & 5 bậc Rarity `Common → Legendary`: xem `references/presets-and-math.md`.)*

---

## 6. Nhịp Motion & Kỹ thuật Mobile (Unity UI + 2D/2.5D/3D)

- **Breathing:** sin chu kỳ `2.4–4.0 s`, scale `±4–8%`, alpha `±8–15%`, lệch pha Back vs Front `~1 rad`.
- **Spawn / Despawn:** nở `easeOut` `0.18–0.30 s`, tắt `easeIn` `0.20–0.35 s`. Reduced Motion giữ Back Halo tĩnh + Front Veil nhẹ.
- **1 Draw Call cho L1+L2+L3:** dùng `FX_SH_GlowRadiant.shader` (PMA `One OneMinusSrcAlpha`) thay vì xếp 4 `Image`/`ParticleSystem` chồng nhau gây nổ fill-rate mobile.
- **Tight Mesh & Overdraw:** dùng quad bát giác (tiết kiệm ~21% pixel rỗng 4 góc) cho glow diện lớn; tối đa 2 lớp glow diện rộng chồng nhau trên UI.
- **Unity UI Hygiene:**
  - Nới `RectTransform` đủ chứa `r = 1.0` để `RectMask2D` không chém vuông rìa sáng (trừ card cố ý mask bo góc như `C2`).
  - `CanvasGroup.alpha` nhân đúng PMA (cả RGB lẫn Alpha) để fade popup không đen viền.
  - Hỗ trợ global `_FxCaptureTime` để không đóng băng khi chụp offline qua `Camera.Render()`.

---

## 7. Checklist 10 câu (1 câu "Không" = sửa)

1. Alpha chạm `0` tuyệt đối trước mép quad/rect/mask (không lộ cạnh cắt vuông)?
2. Falloff phi tuyến mượt (không linear đục) và có dither chống banding 8-bit?
3. Trên nền sáng thật của game/UI vẫn giữ đúng màu rarity (có L1 backing / PMA, không trắng bệt hay vàng chanh)?
4. Lõi sáng gọn (`≤ 25%`) và ramp dịch 3 hue (không cháy trắng toàn khối)?
5. Radiant rays dày–mảnh, dài–ngắn, khe so le, fade tâm + ngọn (không chong chóng đều xoay nhanh, không sọc chéo song song, không cắt cụt phẳng)?
6. Có Front Light Wrap cạnh-nặng (`8–22%`) hoà mép mà vẫn giữ sắc nét tâm vật?
7. Chữ, giá tiền, số lượng (`x99`, `$4.99`) đọc sắc nét 100%, không bị glow nuốt?
8. Banner ngang có fix aspect (`_Layout.x = W/H`) và Drop on Floor đúng góc 2.5D + fade đáy/đỉnh cột?
9. Nhịp thở / drift / xuất hiện / tan mượt và phân tầng rõ theo Rarity?
10. L1+L2+L3 gộp gọn 1 shader/pass, không chồng 4–5 quad lớn gây nổ overdraw mobile?
