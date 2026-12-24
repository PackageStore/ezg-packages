// Nước khối chạy. Theo ref (ref-notes/ult_water_wave.md): khối nước vòm trượt trên sân, thân hơi trong, vân caustic dạng LƯỚI
// TẾ BÀO trắng sáng chạy liên tục, viền sáng ở mép trên (fresnel giả từ độ mềm alpha), đáy đậm dần về xanh sâu, mép trước có dải bọt; tan bằng
// noise + sẫm lại lúc hết. Hình = _MainTex mềm (alpha 1 ở lõi → 0 ở mép, gradient dày ~20 % — kit tự vẽ mask vòm); màu theo ramp của chiêu.
//   _Cell    x cỡ ô caustic · y chạy / giây (ngược hướng sóng) · z méo ô · w độ dày đường vân
//   _Flow    xy hướng sóng trong khung (0–1) — vân + bọt chạy ngược hướng này (sóng tiến về +flow)
//   _Body    x độ đục thân · y độ đục viền · z độ rộng viền (theo alpha mềm) · w đậm đáy (0–1)
//   _Foam    x độ rộng dải bọt mép trước · y mạnh · z noise bọt
// _Age 0–1 (MPB): sau _DisFrom tan noise mép sáng + sẫm. Quay tay: global _FxCaptureTime. Built-in RP, target 3.0.
Shader "VfxCore/FX/Water"
{
    Properties
    {
        [MainTexture] _MainTex ("Mask mềm", 2D) = "white" {}
        _ColDeep ("Sâu (đáy, mép tối)", Color) = (0.1, 0.3, 0.75, 1)
        _ColBody ("Thân", Color) = (0.2, 0.68, 1, 1)
        _ColLight ("Sáng (viền)", Color) = (0.6, 0.92, 1, 1)
        _ColHot ("Vân / bọt", Color) = (1, 1, 1, 1)
        _Cell ("Caustic: cỡ · chạy/s · méo · dày", Vector) = (3.4, 0.5, 0.45, 0.035)
        _Flow ("Hướng sóng (xy)", Vector) = (1, 0, 0, 0)
        _Body ("Đục thân · đục viền · rộng viền · đậm đáy", Vector) = (0.82, 1, 0.28, 0.5)
        _Foam ("Bọt: rộng · mạnh · noise · cao dải bọt chân", Vector) = (0.12, 1, 6, 0.1)
        _Alpha ("Độ đục", Range(0, 2)) = 1
        _Age ("Tuổi", Range(0, 1)) = 0
        _Seed ("Ngẫu nhiên", Float) = 0
        _DisFrom ("Bắt đầu tan", Range(0, 1)) = 0.7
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
            half4 _ColDeep, _ColBody, _ColLight, _ColHot;
            float4 _Cell, _Flow, _Body, _Foam, _UVRect;
            half _Alpha, _Age, _DisFrom;
            float _Seed, _FxCaptureTime;

            struct appdata { float4 vertex : POSITION; fixed4 color : COLOR; float4 uv : TEXCOORD0; };
            struct v2f { float4 pos : SV_POSITION; half4 color : COLOR; float4 uv : TEXCOORD0; };

            v2f vert (appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.color = v.color;
                o.uv = float4(TRANSFORM_TEX(v.uv.xy, _MainTex), v.uv.zw);
                return o;
            }

            float2 hash22 (float2 p)
            {
                p = float2(dot(p, float2(127.1, 311.7)), dot(p, float2(269.5, 183.3)));
                return frac(sin(p) * 43758.5453);
            }

            float hash21 (float2 p)
            {
                p = frac(p * float2(123.34, 456.21));
                p += dot(p, p + 45.32);
                return frac(p.x * p.y);
            }

            float vnoise (float2 p)
            {
                float2 i = floor(p), f = frac(p);
                f = f * f * (3 - 2 * f);
                return lerp(lerp(hash21(i), hash21(i + float2(1, 0)), f.x), lerp(hash21(i + float2(0, 1)), hash21(i + float2(1, 1)), f.x), f.y);
            }

            // khoảng cách tới biên ô voronoi (F2 − F1) — đường vân caustic; điểm ô lắc theo thời gian
            float cellEdge (float2 p, float t)
            {
                float2 ip = floor(p), fp = frac(p);
                float d1 = 8, d2 = 8;
                for (int y = -1; y <= 1; y++)
                for (int x = -1; x <= 1; x++)
                {
                    float2 g = float2(x, y);
                    float2 o = hash22(ip + g);
                    o = 0.5 + 0.42 * sin(t + 6.2831 * o);
                    float d = length(g + o - fp);
                    if (d < d1) { d2 = d1; d1 = d; }
                    else if (d < d2) d2 = d;
                }
                return d2 - d1;
            }

            half4 frag (v2f i) : SV_Target
            {
                half age = saturate(max(i.uv.z, _Age));
                float t = _Time.y + _FxCaptureTime;
                float sd = _Seed + i.uv.w * 31.0;
                float2 lp = (i.uv.xy - _UVRect.xy) / max(_UVRect.zw, 1e-5);
                float2 fd = normalize(_Flow.xy + 1e-5);
                half m = tex2D(_MainTex, i.uv.xy).a;            // 1 lõi → 0 mép (mềm)
                if (m <= 0.002) return 0;

                // caustic: ô voronoi méo bằng noise, chạy ngược hướng sóng
                float2 cp = lp * _Cell.x * float2(1.6, 1) + fd * _Cell.y * t + sd;
                cp += (float2(vnoise(cp * 0.7 + 3.1), vnoise(cp * 0.7 + 8.3)) - 0.5) * _Cell.z * 2;
                float e = cellEdge(cp, t * 1.3 + sd);
                half aaE = max(fwidth(e), 1e-4) * 1.2;
                half ln1 = 1 - smoothstep(_Cell.w - aaE, _Cell.w + aaE, e);
                half glow = exp(-e / max(_Cell.w * 3.0, 1e-3)) * 0.55; // quầng mềm quanh vân → vân phát sáng, không như vết nứt
                half brk = smoothstep(0.3, 0.6, vnoise(cp * 0.45 + float2(t * 0.25, 0) + sd)); // đứt quãng
                ln1 = max(ln1, glow) * brk;
                // lớp vân thứ 2 nhỏ hơn, nhạt (chiều sâu)
                float e2 = cellEdge(cp * 1.9 + 4.7, t * 1.7 + sd);
                half ln2 = (1 - smoothstep(_Cell.w * 0.8 - aaE, _Cell.w * 0.8 + aaE, e2)) * 0.22 * smoothstep(0.45, 0.7, vnoise(cp * 0.6 + 9.1));

                // viền sáng (fresnel giả): vùng alpha mềm gần mép, đậm hơn ở nửa trên
                half rimW = _Body.z;
                half rim = 1 - smoothstep(0.02, rimW, m);
                half top = saturate(lp.y * 1.6 - 0.2);
                // đáy đậm dần
                half bottom = saturate(1 - lp.y * 2.2) * _Body.w;

                half3 col = _ColBody.rgb;
                col = lerp(col, _ColDeep.rgb, bottom);
                col = lerp(col, _ColLight.rgb, saturate(top - 0.35) * 0.5); // nửa trên sáng dần
                col = lerp(col, _ColLight.rgb, rim * (0.5 + 0.5 * top));
                col = lerp(col, _ColHot.rgb, saturate(ln1 * (0.55 + 0.45 * top) + ln2 * 0.6));

                // bọt mép trước (theo hướng sóng) — dải trắng gợn noise ở rìa phía trước
                half front = dot(lp - 0.5, fd) + 0.5;
                half fn = vnoise(lp * _Foam.z + float2(0, t * 2) + sd);
                half foam = smoothstep(1 - _Foam.x - fn * 0.12, 1 - _Foam.x * 0.3, front) * (1 - smoothstep(0.0, 0.35, m)) * _Foam.y;
                foam += rim * (fn > 0.62 ? 0.6 : 0) * top;
                // dải bọt trắng chân sóng (che vết cắt với mặt đất): bọt gợn noise chạy theo hướng sóng, mép trên lổm nhổm
                half bn = vnoise(float2(lp.x * 9 - t * 3 * fd.x, 1.3) + sd * 2.1);
                half bh = _Foam.w * (0.7 + bn * 0.8);
                half bfoam = (1 - smoothstep(bh - 0.02, bh + 0.02, lp.y)) * step(0.001, _Foam.w);
                half bh2 = vnoise(float2(lp.x * 7 - t * 2.2 * fd.x, 3.7) + sd) * 0.6 + vnoise(float2(lp.x * 19 - t * 3.5 * fd.x, 9.1) + sd) * 0.4;
                bfoam = max(bfoam * 0.85, 1 - smoothstep(_Foam.w * (0.5 + bh2) - 0.015, _Foam.w * (0.5 + bh2) + 0.015, lp.y)); // mép bọt tròn trịa chạy
                foam = max(foam, bfoam);
                col = lerp(col, _ColHot.rgb, saturate(foam));

                half a = lerp(_Body.x, _Body.y, saturate(rim + ln1 * 0.6 + foam));
                a *= smoothstep(0.0, 0.06, m);

                // tan: noise ăn mòn + sẫm dần
                half th = saturate((age - _DisFrom) / max(1 - _DisFrom, 1e-3));
                half dn = vnoise(lp * 5 + sd) * 0.7 + m * 0.3;
                half aaD = max(fwidth(dn), 1e-4) * 1.2;
                half keep = th > 0 ? smoothstep(th - aaD, th + aaD, dn) : 1;
                half band = th > 0 ? (1 - smoothstep(th + 0.06 - aaD, th + 0.06 + aaD, dn)) * keep : 0;
                col = lerp(col, _ColDeep.rgb, th * 0.5);
                col = lerp(col, _ColHot.rgb, band);
                a *= keep;

                col *= i.color.rgb;
                a = saturate(a * i.color.a * _Alpha);
                return half4(col * a, a);
            }
            ENDCG
        }
    }
    Fallback Off
}
