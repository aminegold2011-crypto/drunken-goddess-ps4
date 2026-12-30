#!/usr/bin/env python3
"""Generate docs/rendering/scene3d_inventory.md from analysis/models/scene3d_inventory.json.

The document is a deterministic projection of the machine-readable inventory
(no wall-clock timestamps, sorted tables, fixed number formatting) so that
`--check` can be run in CI to guarantee the doc and JSON stay in lock-step.

Usage:
  python tools/rendering/build_scene3d_inventory_doc.py          # write doc
  python tools/rendering/build_scene3d_inventory_doc.py --check  # verify doc
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INVENTORY = REPO_ROOT / "analysis" / "models" / "scene3d_inventory.json"
DEFAULT_DOC = REPO_ROOT / "docs" / "rendering" / "scene3d_inventory.md"


def load_json(path: Path):
    with Path(path).open("r", encoding="utf-8") as f:
        return json.load(f)


def esc(value) -> str:
    if value is None:
        return "-"
    s = str(value)
    s = s.replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ").replace("\r", " ")
    return s if s else "-"


def table(headers, rows) -> str:
    out = ["| " + " | ".join(esc(h) for h in headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    for row in rows:
        out.append("| " + " | ".join(esc(c) for c in row) + " |")
    return "\n".join(out) + "\n"


def fmt_int(n) -> str:
    if n is None:
        return "-"
    try:
        return f"{int(n):,}"
    except (TypeError, ValueError):
        return str(n)


def fmt_bytes(n) -> str:
    if n is None:
        return "-"
    n = int(n)
    if n >= 1_000_000_000:
        return f"{n:,} ({n/1_000_000_000:.2f} GB)"
    if n >= 1_000_000:
        return f"{n:,} ({n/1_000_000:.2f} MB)"
    if n >= 1_000:
        return f"{n:,} ({n/1_000:.1f} KB)"
    return f"{n:,} B"


def fmt_num(x, nd=3) -> str:
    if isinstance(x, float):
        return f"{x:.{nd}f}".rstrip("0").rstrip(".")
    return str(x)


def short_sha(sha, n=16) -> str:
    if not sha:
        return "-"
    return f"`{sha[:n]}`"


class DocBuilder:
    def __init__(self, data: dict):
        self.d = data
        self.s = data["summary"]
        self.c = self.s["counts"]
        self.out: list[str] = []

    def p(self, line: str = ""):
        self.out.append(line)

    def h(self, level: int, title: str):
        self.out.append("#" * level + " " + title)

    def build(self) -> str:
        self.cover()
        self.overview()
        self.skeletons()
        self.meshes()
        self.materials()
        self.textures()
        self.flipbooks()
        self.sprites()
        self.movies()
        self.cutins()
        self.cameras()
        self.scene()
        self.gaps()
        self.provenance()
        return "\n".join(self.out).rstrip() + "\n"

    # ------------------------------------------------------------------ cover
    def cover(self):
        self.p("# Scene3D Inventory — Wave 5 real-port 3D content census")
        self.p()
        self.p("Generated from `analysis/models/scene3d_inventory.json` by "
               "`tools/rendering/build_scene3d_inventory_doc.py` (do not edit by hand; run the generator).")
        self.p()
        self.p(f"- Schema: `{self.d['schema']}`")
        self.p(f"- Generator: `{self.d['generator']}` v{self.d['generator_version']}")
        self.p("- Authority: original Windows UE 5.8 shipping build (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` + cooked "
               "`.uasset`/`.umap` under `C:\\dgps4-cache\\original`) via the ProbeE09 CUE4Parse render dump, the e05 model/flipbook/material "
               "conversion cache, and the p79 GNM material map. No clean-room guesses or placeholder assets are included.")
        self.p("- Every item in the JSON maps to a cooked package and, where converted, to the real derived payload path + sha256. "
               "Binary payloads live in the derived cache (`DGPS4_MODELS_CACHE`, default `C:/dgps4-cache/analysis/models`) and are never committed.")
        self.p()

    # --------------------------------------------------------------- overview
    def overview(self):
        c = self.c
        conv = self.s["conversion"]
        self.h(2, "1. Overview")
        self.p()
        rows = [
            ("Meshes (static mesh assets)", c["meshes"], "GLB converted", c["mesh_converted_glb"]),
            ("Materials (all classes)", c["materials_total"], "converted parameter JSON (Material + MIC)", c["material_converted_jsons"]),
            ("  Material", c["materials_material"], "blend/shading/domain recorded", c["materials_material"]),
            ("  MaterialInstanceConstant", c["materials_material_instance_constant"], "parent chain + params recorded", c["materials_material_instance_constant"]),
            ("  MaterialFunction", c["materials_material_function"], "no cooked payload (not_applicable)", 0),
            ("Flipbooks (PaperFlipbook)", c["flipbooks"], "animated WebP converted", c["flipbooks_converted_webp"]),
            ("Sprites (PaperSprite)", c["sprites"], "texture links resolved", c["sprites"]),
            ("Referenced textures (unique)", c["textures_referenced"], "converted payload in texture inventory", c["textures_referenced_extracted"]),
            ("Movies (original h264)", c["movies"], "in video inventory", c["movies"]),
            ("Fam animation data assets", c["fam_animation_data_assets"], "comic movies", c["fam_comic_movies"]),
            ("  flipbook-pair animation data assets", c["fam_flipbook_pairs"], "Fam trick cut-in entries", c["fam_trick_cutin_entries"]),
            ("Chobi asset table entries", c["chobi_asset_entries"], "Fam mouth lipsync clips", c["fam_mouth_clips"]),
            ("Camera rigs", c["camera_rigs"], "camera shakes", c["camera_shakes"]),
            ("Level sequences", c["level_sequences"], "maps", c["maps"]),
            ("Map actors", c["map_actors"], "map components", c["map_components"]),
            ("Map lights", c["map_lights"], "map camera components", c["map_cameras"]),
            ("Map post-process volumes", c["map_post_process_volumes"], "map MIDs", c["map_mids"]),
            ("Skeletal meshes (game exports)", c["skeletal_meshes"], "AnimSequence exports", c["skeletal_animations"]),
        ]
        self.p(table(["Asset family", "Count", "Second metric", "Count"], rows))
        self.p()
        self.p(f"Converted payload bytes verified against the models cache: **{fmt_bytes(conv['total_converted_bytes'])}** "
               f"(GLB {fmt_bytes(conv['by_kind']['meshes_glb']['bytes'])}, WebP {fmt_bytes(conv['by_kind']['flipbooks_webp']['bytes'])}, "
               f"material JSON {fmt_bytes(conv['by_kind']['materials_json']['bytes'])}).")
        self.p()
        self.p(f"Explicit gaps/caveats recorded: **{self.s['gaps_total']}** "
               f"({', '.join(f'{k}: {v}' for k, v in (self.s.get('gaps_by_classification') or {}).items())}). "
               "See section 12.")
        self.p()
        self.p("### Reproduction / validation")
        self.p()
        rep = self.d["provenance"]["reproduction"]
        self.p("```powershell")
        self.p(rep["build"])
        self.p(rep["validate"])
        self.p(rep["determinism_check"])
        self.p("python tools/rendering/build_scene3d_inventory_doc.py --check")
        self.p("```")
        self.p()
        self.p("Derived inputs (not committed): the render dump comes from `tools/rendering/build_probe.ps1` + `tools/rendering/run_dump.ps1` "
               "(ProbeE09 / CUE4Parse); the models cache comes from `python tools/e05_models/run_e05_models.py --mode all`; the p79 map is "
               "`analysis/rendering/material_gnm_map.json` from p79 (agent-13), supplied to the builder via `--p79-map` or `DGPS4_P79_MAP`.")
        self.p()

    # ------------------------------------------------------------- skeletons
    def skeletons(self):
        a = self.d["skeletons_animations"]
        s = a["summary"]
        self.h(2, "2. Skeletons and 3D animation — confirmed absent")
        self.p()
        self.p(f"**Conclusion:** {s['conclusion']}")
        self.p()
        keys = ["SkeletalMesh", "Skeleton", "PhysicsAsset", "SkeletalMeshLODSettings", "AnimSequence", "AnimMontage", "AnimBlueprint",
                "BlendSpace", "SkeletalMeshComponent", "PaperFlipbook", "PaperFlipbookComponent", "PaperFlipbookActor", "PaperSprite",
                "PaperSpriteComponent", "PaperZDAnimationComponent", "PaperZDAnimSequence", "BCS_FamAnimationDataAsset",
                "CameraRigAsset", "CameraShakeAsset", "LevelSequence", "MovieScene", "WidgetAnimation", "CurveFloat", "CurveVector",
                "CurveLinearColor", "CurveLinearColorAtlas", "NiagaraSystem", "MediaPlayer", "MediaTexture", "FileMediaSource"]
        rows = []
        for k in keys:
            cc = a["class_counts"].get(k)
            if not cc:
                continue
            rows.append((k, cc.get("game_exports", 0), cc.get("engine_exports", 0)))
        self.p(table(["Class", "Game exports", "Engine exports"], rows))
        self.p()
        glb = self.d["meshes"]["summary"]["glb_audit"]
        self.p(f"- GLB audit across {glb['glb_files']} converted meshes: skins={glb['skins']}, animations={glb['animations']}, "
               f"attribute sets per mesh: {', '.join(f'{k}×{v}' for k, v in sorted(glb['attribute_presence'].items()))}.")
        self.p(f"- `SkeletalMeshComponent` game exports: {len(a['skeletal_mesh_components'])} "
               f"({sum(1 for x in a['skeletal_mesh_components'] if x.get('has_skeletal_mesh'))} with an assigned SkeletalMesh); "
               f"`PaperZDAnimationComponent` game exports: {len(a['paperzd_animation_components'])}; "
               f"`WidgetAnimation` packages: {len(a['widget_animations'])} (UMG UI-owned, not 3D); "
               f"`MovieScene` packages: {len(a['movie_scenes'])}; `LevelSequence` packages: {len(a['level_sequences'])}.")
        self.p("- Implication for the port: there is **no skeletal 3D content to convert** (no bones, skin weights, physics assets or "
               "animation clips). Character/cut-in animation is 2D PaperFlipbook + Paper2D sprites + h264 movies, composed with camera rigs, "
               "LevelSequences, curve assets, UMG widget animations and runtime Blueprint motion. This is a confirmed finding, not an extraction gap.")
        self.p()
        self.p("### Cross-references")
        self.p()
        xr = a.get("cross_references")
        if isinstance(xr, dict) and xr:
            rows = []
            for k in sorted(xr):
                v = xr[k]
                if isinstance(v, (dict, list)):
                    v = json.dumps(v, ensure_ascii=False, sort_keys=True)
                rows.append((k, v))
            self.p(table(["Cross-check", "Result"], rows))
        else:
            self.p("No cross-reference table recorded.")
        self.p()

    # ----------------------------------------------------------------- meshes
    def meshes(self):
        m = self.d["meshes"]
        ms = m["summary"]
        glb = ms["glb_audit"]
        self.h(2, "3. Meshes (89 static mesh assets)")
        self.p()
        self.p(f"All {ms['count']} cooked `StaticMesh` assets are converted to real GLB payloads and byte-verified in the models cache "
               f"(`payload_checks.all_ok={ms['payload_checks']['all_ok']}`, {ms['payload_checks']['checked']} checked). "
               "None are skeletal; none carry Nanite data.")
        self.p()
        rows = [
            ("GLB files", glb["glb_files"]),
            ("GLB total bytes", fmt_bytes(ms["conversion_bytes"])),
            ("glTF version(s)", ", ".join(glb["gltf_version"])),
            ("Generator", ", ".join(glb["generators"])),
            ("Scenes / nodes / meshes", f"{glb['scenes']} / {glb['nodes']} / {glb['meshes']}"),
            ("Primitives", glb["primitives"]),
            ("Vertices (GLB accessors)", fmt_int(glb["vertices"])),
            ("Indices", fmt_int(glb["indices"])),
            ("Triangles (GLB)", fmt_int(glb["triangles"])),
            ("Raw LOD0 triangles (all LODs)", fmt_int(ms["raw_lod0_triangles_total"])),
            ("Raw all-LOD triangles", fmt_int(ms["raw_all_lods_triangles_total"])),
            ("Materials / textures / images in GLB", f"{glb['materials']} / {glb['textures']} / {glb['images']}"),
            ("Skins / animations", f"{glb['skins']} / {glb['animations']}"),
            ("Index types", ", ".join(glb["index_types"])),
            ("Extensions used / required", f"{glb.get('extensions_used') or '[]'} / {glb.get('extensions_required') or '[]'}"),
            ("Raw LOD count histogram", ", ".join(f"{k} LOD: {v} meshes" for k, v in sorted(ms["raw_lod_count_histogram"].items(), key=lambda kv: int(kv[0])))),
            ("Multi-LOD meshes", ", ".join(ms["multi_lod_meshes"])),
            ("Bounds vs model_inventory", f"{ms['bounds']['raw_matches_inventory']}/{ms['count']} match"),
            ("GLB vs inventory triangle mismatches", len(ms.get("glb_vs_inventory_triangle_mismatches") or [])),
            ("GLB vs inventory vertex deltas", len(ms.get("glb_vs_inventory_vertex_mismatches") or [])),
            ("Meshes with BodySetup", f"{ms['collision']['meshes_with_body_setup']}/{ms['count']}"),
            ("Material slots", json.dumps(ms["material_slot_resolution"], sort_keys=True)),
            ("Total sockets", ms.get("total_sockets")),
        ]
        self.p(table(["Mesh metric", "Value"], rows))
        self.p()
        self.h(3, "3.1 Material slot resolution and caveats")
        self.p()
        self.p(f"- Slot resolution across all meshes: {ms['material_slot_resolution']}. "
               f"{len(ms['engine_default_material_slots'])} slots reference the engine default `/Engine/EngineMaterials/WorldGridMaterial` "
               f"and {len(ms['null_material_slots'])} slots are serialized null.")
        null_txt = ", ".join("%s:%s" % (x["mesh"], x["slot"]) for x in ms["null_material_slots"])
        self.p(f"- Null slots: {null_txt}.")
        eng = collections.Counter(x["material"]["asset_path"] for x in ms["engine_default_material_slots"])
        if eng:
            self.p(f"- Engine-default slots by asset: {', '.join(f'{k} ({v})' for k, v in sorted(eng.items()))}; "
                   f"meshes: {', '.join(sorted({x['mesh'] for x in ms['engine_default_material_slots']}))}.")
        nz = ms.get("non_lod0_conversions") or []
        if nz:
            self.p("- Non-LOD0 selection (`bSkipLod` policy in CUE4Parse Highest quality): " +
                   "; ".join(f"{x['name']} uses raw LOD {x['triangles_lod_index']} of {len(x['raw_lod_triangles'])} "
                             f"({x['glb_triangles']:,} tris vs LOD0 {x['raw_lod_triangles'][0]:,})" for x in nz) + ".")
        vm = ms.get("glb_vs_inventory_vertex_mismatches") or []
        if vm:
            self.p(f"- GLB vertex count is lower than the DTO inventory count for {len(vm)} meshes (total delta "
                   f"{sum(x['delta'] for x in vm):,}; GLB {glb['vertices']:,} vs DTO "
                   f"{glb['vertices'] - sum(x['delta'] for x in vm):,}). Triangle/index counts, slots and bounds still match — tracked as a "
                   f"measured divergence in gaps (section 12).")
        self.p()
        self.h(3, "3.2 All 89 meshes")
        self.p()
        rows = []
        for x in sorted(m["items"], key=lambda y: y["name"].lower()):
            g = x.get("glb") or {}
            slots = collections.Counter(s.get("resolution") or s.get("kind") or "?" for s in (x.get("material_slots") or []))
            slot_txt = ", ".join(f"{k}:{v}" for k, v in sorted(slots.items())) if slots else f"{x.get('material_slot_count', 0)}"
            rows.append((
                x["name"], fmt_int(g.get("triangles")), fmt_int(g.get("vertices")), fmt_int(x.get("model_inventory_vertices")),
                fmt_int(g.get("primitives")), fmt_bytes((x.get("conversion") or {}).get("bytes")),
                x.get("raw_lod_count"), fmt_int(x.get("raw_lod0_triangles")), slot_txt, len(x.get("sockets") or []),
                x.get("glb_triangles_lod_index"), (x.get("conversion") or {}).get("output"),
            ))
        self.p(table(["Mesh", "Tris", "GLB verts", "DTO verts", "Prims", "GLB bytes", "LODs", "LOD0 tris", "Slots", "Sockets",
                      "GLB LOD idx", "GLB output (under models cache)"], rows))
        self.p()
        self.p("Per-mesh details in `analysis/models/scene3d_inventory.json` → `meshes.items[]`: `raw_lods[]` (section ranges, collision/shadow "
               "flags, max deviation), `material_slots[]` (slot name, material ref, resolution), `sockets[]`, `body_setups[]`, `bounds`, "
               "`glb` (per-primitive accessor counts, bin bytes, material names) and `payload_check` (exists/bytes/sha256 against the cache).")
        self.p()

    # -------------------------------------------------------------- materials
    def materials(self):
        sec = self.d["materials"]
        ms = sec["summary"]
        self.h(2, "4. Materials (305 entries: 104 Material + 159 MaterialInstanceConstant + 42 MaterialFunction)")
        self.p()
        self.p(f"Every cooked material-family asset is listed. `Material` and `MaterialInstanceConstant` entries have converted parameter JSON "
               f"payloads in the models cache ({ms['converted_payloads']} payloads, {fmt_bytes(ms.get('converted_bytes'))}); the "
               f"{ms['not_applicable']} `MaterialFunction` entries are graph helper functions with no cooked instance payload (`not_applicable`). "
               "Each interface material is joined to p79's `analysis/rendering/material_gnm_map.json` (GNM pass/blend/cull/depth/sampler hints, "
               "category, fidelity level, parent material, function names, texture refs).")
        self.p()
        self.h(3, "4.1 Aggregates")
        self.p()
        rows = [
            ("By class", json.dumps(ms["by_class"], sort_keys=True)),
            ("Effective blend modes", json.dumps(ms["by_effective_blend_mode"], sort_keys=True)),
            ("Effective shading models", json.dumps(ms["by_effective_shading_model"], sort_keys=True)),
            ("Effective material domains", json.dumps(ms["by_effective_material_domain"], sort_keys=True)),
            ("Two-sided effective", ms["two_sided_effective"]),
            ("p79 join", f"{ms['p79_join']['joined_interface_materials']}/{ms['p79_join']['interface_materials_total']} interface materials; "
                         f"MaterialFunctions joined {ms['p79_join']['joined_material_functions']}; missing "
                         f"{len(ms['p79_join'].get('missing_interface_materials') or [])}"),
        ]
        self.p(table(["Material aggregate", "Value"], rows))
        self.p()
        for label, key in (("p79 category (16 categories adopted)", "by_p79_category"),
                           ("p79 fidelity level", "by_p79_fidelity_level"),
                           ("GNM blend enable (p79)", "by_p79_gnm_blend_enable"),
                           ("GNM cull mode (p79)", "by_p79_gnm_cull"),
                           ("GNM depth write (p79)", "by_p79_gnm_depth_write")):
            self.p(f"**{label}**")
            self.p()
            self.p(table(["Key", "Count"], sorted((ms.get(key) or {}).items(), key=lambda kv: (-kv[1], kv[0]))))
        self.p()
        issues = sec.get("issues") or {}
        if issues:
            self.p(f"Material extraction issues: `unresolved_parents={len(issues.get('unresolved_parents') or [])}`, "
                   f"`missing_raw_exports={len(issues.get('missing_raw_exports') or [])}`, "
                   f"`raw_material_index_size={issues.get('raw_material_index_size')}`. `MaterialInstanceDynamic` is runtime-only "
                   "(44 map MID objects; parent resolved via section 11.6) and is not part of the 305 hosted material assets.")
            self.p()
        self.h(3, "4.2 Material list")
        self.p()
        rows = []
        for x in sorted(sec["items"], key=lambda y: (y["class"], y["name"])):
            sh = x.get("shader_hint") or {}
            p79 = x.get("p79") or {}
            gnm = p79.get("gnm") or {}
            cv = x.get("conversion") or {}
            ntex = len(x.get("referenced_default_textures") or []) + len(x.get("texture_parameters") or {})
            parents = x.get("serialized") or {}
            parent = parents.get("Parent") if isinstance(parents, dict) else None
            ptxt = ""
            if isinstance(parent, dict):
                ptxt = parent.get("ObjectName") or ""
                if "." in ptxt:
                    ptxt = ptxt.split(".")[0]
            elif isinstance(parent, str):
                ptxt = parent.split(".")[-1]
            rows.append((
                x["name"], x["class"], sh.get("blend_mode"), sh.get("shading_model"), sh.get("material_domain"),
                "yes" if sh.get("two_sided") else "no", p79.get("category"), p79.get("fidelity_level"),
                "/".join(str(gnm.get(k)) for k in ("depth_write", "cull")) if gnm else "",
                ntex, cv.get("bytes") if cv.get("status") == "converted" else "-", ptxt, cv.get("output"),
            ))
        self.p(table(["Material", "Class", "Blend", "Shading", "Domain", "2-sided", "p79 category", "p79 fidelity",
                      "GNM depth/cull", "Tex refs", "JSON bytes", "Parent", "JSON output"], rows))
        self.p()
        self.p("For MaterialFunction rows, blend/shading/domain/GNM fields are those of the p79 function record when present; they carry no "
               "converted JSON payload. Exact UE material-graph bytecode/HLSL was not extracted (confirmed gap, section 12).")
        self.p()

    # --------------------------------------------------------------- textures
    def textures(self):
        sec = self.d["textures"]
        ts = sec["summary"]
        self.h(2, "5. Referenced textures")
        self.p()
        self.p(f"The inventory joins every texture reference from materials, MICs, sprites and p79 to the texture inventory: "
               f"**{ts['referenced_unique_textures']} unique textures** are referenced, {ts['referenced_extracted']} have converted payloads "
               f"({fmt_bytes(ts['referenced_converted_bytes'])}) and {ts['referenced_not_extracted']} are skipped in the texture inventory "
               f"(unresolved: {ts['referenced_unresolved']}). The underlying texture inventory has {ts['inventory_total']} entries "
               f"({ts['inventory_extracted']} extracted, {ts['inventory_skipped']} skipped).")
        self.p()
        roles = collections.Counter()
        for t in sec["items"]:
            for r, n in ((t.get("usage") or {}).get("role_counts") or {}).items():
                roles[r] += n
        self.p(table(["Reference role", "Occurrences"], sorted(roles.items(), key=lambda kv: (-kv[1], kv[0]))))
        self.p()
        skipped = [t for t in sec["items"] if t.get("status") != "extracted"]
        if skipped:
            self.h(3, "5.1 Referenced but skipped textures (runtime media helpers)")
            self.p()
            rows = []
            for t in sorted(skipped, key=lambda y: y["asset_path"]):
                rows.append((t["asset_path"], t.get("asset_class"), t.get("status"), (t.get("usage") or {}).get("event_count"),
                             json.dumps((t.get("usage") or {}).get("role_counts") or {}, sort_keys=True)))
            self.p(table(["Texture", "Class", "Status", "Refs", "Roles"], rows))
            self.p()
            self.p("These are `MediaTexture` (live MediaPlayer output surfaces) and `Texture2DArray` entries; they have no standalone PNG "
                   "payload and are resolved on PS4 through the media/video path, not as static textures.")
            self.p()
        self.h(3, "5.2 Referenced converted textures")
        self.p()
        rows = []
        for t in sorted(sec["items"], key=lambda y: y["asset_path"].lower()):
            if t.get("status") != "extracted":
                continue
            rows.append((t["asset_path"], t.get("asset_class"), t.get("container_format"), f"{t.get('width')}x{t.get('height')}",
                         fmt_bytes(t.get("converted_bytes")), (t.get("usage") or {}).get("event_count"), t.get("converted_filename")))
        self.p(table(["Texture", "Class", "Format", "Size", "PNG bytes", "Refs", "Converted filename"], rows))
        self.p()

    # -------------------------------------------------------------- flipbooks
    def flipbooks(self):
        sec = self.d["flipbooks"]
        fs = sec["summary"]
        self.h(2, "6. Flipbooks (74 PaperFlipbook assets)")
        self.p()
        self.p(f"All {fs['count']} cooked `PaperFlipbook` assets match `analysis/flipbooks/flipbook_manifest.json` "
               f"({fs['manifest_entries']} entries, {len(fs.get('manifest_cross_check_failures') or [])} cross-check failures) and the 74 raw "
               f"`PaperFlipbook` exports. Each has an animated WebP payload in the models cache "
               f"({fs['converted_payloads']} converted, {fmt_bytes(fs['total_webp_bytes'])}), sourced from "
               f"{fs['total_frames']} frames across {fs['total_atlas_pages']} atlas pages "
               f"({fmt_bytes(fs['total_atlas_bytes'])} of original atlas bytes).")
        self.p()
        rows = [
            ("Groups", json.dumps(fs["groups"], sort_keys=True)),
            ("Categories", json.dumps(fs["categories"], sort_keys=True)),
            ("FPS histogram", json.dumps(fs["fps_histogram"], sort_keys=True)),
            ("Frames total", fs["total_frames"]),
            ("Unique frame pixel hashes", fs.get("total_unique_frame_pixel_hashes")),
            ("Atlas pages / bytes", f"{fs['total_atlas_pages']} / {fmt_bytes(fs['total_atlas_bytes'])}"),
            ("Loop true / false", f"{fs['loop_true']} / {fs['loop_false']}"),
            ("WebP payloads", f"{fs['converted_payloads']} ({fmt_bytes(fs['total_webp_bytes'])})"),
        ]
        self.p(table(["Flipbook metric", "Value"], rows))
        self.p()
        self.p("First frame group/category split shows Fam character/event animation versus UI ghost/menu, effects, props and rabbit flipbooks; "
               "the WebP files are the real converted frame sequences (frame rectangle, canvas, fps rational and loop flag preserved per asset).")
        self.p()
        rows = []
        for x in sorted(sec["items"], key=lambda y: y["name"].lower()):
            cv = x.get("conversion") or {}
            atlas = x.get("atlas") or {}
            rows.append((
                x["name"], x.get("group"), x.get("category"), x.get("frame_count"),
                f"{x.get('fps')} ({(x.get('fps_rational') or {}).get('num')}/{(x.get('fps_rational') or {}).get('den')})",
                "yes" if x.get("loop") else "no", x.get("duration_ms"),
                f"{atlas.get('width')}x{atlas.get('height')}" if isinstance(atlas, dict) and atlas.get("width") else
                (f"{x['canvas']['width']}x{x['canvas']['height']}" if isinstance(x.get("canvas"), dict) else "-"),
                fmt_bytes(cv.get("bytes")), cv.get("output"),
            ))
        self.p(table(["Flipbook", "Group", "Category", "Frames", "FPS", "Loop", "Duration ms", "Atlas/canvas", "WebP bytes", "WebP output"], rows))
        self.p()

    # ---------------------------------------------------------------- sprites
    def sprites(self):
        sec = self.d["sprites"]
        ss = sec["summary"]
        self.h(2, "7. Sprites (527 PaperSprite assets)")
        self.p()
        self.p(f"All {ss['count']} cooked `PaperSprite` assets are inventoried with their source texture links "
               f"({ss['texture_status_counts']}). {ss['sprites_used_by_flipbooks']} are referenced by flipbooks; the remaining "
               f"{ss['count'] - ss['sprites_used_by_flipbooks']} are map-placed article sprites. Each sprite carries its render vertices/UVs, "
               "pixels-per-unreal-unit, default material and resolved texture payload metadata.")
        self.p()
        rows = [
            ("Sprites", ss["count"]),
            ("Unique textures", ss["unique_textures"]),
            ("Texture status", json.dumps(ss["texture_status_counts"], sort_keys=True)),
            ("Used by flipbooks", ss["sprites_used_by_flipbooks"]),
            ("Total render vertices", ss["total_render_vertices"]),
            ("Source dimensions", ", ".join(f"{int(w)}x{int(h)}" for w, h in ss["source_dimensions"])),
        ]
        self.p(table(["Sprite metric", "Value"], rows))
        self.p()
        mats = collections.Counter((s.get("material") or {}).get("name") for s in sec["items"])
        self.p("Sprite materials: " + ", ".join(f"`{k}` ({v})" for k, v in mats.most_common()) + ".")
        unused = [s["name"] for s in sec["items"] if not s.get("used_by_flipbooks")]
        self.p()
        self.p(f"Sprites not used by any flipbook ({len(unused)}): " + ", ".join(f"`{n}`" for n in sorted(unused)) +
               " — `S_RabbitMemo_Temp`/`S_Rabbit_Temp` are placed by `BP_InteractObject_Rabbit_C` in `LV_Sandbox_MainGame_InteractObject` "
               "(MemoSprite components, 8 placements; see scene usage).")
        self.p()

    # ----------------------------------------------------------------- movies
    def movies(self):
        sec = self.d["movies"]
        mv = sec["summary"]
        self.h(2, "8. Movies (85 original MP4 payloads)")
        self.p()
        self.p(f"Authoritative original movies come from `analysis/video/video_inventory.json`: {mv['movie_count']} MP4 payloads, "
               f"{fmt_bytes(mv['total_bytes'])}, {mv['total_duration_seconds']:.3f} s total, {fmt_int(mv['total_video_frames'])} video "
               f"frames; video codecs {mv['video_codecs']}, audio {mv['audio_codecs']} (with audio: {mv['with_audio']}). "
               f"`analysis/bundle/manifest.json` separately lists {mv['bundle_manifest_video_count']} generic preview encodes "
               f"({fmt_bytes(mv['bundle_manifest_video_bytes'])}); the cross-check is documented in section 12.")
        self.p()
        self.p(table(["Category", "Movies"], sorted((mv["by_category"] or {}).items(), key=lambda kv: (-kv[1], kv[0]))))
        self.p()
        rows = []
        for x in sorted(sec["items"], key=lambda y: y["name"]):
            v = x.get("video") or {}
            au = x.get("audio") or {}
            cont = x.get("container") or {}
            rows.append((
                x["name"], x.get("category"), x.get("relative_path"), x.get("data_size"),
                fmt_num(v.get("duration_seconds") or cont.get("duration_seconds"), 3),
                f"{v.get('width')}x{v.get('height')}", v.get("codec_name"), v.get("r_frame_rate"), v.get("nb_frames"),
                "yes" if au.get("present") else "no", (x.get("sha256") or "")[:16],
            ))
        self.p(table(["Movie", "Category", "Relative path", "Bytes", "Duration s", "Resolution", "Video", "FPS", "Frames", "Audio", "SHA256 prefix"], rows))
        self.p()

    # ----------------------------------------------------------------- cutins
    def cutins(self):
        cu = self.d["cutins"]
        fam = cu["fam_animation_summary"]
        self.h(2, "9. Cut-ins, Fam animation data, Chobi tables and mouths")
        self.p()
        self.h(3, "9.1 BCS_FamAnimationDataAsset (83)")
        self.p()
        self.p(f"83 cooked data assets: {fam['by_kind']}. {fam['in_fam_animations_json']} are in `analysis/gameplay/fam_animations.json` "
               f"(backends {fam['fam_animations_json_backends']}; phases {fam['fam_animations_json_phases']}); the remaining "
               f"{fam.get('not_in_fam_animations_json_by_kind')} are comic-movie cut-in assets not present in that table. "
               f"Movie resolution: {fam['movie_resolution']['resolved']}/{fam['comic_movie_count']} resolved "
               f"(unresolved {fam['movie_resolution']['unresolved']}); flipbook pairs: {fam['flipbook_pair_resolution']['both_resolved']}/10 resolved.")
        self.p()
        rows = []
        for x in sorted(cu["fam_animation_data_assets"], key=lambda y: y["name"]):
            if x.get("kind") == "comicMovie":
                mv = x.get("movie") or {}
                target = f"movie: {mv.get('name')} ({mv.get('relative_path')})"
                resolved = "yes" if mv.get("resolved") else "NO"
                media = (x.get("data") or {}).get("mediaSourcePackage")
            else:
                front = x.get("front") or {}
                back = x.get("back") or {}
                target = f"flipbooks: {front.get('name')} + {back.get('name')}"
                resolved = "yes" if (front.get("resolved") and back.get("resolved")) else "NO"
                media = None
            rows.append((x["name"], x.get("kind"), "yes" if x.get("in_fam_animations_json") else "no (extra cut-in)",
                         x.get("fam_animations_backend"), resolved, target, media))
        self.p(table(["Data asset", "Kind", "In fam_animations.json", "Backend", "Resolved", "Target", "Media source package"], rows))
        self.p()
        self.h(3, "9.2 Fam trick cut-in table (9 entries)")
        self.p()
        tr = cu["fam_trick_cut_in"]
        self.p(f"`{tr['asset_path']}` ({tr['class']}): {tr['count']} entries, all resolved = {tr['all_resolved']}.")
        self.p()
        rows = []
        for e in tr["entries"]:
            fb = e.get("flipbook") or {}
            rows.append((e.get("key"), e.get("short_key"), e.get("asset_path_raw"), fb.get("name"), fb.get("frame_count"),
                         fb.get("fps"), "yes" if fb.get("loop") else "no", fb.get("webp_bytes"), (fb.get("webp_file") or "")))
        self.p(table(["Key", "Short key", "Raw asset path", "Flipbook", "Frames", "FPS", "Loop", "WebP bytes", "WebP output"], rows))
        self.p()
        self.h(3, "9.3 Chobi asset table (9 entries, 8 resolved + 1 test placeholder)")
        self.p()
        ch = cu["chobi_asset_table"]
        self.p(f"`{ch['asset_path']}` ({ch['class']}): {ch['count']} entries; raw export count {ch['raw_entry_count']}, "
               f"`data/gameplay/chobi_assets.json` count {ch['data_json_entry_count']}, raw matches data JSON = {ch['raw_matches_data_json']}.")
        self.p()
        rows = []
        for e in ch["entries"]:
            t = e.get("target") or {}
            detail = ""
            if t.get("camera_rig"):
                detail = f"camera rig {t['camera_rig'].get('name')} nodes={t['camera_rig'].get('node_count')}"
            elif t.get("flipbook"):
                fb = t["flipbook"]
                detail = f"flipbook {fb.get('name')} frames={fb.get('frame_count')} fps={fb.get('fps')}"
            elif t.get("level_sequence"):
                detail = f"level sequence {t['level_sequence'].get('name')}"
            elif t.get("converted_filename"):
                detail = f"texture {t.get('converted_filename')} ({t.get('width')}x{t.get('height')})"
            elif t.get("raw_export_types"):
                detail = f"{t.get('kind')}: {', '.join(t['raw_export_types'])}"
            elif not t.get("resolved"):
                detail = "no cooked package found (leftover test-only key)"
            rows.append((e.get("key"), e.get("asset_path"), "yes" if t.get("resolved") else "NO", t.get("kind"), detail))
        self.p(table(["Key", "Asset path", "Resolved", "Kind", "Detail"], rows))
        self.p()
        self.h(3, "9.4 Fam mouth lipsync table (11 clips)")
        self.p()
        mo = cu["fam_mouth_table"]
        self.p(f"`{mo['asset_path']}` ({mo['class']}): {mo['count']} clips (raw {mo['raw_clip_count']}); "
               f"all media resolved = {mo['all_media_resolved']}; all overlay textures resolved = {mo['all_textures_resolved']}. "
               f"{mo.get('note') or ''}")
        self.p()
        rows = []
        for cl in mo["clips"]:
            mv = cl.get("movie") or {}
            lk = cl.get("largeOpen") or {}
            rows.append((cl.get("clip_name"), cl.get("frame_count"), cl.get("frame_rate"),
                         cl.get("media_source_asset_path"), mv.get("name"), mv.get("relative_path"),
                         mv.get("data_size"), "yes" if mv.get("resolved") else "NO",
                         (lk.get("texture_asset_path") or "") if isinstance(lk, dict) else "",
                         (lk.get("texture_link") or {}).get("resolved") if isinstance(lk, dict) else None))
        self.p(table(["Clip", "Frames", "FPS", "Media source", "Movie", "Movie path", "Bytes", "Movie resolved",
                      "Overlay texture", "Texture resolved"], rows))
        self.p()
        self.h(3, "9.5 BCS_ChobiCommand_* script command census")
        self.p()
        cr = cu["chobi_command_reference"]
        self.p(f"Raw export census across all game packages: {cr['total_command_classes']} command classes, "
               f"{cr['total_command_instances']} serialized command instances (static cook-data counts, not runtime call frequencies). "
               "Media/cut-in relevant command counts:")
        self.p()
        self.p(table(["Command", "Instances"], sorted((cr.get("key_media_command_counts") or {}).items(), key=lambda kv: (-kv[1], kv[0]))))
        self.p()

    # ---------------------------------------------------------------- cameras
    def cameras(self):
        cam = self.d["cameras"]
        cs = cam["summary"]
        self.h(2, "10. Cameras, camera rigs and LevelSequences")
        self.p()
        self.p(f"Raw class census across the 4201-package dump (game exports): "
               f"`CameraComponent` 7, `CineCameraComponent` 1, `GameplayCameraComponent` 4, `BCS_FaceCameraComponent` 6, "
               f"`CameraRigAsset` {cs['camera_rigs']}, `CameraShakeAsset` {cs['camera_shakes']}, `LevelSequence` {cs['level_sequences']}, "
               f"`MovieScene` 79 (most are UMG widget animations), `MediaPlayer` 7, `MediaTexture` 7, `FileMediaSource` 85. "
               f"{cs.get('note') or ''}")
        self.p()
        self.h(3, "10.1 Camera rigs (11)")
        self.p()
        rows = []
        for r in sorted(cam["camera_rigs"], key=lambda x: x["name"]):
            rows.append((r["name"], r.get("asset_path"), r.get("node_count"), r.get("connection_count"),
                         r.get("blendable_parameter_count"), r.get("parameter_definition_count"),
                         json.dumps(r.get("node_classes") or {}, sort_keys=True), r.get("root_node")))
        self.p(table(["Camera rig", "Asset path", "Nodes", "Connections", "Blendable params", "Param defs", "Node classes", "Root node"], rows))
        self.p()
        self.h(3, "10.2 Camera shakes (2)")
        self.p()
        rows = [(x["name"], x.get("asset_path"), x.get("node_count"), json.dumps(x.get("node_classes") or {}, sort_keys=True))
                for x in sorted(cam["camera_shakes"], key=lambda y: y["name"])]
        self.p(table(["Camera shake", "Asset path", "Nodes", "Node classes"], rows))
        self.p()
        self.h(3, "10.3 LevelSequences (2)")
        self.p()
        rows = []
        for ls in sorted(cam["level_sequences"], key=lambda x: x["name"]):
            pr = ls.get("playback_range") or {}
            rows.append((ls["name"], ls.get("asset_path"), ls.get("director_class"), ls.get("display_rate"),
                         pr if isinstance(pr, (int, float, str)) else json.dumps(pr, sort_keys=True),
                         ls.get("tick_resolution"), ls.get("object_binding_count"), ls.get("binding_reference_count"),
                         ls.get("embedded_camera_actors"), ls.get("camera_cut_track")))
        self.p(table(["LevelSequence", "Asset path", "Director class", "Display rate", "Playback range", "Tick resolution",
                      "Bindings", "Binding refs", "Embedded cameras", "Camera cut track"], rows))
        self.p()
        for ls in sorted(cam["level_sequences"], key=lambda x: x["name"]):
            self.p(f"**{ls['name']} track sections:** section classes {json.dumps(ls.get('section_class_counts') or {}, sort_keys=True)}; "
                   f"track classes {json.dumps(ls.get('track_class_counts') or {}, sort_keys=True)}; "
                   f"possessables {len(ls.get('possessables') or [])}; top-level tracks {len(ls.get('top_level_tracks') or [])}.")
            self.p()
            rows = []
            for b in ls.get("object_bindings") or []:
                rows.append((b.get("object_guid"), ", ".join(t.get("class") for t in (b.get("tracks") or [])),
                             len(b.get("tracks") or [])))
            if rows:
                self.p(table(["Binding GUID", "Track classes", "Tracks"], rows))
                self.p()
        self.h(3, "10.4 Camera components placed in maps")
        self.p()
        rows = []
        for mp in self.d["scene"]["items"]:
            for a in mp.get("actors") or []:
                for comp in a.get("components") or []:
                    if comp.get("kind") != "camera":
                        continue
                    w = comp.get("world") or {}
                    props = comp.get("properties") or {}
                    cam_ref = None
                    for k in ("CameraReference", "CameraAsset", "Camera"):
                        v = props.get(k)
                        if isinstance(v, dict):
                            cam_ref = json.dumps(v, ensure_ascii=False, sort_keys=True)[:160]
                            break
                    rows.append((mp["name"], a.get("name"), a.get("class"), comp.get("name"), comp.get("class"),
                                 comp.get("camera_type"), w.get("location"), cam_ref))
        self.p(table(["Map", "Actor", "Actor class", "Component", "Component class", "Camera type", "World location", "Camera asset ref"], rows))
        self.p()

    # ------------------------------------------------------------------ scene
    def scene(self):
        sc = self.d["scene"]
        ss = sc["summary"]
        self.h(2, "11. Scene composition — 22 cooked maps")
        self.p()
        self.p(f"All {ss['maps_total']} cooked maps are resolved directly from the render dump: {ss['maps_game']} game maps and "
               f"{ss['maps_engine']} engine entry map (`/Engine/Maps/Entry`), grouped as {ss['maps_by_group']}. "
               f"Totals: {ss['actors_total']} actors, {ss['components_total']} components, {ss['lights']['total']} lights, "
               f"{ss['cameras']['total']} camera components, {ss['post_process']['volumes']} post-process volumes, "
               f"{ss['mids_total']} MaterialInstanceDynamic objects, {ss['engine_primitive_placements']['total']} engine-primitive placements.")
        self.p()
        self.h(3, "11.1 Aggregate scene metrics")
        self.p()
        r = ss["renderables"]
        att = ss["attachment"]
        tr = ss["template_resolution"]
        st = ss["streaming"]
        rows = [
            ("Actors", ss["actors_total"]),
            ("Components", ss["components_total"]),
            ("StaticMeshComponents", f"{r['static_mesh_components']} = {r['static_mesh_resolved_inventory']} inventory GLB + "
                                     f"{r['static_mesh_engine_primitives']} engine primitives + {r['static_mesh_no_mesh_ref']} no mesh ref + "
                                     f"{r['static_mesh_unresolved']} unresolved"),
            ("PaperFlipbookComponents", f"{r['flipbook_components']} = {r['flipbook_resolved']} resolved + {r['flipbook_no_source_ref']} no source ref + "
                                        f"{r['flipbook_unresolved']} unresolved"),
            ("PaperSpriteComponents", f"{r['sprite_components']} = {r['sprite_resolved']} resolved + {r['sprite_no_source_ref']} no source + "
                                      f"{r['sprite_unresolved']} unresolved"),
            ("SkeletalMeshComponents", f"{r['skeletal_mesh_components']} (with SkeletalMesh assigned: {r['skeletal_mesh_with_mesh']})"),
            ("Niagara / Widget / PostProcess / Audio components", f"{r['niagara_components']} / {r['widget_components']} / "
                                                                  f"{r['post_process_components']} / {r['audio_components']}"),
            ("Lights", json.dumps(ss["lights"], sort_keys=True)),
            ("Camera components", json.dumps(ss["cameras"], sort_keys=True)),
            ("Post-process volumes", f"{ss['post_process']['volumes']} ({ss['post_process']['volumes_with_settings']} with settings), "
                                     f"{ss['post_process']['components']} components ({ss['post_process']['components_with_settings']} with settings), "
                                     f"custom blendable unique assets {ss['post_process']['custom_blendable_assets_count']}"),
            ("MIDs", f"{ss['mids_total']} total, {ss['mid_parents_resolved']} parents resolved, "
                     f"{ss['mid_texture_parameters_resolved']}/{ss['mid_texture_parameters']} texture params resolved"),
            ("Blueprint templates", f"actor templates {tr['actor_templates']} unresolved {tr['actor_templates_unresolved']}; "
                                    f"component templates {tr['component_templates']} unresolved {tr['component_templates_unresolved']}"),
            ("Attachment chains", f"unresolved attach parents {att['unresolved_attach_parents']}, cycles {att['attach_cycles']}, "
                                  f"socket attachments {att['socket_attachments_resolved']}/{att['socket_attachments']} resolved"),
            ("Streaming", f"{st['streaming_links_resolved']}/{st['streaming_links_total']} links resolved across "
                          f"{len(st['worlds_with_streaming_levels'])} persistent world(s) ({st['always_loaded_links']} always-loaded, "
                          f"{st['dynamic_links']} dynamic, {st['locked_links']} locked)"),
            ("Engine primitive placements", json.dumps({k: v["placement_count"] for k, v in sorted(ss["engine_primitive_placements"]["by_asset"].items())})),
            ("Usage counts", json.dumps(self.s["scene"].get("usage_counts") or {}, sort_keys=True)),
        ]
        self.p(table(["Scene metric", "Value"], rows))
        self.p()
        self.h(3, "11.2 Map composition table (22 maps)")
        self.p()
        rows = []
        for mp in sc["items"]:
            s = mp["summary"]
            rr = s["renderables"]
            li = s["lights"]
            row = mp.get("streamed_by") or []
            stream_txt = "persistent" if not row else ("streamed by " + ", ".join(
                (x.get("world") or "?") + ":" + (x.get("streaming_class") or "?") for x in row))
            rows.append((
                mp["name"], mp["group"], s["actors"], s["components"],
                f"{rr.get('static_mesh_resolved_inventory', 0)}/{rr.get('static_mesh_engine_primitives', 0)}/{rr.get('static_mesh_no_mesh_ref', 0)}",
                f"{rr.get('flipbook_resolved', 0)}/{rr.get('flipbook_no_source_ref', 0)}", rr.get("sprite_components", 0),
                f"{li['total']} ({li['spot']}s/{li['point']}p/{li['directional']}d/{li['sky']}k/{li['rect']}r)",
                s["cameras"]["total"], s["post_process"]["volumes"], s["post_process"]["components"], s["mids"],
                stream_txt,
            ))
        self.p(table(["Map", "Group", "Actors", "Comps", "SM inv/eng/noref", "FB res/noref", "Sprites", "Lights total(types)",
                      "Cameras", "PP volumes", "PP comps", "MIDs", "Streaming"], rows))
        self.p()
        self.p("Per-map details in `scene.items[]`: `actors[]` (name, class, template ref, properties, components with local/world transforms, "
               "mesh/flipbook/sprite/material refs), `mids[]`, `world`, `world_settings`, `persistent_level`, `streaming_levels`, `streamed_by` "
               "and `summary`. World transforms are statically composed from serialized Relative* values merged with Blueprint templates "
               "(actor templates 101, component templates 368, 0 unresolved) and AttachParent chains (0 unresolved, 0 cycles).")
        self.p()
        self.h(3, "11.3 Bar/title/opening scene notes")
        self.p()
        by_name = {m["name"]: m for m in sc["items"]}

        def note(name):
            m = by_name.get(name)
            if not m:
                return None
            s = m["summary"]
            return s

        titles = []
        for name in ("Boot", "Entry", "LV_Sandbox_MainGame"):
            s = note(name)
            if s:
                titles.append((name, s["actors"], s["components"],
                               ", ".join(f"{k}:{v}" for k, v in sorted(s["actor_classes"].items())),
                               s["renderables"].get("static_mesh_engine_primitives"), s["renderables"].get("flipbook_no_source_ref"),
                               s["cameras"]["total"], "persistent" if name == "LV_Sandbox_MainGame" else "n/a"))
        self.p("**Title / boot / persistent world:**")
        self.p()
        self.p(table(["Map", "Actors", "Comps", "Actor classes", "SM engine", "FB no-ref", "Cameras", "Streaming"], titles))
        self.p()
        self.p("- `Boot` is a tiny title/menu map: `Boot_C` + `BP_TitleMediaSound_C` + `BCS_WorldSettings` (3 actors, 2 components, no "
               "renderables, no lights, no cameras). Title media playback is driven by the title UMG/media scripts (p10/p61) and "
               "the Boot map's media sound component; it is not a 3D lit scene.")
        self.p("- `Entry` (`/Engine/Maps/Entry`) holds only `BCS_WorldSettings` + `PlayerStart`; it is the engine default entry map, not game art.")
        self.p("- `LV_Sandbox_MainGame` is the persistent main-game world (4 actors, 17 components, 19 streaming levels, 1 CameraComponent "
               "and 1 engine plane / 2 no-ref flipbooks that carry the background transition); the playable bar environment lives in the "
               "19 streamed `LV_Sandbox_MainGame_*` levels below.")
        self.p()
        opening = [m for m in sc["items"] if m["name"].startswith("LV_Sandbox_Opening")]
        main = [m for m in sc["items"] if m["name"].startswith("LV_Sandbox_MainGame") and m["name"] != "LV_Sandbox_MainGame"]
        other = [m for m in sc["items"] if m["name"].startswith("LV_Sandbox_SearchMode") or m["name"].startswith("LV_Sandbox_Opening") is False and not m["name"].startswith("LV_Sandbox_MainGame") and m["name"] not in ("Boot", "Entry")]
        for label, group in (("Opening sequence levels (`LV_Sandbox_Opening_*`)", opening),
                             ("Main-game streamed levels (`LV_Sandbox_MainGame_*`)", main)):
            self.p(f"**{label}**")
            self.p()
            rows = []
            for m in group:
                s = m["summary"]
                rr = s["renderables"]
                li = s["lights"]
                rows.append((m["name"], s["actors"], s["components"],
                             f"{rr.get('static_mesh_resolved_inventory', 0)}/{rr.get('static_mesh_engine_primitives', 0)}/{rr.get('static_mesh_no_mesh_ref', 0)}",
                             f"{rr.get('flipbook_resolved', 0)}/{rr.get('flipbook_no_source_ref', 0)}", rr.get("sprite_components", 0),
                             f"{li['total']} ({li['spot']}s/{li['point']}p/{li['directional']}d/{li['sky']}k/{li['rect']}r)",
                             s["cameras"]["total"], s["post_process"]["volumes"], s["mids"]))
            self.p(table(["Map", "Actors", "Comps", "SM inv/eng/noref", "FB res/noref", "Sprites", "Lights", "Cameras", "PP vols", "MIDs"], rows))
            self.p()
        self.p("Bar-area / gameplay map highlights (derived from the table above):")
        self.p()
        highlights = []
        mg = by_name.get("LV_Sandbox_MainGame_Env")
        if mg:
            s = mg["summary"]; rr = s["renderables"]
            highlights.append(f"`LV_Sandbox_MainGame_Env`: {s['actors']} actors / {s['components']} components, "
                              f"{rr['static_mesh_resolved_inventory']} converted bar meshes + {rr['static_mesh_engine_primitives']} engine planes + "
                              f"{rr['static_mesh_no_mesh_ref']} no-ref components, {s['mids']} MIDs, no lights/cameras (separate light levels).")
        gp = by_name.get("LV_Sandbox_MainGame_GamePlay")
        if gp:
            s = gp["summary"]; rr = s["renderables"]
            highlights.append(f"`LV_Sandbox_MainGame_GamePlay` (board/drinker gameplay): {s['actors']} actors / {s['components']} components, "
                              f"{rr['static_mesh_resolved_inventory']} inventory meshes + {rr['static_mesh_engine_primitives']} engine planes, "
                              f"{rr['flipbook_resolved']}/{rr['flipbook_components']} flipbook components resolved, {s['cameras']['total']} camera "
                              f"components (5 CameraComponent + 2 GameplayCameraComponent), {s['lights']['total']} lights, {s['mids']} MIDs, "
                              f"{s['socket_attachments']} socket attachments.")
        pr = by_name.get("LV_Sandbox_MainGame_Prop")
        if pr:
            s = pr["summary"]; rr = s["renderables"]
            highlights.append(f"`LV_Sandbox_MainGame_Prop`: {s['actors']} actors, {rr['static_mesh_resolved_inventory']} converted prop meshes "
                              f"(+{rr['static_mesh_no_mesh_ref']} runtime-assigned), {rr['flipbook_resolved']} resolved flipbook props, no lights.")
        it = by_name.get("LV_Sandbox_MainGame_InteractObject")
        if it:
            s = it["summary"]; rr = s["renderables"]
            highlights.append(f"`LV_Sandbox_MainGame_InteractObject`: {s['actors']} actors, {rr['flipbook_resolved']} resolved + "
                              f"{rr['flipbook_no_source_ref']} no-ref flipbook components (Fam search/memo visuals), "
                              f"{rr['sprite_components']} sprite components (`S_RabbitMemo_Temp`), {s['cameras']['total']} face cameras "
                              f"(`BCS_FaceCameraComponent`).")
        for nm in ("LV_Sandbox_MainGame_Light_MainGame", "LV_Sandbox_MainGame_Light_Event000",
                   "LV_Sandbox_MainGame_Light_Search", "LV_Sandbox_MainGame_Light_MainGame_Backup",
                   "LV_Sandbox_MainGame_Light_Search_Backup", "LV_Sandbox_Opening_Light"):
            s = note(nm)
            if s:
                li = s["lights"]
                highlights.append(f"`{nm}`: {li['total']} lights (spot {li['spot']}, point {li['point']}, directional {li['directional']}, "
                                  f"sky {li['sky']}, rect {li['rect']}), {s['post_process']['volumes']} PP volumes, {s['post_process']['components']} PP components.")
        for hline in highlights:
            self.p(f"- {hline}")
        self.p()
        self.h(3, "11.4 Lighting")
        self.p()
        self.p("Light components by map (from serialized `*LightComponent` placement; directional/sky lights carry no location, "
               "spot/point/rect lights carry world transforms in `scene.items[].actors[].components[]`):")
        self.p()
        rows = []
        for mp in sc["items"]:
            li = mp["summary"]["lights"]
            if li["total"]:
                rows.append((mp["name"], li["total"], li["spot"], li["point"], li["directional"], li["sky"], li["rect"]))
        self.p(table(["Map", "Total", "Spot", "Point", "Directional", "Sky", "Rect"], rows))
        self.p()
        self.p(f"Fleet light total: {ss['lights']['total']} = {ss['lights']['spot']} spot + {ss['lights']['point']} point + "
               f"{ss['lights']['directional']} directional + {ss['lights']['sky']} sky + {ss['lights']['rect']} rect.")
        self.p()
        self.h(3, "11.5 Post-process volumes and custom blendables")
        self.p()
        rows = []
        for mp in sc["items"]:
            for a in mp.get("actors") or []:
                for comp in a.get("components") or []:
                    if comp.get("kind") != "post_process":
                        continue
                    blend = comp.get("blendable_materials") or []
                    names = []
                    for b in blend:
                        m = b.get("material") or {}
                        names.append(f"{m.get('name')} ({m.get('p79_category')}) w={b.get('weight')}")
                    rows.append((mp["name"], a.get("name"), a.get("class"), comp.get("name"), comp.get("class"),
                                 comp.get("priority"), comp.get("blend_radius"), "yes" if comp.get("settings") else "no",
                                 "; ".join(names)))
        self.p(table(["Map", "Actor", "Actor class", "Component", "Class", "Priority", "Blend radius", "Has settings", "Weighted blendables"], rows))
        self.p()
        cb = ss["post_process"].get("custom_blendable_assets") or []
        if cb:
            self.p("Custom post-process blendable assets referenced by map volumes:")
            self.p()
            rows = []
            for x in cb:
                um = x.get("underlying_material") or {}
                rows.append((x.get("map"), x.get("actor"), x.get("name"), x.get("asset_path"), x.get("class"), x.get("weight"),
                             um.get("name"), um.get("p79_category"), um.get("p79_fidelity_level")))
            self.p(table(["Map", "Actor", "Asset", "Path", "Class", "Weight", "Underlying material", "p79 category", "p79 fidelity"], rows))
            self.p()
        self.h(3, "11.6 MaterialInstanceDynamic (44)")
        self.p()
        self.p(f"{ss['mids_total']} MID objects across maps; parents resolved {ss['mid_parents_resolved']}/{ss['mids_total']}; "
               f"texture parameters resolved {ss['mid_texture_parameters_resolved']}/{ss['mid_texture_parameters']}. "
               f"Per map: {json.dumps(ss['mids_by_map'], sort_keys=True)}.")
        self.p()
        rows = []
        for mp in sc["items"]:
            for mid in mp.get("mids") or []:
                par = mid.get("parent_resolution") or mid.get("parent") or {}
                tp = mid.get("texture_parameters") or {}
                rows.append((mp["name"], mid.get("name"), mid.get("outer_type"), mid.get("owner_actor"), mid.get("owner_component"),
                             par.get("name") if isinstance(par, dict) else par, par.get("p79_category") if isinstance(par, dict) else "",
                             par.get("p79_fidelity_level") if isinstance(par, dict) else "",
                             len(tp), len(mid.get("scalar_parameters") or {}), len(mid.get("vector_parameters") or {})))
        self.p(table(["Map", "MID", "Outer type", "Owner actor", "Owner component", "Parent", "p79 category", "p79 fidelity",
                      "Texture params", "Scalar params", "Vector params"], rows))
        self.p()
        self.h(3, "11.7 Actor class census across all maps")
        self.p()
        self.p(table(["Actor class", "Placements"], sorted(ss["actor_class_totals"].items(), key=lambda kv: (-kv[1], kv[0]))))
        self.p()
        self.p(table(["Component class", "Placements"], sorted(ss["component_class_totals"].items(), key=lambda kv: (-kv[1], kv[0]))))
        self.p()
        rows = []
        for mp in sc["items"]:
            for a in mp.get("actors") or []:
                for comp in a.get("components") or []:
                    if comp.get("attach_socket"):
                        rows.append((mp["name"], a.get("name"), comp.get("name"), comp.get("class"), comp.get("attach_parent"),
                                     comp.get("attach_socket"), (comp.get("world") or {}).get("location")))
        if rows:
            self.p("Socket attachments resolved via parent mesh sockets:")
            self.p()
            self.p(table(["Map", "Actor", "Component", "Class", "Attach parent", "Socket", "World location"], rows))
            self.p()

    # ------------------------------------------------------------------- gaps
    def gaps(self):
        self.h(2, "12. Gaps, caveats and blockers")
        self.p()
        sums = []
        for i, g in enumerate(self.d["gaps"], 1):
            sums.append((f"G{i}", g.get("id"), g.get("area"), g.get("classification")))
        self.p(table(["#", "Gap id", "Area", "Classification"], sums))
        self.p()
        for i, g in enumerate(self.d["gaps"], 1):
            self.h(3, f"G{i}. `{g['id']}` ({g['classification']})")
            self.p()
            self.p(g["detail"])
            self.p()
            self.p(f"**Next probe:** {g.get('next_probe')}")
            self.p()
            ev = json.dumps(g.get("evidence"), ensure_ascii=False, sort_keys=True, indent=1)
            if len(ev) > 4000:
                ev = ev[:4000] + "\n... (truncated for doc; full evidence in analysis/models/scene3d_inventory.json → gaps[].evidence)"
            self.p("```json")
            self.p(ev)
            self.p("```")
            self.p()

    # ------------------------------------------------------------- provenance
    def provenance(self):
        prov = self.d["provenance"]
        self.h(2, "13. Provenance and source hashes")
        self.p()
        self.p("### Committed source inputs (sha256)")
        self.p()
        rows = []
        for rel, rec in sorted(prov["source_files"].items()):
            rows.append((f"`{rel}`", rec.get("bytes"), f"`{rec.get('sha256')}`"))
        self.p(table(["File", "Bytes", "SHA256"], rows))
        self.p()
        self.p("### External derived inputs (not committed)")
        self.p()
        rows = []
        for label, rec in sorted(prov["external_inputs"].items()):
            if not isinstance(rec, dict):
                continue
            rows.append((label, rec.get("label"), rec.get("present"), rec.get("bytes"), rec.get("sha256"),
                         {k: v for k, v in rec.items() if k in ("packages", "game_packages", "engine_packages", "exports", "game_exports",
                                                                 "engine_exports", "materials", "material_functions", "verified_payloads",
                                                                 "verified_bytes", "verified_payloads")} or None))
        self.p(table(["Input", "Label", "Present", "Bytes", "SHA256", "Details"], rows))
        self.p()
        self.p("### Reproduction commands")
        self.p()
        for k, v in prov["reproduction"].items():
            if k == "upstream_inputs":
                continue
            self.p(f"- `{k}`: `{v}`")
        self.p()
        self.p("Upstream inputs:")
        self.p()
        for k, v in (prov["reproduction"].get("upstream_inputs") or {}).items():
            self.p(f"- {k}: {v}")
        self.p()
        self.p("The models cache root is machine-specific (`DGPS4_MODELS_CACHE`); the committed JSON records relative payload paths under that "
               "cache, byte sizes and sha256 digests. `--validate` re-hashes every referenced GLB/WebP/material JSON when the cache is present.")
        self.p()


def generate(data: dict) -> str:
    return DocBuilder(data).build()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Generate docs/rendering/scene3d_inventory.md from the committed inventory JSON")
    ap.add_argument("--inventory", default=str(DEFAULT_INVENTORY))
    ap.add_argument("--doc", default=str(DEFAULT_DOC))
    ap.add_argument("--check", action="store_true", help="compare generated doc with committed doc without writing")
    args = ap.parse_args(argv)
    inv_path = Path(args.inventory)
    doc_path = Path(args.doc)
    if not inv_path.is_file():
        print(f"ERROR: inventory not found: {inv_path}", file=sys.stderr)
        return 2
    text = generate(load_json(inv_path))
    data = text.encode("utf-8")
    if args.check:
        if not doc_path.is_file():
            print(f"ERROR: doc not found: {doc_path}", file=sys.stderr)
            return 1
        old = doc_path.read_bytes()
        if old == data:
            print(f"DOC CHECK OK: {doc_path} ({len(data)} bytes)")
            return 0
        print(f"DOC CHECK FAILED: generated {len(data)} bytes differs from committed {len(old)} bytes", file=sys.stderr)
        return 1
    doc_path.parent.mkdir(parents=True, exist_ok=True)
    doc_path.write_bytes(data)
    print(f"WROTE {doc_path}: {len(data)} bytes sha256 {__import__('hashlib').sha256(data).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
