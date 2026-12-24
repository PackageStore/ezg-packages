// Shader VFX THỦ TỤC dùng chung — bù chất liệu ở chỗ texture không ra.
// Mọi kiểu đều CHUYỂN ĐỘNG theo tuổi (_Age / uv.z) + theo giây (_Time + _FxCaptureTime), tan bằng ăn mòn noise có mép — không có khung đứng yên.
// Màu: ramp 4 tông cel (sâu · thân · sáng · nóng), bậc cứng có khử răng cưa. _Additive 0 = lớp alpha (đế / thân), 1 = cộng sáng (premultiplied).
//   RING   vòng sóng: bán kính nở nhanh rồi chậm (out-cubic) từ _P1.y → _P1.x, dày _P1.z → mỏng _P1.w, mép trước nóng, tan vỡ thành mảnh cuối đời.
//   SWIRL  xoáy: _P1.x nhánh, _P1.y độ xoắn, _P1.z vòng / giây, _P1.w vòng / đời; lõi nóng, mép tối; tan ăn mòn.
//   FLOW   chất lỏng / năng lượng chảy TRONG hình texture (alpha = hình, độ sáng = khối): sọc noise chảy dọc (_P1.xy cỡ ô, _P1.z chảy / giây,
//          _P1.w chảy / đời), vệt highlight nóng cắt cứng, mép hình gợn sống (_P2.x), méo UV (_P2.y), mép trên-trái bắt sáng (_P2.z).
//   BEAM   dải / tia dọc trục u: đầu tia _P1.z (0 → 1 khi bắn ra), đuôi _P1.w (0 → 1 khi đuôi đuổi theo), thon 2 đầu _P1.xy,
//          lượn sóng _P2.x biên độ · _P2.y tần số, noise chảy dọc _P2.z / giây · _P2.w / đời.
//   BLOB   khối phồng (nổ, toé, mây, bọt): mép noise _P1.y, nhánh mép _P1.z, sáng từ trên-trái, noise chảy ra ngoài _P1.w, thủng lỗ khi tan.
//   FIRE   lưỡi lửa / cột năng lượng bốc: rộng _P1.x, cao hiện _P1.y (0 → 1), noise bốc _P1.z / giây · _P1.w / đời, lõi nóng.
// Chung: _Age 0–1 (SpriteRenderer qua MaterialPropertyBlock; ParticleSystem qua stream AgePercent → uv.z), _Seed lệch noise mỗi bản,
// _DisFrom tuổi bắt đầu tan, _EdgeCol mép tan. Quad: Art.Pixel (UV 0–1 cả quad); FLOW dùng sprite hình thật (đặt _UVRect khung atlas).
// Quay tay: đặt global _FxCaptureTime mỗi khung (capture.md). Built-in RP, target 3.0 (fwidth).
Shader "VfxCore/FX/Proc"
{
    Properties
    {
        [MainTexture] _MainTex ("Hình (chỉ FLOW dùng)", 2D) = "white" {}
        [KeywordEnum(Ring, Swirl, Flow, Beam, Blob, Fire)] _P ("Kiểu", Float) = 0
        _ColDeep ("Sâu (mép tối, đế)", Color) = (0.2, 0.15, 0.45, 1)
        _ColBody ("Thân", Color) = (0.35, 0.55, 1, 1)
        _ColLight ("Sáng", Color) = (0.6, 0.9, 1, 1)
        _ColHot ("Nóng / lõi", Color) = (1, 1, 1, 1)
        _Steps ("Ngưỡng: sâu→thân · thân→sáng · sáng→nóng", Vector) = (0.25, 0.55, 0.82, 0)
        _Soft ("Mềm mép tông (px)", Range(0.5, 4)) = 1.2
        _Bright ("Độ sáng", Range(0, 3)) = 1
        _Alpha ("Độ đục", Range(0, 2)) = 1
        _Additive ("Cộng sáng (0 alpha, 1 cộng)", Range(0, 1)) = 0
        _Age ("Tuổi", Range(0, 1)) = 0
        _Seed ("Ngẫu nhiên", Float) = 0
        _DisFrom ("Bắt đầu tan (tuổi)", Range(0, 1)) = 0.55
        _EdgeCol ("Mép tan (a = mạnh)", Color) = (1, 1, 1, 1)
        _EdgeW ("Rộng mép tan", Range(0, 0.3)) = 0.07
        _P1 ("Tham số 1 (theo kiểu)", Vector) = (0.9, 0.1, 0.25, 0.04)
        _P2 ("Tham số 2 (theo kiểu)", Vector) = (0.1, 0.02, 0.5, 0)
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
            // multi_compile: material tạo bằng code lúc chạy → shader_feature sẽ bị strip khỏi bản build
            #pragma multi_compile_local _P_RING _P_SWIRL _P_FLOW _P_BEAM _P_BLOB _P_FIRE
            #include "UnityCG.cginc"

            sampler2D _MainTex;
            float4 _MainTex_ST;
            half4 _ColDeep, _ColBody, _ColLight, _ColHot, _EdgeCol;
            float4 _Steps, _P1, _P2, _UVRect;
            half _Soft, _Bright, _Alpha, _Additive, _Age, _DisFrom, _EdgeW;
            float _Seed;
            float _FxCaptureTime; // global, quay tay đặt mỗi khung, bình thường 0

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

            // noise mượt 2 tầng: ô to là chính, tầng nhỏ làm mép bớt tròn
            float pnoise (float2 p)
            {
                return vnoise(p) * 0.68 + vnoise(p * 2.03 + 5.3) * 0.32;
            }

            // noise lặp theo góc (polar): cột u tuần hoàn chu kỳ n ô → không có đường nối ở góc 0
            float pnoiseWrap (float u, float v, float n)
            {
                float a = u * n;
                float f = frac(a);
                float i0 = floor(a), i1 = i0 + 1;
                if (i1 >= n) i1 -= n;
                float2 j = floor(float2(0, v));
                float fv = frac(v);
                fv = fv * fv * (3 - 2 * fv);
                float fu = f * f * (3 - 2 * f);
                float a0 = hash21(float2(i0, j.y)), a1 = hash21(float2(i1, j.y));
                float b0 = hash21(float2(i0, j.y + 1)), b1 = hash21(float2(i1, j.y + 1));
                return lerp(lerp(a0, a1, fu), lerp(b0, b1, fu), fv);
            }

            half cstep (half edge, half x, half aa)
            {
                return smoothstep(edge - aa, edge + aa, x);
            }

            // ramp 4 tông cel
            half3 Tone (half v)
            {
                half aa = max(fwidth(v), 1e-4) * _Soft + 1e-4;
                half3 c = _ColDeep.rgb;
                c = lerp(c, _ColBody.rgb, cstep(_Steps.x, v, aa));
                c = lerp(c, _ColLight.rgb, cstep(_Steps.y, v, aa));
                c = lerp(c, _ColHot.rgb, cstep(_Steps.z, v, aa));
                return c;
            }

            // tan ăn mòn: giữ phần v cao lâu hơn; trả keep, band mép
            void Erode (half age, half v, out half keep, out half band)
            {
                half th = saturate((age - _DisFrom) / max(1.0 - _DisFrom, 1e-3)) * 1.02;
                half aa = max(fwidth(v), 1e-4) * 1.2 + 1e-4;
                keep = th > 0 ? cstep(th, v, aa) : 1;
                band = th > 0 ? (1 - cstep(th + _EdgeW, v, aa)) * keep : 0;
            }

            half4 frag (v2f i) : SV_Target
            {
                half age = saturate(max(i.uv.z, _Age));
                float t = _Time.y + _FxCaptureTime;
                float sd = _Seed + i.uv.w * 37.0;
                float2 lp = (i.uv.xy - _UVRect.xy) / max(_UVRect.zw, 1e-5);
                float2 c = lp - 0.5;
                float r = length(c) * 2.0;                 // 0 tâm → 1 mép quad
                float ang = atan2(c.y, c.x) / 6.2831853 + 0.5; // 0–1
                half3 col = 0;
                half a = 0;
                half ev = 1; // giá trị cho ăn mòn (cao = sống lâu)

            #if defined(_P_RING)
                half e = 1 - pow(1 - age, 3);
                half rr = lerp(_P1.y, _P1.x, e);
                half w = max(lerp(_P1.z, _P1.w, age), 1e-3);
                half x = (r - (rr - w)) / w; // 0 mép trong → 1 mép ngoài
                half n = pnoiseWrap(frac(ang + sd * 0.01), r * 3.0 - t * 0.6 + sd, 14.0);
                half band = saturate(x) * step(x, 1.0);
                half prof = lerp(0.35, 1.0, x) + (n - 0.5) * 0.35;  // mép ngoài nóng
                half aaR = max(fwidth(x), 1e-4) * 1.5;
                a = cstep(0.0, x, aaR) * (1 - cstep(1.0, x, aaR));
                col = Tone(prof);
                ev = n * 0.8 + (1 - abs(x - 0.75)) * 0.2;
            #elif defined(_P_SWIRL)
                half twist = _P1.y;
                half sp = frac(ang * _P1.x + r * twist - t * _P1.z - age * _P1.w + sd * 0.13);
                half arm = 1 - abs(sp - 0.5) * 2;             // 0 khe → 1 giữa nhánh
                half n = pnoiseWrap(ang, r * 4.0 - t * 1.2 + sd, 9.0);
                half rad = saturate(1 - r);
                half v = arm * 0.55 + rad * 0.55 + (n - 0.5) * 0.35;
                half aaS = max(fwidth(v), 1e-4) + 1e-4;
                a = cstep(0.32, v, aaS) * (1 - cstep(0.98, r, 0.02));
                col = Tone(saturate((v - 0.32) / 0.68));
                ev = n * 0.6 + rad * 0.4;
            #elif defined(_P_FLOW)
                float2 fq = float2(lp.x * _P1.x, lp.y * _P1.y - t * _P1.z - age * _P1.w) + sd;
                float2 dq = (float2(pnoise(fq * 0.7 + 3.1), pnoise(fq * 0.7 + 9.4)) - 0.5) * 2 * _P2.y;
                float2 uv = i.uv.xy + dq * _UVRect.zw;
                half4 tex = tex2D(_MainTex, uv);
                half lum = dot(tex.rgb, half3(0.299, 0.587, 0.114));
                half n = pnoise(fq);
                half n2 = pnoise(fq * 2.1 + 4.7);
                // mép sống: ngưỡng alpha gợn theo noise
                half th = 0.5 + (n2 - 0.5) * _P2.x;
                half aaA = max(fwidth(tex.a), 1e-4) + 1e-4;
                a = cstep(th, tex.a, aaA);
                half v = lum * 0.62 + n * 0.38;
                col = Tone(v);
                // vệt highlight nóng cắt cứng (lăn tăn chảy) + mép trên-trái bắt sáng
                half hl = cstep(0.78, n * 0.7 + lum * 0.45, 0.02);
                col = lerp(col, _ColHot.rgb, hl * 0.9);
                half2 o = half2(-0.7, 0.7) * 0.02 * _UVRect.zw;
                half rim = saturate((tex.a - tex2D(_MainTex, uv + o).a) * 3) * _P2.z;
                col = lerp(col, _ColHot.rgb, rim);
                ev = lum * 0.5 + n * 0.5;
            #elif defined(_P_BEAM)
                half head = _P1.z, tail = _P1.w;
                half u = (lp.x - tail) / max(head - tail, 1e-3);   // 0 đuôi → 1 đầu (phần đang hiện)
                half taper = smoothstep(0, _P1.x, u) * smoothstep(1, 1 - _P1.y, u);
                half ctr = 0.5 + sin(lp.x * _P2.y * 6.2831853 - t * 7.0 + sd) * _P2.x;
                half n = pnoise(float2(lp.x * 7.0 - t * _P2.z - age * _P2.w + sd, lp.y * 2.5));
                half d = abs(lp.y - ctr) * 2.0;                      // 0 giữa → 1 mép
                half v = (1 - d) * taper + (n - 0.5) * 0.45 * taper;
                half aaB = max(fwidth(v), 1e-4) + 1e-4;
                a = cstep(0.08, v, aaB) * step(0, u) * step(u, 1);
                col = Tone(saturate(v));
                ev = n * 0.7 + (1 - d) * 0.3;
            #elif defined(_P_BLOB)
                half en = pnoiseWrap(frac(ang + sd * 0.01), sd + age * 2.0, _P1.z);
                half edgeR = _P1.x * (1 + (en - 0.5) * _P1.y);
                half dd = r / max(edgeR, 1e-3);                      // 0 tâm → 1 mép
                half n = pnoiseWrap(ang, r * 3.0 - t * 0.8 - age * _P1.w + sd, 6.0);
                half lit = dot(normalize(c + 1e-5), half2(-0.62, 0.78)) * 0.5 + 0.5; // sáng từ trên-trái
                half v = 0.28 + (1 - dd) * 0.42 + lit * (1 - dd * 0.3) * 0.38 + (n - 0.5) * 0.28; // sáng là chính, sâu chỉ là mép dưới-phải
                half aaO = max(fwidth(dd), 1e-4) * 1.5 + 1e-4;
                a = 1 - cstep(1.0, dd, aaO);
                col = Tone(saturate(v));
                ev = n * 0.65 + (1 - dd) * 0.35;
            #elif defined(_P_FIRE)
                half y = lp.y;
                half n = pnoise(float2(lp.x * 3.2 + sd, y * 2.2 - t * _P1.z - age * _P1.w));
                half n2 = pnoise(float2(lp.x * 6.5 + sd, y * 4.0 - t * _P1.z * 1.6));
                half wid = pow(saturate(1 - y), 0.65) * _P1.x * (0.75 + n * 0.5);
                half dx = abs(lp.x - 0.5 + (n2 - 0.5) * 0.22 * y) * 2.0;
                half v = 1 - dx / max(wid, 1e-3) - y * 0.35 + (n - 0.5) * 0.4;
                half aaF = max(fwidth(v), 1e-4) + 1e-4;
                a = cstep(0.0, v, aaF) * step(y, _P1.y + (n - 0.5) * 0.15);
                col = Tone(saturate(v * 1.25));
                ev = n * 0.7 + (1 - y) * 0.3;
            #endif

                half keep, eb;
                Erode(age, ev, keep, eb);
                col = lerp(col, _EdgeCol.rgb, eb * _EdgeCol.a);
                a *= keep;
                col *= _Bright * i.color.rgb;
                a = saturate(a * i.color.a * _Alpha);
                return half4(col * a, a * (1 - _Additive));
            }
            ENDCG
        }
    }
    Fallback Off
}
