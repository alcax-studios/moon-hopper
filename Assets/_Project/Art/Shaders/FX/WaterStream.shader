// A falling stream of water (a running tap): transparent, reflecting the room (reflection probes) with a bright
// fresnel edge, streaks and ripples scrolling down it, thinning to the edges. Mesh UV: u around, v along the stream
// (0 at the spout, 1 where it lands).
Shader "Alcax/Water Stream"
{
    Properties
    {
        _Tint ("Tint", Color) = (0.78, 0.88, 0.92, 1)
        _Opacity ("Opacity", Range(0, 1)) = 0.45
        _Speed ("Fall speed (uv/s)", Float) = 2.6
        _Streaks ("Streak density", Float) = 14
        _Reflect ("Reflection", Range(0, 2)) = 1.1
    }
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            CBUFFER_START(UnityPerMaterial)
            float4 _Tint; float _Opacity, _Speed, _Streaks, _Reflect;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float2 uv : TEXCOORD0; };
            struct Varyings { float4 positionCS : SV_POSITION; float3 positionWS : TEXCOORD0; float3 normalWS : TEXCOORD1; float2 uv : TEXCOORD2; };

            Varyings vert(Attributes v)
            {
                Varyings o;
                o.positionWS = TransformObjectToWorld(v.positionOS.xyz);
                o.positionCS = TransformWorldToHClip(o.positionWS);
                o.normalWS = TransformObjectToWorldNormal(v.normalOS);
                o.uv = v.uv;
                return o;
            }

            float hash(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
            float noise(float2 p) { float2 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
                return lerp(lerp(hash(i), hash(i + float2(1, 0)), f.x), lerp(hash(i + float2(0, 1)), hash(i + 1), f.x), f.y); }

            half4 frag(Varyings i, bool front : SV_IsFrontFace) : SV_Target
            {
                float3 n = normalize(i.normalWS) * (front ? 1 : -1);
                float3 vdir = normalize(GetWorldSpaceViewDir(i.positionWS));
                float ndv = saturate(abs(dot(n, vdir)));
                float fres = pow(1 - ndv, 3);
                // streaks and ripples falling down the stream (faster lower down: it accelerates)
                float t = _Time.y * _Speed;
                float v = i.uv.y + i.uv.y * i.uv.y * 0.6;
                float s = noise(float2(i.uv.x * _Streaks, v * 6 - t * 3)) * 0.6 + noise(float2(i.uv.x * _Streaks * 2.3, v * 15 - t * 5.5)) * 0.4;
                float ripple = smoothstep(0.55, 0.9, s);
                float3 refl = GlossyEnvironmentReflection(reflect(-vdir, n), i.positionWS, 0.05, 1) * _Reflect;
                float3 col = _Tint.rgb * 0.35 + refl * (0.35 + fres) + ripple * 0.35;
                float a = _Opacity * (0.55 + fres * 0.9 + ripple * 0.5);
                a *= smoothstep(0.0, 0.06, i.uv.y) * (1 - smoothstep(0.93, 1.0, i.uv.y) * 0.5);   // (soft at the spout and where it lands)
                return half4(col, saturate(a));
            }
            ENDHLSL
        }
    }
}
