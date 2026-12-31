# Glow Presets, Rarity Ladder & Unity Setup (`FX_SH_GlowRadiant.shader`)

Bảng thông số mặc định để khởi tạo nhanh cho mọi project Unity (Built-in RP, UI Canvas + SpriteRenderer / Quad). Đổi tiền tố shader `VfxCore/FX/GlowRadiant` sang `<Game>/FX/GlowRadiant` khi copy vào project nếu cần.

---

## 1. Bậc thang 5 cấp Rarity (Intensity Ladder)

Tăng cấp bằng **mở lớp + nới bán kính + thêm Front Wrap & Motes** — tuyệt đối không tăng alpha gây cháy trắng:

| Tier | Lớp bật | Bán kính | `_BackingStr` | `_HaloStr` | `_RayStr` / `_RayLayers` | Front Veil (L5) | Motes / Glint |
|---|---|---|---|---|---|---|---|
| **R1 Common** | L1 + L2 nhẹ | `1.1–1.3×` | `0.45` | `0.55` | `0.00` / `0` | Tắt / `0.05` | 0 |
| **R2 Uncommon** | L1 + L2 + L4 | `1.3–1.5×` | `0.55` | `0.72` | `0.00` / `0` | `0.08–0.10` | 0 |
| **R3 Rare** | L1 + L2 + L3(1) + L4 + L5 | `1.5–1.8×` | `0.62` | `0.85` | `0.50` / `1` | `0.10–0.12` | 2 hạt nhỏ |
| **R4 Epic** | Full L1–L5 | `1.8–2.2×` | `0.68` | `0.98` | `0.75` / `2` | `0.14–0.18` | 4 hạt S/M |
| **R5 Legendary** | Full L1–L5 + Rim Pulse | `2.2–2.8×` | `0.75` | `1.15` | `0.92` / `2` | `0.18–0.22` | 5–7 hạt S/M/L |

---

## 2. Bảng màu 4-Stop mẫu (Hue-Shifted Ramp — không tint 1 màu)

| Rarity / Hệ | `_ColDeep` (L1 Backing) | `_ColOuter` (Rìa dịch hue) | `_ColMid` (Thân) | `_ColCore` (Lõi ấm) |
|---|---|---|---|---|
| **Common / Steel** | `#2E3B4E` | `#7A92B5` | `#C4D9F2` | `#F4F8FF` |
| **Uncommon / Emerald** | `#0B3B1E` | `#199E54` | `#52F28D` | `#E8FFF0` |
| **Rare / Sapphire** | `#06457A` | `#0D7BFF` | `#3BE4FF` | `#E8FFFF` |
| **Epic / Violet** | `#4F128A` | `#7C2AE8` | `#D96BFF` | `#FCEBFF` |
| **Legendary / Gold** | `#8A3B04` | `#E86A10` | `#FFC83D` | `#FFF7D6` |
| **Mythic / Crimson** | `#6B0A1A` | `#D91E36` | `#FF6B4A` | `#FFF0DC` |

---

## 3. Preset thông số cho từng Context (`FX_SH_GlowRadiant.shader`)

| Context | `_Mode` | `_HaloK` | `_Motion` `(s1, s2, bHz, bAmp)` | `_Layout` `(aspect, cx, cy, beamCrisp)` | Ghi chú triển khai |
|---|---|---|---|---|---|
| **C1 Item Slot** | `Soft` hoặc `Hybrid` | `9.5` | `(0.06, -0.04, 0.28, 0.04)` | `(1, 0, 0, 0)` | `_RayLayers = 0` cho R1–R2, `1` cho R3+, chữ/số đặt layer cao hơn Front Wrap |
| **C2 Shop Banner** | `Soft` hoặc `Hybrid` | `6.8` | `(0.10, -0.06, 0.30, 0.05)` | `(W/H, -0.18, 0, 0)` | Đặt bên trong `Mask` bo góc card; tâm lệch về phía hero art để vùng giá/CTA sạch 100% |
| **C3 Drop Floor (Soft)** | Ground: `Soft` · Pillar: `LootBeam` | `5.0` | `(0, 0, 0.33, 0.05)` | Pillar: `(1, 0, 0, 0)` | Ground pool xoay theo mặt sân 2.5D; trên sàn sáng đẩy `_BackingStr = 0.78–0.86` |
| **HC3 Drop Floor (Hard)** | Ground: `CelStepped` · Pillar: `LootBeam` | `6.0` | `(0, 0, 0.33, 0.05)` | Pillar: `(1, 0, 0, 1)` | `_Layout.w = 1` bật cột cạnh sắc + gradient tan mượt 2 đầu; bắt buộc backing trên sàn sáng |
| **C4 Ceremony Reveal** | `Soft` / `HardRays` / `Hybrid` | `8.0` | `(0.14, -0.09, 0.35, 0.07)` | `(1, 0, 0, 0)` | Animate `_HaloStr` & scale qua 3 pha: Build-up → Ignition Pop (`_BackingStr = 0.85`) → Sustain |
| **C5 World Object** | `Soft` hoặc `Hybrid` | `8.5` | `(0.10, -0.07, 0.32, 0.06)` | `(1, 0, 0, 0)` | 2 renderer rõ `sortingOrder`: Back (`order - 1`) + Front (`_Mode = FrontWrap`, `order + 1`, `_HaloStr = 0.18`) |
| **C6 CTA Button** | `Soft` (outer bleed) | `4.8` | `(0, 0, 0.33, 0.06)` | `(btnW/btnH, 0, 0, 0)` | `_RayLayers = 0`, `_BackingStr = 0.25`; kèm 1 sheen mask đúng bo góc nút (max 1 CTA/màn) |

---

## 4. Quy tắc dựng Material bằng C# trong Unity

1. **Bật cả Keyword lẫn Float** khi tạo material bằng code (tránh Unity Inspector tắt keyword khi mở):
   ```csharp
   mat.SetFloat("_Mode", 2f); // 0=Soft, 1=HardRays, 2=Hybrid, 3=CelStepped, 4=FrontWrap, 5=LootBeam
   mat.EnableKeyword("_MODE_HYBRID");
   ```
2. **Giữ shader trong build:** shader tạo material lúc chạy (`new Material(Shader.Find(...))`) phải được tham chiếu bởi ít nhất 1 material asset hoặc đưa vào `GraphicsSettings > Always Included Shaders`.
3. **Offline capture không đóng băng thời gian:** khi gọi `Camera.Render()` thủ công để chụp proof `.webp`, đẩy `Shader.SetGlobalFloat("_FxCaptureTime", elapsed)` mỗi khung và reset về `0f` trong `finally`.
4. **Dùng `MaterialPropertyBlock`** cho SpriteRenderer/MeshRenderer (vài đối tượng lớn) hoặc share chung 1 Material theo mỗi Rarity tier trên UI `Image` để giữ nguyên Canvas batching.
