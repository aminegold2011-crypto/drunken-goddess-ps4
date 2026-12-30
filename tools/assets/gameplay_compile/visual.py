"""Visual/data support datasets: curves, Fam animations, Fam mouth table."""

from __future__ import annotations

from typing import Any

from .common import (
    Inputs,
    check_keys,
    fail,
    norm_asset,
    norm_asset_list,
    norm_bool,
    norm_full_ref,
    norm_int,
    norm_number,
    norm_str,
)


def _obj(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        fail(f"{where}: expected object, got {type(value).__name__}")
    return value


def _require_int(value: Any, where: str) -> int:
    out = norm_int(value, where)
    if out is None:
        fail(f"{where}: missing integer")
    return out


def _require_number(value: Any, where: str) -> float | int:
    out = norm_number(value, where)
    if out is None:
        fail(f"{where}: missing number")
    return out


def _require_asset(value: Any, where: str) -> str:
    out = norm_asset(value, where, nullable=False)
    assert out is not None
    return out


def _script_assets(inp: Inputs) -> set[str]:
    out: set[str] = set()
    for rel in sorted(inp.files):
        if rel.startswith("event_scripts/") and rel.endswith(".json"):
            for a in inp.files[rel]["assets"]:
                out.add(a["asset"])
    return out


# ---------------------------------------------------------------------------
# Curves
# ---------------------------------------------------------------------------


def build_curves(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    out = []
    for a in inp.assets("data/curves.json"):
        where = f"curves[{a['name']}]"
        props = _obj(a["properties"], where + ".properties")
        cls = a["className"]
        if cls == "CurveFloat":
            check_keys(props, ("FloatCurve",), where + ".properties", ("FloatCurve",))
            container_key = "FloatCurve"
            curve_type = "float"
        elif cls == "CurveVector":
            check_keys(props, ("FloatCurves",), where + ".properties", ("FloatCurves",))
            container_key = "FloatCurves"
            curve_type = "vector"
        else:
            fail(f"{where}: unsupported curve className {cls!r}")
        container = _obj(props[container_key], where + f".properties.{container_key}")
        check_keys(
            container, ("Keys",), where + f".properties.{container_key}", ("Keys",)
        )
        raw_keys = container["Keys"]
        if not isinstance(raw_keys, list):
            fail(f"{where}.Keys: expected list")
        keys = []
        prev_time = None
        for i, k in enumerate(raw_keys):
            kp = f"{where}.Keys[{i}]"
            ko = _obj(k, kp)
            check_keys(
                ko,
                (
                    "InterpMode",
                    "TangentMode",
                    "TangentWeightMode",
                    "Time",
                    "Value",
                    "ArriveTangent",
                    "ArriveTangentWeight",
                    "LeaveTangent",
                    "LeaveTangentWeight",
                ),
                kp,
                (
                    "InterpMode",
                    "TangentMode",
                    "TangentWeightMode",
                    "Time",
                    "Value",
                    "ArriveTangent",
                    "ArriveTangentWeight",
                    "LeaveTangent",
                    "LeaveTangentWeight",
                ),
            )
            t = _require_number(ko["Time"], kp + ".Time")
            if prev_time is not None and t < prev_time:
                fail(f"{kp}.Time: keys are not sorted by time ({t} < {prev_time})")
            prev_time = t
            keys.append(
                {
                    "time": t,
                    "value": _require_number(ko["Value"], kp + ".Value"),
                    "arriveTangent": _require_number(ko["ArriveTangent"], kp + ".ArriveTangent"),
                    "leaveTangent": _require_number(ko["LeaveTangent"], kp + ".LeaveTangent"),
                    "arriveTangentWeight": _require_number(
                        ko["ArriveTangentWeight"], kp + ".ArriveTangentWeight"
                    ),
                    "leaveTangentWeight": _require_number(
                        ko["LeaveTangentWeight"], kp + ".LeaveTangentWeight"
                    ),
                    "interpMode": norm_str(ko["InterpMode"], kp + ".InterpMode"),
                    "tangentMode": norm_str(ko["TangentMode"], kp + ".TangentMode"),
                    "tangentWeightMode": norm_str(
                        ko["TangentWeightMode"], kp + ".TangentWeightMode"
                    ),
                }
            )
        out.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": cls,
                "exportIndex": a.get("exportIndex", 0),
                "curveType": curve_type,
                "keys": keys,
            }
        )
    out.sort(key=lambda r: r["asset"])
    counts = {
        "curves": len(out),
        "floatCurves": sum(1 for r in out if r["curveType"] == "float"),
        "vectorCurves": sum(1 for r in out if r["curveType"] == "vector"),
        "keys": sum(len(r["keys"]) for r in out),
    }
    return {"curves": out}, counts


# ---------------------------------------------------------------------------
# Fam animations
# ---------------------------------------------------------------------------

TRACK_KEYS = ("Audio", "Caption", "Metadata", "Script", "Subtitle", "Text", "Video")
LANG_TRACK_KEYS = ("Video", "Audio", "Subtitle", "Caption")


def _normalize_animation_data(value: Any, where: str) -> tuple[str, dict[str, Any]]:
    obj = _obj(value, where)
    keys = set(obj)
    if keys == {"FlipbookFront", "FlipbookBack", "bLooping", "bKeepLoaded"}:
        return "flipbook", {
            "flipbookFront": _require_asset(obj["FlipbookFront"], where + ".FlipbookFront"),
            "flipbookBack": _require_asset(obj["FlipbookBack"], where + ".FlipbookBack"),
            "looping": norm_bool(obj["bLooping"], where + ".bLooping"),
            "keepLoaded": norm_bool(obj["bKeepLoaded"], where + ".bKeepLoaded"),
        }
    if keys == {"MediaSource", "MediaPlayerOptions", "bReopenOnReplay"}:
        media_source = _require_asset(obj["MediaSource"], where + ".MediaSource")
        reopen = norm_bool(obj["bReopenOnReplay"], where + ".bReopenOnReplay")
        if reopen is None:
            fail(f"{where}.bReopenOnReplay: expected boolean")
        opts = _obj(obj["MediaPlayerOptions"], where + ".MediaPlayerOptions")
        check_keys(
            opts,
            (
                "Tracks",
                "TracksByLanguage",
                "TrackSelection",
                "SeekTime",
                "SeekTimeType",
                "PlayOnOpen",
                "Loop",
            ),
            where + ".MediaPlayerOptions",
            (
                "Tracks",
                "TracksByLanguage",
                "TrackSelection",
                "SeekTime",
                "SeekTimeType",
                "PlayOnOpen",
                "Loop",
            ),
        )
        tracks_in = _obj(opts["Tracks"], where + ".MediaPlayerOptions.Tracks")
        check_keys(tracks_in, TRACK_KEYS, where + ".MediaPlayerOptions.Tracks", TRACK_KEYS)
        tracks = {}
        for key in TRACK_KEYS:
            v = tracks_in[key]
            if isinstance(v, bool) or not isinstance(v, int):
                fail(f"{where}.MediaPlayerOptions.Tracks.{key}: expected integer")
            tracks[key.lower()] = v
        langs_in = _obj(
            opts["TracksByLanguage"], where + ".MediaPlayerOptions.TracksByLanguage"
        )
        check_keys(
            langs_in,
            LANG_TRACK_KEYS,
            where + ".MediaPlayerOptions.TracksByLanguage",
            LANG_TRACK_KEYS,
        )
        langs = {}
        for key in LANG_TRACK_KEYS:
            v = langs_in[key]
            if not isinstance(v, str):
                fail(f"{where}.MediaPlayerOptions.TracksByLanguage.{key}: expected string")
            langs[key.lower()] = v
        seek = _obj(opts["SeekTime"], where + ".MediaPlayerOptions.SeekTime")
        check_keys(seek, ("Ticks",), where + ".MediaPlayerOptions.SeekTime", ("Ticks",))
        return "movie", {
            "mediaSource": media_source,
            "reopenOnReplay": reopen,
            "mediaPlayerOptions": {
                "tracks": tracks,
                "tracksByLanguage": langs,
                "trackSelection": norm_str(
                    opts["TrackSelection"], where + ".MediaPlayerOptions.TrackSelection"
                ),
                "seekTimeTicks": _require_int(
                    seek["Ticks"], where + ".MediaPlayerOptions.SeekTime.Ticks"
                ),
                "seekTimeType": norm_str(
                    opts["SeekTimeType"], where + ".MediaPlayerOptions.SeekTimeType"
                ),
                "playOnOpen": norm_str(
                    opts["PlayOnOpen"], where + ".MediaPlayerOptions.PlayOnOpen"
                ),
                "loop": norm_str(opts["Loop"], where + ".MediaPlayerOptions.Loop"),
            },
        }
    fail(f"{where}: unsupported FamAnimationData shape {sorted(keys)}")
    raise AssertionError("unreachable")


def build_fam_animations(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    scripts = _script_assets(inp)
    out = []
    for a in inp.assets("data/fam_animations.json"):
        where = f"fam_animations[{a['name']}]"
        check_keys(
            a,
            (
                "asset",
                "className",
                "exportIndex",
                "name",
                "properties",
                "objects",
                "decodeWarningCount",
                "decodeWarnings",
            ),
            where,
            ("asset", "className", "name", "properties"),
        )
        props = _obj(a["properties"], where + ".properties")
        check_keys(
            props,
            ("FamAnimationData", "AnimationObjects", "Script"),
            where + ".properties",
            ("FamAnimationData",),
        )
        mode, anim_data = _normalize_animation_data(
            props["FamAnimationData"], where + ".properties.FamAnimationData"
        )

        script_ref = None
        if props.get("Script") is not None:
            script_ref = norm_full_ref(
                props["Script"], where + ".properties.Script", nullable=False
            )
            assert script_ref is not None
            if script_ref["asset"] not in scripts:
                fail(f"{where}.Script: unresolved script {script_ref['asset']}")

        raw_objects = a.get("objects")
        if raw_objects is None:
            raw_objects = {}
        if not isinstance(raw_objects, dict):
            fail(f"{where}.objects: expected object")

        raw_refs = props.get("AnimationObjects")
        refs: list[str] = []
        if raw_refs is not None:
            if not isinstance(raw_refs, list):
                fail(f"{where}.properties.AnimationObjects: expected list")
            for i, r in enumerate(raw_refs):
                rp = f"{where}.properties.AnimationObjects[{i}]"
                if not isinstance(r, dict) or set(r) != {"$ref"}:
                    fail(f"{rp}: expected {{'$ref': ...}} object")
                ref = r["$ref"]
                if not isinstance(ref, str) or not ref.startswith("#/objects/"):
                    fail(f"{rp}: unsupported $ref {ref!r}")
                key = ref.rsplit("/", 1)[-1]
                if key not in raw_objects:
                    fail(f"{rp}: unresolved object reference {ref}")
                refs.append(key)
        referenced = set(refs)
        for obj_key in raw_objects:
            if obj_key not in referenced:
                fail(f"{where}.objects[{obj_key}]: object is not referenced by AnimationObjects")
        objects = []
        for obj_key in refs:
            op = f"{where}.objects[{obj_key}]"
            obj = _obj(raw_objects[obj_key], op)
            check_keys(
                obj,
                ("name", "className", "outer", "template", "properties"),
                op,
                ("name", "className", "outer", "properties"),
            )
            if obj["outer"] != {"$ref": "#"}:
                fail(f"{op}.outer: expected {{'$ref': '#'}}")
            template = None
            if obj.get("template") is not None:
                template = norm_full_ref(obj["template"], op + ".template", nullable=False)
            obj_props = _obj(obj["properties"], op + ".properties")
            # Object properties stay as decoded; make sure values are JSON-safe.
            objects.append(
                {
                    "key": obj_key,
                    "name": norm_str(obj["name"], op + ".name"),
                    "className": norm_str(obj["className"], op + ".className"),
                    "template": template,
                    "properties": obj_props,
                }
            )

        raw_warnings = a.get("decodeWarnings")
        if raw_warnings is None:
            raw_warnings = []
        if not isinstance(raw_warnings, list):
            fail(f"{where}.decodeWarnings: expected list")
        warning_count = norm_int(
            a.get("decodeWarningCount"), where + ".decodeWarningCount", len(raw_warnings)
        )
        if warning_count != len(raw_warnings):
            fail(
                f"{where}: decodeWarningCount {warning_count} != "
                f"len(decodeWarnings) {len(raw_warnings)}"
            )
        warnings = []
        for i, w in enumerate(raw_warnings):
            if not isinstance(w, str):
                fail(f"{where}.decodeWarnings[{i}]: expected string")
            warnings.append(w)

        out.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": a["className"],
                "exportIndex": a.get("exportIndex", 0),
                "mode": mode,
                "data": anim_data,
                "script": script_ref,
                "objects": objects,
                "objectCount": len(raw_objects),
                "warningCount": warning_count,
                "warnings": warnings,
            }
        )
    out.sort(key=lambda r: r["asset"])
    counts = {
        "famAnimations": len(out),
        "flipbookAnimations": sum(1 for r in out if r["mode"] == "flipbook"),
        "movieAnimations": sum(1 for r in out if r["mode"] == "movie"),
        "withScript": sum(1 for r in out if r["script"] is not None),
        "withAnimationObjects": sum(1 for r in out if r["objects"]),
        "animationObjects": sum(len(r["objects"]) for r in out),
        "assetsWithWarnings": sum(1 for r in out if r["warningCount"]),
        "warnings": sum(r["warningCount"] for r in out),
    }
    return {"famAnimations": out}, counts


# ---------------------------------------------------------------------------
# Fam mouth table
# ---------------------------------------------------------------------------

MOUTH_SIDE_KEYS = (
    "Texture",
    "ExtraTextures",
    "ImagePosition",
    "ImageSize",
    "TexturePosition",
    "TextureSize",
    "FrameOffsetY",
    "FrameVariants",
)


def _int_pair(value: Any, where: str) -> dict[str, int]:
    obj = _obj(value, where)
    check_keys(obj, ("X", "Y"), where, ("X", "Y"))
    x = obj["X"]
    y = obj["Y"]
    if isinstance(x, bool) or not isinstance(x, int):
        fail(f"{where}.X: expected integer")
    if isinstance(y, bool) or not isinstance(y, int):
        fail(f"{where}.Y: expected integer")
    return {"x": x, "y": y}


def _normalize_mouth_side(
    value: Any, where: str, frame_count: int
) -> dict[str, Any]:
    obj = _obj(value, where)
    check_keys(obj, MOUTH_SIDE_KEYS, where, MOUTH_SIDE_KEYS)
    extra = norm_asset_list(obj["ExtraTextures"], where + ".ExtraTextures", nullable=False) or []
    raw_offsets = obj["FrameOffsetY"]
    raw_variants = obj["FrameVariants"]
    if not isinstance(raw_offsets, list) or len(raw_offsets) != frame_count:
        fail(f"{where}.FrameOffsetY: expected list of length {frame_count}")
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in raw_offsets):
        fail(f"{where}.FrameOffsetY: expected integers")
    if not isinstance(raw_variants, list):
        fail(f"{where}.FrameVariants: expected list")
    if raw_variants and len(raw_variants) != frame_count:
        fail(
            f"{where}.FrameVariants: expected empty list or list of length "
            f"{frame_count}, got {len(raw_variants)}"
        )
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in raw_variants):
        fail(f"{where}.FrameVariants: expected integers")
    return {
        "texture": _require_asset(obj["Texture"], where + ".Texture"),
        "extraTextures": extra,
        "imagePosition": _int_pair(obj["ImagePosition"], where + ".ImagePosition"),
        "imageSize": _int_pair(obj["ImageSize"], where + ".ImageSize"),
        "texturePosition": _int_pair(obj["TexturePosition"], where + ".TexturePosition"),
        "textureSize": _int_pair(obj["TextureSize"], where + ".TextureSize"),
        "frameOffsetY": list(raw_offsets),
        "frameVariants": list(raw_variants),
    }


def build_fam_mouth_table(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    assets = inp.assets("data/fam_mouth_table.json")
    if len(assets) != 1:
        fail(f"fam_mouth_table expected 1 asset, got {len(assets)}")
    a = assets[0]
    where = "fam_mouth_table"
    props = _obj(a["properties"], where + ".properties")
    check_keys(props, ("Clips",), where + ".properties", ("Clips",))
    raw_clips = props["Clips"]
    if not isinstance(raw_clips, list):
        fail(f"{where}.properties.Clips: expected list")
    clips = []
    seen: set[str] = set()
    for i, c in enumerate(raw_clips):
        cp = f"{where}.properties.Clips[{i}]"
        co = _obj(c, cp)
        check_keys(
            co,
            (
                "ClipName",
                "MediaSourcePath",
                "SourceImageSize",
                "FrameCount",
                "FrameRate",
                "SmallOpen",
                "LargeOpen",
            ),
            cp,
            (
                "ClipName",
                "MediaSourcePath",
                "SourceImageSize",
                "FrameCount",
                "FrameRate",
                "SmallOpen",
                "LargeOpen",
            ),
        )
        name = norm_str(co["ClipName"], cp + ".ClipName")
        if not name or name in seen:
            fail(f"{cp}.ClipName: missing or duplicate name {name!r}")
        seen.add(name)
        source_path = norm_str(co["MediaSourcePath"], cp + ".MediaSourcePath")
        if not source_path:
            fail(f"{cp}.MediaSourcePath: expected non-empty string")
        frame_count = _require_int(co["FrameCount"], cp + ".FrameCount")
        frame_rate = _require_int(co["FrameRate"], cp + ".FrameRate")
        if frame_count <= 0 or frame_rate <= 0:
            fail(f"{cp}: FrameCount/FrameRate must be positive")
        clips.append(
            {
                "clipName": name,
                "mediaSourcePath": source_path,
                "sourceImageSize": _int_pair(co["SourceImageSize"], cp + ".SourceImageSize"),
                "frameCount": frame_count,
                "frameRate": frame_rate,
                "smallOpen": _normalize_mouth_side(co["SmallOpen"], cp + ".SmallOpen", frame_count),
                "largeOpen": _normalize_mouth_side(co["LargeOpen"], cp + ".LargeOpen", frame_count),
            }
        )
    clips.sort(key=lambda r: r["clipName"])
    data = {
        "tableId": a["name"],
        "tableAsset": a["asset"],
        "className": a["className"],
        "exportIndex": a.get("exportIndex", 0),
        "clips": clips,
    }
    counts = {
        "mouthTables": 1,
        "clips": len(clips),
        "totalFrames": sum(c["frameCount"] for c in clips),
        "clipsWithFrameVariants": sum(
            1
            for c in clips
            if c["smallOpen"]["frameVariants"] or c["largeOpen"]["frameVariants"]
        ),
        "clipsWithExtraTextures": sum(
            1 for c in clips if c["smallOpen"]["extraTextures"] or c["largeOpen"]["extraTextures"]
        ),
    }
    return data, counts
