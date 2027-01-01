#!/usr/bin/env python3
"""fix10 helper agent-51: independent C++ <-> Python save codec differential fuzz.

Builds a deterministic corpus of valid, mutated, truncated and boundary GVAS/INI
inputs, runs the C++ codec probe (owner snapshot or baseline) on every case and
compares accept/reject + re-serialized bytes against the committed Python codec
(tools/gameplay/bcs_save_codec.py).

Inputs: committed fixture/vector .sav/.ini files plus the four live original
captures in --live-dir (materialize them with fix10_agent51_extract_live.py).
The live INI is also the seed for the INI mutation cases.

Usage:
  python tools/rev/fix10_agent51_differential_fuzz.py \
      --probe work/fix10_agent51/probe_owner/codec_probe.exe \
      --out work/fix10_agent51/differential_owner.json \
      --label owner-snapshot --live-dir work/fix10_agent51/live \
      --cases-dir work/fix10_agent51/cases
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import pathlib
import random
import shutil
import struct
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_WORK = REPO.parent / "work" / "fix10_agent51"
DEFAULT_LIVE_DIR = DEFAULT_WORK / "live"
LIVE_DIR = DEFAULT_LIVE_DIR
sys.path.insert(0, str(REPO / "tools" / "gameplay"))
import bcs_save_codec as codec  # noqa: E402

FNV_OFFSET = 14695981039346656037
FNV_PRIME = 1099511628211
MASK64 = (1 << 64) - 1

MODE_SCHEMA = {
    "gd_strict": "BCS_SaveGame",
    "gd_tolerant": "BCS_SaveGame",
    "sys_strict": "BCS_SystemSaveGame",
    "sys_tolerant": "BCS_SystemSaveGame",
    "set_strict": "BCS_GameUserSettings",
    "set_tolerant": "BCS_GameUserSettings",
}
MODE_CLASS = {k: "/Script/Bacchus." + v for k, v in MODE_SCHEMA.items()}
CODE_MAP = {
    "Ok": "OK",
    "InvalidEnvelope": "INVALID_ENVELOPE",
    "UnsupportedVersion": "UNSUPPORTED_VERSION",
    "ParseError": "PARSE_ERROR",
    "KindMismatch": "KIND_MISMATCH",
    "ValidationFailed": "VALIDATION_FAILED",
    "NotFound": "NOT_FOUND",
    "IoError": "IO_ERROR",
}


def fnv1a64(data: bytes) -> int:
    h = FNV_OFFSET
    for b in data:
        h ^= b
        h = (h * FNV_PRIME) & MASK64
    return h


def py_expect(mode: str, data: bytes) -> dict:
    try:
        if mode in ("gvas_strict", "gvas_tolerant"):
            policy = codec.DEFAULT_POLICY if mode.endswith("strict") else codec.ORIGINAL_TOLERANT_POLICY
            doc = codec.parse_gvas(data, policy)
            out = codec.serialize_gvas(doc)
            return {
                "status": "OK", "code": "OK", "len": len(out), "fnv": f"{fnv1a64(out):016x}",
                "props": str(len(doc.properties)), "cls": doc.header.class_name.text,
            }
        if mode in MODE_CLASS:
            policy = codec.DEFAULT_POLICY if mode.endswith("strict") else codec.ORIGINAL_TOLERANT_POLICY
            expected = MODE_CLASS[mode]
            # Match C++ load order: parse container, then class-name check, then
            # typed field/SaveDataVersion validation.
            doc = codec.parse_gvas(data, policy)
            if doc.header.class_name.text != expected:
                raise codec.CodecError(
                    "KIND_MISMATCH",
                    f"class {doc.header.class_name.text!r} is not {expected!r}",
                )
            tf = codec.load_typed(data, policy)
            expected_schema = MODE_SCHEMA[mode]
            if tf.schema_name != expected_schema:
                raise codec.CodecError(
                    "KIND_MISMATCH", f"class {tf.class_name!r} is {tf.schema_name}, expected {expected_schema}"
                )
            out = codec.save_typed(tf)
            return {
                "status": "OK", "code": "OK", "len": len(out), "fnv": f"{fnv1a64(out):016x}",
                "props": "", "cls": tf.schema_name,
            }
        if mode == "ini_parse":
            doc = codec.IniDocument.parse(data)
            out = doc.serialize()
            return {
                "status": "OK", "code": "OK", "len": len(out), "fnv": f"{fnv1a64(out):016x}",
                "props": str(len(doc.section_names())), "cls": "",
            }
        if mode == "ini_apply":
            doc = codec.IniDocument.parse(data)
            values, unknown = codec.settings_from_ini(doc)
            codec.apply_settings_to_ini(doc, values)
            out = doc.serialize()
            return {
                "status": "OK", "code": "OK", "len": len(out), "fnv": f"{fnv1a64(out):016x}",
                "props": str(len(unknown)), "cls": "",
            }
    except codec.CodecError as exc:
        return {"status": "ERR", "code": exc.code, "detail": exc.message, "len": 0, "fnv": "0" * 16,
                "props": "", "cls": ""}
    except Exception as exc:  # noqa: BLE001
        return {"status": "PY-EXCEPTION", "code": type(exc).__name__, "detail": str(exc), "len": 0,
                "fnv": "0" * 16, "props": "", "cls": ""}
    raise ValueError(mode)


def read_fmt_offset(data: bytes) -> int:
    branch_len = struct.unpack_from("<i", data, 26)[0]
    return 30 + branch_len


def parse_layout(data: bytes) -> dict:
    fmt_off = read_fmt_offset(data)
    count = struct.unpack_from("<i", data, fmt_off + 4)[0]
    table_end = fmt_off + 8 + count * 20
    class_len = struct.unpack_from("<i", data, table_end)[0]
    class_start = table_end + 4
    if class_len > 0:
        class_end = class_start + class_len
    else:
        class_end = class_start + (-class_len * 2)
    return {
        "fmt_off": fmt_off, "count_off": fmt_off + 4, "table_end": table_end,
        "class_len_off": table_end, "class_start": class_start, "class_end": class_end,
        "leading_byte_off": class_end,
    }


def patch_i32(data: bytes, off: int, value: int) -> bytes:
    b = bytearray(data)
    struct.pack_into("<i", b, off, value)
    return bytes(b)


def find_sdv_value_offsets(data: bytes, expected: int) -> list[int]:
    needle = b"SaveDataVersion\x00"
    out = []
    start = 0
    while True:
        i = data.find(needle, start)
        if i < 0:
            break
        start = i + 1
        pos = i + len(needle)
        if data[pos:pos + 4] != struct.pack("<i", len(b"IntProperty\x00")):
            continue
        pos += 4
        if data[pos:pos + len(b"IntProperty\x00")] != b"IntProperty\x00":
            continue
        pos += len(b"IntProperty\x00")
        child_count, size = struct.unpack_from("<ii", data, pos)
        pos += 8
        tag = data[pos]
        pos += 1
        if child_count == 0 and size == 4:
            val = struct.unpack_from("<i", data, pos)[0]
            if val == expected:
                out.append(pos)
    return out


def build_corpus(cases_dir: pathlib.Path) -> list[dict]:
    if cases_dir.exists():
        shutil.rmtree(cases_dir)
    cases_dir.mkdir(parents=True)
    bases: list[dict] = []
    seen_hashes: dict[str, str] = {}

    def add_base(name: str, data: bytes, kind: str, source: str) -> None:
        h = hashlib.sha256(data).hexdigest()
        if h in seen_hashes:
            return
        seen_hashes[h] = name
        bases.append({"name": name, "data": data, "kind": kind, "source": source, "sha256": h})

    for sub, label in ((REPO / "src" / "save" / "tests" / "fixtures", "fixture"),
                       (REPO / "tests" / "gameplay" / "save_vectors", "vector")):
        if not sub.exists():
            continue
        for p in sorted(sub.iterdir()):
            if p.suffix.lower() in (".sav", ".ini"):
                add_base(f"{label}_{p.name}", p.read_bytes(), p.suffix.lower()[1:], str(p))
    live_dir = LIVE_DIR
    if not live_dir.is_dir():
        raise SystemExit(
            f"live capture dir not found: {live_dir}\n"
            "Pass --live-dir or extract the four captures with "
            "fix10_agent51_extract_live.py (see tools/rev/fix10_agent51_README.md)."
        )
    for p in sorted(live_dir.iterdir()):
        if p.suffix.lower() in (".sav", ".ini"):
            add_base(f"live_{p.name}", p.read_bytes(), p.suffix.lower()[1:], f"a43 evidence live capture {p.name}")

    raw_cases: list[tuple[str, str, bytes]] = []  # (case_id, family, data)

    def add(case_id: str, family: str, data: bytes):
        raw_cases.append((case_id, family, data))

    sav_bases = [b for b in bases if b["kind"] == "sav"]
    ini_bases = [b for b in bases if b["kind"] == "ini"]

    # 1. Valid base files as-is.
    for b in bases:
        add(f"base_{b['name']}", "base_valid", b["data"])

    # 2. Header field mutations on default + file_version4 + live GameData + live SystemData.
    header_bases = [b for b in sav_bases if b["name"] in (
        "vector_bcs_savegame_default.sav", "fixture_bcs_savegame_default.sav",
        "vector_bcs_savegame_file_version4.sav", "live_GameData_live.sav",
        "live_SystemData.sav", "vector_bcs_system_culture.sav",
    )]
    if not header_bases:
        header_bases = sav_bases[:3]
    for b in header_bases:
        d = b["data"]
        lay = parse_layout(d)
        tag = b["name"].split("_")[0] + "_" + b["name"].split("_")[1]
        def mut(label: str, nd: bytes):
            add(f"hdr_{b['name']}__{label}", "header", nd)
        for v in (-2, -1, 0, 1, 2, 3, 4, 5, 10, 64, 65, 100, 100000, 0x7FFFFFFF, -0x80000000):
            mut(f"file_version_{v}", patch_i32(d, 4, v))
        for field, off in (("ue4", 8), ("ue5", 12)):
            for v in (-1, 0, 1, 521, 522, 523, 1017, 1018, 1019, 0x7FFFFFFF):
                mut(f"{field}_{v}", patch_i32(d, off, v))
        for field, off, fmt in (("major", 16, "<H"), ("minor", 18, "<H"), ("patch", 20, "<H"),
                                ("changelist", 22, "<I")):
            for v in (0, 1, 65535 if fmt == "<H" else 0xFFFFFFFF):
                bb = bytearray(d)
                struct.pack_into(fmt, bb, off, v)
                mut(f"engine_{field}_{v}", bytes(bb))
        for v in (0, 1, 18, 19, 20, 100, -1, -19, 0x7FFFFFFF, -0x80000000):
            bb = bytearray(d)
            struct.pack_into("<i", bb, 26, v)
            if v > 0 and 30 + v <= len(d):
                # keep branch payload bytes from original where possible
                mut(f"branch_len_{v}", bytes(bb))
            else:
                mut(f"branch_len_{v}_raw", bytes(bb))
        for v in (-1, 0, 1, 2, 3, 4, 255):
            bb = bytearray(d)
            struct.pack_into("<i", bb, lay["fmt_off"], v)
            mut(f"custom_fmt_{v}", bytes(bb))
        for v in (-1, 0, 1, 82, 83, 84, 100, 4095, 4096, 4097, 0x7FFFFFFF):
            bb = bytearray(d)
            struct.pack_into("<i", bb, lay["count_off"], v)
            mut(f"custom_count_{v}", bytes(bb))
        for v in (0, 1, -1, -2, -5, 1000, 0x7FFFFFFF, -0x80000000):
            bb = bytearray(d)
            struct.pack_into("<i", bb, lay["class_len_off"], v)
            mut(f"class_len_{v}", bytes(bb))
        # class payload replacements keeping same length variant
        class_bytes = d[lay["class_start"]:lay["class_end"]]
        for repl_name, repl in (
            ("same_len_unknown", b"/Script/Bacchus.BCS_" + b"X" * max(0, len(class_bytes) - 19 - 1) + b"\x00" if len(class_bytes) > 20 else b"X" * len(class_bytes)),
            ("all_A", b"A" * len(class_bytes)),
            ("zeroes", b"\x00" * len(class_bytes)),
        ):
            if len(repl) == len(class_bytes):
                mut(f"class_{repl_name}", d[:lay["class_start"]] + repl + d[lay["class_end"]:])
        for v in (0, 1, 2, 0xFF):
            bb = bytearray(d)
            if lay["leading_byte_off"] < len(d):
                bb[lay["leading_byte_off"]] = v
                mut(f"leading_byte_{v}", bytes(bb))
        # trailer mutations
        if len(d) >= 4:
            for label, tr in (("trailer_ffffffff", b"\xff\xff\xff\xff"), ("trailer_gvas", b"GVAS"),
                              ("trailer_00000001", b"\x00\x00\x00\x01")):
                mut(label, d[:-4] + tr)
            mut("append_1", d + b"\x00")
            mut("append_4", d + b"\x00\x00\x00\x00")
            mut("append_GVAS", d + b"GVAS")

    # 3. SaveDataVersion value mutations (raw patch of the IntProperty value).
    sdv_name_keys = ("bcs_savegame_future_data_version.sav", "GameData_live.sav",
                     "GameData_live_run2.sav", "bcs_savegame_default.sav", "bcs_savegame_v3.sav")
    sdv_bases = [b for b in sav_bases
                 if any(b["name"].endswith(k) for k in sdv_name_keys)]
    for b in sdv_bases:
        if "future" in b["name"]:
            expected = 4
        elif "live" in b["name"]:
            expected = 19
        else:
            expected = 0
        offs = find_sdv_value_offsets(b["data"], expected)
        if not offs:
            # bcs_savegame_default.sav omits SaveDataVersion (default 0), so
            # there is no raw value to patch; record instead of warning.
            print(f"INFO: no explicit SaveDataVersion value in {b['name']} (expected {expected}); skipped sdv mutation")
            continue
        for v in (-2, -1, 0, 1, 2, 3, 4, 5, 18, 19, 20, 100, 0x7FFFFFFF, -0x80000000):
            add(f"sdv_{b['name']}__{v}", "save_data_version", patch_i32(b["data"], offs[0], v))

    # 4. Truncations.
    trunc_bases = [b for b in sav_bases if b["name"] in (
        "vector_bcs_savegame_default.sav", "vector_bcs_savegame_scalars.sav",
        "vector_bcs_savegame_search_state.sav", "vector_bcs_savegame_unknown_field.sav",
        "vector_bcs_savegame_map_int_int.sav", "vector_bcs_savegame_soul_array.sav",
        "live_GameData_live.sav", "live_SystemData.sav",
    )]
    for b in trunc_bases:
        d = b["data"]
        n = len(d)
        lengths = {0, 1, 2, 3, 4, 7, 8, 12, 15, 16, 20, 25, 26, 29, 30, 31, 40, 60, 100, 200,
                   n // 2, n - 64, n - 32, n - 16, n - 8, n - 5, n - 4, n - 3, n - 2, n - 1, n}
        rng = random.Random(1000 + len(b["name"]))
        lengths.update(rng.randrange(1, n) for _ in range(12))
        for i, L in enumerate(sorted(x for x in lengths if 0 <= x <= n)):
            add(f"trunc_{b['name']}__{i:02d}_len{L}", "truncate", d[:L])

    # 5. Single-byte flips (XOR 0xFF) across key regions and random offsets.
    flip_bases = [b for b in sav_bases if b["name"] in (
        "vector_bcs_savegame_default.sav", "vector_bcs_savegame_scalars.sav",
        "vector_bcs_savegame_unknown_field.sav", "live_GameData_live.sav",
        "live_SystemData.sav",
    )]
    for b in flip_bases:
        d = b["data"]
        n = len(d)
        offsets = set()
        # every offset in the first 220 bytes (header + first props) and last 40 bytes
        offsets.update(range(0, min(n, 220)))
        offsets.update(range(max(0, n - 40), n))
        rng = random.Random(2000 + len(b["name"]))
        offsets.update(rng.randrange(0, n) for _ in range(120))
        for off in sorted(offsets):
            bb = bytearray(d)
            bb[off] ^= 0xFF
            add(f"flip_{b['name']}__off{off}", "byte_flip", bytes(bb))

    # 6. Random multi-byte mutations / insertions / deletions.
    rng = random.Random(424242)
    rand_bases = [b for b in sav_bases if b["name"] in (
        "vector_bcs_savegame_default.sav", "vector_bcs_savegame_scalars.sav",
        "live_GameData_live.sav", "vector_bcs_savegame_search_state.sav",
    )]
    for b in rand_bases:
        d = b["data"]
        n = len(d)
        for i in range(60):
            bb = bytearray(d)
            for _ in range(rng.randint(1, 6)):
                bb[rng.randrange(0, n)] ^= 1 << rng.randrange(0, 8)
            add(f"randflip_{b['name']}__{i:02d}", "random", bytes(bb))
        for i in range(15):
            pos = rng.randrange(0, n)
            bb = bytearray(d)
            del bb[pos:pos + rng.randint(1, 12)]
            add(f"randdel_{b['name']}__{i:02d}", "random", bytes(bb))
        for i in range(15):
            pos = rng.randrange(0, n)
            bb = bytearray(d)
            bb[pos:pos] = bytes(rng.randrange(0, 256) for _ in range(rng.randint(1, 8)))
            add(f"randins_{b['name']}__{i:02d}", "random", bytes(bb))

    # 7. INI corpus.
    for b in ini_bases:
        add(f"ini_base_{b['name']}", "ini_base", b["data"])
    live_ini = next((b["data"] for b in ini_bases if b["name"] == "live_GameUserSettings.ini"), b"")
    full_ini = next((b["data"] for b in ini_bases if b["name"] == "vector_p12_settings_full.ini"), live_ini)
    ini_seed = live_ini or full_ini
    ini_cases: list[tuple[str, bytes]] = []
    if ini_seed:
        text = ini_seed.decode("utf-8")
        ini_cases += [
            ("empty", b""),
            ("only_lf", b"\n"),
            ("no_final_eol", text.rstrip("\r\n").encode("utf-8")),
            ("lf_only", text.replace("\r\n", "\n").encode("utf-8")),
            ("cr_only", text.replace("\r\n", "\r").encode("utf-8")),
            ("mixed_eol", text.replace("\r\n", "\n", 3).encode("utf-8")),
            ("bom", b"\xef\xbb\xbf" + ini_seed),
            ("invalid_utf8", ini_seed + b"\xff\xfe\n"),
            ("trailing_blank", ini_seed + b"\r\n\r\n"),
            ("trailing_spaces", ini_seed + b"   \r\n"),
            ("malformed_line", ini_seed + b"this line has no equals sign\r\n"),
            ("empty_key", ini_seed + b"=value\r\n"),
            ("space_key", ini_seed + b"   =value\r\n"),
            ("empty_section", ini_seed + b"[]\r\n"),
            ("unclosed_section", ini_seed + b"[Oops\r\n"),
            ("section_trailing_space", ini_seed + b"[ Spaced ]\r\n"),
            ("value_with_equals", ini_seed + b"Key=Value=More\r\n"),
            ("key_with_space", ini_seed + b"Key With Space=1\r\n"),
            ("utf8_value", ini_seed + "键=值\r\n".encode("utf-8")),
            ("utf8_section", ini_seed + "[секция]\r\nkey=1\r\n".encode("utf-8")),
            ("comment_hash", ini_seed + b"# hash comment\r\n"),
            ("comment_semicolon_ws", ini_seed + b"   ; indented comment\r\n"),
            ("dup_key", ini_seed + b"TextSpeedType=EBCS_TextSpeedType_Fast\r\n"),
            ("dup_section", ini_seed + b"[/Script/Bacchus.BCS_GameUserSettings]\r\nSoundVolumeMaster=50\r\n"),
            ("gvas_only_keys", ini_seed + b"DialogueTextSpeedScale=1.5\r\nbDialogueIgnoreUserTextSpeed=True\r\n"),
            ("bcs_bad_int", ini_seed.replace(b"SoundVolumeMaster=100", b"SoundVolumeMaster=abc")),
            ("bcs_int_overflow", ini_seed.replace(b"SoundVolumeMaster=100", b"SoundVolumeMaster=99999999999")),
            ("bcs_bad_bool", ini_seed.replace(b"bSpecialScreenEffect=True", b"bSpecialScreenEffect=yes")),
            ("bcs_bool_lower", ini_seed.replace(b"bSpecialScreenEffect=True", b"bSpecialScreenEffect=true")),
            ("bcs_bad_enum", ini_seed.replace(b"TextSpeedType=EBCS_TextSpeedType_Normal", b"TextSpeedType=EBCS_TextSpeedType_MAX")),
            ("bcs_enum_bare", ini_seed.replace(b"TextSpeedType=EBCS_TextSpeedType_Normal", b"TextSpeedType=Fast")),
            ("bcs_enum_scope", ini_seed.replace(b"TextSpeedType=EBCS_TextSpeedType_Normal", b"TextSpeedType=EBCS_TextSpeedType::Normal")),
            ("bcs_bad_intpoint", ini_seed.replace(b"BorderlessRenderResolution=(X=960,Y=720)", b"BorderlessRenderResolution=(X=960, Y=720)")),
            ("bcs_intpoint_spaces", ini_seed.replace(b"BorderlessRenderResolution=(X=960,Y=720)", b"BorderlessRenderResolution=( X=960 , Y=720 )")),
            ("bcs_empty_name", ini_seed.replace(b"MoveKeyPreset=WASD", b"MoveKeyPreset=")),
            ("bcs_float_nan", ini_seed + b"DialogueTextSpeedScale=nan\r\n"),
            ("bcs_float_inf", ini_seed + b"DialogueTextSpeedScale=inf\r\n"),
            ("bcs_float_ok", ini_seed + b"DialogueTextSpeedScale=1.25\r\n"),
            ("no_bcs_section", "\r\n".join(l for l in text.split("\r\n") if not l.startswith("[/Script/Bacchus.BCS_GameUserSettings]") and not l.startswith("TextSpeedType")).encode()),
            ("only_scalability", b"[ScalabilityGroups]\r\nsg.ResolutionQuality=50\r\n"),
            ("eof_no_eol_section_only", b"[/Script/Bacchus.BCS_GameUserSettings]"),
            ("leading_blank_lines", b"\r\n\r\n" + ini_seed),
            ("nul_byte", ini_seed + b"key=va\x00lue\r\n"),
            ("vertical_tab", ini_seed + b"key=1\x0bnext=2\r\n"),
            ("formfeed", ini_seed + b"key=1\x0cnext=2\r\n"),
            ("long_value", ini_seed + b"LongKey=" + b"A" * 5000 + b"\r\n"),
        ]
    for name, data in ini_cases:
        add(f"ini_{name}", "ini_mutation", data)

    # Materialize cases on disk.
    manifest_files = []
    for i, (case_id, family, data) in enumerate(raw_cases):
        safe = f"{i:05d}.bin"
        p = cases_dir / safe
        p.write_bytes(data)
        manifest_files.append({"index": i, "id": case_id, "family": family, "path": str(p),
                               "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                               "data": data})
    return manifest_files


def modes_for(case: dict) -> list[str]:
    cid = case["id"]
    family = case["family"]
    data = case["data"]
    if cid.startswith("ini_") or ("live_GameUserSettings.ini" in cid and not cid.startswith(("hdr_", "trunc_", "flip_", "rand", "sdv_"))):
        return ["ini_parse", "ini_apply"]
    if family == "base_valid":
        if cid.endswith(".ini"):
            return ["ini_parse", "ini_apply"]
        # determine class from generic tolerant parse
        cls = None
        try:
            doc = codec.parse_gvas(data, codec.ORIGINAL_TOLERANT_POLICY)
            cls = doc.header.class_name.text
        except Exception:  # noqa: BLE001
            pass
        modes = ["gvas_strict", "gvas_tolerant"]
        if cls == codec.CLASS_SAVEGAME:
            modes += ["gd_strict", "gd_tolerant"]
        elif cls == codec.CLASS_SYSTEM_SAVEGAME:
            modes += ["sys_strict", "sys_tolerant"]
        elif cls == codec.CLASS_GAME_USER_SETTINGS:
            modes += ["set_strict", "set_tolerant"]
        return modes
    if family == "save_data_version" and cid.startswith("sdv_"):
        # Only run the typed loader matching the base class.
        if "SystemData" in cid:
            return ["gvas_strict", "gvas_tolerant", "sys_strict", "sys_tolerant"]
        if "bcs_savegame" in cid or "GameData" in cid:
            return ["gvas_strict", "gvas_tolerant", "gd_strict", "gd_tolerant"]
    return ["gvas_strict", "gvas_tolerant"]


def run_probe(manifest_tsv: pathlib.Path, probe_exe: pathlib.Path, total: int) -> dict[int, dict]:
    """Runs probe with crash/hang resume; returns results by manifest index."""
    results: dict[int, dict] = {}
    # Probe emits the manifest id column (e.g. c00000); map it back to index.
    id_to_idx: dict[str, int] = {}
    with manifest_tsv.open("r", encoding="utf-8") as mf:
        for i, mline in enumerate(mf):
            id_to_idx[mline.split("\t", 1)[0]] = i
    start = 0
    crashes = []
    while start < total:
        cmd = [str(probe_exe), str(manifest_tsv), str(start)]
        t0 = time.time()
        timed_out = False
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=60)
            out = proc.stdout
            rc = proc.returncode
        except subprocess.TimeoutExpired as exc:
            out = exc.stdout
            if isinstance(out, bytes):
                out = out.decode("utf-8", "replace")
            out = out or ""
            rc = -999
            timed_out = True
        elapsed = time.time() - t0
        lines = [l for l in out.splitlines() if l.strip()]
        last_idx = start - 1
        for line in lines:
            parts = line.split("\t")
            if len(parts) < 9:
                continue
            idx = id_to_idx.get(parts[0])
            if idx is None:
                continue
            results[idx] = {
                "line": line, "status": parts[2], "code": parts[3], "len": int(parts[4]),
                "fnv": parts[5], "props": parts[6], "cls": parts[7], "detail": parts[8],
            }
            last_idx = max(last_idx, idx)
        if last_idx >= total - 1:
            break
        # probe stopped early: record crash/hang for the next case index
        nxt = last_idx + 1
        if not lines and start == 0 and rc == 0:
            break
        kind = "HANG" if timed_out else f"CRASH(rc={rc})"
        crashes.append({"index": nxt, "kind": kind, "elapsed_s": round(elapsed, 3)})
        results[nxt] = {"line": "", "status": kind, "code": "PROCESS_DIED", "len": 0,
                        "fnv": "0" * 16, "props": "", "cls": "", "detail": kind}
        start = nxt + 1
    return results, crashes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="owner-snapshot")
    ap.add_argument("--cases-dir", default=str(DEFAULT_WORK / "cases"))
    ap.add_argument("--live-dir", default=str(DEFAULT_LIVE_DIR))
    ap.add_argument("--max-report", type=int, default=80)
    args = ap.parse_args()

    global LIVE_DIR
    LIVE_DIR = pathlib.Path(args.live_dir)
    cases_dir = pathlib.Path(args.cases_dir)
    t0 = time.time()
    cases = build_corpus(cases_dir)
    print(f"corpus: {len(cases)} files built in {time.time() - t0:.2f}s")

    entries = []  # (manifest_line_index, case, mode)
    manifest_tsv = cases_dir / "manifest.tsv"
    with manifest_tsv.open("w", encoding="utf-8", newline="\n") as f:
        for ci, case in enumerate(cases):
            for mode in modes_for(case):
                mid = f"c{len(entries):05d}"
                f.write(f"{mid}\t{mode}\t{case['path']}\n")
                entries.append({"mid": mid, "case_index": ci, "mode": mode})
    print(f"manifest: {len(entries)} (case,mode) pairs")
    probe_exe = pathlib.Path(args.probe)
    results, crashes = run_probe(manifest_tsv, probe_exe, len(entries))
    print(f"probe finished in {time.time() - t0:.2f}s; results={len(results)} crashes={len(crashes)}")

    stats: dict[str, dict[str, int]] = {}
    mismatches = []
    code_diffs = []
    crashes_report = []
    for e in entries:
        idx = int(e["mid"][1:])
        case = cases[e["case_index"]]
        mode = e["mode"]
        cpp = results.get(idx)
        py = py_expect(mode, case["data"])
        st = stats.setdefault(mode, {"total": 0, "agree_ok": 0, "agree_err": 0,
                                     "status_mismatch": 0, "bytes_mismatch": 0,
                                     "code_diff": 0, "py_exception": 0})
        st["total"] += 1
        if cpp is None:
            cpp = {"status": "MISSING", "code": "MISSING", "len": 0, "fnv": "", "props": "",
                   "cls": "", "detail": ""}
        if cpp["status"] in ("HANG",) or str(cpp["status"]).startswith("CRASH"):
            st["status_mismatch"] += 1
            crashes_report.append({"id": case["id"], "case_index": e["case_index"], "mode": mode,
                                   "kind": cpp["status"], "sha256": case["sha256"],
                                   "bytes": case["bytes"]})
            continue
        if py["status"] == "PY-EXCEPTION":
            st["py_exception"] += 1
        py_ok = py["status"] == "OK"
        cpp_ok = cpp["status"] == "OK"
        if py_ok != cpp_ok:
            st["status_mismatch"] += 1
            if len(mismatches) < 2000:
                mismatches.append({
                    "id": case["id"], "case_index": e["case_index"], "mode": mode,
                    "family": case["family"], "bytes": case["bytes"], "sha256": case["sha256"],
                    "cpp": {k: cpp.get(k) for k in ("status", "code", "len", "fnv", "props", "cls", "detail")},
                    "py": py,
                })
            continue
        if py_ok:
            cpp_code = CODE_MAP.get(cpp["code"], cpp["code"])
            if cpp_code != py["code"]:
                st["code_diff"] += 1
                if len(code_diffs) < 500:
                    code_diffs.append({"id": case["id"], "mode": mode, "cpp_code": cpp["code"],
                                       "py_code": py["code"], "detail": cpp.get("detail", "")})
            bytes_ok = (cpp["len"] == py["len"] and cpp["fnv"] == py["fnv"])
            if not bytes_ok:
                st["bytes_mismatch"] += 1
                if len(mismatches) < 2000:
                    mismatches.append({
                        "id": case["id"], "case_index": e["case_index"], "mode": mode,
                        "family": case["family"], "bytes": case["bytes"], "sha256": case["sha256"],
                        "kind": "BYTES", "cpp": cpp, "py": py,
                    })
            else:
                st["agree_ok"] += 1
        else:
            st["agree_err"] += 1
            cpp_code = CODE_MAP.get(cpp["code"], cpp["code"])
            if cpp_code != py["code"]:
                st["code_diff"] += 1
                if len(code_diffs) < 500:
                    code_diffs.append({"id": case["id"], "mode": mode, "cpp_code": cpp["code"],
                                       "py_code": py["code"], "cpp_detail": cpp.get("detail", ""),
                                       "py_detail": py.get("detail", "")})
            else:
                st.setdefault("err_code_same", 0)
                st["err_code_same"] += 1

    summary = {
        "label": args.label,
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "probe": str(probe_exe),
        "probe_sha256": hashlib.sha256(probe_exe.read_bytes()).hexdigest(),
        "corpus_files": len(cases),
        "manifest_cases": len(entries),
        "elapsed_seconds": round(time.time() - t0, 2),
        "stats_by_mode": stats,
        "totals": {
            "status_mismatch": sum(v["status_mismatch"] for v in stats.values()),
            "bytes_mismatch": sum(v["bytes_mismatch"] for v in stats.values()),
            "code_diff": sum(v["code_diff"] for v in stats.values()),
            "agree_ok": sum(v["agree_ok"] for v in stats.values()),
            "agree_err": sum(v["agree_err"] for v in stats.values()),
            "crashes": len(crashes),
        },
        "crashes": crashes,
        "status_or_bytes_mismatches": mismatches[:args.max_report],
        "mismatch_total": len(mismatches),
        "code_diffs": code_diffs[:args.max_report],
        "code_diff_total": sum(v["code_diff"] for v in stats.values()),
    }
    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    cases_meta_path = out_path.with_name(out_path.stem + "_cases.json")
    cases_meta_path.write_text(
        json.dumps([{k: v for k, v in c.items() if k != "data"} for c in cases], indent=1),
        encoding="utf-8",
    )
    print(json.dumps({"totals": summary["totals"], "stats_by_mode": stats}, indent=1))
    for m in mismatches[:args.max_report]:
        print("MISMATCH", m["id"], m["mode"], "cpp=", m["cpp"].get("status"),
              m["cpp"].get("code"), m["cpp"].get("len"), m["cpp"].get("detail", "")[:80],
              "| py=", m["py"].get("status"), m["py"].get("code"), m["py"].get("len"),
              m["py"].get("detail", "")[:80])
    for c in crashes_report[:20]:
        print("CRASH/HANG", c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
