# Sổ tay shader VFX — gộp hướng mực + hướng cel cute, Built-in RP

Shader mẫu ở `templates/shaders/` (đều chạy trong game thật, compile 0 lỗi; **chưa thử hết trên máy thật GLES3 / Vulkan / Metal** — thử
trước khi ship lớp đầu tiên). Tên đang là `VfxCore/FX/*`: chép sang project mới thì đổi tiền tố (`<Game>/FX/*`) và đổi theo mọi chỗ `Shader.Find`.

## 1. Chọn shader
| Cần | Shader mẫu | Ghi chú |
|---|---|---|
| Quầng mềm, loé, cộng sáng, khói mềm, ramp texture | shader chung của project (EZG: `EZG/VFX/Particle`, material `_mat_ab` / `_mat_add`) | không sửa shader của module |
| Mảng cel 4 tông theo màu hệ, viền sticker vật rắn, cắt cứng (nước / lửa cel), tan cel có mép màu, REVEAL / DISTORT / WATER cho texture gen | `FX_SH_CelParticle` | chạy được trên ParticleSystem (vertex stream) lẫn SpriteRenderer (MPB) |
| Làm SỐNG một hình vẽ đúng tính chất (liềm, giáo, lưỡi lửa, mật, gió, tia, khói): RAMP · FLOW · DISTORT · APPEAR (quét hiện theo hướng, đuôi rút) · STREAK (sọc chạy ngược hướng đầu) · ERODE (tan chạy ngược, 0 sợi xé / 1 vết cắn tròn cho lửa) · DISSOLVE | `FX_SH_Shape` | đại chiêu; lửa đảo dấu cuộn để đi LÊN |
| Vòng toả nhiều kiểu: HEAL · WATER · SHOCK · SPIRAL | `FX_SH_Ring` | bán kính / dày / ngưỡng tan qua MPB mỗi khung |
| Khối nước chạy (sóng, vòm nước): caustic lưới tế bào, viền fresnel giả, đáy đậm, dải bọt mép trước | `FX_SH_Water` | mask vòm mềm vẽ code |
| Thủ tục khi texture không ra chất liệu: RING · SWIRL · FLOW · BEAM · BLOB · FIRE | `FX_SH_Proc` | BLOB chỉ làm lõi nổ ngắn đời (đứng lâu trông như đá / giấy vò); BEAM / FIRE trơn bị chê "như giun / ống" — dùng Shape trên hình vẽ |
| Hướng mực một-quad-mỗi-lớp (hình vẽ hoàn toàn trong shader) | khung §3 | game nền tối |

Không viết shader mới khi các shader trên làm được bằng tham số. Mỗi material mới = một lần đổi state; ít material, màu đi qua màu hạt / MPB.

## 2. Đưa shader vào project
1. Chép vào thư mục shader của game, giữ kiểu xuống dòng của repo (`scripts/crlf.py`).
2. Refresh → chờ compile → `ShaderUtil.GetShaderMessages(Shader.Find("<tên>"))` = 0.
3. Shader chỉ vào build khi có material tham chiếu (trong prefab / Resources) hoặc nằm trong Always Included — shader tạo material lúc chạy
   (`new Material(Shader.Find(...))`) phải có tham chiếu cứng, không thì build không có shader (khung hồng / xanh).
4. Lần đầu dùng lúc chạy: tắt biên dịch bất đồng bộ khi quay (`ShaderUtil.allowAsyncCompilation = false`) + làm ấm material trước, không thì
   khung xanh lơ lúc shader đang biên dịch.

## 3. Khung shader một-quad-mỗi-lớp
```hlsl
// <HỆ> cho chiêu <Tên> — <Nhân vật> (dev dd/mm: "<câu gốc>"; chốt "<bản>"). MỘT quad mỗi lớp, tuổi hạt ở uv.z, StableRandom.x ở uv.w.
Shader "<Game>/VFX/<Hệ>"
{
    Properties
    {
        [KeywordEnum(A, B, C)] _Shape ("Shape", Float) = 0      // thứ tự = mảng tên hình trong builder
        _ColDeep ("Deep", Color) = (…)  …  _Bright ("Brightness", Range(0.3,3)) = 1   _Alpha (…) = 1   _Additive (…) = 0
    }
    SubShader
    {
        Tags { "Queue"="Transparent" "IgnoreProjector"="True" "RenderType"="Transparent" "PreviewType"="Plane" }
        Blend One OneMinusSrcAlpha   Cull Off   ZWrite Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #pragma shader_feature_local _SHAPE_A _SHAPE_B _SHAPE_C
            …
            half4 frag (v2f i) : SV_Target
            {
                float t = saturate(i.uv.z); float rnd = i.uv.w; float2 p = i.uv.xy * 2 - 1;
                half4 c = /* shapeX(p, t, rnd) theo keyword */;
                c.rgb *= i.color.rgb * _Bright * i.color.a;
                c.a = saturate(c.a * i.color.a * (1 - _Additive));   // premultiplied: _Additive 1 = lớp cộng (alpha 0)
                return c;
            }
            ENDCG
        }
    }
}
```
Lớp glow = cùng material dáng + `_Additive 1`, `_Alpha` 0,3–0,7. Lớp đế alpha + lớp cộng **cùng shader**, khác mỗi `_Additive`.

## 4. Khối dựng sẵn
- **Noise mượt 2 tầng**: `pnoise(p) = vnoise(p)*0.65 + vnoise(p*1.97 + 5.3)*0.35` — ô to là chính, không "giấy ráp".
- **Tuổi**: `lifeFrom(t, from) = saturate((t - from) / (1 - from))`. Nở `1 - pow(1 - saturate(t/_Appear), 3)`; bật easeOutBack.
- **Bậc cứng khử răng cưa**: `cstep(edge, x) = smoothstep(edge - aa, edge + aa, x)`, `aa = fwidth(x)` (cần target 3.0). 1 px quad: `pw = length(fwidth(p))`.
- **Viền từ alpha**: `outer = cstep(band.x, a)`, `inner = cstep(band.y, a)`, `col = lerp(ink, col, inner)`, `a = outer` — texture cần mép alpha mềm 6–10 px.
- **Tan có mép**: `v = lerp(alphaTex, noise, DisShape)` (0 co từ mép · 1 noise); `keep = smoothstep(th - aa, th + aa, v)`; dải `th … th + EdgeW` tô
  `_EdgeCol` (vật có viền: màu viền; chất liệu màu: tông đậm của chất liệu, không trắng). Hướng tan: đuôi trước `v = n*0.45 + s*0.55`; tâm trước
  `v = n*0.4 + r/R*0.6`; đỉnh trước `v = n*0.45 + (1-y)*0.55`.
- **Tan chạy ngược (erosion cuộn về đuôi)**: toạ độ noise trượt theo `−hướng đầu × tốc × giây`, ngưỡng tăng dần về đuôi → thân xé thành mảnh tủa
  về sau. Lửa: đảo dấu để cuộn LÊN; kiểu vết cắn tròn (ô voronoi tròn) cho lửa, sợi xé cho giáo / liềm. Ô to, ăn ít, không xé vụn li ti mép trắng.
- **Mép quad**: cuối mọi hình `*= 1 - smoothstep(0.96, 1.0, length(p))`.
- **Noise quanh vòng (không vệt nối ±180°)**: lấy mẫu trên vòng tròn `pnoise(dir*K + …)`, `dir = p/|p|`. Chia ô quanh góc: `id = floor(a01*N);
  id -= N*floor((id+0.5)/N)` (N nguyên); không `fwidth` toạ độ có atan2.
- **Vân chạy theo hướng sóng (polar sampling)**: `pnoise(dir * (A + w*B + sec*S))` — S > 0 vân chạy ra, < 0 chạy vào.
- **Luồng thẳng vân chảy**: tần số dọc thấp, ngang cao → vân kéo dài theo dòng; ngắn vệt `*= smoothstep(hx - L, hx - L*0.45, p.x)`.
- **Voronoi mềm (mặt nước)**: `e = d2 - d1`, domain warp nhẹ, ô to, nét mảnh, hiện theo mảng thưa. Caustic sin cuộn lặp lưới → bị bác.
- **Nước mềm (softOut)**: thân alpha thấp + rim sáng theo khoảng cách mép + pha trắng ở lõi; không viền mực. Chân cột sau lưng nhân vật fade
  `smoothstep(-0.95, -0.6, p.y)` (không lộ cạnh thẳng dưới chân).
- **Nước trong (WATER của CelParticle)**: độ đục theo tông texture, mép quanh hình đặc lại (so alpha 4 điểm lệch), mép trên-trái bắt sáng, dưới-phải đậm.
- **Fresnel giả / cầu**: vành sáng theo `r/R` 3 bậc + vệt bóng trăng khuyết. **Cel từ SDF dời**: sáng = sdf lệch trên-trái, tối = sdf lệch dưới.
- **Lấp lánh**: ô lưới, ~40 % ô có sao 4 cánh nháy lệch pha `saturate(sin(sec*(7+6h) + h*40)*1.6 - 0.6)`.
- **Khúc xạ nền**: GrabPass **tên riêng** mỗi shader (chung tên thì lớp sau lấy ảnh thiếu lớp trước), vẽ ở tầng sàn, chỉ sống ~1 s (đắt trên mobile).
- **Đế alpha không đen**: màu đế = `lerp(deep, body, 0.5)` (shader vòng) / lùi 40 % về body (sparkle) — deep sẫm của món thành chấm đen trên nền sáng.
- **Thời gian**: ưu tiên tuổi hạt (`uv.z` / `_Age` qua MPB, `sec = t * _Life`). Buộc dùng giây: `#define FX_TIME (_Time.y + _FxCaptureTime)`
  với `_FxCaptureTime` global (không khai trong Properties) — xem §7.
- **Lớp giữ lâu nối hạt** (xoáy, vùng): hình theo thời gian không cộng ngẫu nhiên theo hạt, không thì nhảy hình mỗi lần nối.

## 5. Preset theo chất liệu (CelParticle)
| Chất liệu | Keyword | Số gợi ý |
|---|---|---|
| Vật rắn (mảnh, đá, sao, gai) | CEL + OUTLINE (+ DISSOLVE cuối đời) | Steps (0,3; 0,62; 0,92), OutlineBand (0,12; 0,45), DisFrom 0,7, DisShape 0,4, EdgeCol = viền |
| Lỏng cel (sốt, nước ép) | CEL + `_AlphaCut` 0,4 + DISSOLVE | Steps (0,25; 0,6; 0,88), DisShape 0,7, EdgeCol tông sáng của thân |
| Khói / bụi cel | CEL + `_AlphaCut` 0,35 + DISSOLVE (DisShape 0,2 = co từ mép) | Deep ngả tím xám nhạt, Hot kem |
| Khí mềm, quầng | không CEL, `_AlphaCut` 0 | Alpha 0,3–0,6 |
| Lửa cel | CEL + `_AlphaCut` 0,35 + SCROLL (0; 1,2) + DISSOLVE | cấp cao thêm quầng cộng tròn mềm |
| Ánh sáng / hồi / buff | không CEL hoặc 2 tông, `_Additive` 0,6–1 | **luôn kèm lớp đế alpha đậm bên dưới** |
| Texture gen (img-gen / hydra) | REVEAL + DISTORT + DISSOLVE (+ WATER cho nước) | Reveal 15–22 % đầu đời OutQuad, Distort 0,018–0,025, DisFrom 0,7 |

## 6. Vertex streams + MPB
```csharp
r.SetActiveVertexStreams(new List<ParticleSystemVertexStream> {
    ParticleSystemVertexStream.Position, ParticleSystemVertexStream.Color, ParticleSystemVertexStream.UV,
    ParticleSystemVertexStream.AgePercent, ParticleSystemVertexStream.StableRandomX });   // TEXCOORD0 = (uv, tuổi, ngẫu nhiên)
```
- Thiếu AgePercent → tuổi 0 → dissolve không chạy. Hai shader khác thứ tự stream → không dùng chung renderer.
- SpriteRenderer / FX vẽ code: đặt `_Age`, `_UVRect` (`sp.textureRect / tex.size`), `_Reveal`… mỗi khung qua `MaterialPropertyBlock`. MPB phá
  batching — chỉ cho vài vật to, không cho trăm hạt (hạt nhỏ dùng material chung + màu SpriteRenderer).

## 7. Material bằng code + bẫy
- Bật keyword **và** đặt float của Toggle (`m.EnableKeyword("_CEL_ON"); m.SetFloat("_Cel", 1)`), không thì Inspector tắt keyword khi mở.
- Material tạo lần đầu có thể mất keyword / màu → đọc lại `m.shaderKeywords`, sai thì đặt lại + `SetDirty` + `SaveAssets`; build Lab HAI lần.
- Material chính thức tạo MỘT lần; đổi số → sửa asset VÀ nguồn sinh cho khớp.

| Triệu chứng | Nguyên nhân | Sửa |
|---|---|---|
| Quay tay hình theo thời gian đứng yên | Unity ghi đè `_Time` khi `Camera.Render` trong execute_code | global `_FxCaptureTime` đặt mỗi khung, trả 0 trong `finally`; ưu tiên tuổi hạt. **Đo trước khi gửi** (lỗi này từng làm mất nhiều vòng Lab) |
| Cạnh thẳng / chéo ở mép hình | hình chạm mép quad / khung flipbook | fade tròn 0,96 → 1; texture chừa lề |
| Vệt ngang nửa vòng | noise theo góc không tuần hoàn / modulo GPU sai | lấy mẫu `dir*K`; `i - P*floor((i+0.5)/P)` |
| Vệt / mảng đen ở vòng / sparkle | đế alpha dùng deep gần đen | đế = trộn deep với body |
| Lửa "chạy ngược", trôi xuống | erosion / streak mặc định cuộn về đuôi | đảo dấu; đo `fire_flow.py` |
| "Như nhiều ảnh đè lên nhau" | nhiều tấm chồng có mép riêng | một hình liền chạy shader, hoặc quầng cộng chung phủ trên |
| Dissolve không chạy trên hạt | thiếu AgePercent / sai thứ tự stream | §6 |
| Viền răng cưa, dày mỏng không đều | texture mép alpha cứng | vẽ mép alpha mềm 6–10 px |
| Lớp cộng mất trên nền sáng | nền sáng cộng không đổi được bao nhiêu | thêm đế alpha bão hoà bên dưới |
| Mảnh tan đục lỗ giữa thân trông bẩn | DisShape cao + ô nhỏ | hạ DisShape (co từ mép), ô to |
| "unexpected token" | từ khoá HLSL làm tên biến (`line point triangle sample linear centroid precise shared vector matrix texture sampler`) | đổi tên |
| "redefinition of '_X'" | khai lại uniform đã có trong file include chung | đổi tên uniform |
| Hình không hiện, `shaderKeywords` rỗng | mảng tên hình thiếu shape → `_Shape = -1` → Unity xoá keyword | mảng tên khớp đúng thứ tự KeywordEnum |
| Lớp phủ cả sân chỉ loang ~1 màn | `maxParticleSize` kẹp | nới `maxParticleSize` cho lớp phủ phòng (vd 20) |
| Khung xanh lơ lúc đầu | shader biên dịch bất đồng bộ | `allowAsyncCompilation = false` khi quay + làm ấm |
| File đổi cả trăm dòng khi commit | ghi LF vào repo CRLF | ghi `newline='\r\n'` / `crlf.py` |
| Fill-rate cao trên máy yếu | quad to nhiều lớp alpha thấp phủ sân | trần mobile (game-vfx 6.2 / 6.6), quad vừa khít hình |

## Bẫy C#: `Mathf.SmoothStep` KHÔNG phải smoothstep theo mép
`Mathf.SmoothStep(from, to, t)` của Unity là **nội suy** from → to (t kẹp 0..1), không phải `smoothstep(edge0, edge1, x)` của HLSL.
Viết `disK = k => Mathf.SmoothStep(0.45f, 1f, k)` tưởng "bắt đầu tan từ 45 % đời" nhưng thực ra trả 0,45 ngay khung đầu → lớp sinh ra đã tan / mờ sẵn
một nửa (FX trông mỏng, yếu, tan nhanh suốt 6 vòng Lab trước khi phát hiện). Trong C# dùng hàm riêng:
`static float SS(float a, float b, float x) { x = Mathf.Clamp01((x - a) / (b - a)); return x * x * (3f - 2f * x); }`;
chỉ dùng `Mathf.SmoothStep(0f, 1f, t)` khi đúng là nội suy 0 → 1. Khi FX "yếu / tan sớm" khó hiểu: ghi log giá trị tan / đục theo khung trước khi chỉnh cường độ.

## Bẫy texture vẽ bằng numpy: chiều v ngược
Unity lấy hàng CUỐI của ảnh làm v = 0. Vẽ mảng numpy với hàng 0 = v 0 rồi lưu PNG thẳng → trong game texture bị lật dọc (gốc lửa ra mép ngoài,
lưỡi lửa chĩa vào trong, quầng lệch phía) — tốn nhiều vòng tưởng là lỗi thẩm mỹ. Lưu bằng `np.flipud(...)` / `Image.transpose(FLIP_TOP_BOTTOM)`,
hoặc vẽ ngay theo hàng 0 = v 1. Kiểm tra bằng một texture thử có vạch ở v = 0,1 trước khi tinh chỉnh.
