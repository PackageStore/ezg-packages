// Shader cel dùng chung cho VFX — bổ sung cho EZG/VFX/Particle, không thay nó.
// EZG/VFX/Particle lo lớp mềm / cộng sáng / ăn mòn theo alpha hạt / UV cuộn / ramp texture.
// Shader này lo phần "cel sticker" mà EZG không có:
//   CEL      tông cứng 4 bậc từ độ sáng texture (sâu · thân · sáng · nóng). _TintBody 1 = màu thân lấy từ màu hạt (Start Color /
//            SpriteRenderer.color = màu hệ nhân vật), sâu + sáng suy ra từ thân → MỘT material cho cả 6 màu hệ.
//   OUTLINE  viền sticker cắt từ dải alpha của texture (texture cần mép alpha mềm / pad ≥ 6 px) — chỉ cho vật rắn (luật viền theo chất liệu).
//            Tắt OUTLINE: _AlphaCut > 0 cắt mép cứng (mảng cel không viền: nước, lửa), = 0 giữ mép mềm (khí, quầng).
//   DISSOLVE tan cel theo TUỔI hạt (stream AgePercent, không ăn alpha hạt): mép cứng khử răng cưa, dải mép màu _EdgeCol;
//            _DisShape trộn "co từ mép vào" (alpha texture làm khoảng cách) với noise thủ tục → tan thành mảnh chứ không mờ đều.
//   SCROLL   noise của dissolve chảy theo tuổi (xy, ô / đời hạt) + theo giây (zw, cho lớp lặp).
//   DISTORT  méo UV bằng noise chảy (nước gợn, hơi nóng): biên độ tính theo khung nên flipbook / atlas không tràn sang khung bên.
//   REVEAL   hiện dần từ đáy lên với mép noise + dải mép _EdgeCol (cột nước / toé "mọc" từ đất, sóng trồi lên). _Reveal 0 → 1.
//   _UVRect  khung sprite trong atlas (xy gốc, zw cỡ) để noise / reveal / dissolve tính trên toạ độ 0–1 của chính khung đó
//            (SpriteRenderer đặt qua MaterialPropertyBlock; hạt / quad thường để mặc định 0,0,1,1).
//   WATER    nước trong (khi nước trông quá đặc): thân theo tông texture trong dần (_WaterA x đậm ·
//            y thân · z trắng), mép quanh hình đặc lại, mép phía trên-trái sáng _RimCol như mặt nước bắt sáng, mép dưới-phải đậm nhẹ.
//   _Additive 0 = alpha thường, 1 = cộng sáng thuần (premultiplied: Blend One OneMinusSrcAlpha) → lớp cel và lớp glow dùng chung shader,
//            cùng hàng đợi vẽ, không đổi blend state giữa hai lớp.
// Custom Vertex Streams (ParticleSystemRenderer): Position, Color, UV, AgePercent, StableRandom.x → TEXCOORD0 = (uv.xy, tuổi, ngẫu nhiên).
// SpriteRenderer / Image (không có stream): tuổi lấy từ _Age (MaterialPropertyBlock) — max(uv.z, _Age).
// Quay tay bằng Camera.Render: Unity ghi đè _Time → đặt global _FxCaptureTime mỗi khung (capture.md); ưu tiên chuyển động theo tuổi hạt.
// Built-in RP, không LightMode tag (chạy như Unlit), target 3.0 vì cần fwidth.
Shader "VfxCore/FX/CelParticle"
{
    Properties
    {
        [MainTexture] _MainTex ("Hình / flipbook (RGBA, xám)", 2D) = "white" {}
        _Bright ("Độ sáng", Range(0, 3)) = 1
        _Alpha ("Độ đục", Range(0, 2)) = 1
        _Additive ("Cộng sáng (0 alpha, 1 cộng)", Range(0, 1)) = 0
        _AlphaCut ("Cắt mép cứng (0 = giữ alpha mềm)", Range(0, 0.95)) = 0

        [Header(Cel)]
        [Toggle(_CEL_ON)] _Cel ("Cel 4 tông theo độ sáng texture", Float) = 0
        [Toggle] _TintBody ("Thân = màu hạt (màu hệ)", Float) = 1
        _ColBody ("Thân (khi không lấy màu hạt)", Color) = (1, 0.62, 0.25, 1)
        _ColDeep ("Sâu (nhân vào thân)", Color) = (0.55, 0.42, 0.62, 1)
        _ColLight ("Sáng (trộn về màu này theo a)", Color) = (1, 1, 0.92, 0.45)
        _ColHot ("Nóng / lõi", Color) = (1, 1, 1, 1)
        _Steps ("Ngưỡng: sâu→thân · thân→sáng · sáng→nóng", Vector) = (0.3, 0.62, 0.9, 0)
        _StepSoft ("Mềm mép tông (px)", Range(0, 3)) = 1

        [Header(Outline)]
        [Toggle(_OUTLINE_ON)] _Outline ("Viền sticker (vật rắn)", Float) = 0
        _OutlineCol ("Màu viền (a 0 = sẫm của thân)", Color) = (0.102, 0.102, 0.129, 1)
        _OutlineBand ("Alpha: mép ngoài x · mép trong y", Vector) = (0.12, 0.45, 0, 0)

        [Header(Dissolve)]
        [Toggle(_DISSOLVE_ON)] _Dissolve ("Tan theo tuổi hạt", Float) = 0
        _Age ("Tuổi (SpriteRenderer / UI)", Range(0, 1)) = 0
        _DisFrom ("Bắt đầu tan (tuổi 0–1)", Range(0, 1)) = 0.55
        _DisShape ("Co từ mép (0) ↔ noise (1)", Range(0, 1)) = 0.6
        _DisScale ("Cỡ ô noise", Range(0.5, 16)) = 4
        _EdgeCol ("Mép tan (a = độ mạnh)", Color) = (1, 1, 1, 1)
        _EdgeW ("Độ rộng mép", Range(0, 0.3)) = 0.06

        [Header(Scroll)]
        [Toggle(_SCROLL_ON)] _ScrollOn ("Noise chảy", Float) = 0
        _Scroll ("xy: ô / đời hạt · zw: ô / giây", Vector) = (0, 0.8, 0, 0)

        [Header(Distort)]
        [Toggle(_DISTORT_ON)] _DistortOn ("Méo UV kiểu nước (noise chảy)", Float) = 0
        _Distort ("x biên độ (phần khung) · y cỡ ô · z chảy / đời · w chảy / giây", Vector) = (0.02, 3, 1.5, 0)

        [Header(Reveal)]
        [Toggle(_REVEAL_ON)] _RevealOn ("Hiện dần từ đáy lên", Float) = 0
        _Reveal ("Mức hiện (0 → 1)", Range(0, 1.2)) = 1
        _RevealSoft ("Độ gợn mép hiện", Range(0, 0.4)) = 0.12

        [Header(Water)]
        [Toggle(_WATER_ON)] _WaterOn ("Nước trong: thân trong, mép đặc + sáng", Float) = 0
        _WaterA ("Độ đục theo tông: x đậm · y thân · z trắng · w mép", Vector) = (0.8, 0.42, 1, 0.95)
        _RimCol ("Mép bắt sáng", Color) = (1, 1, 1, 1)
        _RimW ("Độ dày mép (phần khung)", Range(0, 0.06)) = 0.016

        _UVRect ("Khung trong atlas: xy gốc · zw cỡ", Vector) = (0, 0, 1, 1)
    }

    SubShader
    {
        Tags { "Queue" = "Transparent" "IgnoreProjector" = "True" "RenderType" = "Transparent" "PreviewType" = "Plane" "CanUseSpriteAtlas" = "True" }
        Blend One OneMinusSrcAlpha
        Cull Off
        Lighting Off
        ZWrite Off

        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #pragma shader_feature_local _CEL_ON
            #pragma shader_feature_local _OUTLINE_ON
            #pragma shader_feature_local _DISSOLVE_ON
            #pragma shader_feature_local _SCROLL_ON
            #pragma shader_feature_local _DISTORT_ON
            #pragma shader_feature_local _REVEAL_ON
            #pragma shader_feature_local _WATER_ON
            #include "UnityCG.cginc"

            sampler2D _MainTex;
            float4 _MainTex_ST;
            half _Bright, _Alpha, _Additive, _AlphaCut;
            half _TintBody, _StepSoft;
            half4 _ColBody, _ColDeep, _ColLight, _ColHot;
            float4 _Steps;
            half4 _OutlineCol;
            float4 _OutlineBand;
            half _Age, _DisFrom, _DisShape, _DisScale, _EdgeW;
            half4 _EdgeCol;
            float4 _Scroll;
            float4 _Distort, _UVRect;
            half _Reveal, _RevealSoft;
            float4 _WaterA;
            half4 _RimCol;
            half _RimW;
            float _FxCaptureTime; // global, không khai Properties: quay tay đặt mỗi khung, bình thường 0

            struct appdata
            {
                float4 vertex : POSITION;
                fixed4 color : COLOR;
                float4 uv : TEXCOORD0; // xy UV · z AgePercent · w StableRandom.x
            };

            struct v2f
            {
                float4 pos : SV_POSITION;
                half4 color : COLOR;
                float4 uv : TEXCOORD0;
            };

            v2f vert (appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.color = v.color;
                o.uv = float4(TRANSFORM_TEX(v.uv.xy, _MainTex), v.uv.zw);
                return o;
            }

            float hash21 (float2 p)
            {
                p = frac(p * float2(123.34, 456.21));
                p += dot(p, p + 45.32);
                return frac(p.x * p.y);
            }

            float vnoise (float2 p)
            {
                float2 i = floor(p);
                float2 f = frac(p);
                f = f * f * (3.0 - 2.0 * f);
                float a = hash21(i);
                float b = hash21(i + float2(1, 0));
                float c = hash21(i + float2(0, 1));
                float d = hash21(i + float2(1, 1));
                return lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y);
            }

            // noise mượt 2 tầng: ô to là chính, tầng nhỏ chỉ làm mép bớt tròn (không "giấy ráp")
            float pnoise (float2 p)
            {
                return vnoise(p) * 0.68 + vnoise(p * 2.03 + 5.3) * 0.32;
            }

            // bậc cứng có khử răng cưa theo px màn
            half cstep (half edge, half x, half aa)
            {
                return smoothstep(edge - aa, edge + aa, x);
            }

            half4 frag (v2f i) : SV_Target
            {
                half age = saturate(max(i.uv.z, _Age));
                float2 uv = i.uv.xy;
                float2 lp = (uv - _UVRect.xy) / max(_UVRect.zw, 1e-5); // toạ độ 0–1 trong khung
            #if defined(_DISTORT_ON)
                float2 dq = lp * _Distort.y - float2(0, _Distort.z * age + _Distort.w * (_Time.y + _FxCaptureTime));
                uv += (float2(pnoise(dq), pnoise(dq + 7.7)) - 0.5) * 2 * _Distort.x * _UVRect.zw;
            #endif
                half4 tex = tex2D(_MainTex, uv);
                half rnd = i.uv.w;
                half3 vcol = i.color.rgb;
                half3 col = tex.rgb * vcol;
                half a = tex.a;

            #if defined(_CEL_ON)
                half lum = dot(tex.rgb, half3(0.299, 0.587, 0.114));
                half aaL = max(fwidth(lum), 1e-4) * _StepSoft + 1e-4;
                half3 body = lerp(_ColBody.rgb, vcol, _TintBody);
                half3 deep = body * _ColDeep.rgb;
                half3 lite = lerp(body, _ColLight.rgb, _ColLight.a);
                col = deep;
                col = lerp(col, body, cstep(_Steps.x, lum, aaL));
                col = lerp(col, lite, cstep(_Steps.y, lum, aaL));
                col = lerp(col, _ColHot.rgb, cstep(_Steps.z, lum, aaL));
            #endif

            #if defined(_OUTLINE_ON)
                half aaA = max(fwidth(a), 1e-4) + 1e-4;
                half inner = cstep(_OutlineBand.y, a, aaA);
                half outer = cstep(_OutlineBand.x, a, aaA);
                half3 ink = lerp(col * 0.32, _OutlineCol.rgb, _OutlineCol.a);
                col = lerp(ink, col, inner);
                a = outer;
            #else
                // hình cel không viền (nước, lửa, khí dạng mảng): cắt mép cứng tại _AlphaCut; khí mềm để 0
                if (_AlphaCut > 0)
                    a = cstep(_AlphaCut, a, max(fwidth(a), 1e-4) + 1e-4);
            #endif

            #if defined(_WATER_ON)
                // độ đục theo tông texture (đậm → thân → trắng), khử răng cưa bằng smoothstep
                half lw = dot(tex.rgb, half3(0.299, 0.587, 0.114));
                half wa = lerp(_WaterA.x, _WaterA.y, smoothstep(0.56, 0.64, lw));
                wa = lerp(wa, _WaterA.z, smoothstep(0.82, 0.9, lw));
                // mép: so alpha với 4 điểm lệch quanh — chỗ nào sát khoảng trống là mép
                float2 o1 = float2(-0.7, 0.7) * _RimW * _UVRect.zw;
                float2 o2 = float2(0.7, 0.7) * _RimW * _UVRect.zw;
                half aUL = tex2D(_MainTex, uv + o1).a, aDR = tex2D(_MainTex, uv - o1).a;
                half aUR = tex2D(_MainTex, uv + o2).a, aDL = tex2D(_MainTex, uv - o2).a;
                half edge = saturate((a - min(min(aUL, aDR), min(aUR, aDL))) * 2.5);
                half lit = saturate((a - aUL) * 3);   // mép trên-trái bắt sáng
                half shade = saturate((a - aDR) * 3); // mép dưới-phải đậm nhẹ
                col = lerp(col, col * 0.78, shade * 0.6);
                col = lerp(col, _RimCol.rgb, lit * _RimCol.a);
                a *= max(wa, edge * _WaterA.w);
            #endif

            #if defined(_DISSOLVE_ON)
                float2 q = lp * _DisScale + rnd * float2(17.31, 7.13);
              #if defined(_SCROLL_ON)
                q += _Scroll.xy * age + _Scroll.zw * (_Time.y + _FxCaptureTime);
              #endif
                half n = pnoise(q);
                // giá trị "sống lâu": lõi đặc (alpha cao) sống lâu hơn mép; _DisShape trộn với noise
                half v = lerp(saturate(tex.a), n, _DisShape) * 0.85 + n * 0.15;
                half th = saturate((age - _DisFrom) / max(1.0 - _DisFrom, 1e-3)) * 1.02;
                half aaD = max(fwidth(v), 1e-4) * 1.2 + 1e-4;
                half keep = th > 0 ? cstep(th, v, aaD) : 1;
                half band = th > 0 ? (1 - cstep(th + _EdgeW, v, aaD)) * keep : 0;
                col = lerp(col, _EdgeCol.rgb, band * _EdgeCol.a);
                a *= keep;
            #endif

            #if defined(_REVEAL_ON)
                // mọc từ đáy: phần dưới mức _Reveal hiện ra, mép gợn theo noise, dải mép sáng như bọt
                half rn = pnoise(lp * float2(7.0, 2.0) + 3.1);
                half ev = _Reveal * (1 + _RevealSoft) - lp.y + (rn - 0.5) * _RevealSoft;
                half aaR = max(fwidth(ev), 1e-4) + 1e-4;
                half shown = cstep(0, ev, aaR);
                half foam = (1 - cstep(0.05, ev, aaR)) * shown * step(_Reveal, 0.999);
                col = lerp(col, _EdgeCol.rgb, foam * _EdgeCol.a);
                a *= shown;
            #endif

                col *= _Bright;
                a = saturate(a * i.color.a * _Alpha);
                return half4(col * a, a * (1 - _Additive));
            }
            ENDCG
        }
    }
    Fallback Off
}
