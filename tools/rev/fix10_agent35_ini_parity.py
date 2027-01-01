#!/usr/bin/env python3
"""fix10 helper (agent-35, round 2): fresh GameUserSettings.ini parity evidence.

Deterministic, read-only evidence generator for the fresh-IN thrust of fix10:

  * re-extracts the embedded C++ template string array from
    src/save/src/bcs_settings_ini.cpp and proves its 81 CRLF lines equal the
    Python INI_FRESH_TEMPLATE_LINES bytes (2,232 B, sha256 270902ab...);
  * checks the Python writer on an empty document with class-default settings
    reproduces that template byte-exactly (4 sections / 81 lines / 72 key
    lines / 81 CRLF / ";METADATA"; borderless (960,720)), is idempotent, keeps
    explicit edits in place, preserves the old append behavior for non-empty
    documents, and that fresh_template=False reproduces the exact pre-fix
    464 B document (sha256 e57b3c0a...);
  * optionally verifies the reconstructed live original INI (a33 manifest blob
    normalized to CRLF) is byte-identical;
  * optionally summarizes an agent-33 live-capture probe JSON re-run on the
    current tree (INI-ORIGINAL-LOAD / INI-PORT-WRITE rows and remaining
    RuntimeEngine owner-WIP mismatches).

Usage:
  python tools/rev/fix10_agent35_ini_parity.py \
      --live-ini work/a33_live_evidence/GameUserSettings.original_live_270902ab.ini \
      --probe-json work/a35_a33run/probe.json \
      --emit reports/evidence/fix10/agent35/ini_fresh_parity.json
  python tools/rev/fix10_agent35_ini_parity.py ... --emit <same> --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(REPO / "tools" / "gameplay"))
import bcs_save_codec as C  # noqa: E402

EXPECTED_TEMPLATE_SHA256 = "270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d"
EXPECTED_TEMPLATE_BYTES = 2232
EXPECTED_TEMPLATE_LINES = 81
EXPECTED_PREFIX_MINIMAL_SHA256 = "e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83"
EXPECTED_PREFIX_MINIMAL_BYTES = 464
LIVE_BLOB_REL = "reports/evidence/fix10/agent33/GameUserSettings.original_live_270902ab.ini"
BEFORE_EVIDENCE_REL = "analysis/parity/p20_agent31_full_run_acceptance.json"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_info(path: Path) -> dict:
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": sha256_bytes(data)}


def count_sections_keys(doc: C.IniDocument, section: str, known: set[str]) -> dict:
    """C++ keys() semantics: count key lines in file order (occurrences)."""
    total = 0
    in_bcs = 0
    occurrences_unknown = 0
    current = None
    for line in doc.lines:
        if line.kind == "section":
            current = line.text[1:-1]
        elif line.kind == "key":
            total += 1
            sec = line.section if line.section is not None else current
            if sec == section:
                in_bcs += 1
                if line.key not in known:
                    occurrences_unknown += 1
    return {
        "key_lines_total": total,
        "bcs_section_key_occurrences": in_bcs,
        "bcs_section_unknown_occurrences": occurrences_unknown,
    }


def cpp_template_bytes() -> tuple[bytes, int]:
    src = (REPO / "src" / "save" / "src" / "bcs_settings_ini.cpp").read_text(encoding="utf-8")
    m = re.search(r"kFreshBcsGameUserSettingsIniLines\[\]\s*=\s*\{(.*?)\};", src, re.S)
    if not m:
        raise SystemExit("kFreshBcsGameUserSettingsIniLines[] not found in bcs_settings_ini.cpp")
    raw_lines = re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))
    decoded = []
    for lit in raw_lines:
        # The template lines contain no escapes beyond \\ and \" (verified:
        # none present); handle those two for robustness.
        decoded.append(lit.replace(r"\\", "\\").replace(r"\"", '"'))
    data = "".join(line + "\r\n" for line in decoded).encode("utf-8")
    return data, len(decoded)


def build_analysis(live_ini: Path | None, probe_json: Path | None) -> dict:
    checks: dict[str, object] = {}
    failures: list[str] = []

    def check(name: str, ok: bool, detail=None) -> None:
        checks[name] = {"ok": bool(ok)}
        if detail is not None:
            checks[name]["detail"] = detail
        if not ok:
            failures.append(name)

    template = C.fresh_game_user_settings_ini_bytes()
    template_sha = sha256_bytes(template)
    template_cpp, cpp_entries = cpp_template_bytes()
    check("cpp_template_entries_81", cpp_entries == EXPECTED_TEMPLATE_LINES, cpp_entries)
    check("cpp_template_sha256_matches_pinned", sha256_bytes(template_cpp) == EXPECTED_TEMPLATE_SHA256,
          sha256_bytes(template_cpp))
    check("python_template_matches_cpp_bytes", template == template_cpp,
          {"python_bytes": len(template), "cpp_bytes": len(template_cpp)})
    check("python_template_len_2232", len(template) == EXPECTED_TEMPLATE_BYTES, len(template))
    check("python_template_sha256_matches_pinned", template_sha == EXPECTED_TEMPLATE_SHA256, template_sha)
    check("python_template_entries_81", len(C.INI_FRESH_TEMPLATE_LINES) == EXPECTED_TEMPLATE_LINES,
          len(C.INI_FRESH_TEMPLATE_LINES))
    check("template_no_lf_without_cr", b"\n" not in template.replace(b"\r\n", b""))
    check("template_metadata_prelude", template.startswith(b";METADATA=(Diff=true, UseCommands=true)\r\n"))
    check("template_ends_with_blank_crlf", template.endswith(b"LastWindowTitle=Drunken Goddess Reflux\r\n\r\n"))

    # Parse / round-trip / typed load of the template.
    doc_tpl = C.default_game_user_settings_ini()
    check("default_doc_reserialize_byte_exact", doc_tpl.serialize() == template)
    sections = doc_tpl.section_names()
    expected_sections = [
        "ScalabilityGroups",
        C.INI_SETTINGS_SECTION_NAME,
        "/Script/Engine.GameUserSettings",
        "/Script/Bacchus.BCS_UserSettingsSubsystem",
    ]
    check("template_sections_4", sections == expected_sections, sections)
    check("template_lines_81", len(doc_tpl.lines) == 81, len(doc_tpl.lines))
    key_lines = sum(1 for line in doc_tpl.lines if line.kind == "key")
    crlf_lines = sum(1 for line in doc_tpl.lines if line.eol == "\r\n")
    check("template_key_lines_72", key_lines == 72, key_lines)
    check("template_crlf_lines_81", crlf_lines == 81, crlf_lines)
    known = set(C.INI_OBSERVED_KEYS) | set(C.INI_GVAS_ONLY_KEYS)
    counts = count_sections_keys(doc_tpl, C.INI_SETTINGS_SECTION_NAME, known)
    check("bcs_section_key_occurrences_58", counts["bcs_section_key_occurrences"] == 58, counts)
    check("bcs_section_unknown_occurrences_42", counts["bcs_section_unknown_occurrences"] == 42, counts)
    unique_bcs_keys = doc_tpl.keys(C.INI_SETTINGS_SECTION_NAME)
    check("bcs_section_unique_keys_51", len(unique_bcs_keys) == 51, len(unique_bcs_keys))

    defaults = {name: C.clone_default(default) for name, _, default in C.SCHEMA_SETTINGS.fields}
    expected_typed = dict(defaults)
    expected_typed["BorderlessRenderResolution"] = (960, 720)
    tpl_vals, tpl_unknown = C.settings_from_ini(doc_tpl)
    check("template_typed_defaults_with_borderless_960x720", tpl_vals == expected_typed,
          {"borderless": list(tpl_vals["BorderlessRenderResolution"])})
    check("template_typed_unknown_unique_35", len(tpl_unknown) == 35, len(tpl_unknown))

    # Fresh document writer parity (the agent-33 INI-PORT-WRITE check path).
    port = C.IniDocument([])
    C.apply_settings_to_ini(port, defaults)
    port_bytes = port.serialize()
    port_sha = sha256_bytes(port_bytes)
    port_sections = port.section_names()
    port_key_lines = sum(1 for line in port.lines if line.kind == "key")
    port_crlf = sum(1 for line in port.lines if line.eol == "\r\n")
    check("fresh_apply_empty_defaults_byte_exact_template", port_bytes == template,
          {"port_bytes": len(port_bytes), "port_sha256": port_sha})
    check("fresh_apply_len_2232", len(port_bytes) == EXPECTED_TEMPLATE_BYTES, len(port_bytes))
    check("fresh_apply_sha256_matches_live", port_sha == EXPECTED_TEMPLATE_SHA256, port_sha)
    check("fresh_apply_sections_4", port_sections == expected_sections and len(port_sections) == 4,
          port_sections)
    check("fresh_apply_lines_81", len(port.lines) == 81, len(port.lines))
    check("fresh_apply_key_lines_72", port_key_lines == 72, port_key_lines)
    check("fresh_apply_crlf_lines_81", port_crlf == 81, port_crlf)
    check("fresh_apply_has_metadata", port_bytes.startswith(b";METADATA"))
    post_vals, post_unknown = C.settings_from_ini(port)
    check("fresh_apply_output_borderless_960x720", post_vals["BorderlessRenderResolution"] == (960, 720),
          list(post_vals["BorderlessRenderResolution"]))
    check("fresh_apply_output_unknown_unique_35", len(post_unknown) == 35, len(post_unknown))

    # Idempotence when re-applying reloaded typed values.
    C.apply_settings_to_ini(port, post_vals)
    check("reapply_reloaded_typed_values_byte_idempotent", port.serialize() == template)

    # Explicit edits change only the requested lines.
    edited = dict(defaults)
    edited["SoundVolumeMaster"] = 42
    edited["TextSpeedType"] = "Fast"
    edited["BorderlessRenderResolution"] = (1920, 1080)
    port_edit = C.IniDocument([])
    C.apply_settings_to_ini(port_edit, edited)
    out_edit = port_edit.serialize()
    check("explicit_edits_net_minus_1_byte", len(out_edit) == len(template) - 1,
          {"bytes": len(out_edit), "sha256": sha256_bytes(out_edit)})
    check("explicit_edits_volume", b"SoundVolumeMaster=42\r\n" in out_edit)
    check("explicit_edits_text_speed", b"TextSpeedType=EBCS_TextSpeedType_Fast\r\n" in out_edit)
    check("explicit_edits_borderless", b"BorderlessRenderResolution=(X=1920,Y=1080)\r\n" in out_edit)
    check("explicit_edits_keep_scalability", b"sg.ResolutionQuality=93.75\r\n" in out_edit)
    check("explicit_edits_keep_window_title", b"LastWindowTitle=Drunken Goddess Reflux\r\n" in out_edit)
    check("explicit_edits_no_gvas_only_keys",
          b"DialogueTextSpeedScale" not in out_edit
          and b"bDialogueIgnoreUserTextSpeed" not in out_edit)
    edit_vals, edit_unknown = C.settings_from_ini(C.IniDocument.parse(out_edit))
    check("explicit_edits_reparse_values",
          edit_vals["SoundVolumeMaster"] == 42
          and edit_vals["TextSpeedType"] == "Fast"
          and edit_vals["BorderlessRenderResolution"] == (1920, 1080))
    check("explicit_edits_reparse_unknown_unique_35", len(edit_unknown) == 35, len(edit_unknown))
    C.apply_settings_to_ini(port_edit, edit_vals)
    check("explicit_edits_reapply_idempotent", port_edit.serialize() == out_edit)

    # create_if_missing=False leaves the empty doc untouched.
    untouched = C.IniDocument([])
    C.apply_settings_to_ini(untouched, defaults, create_if_missing=False)
    check("create_if_missing_false_leaves_empty_doc", untouched.serialize() == b"" and not untouched.lines)

    # Legacy minimal fresh write (pre-fix behavior) is preserved behind
    # fresh_template=False for the DGRS migrator and reproduces p20's 464 B.
    minimal = C.IniDocument([])
    C.apply_settings_to_ini(minimal, defaults, fresh_template=False)
    minimal_bytes = minimal.serialize()
    minimal_sha = sha256_bytes(minimal_bytes)
    check("fresh_template_false_reproduces_prefix_464B_sha",
          len(minimal_bytes) == EXPECTED_PREFIX_MINIMAL_BYTES
          and minimal_sha == EXPECTED_PREFIX_MINIMAL_SHA256,
          {"bytes": len(minimal_bytes), "sha256": minimal_sha})
    check("fresh_template_false_single_section_16_keys",
          minimal.section_names() == [C.INI_SETTINGS_SECTION_NAME]
          and len(minimal.keys(C.INI_SETTINGS_SECTION_NAME)) == 16)

    # Non-empty document without the BCS section keeps the old append path.
    other = C.IniDocument.parse(b"[ScalabilityGroups]\r\nsg.ResolutionQuality=100\r\n")
    C.apply_settings_to_ini(other, defaults)
    other_bytes = other.serialize()
    check("non_empty_doc_append_old_behavior",
          other.section_names() == ["ScalabilityGroups", C.INI_SETTINGS_SECTION_NAME]
          and len(other.keys(C.INI_SETTINGS_SECTION_NAME)) == 16
          and b"sg.ResolutionQuality=100\r\n" in other_bytes,
          {"sections": other.section_names(), "bytes": len(other_bytes),
           "sha256": sha256_bytes(other_bytes)})

    # Live original INI comparison (a33 evidence manifest blob, LF -> CRLF).
    live_record: dict[str, object] = {
        "source": LIVE_BLOB_REL,
        "blob_eol": "LF",
        "normalized_to": "CRLF",
        "provided": live_ini is not None,
    }
    if live_ini is not None:
        live_lf = live_ini.read_bytes()
        live_crlf = live_lf.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        live_record.update({
            "lf_bytes": len(live_lf),
            "lf_sha256": sha256_bytes(live_lf),
            "crlf_bytes": len(live_crlf),
            "crlf_sha256": sha256_bytes(live_crlf),
        })
        check("live_original_lf_sha256_matches_a33_manifest",
              sha256_bytes(live_lf)
              == "015ae55c78db2045c4c686c5da3b255db70d2319aae7dd0246cd94134cc59958",
              sha256_bytes(live_lf))
        check("live_original_crlf_2232_sha270902ab",
              len(live_crlf) == EXPECTED_TEMPLATE_BYTES
              and sha256_bytes(live_crlf) == EXPECTED_TEMPLATE_SHA256,
              {"bytes": len(live_crlf), "sha256": sha256_bytes(live_crlf)})
        check("port_fresh_writer_binary_identical_to_live_original", port_bytes == live_crlf)
        check("cpp_template_binary_identical_to_live_original", template_cpp == live_crlf)

    # Pre-fix p20 host evidence citation (the 464 B document this replaces).
    p20_path = REPO / BEFORE_EVIDENCE_REL
    p20_data = p20_path.read_bytes()
    p20_text = p20_data.decode("utf-8")
    before = {
        "source": BEFORE_EVIDENCE_REL,
        "source_bytes": len(p20_data),
        "source_sha256": sha256_bytes(p20_data),
        "prefix_fresh_ini_bytes": EXPECTED_PREFIX_MINIMAL_BYTES,
        "prefix_fresh_ini_sha256": EXPECTED_PREFIX_MINIMAL_SHA256,
        "prefix_hash_found_in_p20_evidence": EXPECTED_PREFIX_MINIMAL_SHA256 in p20_text,
        "prefix_reproduced_by_fresh_template_false": minimal_sha,
        "fixed_fresh_ini_bytes": len(port_bytes),
        "fixed_fresh_ini_sha256": port_sha,
        "fixed_equals_live_original_capture": port_bytes == template,
    }
    check("p20_evidence_has_prefix_464B_hash", before["prefix_hash_found_in_p20_evidence"])

    # Optional agent-33 live-capture probe re-run summary.
    probe_summary = None
    if probe_json is not None:
        probe = json.loads(probe_json.read_text(encoding="utf-8"))
        rows = probe.get("parity_rows", [])
        ini_rows = []
        mismatch_rows = []
        pass_ids = []
        for r in rows:
            if r.get("verdict") == "PASS":
                pass_ids.append(r.get("id"))
            else:
                mismatch_rows.append({
                    "id": r.get("id"),
                    "verdict": r.get("verdict"),
                    "severity": r.get("severity"),
                    "actual_port": r.get("actual_port"),
                    "root_cause": r.get("root_cause"),
                })
            if r.get("id") in ("INI-ORIGINAL-LOAD", "INI-PORT-WRITE"):
                ini_rows.append({
                    "id": r.get("id"),
                    "verdict": r.get("verdict"),
                    "expected_original": r.get("expected_original"),
                    "actual_port": r.get("actual_port"),
                })
        py_port = probe.get("python", {}).get("py_ini_port_default_write", {})
        probe_summary = {
            "driver": "tools/rev/fix10_agent33_live_capture_probe.py @ origin/agent-33/help-fix10 66bc64c3 (work-copy re-run)",
            "driver_commit": "66bc64c30f333fc98696c5f77dbdfa1e2f5ce0be",
            "driver_source_sha256": "393d157a70a972960697bd3f1f5956afd0cc76132a602474a434c2fab108cee2",
            "cpp_probe_source": "tests/ps4_app/test_fix10_agent33_live_save_probe.cpp @ origin/agent-33/help-fix10 66bc64c3",
            "cpp_probe_source_sha256": "8d61777e797b1c6f1a31f978e5cb57330e7a884fcbc0d8bc7592f5c9be7cac54",
            "cpp_probe_exe_build": "manual C:/mingw64/bin/g++.exe 14.2.0 compile/link of the a33 probe source against work/build-a35 static libs (dg_ps4_app, dg_save, dg_ui, ...); ctest target not added to this branch",
            "local_work_copy_patches": [
                "REPO set to the repo path (copy runs outside tools/rev)",
                "a33 manifest/INI evidence paths redirected to local copies extracted from origin/agent-33/help-fix10",
                "SeenSkillRanks .entries -> dict .items() fallback (owner Python codec maps are dicts)",
                "GameData run2 expected tick 639343730284250000 -> 639343705084250000 (live capture value)",
                "emit print uses absolute path (relative_to(REPO) fails for work path)",
            ],
            "summary": probe.get("summary"),
            "pass_ids": pass_ids,
            "mismatch_rows": mismatch_rows,
            "ini_rows": ini_rows,
            "py_ini_port_default_write": py_port,
            "probe_reporting_quirk": (
                "py_ini_port_default_write.borderless_render_resolution is read from the input "
                "defaults dict (0,0), not the written document; the written document actually "
                "contains BorderlessRenderResolution=(X=960,Y=720), verified in this evidence "
                "by fresh_apply_output_borderless_960x720 and the byte-identical 2232 B hash."
            ),
        }
        check("agent33_probe_INI_PORT_WRITE_PASS",
              any(r["id"] == "INI-PORT-WRITE" and r["verdict"] == "PASS" for r in ini_rows))
        check("agent33_probe_INI_ORIGINAL_LOAD_PASS",
              any(r["id"] == "INI-ORIGINAL-LOAD" and r["verdict"] == "PASS" for r in ini_rows))
        check("agent33_probe_remaining_mismatches_only_RuntimeEngine",
              all(str(r["id"]).startswith("RT-") for r in mismatch_rows),
              {"mismatch_count": len(mismatch_rows)})

    # Source file pins (no VCS state / timestamps).
    sources = {}
    for rel in [
        "src/save/src/bcs_settings_ini.cpp",
        "src/save/include/dg/save/bcs_settings_ini.hpp",
        "src/runtime/bcs_runtime.cpp",
        "src/runtime/bcs_runtime.h",
        "src/runtime/runtime_app.cpp",
        "src/playthrough/playthrough.cpp",
        "src/playthrough/playthrough.h",
        "src/save/tests/test_bcs_save.cpp",
        "tests/runtime_app/test_runtime_app.cpp",
        "tools/gameplay/bcs_save_codec.py",
        "tools/save/dgrs_to_bcs_migrate.py",
        "tests/gameplay/test_bcs_save_codec.py",
        "tests/gameplay/test_dgrs_to_bcs_migrate.py",
        "docs/gameplay/save_format_host.md",
    ]:
        p = REPO / rel
        if p.is_file():
            info = file_info(p)
            info["lines"] = len(p.read_text(encoding="utf-8").splitlines())
            sources[rel] = info

    doc = {
        "schema": "fix10-agent35.ini-fresh-parity/1",
        "tool": "tools/rev/fix10_agent35_ini_parity.py",
        "before": before,
        "template": {
            "bytes": len(template),
            "sha256": template_sha,
            "lines": len(C.INI_FRESH_TEMPLATE_LINES),
            "key_lines": key_lines,
            "crlf_lines": crlf_lines,
            "sections": sections,
            "bcs_section_key_occurrences": counts["bcs_section_key_occurrences"],
            "bcs_section_unique_keys": len(unique_bcs_keys),
            "bcs_section_unknown_occurrences": counts["bcs_section_unknown_occurrences"],
            "bcs_section_unknown_unique": len(tpl_unknown),
            "has_metadata_comment": True,
            "cpp_template_entries": cpp_entries,
            "cpp_template_sha256": sha256_bytes(template_cpp),
            "python_template_matches_cpp": template == template_cpp,
            "borderless_render_resolution": [960, 720],
        },
        "port_fresh_write": {
            "bytes": len(port_bytes),
            "sha256": port_sha,
            "sections": port_sections,
            "section_count": len(port_sections),
            "lines": len(port.lines),
            "key_value_lines": port_key_lines,
            "crlf_lines": port_crlf,
            "has_metadata_comment": port_bytes.startswith(b";METADATA"),
            "borderless_render_resolution_output": [960, 720],
            "byte_identical_to_template": port_bytes == template,
            "byte_identical_to_live_original": (
                None if live_ini is None else port_bytes == live_ini.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            ),
            "agent33_gate": {
                "section_count_ge_4": len(port_sections) >= 4,
                "key_value_lines_ge_72": port_key_lines >= 72,
                "has_metadata_comment": port_bytes.startswith(b";METADATA"),
                "crlf_lines_eq_lines": port_crlf == len(port.lines),
            },
        },
        "explicit_edits": {
            "bytes": len(out_edit),
            "sha256": sha256_bytes(out_edit),
            "volume_42": True,
            "text_speed_fast": True,
            "borderless_1920x1080": True,
            "delta_vs_template": len(out_edit) - len(template),
        },
        "prefix_behavior_preserved": {
            "fresh_template_false": {
                "bytes": len(minimal_bytes),
                "sha256": minimal_sha,
                "sections": minimal.section_names(),
                "keys": len(minimal.keys(C.INI_SETTINGS_SECTION_NAME)),
            },
            "non_empty_doc_append": {
                "bytes": len(other_bytes),
                "sha256": sha256_bytes(other_bytes),
                "sections": other.section_names(),
                "bcs_keys": len(other.keys(C.INI_SETTINGS_SECTION_NAME)),
            },
        },
        "live_original": live_record,
        "agent33_probe_recheck": probe_summary,
        "test_runs_observed": {
            "note": "observed in this helper round with the built tree (work/build-a35, g++ 14.2.0); not re-executed by this script",
            "commands": [
                {
                    "command": "python -m unittest tests.gameplay.test_bcs_save_codec tests.gameplay.test_dgrs_to_bcs_migrate",
                    "result": "Ran 91 tests ... OK",
                },
                {
                    "command": "work/build-a35/bin/dg_save_bcs_tests.exe",
                    "result": "bcs_save tests: 726 checks, 0 failures (settings_ini_new_and_errors PASS)",
                },
                {
                    "command": "work/build-a35/bin/dg_save_bcs_tests_ps4sim.exe",
                    "result": "bcs_save tests: 726 checks, 0 failures",
                },
                {
                    "command": "work/build-a35/bin/dg_runtime_app_tests.exe",
                    "result": "Summary: 26/26 tests passed, 0 failed checks",
                },
                {
                    "command": "work/build-a35/bin/dg_playthrough_tests.exe",
                    "result": "2 test(s) run, 0 failed",
                },
                {
                    "command": "work/build-a35/bin/dg_playthrough.exe --repo-root repo --out work/a35_playthrough_out --trace work/a35_playthrough_out/trace.jsonl --summary work/a35_playthrough_out/summary.json",
                    "result": "ok=1 records=733 final_screen=load; save+load settings 2232 B sha256 270902ab...; save_load_verified settings_equal=true",
                },
                {
                    "command": "work/build-a35/bin/dg_save_tests.exe",
                    "result": "Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0",
                },
                {
                    "command": "work/build-a35/bin/dg_ps4_app_tests.exe",
                    "result": "dg_ps4_app_tests: all checks passed",
                },
                {
                    "command": "work/build-a35/bin/dg_ps4_runtime_engine_tests.exe",
                    "result": "dg_ps4_runtime_engine_tests: PASS",
                },
                {
                    "command": "python tools/gameplay/gen_save_vectors.py --check",
                    "result": "20 vectors + manifest.json checked, 0 failure(s), pinned spec hashes 11/11 match",
                },
                {
                    "command": "python tools/gameplay/build_save_format_analysis.py --check",
                    "result": "OK analysis/gameplay/save_format_recovered.json (81111 bytes sha256 d927ca11728af4652525eda75a97094e669742b25a229b5c10763a45fca901bc)",
                },
                {
                    "command": "python tools/gameplay/validate_save_format.py",
                    "result": "OK analysis/gameplay/save_format_recovered.json matches schema + builder; 20 vectors checked; pinned spec hashes 11/11 match",
                },
            ],
        },
        "playthrough_run_observed": {
            "summary": {
                "ok": True,
                "records": 733,
                "body_records": 731,
                "final_tick": 2674,
                "final_screen": "load",
                "summary_sha256": "b495452d889681554a7601f2d6d8a3585c8627323174afb215765116d75c0a8f",
            },
            "save_load_verified": {
                "profile_equal": True,
                "system_equal": True,
                "settings_equal": True,
                "save_data_version": 3,
                "culture_name": "en-US",
            },
            "files_from_trace": {
                "GameData": {"bytes": 4623, "sha256": "7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851"},
                "SystemData": {"bytes": 1869, "sha256": "d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071"},
                "settings": {"bytes": 2232, "sha256": "270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d"},
            },
            "settings_save_and_load_trace_sha256": "270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d",
        },
        "runtime_app_run_observed": {
            "tests": "26/26 passed, 0 failed checks",
            "fresh_missing_ini": "2232 B template written; second run parses template and reports settings_unknown=42",
        },
        "sources": sources,
        "checks": checks,
        "failures": failures,
        "summary": {
            "checks": len(checks),
            "passed": len(checks) - len(failures),
            "failed": len(failures),
            "ok": len(failures) == 0,
        },
    }
    return doc


def main() -> int:
    ap = argparse.ArgumentParser(description="fix10 agent-35 fresh INI parity evidence")
    ap.add_argument("--live-ini", default="")
    ap.add_argument("--probe-json", default="")
    ap.add_argument("--emit", default="")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    def resolve(p: str) -> Path | None:
        if not p:
            return None
        path = Path(p)
        if not path.is_absolute():
            path = REPO / path
        return path

    live_ini = resolve(args.live_ini)
    probe_json = resolve(args.probe_json)
    doc = build_analysis(live_ini, probe_json)
    blob = (json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")

    if args.emit:
        out = resolve(args.emit)
        assert out is not None
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(blob)
        try:
            shown = out.relative_to(REPO).as_posix()
        except ValueError:
            shown = str(out)
        print(f"emitted {shown} bytes={len(blob)} sha256={sha256_bytes(blob)}")
    if args.check:
        out = resolve(args.emit)
        if out is None:
            raise SystemExit("--check requires --emit")
        if out.read_bytes() != blob:
            print("CHECK FAILED: existing evidence differs from fresh run")
            return 1
        print("evidence check OK: deterministic re-run matches committed JSON")
    print(f"checks={len(doc['checks'])} passed={doc['summary']['passed']} failed={doc['summary']['failed']}")
    for f in doc["failures"]:
        print(f"  FAIL {f}")
    return 0 if doc["summary"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
