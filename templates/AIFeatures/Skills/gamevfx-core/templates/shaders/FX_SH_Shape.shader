// Shader VFX chạy trên HÌNH VẼ đúng tính chất: kết hợp noise chạy, distortion, dissolve, appear trên hình đúng chất liệu. Hình (liềm cào, giáo, lưỡi lửa, mật, gió, vòng
// sóng, tia, khói…) là texture xám vẽ sẵn (img-gen) — shader KHÔNG tự chế hình, chỉ làm hình đó sống:
//   RAMP     độ sáng texture (+ noise chảy) → 4 tông cel (sâu · thân · sáng · nóng), bậc cứng khử răng cưa. _TexCol 1 = giữ màu texture
//            (hình đã có màu, vd cầu vồng) nhân _ColBody.
//   FLOW     noise chảy theo _Flow.xy (ô / giây · ô / đời ở zw) cộng vào giá trị ramp → sọc sáng chạy bên trong hình (năng lượng, nước, mật).
//   DISTORT  méo UV bằng noise chảy (_Dist: x biên độ theo khung, y cỡ ô, z chảy / giây, w chảy / đời) → mép + thân gợn sống.
//   APPEAR   quét hiện theo hướng _AppDir (xy, trong khung 0–1, trỏ về ĐẦU hình): _Appear 0 → 1 đầu hình lao ra; _Tail 0 → 1 đuôi rút theo
//            về phía đầu. Mép quét gợn noise (_AppSoft) + dải mép nóng ở đầu (_HeadW). Kit đặt _Appear / _Tail theo tuổi.
//   DISSOLVE từ _DisFrom: ăn mòn noise (trộn độ sáng texture: phần tối tan trước) với dải mép _EdgeCol.
// _Additive 0 = alpha, 1 = cộng sáng (premultiplied) — cùng shader cho lớp đế và lớp sáng. Quay tay: global _FxCaptureTime. Built-in RP, target 3.0.
Shader "VfxCore/FX/Shape"
{
    Properties
    {
        [MainTexture] _MainTex ("Hình (xám, alpha = hình)", 2D) = "white" {}
        _ColDeep ("Sâu", Color) = (0.2, 0.15, 0.45, 1)
        _ColBody ("Thân", Color) = (0.35, 0.55, 1, 1)
        _ColLight ("Sáng", Color) = (0.6, 0.9, 1, 1)
        _ColHot ("Nóng", Color) = (1, 1, 1, 1)
        _Steps ("Ngưỡng sâu→thân · thân→sáng · sáng→nóng", Vector) = (0.3, 0.6, 0.86, 0)
        _TexCol ("Giữ màu texture (0/1)", Range(0, 1)) = 0
        _Bright ("Độ sáng", Range(0, 3)) = 1
        _Alpha ("Độ đục", Range(0, 2)) = 1
        _Additive ("Cộng sáng", Range(0, 1)) = 0
        _Age ("Tuổi", Range(0, 1)) = 0
        _Seed ("Ngẫu nhiên", Float) = 0
        _Flow ("Noise chảy: xy hướng · z ô/giây · w ô/đời", Vector) = (1, 0, 1.5, 1)
        _FlowAmt ("Biên độ noise chảy vào ramp", Range(0, 1)) = 0.25
        _FlowScale ("Cỡ ô noise chảy", Range(0.5, 12)) = 3
        _Dist ("Méo: x biên độ · y cỡ ô · z chảy/giây · w chảy/đời", Vector) = (0.015, 3, 1.2, 0.6)
        _AppDir ("Hướng hiện (xy, trỏ về đầu hình)", Vector) = (1, 0, 0, 0)
        _Appear ("Đầu hiện tới (0–1)", Range(0, 1.2)) = 1
        _Tail ("Đuôi rút tới (0–1)", Range(0, 1.2)) = 0
        _AppSoft ("Gợn mép quét", Range(0, 0.4)) = 0.12
        _HeadW ("Dải nóng ở mép đầu", Range(0, 0.3)) = 0.06
        _Streak ("Sọc chạy ngược hướng đầu: x mạnh · y kéo dài · z tốc/giây · w ngưỡng", Vector) = (0, 5, 3, 0.55)
        _EdgeEat ("Ăn mép liên tục (tan tủa suốt đời)", Range(0, 0.8)) = 0
        _Erode ("Tan chạy ngược: x ăn ở đuôi · y ăn ở đầu · z cuộn/giây về đuôi (âm = về đầu) · w kéo dài sợi", Vector) = (0, 0, 2, 3)
        _ErodeMode ("Kiểu tan: 0 sợi xé · 1 vết cắn tròn (lửa)", Range(0, 1)) = 0
        _ErodeScale ("Cỡ ô tan", Range(1, 20)) = 6
        _DisFrom ("Bắt đầu tan (tuổi)", Range(0, 1)) = 0.6
        _DisScale ("Cỡ ô noise tan", Range(0.5, 16)) = 5
        _EdgeCol ("Mép tan / mép đầu", Color) = (1, 1, 1, 1)
        _EdgeW ("Rộng mép tan", Range(0, 0.3)) = 0.07
        _UVRect ("Khung trong atlas", Vector) = (0, 0, 1, 1)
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
            #include "UnityCG.cginc"

            sampler2D _MainTex;
            float4 _MainTex_ST;
            half4 _ColDeep, _ColBody, _ColLight, _ColHot, _EdgeCol;
            float4 _Steps, _Flow, _Dist, _AppDir, _UVRect, _Streak;
            half _EdgeEat, _ErodeMode, _ErodeScale;
            float4 _Erode;
            half _TexCol, _Bright, _Alpha, _Additive, _Age, _FlowAmt, _FlowScale, _Appear, _Tail, _AppSoft, _HeadW, _DisFrom, _DisScale, _EdgeW;
            float _Seed;
            float _FxCaptureTime;

            struct appdata
            {
                float4 vertex : POSITION;
                fixed4 color : COLOR;
                float4 uv : TEXCOORD0;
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
                return lerp(lerp(hash21(i), hash21(i + float2(1, 0)), f.x), lerp(hash21(i + float2(0, 1)), hash21(i + float2(1, 1)), f.x), f.y);
            }

            float pnoise (float2 p)
            {
                return vnoise(p) * 0.68 + vnoise(p * 2.03 + 5.3) * 0.32;
            }

            half cstep (half edge, half x, half aa)
            {
                return smoothstep(edge - aa, edge + aa, x);
            }

            half4 frag (v2f i) : SV_Target
            {
                half age = saturate(max(i.uv.z, _Age));
                float t = _Time.y + _FxCaptureTime;
                float sd = _Seed + i.uv.w * 37.0;
                float2 lp = (i.uv.xy - _UVRect.xy) / max(_UVRect.zw, 1e-5);
                float2 fd = normalize(_Flow.xy + 1e-5);

                // méo
                float2 dq = lp * _Dist.y - fd * (_Dist.z * t + _Dist.w * age) + sd;
                float2 uv = i.uv.xy + (float2(pnoise(dq), pnoise(dq + 7.7)) - 0.5) * 2 * _Dist.x * _UVRect.zw;
                half4 tex = tex2D(_MainTex, uv);
                half lum = dot(tex.rgb, half3(0.299, 0.587, 0.114));
                half a = tex.a;

                // noise chảy vào ramp
                float2 fq = lp * _FlowScale - fd * (_Flow.z * t + _Flow.w * age) + sd * 1.7;
                half fn = pnoise(fq);
                half v = saturate(lum + (fn - 0.5) * 2 * _FlowAmt);
                float2 ad = normalize(_AppDir.xy + 1e-5);
                float2 pd = float2(-ad.y, ad.x);
                float along = dot(lp - 0.5, ad), across = dot(lp - 0.5, pd);
                // sọc kéo dài theo hướng đầu, chạy ngược về đuôi (fake chuyển động trong thân)
                half sn = pnoise(float2(along * 2.2 + t * _Streak.z + age * (_Streak.z < 0 ? -2.0 : 2.0), across * _Streak.y) + sd * 1.3); // z < 0: chạy về đầu (lửa bốc lên)
                half sb = smoothstep(_Streak.w, _Streak.w + 0.14, sn) * _Streak.x;
                v = saturate(v + (sb - 0.45 * _Streak.x) * 0.36); // sọc 2 chiều: dải sáng xen dải tối → thấy rõ dòng chạy
                half aa = max(fwidth(v), 1e-4) * 1.2 + 1e-4;
                half3 col = _ColDeep.rgb;
                col = lerp(col, _ColBody.rgb, cstep(_Steps.x, v, aa));
                col = lerp(col, _ColLight.rgb, cstep(_Steps.y, v, aa));
                col = lerp(col, _ColHot.rgb, cstep(_Steps.z, v, aa));
                col = lerp(col, tex.rgb * _ColBody.rgb * (1 + (fn - 0.5) * _FlowAmt), _TexCol);

                // hiện / rút theo hướng
                half proj = dot(lp - 0.5, ad) / (abs(ad.x) * 0.5 + abs(ad.y) * 0.5) * 0.5 + 0.5; // 0 đuôi → 1 đầu
                half an = (pnoise(lp * 6 + sd * 3.1) - 0.5) * _AppSoft;
                half head = _Appear * (1 + _AppSoft) - proj + an;
                half tail = proj - (_Tail * (1 + _AppSoft) - _AppSoft) + an;
                half aaH = max(fwidth(head), 1e-4) + 1e-4;
                half shown = cstep(0, head, aaH) * cstep(0, tail, aaH);
                half hb = (1 - cstep(_HeadW, head, aaH)) * shown * step(_Appear, 0.999);
                col = lerp(col, _EdgeCol.rgb, hb * _EdgeCol.a);
                a *= shown;
                // ăn mép liên tục: phần tối (mép, dải bóng) tan tủa theo noise chạy, lõi sáng sống lâu
                if (_EdgeEat > 0)
                {
                    half en = pnoise(float2(along * 5 + t * _Streak.z * 0.8, across * 7) + sd * 2.9);
                    half ev = en * 0.62 + lum * 0.55;
                    half aaE = max(fwidth(ev), 1e-4) * 1.2 + 1e-4;
                    half ek = cstep(_EdgeEat, ev, aaE);
                    col = lerp(col, _EdgeCol.rgb, (1 - cstep(_EdgeEat + 0.05, ev, aaE)) * ek * 0.7);
                    a *= ek;
                }

                // TAN CHẠY NGƯỢC (panning erosion): noise cuộn về phía đuôi theo thời gian, ngưỡng ăn tăng dần từ đầu → đuôi,
                // thân xé thành sợi / mảnh tủa về sau liên tục (0 sợi xé dọc hướng · 1 vết cắn tròn như lửa tan).
                if (_Erode.x + _Erode.y > 0)
                {
                    half eat = lerp(_Erode.x, _Erode.y, saturate(proj)) + age * 0.15;
                    float2 q = float2(along * _ErodeScale / max(_Erode.w, 0.3) + t * _Erode.z + age * (_Erode.z < 0 ? -1.5 : 1.5), across * _ErodeScale) + sd * 1.7; // z < 0: cuộn về đầu (lửa: vết cắn bốc lên)
                    half ev;
                    if (_ErodeMode < 0.5)
                    {
                        ev = pnoise(q) * 0.8 + pnoise(q * float2(0.5, 2.1) + 3.3) * 0.2;
                    }
                    else
                    {
                        float2 ip = floor(q), fp = frac(q);
                        float dmin = 9;
                        for (int yy = -1; yy <= 1; yy++)
                        for (int xx = -1; xx <= 1; xx++)
                        {
                            float2 g = float2(xx, yy);
                            float h = hash21(ip + g + 11.7);
                            float2 o = float2(hash21(ip + g), hash21(ip + g + 5.1));
                            float d = length(g + o - fp) / (0.35 + 0.65 * h);
                            dmin = min(dmin, d);
                        }
                        ev = saturate(dmin * 0.75);
                    }
                    ev = ev * 0.8 + lum * 0.2;
                    half aaR = max(fwidth(ev), 1e-4) * 1.3 + 1e-4;
                    half ek = cstep(eat, ev, aaR);
                    col = lerp(col, _EdgeCol.rgb, (1 - cstep(eat + 0.06, ev, aaR)) * ek * 0.85);
                    a *= ek;
                }

                // tan
                half dn = pnoise(lp * _DisScale + sd * 2.3 - fd * age * 0.6);
                half dv = dn * 0.75 + lum * 0.25;
                half th = saturate((age - _DisFrom) / max(1.0 - _DisFrom, 1e-3)) * 1.02;
                half aaD = max(fwidth(dv), 1e-4) * 1.2 + 1e-4;
                half keep = th > 0 ? cstep(th, dv, aaD) : 1;
                half band = th > 0 ? (1 - cstep(th + _EdgeW, dv, aaD)) * keep : 0;
                col = lerp(col, _EdgeCol.rgb, band * _EdgeCol.a);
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
