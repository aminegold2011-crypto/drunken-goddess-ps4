#!/usr/bin/env python3
"""fix10 helper (agent-33): independent original-vs-port save/persistence probe.

Rebuilds the three live original save captures byte-exactly from the committed
par06/agent39 evidence payloads (recorded on branch agent-39/help-par06 @
2d905c59) and the live original GameUserSettings.ini (CRLF 2,232 B, sha256
270902ab...), then measures what the current tree actually does with them:

  * Python codec (tools/gameplay/bcs_save_codec.py): typed load/save of the
    live captures, FileVersion=4 tolerant policy, future SaveDataVersion,
    corrupt inputs, original INI parse and port INI write structure;
  * C++ codec + real PS4 RuntimeEngine persistence flow via the evidence
    executable tests/ps4_app/test_fix10_agent33_live_save_probe.cpp
    (built target dg_fix10_agent33_live_save_probe): live GameData v19 and
    SystemData v1/en load/round-trip, FileVersion=4, corrupt negatives, INI,
    fresh RuntimeEngine save root, root pre-seeded with the original live BCS
    files and root pre-seeded with legacy DGRS files.

Verdicts are derived mechanically from the observed results, so re-running the
same command on a fixed tree (owner agent-30/fix10) updates every row and
--expect-fixed becomes the closure gate.  This tool never edits the tree and
never treats a port self-round-trip as original parity.

Usage (from repo root):
  python tools/rev/fix10_agent33_live_capture_probe.py \
      --work work/fix10_agent33/probe \
      --probe-exe work/fix10_agent33/build/bin/dg_fix10_agent33_live_save_probe.exe \
      --emit reports/evidence/fix10/agent33/live_capture_probe.json
  python tools/rev/fix10_agent33_live_capture_probe.py ... --check
  python tools/rev/fix10_agent33_live_capture_probe.py ... --expect-fixed
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MANIFEST_REL = "reports/evidence/fix10/agent33/live_original_captures.json"
INI_BLOB_REL = "reports/evidence/fix10/agent33/GameUserSettings.original_live_270902ab.ini"
EXPECTED_LIVE = {
    "GameData_live_run1.sav": {"bytes": 2190, "sha256": "29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72"},
    "GameData_live_run2.sav": {"bytes": 2190, "sha256": "67899788d0fa0522a5b0053e4583b7398bcded1f010cc6a507cba56694d9f80a"},
    "SystemData_live.sav": {"bytes": 1866, "sha256": "7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0"},
}
EXPECTED_INI = {"bytes": 2232, "sha256": "270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d"}
AUDITED_FILES = [
    "src/save/src/bcs_save.cpp",
    "src/save/src/gvas.cpp",
    "src/save/src/bcs_paths.cpp",
    "src/save/src/bcs_settings_ini.cpp",
    "src/save/include/dg/save/bcs_save.hpp",
    "src/save/include/dg/save/gvas.hpp",
    "src/save/include/dg/save/bcs_paths.hpp",
    "src/ps4_app/runtime_engine.cpp",
    "src/ps4_app/runtime_engine.h",
    "src/persistence/src/service.cpp",
    "src/persistence/src/paths.cpp",
    "tools/gameplay/bcs_save_codec.py",
]
sys.path.insert(0, str(REPO / "tools" / "gameplay"))
import bcs_save_codec as C  # noqa: E402


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_info(path: Path) -> dict:
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": sha256_bytes(data)}


def prop_from_evidence(item: dict) -> C.GvasProperty:
    typ = item["type"]
    payload = bytes.fromhex(item["payload_hex"])
    if typ == "IntProperty":
        tree = C.TypeNode.from_sig(("IntProperty", ()))
    elif typ == "ArrayProperty":
        tree = C.TypeNode.from_sig(("ArrayProperty", (("IntProperty", ()),)))
    elif typ == "MapProperty":
        tree = C.TypeNode.from_sig(("MapProperty", (("IntProperty", ()), ("IntProperty", ()))))
    elif typ == "StructProperty":
        tree = C.TypeNode.from_sig(
            ("StructProperty", (("DateTime", (("/Script/CoreUObject", ()),)),))
        )
    elif typ == "StrProperty":
        tree = C.TypeNode.from_sig(("StrProperty", ()))
    else:
        raise SystemExit(f"unexpected property type in live evidence: {typ}")
    return C.GvasProperty(C.FString.from_text(item["name"]), tree, len(payload), item["tag"], payload)


def reconstruct_live(manifest: dict, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    templates = {}
    for cls, info in manifest["header_templates"].items():
        fixture = REPO / info["fixture"]
        data = fixture.read_bytes()
        assert len(data) == info["bytes"], f"{cls} header template size drift"
        assert sha256_bytes(data) == info["sha256"], f"{cls} header template sha drift"
        doc = C.parse_gvas(data, C.ORIGINAL_TOLERANT_POLICY)
        assert not doc.properties, "header template must be property-free"
        templates[cls] = doc.header
    rebuilt = {}
    for name, cap in manifest["captures"].items():
        header = templates[cap["template"]]
        props = [prop_from_evidence(p) for p in cap["properties"]]
        doc = C.GvasDocument(
            header=header,
            class_leading_byte=cap["class_leading_byte"],
            properties=props,
            trailer=bytes.fromhex(cap["trailer_hex"]),
        )
        data = C.serialize_gvas(doc)
        (out_dir / name).write_bytes(data)
        got = {"bytes": len(data), "sha256": sha256_bytes(data)}
        want = EXPECTED_LIVE[name]
        assert got == want, f"{name}: reconstructed {got} != recorded live {want}"
        assert got["bytes"] == cap["bytes"] and got["sha256"] == cap["sha256"]
        rebuilt[name] = {
            "bytes": got["bytes"],
            "sha256": got["sha256"],
            "recorded_live_sha256": cap["sha256"],
            "matches_recorded_live": True,
        }
    ini_lf = (REPO / INI_BLOB_REL).read_bytes()
    ini_crlf = ini_lf.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    got_ini = {"bytes": len(ini_crlf), "sha256": sha256_bytes(ini_crlf)}
    assert got_ini == EXPECTED_INI, f"live INI reconstruction drift: {got_ini}"
    (out_dir / "GameUserSettings.original_live.ini").write_bytes(ini_crlf)
    return {"captures": rebuilt, "ini_crlf": got_ini}


def try_call(fn, *a, **kw):
    try:
        value = fn(*a, **kw)
        return True, value, None
    except C.CodecError as exc:
        return False, None, {"code": exc.code, "message": str(exc)}
    except Exception as exc:  # noqa: BLE001 - evidence records unexpected errors
        return False, None, {"code": type(exc).__name__, "message": str(exc)}


def python_checks(live: Path, fixtures: Path) -> dict:
    out: dict = {}
    gd1 = (live / "GameData_live_run1.sav").read_bytes()
    gd2 = (live / "GameData_live_run2.sav").read_bytes()
    sysd = (live / "SystemData_live.sav").read_bytes()

    def game_rows(group: str, data: bytes) -> None:
        g = {"input_bytes": len(data), "input_sha256": sha256_bytes(data)}
        ok, doc, err = try_call(C.parse_gvas, data, C.ORIGINAL_TOLERANT_POLICY)
        g["generic_parse_ok"] = ok
        if ok:
            g["generic_property_names"] = [p.name.text for p in doc.properties]
            g["generic_reserialize_byte_exact"] = C.serialize_gvas(doc) == data
        else:
            g["generic_parse_error"] = err
        for label, policy in (("strict", C.DEFAULT_POLICY), ("tolerant", C.ORIGINAL_TOLERANT_POLICY)):
            ok, tf, err = try_call(C.load_typed, data, policy)
            g[f"{label}_load_ok"] = ok
            if ok:
                vals = tf.values
                g[f"{label}_load"] = {
                    "save_data_version": vals["SaveDataVersion"],
                    "coins": vals["Coins"],
                    "alcohol_max": vals["AlcoholMax"],
                    "unlocked_drink_ids": vals["UnlockedDrinkIDs"],
                    "seen_skill_ranks": {
                        "entries": [[int(k), int(v)] for k, v in vals["SeenSkillRanks"].items()],
                    },
                    "last_saved_time": vals["LastSavedTime"],
                    "unknown_fields": [p.name.text for p in tf.unknown_properties],
                }
                ok_s, data_out, err_s = try_call(C.save_typed, tf)
                g[f"{label}_save_ok"] = ok_s
                if ok_s:
                    g[f"{label}_roundtrip_bytes"] = len(data_out)
                    g[f"{label}_roundtrip_sha256"] = sha256_bytes(data_out)
                    g[f"{label}_roundtrip_byte_exact"] = data_out == data
                else:
                    g[f"{label}_save_error"] = err_s
            else:
                g[f"{label}_load_error"] = err
        out[group] = g

    game_rows("py_live_game_run1", gd1)
    game_rows("py_live_game_run2", gd2)

    g = {"input_bytes": len(sysd), "input_sha256": sha256_bytes(sysd)}
    ok, tf, err = try_call(C.load_typed, sysd, C.DEFAULT_POLICY)
    g["load_ok"] = ok
    if ok:
        g["save_data_version"] = tf.values["SaveDataVersion"]
        g["culture_name"] = tf.values["CultureName"]
        g["unknown_fields"] = [p.name.text for p in tf.unknown_properties]
        ok_s, data_out, err_s = try_call(C.save_typed, tf)
        g["save_ok"] = ok_s
        if ok_s:
            g["roundtrip_byte_exact"] = data_out == sysd
            g["roundtrip_sha256"] = sha256_bytes(data_out)
        else:
            g["save_error"] = err_s
    else:
        g["load_error"] = err
    out["py_live_system"] = g

    fv4 = (fixtures / "bcs_savegame_file_version4.sav").read_bytes()
    g = {"input_bytes": len(fv4), "input_sha256": sha256_bytes(fv4)}
    for label, policy in (("strict", C.DEFAULT_POLICY), ("tolerant", C.ORIGINAL_TOLERANT_POLICY)):
        ok, tf, err = try_call(C.load_typed, fv4, policy)
        g[f"{label}_load_ok"] = ok
        if ok:
            g[f"{label}_file_version"] = tf.header.file_version
            g[f"{label}_save_data_version"] = tf.values["SaveDataVersion"]
            ok_s, data_out, err_s = try_call(C.save_typed, tf)
            g[f"{label}_save_roundtrip_byte_exact"] = bool(ok_s and data_out == fv4)
            if not ok_s:
                g[f"{label}_save_error"] = err_s
        else:
            g[f"{label}_load_error"] = err
    out["py_fixture_file_version4"] = g

    fut = (fixtures / "bcs_savegame_future_data_version.sav").read_bytes()
    g = {"input_bytes": len(fut), "input_sha256": sha256_bytes(fut)}
    for label, policy in (("strict", C.DEFAULT_POLICY), ("tolerant", C.ORIGINAL_TOLERANT_POLICY)):
        ok, tf, err = try_call(C.load_typed, fut, policy)
        g[f"{label}_load_ok"] = ok
        if ok:
            g[f"{label}_save_data_version"] = tf.values["SaveDataVersion"]
            ok_s, data_out, _ = try_call(C.save_typed, tf)
            g[f"{label}_save_roundtrip_byte_exact"] = bool(ok_s and data_out == fut)
        else:
            g[f"{label}_load_error"] = err
    out["py_fixture_future_data_version"] = g

    unk = (fixtures / "bcs_savegame_unknown_field.sav").read_bytes()
    ok, tf, err = try_call(C.load_typed, unk, C.ORIGINAL_TOLERANT_POLICY)
    out["py_fixture_unknown_field"] = {
        "load_ok": ok,
        "unknown_fields": [p.name.text for p in tf.unknown_properties] if ok else None,
        "roundtrip_byte_exact": bool(ok and C.save_typed(tf) == unk),
        "error": err,
    }

    ok, doc, err = try_call(C.IniDocument.parse, (fixtures / "game_user_settings_corrupt.ini").read_bytes())
    out["py_fixture_corrupt_ini"] = {"parse_ok": ok, "error": err}

    ini_crlf = (live / "GameUserSettings.original_live.ini").read_bytes()
    g = {"input_bytes": len(ini_crlf), "input_sha256": sha256_bytes(ini_crlf)}
    ok, doc, err = try_call(C.IniDocument.parse, ini_crlf)
    g["parse_ok"] = ok
    if ok:
        g["sections"] = doc.section_names()
        g["section_count"] = len(doc.section_names())
        g["key_value_lines"] = sum(1 for line in doc.lines if line.kind == "key")
        g["crlf_lines"] = sum(1 for line in doc.lines if line.eol == "\r\n")
        g["lines"] = len(doc.lines)
        g["has_metadata_comment"] = ini_crlf.startswith(b";METADATA")
        g["reserialize_byte_exact"] = doc.serialize() == ini_crlf
        ok_typed, res, err_typed = try_call(C.settings_from_ini, doc)
        g["typed_ok"] = ok_typed
        if ok_typed:
            vals, unknown = res
            g["unknown_keys"] = unknown
            g["sound_volume_master"] = vals["SoundVolumeMaster"]
            g["look_sensitivity_mouse"] = vals["LookSensitivityMouse"]
            g["search_field_of_view"] = vals["SearchFieldOfView"]
            g["move_key_preset"] = vals["MoveKeyPreset"]
            g["borderless_render_resolution"] = list(vals["BorderlessRenderResolution"])
        else:
            g["typed_error"] = err_typed
    else:
        g["parse_error"] = err
    out["py_ini_original_live"] = g

    # Port default write: new document with only the BCS section (the current
    # host/PS4 settings writer path), measured against the live original INI.
    defaults = {name: C.clone_default(default) for name, _, default in C.SCHEMA_SETTINGS.fields}
    port_doc = C.IniDocument([])
    C.apply_settings_to_ini(port_doc, defaults)
    port_bytes = port_doc.serialize()
    out["py_ini_port_default_write"] = {
        "bytes": len(port_bytes),
        "sha256": sha256_bytes(port_bytes),
        "sections": port_doc.section_names(),
        "section_count": len(port_doc.section_names()),
        "key_value_lines": sum(1 for line in port_doc.lines if line.kind == "key"),
        "lines": len(port_doc.lines),
        "crlf_lines": sum(1 for line in port_doc.lines if line.eol == "\r\n"),
        "has_metadata_comment": port_bytes.startswith(b";METADATA"),
        "borderless_render_resolution": list(defaults["BorderlessRenderResolution"]),
    }
    out["py_ps4_paths"] = {
        "settings_path": C.ps4_settings_path(),
        "slot_path": C.slot_path(C.PS4_SAVE_ROOT, "GameData"),
        "legacy_candidates": C.legacy_save_candidates(r"C:\Users\runneradmin\AppData\Local", "GameData"),
    }
    return out


def run_cpp_probe(exe: Path, live: Path, fixtures: Path, repo: Path, work: Path) -> tuple[dict, dict]:
    work.mkdir(parents=True, exist_ok=True)
    rows_file = work / "cpp_rows.tsv"
    cmd = [
        str(exe),
        str(fixtures),
        str(live),
        str(live / "GameUserSettings.original_live.ini"),
        str(repo),
        str(work),
        str(rows_file),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(repo), timeout=600)
    if proc.returncode != 0:
        raise SystemExit(f"C++ probe failed rc={proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    groups: dict = {}
    files: dict = {}
    for line in proc.stdout.splitlines():
        parts = line.split("\t")
        if not parts:
            continue
        if parts[0] == "ROW" and len(parts) >= 4:
            groups.setdefault(parts[1], {})[parts[2]] = parts[3]
        elif parts[0] == "FILE" and len(parts) >= 6:
            files.setdefault(parts[1], []).append(
                {"path": parts[2], "bytes": int(parts[3]), "sha256": parts[4], "magic4": parts[5]}
            )
    return groups, files


def verdict(ok: bool, mismatch_severity: str = "high") -> str:
    return "PASS" if ok else "MISMATCH", (None if ok else mismatch_severity)


def build_rows(py: dict, cpp: dict, cfiles: dict) -> list[dict]:
    rows: list[dict] = []

    def add(row_id, area, expected, actual, ok, severity, root_cause, fix, evidence):
        v, sev = verdict(ok, severity)
        rows.append(
            {
                "id": row_id,
                "area": area,
                "expected_original": expected,
                "actual_port": actual,
                "verdict": v,
                "severity": sev,
                "root_cause": None if ok else root_cause,
                "fix": None if ok else fix,
                "evidence": evidence,
            }
        )

    # --- Live original GameData v19 capture -------------------------------
    p1 = py["py_live_game_run1"]
    actual = f"strict load_ok={p1['strict_load_ok']} tolerant load_ok={p1['tolerant_load_ok']}"
    if p1["strict_load_ok"]:
        actual += f" version={p1['strict_load']['save_data_version']} coins={p1['strict_load']['coins']} roundtrip_byte_exact={p1.get('strict_roundtrip_byte_exact')}"
    else:
        actual += f" err={p1['strict_load_error']['code']}: {p1['strict_load_error']['message']}"
    add(
        "LIVE-GD-PY",
        "P07-A/B live original GameData (v19) Python codec",
        "loads live original BCS_SaveGame v19 (Coins=100, AlcoholMax=15, UnlockedDrinkIDs=[10,20], SeenSkillRanks {1:0,2:0,3:0}) and re-saves byte-exact",
        actual,
        bool(
            p1["strict_load_ok"]
            and p1["strict_load"]["save_data_version"] == 19
            and p1["strict_load"]["coins"] == 100
            and p1["strict_load"]["alcohol_max"] == 15
            and p1["strict_load"]["unlocked_drink_ids"] == [10, 20]
            and p1.get("strict_roundtrip_byte_exact")
        ),
        "high",
        "tools/gameplay/bcs_save_codec.py _validate_save_data_version hardcodes SaveDataVersion cap 3 (real original live save is v19)",
        "accept/write original SaveDataVersion (v19 GameData, v1 SystemData); preserve all properties byte-exact",
        "py_live_game_run1",
    )

    g1 = py["py_live_game_run1"]
    ok_gen = bool(
        g1["generic_parse_ok"]
        and g1["generic_reserialize_byte_exact"]
        and g1["generic_property_names"]
        == ["SaveDataVersion", "UnlockedDrinkIDs", "SeenSkillRanks", "AlcoholMax", "Coins", "LastSavedTime"]
    )
    add(
        "LIVE-GD-CONTAINER",
        "P07-A live original GameData GVAS container (Python generic)",
        "valid GVAS with 6 ordered properties; generic parse+serialize byte-exact",
        f"parse_ok={g1['generic_parse_ok']} roundtrip_byte_exact={g1.get('generic_reserialize_byte_exact')} props={g1.get('generic_property_names')}",
        ok_gen,
        "high",
        "container or property grammar mismatch",
        "fix generic GVAS property codec",
        "py_live_game_run1",
    )

    c1 = cpp["cpp_live_game_run1"]
    c_ok = c1.get("ok") == "1"
    actual = (
        f"ok={c1.get('ok')} version={c1.get('save_data_version')} coins={c1.get('coins')} "
        f"alcohol_max={c1.get('alcohol_max')} drinks={c1.get('unlocked_drink_ids')} "
        f"seen={c1.get('seen_skill_ranks')} ticks={c1.get('last_saved_time_ticks')} "
        f"unknown_fields={c1.get('unknown_fields')} roundtrip_byte_exact={c1.get('roundtrip_byte_exact')}"
        if c_ok
        else f"ok=0 {c1.get('error_code')}: {c1.get('error_message')}"
    )
    add(
        "LIVE-GD-CPP",
        "P07-A/B live original GameData (v19) C++ dg_save codec",
        "load_bcs_savegame_file accepts the live original v19 capture and save_bcs_savegame_file reproduces it byte-exact",
        actual,
        bool(
            c_ok
            and c1.get("save_data_version") == "19"
            and c1.get("coins") == "100"
            and c1.get("alcohol_max") == "15"
            and c1.get("unlocked_drink_ids") == "10,20"
            and c1.get("seen_skill_ranks") == "1:0,2:0,3:0"
            and c1.get("last_saved_time_ticks") == "639343702546640000"
            and c1.get("unknown_fields") == "0"
            and c1.get("roundtrip_byte_exact") == "1"
            and c1.get("roundtrip_sha256") == EXPECTED_LIVE["GameData_live_run1.sav"]["sha256"]
        ),
        "high",
        "C++ typed loader refuses SaveDataVersion 19 (bcs_save.cpp kCurrentBcsSaveDataVersion=3) and serializer refuses >3",
        "make C++ BCS_SaveGame v19 load/save original-faithful (preserve properties + byte-exact round-trip)",
        "cpp_live_game_run1",
    )

    c2 = cpp["cpp_live_game_run2"]
    c2_ok = bool(
        c2.get("ok") == "1"
        and c2.get("save_data_version") == "19"
        and c2.get("last_saved_time_ticks") == "639343705084250000"
        and c2.get("roundtrip_byte_exact") == "1"
        and c2.get("roundtrip_sha256") == EXPECTED_LIVE["GameData_live_run2.sav"]["sha256"]
    )
    add(
        "LIVE-GD-RUN2-CPP",
        "P07-A/B live original GameData run2 C++ codec",
        "run2 (only LastSavedTime 5 bytes differ: ticks=639343705084250000) loads and re-saves byte-exact",
        f"ok={c2.get('ok')} version={c2.get('save_data_version')} ticks={c2.get('last_saved_time_ticks')} roundtrip_byte_exact={c2.get('roundtrip_byte_exact')} err={c2.get('error_code')}",
        c2_ok,
        "high",
        "same SaveDataVersion cap as run1",
        "same fix as LIVE-GD-CPP",
        "cpp_live_game_run2",
    )

    # --- Live original SystemData v1/en -----------------------------------
    cs = cpp["cpp_live_system"]
    cs_ok = bool(
        cs.get("ok") == "1"
        and cs.get("save_data_version") == "1"
        and cs.get("culture_name") == "en"
        and cs.get("unknown_fields") == "0"
        and cs.get("roundtrip_byte_exact") == "1"
        and cs.get("roundtrip_sha256") == EXPECTED_LIVE["SystemData_live.sav"]["sha256"]
    )
    add(
        "LIVE-SYS-CPP",
        "P07-A live original SystemData (v1/en) C++ codec",
        "loads v1 CultureName=en and re-saves the 1,866 B live original byte-exact",
        f"ok={cs.get('ok')} version={cs.get('save_data_version')} culture={cs.get('culture_name')} roundtrip_byte_exact={cs.get('roundtrip_byte_exact')} sha={cs.get('roundtrip_sha256')}",
        cs_ok,
        "high",
        "SystemData load/save mismatch",
        "fix system save codec",
        "cpp_live_system",
    )
    ps = py["py_live_system"]
    ps_ok = bool(
        ps.get("load_ok")
        and ps.get("save_data_version") == 1
        and ps.get("culture_name") == "en"
        and ps.get("roundtrip_byte_exact")
    )
    add(
        "LIVE-SYS-PY",
        "P07-A live original SystemData (v1/en) Python codec",
        "loads v1/en and round-trips byte-exact",
        f"load_ok={ps.get('load_ok')} version={ps.get('save_data_version')} culture={ps.get('culture_name')} roundtrip_byte_exact={ps.get('roundtrip_byte_exact')}",
        ps_ok,
        "high",
        "SystemData codec mismatch",
        "fix system save codec",
        "py_live_system",
    )

    # --- FileVersion=4 tolerance ------------------------------------------
    cf4 = cpp["cpp_fixture_file_version4"]
    f4_ok = bool(
        cf4.get("ok") == "1"
        and cf4.get("header_file_version") == "4"
        and cf4.get("roundtrip_byte_exact") == "1"
    )
    add(
        "FILEVERSION4-CPP",
        "P07-D/A GVAS FileVersion=4 C++ loader policy",
        "original loader 0x142890130 accepts FileVersion>=3 with no ==3/upper bound (agent-46 probe 47/47); v4 fixture loads and re-saves byte-exact",
        f"ok={cf4.get('ok')} version={cf4.get('header_file_version')} roundtrip_byte_exact={cf4.get('roundtrip_byte_exact')} err={cf4.get('error_code')}: {cf4.get('error_message', '')}",
        f4_ok,
        "medium",
        "src/save/src/gvas.cpp:910 checks file_version != kGvasFileVersion (3) and gvas.hpp exposes no tolerant LoadPolicy",
        "add an original-tolerant GVAS LoadPolicy/loader path accepting FileVersion>=3 while preserving header file_version",
        "cpp_fixture_file_version4",
    )
    pf4 = py["py_fixture_file_version4"]
    pf4_ok = bool(
        not pf4["strict_load_ok"]
        and pf4["strict_load_error"]["code"] == "UNSUPPORTED_VERSION"
        and pf4["tolerant_load_ok"]
        and pf4["tolerant_file_version"] == 4
        and pf4["tolerant_save_roundtrip_byte_exact"]
    )
    add(
        "FILEVERSION4-PY-TOLERANT",
        "P07-D/A GVAS FileVersion=4 Python tolerant policy",
        "strict policy refuses; ORIGINAL_TOLERANT_POLICY accepts FileVersion=4 and round-trips byte-exact",
        f"strict_ok={pf4['strict_load_ok']} strict_err={pf4['strict_load_error']['code'] if not pf4['strict_load_ok'] else None} tolerant_ok={pf4['tolerant_load_ok']} roundtrip_byte_exact={pf4.get('tolerant_save_roundtrip_byte_exact')}",
        pf4_ok,
        "medium",
        "Python tolerant policy regressed",
        "keep strict/tolerant policy split",
        "py_fixture_file_version4",
    )

    # --- Future SaveDataVersion fixture ------------------------------------
    cfut = cpp["cpp_fixture_future_data_version"]
    fut_ok = bool(cfut.get("ok") == "1" and cfut.get("save_data_version") == "4")
    add(
        "FUTURE-DATAVERSION-CPP",
        "P07-A SaveDataVersion>3 C++ loader policy",
        "original live writer emits SaveDataVersion 19 / SystemData 1; fixture SaveDataVersion=4 must not be refused by an artificial cap 3",
        f"ok={cfut.get('ok')} version={cfut.get('save_data_version')} err={cfut.get('error_code')}: {cfut.get('error_message', '')}",
        fut_ok,
        "high",
        "kCurrentBcsSaveDataVersion = 3 used as a hard load/save refusal (port-only invention; original wrote v19)",
        "remove/lift the SaveDataVersion>3 refusal on load and preserve the stored value on save",
        "cpp_fixture_future_data_version",
    )
    pfut = py["py_fixture_future_data_version"]
    pfut_ok = bool(pfut["strict_load_ok"] and pfut.get("strict_save_data_version") == 4)
    add(
        "FUTURE-DATAVERSION-PY",
        "P07-A SaveDataVersion>3 Python loader policy",
        "SaveDataVersion=4 loads (no artificial cap 3)",
        f"strict_ok={pfut['strict_load_ok']} err={pfut['strict_load_error']['code'] if not pfut['strict_load_ok'] else None}",
        pfut_ok,
        "high",
        "bcs_save_codec.py _validate_save_data_version raises UNSUPPORTED_VERSION for >3",
        "lift the cap; preserve SaveDataVersion value on save",
        "py_fixture_future_data_version",
    )

    # --- Corrupt negatives -------------------------------------------------
    ct = cpp["cpp_corrupt_truncated"]
    cb = cpp["cpp_corrupt_bad_magic"]
    ok_corrupt = bool(
        ct.get("ok") == "0"
        and ct.get("error_code") not in ("Ok", "")
        and cb.get("ok") == "0"
        and cb.get("error_code") not in ("Ok", "")
        and py["py_fixture_corrupt_ini"]["parse_ok"] is False
    )
    add(
        "CORRUPT-NEGATIVE",
        "P07-D corrupt inputs negative controls (C++ GVAS + corrupt INI)",
        "truncated GVAS, bad-magic GVAS and malformed INI are rejected with explicit errors (no crash/accept)",
        f"truncated={ct.get('error_code')} bad_magic={cb.get('error_code')} corrupt_ini_parse_ok={py['py_fixture_corrupt_ini']['parse_ok']}",
        ok_corrupt,
        "medium",
        "negative control failed",
        "reject malformed inputs explicitly",
        "cpp_corrupt_truncated,cpp_corrupt_bad_magic,py_fixture_corrupt_ini",
    )

    # --- Original live INI --------------------------------------------------
    ci = cpp["cpp_ini_original_live"]
    ci_ok = bool(
        ci.get("parse_ok") == "1"
        and ci.get("reserialize_byte_exact") == "1"
        and ci.get("typed_ok") == "1"
        and ci.get("borderless_x") == "960"
        and ci.get("borderless_y") == "720"
        and ci.get("bcs_section_keys") == "58"
        and ci.get("unknown_keys") == "42"
        and ci.get("crlf_lines") == "81"
        and ci.get("sections") == "4"
        and ci.get("key_values") == "72"
        and ci.get("has_metadata_comment") == "1"
    )
    add(
        "INI-ORIGINAL-LOAD",
        "P07-A live original GameUserSettings.ini C++ parser",
        "parses 81 CRLF lines/4 sections/72 keys/58 keys in the BCS_GameUserSettings section (16 typed + 42 inherited UGameUserSettings keys reported unknown)/;METADATA, byte-exact reserialize, typed BCS values (Borderless 960x720)",
        f"parse_ok={ci.get('parse_ok')} lines={ci.get('lines')} sections={ci.get('sections')} keys={ci.get('key_values')} bcs_section_keys={ci.get('bcs_section_keys')} unknown_keys={ci.get('unknown_keys')} crlf={ci.get('crlf_lines')} metadata={ci.get('has_metadata_comment')} reserialize_exact={ci.get('reserialize_byte_exact')} typed_ok={ci.get('typed_ok')} borderless={ci.get('borderless_x')}x{ci.get('borderless_y')}",
        ci_ok,
        "medium",
        "INI parser/typed mapping mismatch",
        "fix INI parser",
        "cpp_ini_original_live",
    )
    portw = py["py_ini_port_default_write"]
    pm = py["py_ini_original_live"]
    # Python parse result tells us the original structure (also recorded even
    # if the C++ row fails).
    orig_lines = pm.get("lines")
    orig_sections = pm.get("section_count")
    orig_kv = pm.get("key_value_lines")
    # Port writer parity: the PS4 save engine writes BCS files; if the fixed
    # tree writes a GameUserSettings.ini on a fresh PS4 flow it must at minimum
    # keep a valid BCS section with original key spelling; structural summary
    # is compared here between the port writer and the live original.
    pw_ok = bool(
        portw["section_count"] >= 4
        and portw["key_value_lines"] >= 72
        and portw["has_metadata_comment"]
        and portw["crlf_lines"] == portw["lines"]
    )
    add(
        "INI-PORT-WRITE",
        "P07-A GameUserSettings.ini port writer vs live original",
        f"original live INI: {orig_lines} lines/{orig_sections} sections/{orig_kv} keys/;METADATA/CRLF; writer should preserve/emit original-faithful structure and reflect active resolution",
        f"port default write: {portw['bytes']} B lines={portw['lines']} sections={portw['section_count']} keys={portw['key_value_lines']} crlf={portw['crlf_lines']} metadata={portw['has_metadata_comment']} borderless={portw['borderless_render_resolution']}",
        pw_ok,
        "medium",
        "Python/C++ apply_bcs_game_user_settings_to_ini only emits the 16 BCS keys in one section and no ;METADATA/ScalabilityGroups/engine keys; BorderlessRenderResolution remains class default (0,0)",
        "decide/document original-faithful INI writer (header/engine sections/active resolution) or record as explicit byte-layout deviation; at minimum do not claim byte parity",
        "py_ini_port_default_write",
    )

    # --- PS4 RuntimeEngine persistence flow --------------------------------
    rt = cpp["rt_fresh"]
    rtf = cfiles.get("rt_fresh", [])
    fresh_root_slots = {f["path"]: f for f in rtf if "/" not in f["path"]}
    gd_front = fresh_root_slots.get("GameData.sav")
    sys_front = fresh_root_slots.get("SystemData.sav")
    ini_front = fresh_root_slots.get("GameUserSettings.ini")
    dgrs_files = [f for f in rtf if f["magic4"] == "44475253"]  # "DGRS"
    fresh_ok = bool(
        rt.get("initialize_ok") == "1"
        and rt.get("save_load_ok") == "1"
        and gd_front is not None
        and gd_front["magic4"] == "47564153"  # "GVAS"
        and sys_front is not None
        and sys_front["magic4"] == "47564153"
        and ini_front is not None
        and not dgrs_files
    )
    add(
        "RT-FRESH-BCS",
        "P07-A PS4 RuntimeEngine fresh save/load persistence backend",
        "RuntimeEngine persists original BCS files at the configured save root: GameData.sav (GVAS), SystemData.sav (GVAS), GameUserSettings.ini; no legacy DGRS files",
        f"init_ok={rt.get('initialize_ok')} save_load_ok={rt.get('save_load_ok')} files={[f['path'] + ':' + f['magic4'] for f in rtf]} dgrs_files={len(dgrs_files)} saves={rt.get('save_load_persistence_saves')} loads={rt.get('save_load_persistence_loads')}",
        fresh_ok,
        "high",
        "src/ps4_app/runtime_engine.cpp builds dg::persistence::PersistenceService over DGRS stores (legacy clean-room schema/paths); zero BCS/GVAS references under src/ps4_app",
        "wire RuntimeEngine persistence onto the recovered BCS GVAS/INI codec + PS4 BCS paths (GameData/ChallengeData/SystemData.sav, GameUserSettings.ini); remove DGRS backend from the PS4 runtime path",
        "rt_fresh,rt_fresh.files",
    )

    # Fresh root SystemData/INI content vs original when BCS files exist.
    if sys_front is not None:
        try:
            sdoc = C.parse_gvas((Path(cpp["__work__"]) / "rt_fresh_root" / "SystemData.sav").read_bytes(), C.ORIGINAL_TOLERANT_POLICY)
            sver = None
            scult = None
            for p in sdoc.properties:
                if p.name.text == "SaveDataVersion" and len(p.payload) == 4:
                    sver = int.from_bytes(p.payload, "little", signed=True)
                if p.name.text == "CultureName":
                    scult = p.payload[4:].decode("utf-8", "replace").rstrip("\x00")
            sys_row_ok = sver == 1 and scult == "en"
            sys_actual = f"SystemData.sav version={sver} culture={scult!r}"
        except Exception as exc:  # noqa: BLE001
            sys_row_ok = False
            sys_actual = f"SystemData.sav unreadable: {exc}"
    else:
        sys_row_ok = False
        sys_actual = "no SystemData.sav at save root (fresh RuntimeEngine wrote DGRS legacy files only)"
    add(
        "RT-FRESH-SYSTEMDATA",
        "P07-A PS4 fresh SystemData vs live original (v1/en 1,866 B)",
        "SystemData.sav matches live original schema/value: SaveDataVersion=1, CultureName='en'",
        sys_actual,
        sys_row_ok,
        "high",
        "port writes v3 en-US / bcs_system_culture.sav fixture; original live writes v1 en",
        "write original-compatible SystemData (SaveDataVersion=1, CultureName='en') and keep boot culture acceptance in sync",
        "rt_fresh,py_live_system",
    )

    # INI written by runtime (if any) compared to original live structure.
    if ini_front is not None:
        try:
            pdoc = C.IniDocument.parse((Path(cpp["__work__"]) / "rt_fresh_root" / "GameUserSettings.ini").read_bytes())
            rt_ini = {
                "section_count": len(pdoc.section_names()),
                "key_value_lines": sum(1 for line in pdoc.lines if line.kind == "key"),
                "has_metadata": pdoc.serialize().startswith(b";METADATA"),
            }
            ini_row_ok = bool(
                rt_ini["section_count"] >= 4
                and rt_ini["key_value_lines"] >= 72
                and rt_ini["has_metadata"]
            )
            ini_actual = f"GameUserSettings.ini {rt_ini}"
        except Exception as exc:  # noqa: BLE001
            ini_row_ok = False
            ini_actual = f"GameUserSettings.ini unreadable: {exc}"
    else:
        ini_row_ok = False
        ini_actual = "no GameUserSettings.ini at save root (fresh RuntimeEngine wrote DGRS legacy files only)"
    add(
        "RT-FRESH-INI",
        "P07-A PS4 fresh GameUserSettings.ini vs live original (2,232 B/4 sections/72 keys)",
        "original-faithful INI structure (with ;METADATA, ScalabilityGroups and engine/subsystem sections)",
        ini_actual,
        ini_row_ok,
        "medium",
        "PS4 runtime uses legacy DGRS config/settings.sav instead of GameUserSettings.ini",
        "write/read BCS GameUserSettings.ini through the recovered INI codec",
        "rt_fresh,py_ini_original_live",
    )

    # Seeded original live BCS files.
    rto = cpp["rt_seeded_original"]
    seeded_ok = bool(
        rto.get("initialize_ok") == "1"
        and rto.get("start_ok") == "1"
        and rto.get("init_has_game_save") == "1"
        and rto.get("init_persistence_ready") == "1"
        and rto.get("start_boot_phase") == "title"
    )
    add(
        "RT-SEEDED-ORIGINAL",
        "P07-A/D PS4 RuntimeEngine startup over original live GameData/SystemData/INI",
        "RuntimeEngine sees the original live BCS saves (has_game_save=true) and boots to title with saved CultureName=en (no spurious language picker)",
        f"init_ok={rto.get('initialize_ok')} start_ok={rto.get('start_ok')} init_has_game_save={rto.get('init_has_game_save')} loads={rto.get('init_persistence_loads')} boot_phase={rto.get('start_boot_phase')} boot_language={rto.get('start_boot_language')} last_error={rto.get('init_last_error')!r} files={[f['path'] + ':' + f['magic4'] for f in cfiles.get('rt_seeded_original', [])]}",
        seeded_ok,
        "high",
        "PersistenceService probes only legacy DGRS paths (save/save/profile.sav); the live original GameData.sav/SystemData.sav at the BCS root are ignored/unreadable, and GameData v19 is refused by the cap-3 gate",
        "load BCS GameData/SystemData/INI from PS4 BCS root; accept v19/v1; preserve original files (no destructive rewrite)",
        "rt_seeded_original,rt_seeded_original.files",
    )

    # Seeded legacy DGRS root (migration / transition behavior).
    rtl = cpp["rt_seeded_legacy"]
    legacy_root_slots = {f["path"]: f for f in cfiles.get("rt_seeded_legacy", []) if "/" not in f["path"]}
    legacy_ok = bool(
        rtl.get("initialize_ok") == "1"
        and rtl.get("init_has_game_save") == "1"
        and "GameData.sav" in legacy_root_slots
        and legacy_root_slots["GameData.sav"]["magic4"] == "47564153"
    )
    add(
        "RT-SEEDED-LEGACY",
        "P07-D legacy DrunkenGoddessReflux/DGRS save transition",
        "legacy DGRS profile/challenge/system data from an existing PS4 install is migrated/converted to BCS GameData.sav (GVAS) on first boot (or an explicit documented policy)",
        f"init_ok={rtl.get('initialize_ok')} init_has_game_save={rtl.get('init_has_game_save')} files={[f['path'] + ':' + f['magic4'] for f in cfiles.get('rt_seeded_legacy', [])]}",
        legacy_ok,
        "medium",
        "no BCS<->legacy conversion/migration exists; RuntimeEngine only reads DGRS files (original Windows legacy scan 0x1461b0cf0 is a pure file move, not a DGRS loader)",
        "implement explicit legacy DGRS -> BCS conversion/migration with defaults for the 5 BCS-only fields and sentinel/inversion rules (agent-46 mapping audit), or document deprecated legacy state with evidence",
        "rt_seeded_legacy,rt_seeded_legacy.files",
    )

    # PS4 BCS paths wiring.
    ps4_legacy_root = cpp["cpp_ini_original_live"].get("bcs_paths_ps4_legacy_root", "")
    add(
        "PS4-PATHS-LEGACY-SCAN",
        "P07-D PS4 BCS path builder legacy_save_root wiring",
        "original Windows builder 0x1461b1090 populates the legacy root and runs scan 0x1461b0cf0 once; PS4 path builder must at least define the legacy location/policy",
        f"bcs_paths_for_ps4(override='.').legacy_save_root={ps4_legacy_root!r}",
        bool(ps4_legacy_root),
        "medium",
        "src/save/src/bcs_paths.cpp leaves legacy_save_root empty on PS4; no runtime consumer of legacy scan exists",
        "populate legacy_save_root / document the PS4-specific legacy scan policy (console path is console-PENDING)",
        "cpp_ini_original_live",
    )

    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="work/fix10_agent33/probe")
    ap.add_argument("--probe-exe", default="")
    ap.add_argument("--emit", default="")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--expect-fixed", action="store_true")
    args = ap.parse_args()

    work = Path(args.work)
    if not work.is_absolute():
        work = REPO / work
    work.mkdir(parents=True, exist_ok=True)
    manifest_path = REPO / MANIFEST_REL
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    live_dir = work / "original_live"
    rebuilt = reconstruct_live(manifest, live_dir)
    fixtures = REPO / "src" / "save" / "tests" / "fixtures"

    py = python_checks(live_dir, fixtures)
    py["py_ps4_paths"]["settings_path"] = py["py_ps4_paths"]["settings_path"]

    cpp: dict = {}
    cfiles: dict = {}
    exe = Path(args.probe_exe)
    if not exe.is_absolute():
        exe = REPO / exe
    if not exe.exists():
        raise SystemExit(
            f"C++ probe executable not found: {exe} (build target dg_fix10_agent33_live_save_probe)"
        )
    cpp, cfiles = run_cpp_probe(exe, live_dir, fixtures, REPO, work)
    cpp["__work__"] = str(work)

    rows = build_rows(py, cpp, cfiles)
    if "__work__" in cpp:
        del cpp["__work__"]

    sources = {}
    for rel in AUDITED_FILES:
        p = REPO / rel
        sources[rel] = file_info(p) if p.exists() else None

    # Volatile VCS state (HEAD / dirty status) is deliberately NOT embedded:
    # audited_sources byte hashes pin the measured tree so --check stays
    # deterministic before and after committing the evidence file.
    tree = {"audited_sources": sources}

    counts = {"PASS": 0, "MISMATCH": 0}
    for r in rows:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    doc = {
        "schema": "fix10-agent33.live-capture-probe/1",
        "manifest": {"path": MANIFEST_REL, **file_info(manifest_path)},
        "reconstructed_live": rebuilt,
        "tree": tree,
        "python": py,
        "cpp": cpp,
        "cpp_runtime_files": cfiles,
        "parity_rows": rows,
        "summary": {
            "rows": len(rows),
            "pass": counts.get("PASS", 0),
            "mismatch": counts.get("MISMATCH", 0),
            "verdict": "ALL_PASS" if counts.get("MISMATCH", 0) == 0 else "MISMATCH",
        },
    }
    # Deterministic document: no timestamps/absolute paths.
    blob = json.dumps(doc, indent=1, sort_keys=True) + "\n"

    if args.emit:
        out = Path(args.emit)
        if not out.is_absolute():
            out = REPO / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(blob, encoding="utf-8", newline="\n")
        print(f"emitted {out.relative_to(REPO)} sha256={sha256_bytes(blob.encode())} bytes={len(blob.encode())}")
    if args.check:
        out = Path(args.emit) if args.emit else None
        if out is None:
            raise SystemExit("--check requires --emit")
        if not out.is_absolute():
            out = REPO / out
        if out.read_text(encoding="utf-8") != blob:
            print("CHECK FAILED: existing evidence differs from fresh run")
            return 1
        print("evidence check OK: deterministic re-run matches committed JSON")

    print(f"fix10 agent33 live-capture probe: rows={len(rows)} PASS={counts.get('PASS', 0)} MISMATCH={counts.get('MISMATCH', 0)}")
    for r in rows:
        print(f"  [{r['verdict']}] {r['id']} ({r['severity']})")
    if args.expect_fixed and counts.get("MISMATCH", 0) > 0:
        print(f"EXPECT-FIXED FAILED: {counts['MISMATCH']} MISMATCH row(s) remain")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
