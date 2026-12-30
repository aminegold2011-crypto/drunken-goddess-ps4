// Agent-35 independent reconstruction of game-specific shader "UI/HeartSaturation".
//
// Source of truth (see README.md and evidence/contracts.json):
//  * Properties block, shader name and .meta GUID come from the exported
//    Assets/Shader/UI_HeartSaturation.shader (AssetRipper DummyShaderTextExporter
//    stub). The ORIGINAL SubShader body was NOT exported and is NOT recovered.
//  * Assets/Material/HeartObedience_Mat.mat (only user of this shader) binds the
//    shader with _Saturation: 0, _Color: (1,1,1,1), _ColorMask: 15.
//  * Reception.unity Image "Fill" (fileID 2618) uses that material with sprite
//    "heart inside_Obd_0" (201x169 straight-alpha PNG), Image Type=Filled.
//  * Reception.UI.StatusHeartsUI.Update() computes
//        sat = clamp((obedienceLevel - 1) / 29f, 0, 1)
//        obedienceFillImage.material.SetFloat("_Saturation", sat)
//    so 0 = greyscale (level 1) and 1 = full colour (level 30).
//
// Reconstruction choices (hypotheses, original body unavailable):
//  * UGUI-compatible stencil/colour-mask/clip-rect shader following the Unity 6
//    built-in UI/Default conventions (premultiplied output, Blend One OneMinusSrcAlpha).
//  * _Saturation interpolates between Rec.601 gamma luma and the sampled colour.
//    The project is in Gamma colour space (m_ActiveColorSpace: 0), where Rec.601
//    luma (0.299, 0.587, 0.114) is the conventional desaturation kernel.
//  * Vertex colour * _Color is applied before desaturation; both are white on the
//    only material/scene instance, so ordering has no effect there.
//  * No legacy Sprite/Spine properties (_RendererColor, _EnableExternalAlpha,
//    _ZWrite) are declared; the ones saved in the .mat are stale export data.
Shader "UI/HeartSaturation"
{
    Properties
    {
        [PerRendererData] _MainTex ("Sprite Texture", 2D) = "white" {}
        _Color ("Tint", Vector) = (1,1,1,1)
        _Saturation ("Saturation", Range(0, 1)) = 1
        _StencilComp ("Stencil Comparison", Float) = 8
        _Stencil ("Stencil ID", Float) = 0
        _StencilOp ("Stencil Operation", Float) = 0
        _StencilWriteMask ("Stencil Write Mask", Float) = 255
        _StencilReadMask ("Stencil Read Mask", Float) = 255
        _ColorMask ("Color Mask", Float) = 15
    }

    SubShader
    {
        Tags
        {
            "Queue"="Transparent"
            "IgnoreProjector"="True"
            "RenderType"="Transparent"
            "PreviewType"="Plane"
            "CanUseSpriteAtlas"="True"
        }

        Stencil
        {
            Ref [_Stencil]
            Comp [_StencilComp]
            Pass [_StencilOp]
            ReadMask [_StencilReadMask]
            WriteMask [_StencilWriteMask]
        }

        Cull Off
        Lighting Off
        ZWrite Off
        ZTest [unity_GUIZTestMode]
        Blend One OneMinusSrcAlpha
        ColorMask [_ColorMask]

        Pass
        {
            Name "Default"
        CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 2.0

            #include "UnityCG.cginc"
            #include "UnityUI.cginc"

            #pragma multi_compile_local _ UNITY_UI_CLIP_RECT
            #pragma multi_compile_local _ UNITY_UI_ALPHACLIP

            struct appdata_t
            {
                float4 vertex   : POSITION;
                float4 color    : COLOR;
                float2 texcoord : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct v2f
            {
                float4 vertex        : SV_POSITION;
                fixed4 color         : COLOR;
                float2 texcoord      : TEXCOORD0;
                float4 worldPosition : TEXCOORD1;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            sampler2D _MainTex;
            fixed4 _Color;
            fixed4 _TextureSampleAdd;
            float4 _ClipRect;
            float4 _MainTex_ST;
            float _Saturation;

            v2f vert(appdata_t v)
            {
                v2f OUT;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(OUT);
                OUT.worldPosition = v.vertex;
                OUT.vertex = UnityObjectToClipPos(v.vertex);
                OUT.texcoord = TRANSFORM_TEX(v.texcoord, _MainTex);
                OUT.color = v.color * _Color;
                return OUT;
            }

            fixed4 frag(v2f IN) : SV_Target
            {
                half4 color = IN.color * (tex2D(_MainTex, IN.texcoord) + _TextureSampleAdd);

                // 0 = greyscale (Rec.601 gamma luma), 1 = original sampled colour.
                half luma = dot(color.rgb, half3(0.299, 0.587, 0.114));
                color.rgb = lerp(luma.xxx, color.rgb, saturate(_Saturation));

                #ifdef UNITY_UI_CLIP_RECT
                color.a *= UnityGet2DClipping(IN.worldPosition.xy, _ClipRect);
                #endif

                #ifdef UNITY_UI_ALPHACLIP
                clip(color.a - 0.001);
                #endif

                // Premultiplied output for Blend One OneMinusSrcAlpha (Unity 6 UI/Default).
                color.rgb *= color.a;
                return color;
            }
        ENDCG
        }
    }
    Fallback "UI/Default"
}
