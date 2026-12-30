// Agent-35 independent reconstruction of game-specific shader "UI/Multiply".
//
// Source of truth (see README.md and evidence/contracts.json):
//  * Properties block, shader name and .meta GUID come from the exported
//    Assets/Shader/UI_Multiply.shader (AssetRipper DummyShaderTextExporter stub).
//    The ORIGINAL SubShader body was NOT exported and is NOT recovered.
//  * Assets/Material/MultiplyMaterial.mat (only user of this shader) binds the
//    shader with _Color: (1,1,1,1), _ColorMask: 15, no sprite texture.
//  * Lobby.unity GameObject "night" (fileID 574, child of Canvas, sibling after
//    BG/Map and before UI, initially inactive, 1920x1080 full-stretch, m_Sprite
//    null) uses MultiplyMaterial with Image.m_Color = (0.584, 0.627, 0.749, 1).
//    MapManager.SetLobbyForClosed() (called from EnterNightMode()) enables it.
//
// Reconstruction:
//  * Blend DstColor Zero multiplies the destination framebuffer by the source
//    colour (white texture * vertex colour * _Color = the night tint), giving a
//    full-screen 1920x1080 night darkening/tint overlay over BG + Map only.
//  * UGUI stencil / colour mask / clip-rect state follows Unity 6 UI/Default.
//  * Output is NOT premultiplied (Blend DstColor consumes source RGB directly).
//  * Clip rect: under DstColor Zero, scaling source alpha would NOT clip RGB and
//    would corrupt destination alpha. The clip mask therefore blends the whole
//    output toward the multiplicative identity (1,1,1,1), leaving the frame
//    untouched outside the mask.
//  * The alpha-clip keyword is kept as inert UI-compat scaffolding (the shader
//    declares no _UseUIAlphaClip property, as in the exported Properties).
Shader "UI/Multiply"
{
    Properties
    {
        [PerRendererData] _MainTex ("Sprite Texture", 2D) = "white" {}
        _Color ("Tint", Vector) = (1,1,1,1)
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
        Blend DstColor Zero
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

                #ifdef UNITY_UI_CLIP_RECT
                half clipMask = UnityGet2DClipping(IN.worldPosition.xy, _ClipRect);
                // Multiplicative identity for Blend DstColor Zero: dst * 1 = dst.
                color = lerp(half4(1, 1, 1, 1), color, clipMask);
                #endif

                #ifdef UNITY_UI_ALPHACLIP
                clip(color.a - 0.001);
                #endif

                return color;
            }
        ENDCG
        }
    }
    Fallback "UI/Default"
}
