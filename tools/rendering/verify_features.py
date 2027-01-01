#!/usr/bin/env python3
"""Independent verifier for analysis/rendering/features.json (task e09).

Re-derives the headline counts directly from the raw probe dump and the
sources manifest, checks the feature/tier/backlog model for internal
consistency, and cross-checks the a07 asset_probe census when provided.

Exit code 0 = all checks pass; 1 = at least one check failed.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

SCHEMA = "dg.rendering.features/1"

REQUIRED_TOP = [
    "schema", "task", "title", "generator", "tier_policy", "summary", "facts",
    "features", "excluded", "backlog", "limitations",
]
REQUIRED_MAPPING = ["host_api", "software", "ps4_vulkan", "ps4_gnm", "gap"]
REQUIRED_CATEGORIES = {
    "scene_composition", "ui", "sprites", "textures", "meshes", "materials",
    "blending", "lighting", "post_processing", "render_targets", "media",
    "vfx", "camera", "color_pipeline",
}
EXPECTED_TIERS = {
    "P0": ["R-01", "R-02", "R-03", "R-04", "R-05", "R-06", "R-07", "R-08", "R-13", "R-15"],
    "P1": ["R-09", "R-10", "R-11"],
    "P2": ["R-12", "R-14"],
}
EXPECTED_BACKLOG_OVERRIDE = {"RB-19": "P2"}
TIER_RANK = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
MILESTONES = {"M1", "M2", "M3", "M4", "M5"}

# Classes that must be absent (0 exports) from the mounted content.
ABSENT_CLASSES = [
    "SkeletalMesh", "Skeleton", "AnimSequence", "AnimMontage", "DecalActor",
    "DecalComponent", "SceneCapture2D", "SceneCaptureComponent2D",
    "TextureRenderTarget2D", "TextureRenderTargetCube", "Landscape",
    "FoliageInstancedStaticMeshComponent", "ExponentialHeightFog",
    "ExponentialHeightFogComponent", "SkyAtmosphere", "VolumetricCloud",
    "LightmassImportanceVolume", "ReflectionCapture", "PlanarReflection",
]

# key -> (export type, data field, property field, kind)
TEXTURE_FORMAT_FIELDS = ["PF_BC7", "PF_DXT5", "PF_DXT1", "PF_BC5", "PF_B8G8R8A8", "PF_G8", "PF_FloatRGBA", "PF_BC6H"]


def resolve(facts, metric):
    cur = facts
    for part in metric.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            raise KeyError(metric)
    return cur


def scan_dump(path):
    out = {
        "packages_total": 0, "packages_ok": 0, "packages_error": 0,
        "export_total": 0, "classes": collections.Counter(),
        "materials": collections.Counter(), "material_total": 0,
        "material_two_sided": 0, "material_disable_depth": 0,
        "material_opacity_mask": 0, "material_allow_translucent_custom": 0,
        "textures": 0, "tex_formats": collections.Counter(),
        "tex_origin": collections.Counter(),
        "tex_srgb_false": 0, "tex_srgb_omitted": 0,
        "tex_srgb_true_serialized": 0,
        "tex_zero_mips": 0, "tex_never_stream": 0,
        "flipbook_frames": 0, "flipbook_fps": collections.Counter(),
        "sprite_materials": collections.Counter(),
        "mesh_total": 0, "mesh_game": 0, "mesh_lod0_tris": 0,
        "mesh_game_lod0_tris": 0, "mesh_multi_lod": 0, "mesh_multi_section": 0,
        "mesh_lod0_verts_present": 0,
        "light_components": 0, "light_actors": 0, "light_cast_shadows_false": 0,
        "pp_volumes": 0, "pp_components": 0,
        "pp_overrides": collections.Counter(),
        "pp_blendables": collections.Counter(),
        "maps": 0, "map_paths": [], "map_exports": 0,
        "tex_arrays": 0, "tex_array_game": 0,
        "frame_maps": [], "media_players": 0, "media_textures": 0,
        "file_media_source": 0,
        "niagara_systems": [], "niagara_emitters": 0, "niagara_scripts": 0,
        "nat_niagara_scripts": 0,
    }
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        out["packages_total"] += 1
        if "error" in rec:
            out["packages_error"] += 1
            continue
        out["packages_ok"] += 1
        path_l = rec.get("path", "")
        prefix = "PUKEY_GODDESS_SHOT_TRICK/Content/"
        short = path_l[len(prefix):] if path_l.startswith(prefix) else path_l
        is_map = short.endswith(".umap")
        if is_map:
            out["maps"] += 1
            out["map_paths"].append(short)
        for e in rec.get("exports") or []:
            t = e.get("t") or ""
            out["export_total"] += 1
            out["classes"][t] += 1
            if is_map:
                out["map_exports"] += 1
            d = e.get("data") or {}
            pr = d.get("Properties") or {}
            if t == "Material":
                out["material_total"] += 1
                dom = str(pr.get("MaterialDomain", "MD_Surface")).split("::")[-1]
                if dom.startswith("MD_"):
                    dom = dom[3:]
                blend = str(pr.get("BlendMode", "BLEND_Opaque")).split("::")[-1]
                if blend.startswith("BLEND_"):
                    blend = blend[6:]
                out["materials"][(dom, blend)] += 1
                if pr.get("TwoSided") is True:
                    out["material_two_sided"] += 1
                if pr.get("bDisableDepthTest") is True:
                    out["material_disable_depth"] += 1
                if "OpacityMaskClipValue" in pr:
                    out["material_opacity_mask"] += 1
                if pr.get("AllowTranslucentCustomDepthWrites") is True:
                    out["material_allow_translucent_custom"] += 1
            elif t == "Texture2D":
                out["textures"] += 1
                pf = str(d.get("PixelFormat") or "none")
                out["tex_formats"][pf] += 1
                org = "game" if (short.startswith("Bacchus/") or short.startswith("_Fab/")) else "engine"
                out["tex_origin"][org] += 1
                if "SRGB" not in pr:
                    out["tex_srgb_omitted"] += 1
                elif pr.get("SRGB") is False:
                    out["tex_srgb_false"] += 1
                else:
                    out["tex_srgb_true_serialized"] += 1
                if not (d.get("Mips") or []):
                    out["tex_zero_mips"] += 1
                if pr.get("NeverStream") is True:
                    out["tex_never_stream"] += 1
            elif t == "PaperFlipbook":
                kf = pr.get("KeyFrames") or []
                out["flipbook_frames"] += len(kf)
                if pr.get("FramesPerSecond") is not None:
                    out["flipbook_fps"][str(float(pr["FramesPerSecond"]))] += 1
            elif t == "PaperSprite":
                dm = pr.get("DefaultMaterial")
                if isinstance(dm, dict):
                    dm = dm.get("ObjectPath") or dm.get("ObjectName") or ""
                dm = str(dm or "none")
                if dm.endswith(".0"):
                    dm = dm[:-2]
                if dm.startswith("/Game/"):
                    dm = dm.replace("/Game/", "/Game/", 1)
                out["sprite_materials"][dm] += 1
            elif t == "StaticMesh":
                out["mesh_total"] += 1
                game = short.startswith("Bacchus/") or short.startswith("_Fab/")
                if game:
                    out["mesh_game"] += 1
                lods = ((d.get("RenderData") or {}).get("LODs")) or []
                if len(lods) > 1:
                    out["mesh_multi_lod"] += 1
                l0 = lods[0] if lods else {}
                secs = l0.get("Sections") or []
                if len(secs) > 1:
                    out["mesh_multi_section"] += 1
                tris = sum(int(s.get("NumTriangles") or 0) for s in secs)
                out["mesh_lod0_tris"] += tris
                if game:
                    out["mesh_game_lod0_tris"] += tris
                pv = (l0.get("PositionVertexBuffer") or {}).get("NumVertices") or 0
                if int(pv) > 0:
                    out["mesh_lod0_verts_present"] += 1
            elif t in ("SpotLightComponent", "PointLightComponent", "DirectionalLightComponent", "RectLightComponent", "SkyLightComponent"):
                out["light_components"] += 1
                if pr.get("CastShadows") is False:
                    out["light_cast_shadows_false"] += 1
            elif t in ("SpotLight", "PointLight", "DirectionalLight", "RectLight", "SkyLight"):
                out["light_actors"] += 1
            elif t == "PostProcessVolume":
                out["pp_volumes"] += 1
            elif t == "PostProcessComponent":
                out["pp_components"] += 1
            if t in ("PostProcessVolume", "PostProcessComponent"):
                st = pr.get("Settings")
                if isinstance(st, dict):
                    for k, v in st.items():
                        if k.startswith("bOverride_") and v is True:
                            out["pp_overrides"][k[len("bOverride_"):]] += 1
                        elif k == "WeightedBlendables":
                            for it in ((v or {}).get("Array") or []):
                                if isinstance(it, dict):
                                    obj = it.get("Object")
                                    if isinstance(obj, dict):
                                        obj = obj.get("ObjectPath") or obj.get("ObjectName") or ""
                                    out["pp_blendables"][str(obj)] += 1
            elif t == "Texture2DArray":
                out["tex_arrays"] += 1
                if short.startswith("Bacchus/"):
                    out["tex_array_game"] += 1
            elif t == "BCS_TextureArrayFrameMap":
                f2s = pr.get("FrameToSlice") or []
                out["frame_maps"].append((short, len(f2s), (max(f2s) + 1) if f2s else 0))
            elif t == "MediaPlayer":
                out["media_players"] += 1
            elif t == "MediaTexture":
                out["media_textures"] += 1
            elif t == "FileMediaSource":
                out["file_media_source"] += 1
            elif t == "NiagaraSystem":
                out["niagara_systems"].append(short)
            elif t == "NiagaraEmitter":
                out["niagara_emitters"] += 1
            elif t == "NiagaraScript":
                out["niagara_scripts"] += 1
                if isinstance(d.get("CachedScriptVM"), dict) and d["CachedScriptVM"]:
                    out["nat_niagara_scripts"] += 1
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", required=True)
    ap.add_argument("--sources", required=True)
    ap.add_argument("--dump", required=True)
    ap.add_argument("--filelist", default=None)
    ap.add_argument("--asset-probe", default=None)
    args = ap.parse_args()

    errors = []
    passes = []

    def check(cond, msg):
        if cond:
            passes.append(msg)
        else:
            errors.append(msg)

    def eq(actual, expected, label):
        check(actual == expected, f"{label}: expected {expected!r}, got {actual!r}")

    doc = json.load(open(args.features, encoding="utf-8"))
    sources = json.load(open(args.sources, encoding="utf-8"))
    scan = scan_dump(args.dump)
    facts = doc.get("facts") or {}

    # ---- A. top-level schema ----
    for k in REQUIRED_TOP:
        check(k in doc, f"top-level key present: {k}")
    eq(doc.get("schema"), SCHEMA, "schema")
    eq(doc.get("task"), "e09", "task")
    for tier in ("P0", "P1", "P2", "P3"):
        pol = (doc.get("tier_policy") or {}).get(tier) or {}
        check(bool(pol.get("name")) and bool(pol.get("definition")), f"tier_policy.{tier} has name+definition")

    # ---- B. facts vs independent dump scan ----
    eq(facts["dump"]["packages_total"], scan["packages_total"], "dump.packages_total")
    eq(facts["dump"]["packages_ok"], scan["packages_ok"], "dump.packages_ok")
    eq(facts["dump"]["packages_error"], scan["packages_error"], "dump.packages_error")
    eq(facts["dump"]["export_total"], scan["export_total"], "dump.export_total")
    eq(facts["dump"]["distinct_export_classes"], len(scan["classes"]), "dump.distinct_export_classes")
    eq(facts["dump"]["packages_error"], 0, "zero dump errors")
    key_classes = [
        "Texture2D", "PaperSprite", "PaperFlipbook", "PaperFlipbookComponent",
        "PaperSpriteComponent", "PaperFlipbookActor", "PaperZDAnimationComponent",
        "StaticMesh", "StaticMeshComponent", "StaticMeshActor", "Material",
        "MaterialInstanceConstant", "MaterialInstanceDynamic", "MaterialFunction",
        "PostProcessVolume", "PostProcessComponent", "FileMediaSource",
        "MediaPlayer", "MediaTexture", "NiagaraSystem", "NiagaraEmitter",
        "NiagaraScript", "NiagaraComponent", "WidgetBlueprintGeneratedClass",
        "WidgetTree", "TextBlock", "Image", "Font", "FontFace", "CameraRigAsset",
        "MovieScene", "MovieScene2DTransformSection", "MovieScene2DTransformTrack",
        "BCS_TextureArrayFrameMap", "Texture2DArray", "LevelSequence",
    ]
    for k in key_classes:
        eq(facts["class_counts"].get(k), scan["classes"].get(k, 0), f"class_counts.{k}")
    for k in ABSENT_CLASSES:
        eq(facts["class_probe"].get(k), 0, f"class_probe.{k} absent")
        eq(scan["classes"].get(k, 0), 0, f"dump class {k} absent")
    eq(facts["class_probe"].get("SkeletalMeshComponent"), 2, "class_probe.SkeletalMeshComponent")

    # materials
    mat = facts["materials"]
    eq(mat["total"], scan["material_total"], "materials.total")
    dom = collections.Counter()
    blend = collections.Counter()
    for (d, b), n in scan["materials"].items():
        dom[d] += n
        blend[b] += n
    eq(mat["by_domain"], dict(sorted(dom.items())), "materials.by_domain")
    eq(mat["by_blend"], dict(sorted(blend.items())), "materials.by_blend")
    eq(mat["total"], sum(mat["by_domain"].values()), "materials.by_domain sums to total")
    eq(mat["total"], sum(mat["by_blend"].values()), "materials.by_blend sums to total")
    eq(mat["by_shading_model"]["DefaultLit"] + mat["by_shading_model"]["Unlit"], mat["total"], "materials shading models sum")
    eq(mat["two_sided"], scan["material_two_sided"], "materials.two_sided")
    eq(mat["disable_depth_test"], scan["material_disable_depth"], "materials.disable_depth_test")
    eq(mat["opacity_mask_clip_value"], scan["material_opacity_mask"], "materials.opacity_mask_clip_value")
    eq(mat["allow_translucent_custom_depth_writes"], scan["material_allow_translucent_custom"], "materials.allow_translucent_custom_depth_writes")
    eq(mat["material_instance_constants"], scan["classes"].get("MaterialInstanceConstant", 0), "materials.material_instance_constants")
    eq(mat["material_instance_dynamics"], scan["classes"].get("MaterialInstanceDynamic", 0), "materials.material_instance_dynamics")
    eq(mat["material_function_count"], scan["classes"].get("MaterialFunction", 0), "materials.material_function_count")
    eq(len(mat["material_parameter_collections"]), scan["classes"].get("MaterialParameterCollection", 0), "materials.material_parameter_collections count")

    # textures
    tex = facts["textures"]
    eq(tex["texture2d_total"], scan["textures"], "textures.texture2d_total")
    eq(tex["format_total"], {k: scan["tex_formats"].get(k, 0) for k in TEXTURE_FORMAT_FIELDS if scan["tex_formats"].get(k, 0)}, "textures.format_total")
    eq(sum(tex["format_total"].values()), tex["texture2d_total"], "textures formats sum to total")
    eq(tex["origin"]["game"] + tex["origin"]["engine"], tex["texture2d_total"], "textures.origin sums to total")
    eq(tex["srgb_explicit_false"], scan["tex_srgb_false"], "textures.srgb_explicit_false")
    eq(tex["srgb_omitted_default_true"], scan["tex_srgb_omitted"], "textures.srgb_omitted_default_true")
    eq(tex["srgb_explicit_true"], scan["tex_srgb_true_serialized"], "textures.srgb_explicit_true")
    eq(tex["srgb_explicit_false"] + tex["srgb_omitted_default_true"] + tex["srgb_explicit_true"], tex["texture2d_total"], "textures srgb counts sum")
    eq(tex["srgb_explicit_false"], 139, "textures.srgb_explicit_false pinned")
    eq(tex["texture2d_total"], 1107, "textures.texture2d_total pinned 1107")
    eq(tex["never_stream"], scan["tex_never_stream"], "textures.never_stream")
    eq(tex["mip_histogram"]["0"], scan["tex_zero_mips"], "textures mip 0 count")
    eq(tex["estimated_textures_counted"] + tex["estimated_textures_skipped"], tex["texture2d_total"], "textures estimate counted+skipped")
    eq(tex["texture2darray_count"], scan["tex_arrays"], "textures.texture2darray_count")
    eq(tex["texture2darray_game_count"], scan["tex_array_game"], "textures.texture2darray_game_count")
    eq(tex["texture2darray_game_count"], 9, "textures.texture2darray_game_count pinned")

    # sprites
    spr = facts["sprites"]
    eq(spr["paper_sprite"], scan["classes"].get("PaperSprite", 0), "sprites.paper_sprite")
    eq(spr["paper_flipbook"], scan["classes"].get("PaperFlipbook", 0), "sprites.paper_flipbook")
    eq(spr["flipbook_frames_total"], scan["flipbook_frames"], "sprites.flipbook_frames_total")
    eq(spr["flipbook_fps_histogram"], dict(sorted(scan["flipbook_fps"].items(), key=lambda kv: float(kv[0]))), "sprites.flipbook_fps_histogram")
    eq(spr["paper_sprite"], sum(spr["sprite_default_materials"].values()), "sprites default materials sum to PaperSprite count")
    exp_fm = sorted(scan["frame_maps"])
    got_fm = sorted((m["asset"], m["frames"], m["slices"]) for m in spr["frame_maps"])
    eq(got_fm, exp_fm, "sprites.frame_maps frame/slice counts")
    eq(spr["frame_map_total_frames"], sum(m[1] for m in scan["frame_maps"]), "sprites.frame_map_total_frames")

    # meshes
    m = facts["meshes"]
    eq(m["total"], scan["mesh_total"], "meshes.total")
    eq(m["game"], scan["mesh_game"], "meshes.game")
    eq(m["engine"], scan["mesh_total"] - scan["mesh_game"], "meshes.engine")
    eq(m["lod0_tris"], scan["mesh_lod0_tris"], "meshes.lod0_tris")
    eq(m["game_lod0_tris"], scan["mesh_game_lod0_tris"], "meshes.game_lod0_tris")
    eq(m["multi_lod"], scan["mesh_multi_lod"], "meshes.multi_lod")
    eq(m["multi_section"], scan["mesh_multi_section"], "meshes.multi_section")
    eq(m["lod0_vertex_counts_present"], scan["mesh_lod0_verts_present"], "meshes.lod0_vertex_counts_present")
    eq(sum(m["lod_histogram"].values()), m["total"], "meshes lod histogram meshes sum to total")
    eq(sum(m["section_histogram"].values()), m["total"], "meshes section histogram meshes sum to total")

    # lights
    li = facts["lights"]
    eq(li["components_total"], scan["light_components"], "lights.components_total")
    eq(li["actors_total"], scan["light_actors"], "lights.actors_total")
    eq(li["cast_shadows_false_explicit"], scan["light_cast_shadows_false"], "lights.cast_shadows_false_explicit")
    eq(li["components_total"], sum(li["classes"][k] for k in ("SpotLightComponent", "PointLightComponent", "DirectionalLightComponent", "SkyLightComponent", "RectLightComponent")), "lights class components sum")

    # post-process
    pp = facts["postprocess"]
    eq(pp["post_process_volume"], scan["pp_volumes"], "postprocess.post_process_volume")
    eq(pp["post_process_component"], scan["pp_components"], "postprocess.post_process_component")
    eq(pp["override_key_counts"], dict(sorted(scan["pp_overrides"].items())), "postprocess.override_key_counts")
    eq(sum(pp["weighted_blendables"].values()), sum(scan["pp_blendables"].values()), "postprocess.weighted_blendables total refs")
    eq(pp["pp_domain_material_count"], dom.get("PostProcess", 0), "postprocess.pp_domain_material_count")

    # media
    me = facts["media"]
    eq(me["file_media_source"], scan["file_media_source"], "media.file_media_source")
    eq(me["media_player"], scan["media_players"], "media.media_player")
    eq(me["media_texture"], scan["media_textures"], "media.media_texture")
    eq(len(me["media_texture_props"]), me["media_texture"], "media.media_texture_props count")

    # niagara
    ni = facts["niagara"]
    eq(ni["system"], len(scan["niagara_systems"]), "niagara.system")
    eq(sorted(ni["systems"]), sorted(scan["niagara_systems"]), "niagara.systems list")
    eq(ni["emitter"], scan["niagara_emitters"], "niagara.emitter")
    eq(ni["script"], scan["niagara_scripts"], "niagara.script")

    # maps
    eq(facts["maps"]["count"], scan["maps"], "maps.count")
    eq(sorted(facts["maps"]["paths"]), sorted(scan["map_paths"]), "maps.paths")
    eq(facts["maps"]["count"], 22, "maps.count pinned 22")
    eq(len(facts["maps"]["export_counts"]), scan["maps"], "maps.export_counts covers all maps")
    eq(sum(facts["maps"]["export_counts"].values()), scan["map_exports"], "maps export counts sum == exports in .umap packages")
    eq(scan["map_exports"], 1483, "map exports pinned 1483")

    # render targets / fonts
    rt = facts["render_targets"]
    eq(rt["texture_render_target_2d"], 0, "render_targets.texture_render_target_2d absent")
    eq(rt["scene_capture_2d"], 0, "render_targets.scene_capture_2d absent")
    eq(rt["widget_component"], scan["classes"].get("WidgetComponent", 0), "render_targets.widget_component")
    eq(rt["niagara_render_target_2d_interface"], scan["classes"].get("NiagaraDataInterfaceRenderTarget2D", 0), "render_targets.niagara_render_target_2d_interface")
    eq(rt["custom_depth_cvar"], "3", "render_targets.custom_depth_cvar pinned 3")
    ft = facts["fonts"]
    eq(ft["font"], scan["classes"].get("Font", 0), "fonts.font")
    eq(ft["font_face"], scan["classes"].get("FontFace", 0), "fonts.font_face")

    # ---- C. facts vs sources manifest ----
    cfg = facts["config"]
    eq(cfg["engine_association"], sources["uproject"]["engine_association"], "config.engine_association")
    eq(cfg["plugins_total"], sources["uproject"]["plugins"]["total"], "config.plugins_total")
    eq(cfg["plugins_enabled"], sources["uproject"]["plugins"]["enabled_count"], "config.plugins_enabled")
    eq(cfg["plugins_disabled"], sources["uproject"]["plugins"]["disabled_count"], "config.plugins_disabled")
    rs = (sources["ini"]["DefaultEngine.ini"].get("RendererSettings") or {})
    eq(cfg["renderer_settings"], rs, "config.renderer_settings matches DefaultEngine.ini")
    for k, v in {
        "r.Nanite": "False", "r.Nanite.ProjectEnabled": "False",
        "r.AllowStaticLighting": "False", "r.Shadow.Virtual.Enable": "0",
        "r.RayTracing.RayTracingProxies.ProjectEnabled": "False",
        "r.DefaultFeature.MotionBlur": "False", "r.AntiAliasingMethod": "1",
        "r.CustomDepth": "3", "r.Substrate": "True",
        "r.DynamicGlobalIlluminationMethod": "0", "r.ReflectionMethod": "0",
    }.items():
        eq(rs.get(k), v, f"RendererSettings[{k}]")
    eq(cfg["default_rhi"], "DefaultGraphicsRHI_DX11", "config.default_rhi")
    eq(cfg["game_default_map"], "/Game/Bacchus/Maps/Boot.Boot", "config.game_default_map")
    eq(cfg["b_skip_movies"], "False", "config.b_skip_movies")
    check(len(cfg["maps_to_cook"]) == 2 and any("Boot" in x for x in cfg["maps_to_cook"]) and any("LV_Sandbox_MainGame" in x for x in cfg["maps_to_cook"]), "config.maps_to_cook lists Boot + LV_Sandbox_MainGame")
    kinds = collections.Counter(a["kind"] for a in cfg["shader_archives"])
    eq(dict(kinds), {"global_shader_cache": 1, "shader_archive": 2, "shader_type_info": 2}, "config.shader_archives kinds")
    check(all(re.fullmatch(r"[0-9a-f]{64}", a["sha256"]) and a["bytes"] > 0 for a in cfg["shader_archives"]), "shader archive hashes/bytes valid")
    eq(len(cfg["pak_files"]), 5, "config.pak_files count")
    check(all(re.fullmatch(r"[0-9a-f]{64}", a["sha256"]) and a["bytes"] > 0 for a in cfg["pak_files"]), "pak file hashes/bytes valid")
    check(all(o["path"].endswith("AssetRegistry.bin") for o in cfg["other_extracted"]), "other_extracted is AssetRegistry.bin only")
    check("global.utoc" in [p["name"] for p in cfg["pak_files"]], "global.utoc hashed")
    check(cfg["package_compression"]["use_iostore"] == "True", "config.package_compression.use_iostore True")
    if args.filelist:
        n = sum(1 for l in open(args.filelist, encoding="utf-8") if l.strip())
        eq(facts["vfs"]["file_total"], n, "vfs.file_total matches filelist")
        eq(n, 9998, "filelist mounted paths pinned 9998")

    # ---- D. features ----
    feats = doc["features"]
    eq(len(feats), 15, "features count")
    eq([f["id"] for f in feats], [f"R-{i:02d}" for i in range(1, 16)], "feature ids R-01..R-15 in order")
    cats = {f["category"] for f in feats}
    eq(cats, REQUIRED_CATEGORIES, "feature categories cover required set")
    for f in feats:
        fid = f["id"]
        check(f["tier"] in ("P0", "P1", "P2"), f"{fid} tier valid ({f['tier']})")
        for key in ("name", "requirement", "category"):
            check(isinstance(f.get(key), str) and len(f[key]) > 0, f"{fid} non-empty {key}")
        evs = f.get("evidence") or []
        check(len(evs) >= 3, f"{fid} has >=3 evidence entries")
        for e in evs:
            try:
                cur = resolve(facts, e["metric"])
                check(e.get("value") == cur, f"{fid} evidence {e['metric']} matches facts")
            except KeyError:
                check(False, f"{fid} evidence metric exists in facts: {e.get('metric')}")
        mp = f.get("mapping") or {}
        for k in REQUIRED_MAPPING:
            check(k in mp, f"{fid} mapping has {k}")
        for k in ("host_api", "software", "ps4_vulkan", "ps4_gnm"):
            check(isinstance(mp.get(k), str) and len(mp[k]) > 20, f"{fid} mapping.{k} meaningful")
        check(isinstance(mp.get("gap"), list) and len(mp["gap"]) >= 1, f"{fid} mapping.gap non-empty")
        check(isinstance(f.get("backlog"), list) and len(f["backlog"]) >= 1, f"{fid} backlog non-empty")
    tier_map = collections.defaultdict(list)
    for f in feats:
        tier_map[f["tier"]].append(f["id"])
    for t, ids in EXPECTED_TIERS.items():
        eq(tier_map.get(t, []), ids, f"features in tier {t}")
    eq(doc["summary"]["feature_count"], len(feats), "summary.feature_count")
    eq(doc["summary"]["counts_by_tier"], {"P0": 10, "P1": 3, "P2": 2, "P3": 0}, "summary.counts_by_tier")
    eq(doc["summary"]["features_by_tier"], EXPECTED_TIERS, "summary.features_by_tier")
    cat_counts = collections.Counter(f["category"] for f in feats)
    eq(doc["summary"]["counts_by_category"], dict(sorted(cat_counts.items())), "summary.counts_by_category")

    # ---- E. backlog ----
    backlog = doc["backlog"]
    eq(len(backlog), 30, "backlog count")
    eq([b["id"] for b in backlog], [f"RB-{i:02d}" for i in range(1, 31)], "backlog ids RB-01..RB-30 in order")
    eq(doc["summary"]["backlog_count"], len(backlog), "summary.backlog_count")
    by_id = {f["id"]: f for f in feats}
    bmap = {b["id"]: b for b in backlog}
    refs_by_feature = {}
    for f in feats:
        for bid in f["backlog"]:
            check(bid in bmap, f"{f['id']} references existing backlog {bid}")
            refs_by_feature.setdefault(bid, []).append(f["id"])
    for b in backlog:
        bid = b["id"]
        check(isinstance(b.get("title"), str) and len(b["title"]) > 5, f"{bid} title")
        check(b.get("priority") in ("P0", "P1", "P2"), f"{bid} priority valid")
        check(b.get("milestone") in MILESTONES, f"{bid} milestone valid")
        check(isinstance(b.get("area"), str) and len(b["area"]) > 0, f"{bid} area")
        check(isinstance(b.get("description"), str) and len(b["description"]) > 40, f"{bid} description meaningful")
        check(isinstance(b.get("acceptance"), list) and len(b["acceptance"]) >= 1 and all(isinstance(x, str) and len(x) > 15 for x in b["acceptance"]), f"{bid} acceptance meaningful")
        linked = b.get("features") or []
        eq(sorted(linked), sorted(refs_by_feature.get(bid, [])), f"{bid} feature links reciprocal")
        check(len(linked) >= 1, f"{bid} linked to >=1 feature")
        expected_pri = EXPECTED_BACKLOG_OVERRIDE.get(bid) or min((by_id[x]["tier"] for x in linked), key=lambda t: TIER_RANK[t])
        eq(b["priority"], expected_pri, f"{bid} priority derived from linked features")
    # feature backlog links all resolvable and reciprocal
    for f in feats:
        for bid in f["backlog"]:
            if bid in bmap:
                check(f["id"] in bmap[bid]["features"], f"{f['id']} listed in {bid}.features")
    eq(collections.Counter(b["priority"] for b in backlog), {"P0": 21, "P1": 6, "P2": 3}, "backlog priority distribution")

    # ---- F. excluded ----
    exc = doc["excluded"]
    eq(len(exc), 10, "excluded count")
    eq(doc["summary"]["excluded_count"], len(exc), "summary.excluded_count")
    names = " | ".join(e.get("feature", "") for e in exc)
    for needle in ["Nanite", "Lumen", "Ray tracing", "Virtual Shadow Maps", "Static lighting", "Motion blur", "decal", "Virtual texture", "Skin cache", "Editor"]:
        check(needle.lower() in names.lower(), f"excluded covers {needle}")
    for e in exc:
        check(bool(e.get("status")) and bool(e.get("note")), f"excluded '{e.get('feature')}' has status+note")
        check(isinstance(e.get("evidence"), list) and len(e["evidence"]) >= 1, f"excluded '{e.get('feature')}' has evidence")
        for ev in e.get("evidence") or []:
            try:
                cur = resolve(facts, ev["metric"])
                check(ev.get("value") == cur, f"excluded evidence {ev['metric']} matches facts")
            except KeyError:
                check(False, f"excluded evidence metric exists: {ev.get('metric')}")

    # ---- G. limitations ----
    lim = doc["limitations"]
    check(isinstance(lim, list) and len(lim) >= 8, "limitations >= 8")
    check(all(isinstance(x, str) and len(x) > 40 for x in lim), "limitations meaningful")
    joined = " ".join(lim).lower()
    for needle in ["material expression graph", "niagara", "ps4 hardware", "failed", "srgb"]:
        check(needle in joined, f"limitations mention {needle}")

    # ---- H. a07 asset_probe cross-check (optional) ----
    if args.asset_probe:
        ap = json.load(open(args.asset_probe, encoding="utf-8"))
        pk = ap["packages"]
        eq(pk["total"], 4201, "asset_probe packages.total")
        eq(pk["loaded_ok"], 4201, "asset_probe packages.loaded_ok")
        eq(pk["failed"], 0, "asset_probe packages.failed")
        eq(pk["exports"], 18404, "asset_probe packages.exports")
        eq(pk["unique_export_classes"], 765, "asset_probe unique_export_classes == dump classes")
        eq(facts["dump"]["packages_total"], pk["total"], "dump covers same 4201 package paths")
        eq(facts["dump"]["packages_ok"], pk["loaded_ok"], "dump loaded_ok == asset_probe loaded_ok")
        eq(facts["dump"]["packages_error"], pk["failed"], "dump errors == asset_probe failed")
        eq(facts["dump"]["export_total"], pk["exports"], "dump exports == asset_probe exports")
        top = ap["top_export_classes"]
        for k in ("PaperSprite", "StaticMesh", "Material", "MaterialInstanceConstant", "PaperFlipbook", "NiagaraScript", "Font", "MaterialFunction", "StaticMeshComponent", "StaticMeshActor", "Texture2D"):
            eq(top.get(k), scan["classes"].get(k, 0), f"asset_probe top_export_classes.{k} == dump")
        eq(ap["engine"]["egame"], "GAME_UE5_8", "asset_probe engine GAME_UE5_8")

    print(f"checks passed: {len(passes)}")
    if errors:
        print(f"FAILED checks: {len(errors)}")
        for e in errors[:60]:
            print("  FAIL:", e)
        return 1
    print("ALL CHECKS PASSED")
    print(
        "summary: features=%d (P0=%d P1=%d P2=%d) backlog=%d excluded=%d "
        "packages=%d/%d ok, exports=%d, materials=%d, textures=%d, meshes=%d, maps=%d"
        % (
            len(feats), tier_map.get("P0", []).__len__(), tier_map.get("P1", []).__len__(),
            tier_map.get("P2", []).__len__(), len(backlog), len(exc),
            facts["dump"]["packages_ok"], facts["dump"]["packages_total"], facts["dump"]["export_total"],
            facts["materials"]["total"], facts["textures"]["texture2d_total"],
            facts["meshes"]["total"], facts["maps"]["count"],
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
