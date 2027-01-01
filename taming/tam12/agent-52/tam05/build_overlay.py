#!/usr/bin/env python3
"""tam05 overlay builder (deterministic, stdlib only).

Regenerates ``taming/assets/overlay`` and ``taming/assets/tam05_manifest.json``
from the recovered upstream shader sources and a pristine copy of the prepared
Unity project (before tam05 fixes).

Source inputs (never committed to git - only hashes/provenance are recorded):
  * URP / Core / ShaderGraph 17.0.4 shader sources (40 files)          --urp-dir
  * Spine-Unity 4.2 shaders (6 files)                                      --spine-dir
  * Spine-Unity 4.2 CGIncludes (4 files)                                  --spine-cg-dir
  * URP SubpixelMorphologicalAntialiasingBridge.hlsl (6000.0/staging)    --urp-extra-dir
  * TMP 3.2.0-pre.15 Essential Resources extract (39 guids)              --tmp-dir
  * Pristine prepared Unity project (stubs / materials / scene)          --base-project

The two game-specific UI shaders (UI/HeartSaturation, UI/Multiply) have no
upstream source: their original bodies were not exported by the iOS build
(only a DummyShaderTextExporter stub with the real property block survives).
They are reconstructed in this script from the exported property contract,
materials and scene usage; see the comments inside each shader.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

import tam05_lib as L

HERE = Path(__file__).resolve().parent

TMP_TARBALL_SHA256 = "31e8f4294c04c8d3e51f187afb310f7392e9d6c872f98aac2ab405795930c940"
TMP_VERSION = "3.2.0-pre.15"
SPINE_COMMIT = "0cc0803ea7003a51a1939b87262c8bedb4986494"
URP_VERSION = "17.0.4"
UNITY_VERSION = "6000.0.85f1 (ee7790f1426a)"
SHADERGRAPH_MAIN_FILEID = "-6465566751694194690"

# ---------------------------------------------------------------------------
# Reconstructed game-specific UI shaders (original bodies NOT recovered).
# ---------------------------------------------------------------------------

UI_HEART_SATURATION = r'''// tam05 reconstruction of "UI/HeartSaturation" (original body not exported).
// Property block is verbatim from the AssetRipper placeholder shader exported
// for this asset. Rendering follows Unity's built-in UI/Default conventions
// (Transparent queue, Stencil block, SrcAlpha OneMinusSrcAlpha, UI clip rect).
// _Saturation is driven by Reception.UI.StatusHeartsUI.cs via
// material.SetFloat("_Saturation", ...) and defaults to 0 in
// Assets/Material/HeartObedience_Mat.mat (0 = greyscale, 1 = full colour).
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
        Blend SrcAlpha OneMinusSrcAlpha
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
                OUT.vertex = UnityObjectToClipPos(OUT.worldPosition);
                OUT.texcoord = TRANSFORM_TEX(v.texcoord, _MainTex);
                OUT.color = v.color * _Color;
                return OUT;
            }

            fixed4 frag(v2f IN) : SV_Target
            {
                half4 color = (tex2D(_MainTex, IN.texcoord) + _TextureSampleAdd) * IN.color;
                half luma = dot(color.rgb, half3(0.2126, 0.7152, 0.0722));
                color.rgb = lerp(luma.xxx, color.rgb, saturate(_Saturation));

                #ifdef UNITY_UI_CLIP_RECT
                color.a *= UnityGet2DClipping(IN.worldPosition.xy, _ClipRect);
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
'''

UI_MULTIPLY = r'''// tam05 reconstruction of "UI/Multiply" (original body not exported).
// Property block is verbatim from the AssetRipper placeholder shader exported
// for this asset. The shader is used by MultiplyMaterial.mat on the full-screen
// "night" Image in Lobby.unity (1920x1080, no sprite, vertex colour
// (0.584,0.627,0.749,1)); Blend DstColor Zero multiplies the framebuffer by the
// Image tint (white default texture * vertex colour * _Color), which is the
// night-time darkening/tint overlay driven by MapManager.EnterNightMode().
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
                OUT.vertex = UnityObjectToClipPos(OUT.worldPosition);
                OUT.texcoord = TRANSFORM_TEX(v.texcoord, _MainTex);
                OUT.color = v.color * _Color;
                return OUT;
            }

            fixed4 frag(v2f IN) : SV_Target
            {
                half4 color = (tex2D(_MainTex, IN.texcoord) + _TextureSampleAdd) * IN.color;

                #ifdef UNITY_UI_CLIP_RECT
                color.a *= UnityGet2DClipping(IN.worldPosition.xy, _ClipRect);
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
'''

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def read_bytes(p: Path) -> bytes:
    return p.read_bytes()


def parse_shader_name(text: str):
    m = re.search(r'^\s*Shader\s+"([^"]+)"', text, re.M)
    return m.group(1) if m else None


def parse_meta_guid(text: str):
    m = re.search(r'^guid: ([0-9a-f]{32})\s*$', text, re.M)
    return m.group(1) if m else None


def deterministic_guid(target: str) -> str:
    return hashlib.md5(("tam05:guid:" + target).encode('utf-8')).hexdigest()


def make_shader_include_meta(target: str) -> bytes:
    guid = deterministic_guid(target)
    return (
        "fileFormatVersion: 2\n"
        f"guid: {guid}\n"
        "ShaderImporter:\n"
        "  externalObjects: {}\n"
        "  defaultTextures: []\n"
        "  nonModifiableTextures: []\n"
        "  userData: \n"
        "  assetBundleName: \n"
        "  assetBundleVariant: \n"
    ).encode('utf-8')


# ---------------------------------------------------------------------------
# Material patches
# ---------------------------------------------------------------------------

SRP_GRAPH_GUIDS = {
    '305e453143d270a4b92b5d6d4ce611bc': 'TextMeshPro/SRP/TMP_SDF-HDRP LIT',
    'b0e2bf38ea094614aaabfff7dd598afd': 'TextMeshPro/SRP/TMP_SDF-HDRP UNLIT',
    'e498015c88d857a45b09117327015ba6': 'TextMeshPro/SRP/TMP_SDF-URP Lit',
}


def patch_material_mat(text: str, path: str):
    """Return (patched_text, issue, details) or None; raise SystemExit on unknown shape."""
    if 'LiberationSans SDF - Metalic Green.mat' in path:
        try:
            new_text, changed = L.patch_material_text('MATERIAL_KEYWORD_OUTLINE_ON', text)
        except ValueError as e:
            raise SystemExit(f"{e} in {path}")
        if not changed:
            raise SystemExit(f"unexpected already-patched keyword block in {path}")
        return new_text, 'MATERIAL_KEYWORD_OUTLINE_ON', {
            'field': 'm_ValidKeywords/m_InvalidKeywords',
            'keyword': 'OUTLINE_ON',
            'reason': 'TMP_SDF.shader (TextMeshPro/Distance Field) has no OUTLINE_ON shader_feature pragma; outline is controlled unconditionally by _OutlineWidth (0.219 in this material).',
        }
    m = re.search(r'm_Shader: \{fileID: 4800000, guid: ([0-9a-f]{32}), type: 3\}', text)
    if m and m.group(1) in SRP_GRAPH_GUIDS:
        g = m.group(1)
        try:
            new_text, changed = L.patch_material_text('MATERIAL_SHADERGRAPH_MAIN_FILEID', text)
        except ValueError as e:
            raise SystemExit(f"{e} in {path}")
        if not changed:
            raise SystemExit(f"unexpected already-patched m_Shader in {path}")
        return new_text, 'MATERIAL_SHADERGRAPH_MAIN_FILEID', {
            'field': 'm_Shader.fileID',
            'before_fileID': '4800000',
            'after_fileID': SHADERGRAPH_MAIN_FILEID,
            'graph_guid': g,
            'graph_shader_name': SRP_GRAPH_GUIDS[g],
            'reason': 'Stub was a .shader (Shader asset fileID 4800000). The real upstream asset is a .shadergraph whose main Shader sub-asset fileID produced by ScriptedImporter AddObjectToAsset("MainAsset", ...) is -6465566751694194690.',
        }
    return None


# ---------------------------------------------------------------------------
# Builder
# ---------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--urp-dir', default=r'C:\taming\ref\urp')
    ap.add_argument('--spine-dir', default=r'C:\taming\ref\spine')
    ap.add_argument('--spine-cg-dir', default=r'C:\taming\ref\spine-cg')
    ap.add_argument('--urp-extra-dir', default=r'C:\taming\ref\urp-extra')
    ap.add_argument('--tmp-dir', default=r'C:\taming\ref\ess32')
    ap.add_argument('--base-project', default=r'C:\taming\pristine')
    ap.add_argument('--out', default=str(HERE / 'overlay'))
    ap.add_argument('--manifest', default=str(HERE / 'tam05_manifest.json'))
    args = ap.parse_args(argv)

    urp_dir = Path(args.urp_dir)
    spine_dir = Path(args.spine_dir)
    spine_cg_dir = Path(args.spine_cg_dir)
    urp_extra_dir = Path(args.urp_extra_dir)
    tmp_dir = Path(args.tmp_dir)
    base = Path(args.base_project)
    out = Path(args.out)
    manifest_path = Path(args.manifest)

    if not base.is_dir():
        raise SystemExit(f"base project not found: {base}")

    # ---- load stubs -------------------------------------------------------
    shader_dir = base / 'Assets' / 'Shader'
    stubs = {}
    for p in sorted(shader_dir.glob('*.shader')):
        text = p.read_text(encoding='utf-8-sig', errors='replace')
        if '//DummyShaderTextExporter' not in text:
            continue
        name = parse_shader_name(text)
        meta = Path(str(p) + '.meta').read_text(encoding='utf-8')
        guid = parse_meta_guid(meta)
        if not name or not guid:
            raise SystemExit(f"cannot parse stub {p.name}")
        stubs[name] = {'file': p.name, 'guid': guid, 'stub_sha256': sha256_file(p), 'stub_bytes': p.stat().st_size}
    if len(stubs) != 59:
        raise SystemExit(f"expected 59 DummyShaderTextExporter stubs, found {len(stubs)}")

    # ---- collect upstream sources ----------------------------------------
    urp = {}
    for p in sorted(urp_dir.glob('*.shader')):
        text = p.read_text(encoding='utf-8-sig', errors='replace')
        name = parse_shader_name(text)
        if not name:
            raise SystemExit(f"no shader name in {p}")
        urp[name] = p

    spine = {}
    for p in sorted(spine_dir.glob('*.shader')):
        text = p.read_text(encoding='utf-8-sig', errors='replace')
        name = parse_shader_name(text)
        if not name:
            raise SystemExit(f"no shader name in {p}")
        spine[name] = p

    tmp_shaders = {}     # shader name -> entry
    tmp_graphs = {}      # derived shader name -> entry
    tmp_support = {}     # basename -> entry
    support_names = {'TMPro.cginc', 'TMPro_Properties.cginc', 'TMPro_Mobile.cginc', 'TMPro_Surface.cginc', 'SDFFunctions.hlsl'}
    tmp_entries = []
    for d in sorted(tmp_dir.iterdir()):
        if not d.is_dir():
            continue
        pn_file = d / 'pathname'
        if not pn_file.exists():
            continue
        pn = pn_file.read_text(encoding='utf-8').strip()
        asset_p = d / 'asset'
        meta_p = d / 'asset.meta'
        asset = asset_p.read_bytes() if asset_p.exists() else None
        meta = meta_p.read_text(encoding='utf-8') if meta_p.exists() else ''
        entry = {'guid_dir': d.name, 'pathname': pn, 'asset': asset, 'meta': meta,
                 'meta_guid': parse_meta_guid(meta), 'asset_sha256': sha256_bytes(asset) if asset is not None else None,
                 'meta_sha256': sha256_bytes(meta.encode('utf-8')) if meta else None}
        tmp_entries.append(entry)
        if pn.endswith('.shader') and asset is not None:
            name = parse_shader_name(asset.decode('utf-8-sig', errors='replace'))
            if name:
                tmp_shaders[name] = entry
        elif pn.endswith('.shadergraph') and asset is not None:
            # Graph shader name = m_Path + "/" + file stem (ShaderGraph convention)
            head = asset.decode('utf-8-sig', errors='replace')
            dec = json.JSONDecoder()
            obj, _ = dec.raw_decode(head)
            path = obj.get('m_Path', '')
            stem = Path(pn).name[:-len('.shadergraph')]
            name = f"{path}/{stem}"
            tmp_graphs[name] = entry
        elif Path(pn).name in support_names and asset is not None:
            tmp_support[Path(pn).name] = entry

    # ---- classify every stub ---------------------------------------------
    ui_names = {'UI/HeartSaturation', 'UI/Multiply'}
    plan = []
    for name, stub in sorted(stubs.items(), key=lambda kv: kv[1]['file']):
        if name in urp:
            plan.append(('urp_shader', name, stub, urp[name]))
        elif name in spine:
            plan.append(('spine_shader', name, stub, spine[name]))
        elif name in tmp_shaders:
            plan.append(('tmp_classic_shader', name, stub, tmp_shaders[name]))
        elif name in tmp_graphs:
            plan.append(('tmp_shadergraph', name, stub, tmp_graphs[name]))
        elif name in ui_names:
            plan.append(('ui_reconstructed', name, stub, None))
        else:
            raise SystemExit(f"no upstream source mapped for stub {stub['file']} ({name})")

    from collections import Counter
    cat_counts = Counter(c for c, _, _, _ in plan)
    expected_counts = {'urp_shader': 40, 'spine_shader': 6, 'tmp_classic_shader': 8,
                       'tmp_shadergraph': 3, 'ui_reconstructed': 2}
    if dict(cat_counts) != expected_counts:
        raise SystemExit(f"unexpected category counts: {dict(cat_counts)} != {expected_counts}")
    # Every upstream source mapped must be used
    if len(urp) != 40 or len(spine) != 6:
        raise SystemExit(f"unexpected URP/Spine source counts: urp={len(urp)} spine={len(spine)}")
    if len([p for p in plan if p[0] == 'tmp_classic_shader']) != 8:
        raise SystemExit("expected 8 TMP classic shaders")

    # ---- write overlay ----------------------------------------------------
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    files = []
    removed = []

    def emit(target: str, data: bytes, category: str, issue: str, provenance: dict,
             source_sha256=None, preimage_sha256=None):
        # Repository .gitattributes pins all text to LF; normalise before hashing so
        # committed blob bytes and manifest SHA-256 agree on every checkout.
        raw_len = len(data)
        data = L.normalize_lf(data)
        dest = out / target
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        if category == 'shadergraph_meta':
            apply_mode = 'guid_preserving_meta'
        elif category == 'patched_material':
            apply_mode = 'semantic_material_patch'
        else:
            apply_mode = 'file'
        rec = {
            'target': target,
            'overlay': 'overlay/' + target,
            'category': category,
            'issue': issue,
            'apply_mode': apply_mode,
            'sha256': sha256_bytes(data),
            'bytes': len(data),
            'normalized_lf': raw_len != len(data),
            'preimage_sha256': preimage_sha256,
            'provenance': provenance,
        }
        if source_sha256 is not None:
            rec['source_sha256'] = source_sha256
        files.append(rec)

    for category, name, stub, src in plan:
        target_shader = 'Assets/Shader/' + stub['file']
        if category == 'urp_shader':
            data = read_bytes(src)
            src_name = parse_shader_name(data.decode('utf-8-sig', errors='replace'))
            assert src_name == name, (src, src_name, name)
            emit(target_shader, data, category, 'SHADER_STUB_URP_UPSTREAM',
                 {'package': 'com.unity.render-pipelines.universal', 'version': URP_VERSION,
                  'unity': UNITY_VERSION, 'source_file': src.name, 'shader_name': name,
                  'upstream_ref': 'Unity-Technologies/Graphics 6000.0/staging (sampled files byte-identical)'},
                 source_sha256=sha256_file(src), preimage_sha256=stub['stub_sha256'])
        elif category == 'spine_shader':
            data = read_bytes(src)
            src_name = parse_shader_name(data.decode('utf-8-sig', errors='replace'))
            assert src_name == name, (src, src_name, name)
            emit(target_shader, data, category, 'SHADER_STUB_SPINE_UPSTREAM',
                 {'package': 'spine-unity', 'version': '4.2', 'commit': SPINE_COMMIT,
                  'source_file': src.name, 'shader_name': name,
                  'note': 'Spine-Skeleton-PMA-Multiply.shader carries a UTF-8 BOM; CRLF normalised to LF for repo text policy; content matches upstream commit'},
                 source_sha256=sha256_file(src), preimage_sha256=stub['stub_sha256'])
        elif category == 'tmp_classic_shader':
            assert src['asset_sha256'] == sha256_bytes(src['asset'])
            emit(target_shader, src['asset'], category, 'SHADER_STUB_TMP_UPSTREAM',
                 {'package': 'com.unity.textmeshpro', 'version': TMP_VERSION,
                  'upstream_pathname': src['pathname'], 'upstream_guid': src['meta_guid'],
                  'shader_name': name,
                  'upstream_tarball_sha256': TMP_TARBALL_SHA256,
                  'note': 'ess32 asset byte-identical to official TMP Essential Resources.unitypackage; LF/text policy applied on commit'},
                 source_sha256=src['asset_sha256'], preimage_sha256=stub['stub_sha256'])
        elif category == 'tmp_shadergraph':
            graph_file = stub['file'][:-len('.shader')] + '.shadergraph'
            target_graph = 'Assets/Shader/' + graph_file
            emit(target_graph, src['asset'], category, 'SHADER_STUB_TMP_SHADERGRAPH_UPSTREAM',
                 {'package': 'com.unity.textmeshpro', 'version': TMP_VERSION,
                  'upstream_pathname': src['pathname'], 'upstream_guid': src['meta_guid'],
                  'derived_shader_name': name, 'graph_stem': Path(src['pathname']).stem,
                  'upstream_tarball_sha256': TMP_TARBALL_SHA256,
                  'note': 'ess32 asset byte-identical to official TMP Essential Resources.unitypackage; LF/text policy applied on commit'},
                 source_sha256=src['asset_sha256'], preimage_sha256=None)
            # Meta: upstream ScriptedImporter meta with the project stub GUID preserved.
            meta = src['meta']
            if not re.search(r'^guid: [0-9a-f]{32}$', meta, re.M):
                raise SystemExit("upstream graph meta lacks guid")
            new_meta = re.sub(r'^guid: [0-9a-f]{32}$', 'guid: ' + stub['guid'], meta, count=1, flags=re.M)
            emit(target_graph + '.meta', new_meta.encode('utf-8'), 'shadergraph_meta',
                 'SHADER_STUB_TMP_SHADERGRAPH_META_REMAP',
                 {'package': 'com.unity.textmeshpro', 'version': TMP_VERSION,
                  'upstream_pathname': src['pathname'] + '.meta',
                  'upstream_meta_guid': src['meta_guid'], 'preserved_project_guid': stub['guid'],
                  'scripted_importer_script_guid': '625f186215c104763be7675aa2d941aa'},
                 source_sha256=src['meta_sha256'], preimage_sha256=None)
            # remove stub .shader + .shader.meta from project
            for suf in ('', '.meta'):
                rp = shader_dir / (stub['file'] + suf)
                removed.append({
                    'target': 'Assets/Shader/' + stub['file'] + suf,
                    'sha256': sha256_file(rp),
                    'bytes': rp.stat().st_size,
                    'reason': f'replaced by {graph_file} (same GUID {stub["guid"]})',
                    'replaced_by': target_graph,
                })
        elif category == 'ui_reconstructed':
            if name == 'UI/HeartSaturation':
                data = UI_HEART_SATURATION.encode('utf-8')
                issue = 'SHADER_STUB_UI_RECONSTRUCTED_HEART_SATURATION'
                extra = {'confidence': 'body reconstructed (not recovered); property block verbatim from stub',
                         'drivers': ['Reception.UI.StatusHeartsUI.cs SetFloat("_Saturation", ...)',
                                     'Assets/Material/HeartObedience_Mat.mat _Saturation: 0',
                                     'Reception.unity GO 4 "Fill" Image m_Material']}
            else:
                data = UI_MULTIPLY.encode('utf-8')
                issue = 'SHADER_STUB_UI_RECONSTRUCTED_MULTIPLY'
                extra = {'confidence': 'body reconstructed (not recovered); property block verbatim from stub',
                         'drivers': ['Lobby.unity GO 574 "night" full-screen Image tint (0.584,0.627,0.749,1)',
                                     'Assets/Material/MultiplyMaterial.mat',
                                     'MapManager.EnterNightMode()']}
            prov = {'origin': 'reconstructed_in_build_overlay_py', 'shader_name': name}
            prov.update(extra)
            emit(target_shader, data, category, issue, prov,
                 preimage_sha256=stub['stub_sha256'])

    # ---- TMP support files (cginc + SDFFunctions.hlsl + metas) -----------
    for bn in sorted(support_names):
        if bn not in tmp_support:
            raise SystemExit(f"missing TMP support file {bn} in {tmp_dir}")
        e = tmp_support[bn]
        target = 'Assets/Shader/' + bn
        emit(target, e['asset'], 'tmp_support' if bn != 'SDFFunctions.hlsl' else 'tmp_support_sdf',
             'TMP_SUPPORT_FILE',
             {'package': 'com.unity.textmeshpro', 'version': TMP_VERSION,
              'upstream_pathname': e['pathname'], 'upstream_guid': e['meta_guid'],
              'upstream_tarball_sha256': TMP_TARBALL_SHA256},
             source_sha256=e['asset_sha256'], preimage_sha256=None)
        if not e['meta']:
            raise SystemExit(f"missing upstream meta for {bn}")
        emit(target + '.meta', e['meta'].encode('utf-8'), 'tmp_support_meta',
             'TMP_SUPPORT_META',
             {'package': 'com.unity.textmeshpro', 'version': TMP_VERSION,
              'upstream_pathname': e['pathname'] + '.meta', 'upstream_guid': e['meta_guid']},
             source_sha256=e['meta_sha256'], preimage_sha256=None)

    # ---- URP extra bridge (relative include used by flattened SMA shader) -
    bridge = urp_extra_dir / 'SubpixelMorphologicalAntialiasingBridge.hlsl'
    if not bridge.is_file():
        raise SystemExit(f"missing {bridge}")
    bdata = read_bytes(bridge)
    btarget = 'Assets/Shader/SubpixelMorphologicalAntialiasingBridge.hlsl'
    emit(btarget, bdata, 'urp_support', 'URP_RELATIVE_INCLUDE_BRIDGE',
         {'package': 'com.unity.render-pipelines.universal', 'version': URP_VERSION,
          'upstream_ref': 'Unity-Technologies/Graphics 6000.0/staging Packages/com.unity.render-pipelines.universal/Shaders/PostProcessing/SubpixelMorphologicalAntialiasingBridge.hlsl',
          'reason': 'Hidden/Universal Render Pipeline/SubpixelMorphologicalAntialiasing.shader is flattened into Assets/Shader/ and includes "SubpixelMorphologicalAntialiasingBridge.hlsl" relative to its own folder.'},
         source_sha256=sha256_bytes(bdata), preimage_sha256=None)
    emit(btarget + '.meta', make_shader_include_meta(btarget), 'support_meta',
         'NEW_SUPPORT_META', {'generated_guid': parse_meta_guid(make_shader_include_meta(btarget).decode())},
         preimage_sha256=None)

    # ---- Spine CGIncludes (relative include closure after flattening) ----
    spine_cg_targets = [
        ('Assets/Shader/CGIncludes/Spine-Common.cginc', 'Spine-Common.cginc',
         'include "CGIncludes/Spine-Common.cginc" from Assets/Shader/Spine_Skeleton.shader'),
        ('Assets/Shader/CGIncludes/Spine-SkeletonGraphic-NormalPass.cginc', 'Spine-SkeletonGraphic-NormalPass.cginc',
         'include "CGIncludes/Spine-SkeletonGraphic-NormalPass.cginc" from Assets/Shader/Spine_SkeletonGraphic*.shader'),
        ('Assets/CGIncludes/Spine-Common.cginc', 'Spine-Common.cginc',
         'target of ../../CGIncludes/Spine-Common.cginc (from Assets/Shader/CGIncludes/) and ../CGIncludes/Spine-Common.cginc (from Assets/CGIncludes/)'),
        ('Assets/CGIncludes/Spine-BlendModes-NormalPass.cginc', 'Spine-BlendModes-NormalPass.cginc',
         'include "../CGIncludes/Spine-BlendModes-NormalPass.cginc" from Assets/Shader/Spine_Blend Modes_Skeleton PMA Multiply.shader'),
        ('Assets/CGIncludes/Spine-BlendModes-ShadowCasterPass.cginc', 'Spine-BlendModes-ShadowCasterPass.cginc',
         'include "../CGIncludes/Spine-BlendModes-ShadowCasterPass.cginc" from Assets/Shader/Spine_Blend Modes_Skeleton PMA Multiply.shader'),
    ]
    for target, bn, why in spine_cg_targets:
        srcp = spine_cg_dir / bn
        if not srcp.is_file():
            raise SystemExit(f"missing spine cginclude {srcp}")
        d = read_bytes(srcp)
        emit(target, d, 'spine_support', 'SPINE_CGINCLUDE',
             {'package': 'spine-unity', 'version': '4.2', 'commit': SPINE_COMMIT,
              'upstream_file': bn, 'reason': why},
             source_sha256=sha256_bytes(d), preimage_sha256=None)
        m = make_shader_include_meta(target)
        emit(target + '.meta', m, 'support_meta', 'NEW_SUPPORT_META',
             {'generated_guid': parse_meta_guid(m.decode())}, preimage_sha256=None)

    # ---- material patches ------------------------------------------------
    material_patches = []
    mat_targets = []
    for dp, dn, fn in os.walk(base / 'Assets'):
        for f in fn:
            if f.endswith('.mat'):
                p = Path(dp) / f
                rel = p.relative_to(base).as_posix()
                raw = p.read_bytes()
                text = L.normalize_lf(raw).decode('utf-8')
                res = patch_material_mat(text, rel)
                if res:
                    mat_targets.append((rel, raw, res))
    mat_targets.sort(key=lambda x: x[0])
    for rel, raw_before, (new_text, issue, details) in mat_targets:
        before = raw_before
        after = L.normalize_lf(new_text.encode('utf-8'))
        emit(rel, after, 'patched_material', issue,
             {'before_sha256': sha256_bytes(before), 'after_sha256': sha256_bytes(after),
              'before_bytes': len(before), 'after_bytes': len(after), 'details': details},
             source_sha256=sha256_bytes(before), preimage_sha256=sha256_bytes(before))
        material_patches.append({
            'target': rel,
            'overlay': 'overlay/' + rel,
            'issue': issue,
            'before_sha256': sha256_bytes(before),
            'after_sha256': sha256_bytes(after),
            'before_bytes': len(before),
            'after_bytes': len(after),
            'details': details,
        })

    # cross-check against the helper's committed audit manifest (deterministic, repo-local)
    helper_manifest = HERE / 'agent41_material_audit' / 'manifest.json'
    helper_check = None
    if helper_manifest.is_file():
        hm = json.loads(helper_manifest.read_text(encoding='utf-8'))
        ours = next((m for m in material_patches if 'Metalic Green' in m['target']), None)
        hp = next((p for p in hm.get('patch_targets', []) if 'Metalic Green' in p.get('path', '')), None)
        if ours and hp:
            helper_check = {'helper_manifest': 'agent41_material_audit/manifest.json',
                            'helper_after_sha256': hp.get('sha256_after'),
                            'our_after_sha256': ours['after_sha256'],
                            'matches_our_transform': hp.get('sha256_after') == ours['after_sha256']}
            if not helper_check['matches_our_transform']:
                raise SystemExit("our Metalic Green transform differs from agent-41 helper manifest")

    # ---- scene patch metadata (actual application in apply_tam05.py) -----
    scene_rel = 'Assets/Scenes/MassageRoom.unity'
    scene_path = base / scene_rel
    scene_bytes = scene_path.read_bytes()
    scene_text = scene_bytes.decode('utf-8')
    base_guids = L.scan_project_guids(base)
    unresolved_components = L.analyze_unresolved_scene_components(scene_text, base_guids)
    hints = {'dbbf95a7d8276e45c738f588a71798c2': 'MassageDebugTool',
             'b59dea4edaf6998877c99268e575505e': 'LanguageDebugSwitcher'}
    for u in unresolved_components:
        u['class_hint'] = hints.get(u['script_guid'])
    if len(unresolved_components) != 2:
        raise SystemExit(f"expected 2 unresolved script components in base scene, found {unresolved_components}")
    if not all(u['removal_safe'] for u in unresolved_components):
        raise SystemExit(f"unresolved scene components are not safely prunable: {unresolved_components}")
    prune = L.prune_unresolved_scene_components(scene_text, base_guids)
    if prune['conflicts'] or len(prune['removed']) != 2:
        raise SystemExit(f"unexpected scene prune result: {prune}")
    expected_scene_after = prune['new_text'].encode('utf-8')
    if expected_scene_after.decode('utf-8') != prune['new_text']:
        raise SystemExit("scene encoding round-trip failed")

    # ---- write manifest --------------------------------------------------
    manifest = {
        'schema': 1,
        'task': 'tam05',
        'agent': 'agent-52',
        'generated_by': 'taming/assets/build_overlay.py',
        'overlay_normalization': 'All emitted text files set CRLF->LF and hashes are over the LF-normalised bytes committed to git (.gitattributes: * text=auto eol=lf). Source bytes hashes are kept separately where they differ.',
        'portability': {
            'reexport_guid_randomization': 'Observed on re-export run 52768422933 (artifact 18249570915): all 59 stub .shader files and all 54 .mat files are byte-identical to export 52746669712 except project asset GUIDs were regenerated (material normalized text equal 54/54; scene normalized equal; same 2 unresolved script GUIDs). The overlay therefore stores base-export bytes/hashes AND marks portable apply modes: patched materials are applied semantically (GUID-preserving), the 3 TMP .shadergraph.meta files inherit the target stub .shader.meta GUID, and the MassageRoom prune is GUID-independent. Support-file metas add fixed fresh GUIDs (checked for collisions by the applier).',
            'base_export': 'run 52746669712 artifact 18239028385 (C:\\taming\\pristine)',
            'reexport_checked': 'run 52768422933 artifact 18249570915 (C:\\taming\\export-new\\ext\\taming\\ExportedProject)',
        },
        'unity_version': UNITY_VERSION,
        'upstream_sources': {
            'urp_core_shadergraph': {'version': URP_VERSION, 'files': 40,
                                     'provenance': 'Unity 6000.0.85f1 built-in package shader sources; sampled files byte-identical to Unity-Technologies/Graphics 6000.0/staging'},
            'spine_unity': {'version': '4.2', 'commit': SPINE_COMMIT, 'shaders': 6,
                            'cgincludes': 4,
                            'provenance': 'EsotericSoftware/spine-runtimes commit ' + SPINE_COMMIT + ' (CRLF/BOM normalised equality verified; bridge cginc fetched raw)'},
            'tmp': {'version': TMP_VERSION, 'tarball_sha256': TMP_TARBALL_SHA256,
                    'provenance': 'packages.unity.com com.unity.textmeshpro 3.2.0-pre.15 tarball -> TMP Essential Resources.unitypackage; all 39 ess32 assets+metas byte-identical'},
            'urp_sma_bridge': {'version': URP_VERSION,
                               'provenance': 'https://raw.githubusercontent.com/Unity-Technologies/Graphics/6000.0/staging/Packages/com.unity.render-pipelines.universal/Shaders/PostProcessing/SubpixelMorphologicalAntialiasingBridge.hlsl',
                               'sha256': sha256_bytes(bdata)},
        },
        'summary': {
            'stubs_before': len(stubs),
            'shader_files_after': 56,
            'shadergraph_files_after': 3,
            'shader_assets_after': 59,
            'categories': dict(cat_counts),
            'overlay_files': len(files),
            'removed_files': len(removed),
            'patched_materials': len(material_patches),
            'scene_unresolved_components_before': len(unresolved_components),
        },
        'stubs': [{'shader_name': n, 'file': s['file'], 'guid': s['guid'],
                   'stub_sha256': s['stub_sha256']} for n, s in sorted(stubs.items())],
        'files': files,
        'removed_files': removed,
        'material_patches': material_patches,
        'helper_agent41_material_check': helper_check,
        'scene_patch': {
            'target': scene_rel,
            'baseline_sha256': sha256_bytes(scene_bytes),
            'baseline_bytes': len(scene_bytes),
            'expected_after_sha256': L.sha256_bytes(expected_scene_after),
            'expected_after_normalized_sha256': L.normalized_scene_sha256(prune['new_text']),
            'expected_after_bytes': len(expected_scene_after),
            'unresolved_components': unresolved_components,
            'policy': 'Remove header-only MonoBehaviour docs whose m_Script GUID does not resolve to any project .meta; skip component if its script resolves (future re-export with recovered scripts) or if baseline already patched; if any serialized field or extra reference exists -> conflict -> fail without writing.',
        },
    }
    manifest_path.write_text(json.dumps(manifest, indent=1, sort_keys=False) + '\n', encoding='utf-8')

    print(f"overlay files written: {len(files)} under {out}")
    print(f"removed stub files: {len(removed)}; material patches: {len(material_patches)}")
    print("categories:", dict(cat_counts))
    for mp in material_patches:
        print(f"  PATCH {mp['target']}: {mp['issue']} {mp['before_sha256'][:12]} -> {mp['after_sha256'][:12]}")
    if helper_check:
        print("agent-41 helper Metalic Green match:", helper_check)
    print("manifest:", manifest_path)


if __name__ == '__main__':
    main()
