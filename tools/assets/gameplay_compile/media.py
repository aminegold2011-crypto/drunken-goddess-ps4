"""Audio and UI metadata datasets."""

from __future__ import annotations

from collections import Counter
from typing import Any

from .common import (
    Inputs,
    check_keys,
    fail,
    norm_asset,
    norm_bool,
    norm_full_ref,
    norm_int,
    norm_number,
    norm_str,
    norm_text,
    sorted_counter,
)
from .visual import _normalize_animation_data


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


# ---------------------------------------------------------------------------
# Audio metadata
# ---------------------------------------------------------------------------

CUE_PROP_KEYS = (
    "SoundGroup",
    "bLooping",
    "NumChannels",
    "SampleRate",
    "SoundClassObject",
    "Duration",
    "TotalSamples",
    "TimecodeOffset",
    "MaxDistance",
    "AttenuationSettings",
)
STREAM_KEYS = (
    "format",
    "chunks",
    "dataBytes",
    "audioDataBytes",
    "sampleFrames",
    "lastChunkSeekFrame",
    "bulkDataPayloadBytes",
)
AUDIO_SUMMARY_KEYS = (
    "looping",
    "channels",
    "sampleRate",
    "durationSeconds",
    "totalSamples",
    "soundGroup",
    "soundClass",
    "format",
    "dataBytes",
    "audioCategory",
)


def _normalize_cue(cue: Any, where: str) -> dict[str, Any]:
    obj = _obj(cue, where)
    check_keys(
        obj,
        (
            "asset",
            "className",
            "name",
            "exportIndex",
            "properties",
            "stream",
            "audioCategory",
            "audio",
            "envelopePointCount",
            "objects",
        ),
        where,
        ("asset", "className", "name", "properties", "stream", "audioCategory", "audio"),
    )
    if obj["className"] != "SoundWave":
        fail(f"{where}: unexpected className {obj['className']!r}")
    props = _obj(obj["properties"], where + ".properties")
    check_keys(
        props,
        CUE_PROP_KEYS,
        where + ".properties",
        ("NumChannels", "SampleRate", "Duration", "TotalSamples"),
    )
    channels = _require_int(props["NumChannels"], where + ".properties.NumChannels")
    sample_rate = _require_int(props["SampleRate"], where + ".properties.SampleRate")
    duration = _require_number(props["Duration"], where + ".properties.Duration")
    total_samples = _require_number(props["TotalSamples"], where + ".properties.TotalSamples")
    looping = norm_bool(props.get("bLooping"), where + ".properties.bLooping", False)
    assert looping is not None
    sound_group = norm_str(props.get("SoundGroup"), where + ".properties.SoundGroup")
    sound_class = norm_asset(
        props.get("SoundClassObject"), where + ".properties.SoundClassObject"
    )
    timecode = None
    if props.get("TimecodeOffset") is not None:
        tc = _obj(props["TimecodeOffset"], where + ".properties.TimecodeOffset")
        check_keys(
            tc,
            ("NumOfSecondsSinceMidnight",),
            where + ".properties.TimecodeOffset",
            ("NumOfSecondsSinceMidnight",),
        )
        timecode = {
            "secondsSinceMidnight": _require_number(
                tc["NumOfSecondsSinceMidnight"],
                where + ".properties.TimecodeOffset.NumOfSecondsSinceMidnight",
            )
        }
    max_distance = norm_number(
        props.get("MaxDistance"), where + ".properties.MaxDistance"
    )
    attenuation = norm_asset(
        props.get("AttenuationSettings"), where + ".properties.AttenuationSettings"
    )

    stream = _obj(obj["stream"], where + ".stream")
    check_keys(stream, STREAM_KEYS, where + ".stream", STREAM_KEYS)
    stream_norm = {
        "format": norm_str(stream["format"], where + ".stream.format"),
        "chunks": _require_int(stream["chunks"], where + ".stream.chunks"),
        "dataBytes": _require_int(stream["dataBytes"], where + ".stream.dataBytes"),
        "audioDataBytes": _require_int(
            stream["audioDataBytes"], where + ".stream.audioDataBytes"
        ),
        "sampleFrames": _require_int(
            stream["sampleFrames"], where + ".stream.sampleFrames"
        ),
        "lastChunkSeekFrame": _require_int(
            stream["lastChunkSeekFrame"], where + ".stream.lastChunkSeekFrame"
        ),
        "bulkDataPayloadBytes": _require_int(
            stream["bulkDataPayloadBytes"], where + ".stream.bulkDataPayloadBytes"
        ),
    }
    if stream_norm["format"] is None:
        fail(f"{where}.stream.format: expected string")

    audio_category = norm_str(obj["audioCategory"], where + ".audioCategory")
    if not audio_category:
        fail(f"{where}.audioCategory: expected non-empty string")

    # Cross-check the derived top-level `audio` summary against the primary fields.
    audio = _obj(obj["audio"], where + ".audio")
    check_keys(audio, AUDIO_SUMMARY_KEYS, where + ".audio", AUDIO_SUMMARY_KEYS)
    if audio["looping"] is not looping:
        fail(f"{where}.audio.looping disagrees with properties.bLooping")
    if audio["channels"] != channels:
        fail(f"{where}.audio.channels disagrees with properties.NumChannels")
    if audio["sampleRate"] != sample_rate:
        fail(f"{where}.audio.sampleRate disagrees with properties.SampleRate")
    if audio["totalSamples"] != int(total_samples):
        fail(f"{where}.audio.totalSamples disagrees with properties.TotalSamples")
    if audio["soundGroup"] != sound_group:
        fail(f"{where}.audio.soundGroup disagrees with properties.SoundGroup")
    if audio["soundClass"] != sound_class:
        fail(f"{where}.audio.soundClass disagrees with properties.SoundClassObject")
    if audio["format"] != stream_norm["format"]:
        fail(f"{where}.audio.format disagrees with stream.format")
    if audio["dataBytes"] != stream_norm["dataBytes"]:
        fail(f"{where}.audio.dataBytes disagrees with stream.dataBytes")
    if audio["audioCategory"] != audio_category:
        fail(f"{where}.audio.audioCategory disagrees with audioCategory")

    envelope = norm_int(obj.get("envelopePointCount"), where + ".envelopePointCount")
    sub_objects = []
    raw_objects = obj.get("objects")
    if raw_objects is not None:
        if not isinstance(raw_objects, dict):
            fail(f"{where}.objects: expected object")
        for key in sorted(raw_objects, key=lambda k: (int(k) if k.isdigit() else 10**9, k)):
            op = f"{where}.objects[{key}]"
            so = _obj(raw_objects[key], op)
            check_keys(so, ("name", "className", "properties"), op, ("name", "className", "properties"))
            sub_objects.append(
                {
                    "key": key,
                    "name": norm_str(so["name"], op + ".name"),
                    "className": norm_str(so["className"], op + ".className"),
                    "properties": _obj(so["properties"], op + ".properties"),
                }
            )

    return {
        "id": obj["name"],
        "asset": obj["asset"],
        "name": obj["name"],
        "className": obj["className"],
        "exportIndex": obj.get("exportIndex", 0),
        "audioCategory": audio_category,
        "properties": {
            "soundGroup": sound_group,
            "looping": looping,
            "channels": channels,
            "sampleRate": sample_rate,
            "soundClass": sound_class,
            "durationSeconds": duration,
            "totalSamples": total_samples,
            "timecodeOffset": timecode,
            "maxDistance": max_distance,
            "attenuationSettings": attenuation,
        },
        "stream": stream_norm,
        "envelopePointCount": envelope,
        "subObjects": sub_objects,
    }


def _validate_refs_in_value(value: Any, objects: dict[str, Any], where: str) -> None:
    if isinstance(value, dict):
        if set(value) == {"$ref"}:
            ref = value["$ref"]
            if not isinstance(ref, str) or not ref.startswith("#/objects/"):
                fail(f"{where}: unsupported $ref {ref!r}")
            key = ref.rsplit("/", 1)[-1]
            if key not in objects:
                fail(f"{where}: unresolved object ref {ref}")
            return
        for k, v in value.items():
            _validate_refs_in_value(v, objects, where + "." + str(k))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            _validate_refs_in_value(v, objects, where + f"[{i}]")


def _normalize_sound_cue(asset: Any, where: str) -> dict[str, Any]:
    obj = _obj(asset, where)
    check_keys(
        obj,
        ("asset", "className", "exportIndex", "name", "properties", "objects"),
        where,
        ("asset", "className", "name", "properties"),
    )
    if obj["className"] != "SoundCue":
        fail(f"{where}: unexpected className {obj['className']!r}")
    props = _obj(obj["properties"], where + ".properties")
    check_keys(
        props,
        ("FirstNode", "VolumeMultiplier", "SoundClassObject", "Duration", "MaxDistance"),
        where + ".properties",
        ("FirstNode", "VolumeMultiplier", "SoundClassObject", "Duration", "MaxDistance"),
    )
    raw_objects = obj.get("objects")
    if not isinstance(raw_objects, dict):
        fail(f"{where}.objects: expected object")
    first = props["FirstNode"]
    if not isinstance(first, dict) or set(first) != {"$ref"}:
        fail(f"{where}.properties.FirstNode: expected {{'$ref': ...}}")
    _validate_refs_in_value(first, raw_objects, where + ".properties.FirstNode")
    first_key = first["$ref"].rsplit("/", 1)[-1]
    objects = []
    for key in sorted(raw_objects, key=lambda k: (int(k) if k.isdigit() else 10**9, k)):
        op = f"{where}.objects[{key}]"
        oo = _obj(raw_objects[key], op)
        check_keys(
            oo,
            ("name", "className", "outer", "template", "properties"),
            op,
            ("name", "className", "outer", "properties"),
        )
        if oo["outer"] != {"$ref": "#"}:
            fail(f"{op}.outer: expected {{'$ref': '#'}}")
        template = None
        if oo.get("template") is not None:
            template = norm_full_ref(oo["template"], op + ".template", nullable=False)
        op_props = _obj(oo["properties"], op + ".properties")
        _validate_refs_in_value(op_props, raw_objects, op + ".properties")
        objects.append(
            {
                "key": key,
                "name": norm_str(oo["name"], op + ".name"),
                "className": norm_str(oo["className"], op + ".className"),
                "template": template,
                "properties": op_props,
            }
        )
    return {
        "id": obj["name"],
        "asset": obj["asset"],
        "name": obj["name"],
        "className": obj["className"],
        "exportIndex": obj.get("exportIndex", 0),
        "properties": {
            "firstNodeKey": first_key,
            "volumeMultiplier": _require_number(
                props["VolumeMultiplier"], where + ".properties.VolumeMultiplier"
            ),
            "soundClass": _require_asset(
                props["SoundClassObject"], where + ".properties.SoundClassObject"
            ),
            "durationSeconds": _require_number(
                props["Duration"], where + ".properties.Duration"
            ),
            "maxDistance": _require_number(
                props["MaxDistance"], where + ".properties.MaxDistance"
            ),
        },
        "objects": objects,
    }


def _json_safe(value: Any, where: str) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, list):
        return [_json_safe(v, where + f"[{i}]") for i, v in enumerate(value)]
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if not isinstance(k, str):
                fail(f"{where}: non-string object key")
            out[k] = _json_safe(v, where + "." + k)
        return out
    fail(f"{where}: unsupported JSON value type {type(value).__name__}")
    raise AssertionError("unreachable")


def build_audio_metadata(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    cue_doc = inp.files["audio/cues.json"]
    check_keys(cue_doc, ("category", "assetCount", "assets"), "audio/cues.json")
    if cue_doc["category"] != "audio_cues":
        fail("audio/cues.json: unexpected category")
    cues = [
        _normalize_cue(c, f"audio/cues.json[{c.get('name', i)}]")
        for i, c in enumerate(cue_doc["assets"])
    ]
    cues.sort(key=lambda r: r["asset"])
    if len({c["asset"] for c in cues}) != len(cues):
        fail("audio cues: duplicate asset path")

    sc_doc = inp.files["audio/sound_cues.json"]
    sound_cues = [
        _normalize_sound_cue(a, f"audio/sound_cues.json[{a.get('name', i)}]")
        for i, a in enumerate(sc_doc["assets"])
    ]
    sound_cues.sort(key=lambda r: r["asset"])

    ss_doc = inp.files["audio/sound_system.json"]
    ss_assets = ss_doc["assets"]
    sound_system = []
    for i, a in enumerate(ss_assets):
        where = f"audio/sound_system.json[{a.get('name', i)}]"
        check_keys(
            a,
            ("asset", "className", "exportIndex", "name", "properties"),
            where,
            ("asset", "className", "name", "properties"),
        )
        props = _obj(a["properties"], where + ".properties")
        sound_system.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "name": a["name"],
                "className": a["className"],
                "exportIndex": a.get("exportIndex", 0),
                "properties": _json_safe(props, where + ".properties"),
            }
        )
    sound_system.sort(key=lambda r: r["asset"])

    categories = Counter(c["audioCategory"] for c in cues)
    formats = Counter(c["stream"]["format"] for c in cues)
    classes = Counter(s["className"] for s in sound_system)
    data = {
        "cues": cues,
        "soundCues": sound_cues,
        "soundSystem": sound_system,
        "cueCategoryHistogram": sorted_counter(categories),
        "streamFormatHistogram": sorted_counter(formats),
        "soundSystemClassHistogram": sorted_counter(classes),
    }
    counts = {
        "soundWaves": len(cues),
        "loopingCues": sum(1 for c in cues if c["properties"]["looping"]),
        "voiceCues": categories.get("Voice", 0),
        "seCues": categories.get("SE", 0),
        "bgmCues": categories.get("BGM", 0),
        "meCues": categories.get("ME", 0),
        "cuesWithTimecodeOffset": sum(
            1 for c in cues if c["properties"]["timecodeOffset"] is not None
        ),
        "cuesWithEnvelopePoints": sum(1 for c in cues if c["envelopePointCount"] is not None),
        "cuesWithMaxDistance": sum(
            1 for c in cues if c["properties"]["maxDistance"] is not None
        ),
        "cuesWithAttenuationSettings": sum(
            1 for c in cues if c["properties"]["attenuationSettings"] is not None
        ),
        "cuesWithSubObjects": sum(1 for c in cues if c["subObjects"]),
        "streamDataBytes": sum(c["stream"]["dataBytes"] for c in cues),
        "streamAudioDataBytes": sum(c["stream"]["audioDataBytes"] for c in cues),
        "streamChunks": sum(c["stream"]["chunks"] for c in cues),
        "soundCues": len(sound_cues),
        "soundCueObjects": sum(len(s["objects"]) for s in sound_cues),
        "soundSystemAssets": len(sound_system),
    }
    return data, counts


# ---------------------------------------------------------------------------
# UI metadata
# ---------------------------------------------------------------------------

STAFF_ROLL_TABLE_PROPS = ("asset", "className", "exportIndex", "name", "rowStruct", "rowCount", "rows")
STAFF_ROLL_ROW_KEYS = ("Left", "Center", "Right")
STAFF_ROLL_PROP_KEYS = (
    "Entries",
    "FontObject",
    "LineSpacing",
    "RowsTable",
    "HeadingStyle",
    "RoleStyle",
    "NameStyle",
    "CenterOverrides",
    "BlankRowHeight",
    "ScrollSpeed",
    "bAllowSkip",
    "EndHoldSeconds",
    "MaxConsecutiveBlankRows",
    "TargetDurationSeconds",
    "SkipButtonClass",
)


def _normalize_staff_roll_table(raw: Any, where: str) -> dict[str, Any]:
    obj = _obj(raw, where)
    check_keys(obj, STAFF_ROLL_TABLE_PROPS, where, STAFF_ROLL_TABLE_PROPS)
    if obj["className"] != "DataTable" or obj["rowStruct"] != "BCS_StaffRollRow":
        fail(f"{where}: unexpected table class/rowStruct")
    rows_in = obj["rows"]
    if not isinstance(rows_in, dict):
        fail(f"{where}.rows: expected object")
    row_count = _require_int(obj["rowCount"], where + ".rowCount")
    if row_count != len(rows_in):
        fail(f"{where}: rowCount {row_count} != rows length {len(rows_in)}")
    keys = sorted(rows_in, key=lambda k: int(k[1:]) if k.startswith("R") and k[1:].isdigit() else 10**9)
    expected_keys = [f"R{i:04d}" for i in range(1, len(rows_in) + 1)]
    if keys != expected_keys:
        fail(f"{where}.rows: keys are not contiguous R0001..R{len(rows_in):04d}")
    rows = []
    for key in keys:
        rp = f"{where}.rows[{key}]"
        row = _obj(rows_in[key], rp)
        check_keys(row, STAFF_ROLL_ROW_KEYS, rp, STAFF_ROLL_ROW_KEYS)
        normalized = {"key": key}
        for field, camel in (("Left", "left"), ("Center", "center"), ("Right", "right")):
            v = row[field]
            if not isinstance(v, str):
                fail(f"{rp}.{field}: expected string")
            normalized[camel] = v
        rows.append(normalized)
    return {
        "name": obj["name"],
        "asset": obj["asset"],
        "className": obj["className"],
        "exportIndex": obj.get("exportIndex", 0),
        "rowStruct": obj["rowStruct"],
        "rowCount": row_count,
        "rows": rows,
    }


def _staff_style(value: Any, where: str) -> dict[str, Any]:
    obj = _obj(value, where)
    check_keys(obj, ("FontSize",), where, ("FontSize",))
    return {"fontSize": _require_int(obj["FontSize"], where + ".FontSize")}


def _staff_override(value: Any, where: str) -> dict[str, Any]:
    obj = _obj(value, where)
    check_keys(
        obj,
        ("Text", "bUseImage", "Image", "ImageSize", "Style", "ExtraSpaceAbove", "ExtraSpaceBelow"),
        where,
        ("Text", "bUseImage", "Image", "ImageSize", "Style", "ExtraSpaceAbove", "ExtraSpaceBelow"),
    )
    text = norm_str(obj["Text"], where + ".Text")
    if text is None:
        fail(f"{where}.Text: expected string")
    image_size = _obj(obj["ImageSize"], where + ".ImageSize")
    check_keys(image_size, ("X", "Y"), where + ".ImageSize", ("X", "Y"))
    style = _obj(obj["Style"], where + ".Style")
    check_keys(
        style,
        ("FontSize", "Color", "Typeface", "LetterSpacing"),
        where + ".Style",
        ("FontSize", "Color", "Typeface", "LetterSpacing"),
    )
    color = _obj(style["Color"], where + ".Style.Color")
    check_keys(color, ("R", "G", "B", "A", "Hex"), where + ".Style.Color", ("R", "G", "B", "A", "Hex"))
    letter_spacing = style["LetterSpacing"]
    if isinstance(letter_spacing, bool) or not isinstance(letter_spacing, int):
        fail(f"{where}.Style.LetterSpacing: expected integer")
    return {
        "text": text,
        "useImage": norm_bool(obj["bUseImage"], where + ".bUseImage"),
        "image": norm_asset(obj["Image"], where + ".Image"),
        "imageSize": {
            "x": _require_number(image_size["X"], where + ".ImageSize.X"),
            "y": _require_number(image_size["Y"], where + ".ImageSize.Y"),
        },
        "style": {
            "fontSize": _require_int(style["FontSize"], where + ".Style.FontSize"),
            "color": {
                "r": _require_number(color["R"], where + ".Style.Color.R"),
                "g": _require_number(color["G"], where + ".Style.Color.G"),
                "b": _require_number(color["B"], where + ".Style.Color.B"),
                "a": _require_number(color["A"], where + ".Style.Color.A"),
                "hex": norm_str(color["Hex"], where + ".Style.Color.Hex"),
            },
            "typeface": norm_str(style["Typeface"], where + ".Style.Typeface"),
            "letterSpacing": letter_spacing,
        },
        "extraSpaceAbove": _require_number(obj["ExtraSpaceAbove"], where + ".ExtraSpaceAbove"),
        "extraSpaceBelow": _require_number(obj["ExtraSpaceBelow"], where + ".ExtraSpaceBelow"),
    }


def build_ui_metadata(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    # Staff roll DataTables.
    staff_tables = []
    for rel in ("data/tables/DT_StaffRoll.json", "data/tables/DT_StaffRoll_Ending.json"):
        staff_tables.append(_normalize_staff_roll_table(inp.files[rel], rel))
    staff_tables.sort(key=lambda t: t["asset"])
    staff_table_assets = {t["asset"] for t in staff_tables}

    # Staff rolls.
    staff_doc = inp.files["ui/staff_rolls.json"]
    staff_rolls = []
    for i, a in enumerate(staff_doc["assets"]):
        where = f"ui/staff_rolls.json[{a.get('name', i)}]"
        check_keys(
            a,
            ("asset", "className", "exportIndex", "name", "properties"),
            where,
            ("asset", "className", "name", "properties"),
        )
        if a["className"] != "BCS_StaffRollDataAsset":
            fail(f"{where}: unexpected className {a['className']!r}")
        props = _obj(a["properties"], where + ".properties")
        check_keys(
            props,
            STAFF_ROLL_PROP_KEYS,
            where + ".properties",
            (
                "Entries",
                "FontObject",
                "LineSpacing",
                "RowsTable",
                "HeadingStyle",
                "RoleStyle",
                "NameStyle",
                "CenterOverrides",
                "BlankRowHeight",
                "ScrollSpeed",
            ),
        )
        raw_entries = props["Entries"]
        if not isinstance(raw_entries, list):
            fail(f"{where}.properties.Entries: expected list")
        entries = []
        for j, e in enumerate(raw_entries):
            ep = f"{where}.properties.Entries[{j}]"
            eo = _obj(e, ep)
            check_keys(eo, ("Type", "Text"), ep, ("Type", "Text"))
            etype = norm_str(eo["Type"], ep + ".Type")
            if not etype:
                fail(f"{ep}.Type: expected non-empty string")
            entries.append({"type": etype, "text": norm_text(eo["Text"], ep + ".Text")})
        raw_overrides = props["CenterOverrides"]
        if not isinstance(raw_overrides, list):
            fail(f"{where}.properties.CenterOverrides: expected list")
        overrides = [
            _staff_override(o, f"{where}.properties.CenterOverrides[{j}]")
            for j, o in enumerate(raw_overrides)
        ]
        rows_table = _require_asset(props["RowsTable"], where + ".properties.RowsTable")
        if rows_table not in staff_table_assets:
            fail(f"{where}.RowsTable: unresolved staff roll table {rows_table}")
        skip_class = None
        if props.get("SkipButtonClass") is not None:
            skip_class = norm_full_ref(
                props["SkipButtonClass"], where + ".properties.SkipButtonClass", nullable=False
            )
        allow_skip = None
        if "bAllowSkip" in props:
            allow_skip = norm_bool(props["bAllowSkip"], where + ".properties.bAllowSkip")
        staff_rolls.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": a["className"],
                "exportIndex": a.get("exportIndex", 0),
                "entries": entries,
                "fontObject": _require_asset(
                    props["FontObject"], where + ".properties.FontObject"
                ),
                "rowsTable": rows_table,
                "lineSpacing": _require_number(
                    props["LineSpacing"], where + ".properties.LineSpacing"
                ),
                "blankRowHeight": _require_number(
                    props["BlankRowHeight"], where + ".properties.BlankRowHeight"
                ),
                "scrollSpeed": _require_number(
                    props["ScrollSpeed"], where + ".properties.ScrollSpeed"
                ),
                "headingStyle": _staff_style(
                    props["HeadingStyle"], where + ".properties.HeadingStyle"
                ),
                "roleStyle": _staff_style(props["RoleStyle"], where + ".properties.RoleStyle"),
                "nameStyle": _staff_style(props["NameStyle"], where + ".properties.NameStyle"),
                "centerOverrides": overrides,
                "allowSkip": allow_skip,
                "holdSeconds": norm_number(
                    props.get("EndHoldSeconds"), where + ".properties.EndHoldSeconds"
                ),
                "maxConsecutiveBlankRows": norm_int(
                    props.get("MaxConsecutiveBlankRows"),
                    where + ".properties.MaxConsecutiveBlankRows",
                ),
                "targetDurationSeconds": norm_number(
                    props.get("TargetDurationSeconds"), where + ".properties.TargetDurationSeconds"
                ),
                "skipButtonClass": skip_class,
            }
        )
    staff_rolls.sort(key=lambda r: r["asset"])

    # Comic movies.
    comic_doc = inp.files["ui/comic_movies.json"]
    comic_movies = []
    for i, a in enumerate(comic_doc["assets"]):
        where = f"ui/comic_movies.json[{a.get('name', i)}]"
        check_keys(
            a,
            ("asset", "className", "exportIndex", "name", "properties"),
            where,
            ("asset", "className", "name", "properties"),
        )
        if a["className"] != "BCS_FamAnimationDataAsset":
            fail(f"{where}: unexpected className {a['className']!r}")
        props = _obj(a["properties"], where + ".properties")
        check_keys(props, ("FamAnimationData",), where + ".properties", ("FamAnimationData",))
        mode, anim_data = _normalize_animation_data(
            props["FamAnimationData"], where + ".properties.FamAnimationData"
        )
        if mode != "movie":
            fail(f"{where}: comic movie is not media-backed ({mode})")
        comic_movies.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": a["className"],
                "exportIndex": a.get("exportIndex", 0),
                "data": anim_data,
            }
        )
    comic_movies.sort(key=lambda r: r["asset"])
    comic_assets = {c["asset"] for c in comic_movies}

    # UI asset index (inventory-level rows).
    idx_doc = inp.files["ui/ui_asset_index.json"]
    ui_index = []
    for i, row in enumerate(idx_doc["assets"]):
        where = f"ui/ui_asset_index.json[{i}]"
        obj = _obj(row, where)
        check_keys(
            obj,
            ("asset", "rootClass", "exports", "rootProperties", "decoded", "warningCount"),
            where,
            ("asset", "rootClass", "exports", "rootProperties", "decoded", "warningCount"),
        )
        asset = norm_str(obj["asset"], where + ".asset")
        root_class = norm_str(obj["rootClass"], where + ".rootClass")
        if not asset or not root_class:
            fail(f"{where}: missing asset/rootClass")
        decoded = norm_bool(obj["decoded"], where + ".decoded")
        if decoded is None:
            fail(f"{where}.decoded: expected boolean")
        exports = _require_int(obj["exports"], where + ".exports")
        root_props = _require_int(obj["rootProperties"], where + ".rootProperties")
        warning_count = _require_int(obj["warningCount"], where + ".warningCount")
        ui_index.append(
            {
                "asset": asset,
                "rootClass": root_class,
                "exports": exports,
                "rootProperties": root_props,
                "decoded": decoded,
                "warningCount": warning_count,
            }
        )
    ui_index.sort(key=lambda r: r["asset"])
    if len({r["asset"] for r in ui_index}) != len(ui_index):
        fail("ui_asset_index: duplicate asset path")
    ui_assets = {r["asset"] for r in ui_index}
    overlap = sorted(comic_assets & ui_assets)
    root_classes = Counter(r["rootClass"] for r in ui_index)

    data = {
        "uiAssetIndex": ui_index,
        "uiAssetRootClassHistogram": sorted_counter(root_classes),
        "uiAssetIndexComicMovieOverlap": overlap,
        "comicMovies": comic_movies,
        "staffRollTables": staff_tables,
        "staffRolls": staff_rolls,
    }
    counts = {
        "uiAssetIndexRows": len(ui_index),
        "uiAssetIndexDecoded": sum(1 for r in ui_index if r["decoded"]),
        "uiAssetIndexUndecoded": sum(1 for r in ui_index if not r["decoded"]),
        "uiAssetIndexWarnings": sum(r["warningCount"] for r in ui_index),
        "uiAssetIndexComicMovieOverlap": len(overlap),
        "comicMovies": len(comic_movies),
        "staffRollTables": len(staff_tables),
        "staffRollRows": sum(t["rowCount"] for t in staff_tables),
        "staffRolls": len(staff_rolls),
        "staffRollEntries": sum(len(s["entries"]) for s in staff_rolls),
        "staffRollCenterOverrides": sum(len(s["centerOverrides"]) for s in staff_rolls),
    }
    return data, counts
