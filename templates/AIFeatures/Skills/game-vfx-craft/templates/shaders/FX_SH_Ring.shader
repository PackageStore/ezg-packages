// Vòng toả THỦ TỤC nhiều kiểu (bộ FxKit2): vòng khác nhau theo chất liệu, vòng hồi phục phải mềm + ref nước toả (ref-notes/water_radial_splash.md): vành nước lổm nhổm dày mỏng không đều, gợn đồng tâm khác
// tốc, lòng vũng trong, đứt thành cung khi tan. Vẽ trên quad (Art.Pixel, UV 0–1, tâm 0,5); kit nằm sân thì xoay theo mặt sân → elip phối cảnh.
// Kit (FxHost.FxKit2) đặt bán kính / bề dày / ngưỡng tan mỗi khung qua MaterialPropertyBlock (nở out-cubic, dày → mỏng ở C#); shader lo hình:
//   HEAL    dải sáng mềm gradient (không nét cứng), bề dày lệch theo noise quanh vòng, mép tan noise trôi, ánh sáng chạy dọc vành, lòng ấm mờ.
//   WATER   vành nước "sợi thừng" lổm nhổm (tâm lệch + dày mỏng + mép ngoài gợn), 3 tông cel + rim trắng phía sáng + gạch highlight đứt
//           khúc, 3 gợn đồng tâm mảnh phía trong (bán kính riêng _Rip.xyz), lòng vũng trong đậm dần về tâm, ăn mòn noise quanh vòng → đứt cung.
//   SHOCK   sóng năng lượng mảnh: mép trước sắc, đuôi trong mềm, tán sắc 3 kênh lệch bán kính, có chỗ đứt, nhấp nháy dọc vành.
//   SPIRAL  2–3 cung xoáy không khép: đầu dày nóng → đuôi mảnh sâu, xoắn theo bán kính, tan đuôi trước.
// Noise quanh vòng lấy mẫu theo hướng (dir = p/|p|) — không vệt nối ±180°. Mọi hình nhân mặt nạ mép quad. _Additive 0 alpha · 1 cộng (premultiplied).
// Quay tay: global _FxCaptureTime. Built-in RP, target 3.0 (fwidth).
Shader "VfxCore/FX/Ring"
{
    Properties
    {
        [MainTexture] _MainTex ("Quad (trắng)", 2D) = "white" {}
        [KeywordEnum(Heal, Water, Shock, Spiral)] _R ("Kiểu", Float) = 0
        _ColDeep ("Sâu", Color) = (0.1, 0.35, 0.55, 1)
        _ColBody ("Thân", Color) = (0.3, 0.7, 0.95, 1)
        _ColLight ("Sáng", Color) = (0.7, 0.93, 1, 1)
        _ColHot ("Nóng / trắng", Color) = (1, 1, 1, 1)
        _Ring ("x bán kính · y bề dày · z ngưỡng tan (0 → 1) · w độ đục", Vector) = (0.6, 0.1, 0, 1)
        _Rip ("Gợn trong: xyz bán kính (0 tắt) · w bề dày  |  SPIRAL: x số cung · y xoắn · z góc · w dài cung", Vector) = (0, 0, 0, 0.02)
        _Pool ("x đục lòng vũng · y nhấp nhô mép · z tốc noise · w đục rim", Vector) = (0.3, 1, 1, 1)
        _Additive ("Cộng sáng", Range(0, 1)) = 0
        _Age ("Tuổi", Range(0, 1)) = 0
        _Seed ("Ngẫu nhiên", Float) = 0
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
            // multi_compile: material có thể dựng bằng code lúc chạy → shader_feature sẽ bị strip
            #pragma multi_compile_local _R_HEAL _R_WATER _R_SHOCK _R_SPIRAL
            #include "UnityCG.cginc"

            sampler2D _MainTex;
            half4 _ColDeep, _ColBody, _ColLight, _ColHot;
            float4 _Ring, _Rip, _Pool;
            half _Additive, _Age;
            float _Seed;
            float _FxCaptureTime;

            struct appdata
            {
                float4 vertex : POSITION;
                fixed4 color : COLOR;
                float2 uv : TEXCOORD0;
            };

            struct v2f
            {
                float4 pos : SV_POSITION;
                half4 color : COLOR;
                float2 uv : TEXCOORD0;
            };

            v2f vert (appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.color = v.color;
                o.uv = v.uv;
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
                return lerp(lerp(hash21(i), hash21(i + float2(1, 0)), f.x), lerp(hash21(i + float2(0, 1)), hash21(i + float2(1, 1)), f.x), f.y);
            }

            float pnoise (float2 p)
            {
                return vnoise(p) * 0.68 + vnoise(p * 2.03 + 5.3) * 0.32;
            }

            // noise quanh vòng: lấy mẫu trên vòng tròn bán kính k (không vệt nối)
            float rn (float2 dir, float k, float off)
            {
                return pnoise(dir * k + float2(off, off * 0.37) + _Seed);
            }

            half cstep (half edge, half x, half aa)
            {
                return smoothstep(edge - aa, edge + aa, x);
            }

            half4 frag (v2f i) : SV_Target
            {
                float t = _Time.y + _FxCaptureTime;
                float2 p = (i.uv - 0.5) * 2.0;
                float r = length(p);
                float2 dir = p / max(r, 1e-4);
                float R = _Ring.x, W = max(_Ring.y, 1e-4);
                half quadMask = 1 - smoothstep(0.93, 0.99, r);
                half3 col = 0;
                half a = 0;
                // màu "sâu" an toàn cho lớp đế alpha: lùi nửa đường về thân — deep của món sẫm (sô-cô-la, nâu cháy) trên nền sáng ra vệt đen
                half3 deepS = lerp(_ColDeep.rgb, _ColBody.rgb, 0.5);

            #if defined(_R_HEAL)
                // dải sáng mềm: bề dày lệch theo noise, tâm vành lắc nhẹ, đuôi trong dài hơn mép ngoài (nở ra ngoài)
                float rr = R * (1 + 0.05 * (rn(dir, 2.6, t * 0.35) - 0.5));
                float w = W * (0.55 + 0.9 * rn(dir, 2.2, 3.1 + t * 0.2));
                float d = (r - rr) / w;
                half band = exp(-d * d * (d > 0 ? 2.6 : 0.8));
                // lòng ấm mờ ngay phía trong vành
                half fill = r < rr ? saturate(1 - (rr - r) / max(rr * 0.75, 1e-3)) : 0;
                fill = fill * fill * 0.22;
                // ánh sáng chạy dọc vành (2 vệt lệch tốc)
                half run = smoothstep(0.55, 0.85, rn(dir, 3.4, t * 0.9)) * 0.6 + smoothstep(0.6, 0.9, rn(dir, 6.0, -t * 1.3 + 7.0)) * 0.4;
                // mép tan noise trôi (ô to, mềm) — ngưỡng z tăng theo tuổi → vành mỏng, thủng mềm rồi hết
                half en = pnoise(p * 3.2 + float2(0, -t * 0.5) + _Seed * 1.7) * 0.65 + rn(dir, 5.0, 1.3) * 0.35;
                half keep = smoothstep(_Ring.z - 0.18, _Ring.z + 0.18, en);
                half v = saturate(band * (0.75 + 0.5 * run));
                // lớp đế alpha: sâu → thân (giữ màu trên nền sáng) · lớp cộng: thân → sáng → nóng
                half3 cAdd = lerp(_ColBody.rgb, _ColLight.rgb, smoothstep(0.15, 0.6, v));
                cAdd = lerp(cAdd, _ColHot.rgb, smoothstep(0.75, 1.0, v) * 0.8);
                half3 cBase = lerp(deepS, _ColBody.rgb, smoothstep(0.1, 0.7, v));
                col = lerp(cBase, cAdd, _Additive);
                a = saturate(band * (0.85 + 0.3 * run) + fill) * keep;
            #elif defined(_R_WATER)
                // vành "sợi thừng": tâm vành lệch + bề dày lổm nhổm + mép ngoài gợn chạy
                float lump = rn(dir, 3.1, 0.7) - 0.5;
                float rr = R + W * 0.45 * lump + W * 0.2 * (rn(dir, 8.0, t * _Pool.z * 0.6) - 0.5);
                float thick = W * (0.4 + 1.25 * pow(rn(dir, 2.4, 4.2), 1.4));
                float outer = rr + thick * 0.5 + W * 0.3 * _Pool.y * (rn(dir, 15.0, t * _Pool.z * 1.4 + 2.0) - 0.5);
                float inner = rr - thick * 0.5 - W * 0.12 * (rn(dir, 11.0, -t * _Pool.z + 5.0) - 0.5);
                half aa = max(fwidth(r), 1e-4) * 1.2;
                half rope = cstep(inner, r, aa) * (1 - cstep(outer, r, aa));
                half q = saturate((r - inner) / max(outer - inner, 1e-4)); // 0 mép trong → 1 mép ngoài
                half lit = dot(dir, normalize(float2(-0.55, 0.83)));      // phía trên-trái bắt sáng
                // 3 tông cel trên vành: mép trong sâu · thân · mép ngoài sáng; rim trắng ở mép ngoài phía sáng
                half3 rc = _ColBody.rgb;
                rc = lerp(rc, deepS, 1 - cstep(0.3 + 0.1 * lump, q, 0.04));
                rc = lerp(rc, _ColLight.rgb, cstep(0.68, q, 0.04));
                half rim = cstep(0.84 - 0.12 * saturate(lit), q, 0.03) * saturate(lit * 1.6 + 0.35) * _Pool.w;
                // gạch highlight đứt khúc chạy dọc giữa vành
                half dash = cstep(0.66, rn(dir, 7.0, t * _Pool.z * 0.5 + 9.0), 0.03) * cstep(0.38, q, 0.04) * (1 - cstep(0.64, q, 0.04));
                rc = lerp(rc, _ColHot.rgb, saturate(rim + dash * 0.9));
                // gợn đồng tâm phía trong (mảnh, đứt quãng, màu sáng)
                half rip = 0;
                [unroll] for (int k = 0; k < 3; k++)
                {
                    float ri = k == 0 ? _Rip.x : (k == 1 ? _Rip.y : _Rip.z);
                    if (ri > 0.001)
                    {
                        float rw = _Rip.w * (0.5 + 1.0 * rn(dir, 3.0, k * 3.7 + 1.0));
                        float rc0 = ri + _Rip.w * 1.2 * (rn(dir, 6.0, k * 2.1 + t * _Pool.z * 0.4) - 0.5);
                        half ln = (1 - cstep(rw, abs(r - rc0), aa)) * cstep(0.32, rn(dir, 4.0, k * 5.3 + 2.0), 0.05);
                        rip = max(rip, ln * (0.85 - k * 0.15));
                    }
                }
                // lòng vũng trong: đậm dần về tâm, sáng mảnh sát mép trong (mặt cong nước)
                half inside = 1 - cstep(inner, r, aa);
                half pool = inside * _Pool.x * (0.45 + 0.55 * saturate(1 - r / max(inner, 1e-3)));
                half men = inside * (1 - cstep(W * 0.35, inner - r, aa)) * 0.55;
                half3 pc = lerp(_ColBody.rgb, deepS, saturate(1 - r / max(inner, 1e-3)) * 0.7);
                pc = lerp(pc, _ColLight.rgb, men);
                pc = lerp(pc, _ColLight.rgb, rip);
                // tan: ăn mòn noise tần thấp quanh vòng → vành đứt thành cung; mép ăn mòn sáng như bọt
                half arc = rn(dir, 2.3, 13.0) * 0.75 + pnoise(p * 3.0 + _Seed) * 0.25;
                half keep = _Ring.z > 0 ? cstep(_Ring.z, arc, 0.02) : 1;
                half foam = _Ring.z > 0 ? (1 - cstep(_Ring.z + 0.05, arc, 0.02)) * keep : 0;
                rc = lerp(rc, _ColHot.rgb, foam * 0.8);
                col = lerp(pc, rc, rope);
                a = max(rope * keep, max(pool, max(rip * 0.9, men)) * lerp(1, keep, 0.6));
            #elif defined(_R_SHOCK)
                // sóng mảnh: mép trước sắc, đuôi trong mềm, tán sắc 3 kênh lệch bán kính, đứt quãng + nhấp nháy dọc vành
                float w = W * (0.7 + 0.6 * rn(dir, 3.0, 2.0));
                float dO = (r - R) / w;
                half core = exp(-dO * dO * (dO > 0 ? 5.0 : 1.2));
                float sh = w * 0.7;
                float dr = (r - (R - sh)) / w, db = (r - (R + sh * 0.6)) / w;
                half cr = exp(-dr * dr * (dr > 0 ? 5.0 : 1.2)), cb = exp(-db * db * (db > 0 ? 5.0 : 1.2));
                half gap = smoothstep(0.26, 0.36, rn(dir, 2.8, 4.0)) * smoothstep(_Ring.z - 0.1, _Ring.z + 0.1, rn(dir, 5.5, 8.0));
                half flick = 0.7 + 0.6 * rn(dir, 14.0, t * 4.0);
                half3 spec = half3(cr, core, cb);
                col = lerp(_ColLight.rgb * core, spec * _ColLight.rgb * 1.6 + spec * 0.25, 0.45);
                col = lerp(col, _ColHot.rgb, smoothstep(0.7, 1.0, core) * 0.9);
                col = lerp(col, lerp(deepS, _ColBody.rgb, 0.4), 1 - _Additive);    // lớp đế alpha: thân đậm vừa (không sâu tới đen)
                a = saturate(max(core, max(cr, cb) * 0.6) * flick) * gap;
            #else // _R_SPIRAL
                // cung xoáy không khép: s chạy dọc cung (0 = đầu), xoắn theo bán kính, đầu dày nóng → đuôi mảnh sâu
                float n = max(1.0, _Rip.x);
                float th = atan2(p.y, p.x) / 6.28318;
                float s = frac(th * n - r * _Rip.y - _Rip.z);
                float L = max(_Rip.w, 0.1);
                half onArc = 1 - cstep(L, s, 0.01);
                half u = saturate(s / L);                           // 0 đầu → 1 đuôi
                float tw = W * pow(1 - u, 0.8) * (0.75 + 0.5 * rn(dir, 4.0, 3.0));
                float rc0 = R * (1.0 - 0.18 * u) + W * 0.25 * (rn(dir, 7.0, t * 1.5) - 0.5);
                half aa = max(fwidth(r), 1e-4) * 1.2;
                half body = (1 - cstep(tw, abs(r - rc0), aa)) * onArc;
                // tan: chỉ khúc đuôi bị ăn (đuôi tủa thành mảnh), cả cung mòn thêm theo _Ring.z cuối đời
                half eat = smoothstep(0.5, 1.0, u) * 0.75 + _Ring.z;
                half en = pnoise(p * 4.0 + float2(t * 0.8, 0) + _Seed);
                half keep = cstep(eat, en * 0.7 + 0.15, 0.03);
                // lớp cộng: đầu nóng → sáng → thân · lớp đế alpha: thân → sâu (giữ màu trên nền sáng)
                half3 cAdd = lerp(_ColHot.rgb, _ColLight.rgb, cstep(0.1, u, 0.03));
                cAdd = lerp(cAdd, _ColBody.rgb, cstep(0.55, u, 0.03));
                half3 cBase = lerp(_ColBody.rgb, deepS, cstep(0.3, u, 0.03));
                col = lerp(cBase, cAdd, _Additive);
                a = body * keep;
            #endif

                a = saturate(a * quadMask * _Ring.w * i.color.a);
                col *= i.color.rgb;
                return half4(col * a, a * (1 - _Additive));
            }
            ENDCG
        }
    }
    Fallback Off
}
