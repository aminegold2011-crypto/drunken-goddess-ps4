#!/usr/bin/env python3
"""Build the deterministic bar-scene manifest from the e09 map dump (task p23).

Inputs
------
* ``--maps-dump``: JSONL produced by ``tools/e09_map_dump`` (one line per .umap
  with all exports).  The dump is analysis-only and never committed.
* ``--inventory``: committed ``analysis/models/model_inventory.json`` (e05);
  used to map StaticMesh asset names to converter GLB slugs and bounds.
* ``--flipbook-manifest``: committed ``analysis/flipbooks/flipbook_manifest.json``
  (x09) for flipbook size/layer metadata.

Output
------
``analysis/rendering/scene_manifest.json`` (schema ``dgps4.scene_manifest.v1``):
* the recovered bar-round camera from ``LV_Sandbox_MainGame_GamePlay.umap``
  (``BP_WarpPoint_C_1.Camera``: root Z=74.00109 cm + camera Z=155 cm ->
  eye at 229 cm, yaw -90 looking at the back bar, FOV 90; the persistent map's
  ``BP_WarpPoint_C_0.Camera`` is a different warp point pitched -50 at the
  floor and is only a fallback), plus the full list of candidate cameras;
* every placed StaticMeshComponent in the always-loaded bar streaming levels
  (Env, Prop, InteractObject, Light_MainGame) with its resolved UE world
  transform, GLB, materials, MID overrides and BP_CommonProp texture names;
* the recovered default Fam idle flipbook pair (``DA_FamAnim_Idle_C_02``);
* placed PaperFlipbookActor instances (``PF_FIRE_A_TYPEA_LOOP`` torches) and
  light actor placements for reference.

World transforms are composed through ``AttachParent`` chains in UE space
(centimetres, left-handed Z-up, FRotator convention) and emitted both as a
decomposed TRS and as a 4x4 row-major column-vector matrix (cm) so the runtime
does not have to re-derive hierarchy.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
DEFAULT_DUMP = Path(r"C:\dgps4-a18\work\maps_dump.jsonl")
DEFAULT_INVENTORY = REPO / "analysis" / "models" / "model_inventory.json"
DEFAULT_FLIPBOOKS = REPO / "analysis" / "flipbooks" / "flipbook_manifest.json"
DEFAULT_OUT = REPO / "analysis" / "rendering" / "scene_manifest.json"

SCHEMA = "dgps4.scene_manifest.v1"
GENERATOR = "tools/rendering/extract_scene.py"

BAR_MAPS = [
    "LV_Sandbox_MainGame_Env.umap",
    "LV_Sandbox_MainGame_Prop.umap",
    "LV_Sandbox_MainGame_InteractObject.umap",
    "LV_Sandbox_MainGame_Light_MainGame.umap",
]
PERSISTENT_MAP = "LV_Sandbox_MainGame.umap"
CAMERA_MAP = "LV_Sandbox_MainGame_GamePlay.umap"
CAMERA_ACTOR = "BP_WarpPoint_C_1"

# Classes derive from scene components and may appear as AttachParent targets.
SCENE_COMPONENT_TYPES = {
    "SceneComponent", "StaticMeshComponent", "PaperFlipbookComponent",
    "PaperSpriteComponent", "CameraComponent", "GameplayCameraComponent",
    "BoxComponent", "ArrowComponent", "CapsuleComponent", "BillboardComponent",
    "PointLightComponent", "SpotLightComponent", "RectLightComponent",
    "DirectionalLightComponent", "PostProcessComponent", "WidgetComponent",
    "NiagaraComponent", "BCS_FaceCameraComponent", "ChaosDebugDrawComponent",
}


def slugify(name: str) -> str:
    raw = str(name or "")
    base = re.sub(r"[^a-z0-9._-]+", "_", raw.lower())
    base = base.strip("._-") or "mesh"
    if not base[0].isalnum():
        base = "mesh_" + base
    return base[:64]


def ue_rot_matrix(pitch: float, yaw: float, roll: float) -> list[list[float]]:
    """UE FRotationMatrix transposed for column-vector use (columns = rotated axes)."""
    p, y, r = map(math.radians, (pitch, yaw, roll))
    cp, sp = math.cos(p), math.sin(p)
    cy, sy = math.cos(y), math.sin(y)
    cr, sr = math.cos(r), math.sin(r)
    x_axis = (cp * cy, cp * sy, sp)
    y_axis = (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp)
    z_axis = (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp)
    # Columns are the images of local X/Y/Z.
    return [[x_axis[r], y_axis[r], z_axis[r]] for r in range(3)]


def mat4_identity() -> list[list[float]]:
    return [[1.0 if r == c else 0.0 for c in range(4)] for r in range(4)]


def mat4_mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def local_matrix(loc: dict, rot: dict, scale: dict) -> list[list[float]]:
    rm = ue_rot_matrix(rot.get("Pitch", 0.0), rot.get("Yaw", 0.0), rot.get("Roll", 0.0))
    sx, sy, sz = scale.get("X", 1.0), scale.get("Y", 1.0), scale.get("Z", 1.0)
    m = mat4_identity()
    for r in range(3):
        m[r][0] = rm[r][0] * sx
        m[r][1] = rm[r][1] * sy
        m[r][2] = rm[r][2] * sz
        m[r][3] = (loc.get("X", 0.0), loc.get("Y", 0.0), loc.get("Z", 0.0))[r]
    return m


def decompose_ue(m: list[list[float]]) -> tuple[list[float], dict, list[float]]:
    """Decompose a UE column-vector world matrix into location cm, FRotator deg, scale."""
    loc = [m[0][3], m[1][3], m[2][3]]
    cols = [[m[r][c] for r in range(3)] for c in range(3)]
    sx = math.sqrt(sum(v * v for v in cols[0])) or 1.0
    sy = math.sqrt(sum(v * v for v in cols[1])) or 1.0
    sz = math.sqrt(sum(v * v for v in cols[2])) or 1.0
    det = (cols[0][0] * (cols[1][1] * cols[2][2] - cols[1][2] * cols[2][1])
           - cols[1][0] * (cols[0][1] * cols[2][2] - cols[0][2] * cols[2][1])
           + cols[2][0] * (cols[0][1] * cols[1][2] - cols[0][2] * cols[1][1]))
    if det < 0:
        sx = -sx
    rx = [cols[0][c] / sx for c in range(3)]
    ry = [cols[1][c] / sy for c in range(3)]
    rz = [cols[2][c] / sz for c in range(3)]
    pitch = math.degrees(math.atan2(rx[2], math.hypot(rx[0], rx[1])))
    yaw = math.degrees(math.atan2(rx[1], rx[0]))
    roll = math.degrees(math.atan2(-ry[2], rz[2]))
    def clean(v: float) -> float:
        return 0.0 if abs(v) < 1e-9 else round(v, 6)
    return ([clean(v) for v in loc],
            {"pitch": clean(pitch), "yaw": clean(yaw), "roll": clean(roll)},
            [clean(sx), clean(sy), clean(sz)])


def parse_object_name(ref: Any) -> tuple[str, str]:
    """Parse {'ObjectName': "Class'Name'", ...} -> (class, name)."""
    if not isinstance(ref, dict):
        return ("", "")
    on = str(ref.get("ObjectName", ""))
    m = re.match(r"^([A-Za-z0-9_]+)'(.+)'$", on)
    if m:
        return (m.group(1), m.group(2))
    return ("", on)


def actor_of_outer(data: dict) -> str:
    _, name = parse_object_name(data.get("Outer", {}))
    if "PersistentLevel." in name:
        return name.rsplit("PersistentLevel.", 1)[1]
    return name


def comp_key_of_ref(ref: Any) -> str:
    """'SceneComponent'LV_Sandbox_MainGame:PersistentLevel.BP_X_1.Root'' ->
    'BP_X_1.Root'."""
    _, name = parse_object_name(ref)
    if "PersistentLevel." in name:
        rest = name.rsplit("PersistentLevel.", 1)[1]
        return rest
    return name


def build_component_table(exports: list[dict]) -> dict[str, dict]:
    """Map 'ActorName.ComponentName' -> export for every scene component."""
    table: dict[str, dict] = {}
    for e in exports:
        t = e.get("t", "")
        if t not in SCENE_COMPONENT_TYPES:
            continue
        actor = actor_of_outer(e.get("data", {}))
        table[f"{actor}.{e.get('n', '')}"] = e
    return table


def world_matrix(comp_key: str, table: dict[str, dict], cache: dict[str, list[list[float]]],
                 depth: int = 0) -> list[list[float]]:
    if comp_key in cache:
        return cache[comp_key]
    if depth > 32:
        raise RuntimeError(f"AttachParent cycle at {comp_key}")
    e = table.get(comp_key)
    if e is None:
        return mat4_identity()
    p = e.get("data", {}).get("Properties", {})
    loc = p.get("RelativeLocation", {}) or {}
    rot = p.get("RelativeRotation", {}) or {}
    scale = p.get("RelativeScale3D", {}) or {}
    if isinstance(scale, (int, float)):
        scale = {"X": scale, "Y": scale, "Z": scale}
    local = local_matrix(loc, rot, scale)
    attach = p.get("AttachParent")
    world = local
    if isinstance(attach, dict):
        parent_key = comp_key_of_ref(attach)
        if parent_key and parent_key != comp_key:
            parent_world = world_matrix(parent_key, table, cache, depth + 1)
            world = mat4_mul(parent_world, local)
    cache[comp_key] = world
    return world


def map_short(path: str) -> str:
    return path.split("/")[-1]


def resolve_mid(maps: dict[str, dict], actor: str, override_ref: Any) -> dict[str, Any]:
    """Resolve an OverrideMaterials entry into material name + texture params."""
    cls, name = parse_object_name(override_ref)
    out: dict[str, Any] = {"class": cls, "name": name, "material": name,
                           "textures": {}, "scalars": {}}
    if cls != "MaterialInstanceDynamic":
        return out
    inst_name = name.rsplit(".", 1)[-1]
    out["name"] = inst_name
    for r in maps.values():
        for e in r["exports"]:
            if e.get("t") != "MaterialInstanceDynamic" or e.get("n") != inst_name:
                continue
            if actor_of_outer(e.get("data", {})) != actor:
                continue
            props = e.get("data", {}).get("Properties", {})
            pcls, pname = parse_object_name(props.get("Parent", {}))
            out["parent_class"] = pcls
            out["material"] = pname or name
            for tv in props.get("TextureParameterValues", []) or []:
                pname2 = tv.get("ParameterInfo", {}).get("Name", "Texture")
                _, tname = parse_object_name(tv.get("ParameterValue", {}))
                out["textures"][pname2] = tname
            for sv in props.get("ScalarParameterValues", []) or []:
                pname2 = sv.get("ParameterInfo", {}).get("Name", "")
                out["scalars"][pname2] = sv.get("ParameterValue")
            return out
    return out


def extract(args: argparse.Namespace) -> dict[str, Any]:
    dump_path = Path(args.maps_dump)
    if not dump_path.is_file():
        raise SystemExit(f"maps dump not found: {dump_path} (pass --maps-dump)")
    recs = {}
    for line in dump_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        recs[map_short(r["path"])] = r

    inventory = json.loads(Path(args.inventory).read_text(encoding="utf-8"))
    meshes = inventory["assets"]["staticMeshes"]
    mesh_by_name: dict[str, dict] = {m["name"]: m for m in meshes}
    # Reproduce convert_models.py slug assignment (sorted by package path, unique).
    used: set[str] = set()
    slug_by_path: dict[str, str] = {}
    for m in sorted(meshes, key=lambda e: e["path"]):
        slug = slugify(m["name"])
        cand = slug
        n = 2
        while cand in used:
            cand = f"{slug}-{n}"
            n += 1
        used.add(cand)
        slug_by_path[m["path"]] = cand
    mesh_glb = {}
    for m in meshes:
        mesh_glb[m["name"]] = f"models/static/{slug_by_path[m['path']]}.glb"

    actors: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    flipbook_actors: list[dict[str, Any]] = []
    lights: list[dict[str, Any]] = []
    per_map: dict[str, dict[str, int]] = {}
    src_maps: list[str] = [PERSISTENT_MAP] + BAR_MAPS

    for map_name in BAR_MAPS:
        r = recs.get(map_name)
        if r is None:
            raise SystemExit(f"bar level missing from dump: {map_name}")
        exports = r["exports"]
        table = build_component_table(exports)
        cache: dict[str, list[list[float]]] = {}
        count = 0
        for e in exports:
            if e.get("t") != "StaticMeshComponent":
                continue
            data = e["data"]
            props = data.get("Properties", {})
            sm = props.get("StaticMesh")
            if not isinstance(sm, dict):
                skipped.append({"source_map": map_name, "component": f"{actor_of_outer(data)}.{e['n']}",
                                "reason": "no StaticMesh"})
                continue
            _, mesh_name = parse_object_name(sm)
            if mesh_name not in mesh_by_name:
                skipped.append({"source_map": map_name, "component": f"{actor_of_outer(data)}.{e['n']}",
                                "reason": f"mesh {mesh_name} not in model inventory"})
                continue
            actor = actor_of_outer(data)
            key = f"{actor}.{e['n']}"
            wm = world_matrix(key, table, cache)
            loc, rot, scale = decompose_ue(wm)
            overrides = []
            textures = {}
            for ov in props.get("OverrideMaterials", []) or []:
                if not isinstance(ov, dict):
                    continue
                info = resolve_mid(recs, actor, ov)
                overrides.append({"material": info["material"], "class": info["class"],
                                  "instance": info["name"], "textures": info["textures"],
                                  "scalars": info["scalars"]})
            # Actor-level Texture property on BP_CommonProp_C actors.
            actor_texture = None
            for ae in exports:
                if ae["n"] == actor and ae.get("t") == "BP_CommonProp_C":
                    _, tname = parse_object_name(ae["data"].get("Properties", {}).get("Texture", {}))
                    actor_texture = tname or None
                    break
            entry = {
                "id": f"{map_name.replace('.umap', '')}:{actor}.{e['n']}",
                "source_map": map_name,
                "actor": actor,
                "component": e["n"],
                "mesh": mesh_name,
                "glb": mesh_glb[mesh_name],
                "location_ue_cm": loc,
                "rotation_ue_deg": rot,
                "scale": scale,
                "world_matrix_ue_cm": [[round(v, 7) for v in row] for row in wm],
                "material_overrides": [o["material"] for o in overrides],
                "override_details": overrides,
                "actor_texture": actor_texture,
            }
            actors.append(entry)
            count += 1
        per_map[map_name] = {"static_mesh_actors": count}

    # ---- Bar-round camera from the gameplay level ----
    # BP_WarpPoint_C_1.Camera sits at (0, 0, 229.00109) cm yaw -90 pitch 0 and
    # frames the back bar (shelves, purple bottles, arched windows) exactly as
    # the p02 bar-round capture 057 does.  BP_WarpPoint_C_0.Camera in the
    # persistent map is pitched -50 at the checkerboard floor and is kept only
    # as a fallback / documented candidate.
    camera = None
    cameras = []
    for map_name in (CAMERA_MAP, PERSISTENT_MAP):
        r = recs.get(map_name)
        if r is None:
            continue
        r_table = build_component_table(r["exports"])
        r_cache: dict[str, list[list[float]]] = {}
        for e in r["exports"]:
            if e.get("t") != "CameraComponent":
                continue
            actor = actor_of_outer(e["data"])
            key = f"{actor}.{e['n']}"
            loc, rot, scale = decompose_ue(world_matrix(key, r_table, r_cache))
            props = e["data"].get("Properties", {})
            fov = props.get("FieldOfView")
            fov = float(fov) if isinstance(fov, (int, float)) else 90.0
            attach = comp_key_of_ref(props.get("AttachParent", {}))
            entry = {
                "name": f"{actor}.{e['n']}",
                "source_map": map_name,
                "attached_to": attach,
                "location_ue_cm": loc,
                "rotation_ue_deg": rot,
                "hfov_deg": fov,
                "near_cm": 5.0,
                "far_cm": 20000.0,
                "projection_mode": props.get("ProjectionMode", "Perspective"),
            }
            cameras.append(entry)
            if camera is None and map_name == CAMERA_MAP and actor == CAMERA_ACTOR:
                camera = entry
    if camera is None:
        for entry in cameras:
            if entry["source_map"] == PERSISTENT_MAP:
                camera = entry
                break
    if camera is None:
        raise SystemExit("no CameraComponent found in gameplay/persistent bar maps")

    # ---- PaperFlipbookComponent actors (fire torches etc.) ----
    for map_name in BAR_MAPS:
        r = recs[map_name]
        exports = r["exports"]
        table = build_component_table(exports)
        cache = {}
        for e in exports:
            if e.get("t") != "PaperFlipbookComponent":
                continue
            props = e["data"].get("Properties", {})
            src = props.get("SourceFlipbook")
            if not isinstance(src, dict):
                continue  # BP-internal component without serialized source
            _, fb_name = parse_object_name(src)
            fb_slug = slugify(fb_name)
            actor = actor_of_outer(e["data"])
            key = f"{actor}.{e['n']}"
            loc, rot, scale = decompose_ue(world_matrix(key, table, cache))
            flipbook_actors.append({
                "id": f"{map_name.replace('.umap', '')}:{actor}.{e['n']}",
                "source_map": map_name,
                "actor": actor,
                "component": e["n"],
                "flipbook": fb_slug,
                "flipbook_asset": fb_name,
                "location_ue_cm": loc,
                "rotation_ue_deg": rot,
                "scale": scale,
                "cached_frame": props.get("CachedFrameIndex"),
                "accumulated_time": props.get("AccumulatedTime"),
            })

    # ---- Light placements (documented for a later lit pass) ----
    for map_name in ("LV_Sandbox_MainGame_Light_MainGame.umap",):
        r = recs.get(map_name)
        if r is None:
            continue
        for e in r["exports"]:
            if e.get("t") in ("DirectionalLight", "SpotLight", "PointLight"):
                actor = e["n"]
                table = build_component_table(r["exports"])
                cache = {}
                comps = [c for c in table if c.startswith(actor + ".")]
                cname = None
                for c in comps:
                    if "Component" in c.split(".")[-1]:
                        cname = c
                        break
                loc, rot, scale = ([0, 0, 0], {"pitch": 0, "yaw": 0, "roll": 0}, [1, 1, 1])
                if cname:
                    loc, rot, scale = decompose_ue(world_matrix(cname, table, cache))
                lights.append({"actor": actor, "type": e["t"], "location_ue_cm": loc,
                               "rotation_ue_deg": rot})

    # ---- Default Fam idle flipbook pair from x05 Fam animation data assets ----
    idle = None
    for a in inventory["assets"].get("famAnimationDataAssets", []):
        if a.get("name") == "DA_FamAnim_Idle_C_02":
            d = a.get("data", {})
            def fb_id_from_path(p: str) -> str:
                nm = p.rsplit(".", 1)[0].rsplit("/", 1)[-1]
                return slugify(nm)
            idle = {
                "asset": a["name"],
                "asset_path": a.get("assetPath"),
                "kind": a.get("kind"),
                "looping": d.get("looping", True),
                "front_flipbook": fb_id_from_path(d.get("flipbookFront", "")),
                "back_flipbook": fb_id_from_path(d.get("flipbookBack", "")),
                "front_asset": d.get("flipbookFront"),
                "back_asset": d.get("flipbookBack"),
            }
            break
    if idle is not None and args.flipbook_manifest and os.path.isfile(args.flipbook_manifest):
        fbm = json.loads(Path(args.flipbook_manifest).read_text(encoding="utf-8"))
        meta = {f["id"]: f for f in fbm.get("flipbooks", [])}
        for k in ("front_flipbook", "back_flipbook"):
            m = meta.get(idle[k])
            if m:
                idle[k + "_meta"] = {
                    "canvas": m["canvas"], "content_rect": m["content_rect"],
                    "frame_count": m["frame_count"], "fps": m["fps"],
                    "category": m.get("category"),
                }

    # Unique mesh usage summary
    used_meshes = sorted({a["mesh"] for a in actors})
    used_glbs = sorted({a["glb"] for a in actors})

    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "source": {
            "maps_dump": dump_path.name,
            "inventory": "analysis/models/model_inventory.json",
            "flipbook_manifest": "analysis/flipbooks/flipbook_manifest.json",
        },
        "source_maps": src_maps,
        "camera": camera,
        "cameras": cameras,
        "fam_default": idle,
        "actors": actors,
        "flipbook_actors": flipbook_actors,
        "lights": lights,
        "summary": {
            "bar_maps": per_map,
            "static_mesh_actors": len(actors),
            "unique_meshes": len(used_meshes),
            "unique_glbs": len(used_glbs),
            "skipped_components": skipped,
            "flipbook_actors": len(flipbook_actors),
            "lights": len(lights),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--maps-dump", default=str(DEFAULT_DUMP))
    ap.add_argument("--inventory", default=str(DEFAULT_INVENTORY))
    ap.add_argument("--flipbook-manifest", default=str(DEFAULT_FLIPBOOKS))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    doc = extract(args)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(doc, indent=1, sort_keys=False) + "\n"
    out.write_text(text, encoding="utf-8", newline="\n")
    s = doc["summary"]
    print(f"wrote {out} ({len(text)} bytes)")
    print(f"actors={s['static_mesh_actors']} unique_meshes={s['unique_meshes']} "
          f"unique_glbs={s['unique_glbs']} flipbook_actors={s['flipbook_actors']} "
          f"skipped={len(s['skipped_components'])}")
    print("camera:", doc["camera"]["location_ue_cm"], doc["camera"]["rotation_ue_deg"],
          "fov", doc["camera"]["hfov_deg"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
