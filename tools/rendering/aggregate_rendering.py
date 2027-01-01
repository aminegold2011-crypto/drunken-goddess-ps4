#!/usr/bin/env python3
"""Derive the e09 rendering feature inventory from raw probe/metadata outputs.

Inputs (raw outputs live outside the repo, never committed):
  * render_dump_all.jsonl  - per-package export dump produced by tools/rendering/probe
  * render_sources.json    - derived config/plugin/shader-archive/pak-hash manifest
  * filelist.txt           - mounted VFS path list (optional, for extension counts)

Output:
  * analysis/rendering/features.json (schema dg.rendering.features/1)

Everything in the output is derived deterministically from those inputs. Feature
definitions, priority tiers, renderer mappings and backlog items are authored
here and every numeric claim is pulled from the computed `facts` block so
verify_features.py can re-derive and compare it.
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import os
import sys

SCHEMA = "dg.rendering.features/1"

CONTENT_PREFIX = "PUKEY_GODDESS_SHOT_TRICK/Content/"

# Classes probed for absence/rarity (0 means not found in any mounted package).
ABSENT_CLASS_PROBE = {
    "SkeletalMesh", "Skeleton", "AnimSequence", "AnimMontage", "DecalActor", "DecalComponent",
    "SceneCapture2D", "SceneCaptureComponent2D", "TextureRenderTarget2D",
    "TextureRenderTargetCube", "Landscape", "FoliageInstancedStaticMeshComponent",
    "ExponentialHeightFog", "ExponentialHeightFogComponent", "SkyAtmosphere",
    "VolumetricCloud", "LightmassImportanceVolume", "ReflectionCapture",
    "PlanarReflection", "TextRenderComponent", "SkeletalMeshComponent",
}


def short_path(path: str) -> str:
    if path.startswith(CONTENT_PREFIX):
        return path[len(CONTENT_PREFIX):]
    return path


def origin_of(short: str) -> str:
    if short.startswith("Bacchus/") or short.startswith("_Fab/"):
        return "game"
    return "engine"


def tail(value, default: str) -> str:
    if value is None:
        return default
    s = str(value)
    return s.split("::")[-1] if "::" in s else s


def norm_ref(value) -> str:
    """Normalise an object reference (dict with ObjectPath/ObjectName, or string)."""
    if value is None:
        return "none"
    if isinstance(value, dict):
        s = str(value.get("ObjectPath") or value.get("ObjectName") or "none")
    else:
        s = str(value)
    if s.endswith(".0"):
        s = s[:-2]
    return s


DOMAIN_LABELS = {
    "MD_Surface": "Surface",
    "MD_PostProcess": "PostProcess",
    "MD_UI": "UI",
    "MD_LightFunction": "LightFunction",
    "MD_DeferredDecal": "DeferredDecal",
    "MD_VirtualTexture": "VirtualTexture",
}
BLEND_LABELS = {
    "BLEND_Opaque": "Opaque",
    "BLEND_Masked": "Masked",
    "BLEND_Translucent": "Translucent",
    "BLEND_Additive": "Additive",
    "BLEND_Modulate": "Modulate",
    "BLEND_AlphaComposite": "AlphaComposite",
    "BLEND_TranslucentGreyTransmittance": "TranslucentGreyTransmittance",
}
SHADING_LABELS = {
    "MSM_Unlit": "Unlit",
    "MSM_DefaultLit": "DefaultLit",
    "MSM_Subsurface": "Subsurface",
    "MSM_PreintegratedSkin": "PreintegratedSkin",
    "MSM_ClearCoat": "ClearCoat",
    "MSM_SubsurfaceProfile": "SubsurfaceProfile",
    "MSM_TwoSidedFoliage": "TwoSidedFoliage",
    "MSM_Hair": "Hair",
    "MSM_Cloth": "Cloth",
    "MSM_Eye": "Eye",
}


def material_row(short: str, props: dict) -> dict:
    row = {
        "path": short,
        "domain": DOMAIN_LABELS.get(tail(props.get("MaterialDomain"), "MD_Surface"), tail(props.get("MaterialDomain"), "Surface")),
        "blend": BLEND_LABELS.get(tail(props.get("BlendMode"), "BLEND_Opaque"), tail(props.get("BlendMode"), "Opaque")),
        "shading": SHADING_LABELS.get(tail(props.get("ShadingModel"), "MSM_DefaultLit"), tail(props.get("ShadingModel"), "DefaultLit")),
    }
    if props.get("TwoSided") is True:
        row["two_sided"] = True
    if props.get("bDisableDepthTest") is True:
        row["disable_depth_test"] = True
    if props.get("bUseMaterialAttributes") is True:
        row["material_attributes"] = True
    if props.get("AllowTranslucentCustomDepthWrites") is True:
        row["translucent_custom_depth_writes"] = True
    if "OpacityMaskClipValue" in props:
        row["opacity_mask_clip_value"] = props.get("OpacityMaskClipValue")
    if "BlendableLocation" in props:
        row["blendable_location"] = tail(props.get("BlendableLocation"), "")
    if "BlendablePriority" in props:
        row["blendable_priority"] = props.get("BlendablePriority")
    if props.get("bIsBlendable") is False:
        row["is_blendable"] = False
    if "BlendableOutputAlpha" in props:
        row["blendable_output_alpha"] = props.get("BlendableOutputAlpha")
    if "TranslucencyPass" in props:
        row["translucency_pass"] = tail(props.get("TranslucencyPass"), "")
    return row


def compute_facts(dump_path: str, sources: dict, filelist_path: str | None):
    rr = sources
    class_counts: collections.Counter = collections.Counter()
    packages_total = 0
    packages_ok = 0
    errors = []

    materials = []
    material_domain = collections.Counter()
    material_blend = collections.Counter()
    material_shading = collections.Counter()
    material_origin = collections.Counter()
    material_props = collections.Counter()
    material_flags = collections.Counter()
    mi_parents = collections.Counter()
    material_functions = []
    material_function_count = 0
    mpc_paths = []
    pp_dark_blendables = []

    tex_format = collections.Counter()
    tex_origin_format = {"game": collections.Counter(), "engine": collections.Counter()}
    tex_compression = collections.Counter()
    tex_lod_group = collections.Counter()
    tex_mip_hist = collections.Counter()
    tex_imported = collections.Counter()
    tex_cooked = collections.Counter()
    tex_diff_pairs = collections.Counter()
    tex_diff_count = 0
    tex_srgb_explicit_false = 0
    tex_srgb_explicit_true = 0
    tex_srgb_omitted = 0
    tex_never_stream = 0
    tex_virtual = 0
    tex_filter_specified = 0
    tex_address_specified = 0
    tex_origin = {"game": 0, "engine": 0}
    tex_est = {"total_bytes": 0, "game_bytes": 0, "engine_bytes": 0, "game_ui_bytes": 0, "counted": 0, "skipped": 0}
    BPP = {
        "PF_BC7": ("bc", 16), "PF_BC5": ("bc", 16), "PF_BC6H": ("bc", 16),
        "PF_DXT5": ("bc", 16), "PF_DXT1": ("bc", 8),
        "PF_B8G8R8A8": ("lin", 4), "PF_G8": ("lin", 1), "PF_FloatRGBA": ("lin", 8),
    }
    texture_arrays = []
    texture_cubes = []
    volume_textures = []
    media_textures = []
    media_props = []
    render_target2darray = []

    sprite_default_materials = collections.Counter()
    flipbook_fps = collections.Counter()
    flipbook_frames = []
    frame_maps = []

    meshes_top = []
    mesh_lod_hist = collections.Counter()
    mesh_section_hist = collections.Counter()
    mesh = {"total": 0, "game": 0, "engine": 0, "lod0_tris": 0, "game_lod0_tris": 0,
            "lod0_verts_reported": 0, "game_lod0_verts_reported": 0,
            "lod0_vertex_counts_present": 0, "multi_lod": 0, "multi_section": 0}

    light_props = collections.Counter()
    light_mobility = collections.Counter()
    light_units = collections.Counter()
    light_cast_shadows_false = 0
    light_cast_shadows_present = 0

    pp_override = collections.Counter()
    pp_setting_keys = collections.Counter()
    pp_blendables = collections.Counter()
    pp_unbound = 0
    pp_with_settings = 0

    niagara_usage = collections.Counter()
    niagara_systems = []
    media_players = []
    maps = {}
    map_export_counts = {}
    sandbox_actor_totals = collections.Counter()
    srs_bp_maps = []
    mesh_paths = []
    texture_paths = []  # not emitted; only for counts
    pp_vol_paths = []

    for line in open(dump_path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        packages_total += 1
        rec = json.loads(line)
        path = rec.get("path", "")
        if "error" in rec:
            errors.append({"path": path, "error": rec["error"]})
            continue
        packages_ok += 1
        short = short_path(path)
        is_map = short.endswith(".umap")
        map_types = collections.Counter() if is_map else None
        for e in rec.get("exports") or []:
            t = e.get("t") or ""
            class_counts[t] += 1
            d = e.get("data") or {}
            pr = d.get("Properties") or {}
            if is_map:
                map_types[t] += 1
                if t == "BP_StylizedRenderingSystem_C" and short not in srs_bp_maps:
                    srs_bp_maps.append(short)
            if t == "Material":
                row = material_row(short, pr)
                materials.append(row)
                material_domain[row["domain"]] += 1
                material_blend[row["blend"]] += 1
                material_shading[row["shading"]] += 1
                material_origin[origin_of(short)] += 1
                for k, v in pr.items():
                    material_props[k] += 1
                    if k.startswith(("bUsedWith", "bDisable", "Allow", "TwoSided", "bIsBlendable", "bCanMasked", "bCast")):
                        if v is True or isinstance(v, bool):
                            material_flags[k] += 1
            elif t == "MaterialInstanceConstant":
                mi_parents[norm_ref(pr.get("Parent"))] += 1
            elif t == "MaterialFunction":
                material_function_count += 1
                material_functions.append(short)
            elif t == "MaterialParameterCollection":
                mpc_paths.append(short)
            elif t == "BCS_PostProcessDarkBlendable":
                pp_dark_blendables.append({
                    "path": short,
                    "material": norm_ref(pr.get("Material")),
                    "properties": {k: v for k, v in pr.items() if k != "Material"},
                })
            elif t == "Texture2D":
                texture_paths.append(short)
                org = origin_of(short)
                tex_origin[org] += 1
                pf = str(d.get("PixelFormat") or "none")
                tex_format[pf] += 1
                tex_origin_format[org][pf] += 1
                if "CompressionSettings" in pr:
                    tex_compression[tail(pr.get("CompressionSettings"), "none")] += 1
                if "LODGroup" in pr:
                    tex_lod_group[tail(pr.get("LODGroup"), "none")] += 1
                mips = d.get("Mips") or []
                tex_mip_hist[len(mips)] += 1
                isz = pr.get("ImportedSize") or {}
                iw, ih = isz.get("X"), isz.get("Y")
                cw, ch = d.get("SizeX"), d.get("SizeY")
                if iw is not None and ih is not None and cw is not None and ch is not None:
                    tex_imported[(iw, ih)] += 1
                    tex_cooked[(cw, ch)] += 1
                    if (iw, ih) != (cw, ch):
                        tex_diff_count += 1
                        tex_diff_pairs[(iw, ih, cw, ch)] += 1
                if "SRGB" not in pr:
                    tex_srgb_omitted += 1
                elif pr.get("SRGB") is False:
                    tex_srgb_explicit_false += 1
                else:
                    tex_srgb_explicit_true += 1
                if pr.get("NeverStream") is True:
                    tex_never_stream += 1
                if pr.get("VirtualTextureStreaming") is True:
                    tex_virtual += 1
                if "Filter" in pr:
                    tex_filter_specified += 1
                if "AddressX" in pr or "AddressY" in pr:
                    tex_address_specified += 1
                if pf in BPP and cw and ch and mips:
                    kind, unit = BPP[pf]
                    b = 0
                    for m in mips:
                        mw = m.get("SizeX") or cw
                        mh = m.get("SizeY") or ch
                        if kind == "bc":
                            b += max(1, (int(mw) + 3) // 4) * max(1, (int(mh) + 3) // 4) * unit
                        else:
                            b += int(mw) * int(mh) * unit
                    tex_est["total_bytes"] += b
                    tex_est[org + "_bytes"] += b
                    if short.startswith("Bacchus/Art/UI/"):
                        tex_est["game_ui_bytes"] += b
                    tex_est["counted"] += 1
                else:
                    tex_est["skipped"] += 1
            elif t == "Texture2DArray":
                texture_arrays.append(short)
            elif t == "TextureCube":
                texture_cubes.append(short)
            elif t == "VolumeTexture":
                volume_textures.append(short)
            elif t == "TextureRenderTarget2DArray":
                render_target2darray.append(short)
            elif t == "MediaTexture":
                media_textures.append(short)
                media_props.append({
                    "path": short,
                    "player": norm_ref(pr.get("MediaPlayer")),
                    "auto_clear": pr.get("AutoClear"),
                    "clear_color": (pr.get("ClearColor") or {}).get("Hex") if isinstance(pr.get("ClearColor"), dict) else None,
                    "new_style_output": pr.get("NewStyleOutput"),
                })
            elif t == "PaperSprite":
                sprite_default_materials[norm_ref(pr.get("DefaultMaterial"))] += 1
            elif t == "PaperFlipbook":
                kf = pr.get("KeyFrames") or []
                flipbook_frames.append(len(kf))
                fps = pr.get("FramesPerSecond")
                if fps is not None:
                    flipbook_fps[str(float(fps))] += 1
            elif t == "BCS_TextureArrayFrameMap":
                f2s = pr.get("FrameToSlice") or []
                if isinstance(f2s, list) and f2s:
                    frame_maps.append({
                        "asset": short,
                        "export": e.get("n"),
                        "frames": len(f2s),
                        "slices": int(max(f2s)) + 1,
                    })
            elif t == "StaticMesh":
                rd = d.get("RenderData") or {}
                lods = rd.get("LODs") or []
                mesh["total"] += 1
                org = origin_of(short)
                mesh[org] += 1
                mesh_lod_hist[len(lods)] += 1
                if len(lods) > 1:
                    mesh["multi_lod"] += 1
                l0 = lods[0] if lods else {}
                sections = l0.get("Sections") or []
                mesh_section_hist[len(sections)] += 1
                if len(sections) > 1:
                    mesh["multi_section"] += 1
                tris = 0
                for s in sections:
                    try:
                        tris += int(s.get("NumTriangles") or 0)
                    except (TypeError, ValueError):
                        pass
                verts_raw = ((l0.get("PositionVertexBuffer") or {}).get("NumVertices")) or 0
                verts = int(verts_raw)
                mesh["lod0_tris"] += tris
                if verts > 0:
                    mesh["lod0_vertex_counts_present"] += 1
                    mesh["lod0_verts_reported"] += verts
                if org == "game":
                    mesh["game_lod0_tris"] += tris
                    if verts > 0:
                        mesh["game_lod0_verts_reported"] += verts
                mesh_paths.append(short)
                meshes_top.append({"path": short, "lod0_triangles": tris, "lods": len(lods),
                                   "sections": len(sections), "lod0_vertices": verts if verts > 0 else None})
            elif t in ("SpotLightComponent", "PointLightComponent", "DirectionalLightComponent",
                       "RectLightComponent", "SkyLightComponent"):
                for k in pr:
                    light_props[k] += 1
                if "Mobility" in pr:
                    light_mobility[tail(pr.get("Mobility"), "none")] += 1
                if "IntensityUnits" in pr:
                    light_units[tail(pr.get("IntensityUnits"), "none")] += 1
                if "CastShadows" in pr:
                    light_cast_shadows_present += 1
                    if pr.get("CastShadows") is False:
                        light_cast_shadows_false += 1
            elif t in ("PostProcessVolume", "PostProcessComponent"):
                if t == "PostProcessVolume":
                    pp_vol_paths.append(short)
                st = pr.get("Settings")
                if isinstance(st, dict):
                    pp_with_settings += 1
                    if pr.get("bUnbound") is True:
                        pp_unbound += 1
                    for k, v in st.items():
                        if k.startswith("bOverride_"):
                            if v is True:
                                pp_override[k[len("bOverride_"):]] += 1
                        elif k == "WeightedBlendables":
                            arr = (v or {}).get("Array") or []
                            for it in arr:
                                if isinstance(it, dict):
                                    obj = it.get("Object")
                                    pp_blendables[norm_ref(obj)] += 1
                        else:
                            pp_setting_keys[k] += 1
            elif t == "NiagaraScript":
                niagara_usage[tail(pr.get("Usage"), "none")] += 1
            elif t == "NiagaraSystem":
                niagara_systems.append(short)
            elif t == "MediaPlayer":
                media_players.append(short)
        if is_map:
            map_export_counts[short] = sum(map_types.values())
            maps[short] = True
            if short.startswith("Bacchus/Maps/Sandbox/"):
                for k in ("StaticMeshActor", "StaticMeshComponent", "PaperFlipbookActor",
                          "PaperFlipbookComponent", "PaperSpriteComponent", "WidgetComponent",
                          "NiagaraComponent", "SpotLight", "SpotLightComponent", "PointLight",
                          "PointLightComponent", "DirectionalLight", "DirectionalLightComponent",
                          "RectLight", "RectLightComponent", "SkyLight", "SkyLightComponent",
                          "PostProcessVolume", "BP_StylizedRenderingSystem_C", "BP_SRS_Fog_C",
                          "NiagaraActor", "CameraActor"):
                    sandbox_actor_totals[k] += map_types.get(k, 0)

    # ---- VFS summary (optional) ----
    vfs = {"available": False, "file_total": 0, "extension_counts": {}}
    if filelist_path and os.path.exists(filelist_path):
        lines = [l.strip() for l in open(filelist_path, encoding="utf-8") if l.strip()]
        ext_counts = collections.Counter()
        fab_families = collections.Counter()
        slate_paths = 0
        plugin_paths = collections.Counter()
        for l in lines:
            _, ext = os.path.splitext(l)
            ext_counts[ext.lower() or "(none)"] += 1
            if "_Fab/" in l:
                fab_families[l.split("_Fab/", 1)[1].split("/")[0]] += 1
            if "Engine/Content/Slate/" in l:
                slate_paths += 1
            for pname in ("Paper2D", "PaperZD", "Niagara", "CommonUI", "UINavigation",
                          "StylizedRenderingSystem", "AdvStylizedFramework", "AnimeAuraVFX",
                          "ScreenFX", "MagicPotion", "GKnight", "ToonShader", "ExampleContent",
                          "ElectraPlayer", "WmfMedia"):
                if "/" + pname + "/" in l or pname in l:
                    plugin_paths[pname] += 1
        vfs = {
            "available": True,
            "file_total": len(lines),
            "extension_counts": {k: ext_counts[k] for k in sorted(ext_counts)},
            "extension_top": [[k, v] for k, v in ext_counts.most_common(12)],
            "fab_families": {k: fab_families[k] for k in sorted(fab_families)},
            "slate_content_paths": slate_paths,
            "plugin_path_hits": {k: plugin_paths[k] for k in sorted(plugin_paths)},
        }

    # ---- config summaries from render_sources.json ----
    up = rr.get("uproject", {})
    plugins = up.get("plugins", {})
    enabled = set(plugins.get("enabled", []))
    render_plugin_candidates = [
        "BinkMedia", "ElectraPlayer", "WebMMedia", "AvfMedia", "CommonUI",
        "NiagaraUIRenderer", "TextureGraph", "Text3D", "ImGui", "MediaPlate",
        "TmvMedia", "ProceduralMeshComponent", "WaveTable", "Metasound",
        "ModelViewViewModel", "GeometryScripting", "Paper2D", "PaperZD", "Niagara",
    ]
    de = rr.get("ini", {}).get("DefaultEngine.ini", {})
    dg = rr.get("ini", {}).get("DefaultGame.ini", {}).get("sections", {})
    pkg = dg.get("ProjectPackagingSettings", {})
    config = {
        "engine_association": up.get("engine_association"),
        "project_name": dg.get("GeneralProjectSettings", {}).get("ProjectName"),
        "project_version": dg.get("GeneralProjectSettings", {}).get("ProjectVersion"),
        "game_default_map": de.get("GameMapsSettings", {}).get("GameDefaultMap"),
        "renderer_settings": de.get("RendererSettings", {}),
        "default_rhi": de.get("WindowsTargetSettings", {}).get("DefaultGraphicsRHI"),
        "d3d11_shader_formats": de.get("WindowsTargetSettings", {}).get("D3D11TargetedShaderFormats"),
        "plugins_total": plugins.get("total"),
        "plugins_enabled": plugins.get("enabled_count"),
        "plugins_disabled": plugins.get("disabled_count"),
        "render_plugins_enabled": [p for p in render_plugin_candidates if p in enabled],
        "maps_to_cook": pkg.get("MapsToCook", []),
        "directories_always_cook": pkg.get("DirectoriesToAlwaysCook", []),
        "directories_never_cook": pkg.get("DirectoriesToNeverCook", []),
        "dirs_staged_as_ufs": pkg.get("DirectoriesToAlwaysStageAsUFS", []),
        "b_skip_movies": pkg.get("bSkipMovies"),
        "package_compression": {
            "format": pkg.get("PackageCompressionFormat"),
            "method": pkg.get("PackageCompressionMethod"),
            "use_iostore": pkg.get("bUseIoStore"),
            "use_pak": pkg.get("bUsePakFile"),
            "share_material_shader_code": pkg.get("bShareMaterialShaderCode"),
            "cook_maps_only": pkg.get("bCookMapsOnly"),
        },
        "shader_archives": rr.get("shader_archives", []),
        "other_extracted": rr.get("other_extracted", []),
        "pak_files": rr.get("pak_files", []),
    }

    tex_arrays_game = [p for p in texture_arrays if origin_of(p) == "game"]

    facts = {
        "dump": {
            "packages_total": packages_total,
            "packages_ok": packages_ok,
            "packages_error": len(errors),
            "errors": errors,
            "export_total": sum(class_counts.values()),
            "distinct_export_classes": len(class_counts),
        },
        "vfs": vfs,
        "config": config,
        "class_counts": {k: class_counts[k] for k in sorted(class_counts)},
        "class_probe": {k: class_counts.get(k, 0) for k in sorted(set(ABSENT_CLASS_PROBE) | set(class_counts))},
        "materials": {
            "total": len(materials),
            "by_domain": {k: material_domain[k] for k in sorted(material_domain)},
            "by_blend": {k: material_blend[k] for k in sorted(material_blend)},
            "by_shading_model": {k: material_shading[k] for k in sorted(material_shading)},
            "by_origin": {k: material_origin[k] for k in sorted(material_origin)},
            "two_sided": material_props.get("TwoSided", 0),
            "disable_depth_test": material_props.get("bDisableDepthTest", 0),
            "opacity_mask_clip_value": material_props.get("OpacityMaskClipValue", 0),
            "translucency_pass": material_props.get("TranslucencyPass", 0),
            "allow_translucent_custom_depth_writes": material_props.get("AllowTranslucentCustomDepthWrites", 0),
            "translucency_lighting_mode": material_props.get("TranslucencyLightingMode", 0),
            "use_translucency_vertex_fog": material_props.get("bUseTranslucencyVertexFog", 0),
            "blendable_priority": material_props.get("BlendablePriority", 0),
            "blendable_location": material_props.get("BlendableLocation", 0),
            "blendable_output_alpha": material_props.get("BlendableOutputAlpha", 0),
            "use_material_attributes": material_props.get("bUseMaterialAttributes", 0),
            "property_presence": {k: material_props[k] for k in sorted(material_props)},
            "material_instance_constants": class_counts.get("MaterialInstanceConstant", 0),
            "material_instance_dynamics": class_counts.get("MaterialInstanceDynamic", 0),
            "material_function_count": material_function_count,
            "material_function_origin": {
                "game": sum(1 for p in material_functions if origin_of(p) == "game"),
                "engine": sum(1 for p in material_functions if origin_of(p) == "engine"),
            },
            "material_parameter_collections": sorted(mpc_paths),
            "pp_dark_blendables": pp_dark_blendables,
        },
        "material_inventory": sorted(materials, key=lambda r: r["path"]),
        "material_function_paths": sorted(material_functions),
        "material_instance_parents": {k: mi_parents[k] for k in sorted(mi_parents)},
        "textures": {
            "texture2d_total": sum(tex_origin.values()),
            "origin": tex_origin,
            "format_total": {k: tex_format[k] for k in sorted(tex_format)},
            "origin_format": {o: {k: tex_origin_format[o][k] for k in sorted(tex_origin_format[o])} for o in ("game", "engine")},
            "compression_settings": {k: tex_compression[k] for k in sorted(tex_compression)},
            "lod_groups": {k: tex_lod_group[k] for k in sorted(tex_lod_group)},
            "mip_histogram": {str(k): tex_mip_hist[k] for k in sorted(tex_mip_hist)},
            "imported_size_top": [[k[0], k[1], v] for k, v in tex_imported.most_common(10)],
            "cooked_size_top": [[k[0], k[1], v] for k, v in tex_cooked.most_common(10)],
            "imported_vs_cooked_changed": tex_diff_count,
            "imported_3840x2160": tex_imported.get((3840, 2160), 0),
            "cooked_1920x1080": tex_cooked.get((1920, 1080), 0),
            "downscaled_3840x2160_to_1920x1080": tex_diff_pairs.get((3840, 2160, 1920, 1080), 0),
            "top_downscale_pairs": [[k[0], k[1], k[2], k[3], v] for k, v in tex_diff_pairs.most_common(8)],
            "srgb_explicit_false": tex_srgb_explicit_false,
            "srgb_explicit_true": tex_srgb_explicit_true,
            "srgb_omitted_default_true": tex_srgb_omitted,
            "never_stream": tex_never_stream,
            "virtual_texture_streaming": tex_virtual,
            "filter_specified": tex_filter_specified,
            "address_specified": tex_address_specified,
            "estimated_cooked_bytes": tex_est["total_bytes"],
            "estimated_cooked_mib": round(tex_est["total_bytes"] / 1048576.0, 1),
            "estimated_game_mib": round(tex_est["game_bytes"] / 1048576.0, 1),
            "estimated_engine_mib": round(tex_est["engine_bytes"] / 1048576.0, 1),
            "estimated_game_ui_mib": round(tex_est["game_ui_bytes"] / 1048576.0, 1),
            "estimated_textures_counted": tex_est["counted"],
            "estimated_textures_skipped": tex_est["skipped"],
            "texture2darray_count": len(texture_arrays),
            "texture2darray_game_count": len(tex_arrays_game),
            "texture2darray_paths": sorted(texture_arrays),
            "texturecube_paths": sorted(texture_cubes),
            "volumetexture_paths": sorted(volume_textures),
            "mediatexture_paths": sorted(media_textures),
            "texturerendertarget2darray_paths": sorted(render_target2darray),
        },
        "sprites": {
            "paper_sprite": class_counts.get("PaperSprite", 0),
            "paper_flipbook": class_counts.get("PaperFlipbook", 0),
            "paper_flipbook_component": class_counts.get("PaperFlipbookComponent", 0),
            "paper_sprite_component": class_counts.get("PaperSpriteComponent", 0),
            "paper_flipbook_actor": class_counts.get("PaperFlipbookActor", 0),
            "paper_zd_animation_component": class_counts.get("PaperZDAnimationComponent", 0),
            "flipbook_frames_total": sum(flipbook_frames),
            "flipbook_frames_min": min(flipbook_frames) if flipbook_frames else 0,
            "flipbook_frames_max": max(flipbook_frames) if flipbook_frames else 0,
            "flipbook_fps_histogram": {k: flipbook_fps[k] for k in sorted(flipbook_fps, key=float)},
            "sprite_default_materials": {k: sprite_default_materials[k] for k in sorted(sprite_default_materials)},
            "frame_maps": sorted(frame_maps, key=lambda x: x["asset"]),
            "frame_map_total_frames": sum(m["frames"] for m in frame_maps),
            "texture_arrays_game": sorted(tex_arrays_game),
        },
        "meshes": {
            **mesh,
            "lod_histogram": {str(k): mesh_lod_hist[k] for k in sorted(mesh_lod_hist)},
            "section_histogram": {str(k): mesh_section_hist[k] for k in sorted(mesh_section_hist)},
            "top_meshes": sorted(meshes_top, key=lambda x: (-x["lod0_triangles"], x["path"]))[:10],
        },
        "ui": {
            "widget_blueprint_generated_class": class_counts.get("WidgetBlueprintGeneratedClass", 0),
            "widget_tree": class_counts.get("WidgetTree", 0),
            "image": class_counts.get("Image", 0),
            "text_block": class_counts.get("TextBlock", 0),
            "canvas_panel": class_counts.get("CanvasPanel", 0),
            "canvas_panel_slot": class_counts.get("CanvasPanelSlot", 0),
            "overlay": class_counts.get("Overlay", 0),
            "overlay_slot": class_counts.get("OverlaySlot", 0),
            "horizontal_box_slot": class_counts.get("HorizontalBoxSlot", 0),
            "vertical_box_slot": class_counts.get("VerticalBoxSlot", 0),
            "button": class_counts.get("Button", 0),
            "scale_box": class_counts.get("ScaleBox", 0),
            "scale_box_slot": class_counts.get("ScaleBoxSlot", 0),
            "widget_switcher": class_counts.get("WidgetSwitcher", 0),
            "widget_component": class_counts.get("WidgetComponent", 0),
            "widget_animation": class_counts.get("WidgetAnimation", 0),
            "movie_scene_2d_transform_section": class_counts.get("MovieScene2DTransformSection", 0),
            "movie_scene_2d_transform_track": class_counts.get("MovieScene2DTransformTrack", 0),
            "movie_scene_float_section": class_counts.get("MovieSceneFloatSection", 0),
            "movie_scene_float_track": class_counts.get("MovieSceneFloatTrack", 0),
            "font": class_counts.get("Font", 0),
            "font_face": class_counts.get("FontFace", 0),
            "ui_texture_group_count": tex_lod_group.get("TEXTUREGROUP_UI", 0),
            "texturegroup_pixels2d": tex_lod_group.get("TEXTUREGROUP_Pixels2D", 0),
            "ui_art_texture_count": sum(1 for p in texture_paths if p.startswith("Bacchus/Art/UI/")),
        },
        "lights": {
            "classes": {k: class_counts.get(k, 0) for k in (
                "SpotLight", "SpotLightComponent", "PointLight", "PointLightComponent",
                "DirectionalLight", "DirectionalLightComponent", "SkyLight", "SkyLightComponent",
                "RectLight", "RectLightComponent")},
            "components_total": sum(class_counts.get(k, 0) for k in (
                "SpotLightComponent", "PointLightComponent", "DirectionalLightComponent",
                "SkyLightComponent", "RectLightComponent")),
            "actors_total": sum(class_counts.get(k, 0) for k in (
                "SpotLight", "PointLight", "DirectionalLight", "SkyLight", "RectLight")),
            "mobility": {k: light_mobility[k] for k in sorted(light_mobility)},
            "intensity_units": {k: light_units[k] for k in sorted(light_units)},
            "cast_shadows_property_present": light_cast_shadows_present,
            "cast_shadows_false_explicit": light_cast_shadows_false,
            "property_presence": {k: light_props[k] for k in sorted(light_props)},
            "maps_with_srs_blueprint": sorted(srs_bp_maps),
        },
        "postprocess": {
            "post_process_volume": class_counts.get("PostProcessVolume", 0),
            "post_process_component": class_counts.get("PostProcessComponent", 0),
            "with_settings": pp_with_settings,
            "unbound": pp_unbound,
            "override_key_counts": {k: pp_override[k] for k in sorted(pp_override)},
            "setting_key_counts": {k: pp_setting_keys[k] for k in sorted(pp_setting_keys)},
            "weighted_blendables": {k: pp_blendables[k] for k in sorted(pp_blendables)},
            "pp_domain_material_count": material_domain.get("PostProcess", 0),
        },
        "media": {
            "file_media_source": class_counts.get("FileMediaSource", 0),
            "media_player": class_counts.get("MediaPlayer", 0),
            "media_texture": class_counts.get("MediaTexture", 0),
            "media_sound_component": class_counts.get("MediaSoundComponent", 0),
            "media_player_handler": class_counts.get("BCS_MediaPlayerHandler", 0),
            "play_movie_command": class_counts.get("BCS_ChobiCommand_PlayMovie", 0),
            "media_players": sorted(media_players),
            "media_textures": sorted(media_textures),
            "media_texture_props": sorted(media_props, key=lambda x: x["path"]),
            "mp4_files": vfs.get("extension_counts", {}).get(".mp4", 0) if vfs.get("available") else None,
        },
        "niagara": {
            "system": class_counts.get("NiagaraSystem", 0),
            "emitter": class_counts.get("NiagaraEmitter", 0),
            "script": class_counts.get("NiagaraScript", 0),
            "component": class_counts.get("NiagaraComponent", 0),
            "sprite_renderer_properties": class_counts.get("NiagaraSpriteRendererProperties", 0),
            "simulation_stage_generic": class_counts.get("NiagaraSimulationStageGeneric", 0),
            "script_usage": {k: niagara_usage[k] for k in sorted(niagara_usage)},
            "systems": sorted(niagara_systems),
            "data_interfaces": {k: class_counts[k] for k in sorted(class_counts) if k.startswith("NiagaraDataInterface")},
        },
        "camera_sequences": {
            "camera_component": class_counts.get("CameraComponent", 0),
            "cine_camera_actor": class_counts.get("CineCameraActor", 0),
            "camera_rig_asset": class_counts.get("CameraRigAsset", 0),
            "camera_shake_asset": class_counts.get("CameraShakeAsset", 0),
            "movie_scene": class_counts.get("MovieScene", 0),
            "level_sequence": class_counts.get("LevelSequence", 0),
            "movie_scene_float_track": class_counts.get("MovieSceneFloatTrack", 0),
            "movie_scene_2d_transform_track": class_counts.get("MovieScene2DTransformTrack", 0),
            "movie_scene_3d_transform_track": class_counts.get("MovieScene3DTransformTrack", 0),
            "movie_scene_camera_shake_section": class_counts.get("MovieSceneCameraShakeSection", 0),
            "set_camera_offset_command": class_counts.get("BCS_ChobiCommand_SetCameraOffset", 0),
            "set_camera_fov_command": class_counts.get("BCS_ChobiCommand_SetCameraFOV", 0),
            "camera_shake_command": class_counts.get("BCS_ChobiCommand_CameraShake", 0),
        },
        "maps": {
            "count": len(maps),
            "paths": sorted(maps),
            "export_counts": {k: map_export_counts[k] for k in sorted(map_export_counts)},
            "sandbox_actor_totals": {k: sandbox_actor_totals[k] for k in sorted(sandbox_actor_totals)},
            "srs_blueprint_maps": sorted(srs_bp_maps),
        },
        "render_targets": {
            "texture_render_target_2d": class_counts.get("TextureRenderTarget2D", 0),
            "texture_render_target_cube": class_counts.get("TextureRenderTargetCube", 0),
            "texture_render_target_2d_array": class_counts.get("TextureRenderTarget2DArray", 0),
            "scene_capture_2d": class_counts.get("SceneCapture2D", 0),
            "scene_capture_component_2d": class_counts.get("SceneCaptureComponent2D", 0),
            "niagara_render_target_2d_interface": class_counts.get("NiagaraDataInterfaceRenderTarget2D", 0),
            "media_texture": class_counts.get("MediaTexture", 0),
            "texture2darray": class_counts.get("Texture2DArray", 0),
            "texturecube": class_counts.get("TextureCube", 0),
            "volumetexture": class_counts.get("VolumeTexture", 0),
            "widget_component": class_counts.get("WidgetComponent", 0),
            "custom_depth_cvar": de.get("RendererSettings", {}).get("r.CustomDepth"),
        },
        "fonts": {
            "font": class_counts.get("Font", 0),
            "font_face": class_counts.get("FontFace", 0),
            "ufont_files": vfs.get("extension_counts", {}).get(".ufont", 0) if vfs.get("available") else None,
            "ttf_files": vfs.get("extension_counts", {}).get(".ttf", 0) if vfs.get("available") else None,
        },
    }
    return facts


# ---------------------------------------------------------------------------
# Feature / backlog definitions
# ---------------------------------------------------------------------------

TIER_POLICY = {
    "P0": {
        "name": "First playable frame",
        "definition": "Minimum renderer for the first interactive gameplay frame with real assets: mixed 3D world + 2D sprite/flipbook/UI layers, static meshes, material/pipeline state, forward lighting, camera matrices and a pinned colour pipeline. Maps to c06 M4 foundations and the start of M5.",
    },
    "P1": {
        "name": "Gameplay-loop presentation stack",
        "definition": "Presentation features needed for the complete boot -> comic/event video -> gameplay loop: linear-HDR post-processing chain and blendable PP materials, render targets with custom depth/stencil masks, and decoded-video media-texture surfaces. Maps to c06 M5.",
    },
    "P2": {
        "name": "Visual parity / polish",
        "definition": "Effects that improve fidelity without blocking gameplay: a clean-room sprite particle/VFX system replacing Niagara, world-space 3D widgets and optional shadow maps.",
    },
    "P3": {
        "name": "Out of scope / not required",
        "definition": "Engine features disabled by project config, absent from placed content or editor-only; listed in `excluded` instead of backlog work.",
    },
}

# Backlog items whose delivery is intentionally later than their prerequisite feature.
BACKLOG_PRIORITY_OVERRIDE = {
    "RB-19": "P2",  # optional shadow-map pass; gameplay lighting works without it at P0
}

# Backlog catalog: id -> (title, milestone, area, description, acceptance)
BACKLOG = {
    "RB-01": ("Depth-stencil target + 3D camera pipeline", "M4", "renderer/api",
              "Add a depth-stencil attachment and a 3D view-projection path to the neutral renderer so 3D meshes, world-space sprites and the 2D/UI layer can share one frame.",
              ["depth test/write flags in PipelineDesc; D24S8 target on software and RADV; GNM depth target behind DG_PS4_GNM",
               "mesh test draws depth-correct overlapping triangles in the software golden test"]),
    "RB-02": ("Render-pass and layer ordering", "M4", "renderer/core",
              "Introduce an explicit pass/order model: 3D opaque -> 3D translucent -> flipbook/sprite 2D layer -> post-process chain -> UI, with per-object sort keys for translucent and sprite layers.",
              ["ordered render graph executes passes in documented order", "translucent sprite/mesh sorting test in host tests"]),
    "RB-03": ("Scissor/clip rects + UI pipeline state batching", "M4", "renderer/api",
              "Add scissor/clip rectangles to PipelineDesc/draw state and batch UI quads by texture/pipeline; UMG panels require clipping and many Image/TextBlock quads per frame.",
              ["scissor rect clipped in software golden", "UI batching keeps one pipeline per texture/blend state in capture"]),
    "RB-04": ("Dynamic texture update path (font atlas, video frames)", "M4", "renderer/api",
              "Add an efficient updateTexture path (staging ring / persistent buffer) for per-frame RGBA uploads used by font atlas glyph pages and decoded video frames.",
              ["updateTexture works for both software and RADV staging path", "per-frame upload throughput measured on host"]),
    "RB-05": ("Texture format extension: BC5/G8 (+BC6H), arrays/cubes/volumes", "M4", "renderer/formats",
              "Extend the format enum and upload paths for PF_BC5 normal maps (78 textures), PF_G8 masks (12), optional PF_BC6H (1 engine LUT), and add 2D-array/cube/volume resource kinds.",
              ["format mapping table extended in docs/ps4/renderer_plan.md", "software test decodes BC5/G8 fixtures; RADV pipeline compiles with VK_FORMAT_BC5_UNORM_BLOCK"]),
    "RB-06": ("Masked/alpha-test + additive blend pipeline states", "M4", "renderer/api",
              "Extend BlendMode/pipeline state with Masked (opacity mask clip + discard), Additive, and any masked two-sided sprite variants; 352 sprites use MI_SpriteMaterialMask and 16 materials are Masked, 7 Additive.",
              ["software golden covers alpha-test and additive", "RADV/GNM state tables map each blend mode"]),
    "RB-07": ("Sprite vertex format, UV atlas rects and flipbook draw API", "M4", "renderer/api",
              "Add a compact sprite/quad batch path carrying per-vertex UV sub-rect and tint, and a flipbook helper that advances frames/slices from cook-time metadata (BakedRenderData / FrameToSlice).",
              ["flipbook test plays a 24 fps 24-frame flipbook from dumped PaperFlipbook/PaperSprite metadata", "one draw call per texture atlas batch"]),
    "RB-08": ("Texture array sampled binding + slice select", "M4", "renderer/shaders",
              "Support Texture2DArray resources and a slice/array index in the sprite/character shader for BaseM_T2DArrayAnimation* and the 5 BCS_TextureArrayFrameMap assets.",
              ["RADV sampled 2D array (VkImageViewType 2D_ARRAY) upload + shader `sampler2DArray`", "GNM array texture plan documented for M4 parity"]),
    "RB-09": ("Mip/sampler state objects + sRGB texture views", "M4", "renderer/api",
              "Add sampler objects (filter, wrap, mip bias/LOD) and explicit sRGB view creation for colour textures; 212 textures override Filter, 43/42 override AddressX/Y, 139 set SRGB explicitly.",
              ["sRGB decode verified in software golden", "Vulkan sRGB VkImageView + VkSampler created from TextureDesc"]),
    "RB-10": ("Async texture upload + streaming memory budget", "M4", "renderer/core",
              "Add deferred/async uploads and an on-demand texture residency policy; estimated cooked Texture2D payload is ~981.8 MiB and 623 textures set NeverStream=True, so the PS4 port needs an explicit budget and residency manifest.",
              ["budget report per level from cook-time JSON", "no upload stall longer than one 16.6 ms frame on host benchmark"]),
    "RB-11": ("Mesh vertex/index buffer resources + vertex layouts", "M4", "renderer/api",
              "Add persistent vertex/index buffers and a mesh vertex layout (position, normal, tangent, UV, colour) to the neutral backend; current Vertex is a 2D pos+uv+rgba struct.",
              ["software rasterizer draws indexed static mesh with depth", "RADV vertex input state compiled for the layout"]),
    "RB-12": ("LOD selection + multi-section draw submission", "M5", "renderer/integration",
              "Select a mesh LOD per view (22 meshes ship 3-6 LODs) and submit one draw per material section (25 meshes have 2-8 sections; total LOD0 is 800,187 triangles / 698,959 vertices).",
              ["test scene draws the 10 heaviest game meshes at LOD0 within frame budget", "LOD screen-size thresholds honored in integration layer"]),
    "RB-13": ("Material instance/parameter data model + shader permutation table", "M4", "renderer/materials",
              "Define a cooked material manifest (parent shader family, blend/depth/two-sided state, MIC parameter overrides, texture slots, MPC links) and derive the shader permutation set from it.",
              ["manifest generated by e09 follow-up tooling for all 163 materials + 175 MICs + 3 MPCs", "permutation count and required shader list documented"]),
    "RB-14": ("Clean-room sprite/UI shader pair (masked, translucent, sRGB)", "M2", "renderer/shaders",
              "Add sprite and UI GLSL 450 shaders (texture x tint, alpha blend, opacity-mask clip variant, sRGB decode) compiled to SPIR-V and PSBC .sb for the GNM M2 milestone.",
              ["GLSL compiles with glslang -V and PSBC when provisioned", "software golden matches direct blend formula"]),
    "RB-15": ("3D stylized lit/unlit mesh shader set", "M4", "renderer/shaders",
              "Author clean-room mesh shaders for the material families evidenced by cooked metadata: unlit/masked world props, DefaultLit stylized surface (normal map, vertex colour, SRS gradient LUT approximation, directional/point/spot lights).",
              ["shader variants for unlit, masked, default-lit and translucent", "visual comparison checklist against reference captures"]),
    "RB-16": ("Shader permutation build + reflection-driven binding manifest", "M4", "renderer/core",
              "Extend scripts/compile_shaders.py / build tooling so shader permutations compile deterministically to SPIR-V and PSBC .sb with a JSON manifest of uniform/texture bindings (no ad-hoc offsets).",
              ["manifest lists all pipelines and bindings", "CI verifies SPIR-V magic/version and optional --require-psbc"]),
    "RB-17": ("Depth/stencil/cull state + translucency sort keys", "M4", "renderer/api",
              "Expose depth test/write, cull/two-sided, opacity clip and custom-depth-write state per pipeline; add sort keys for translucent meshes and 2D sprites.",
              ["state validation matrix in host tests", "sort-key ordering unit test"]),
    "RB-18": ("Forward light UBO/constant layout", "M4", "renderer/api",
              "Define a fixed-size per-frame light block for directional/point/spot/rect lights plus skylight ambient (76 light actors / 82 components in content; lights are Movable; static lighting and Lumen are disabled).",
              ["light block shared by software and RADV shaders", "spot cone/attenuation math covered by a unit test"]),
    "RB-19": ("Optional shadow-map pass", "M5", "renderer/core",
              "If stylized shadows are kept, add a single directional/spot shadow-map pass feeding the lighting shader; 12 light components explicitly disable CastShadows and virtual shadow maps are off.",
              ["shadow pass behind a quality flag", "no shadow work when disabled"]),
    "RB-20": ("HDR RGBA16F target + tonemap/bloom/grade/vignette pass graph", "M4", "renderer/post",
              "Add linear HDR offscreen rendering and the fixed post chain evidenced by PostProcessVolume settings: exposure, filmic tonemap (Slope/Toe/Shoulder), bloom, colour grading (saturation/contrast/gamma/gain/offset, shadows/midtones, white balance/temp), vignette and grain.",
              ["software golden: HDR triangle -> tonemap -> sRGB8", "RADV renders the same pass graph into a linear intermediate"]),
    "RB-21": ("Post-process material pass interface", "M5", "renderer/post",
              "Allow post-process materials (MD_PostProcess) to run as fullscreen passes with scene colour/linear depth/custom depth/stencil inputs, honoring BlendableLocation/Location order and BlendablePriority and blendable weights from volumes.",
              ["pass ordering reproduces LevelLook(5) -> outlines(101) -> fog(126) -> DoF(1000) chain", "no-op when no blendables are bound"]),
    "RB-22": ("FXAA/AA resolve pass", "M5", "renderer/post",
              "Implement the FXAA (r.AntiAliasingMethod=1) resolve before final sRGB encode; motion blur is disabled (r.DefaultFeature.MotionBlur=False).",
              ["FXAA toggle exposed in renderer config", "hash/pixel-diff check on synthetic edge scene"]),
    "RB-23": ("Render-target resource + pass/framebuffer abstraction", "M4", "renderer/api",
              "Add offscreen render targets (RGBA8/RGBA16F/D24S8), framebuffer/render-pass objects and sampling of a render target as a texture; needed by HDR post, 3D widgets and optional VFX render targets.",
              ["createRenderTarget + bind/sample tested on software and RADV", "GNM resource path documented for M4+"]),
    "RB-24": ("Custom depth/stencil pass + RemovePostProcess stencil mask", "M5", "renderer/post",
              "Add a custom-depth/stencil pre-pass (r.CustomDepth=3) and use its stencil mask to exclude *_RemovePostProcess sprite/T2DArray/widget materials from the world post-process blendables; SRS outlines also consume depth.",
              ["masked objects bypass selected blendables in a test scene", "stencil layout documented"]),
    "RB-25": ("Media texture surface + chroma-key material path", "M5", "renderer/integration",
              "Wire decoded video frames (85 mp4 sources, 8 MediaTextures) into a per-frame RGBA texture surface sampled by UI/quads, including MD_UI masked chroma-key materials (green ClearColor is used on RunSkill video).",
              ["boot/comic/runskill video frames draw through the same media-texture API", "coordinate work with the video decode task"]),
    "RB-26": ("CPU sprite particle system + VFX catalog parity", "M5", "renderer/integration",
              "Build a clean-room CPU sprite particle system (billboards, sub-UV animation, curves, additive/alpha blend) to visually replace the 6 Niagara systems whose cooked VM bytecode is not portable; keep flipbook VFX on R-03.",
              ["parameter checklist per Niagara system (spawn rate, lifetime, velocity, colour, subimage)", "VFX side-by-side review against reference captures"]),
    "RB-27": ("Camera matrix/viewport uniform contract", "M4", "renderer/api",
              "Define per-frame camera uniforms (view-projection, ortho UI matrix, viewport/scissor) and allow 2D UI and 3D world cameras in the same frame; camera rigs/sequences stay in gameplay code.",
              ["two-camera frame test (perspective world + ortho UI)", "uniform layout shared with GNM user-data CB"]),
    "RB-28": ("World-space UI pass-through", "M5", "renderer/integration",
              "Render a UMG/widget layer into an offscreen RGBA8 target and map it onto a 3D quad with the Widget3DPassThrough-style translucent shader (5 WidgetComponents, 2 on the gameplay map).",
              ["world-space widget test renders text/image into a 3D quad", "depends on RB-23"]),
    "RB-29": ("Colour-space golden tests (sRGB decode, linear HDR, encode)", "M4", "renderer/tests",
              "Pin the colour contract with golden tests: sRGB texture decode, linear-light blending and post output encode, plus documented pass-through mode for legacy 2D golden images.",
              ["software golden hash updated with documented sRGB policy", "test vectors for texture/UI/target combinations"]),
    "RB-30": ("PS4 scanout/sRGB format A/B validation", "M2", "ps4/hardware",
              "On hardware resolve c06 section 6.3: compare GNM_FMT_R8G8B8A8_SRGB vs UNORM render targets with A8B8G8R8 scanout against the documented golden, and confirm BC7/BC5 tiling layout on GNM.",
              ["photo/readback comparison recorded on PS4", "format decision recorded in docs/ps4/renderer_plan.md"]),
}


def ev(facts, metric, detail=None):
    cur = facts
    for part in metric.split("."):
        if isinstance(cur, dict):
            cur = cur[part]
        elif isinstance(cur, list):
            cur = cur[int(part)]
        else:
            raise KeyError(metric)
    item = {"metric": metric, "value": cur}
    if detail:
        item["detail"] = detail
    return item


def build_features(facts):
    f = facts
    feats = []

    def add(fid, category, name, tier, requirement, evidence, mapping, backlog):
        feats.append({
            "id": fid,
            "category": category,
            "name": name,
            "tier": tier,
            "requirement": requirement,
            "evidence": evidence,
            "mapping": mapping,
            "backlog": backlog,
        })

    # R-01 -----------------------------------------------------------------
    add("R-01", "scene_composition", "2D/3D mixed scene composition with streamed sublevels", "P0",
        "Render the main gameplay scene as a 3D environment (static-mesh props, flipbooks and lights in streamed sublevels) with 2D sprite/flipbook and UI layers composited on top, using a perspective camera for the world and a screen-space camera for UI.",
        [
            ev(f, "maps.count", "all .umap packages mounted"),
            ev(f, "config.maps_to_cook", "cook is maps-only"),
            ev(f, "maps.sandbox_actor_totals", "sum across Bacchus/Maps/Sandbox/* sublevels"),
            ev(f, "config.game_default_map", "boot map"),
        ],
        {
            "host_api": "src/render/renderer.h is 2D-first: drawTriangles/drawQuad/drawRect use screen-space x/y Vertex (float x,y + uv + rgba), no depth buffer, no projection matrix, no render passes.",
            "software": "Software backend rasterizes 2D triangles/quads only; needs a z-buffered 3D path for mixed-scene golden tests.",
            "ps4_vulkan": "RADV/ps4-kit: perspective pipeline with view-proj UBO, D24S8 depth attachment, 3D opaque -> 3D translucent -> sprite -> post -> UI pass order (c06 M4 scope).",
            "ps4_gnm": "GNM direct: M1 clear+triangle only; M2 adds 2D textures/UI; M4 adds depth+mesh path via fetch shader/vertex buffers.",
            "gap": ["No depth-stencil or 3D camera in host API", "No render-pass ordering model", "No 3D mesh submission"],
        }, ["RB-01", "RB-02"])

    # R-02 -----------------------------------------------------------------
    add("R-02", "ui", "2D UI, text and animated widget layer (UMG/CommonUI/Slate)", "P0",
        "Draw textured, tinted, alpha-blended pixel-space quads for UMG widgets (Images, TextBlocks, panels, buttons), support scissor/clipping, widget transforms/animation and dynamic font-atlas textures.",
        [
            ev(f, "ui.widget_blueprint_generated_class"),
            ev(f, "ui.image"),
            ev(f, "ui.text_block"),
            ev(f, "ui.canvas_panel"),
            ev(f, "ui.canvas_panel_slot"),
            ev(f, "ui.widget_animation"),
            ev(f, "ui.movie_scene_2d_transform_section"),
            ev(f, "ui.font"),
            ev(f, "ui.font_face"),
            ev(f, "ui.ui_texture_group_count"),
            ev(f, "vfs.slate_content_paths", "Engine/Content/Slate paths in mounted VFS"),
            ev(f, "config.dirs_staged_as_ufs", "Slate staged as UFS"),
        ],
        {
            "host_api": "drawQuad/drawRect with BlendMode::Alpha, FilterMode Nearest/Linear, WrapMode Clamp/Repeat and TextureFormat RGBA8/RGB8 already match pixel-space UI quads; drawRect uses a 1x1 white texture fallback.",
            "software": "2D alpha-blended quad rasterization is the reference golden path (d04).",
            "ps4_vulkan": "ui.vert/ui.frag SPIR-V pair with push-constant pixel rect and SRC_ALPHA/ONE_MINUS_SRC_ALPHA blend; needs scissor/clip and sRGB texture views.",
            "ps4_gnm": "M2 UI quad via RECTLIST draw, blend control, pixel-space transform, Ssharp/Tsharp; shader .sb not yet built (no PSBC).",
            "gap": ["No scissor/clip rectangle in API", "No masked/additive UI states", "Text layout/font atlas handled by d05 UI layer; renderer needs dynamic texture upload (RB-04) and sRGB sampling (RB-29)"],
        }, ["RB-03", "RB-04", "RB-29"])

    # R-03 -----------------------------------------------------------------
    add("R-03", "sprites", "Paper2D sprites, flipbook playback and Texture2DArray frame animation", "P0",
        "Draw PaperSprite quads with per-sprite atlas UVs and tint, play PaperFlipbook frame sequences at their authored FPS, and sample Texture2DArray slices through BCS_TextureArrayFrameMap for character/UI animation.",
        [
            ev(f, "sprites.paper_sprite"),
            ev(f, "sprites.paper_flipbook"),
            ev(f, "sprites.flipbook_frames_total"),
            ev(f, "sprites.flipbook_fps_histogram"),
            ev(f, "sprites.paper_flipbook_component"),
            ev(f, "sprites.paper_flipbook_actor"),
            ev(f, "sprites.paper_sprite_component"),
            ev(f, "sprites.paper_zd_animation_component"),
            ev(f, "sprites.sprite_default_materials"),
            ev(f, "sprites.frame_maps", "BCS_TextureArrayFrameMap frame->slice tables"),
            ev(f, "textures.texture2darray_game_count"),
            ev(f, "materials.by_blend", "sprite materials use masked and translucent blend"),
        ],
        {
            "host_api": "Vertex carries arbitrary (u,v) + RGBA, so atlas sub-rects map to drawQuad; BlendMode currently exposes only None/Alpha (no Masked/Additive) and TextureFormat has no array type.",
            "software": "Alpha blend works; add alpha-test discard and (optionally) linear slice fetch for reference frames.",
            "ps4_vulkan": "sprite.vert/frag with sampler2D (atlas) and sampler2DArray (slice select), BC7/DXT5 uploads, masked discard variant, additive/alpha blend state.",
            "ps4_gnm": "M2 2D textured UI/sprite quad; 2D-array textures and alpha-test need M4 parity; sprite .sb shader via PSBC.",
            "gap": ["No Masked/Additive blend modes", "No Texture2DArray resource/sampling", "No sprite batch/atlas or flipbook helper", "Sprite material graphs cooked (MI_SpriteMaterialMask / BaseM_SpriteMaterial*) not recoverable -> clean-room shader"],
        }, ["RB-06", "RB-07", "RB-08"])

    # R-04 -----------------------------------------------------------------
    add("R-04", "textures", "Texture formats, mip chains, sRGB views and memory budget", "P0",
        "Upload and sample the cooked texture formats used by the game (BC7, DXT5/BC3, DXT1/BC1, BC5, B8G8R8A8, G8; FloatRGBA/BC6H engine-only), with mip chains, sampler overrides, sRGB decode and a residency budget.",
        [
            ev(f, "textures.texture2d_total"),
            ev(f, "textures.origin"),
            ev(f, "textures.format_total"),
            ev(f, "textures.origin_format"),
            ev(f, "textures.compression_settings"),
            ev(f, "textures.lod_groups"),
            ev(f, "textures.mip_histogram"),
            ev(f, "textures.imported_vs_cooked_changed", "cook-time downscale of imported dimensions"),
            ev(f, "textures.downscaled_3840x2160_to_1920x1080"),
            ev(f, "textures.srgb_explicit_false"),
            ev(f, "textures.srgb_omitted_default_true"),
            ev(f, "textures.never_stream"),
            ev(f, "textures.virtual_texture_streaming"),
            ev(f, "textures.estimated_cooked_mib", "metadata-derived estimate over cooked mip dimensions; excludes arrays/cubes/volumes"),
        ],
        {
            "host_api": "TextureFormat enum in dg_render only has RGB8/RGBA8; software backend supports only RGBA8/RGB8. c06's ps4/renderer.h Format enum already lists RGBA8/BGRA8 (UNORM+SRGB), BC1, BC3, BC7, RGBA16Float, D24S8.",
            "software": "Keep RGBA8/RGB8 golden path; add CPU decoders for compressed fixtures only if needed by tests.",
            "ps4_vulkan": "VkImage + VK_FORMAT_BC7/BC5/BC3/BC1(_UNORM/_SRGB) block upload via staging; VkSampler per mip/filter/wrap; sRGB VkImageView; texture arrays (VK_IMAGE_VIEW_TYPE_2D_ARRAY).",
            "ps4_gnm": "M2 sceGnmTexCreate2d + sceGpa tiling for uncompressed/BGRA8; compressed BC formats and tiling layout must be validated on hardware (c06 table).",
            "gap": ["BGRA8, BC1, BC3, BC7, RGBA16F declared in ps4/renderer.h but not implemented in backends", "BC5/G8/BC6H missing from both format enums", "No mip/sampler object, sRGB view or async streaming", f"~{f['textures']['estimated_cooked_mib']} MiB cooked Texture2D estimate vs 623 NeverStream textures -> explicit residency budget needed"],
        }, ["RB-05", "RB-08", "RB-09", "RB-10"])

    # R-05 -----------------------------------------------------------------
    add("R-05", "meshes", "3D static mesh pipeline (LODs, multi-section, ~800k tris)", "P0",
        "Render static meshes with vertex/index buffers, per-section material binding and LOD selection, with depth testing against 2D sprites and post-process passes.",
        [
            ev(f, "meshes.total"),
            ev(f, "meshes.game"),
            ev(f, "meshes.engine"),
            ev(f, "meshes.lod_histogram"),
            ev(f, "meshes.multi_lod"),
            ev(f, "meshes.section_histogram"),
            ev(f, "meshes.multi_section"),
            ev(f, "meshes.lod0_tris"),
            ev(f, "meshes.game_lod0_tris"),
            ev(f, "meshes.lod0_verts_reported", "sum over 168/170 LOD0s whose PositionVertexBuffer serialized"),
            ev(f, "meshes.lod0_vertex_counts_present"),
            ev(f, "meshes.top_meshes", "heaviest LOD0 game meshes"),
            ev(f, "class_counts.StaticMeshActor"),
            ev(f, "class_counts.StaticMeshComponent"),
        ],
        {
            "host_api": "No mesh vertex/index buffers or 3D pipeline; Vertex is a 32-byte 2D struct (x,y,uv,rgba).",
            "software": "Add z-buffered indexed triangle rasterizer for static-mesh golden frames.",
            "ps4_vulkan": "VkBuffer vertex/index + per-material pipelines with dynamic viewport/scissor, depth test/write on D24S8.",
            "ps4_gnm": "M4 vertex fetch shader + garland buffers; M1-M2 only cover clear and 2D UI.",
            "gap": ["Mesh resources + vertex layout", "LOD/section submission", "Depth buffer", "GPU triangle throughput on base PS4 (800k tris content set, heaviest mesh 129,303 tris) unmeasured"],
        }, ["RB-01", "RB-11", "RB-12"])

    # R-06 -----------------------------------------------------------------
    add("R-06", "materials", "Material/shader system and clean-room shader library", "P0",
        "Provide a data-driven material model (shader family, render state, parameters, texture slots, MPC values) covering the cooked material families: unlit/masked sprites and world props, DefaultLit stylized surfaces (SRS), translucent/additive effects, post-process materials and UI materials.",
        [
            ev(f, "materials.total"),
            ev(f, "materials.by_domain"),
            ev(f, "materials.by_blend"),
            ev(f, "materials.by_shading_model"),
            ev(f, "materials.by_origin"),
            ev(f, "materials.material_instance_constants"),
            ev(f, "materials.material_instance_dynamics"),
            ev(f, "materials.material_function_count"),
            ev(f, "materials.material_function_origin"),
            ev(f, "materials.material_parameter_collections"),
            ev(f, "material_instance_parents", "distinct parent shaders referenced by MICs"),
            ev(f, "config.renderer_settings", "Substrate enabled; GBuffer format 0; usage flags in materials.by_domain"),
            ev(f, "config.shader_archives", "only PCD3D_SM5 DX11 shader archives shipped; not reusable on PS4"),
        ],
        {
            "host_api": "No shader language, pipeline objects beyond BlendMode/Filter/Wrap, or material parameters; renderer only samples one texture per pipeline.",
            "software": "Shader formulas reimplemented in C++ per shader family for golden tests (no GLSL dependency).",
            "ps4_vulkan": "GLSL 450 -> SPIR-V (glslang, already verified for 7 shaders) with explicit descriptor set/uniform block layout; one pipeline per render-state permutation; material params in UBO or push constants.",
            "ps4_gnm": "Same GLSL via PSBC .sb; constant buffers via PS/VS user-data slots; not yet exercised because PSBC is unavailable on this Windows host.",
            "gap": ["Cooked materials expose only metadata (properties + CachedExpressionData), not expression graphs -> clean-room shader equivalents must be authored from naming/usage/params and visual matching (hypothesis until captures compared)", "Shader permutation table + parameter manifest missing", "Substrate 'TranslucentGreyTransmittance' assumed equivalent to straight-alpha blend; verify visually"],
        }, ["RB-13", "RB-14", "RB-15", "RB-16"])

    # R-07 -----------------------------------------------------------------
    add("R-07", "blending", "Blend modes, alpha-test, depth/cull state and translucency sorting", "P0",
        "Support Opaque, Masked (opacity clip), straight-alpha and Additive blending, two-sided rendering, depth-test toggles, and deterministic sorting for translucent meshes/sprites and UI.",
        [
            ev(f, "materials.by_blend"),
            ev(f, "materials.two_sided"),
            ev(f, "materials.disable_depth_test"),
            ev(f, "materials.opacity_mask_clip_value"),
            ev(f, "materials.translucency_pass"),
            ev(f, "materials.use_translucency_vertex_fog"),
            ev(f, "materials.allow_translucent_custom_depth_writes"),
            ev(f, "materials.translucency_lighting_mode"),
            ev(f, "sprites.sprite_default_materials", "352 sprites masked, 175 translucent"),
        ],
        {
            "host_api": "BlendMode has None and Alpha only; no alpha-test/opacity clip, additive blend, depth test/write, cull or sort-key state.",
            "software": "Implement explicit blend formulas + discard for mask; deterministic painter order for 2D.",
            "ps4_vulkan": "VkPipelineColorBlendAttachmentState (opaque/alpha/additive) + depth-stencil state + cull mode + RGBA8/RGBA16F targets; alpha-test via discard in fragment shader.",
            "ps4_gnm": "GnmBlendControl + depth control + cull none/two-sided; M2 covers UI alpha only.",
            "gap": ["Masked/Additive blend modes", "Depth/cull state flags", "Translucency sort keys", "Substrate GreyTransmittance semantics to confirm by capture"],
        }, ["RB-06", "RB-17"])

    # R-08 -----------------------------------------------------------------
    add("R-08", "lighting", "Dynamic lighting for 3D props (directional, spot, point, rect, skylight)", "P0",
        "Forward-light 3D props with directional, spot, point and rect lights plus skylight ambient (colour/intensity/attenuation); static lighting, Lumen GI/reflections and virtual shadow maps are disabled by config, so lighting is fully dynamic.",
        [
            ev(f, "lights.classes"),
            ev(f, "lights.components_total"),
            ev(f, "lights.actors_total"),
            ev(f, "lights.mobility"),
            ev(f, "lights.intensity_units"),
            ev(f, "lights.cast_shadows_property_present"),
            ev(f, "lights.cast_shadows_false_explicit"),
            ev(f, "lights.property_presence"),
            ev(f, "lights.maps_with_srs_blueprint"),
            ev(f, "config.renderer_settings", "AllowStaticLighting=False, DynamicGlobalIlluminationMethod=0, ReflectionMethod=0, Shadow.Virtual.Enable=0"),
        ],
        {
            "host_api": "No lighting model or uniform buffers in dg_render.",
            "software": "CPU approximation of the default-lit stylized formula for reference tests only.",
            "ps4_vulkan": "Forward lighting: per-frame light UBO (position/dir/colour/intensity/cone/radius), sampler for gradient LUTs, PBR-lite normal mapping.",
            "ps4_gnm": "Light block through PS user-data constant buffer (M4); no deferred G-buffer needed for a forward stylized path.",
            "gap": ["Light data model + per-frame light UBO layout", "DefaultLit/unlit shader family (SRS gradient-LUT cel look approximated later via RB-15/RB-21)", "Shadow policy: 12 components explicitly CastShadows=False; classic shadow maps are optional P2 (RB-19)"],
        }, ["RB-15", "RB-18", "RB-19"])

    # R-09 -----------------------------------------------------------------
    add("R-09", "post_processing", "Post-processing stack: HDR target, tonemap/grade/bloom and PP materials", "P1",
        "Run a linear-HDR post chain (exposure, filmic tonemap, bloom, colour grading, white balance, vignette, grain) and support post-process blendable materials with priority/order for level look, drunk effect, blur/DoF, radial blur and stylized outlines/fog.",
        [
            ev(f, "postprocess.post_process_volume"),
            ev(f, "postprocess.post_process_component"),
            ev(f, "postprocess.override_key_counts"),
            ev(f, "postprocess.setting_key_counts"),
            ev(f, "postprocess.weighted_blendables"),
            ev(f, "postprocess.pp_domain_material_count"),
            ev(f, "materials.by_domain", "45 post-process domain materials incl. engine defaults and SRS outline/fog/cel family"),
            ev(f, "materials.pp_dark_blendables"),
            ev(f, "config.renderer_settings", "AA method 1 (FXAA), motion blur off, Substrate on, LocalExposure scales 0.8"),
        ],
        {
            "host_api": "No HDR target, offscreen passes or fullscreen shader path; renderer only clears the 8-bit target and draws geometry/UI directly.",
            "software": "Software golden for tonemap/grade/vignette formula; PP material effects approximated in CPU for tests.",
            "ps4_vulkan": "RGBA16Float scene target + fullscreen triangle passes, ping-pong targets for bloom/DoF, pipeline per PP material with scene colour/depth/custom depth inputs.",
            "ps4_gnm": "RGBA16Float render target + fullscreen embedded VS passes (clear path already uses embedded fullscreen VS); PP material .sb shaders via PSBC.",
            "gap": ["No render-to-texture/pass graph (RB-20/RB-23)", "No PP material interface or blendable ordering (RB-21)", "Exact PP material formulas not recoverable from cooked data -> fixed chain first (LevelLook/Drunk/RadialBlur approximated by params + visual match)"],
        }, ["RB-02", "RB-20", "RB-21", "RB-22"])

    # R-10 -----------------------------------------------------------------
    add("R-10", "render_targets", "Render targets, custom depth/stencil and offscreen passes", "P1",
        "Support offscreen render targets (RGBA8/RGBA16F/depth), custom depth+stencil (r.CustomDepth=3) and sampling a target as a texture; no standalone UTextureRenderTarget2D gameplay assets exist, but HDR post, SRS outlines, RemovePostProcess masking, media surfaces and 3D widgets require render-to-texture.",
        [
            ev(f, "render_targets.texture_render_target_2d"),
            ev(f, "render_targets.texture_render_target_cube"),
            ev(f, "render_targets.texture_render_target_2d_array"),
            ev(f, "render_targets.scene_capture_2d"),
            ev(f, "render_targets.scene_capture_component_2d"),
            ev(f, "render_targets.niagara_render_target_2d_interface"),
            ev(f, "render_targets.media_texture"),
            ev(f, "render_targets.widget_component"),
            ev(f, "render_targets.texture2darray"),
            ev(f, "render_targets.custom_depth_cvar"),
            ev(f, "textures.texturerendertarget2darray_paths"),
            ev(f, "materials.allow_translucent_custom_depth_writes"),
        ],
        {
            "host_api": "No render-target concept; createTexture only accepts CPU texel data and every draw targets the single frame target.",
            "software": "Add CPU render targets and target-to-texture sampling for golden tests.",
            "ps4_vulkan": "VkImage targets + VkRenderPass/VkFramebuffer + sampled VkImageView; custom depth as D24S8 with stencil ops; RADV WSI swapchain unchanged.",
            "ps4_gnm": "sceGnmRtCreateColorTarget depth targets + texture binding; M1 already creates two tiled colour targets, no depth/offscreen yet.",
            "gap": ["Render-target resources and pass abstraction (RB-23)", "Custom depth/stencil pass (RB-24)", "RemovePostProcess exclusion mechanism inferred from material names/variants; exact stencil usage to confirm visually"],
        }, ["RB-21", "RB-23", "RB-24"])

    # R-11 -----------------------------------------------------------------
    add("R-11", "media", "Media textures and fullscreen video surfaces", "P1",
        "Display decoded video frames (boot logo, comic cutscenes, run-skill video, FAM media, event/logo movies) as per-frame updated textures sampled by UI/canvas quads and masked chroma-key materials.",
        [
            ev(f, "media.file_media_source"),
            ev(f, "media.media_player"),
            ev(f, "media.media_texture"),
            ev(f, "media.media_sound_component"),
            ev(f, "media.play_movie_command"),
            ev(f, "media.media_players"),
            ev(f, "media.media_texture_props", "MediaTexture->MediaPlayer bindings and clear colours"),
            ev(f, "media.mp4_files"),
            ev(f, "config.b_skip_movies"),
            ev(f, "config.render_plugins_enabled"),
        ],
        {
            "host_api": "Renderer can upload RGBA8 textures (uploadTexture) and draw quads/rects; no per-frame streaming texture contract yet.",
            "software": "Upload decoded RGBA8 frame and draw as one quad in the reference path.",
            "ps4_vulkan": "Per-frame staging -> VkImage upload (or YUV plane shaders if decoder emits NV12) sampled by UI quad; synchronize before overwriting staging ring.",
            "ps4_gnm": "M2 2D texture upload path reused; video decode is owned by the video task (c05/docs/architecture/video.md), renderer only consumes frames.",
            "gap": ["No streaming texture update ring (RB-04)", "Chroma-key MD_UI masked material needs masked blend state (RB-06) and green ClearColor handling", "Video decode/audio sync out of scope for e09"],
        }, ["RB-04", "RB-25"])

    # R-12 -----------------------------------------------------------------
    add("R-12", "vfx", "Particles and VFX (Niagara systems + sprite-sheet effects)", "P2",
        "Render VFX with a clean-room sprite particle system (billboards, sub-UV animation, curves, additive/alpha blending) equivalent to the 6 Niagara systems, plus flipbook-based VFX already covered by R-03.",
        [
            ev(f, "niagara.system"),
            ev(f, "niagara.emitter"),
            ev(f, "niagara.script"),
            ev(f, "niagara.component"),
            ev(f, "niagara.sprite_renderer_properties"),
            ev(f, "niagara.simulation_stage_generic"),
            ev(f, "niagara.script_usage", "includes ParticleGPUComputeScript and ParticleSimulationStageScript"),
            ev(f, "niagara.systems"),
            ev(f, "niagara.data_interfaces"),
        ],
        {
            "host_api": "drawTriangles with per-vertex UV/RGBA can stream dynamic sprite quads; needs Masked/Additive blend states and a particle updater outside the core renderer.",
            "software": "Deterministic CPU particle update + CPU sprite quads for reference frames.",
            "ps4_vulkan": "Dynamic vertex buffer ring for particle quads, alpha/additive pipelines, sampler array for sprite sheets; GPU compute optional and not required.",
            "ps4_gnm": "Use the M2/M4 dynamic 2D sprite draw path; avoid compute dependency.",
            "gap": ["Cooked Niagara scripts contain VM bytecode (CachedScriptVM.ByteCode) that is not portable to PS4 -> VFX must be re-authored from parameters/visual reference", "No particle system module or additive pipeline"],
        }, ["RB-06", "RB-26"])

    # R-13 -----------------------------------------------------------------
    add("R-13", "camera", "Camera projection, camera rigs and sequencer-driven transforms", "P0",
        "Accept per-frame world (perspective) and UI (ortho) camera matrices, FOV and viewport changes; camera rig/sequence/shake logic stays in gameplay code and drives renderer uniforms.",
        [
            ev(f, "camera_sequences.camera_component"),
            ev(f, "camera_sequences.cine_camera_actor"),
            ev(f, "camera_sequences.camera_rig_asset"),
            ev(f, "camera_sequences.movie_scene"),
            ev(f, "camera_sequences.level_sequence"),
            ev(f, "camera_sequences.movie_scene_float_track"),
            ev(f, "camera_sequences.movie_scene_2d_transform_track"),
            ev(f, "camera_sequences.movie_scene_3d_transform_track"),
            ev(f, "camera_sequences.set_camera_offset_command"),
            ev(f, "camera_sequences.set_camera_fov_command"),
            ev(f, "camera_sequences.camera_shake_command"),
            ev(f, "camera_sequences.movie_scene_camera_shake_section"),
        ],
        {
            "host_api": "No camera/uniform concept: draws are in final 2D screen-space pixels.",
            "software": "Matrix multiply in the rasterizer front-end; add perspective-correct interpolation test.",
            "ps4_vulkan": "Per-frame scene UBO/push constants with view_proj + UI ortho matrix; update on SetCameraOffset/SetCameraFOV/sequence evaluation.",
            "ps4_gnm": "Same matrices in VS user-data constant buffer.",
            "gap": ["Camera matrix/viewport uniform contract (RB-27)", "Sequence/camera-rig evaluation is gameplay work, out of renderer scope"],
        }, ["RB-01", "RB-27"])

    # R-14 -----------------------------------------------------------------
    add("R-14", "ui", "World-space 3D UI widgets (WidgetComponent pass-through)", "P2",
        "Render a widget layer into an offscreen target and display it on a 3D quad with a translucent pass-through material for in-world UI.",
        [
            ev(f, "ui.widget_component"),
            ev(f, "maps.sandbox_actor_totals", "WidgetComponent count in sandbox sublevels"),
            ev(f, "materials.by_domain", "UI-domain and pass-through materials"),
            ev(f, "materials.property_presence", "two-sided/disable-depth/custom depth variants used by pass-through materials"),
        ],
        {
            "host_api": "No render targets or 3D quads; requires R-10 plus a world-space quad draw.",
            "software": "UI layer -> CPU RGBA8 buffer -> textured quad (deferred).",
            "ps4_vulkan": "UI render pass to RGBA8 target, sampled on a 3D quad with translucent blend pipeline.",
            "ps4_gnm": "Target + 3D textured quad path (M4).",
            "gap": ["Depends on RB-23 render targets and 3D mesh/quad pipeline", "Pass-through material variants (_RemovePostProcess, _CustomDepth) need clean-room equivalents"],
        }, ["RB-23", "RB-28"])

    # R-15 -----------------------------------------------------------------
    add("R-15", "color_pipeline", "Output, colour space, HDR/sRGB handling and 1080p presentation", "P0",
        "Define and test the colour pipeline: sRGB texture decode, linear-light blending and post-processing in RGBA16F, tonemap and sRGB encode to the 8-bit 1920x1080 output, with a documented pass-through mode for 2D golden images and PS4 scanout format validation.",
        [
            ev(f, "textures.srgb_explicit_false", "textures with SRGB=False serialized; 968 omit the key (UTexture default SRGB=True)"),
            ev(f, "textures.srgb_omitted_default_true"),
            ev(f, "ui.ui_texture_group_count"),
            ev(f, "textures.imported_3840x2160"),
            ev(f, "textures.cooked_1920x1080"),
            ev(f, "config.default_rhi"),
            ev(f, "config.d3d11_shader_formats"),
            ev(f, "config.renderer_settings"),
            ev(f, "postprocess.setting_key_counts", "colour grading / tonemap / exposure keys used by volumes"),
        ],
        {
            "host_api": "Renderer writes 8-bit RGBA8/RGB8 directly; no sRGB decode or encode; software golden uses pass-through UNORM semantics.",
            "software": "Add explicit sRGB decode/encode test modes and keep pass-through legacy golden hash documented.",
            "ps4_vulkan": "Sample colour textures through *_SRGB views, render scene+post in R16G16B16A16_SFLOAT, write to UNORM/sRGB swapchain image view (ps4-kit WSI mutable format per c06).",
            "ps4_gnm": "c06 6.3 caveat: M1 uses R8G8B8A8_SRGB target with A8B8G8R8 scanout; must A/B test SRGB vs UNORM target on hardware before locking the policy.",
            "gap": ["No sRGB views/linear workspace", "No HDR intermediate", "PS4 scanout colour delta unresolved (c06 6.3)"],
        }, ["RB-09", "RB-29", "RB-30"])

    return feats


def build_excluded(facts, feats):
    f = facts
    excluded = [
        {"feature": "Nanite virtualized geometry", "status": "disabled",
         "evidence": [ev(f, "config.renderer_settings", "r.Nanite=False and r.Nanite.ProjectEnabled=False")],
         "note": "StaticMesh RenderData still carries NaniteResources and 11 materials set bUsedWithNanite, but the project disables Nanite; standard LOD meshes are the render path (22 meshes have 3-6 LODs)."},
        {"feature": "Lumen GI / reflections", "status": "disabled",
         "evidence": [ev(f, "config.renderer_settings", "r.DynamicGlobalIlluminationMethod=0 and r.ReflectionMethod=0"),
                      ev(f, "class_probe.ReflectionCapture")],
         "note": "No baked GI or reflection probes in content; lighting is dynamic stylized shading."},
        {"feature": "Ray tracing", "status": "disabled",
         "evidence": [ev(f, "config.renderer_settings", "r.RayTracing.RayTracingProxies.ProjectEnabled=False")],
         "note": "8 materials carry bCastRayTracedShadows usage flag but ray tracing is disabled by config."},
        {"feature": "Virtual Shadow Maps", "status": "disabled",
         "evidence": [ev(f, "config.renderer_settings", "r.Shadow.Virtual.Enable=0")],
         "note": "Shadow maps, if added at all, are classic single-pass maps (RB-19, P2)."},
        {"feature": "Static lighting / lightmaps", "status": "disabled",
         "evidence": [ev(f, "config.renderer_settings", "r.AllowStaticLighting=False"),
                      ev(f, "class_probe.LightmassImportanceVolume")],
         "note": "22 materials set bUsedWithStaticLighting, but static lighting is off; no Lightmass exports."},
        {"feature": "Skin cache shaders / skeletal mesh rendering", "status": "disabled / absent",
         "evidence": [ev(f, "config.renderer_settings", "r.SkinCache.CompileShaders=False"),
                      ev(f, "class_probe.SkeletalMesh"), ev(f, "class_probe.Skeleton"),
                      ev(f, "class_probe.AnimSequence"), ev(f, "class_probe.AnimMontage"),
                      ev(f, "class_probe.SkeletalMeshComponent")],
         "note": "No SkeletalMesh, Skeleton, AnimSequence or AnimMontage exports are mounted; only 2 SkeletalMeshComponent exports exist (not used by placed maps)."},
        {"feature": "Motion blur", "status": "disabled",
         "evidence": [ev(f, "config.renderer_settings", "r.DefaultFeature.MotionBlur=False")],
         "note": "Not part of the post chain."},
        {"feature": "Deferred decals and light functions", "status": "disabled / unused",
         "evidence": [ev(f, "class_probe.DecalActor"), ev(f, "class_probe.DecalComponent"),
                      ev(f, "materials.by_domain")],
         "note": "No DecalActor/DecalComponent exports; only engine default DeferredDecal/LightFunction materials exist (DefaultDeferredDecalMaterial, DefaultLightFunctionMaterial, PreviewShadowIndicatorMaterial)."},
        {"feature": "Virtual texture streaming", "status": "unused by game content",
         "evidence": [ev(f, "textures.virtual_texture_streaming")],
         "note": "Only 6 engine placeholder textures set VirtualTextureStreaming=True; no game textures use virtual textures."},
        {"feature": "Editor/debug engine materials and meshes", "status": "excluded from port scope",
         "evidence": [ev(f, "materials.by_origin"), ev(f, "meshes.engine")],
         "note": "Engine editor/landscape/VREditor/TransformGizmo materials and meshes are cooked engine defaults not placed in game maps; exclude from asset conversion."},
    ]
    return excluded


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", required=True)
    ap.add_argument("--sources", required=True)
    ap.add_argument("--filelist", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    sources = json.load(open(args.sources, encoding="utf-8"))
    facts = compute_facts(args.dump, sources, args.filelist)
    features = build_features(facts)
    excluded = build_excluded(facts, features)

    # Backlog items with inverse feature links and derived priority (best tier).
    tier_rank = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    used_backlog = collections.OrderedDict()
    for feat in features:
        for bid in feat["backlog"]:
            used_backlog.setdefault(bid, []).append(feat)
    backlog = []
    for bid in sorted(BACKLOG):
        title, milestone, area, desc, acceptance = BACKLOG[bid]
        linked = used_backlog.get(bid, [])
        if not linked:
            raise SystemExit(f"backlog item {bid} has no linked feature")
        priority = BACKLOG_PRIORITY_OVERRIDE.get(bid) or sorted({x["tier"] for x in linked}, key=lambda t: tier_rank[t])[0]
        backlog.append({
            "id": bid,
            "title": title,
            "priority": priority,
            "milestone": milestone,
            "area": area,
            "features": [x["id"] for x in linked],
            "description": desc,
            "acceptance": acceptance,
        })
    unknown = sorted(set(used_backlog) - set(BACKLOG))
    if unknown:
        raise SystemExit(f"features reference unknown backlog ids: {unknown}")

    tier_counts = collections.Counter(x["tier"] for x in features)
    category_counts = collections.Counter(x["category"] for x in features)
    by_tier = {}
    for tier in ("P0", "P1", "P2"):
        by_tier[tier] = [x["id"] for x in features if x["tier"] == tier]

    doc = {
        "schema": SCHEMA,
        "task": "e09",
        "title": "Drunken Goddess Reflux rendering feature inventory",
        "generator": "tools/rendering/aggregate_rendering.py",
        "tier_policy": TIER_POLICY,
        "summary": {
            "feature_count": len(features),
            "backlog_count": len(backlog),
            "excluded_count": len(excluded),
            "counts_by_tier": {t: tier_counts.get(t, 0) for t in ("P0", "P1", "P2", "P3")},
            "counts_by_category": {k: category_counts[k] for k in sorted(category_counts)},
            "features_by_tier": by_tier,
        },
        "facts": facts,
        "features": features,
        "excluded": excluded,
        "backlog": backlog,
        "limitations": [
            "Cooked UE 5.8 Material exports expose Properties and CachedExpressionData references (parent/usage flags/default textures) but no material expression graph; clean-room shader behaviour for each family is inferred from names, domain, blend mode, shading model and usage flags and remains a hypothesis until compared against reference captures.",
            "Niagara systems ship cooked VM bytecode (CachedScriptVM.ByteCode.Data) plus VM IDs; the 6 systems cannot execute on PS4 and must be re-authored visually from renderer properties, curves and reference captures.",
            "Texture memory estimate sums cooked mip dimensions x format block size for 1,101 of 1,107 Texture2D exports (6 zero-mip virtual-texture placeholders skipped); it excludes Texture2DArray/Cube/Volume/MediaTexture surfaces and allocator/tiling padding and is not a measured GPU allocation.",
            "An earlier dump run failed 1 of 4,201 packages with KeyNotFoundException on a UI PSD layout path containing '??'; after rebuilding the probe and writing allpaths.txt explicitly as UTF-8 without BOM, the committed pipeline loads all 4,201 packages / 18,404 exports, matching the a07 census.",
            "PositionVertexBuffer.NumVertices did not serialize for 2 of 170 StaticMesh LOD0s (SM_Toilet01, SM_FruitBowl01) in the JSON dump; lod0_verts_reported sums the 168 LOD0s that serialized. Triangle counts are complete from section metadata.",
            "The SRGB property is serialized only when false (139 textures); 968 textures omit it and are treated as SRGB=true per the UTexture default. Treat as a hypothesis to confirm during asset conversion.",
            "Blueprint/UMG/BCS widget logic and the SRS rendering blueprint are not decompiled here; runtime sequencing, widget animation playback and camera-rig behaviour belong to the gameplay/UI tasks and only static asset counts are evidenced.",
            "The build ships only DX11 SM5 shader archives (PCD3D_SM5); they are used as evidence of shader presence and were not copied or reused. Clean-room GLSL -> SPIR-V -> PSBC shaders must be authored for PS4.",
            "No PS4 hardware was exercised; PS4 mappings reference docs/ps4/renderer_plan.md milestones (M1-M5) and remain unverified on console.",
            "Texture arrays (BCS_TextureArrayFrameMap) are counted by FrameToSlice length; exact slice dimensions and runtime frame timing are not decoded here.",
        ],
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, indent=2, ensure_ascii=True)
        fh.write("\n")
    size = os.path.getsize(args.out)
    print(
        f"wrote {args.out}: {size} bytes, features={len(features)} "
        f"(P0={tier_counts.get('P0', 0)} P1={tier_counts.get('P1', 0)} P2={tier_counts.get('P2', 0)} "
        f"P3={tier_counts.get('P3', 0)}), backlog={len(backlog)}, excluded={len(excluded)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
