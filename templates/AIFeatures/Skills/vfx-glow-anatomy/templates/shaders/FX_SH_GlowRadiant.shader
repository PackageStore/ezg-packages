// Unified Soft / Hard-Edge / Hybrid Radiant Glow shader (Unity UI Canvas + 2D/2.5D/3D Sprite/Quad).
// Combines L1 Back Contrast Backing (alpha-blend) + L2 Inverse-Square Soft Halo (3-stop hue ramp)
// + L3 Uneven 2-layer Counter-Drifting Radiant Rays (Soft or Hard-Edge) in ONE draw call (PMA blend).
// Modes:
//   SOFT        Smooth radial halo + feathered uneven radiant rays (RPG / fantasy / atmospheric).
//   HARDRAYS    Crisp anti-aliased uneven wedge rays WITH smooth radial gradient + subtle ambient glue.
//   HYBRID      Soft radial halo + crisp hard-edge gradient rays (high readability at 48-64px + luminous).
//   CELSTEPPED  2-3 step graphic concentric halo WITH internal radial luminance gradient + soft outer bleed.
//   FRONTWRAP   Low-alpha edge-weighted front light wrap veil placed IN FRONT of the object (8-22%).
//   LOOTBEAM    Vertical drop-on-floor light pillar (soft or crisp sides, fades smoothly at BOTH base & tip).
// Zero quad clipping (hits 0 before r=0.96), zero atan2 seams, 8-bit dither, Unity UI RectMask2D/Stencil,
// CanvasGroup alpha safe (PMA), offline-capture safe via global _FxCaptureTime. Built-in RP, target 3.0.
Shader "VfxCore/FX/GlowRadiant"
{
    Properties
    {
        [PerRendererData] _MainTex ("Sprite / White Quad", 2D) = "white" {}
        [KeywordEnum(Soft, HardRays, Hybrid, CelStepped, FrontWrap, LootBeam)] _Mode ("Glow Mode", Float) = 0

        _ColDeep  ("L1 Backing (Alpha Deep)", Color) = (0.54, 0.23, 0.02, 1)
        _ColOuter ("L2/L3 Outer Hue", Color)         = (0.91, 0.42, 0.06, 1)
        _ColMid   ("L2/L3 Body Hue", Color)          = (1.00, 0.78, 0.24, 1)
        _ColCore  ("L2/L3 Hot Core", Color)          = (1.00, 0.97, 0.84, 1)

        _BackingStr ("L1 Alpha Backing Strength", Range(0, 1)) = 0.65
        _HaloStr    ("L2 Halo Intensity", Range(0, 2.5))       = 1.00
        _HaloK      ("L2 Inverse-Square Steepness", Range(2, 18)) = 8.5
        _RayStr     ("L3 Radiant Rays Intensity", Range(0, 2)) = 0.80
        _RayLayers  ("L3 Ray Layers (0/1/2)", Range(0, 2))     = 2
        _RayCrisp   ("L3 Hard Edge Width (rad)", Range(0.008, 0.12)) = 0.018

        _Motion ("x:Speed1 y:Speed2 z:BreathHz w:BreathAmp", Vector) = (0.14, -0.09, 0.33, 0.06)
        _Layout ("x:Aspect(W/H) y:CenterX z:CenterY w:BeamCrisp(0=soft,1=hard)", Vector) = (1, 0, 0, 0)
        _GlowAdd ("L2/L3 Additive Factor (1=Add, 0=Alpha)", Range(0, 1)) = 0.92
        _Dither ("8-bit Anti-Banding Dither", Range(0, 1)) = 1.0

        // Unity UI Mask & RectMask2D support
        [HideInInspector] _StencilComp ("Stencil Comparison", Float) = 8
        [HideInInspector] _Stencil ("Stencil ID", Float) = 0
        [HideInInspector] _StencilOp ("Stencil Operation", Float) = 0
        [HideInInspector] _StencilWriteMask ("Stencil Write Mask", Float) = 255
        [HideInInspector] _StencilReadMask ("Stencil Read Mask", Float) = 255
        [HideInInspector] _ColorMask ("Color Mask", Float) = 15
    }

    SubShader
    {
        Tags
        {
            "Queue" = "Transparent"
            "IgnoreProjector" = "True"
            "RenderType" = "Transparent"
            "PreviewType" = "Plane"
            "CanUseSpriteAtlas" = "True"
        }

        Stencil
        {
            Ref [_Stencil]
            Comp [_StencilComp]
            Pass [_StencilOp]
            ReadMask [_StencilReadMask]
            WriteMask [_StencilWriteMask]
        }

        // Premultiplied Alpha: L1 backing acts as alpha-blend (a > 0) while L2/L3 glow can be additive (a -> 0) in 1 pass.
        Blend One OneMinusSrcAlpha
        Cull Off
        Lighting Off
        ZWrite Off
        ZTest [unity_GUIZTestMode]
        ColorMask [_ColorMask]

        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #pragma multi_compile_local _MODE_SOFT _MODE_HARDRAYS _MODE_HYBRID _MODE_CELSTEPPED _MODE_FRONTWRAP _MODE_LOOTBEAM
            #pragma multi_compile_local _ UNITY_UI_CLIP_RECT

            #include "UnityCG.cginc"
            #include "UnityUI.cginc"

            sampler2D _MainTex;
            float4 _ClipRect;

            half4 _ColDeep, _ColOuter, _ColMid, _ColCore;
            half _BackingStr, _HaloStr, _HaloK, _RayStr, _RayLayers, _RayCrisp, _GlowAdd, _Dither;
            float4 _Motion, _Layout;
            float _FxCaptureTime;

            struct appdata
            {
                float4 vertex : POSITION;
                fixed4 color  : COLOR;
                float2 uv     : TEXCOORD0;
            };

            struct v2f
            {
                float4 pos      : SV_POSITION;
                half4  color    : COLOR;
                float2 uv       : TEXCOORD0;
                float4 worldPos : TEXCOORD1;
            };

            v2f vert (appdata v)
            {
                v2f o;
                o.worldPos = v.vertex;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.color = v.color;
                o.uv = v.uv;
                return o;
            }

            half3 Ramp3 (half v)
            {
                half t1 = smoothstep(0.0, 0.55, v);
                half t2 = smoothstep(0.55, 1.0, v);
                half3 c = lerp(_ColOuter.rgb, _ColMid.rgb, t1);
                return lerp(c, _ColCore.rgb, t2);
            }

            half EvalBacking (float r)
            {
                return pow(1.0 - smoothstep(0.0, 0.96, r), 1.5) * _BackingStr;
            }

            half EvalHalo (float r)
            {
                half invSq = 1.0 / (1.0 + _HaloK * r * r);
                half edge = pow(1.0 - smoothstep(0.45, 0.96, r), 1.85);
                return saturate(invSq * edge);
            }

            // Seam-free shortest angular distance in [0, pi]
            float AngDist (float a, float b)
            {
                float d = a - b;
                return abs(atan2(sin(d), cos(d)));
            }

            // Soft feathered uneven rays (angular distortion -> thick/thin, staggered lengths)
            half EvalSoftRays (float r, float theta, float t)
            {
                if (_RayLayers < 0.5 || _RayStr <= 0.001) return 0;
                half innerFade = smoothstep(0.08, 0.24, r);
                float a1 = theta + t * _Motion.x;
                a1 = a1 + 0.36 * sin(a1 * 2.0 + 0.4) + 0.22 * sin(a1 * 5.0 - 0.68);
                half w1 = 0.54 * sin(a1 * 7.0 + 0.4) + 0.28 * sin(a1 * 4.0 - 0.24) + 0.18 * sin(a1 * 11.0 + 0.52);
                half ray1 = pow(saturate(w1 * 0.5 + 0.5), 2.4);
                half len1 = 0.78 + 0.20 * (0.5 + 0.5 * sin(a1 * 3.0 + 0.84));
                half v = ray1 * pow(1.0 - smoothstep(0.25, len1, r), 1.45);

                if (_RayLayers >= 1.5)
                {
                    float a2 = theta + t * _Motion.y;
                    a2 = a2 + 0.36 * sin(a2 * 2.0 + 2.3) + 0.22 * sin(a2 * 5.0 - 3.91);
                    half w2 = 0.54 * sin(a2 * 11.0 + 2.3) + 0.28 * sin(a2 * 8.0 - 1.38) + 0.18 * sin(a2 * 15.0 + 2.99);
                    half ray2 = pow(saturate(w2 * 0.5 + 0.5), 2.4);
                    half len2 = 0.78 + 0.20 * (0.5 + 0.5 * sin(a2 * 3.0 + 4.83));
                    v = v * 0.70 + ray2 * pow(1.0 - smoothstep(0.25, len2, r), 1.45) * 0.56;
                }
                half edgeGuard = 1.0 - smoothstep(0.86, 0.98, r);
                return saturate(v * innerFade * edgeGuard * _RayStr);
            }

            // Hard-edge anti-aliased uneven wedge rays WITH smooth radial gradient to 0 at tip
            half EvalHardWedge (float r, float ang, float cDeg, float hwDeg, float rLen)
            {
                float da = AngDist(ang, cDeg * 0.01745329);
                float hw = (hwDeg * 0.01745329) * (0.72 + 0.42 * saturate(r));
                float aa = _RayCrisp / max(r * 2.2, 0.25);
                half side = 1.0 - smoothstep(hw - aa, hw + aa, da);
                half radGrad = pow(1.0 - smoothstep(0.10, rLen, r), 1.45);
                return side * radGrad;
            }

            half EvalHardRays (float r, float theta, float t)
            {
                if (_RayLayers < 0.5 || _RayStr <= 0.001) return 0;
                half innerFade = smoothstep(0.05, 0.18, r);
                float a1 = theta + t * _Motion.x;
                // 8 staggered thick/thin, long/med/short wedges (never uniform pinwheel)
                half v1 = 0;
                v1 = max(v1, EvalHardWedge(r, a1,  12.0, 11.5, 0.94));
                v1 = max(v1, EvalHardWedge(r, a1,  48.0,  4.4, 0.72));
                v1 = max(v1, EvalHardWedge(r, a1,  78.0,  8.0, 0.86));
                v1 = max(v1, EvalHardWedge(r, a1, 122.0, 12.8, 0.96));
                v1 = max(v1, EvalHardWedge(r, a1, 162.0,  4.0, 0.65));
                v1 = max(v1, EvalHardWedge(r, a1, 200.0,  9.5, 0.88));
                v1 = max(v1, EvalHardWedge(r, a1, 246.0,  5.2, 0.75));
                v1 = max(v1, EvalHardWedge(r, a1, 286.0, 11.8, 0.93));
                v1 = max(v1, EvalHardWedge(r, a1, 330.0,  7.4, 0.82));

                half v = v1 * 0.88;
                if (_RayLayers >= 1.5)
                {
                    float a2 = theta + t * _Motion.y;
                    half v2 = 0;
                    v2 = max(v2, EvalHardWedge(r, a2,  30.0,  9.0, 0.84));
                    v2 = max(v2, EvalHardWedge(r, a2, 102.0, 10.8, 0.88));
                    v2 = max(v2, EvalHardWedge(r, a2, 178.0,  7.2, 0.78));
                    v2 = max(v2, EvalHardWedge(r, a2, 262.0, 10.0, 0.86));
                    v2 = max(v2, EvalHardWedge(r, a2, 344.0,  6.2, 0.74));
                    v = saturate(v + v2 * 0.48);
                }
                half edgeGuard = 1.0 - smoothstep(0.90, 0.98, r);
                return saturate(v * innerFade * edgeGuard * _RayStr);
            }

            // Screen-space dither (+-0.5/255) to eliminate 8-bit concentric banding on mobile
            half ScreenDither (float2 screenPos)
            {
                float n = frac(sin(dot(floor(screenPos), float2(12.9898, 78.233))) * 43758.5453);
                return (n - 0.5) * (1.0 / 255.0) * _Dither;
            }

            half4 frag (v2f i) : SV_Target
            {
                float t = _Time.y + _FxCaptureTime;
                float breath = 1.0 + _Motion.w * sin(t * _Motion.z * 6.2831853);

                // Aspect-corrected centered coordinates in [-1, 1]
                float2 p = (i.uv - 0.5 - _Layout.yz) * 2.0;
                p.x *= max(_Layout.x, 0.01);
                float r = length(p);
                float theta = atan2(p.y, p.x);

                half backA = 0;
                half glowVal = 0;
                half3 glowCol = 0;

                #if defined(_MODE_SOFT)
                    backA = EvalBacking(r / (1.08 * breath));
                    half hl = EvalHalo(r / (0.88 * breath)) * _HaloStr;
                    half ry = EvalSoftRays(r / (1.14 * breath), theta, t);
                    glowCol = Ramp3(saturate(hl)) * hl + Ramp3(saturate(ry * 0.9)) * ry;
                    glowVal = saturate(hl + ry);

                #elif defined(_MODE_HARDRAYS)
                    backA = EvalBacking(r / (1.06 * breath));
                    half amb = EvalHalo(r / breath) * (_HaloStr * 0.50);
                    half hr = EvalHardRays(r / (1.06 * breath), theta, t);
                    glowCol = Ramp3(saturate(amb)) * amb + Ramp3(saturate(hr * 0.95)) * hr;
                    glowVal = saturate(amb + hr);

                #elif defined(_MODE_HYBRID)
                    backA = EvalBacking(r / (1.08 * breath));
                    half amb = EvalHalo(r / (0.94 * breath)) * (_HaloStr * 0.85);
                    half hr = EvalHardRays(r / (1.10 * breath), theta, t);
                    glowCol = Ramp3(saturate(amb)) * amb + Ramp3(saturate(hr * 0.92)) * hr;
                    glowVal = saturate(amb + hr);

                #elif defined(_MODE_CELSTEPPED)
                    backA = EvalBacking(r / (1.04 * breath));
                    float rn = r / breath;
                    float aa = max(fwidth(rn), 0.012);
                    half dOut = 1.0 - smoothstep(0.76 - aa, 0.76 + aa, rn);
                    half dMid = 1.0 - smoothstep(0.56 - aa, 0.56 + aa, rn);
                    half dCor = 1.0 - smoothstep(0.36 - aa, 0.36 + aa, rn);
                    half gCel = dOut * saturate(1.0 - rn / 0.80) * 0.36
                              + dMid * saturate(1.0 - rn / 0.62) * 0.48
                              + dCor * saturate(1.0 - rn / 0.44) * 0.52;
                    half bleed = EvalHalo(rn * 0.96) * 0.32;
                    half total = (gCel + bleed) * _HaloStr;
                    glowCol = Ramp3(saturate(total * 0.9)) * total;
                    glowVal = saturate(total);

                #elif defined(_MODE_FRONTWRAP)
                    // Low-alpha front light wrap placed in front of the object (default ~12-20% via vertex alpha or _HaloStr)
                    half veil = EvalHalo(r / (0.95 * breath)) * _HaloStr;
                    half edgeBias = smoothstep(0.15, 0.65, r);
                    half v = veil * (0.35 + 0.65 * edgeBias);
                    glowCol = lerp(_ColMid.rgb, _ColCore.rgb, 0.35) * v;
                    glowVal = saturate(v);

                #elif defined(_MODE_LOOTBEAM)
                    // Vertical drop-on-floor light pillar: UV.y 0=base, 1=top; fades smoothly at BOTH ends.
                    float hNorm = saturate(i.uv.y);
                    float dx = abs(i.uv.x - 0.5) * 2.0;
                    float vFade = smoothstep(0.0, 0.14, hNorm) * pow(1.0 - smoothstep(0.22, 1.0, hNorm), 1.45);
                    float halfW = lerp(0.36, 0.66, hNorm);
                    half beamSoft = exp(-pow(dx / max(halfW * 0.65, 0.05), 2.0) * 2.4);
                    float aaB = max(fwidth(dx), 0.015);
                    half beamHard = (1.0 - smoothstep(halfW - aaB, halfW + aaB, dx)) * 0.55
                                  + (1.0 - smoothstep(halfW * 0.42 - aaB, halfW * 0.42 + aaB, dx)) * 0.55;
                    half shimmer = 0.78 + 0.22 * sin(dx * 8.0 + sin(dx * 3.5) - t * 2.0);
                    half beam = lerp(beamSoft * shimmer, beamHard, saturate(_Layout.w)) * vFade;
                    backA = saturate(beam * _BackingStr);
                    half gBeam = beam * _HaloStr;
                    glowCol = Ramp3(saturate(gBeam)) * gBeam;
                    glowVal = saturate(gBeam);
                #endif

                // Safe alpha backing hue (lifted slightly toward outer hue so it never turns murky black)
                half3 safeDeep = lerp(_ColDeep.rgb, _ColOuter.rgb, 0.25);

                // Premultiplied Alpha composition in 1 pass:
                // RGB = Backing(alpha) + Glow(premul); A = BackingA + GlowA*(1 - _GlowAdd)
                half3 rgb = safeDeep * backA + glowCol * i.color.rgb;
                half outA = saturate(backA + glowVal * (1.0 - _GlowAdd));

                // Apply UI CanvasGroup / SpriteRenderer vertex alpha cleanly in PMA space
                half va = i.color.a;
                rgb = (rgb + ScreenDither(i.pos.xy) * saturate(backA + glowVal)) * va;
                outA *= va;

                #ifdef UNITY_UI_CLIP_RECT
                    half clipMask = UnityGet2DClipping(i.worldPos.xy, _ClipRect);
                    rgb *= clipMask;
                    outA *= clipMask;
                #endif

                return half4(max(rgb, 0), outA);
            }
            ENDCG
        }
    }
}
