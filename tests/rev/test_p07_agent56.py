"""Deterministic tests for p07 helper (agent-56) artifacts.

These tests are stdlib/pytest-only and do not require the shipping executable.
If the canonical cached executable is present, an additional test re-verifies
its hash and selected binary anchors; otherwise that test is skipped.
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_REV = REPO_ROOT / "tools" / "rev"
if str(TOOLS_REV) not in sys.path:
    sys.path.insert(0, str(TOOLS_REV))

import p07_agent56_probe as probe  # noqa: E402

ARTIFACT_PATH = REPO_ROOT / "analysis" / "rev" / "p07_agent56_verify.json"
REPORT_PATH = REPO_ROOT / "reports" / "helpers" / "p07-agent-56.md"


def load_artifact():
    return json.loads(ARTIFACT_PATH.read_text(encoding="utf-8"))


def test_model_self_tests_pass():
    result = probe.run_model_self_tests()
    assert result["failed"] == 0, result["failures"]
    assert result["passed"] == 62


def test_descriptor_table_bytes_match_model():
    raw = bytes.fromhex(probe.DESCRIPTOR_RAW_HEX)
    assert len(raw) == len(probe.DESCRIPTORS) * probe.DESCRIPTOR_ENTRY_SIZE
    assert len(probe.DESCRIPTORS) == 4
    parsed = []
    for idx in range(4):
        chunk = raw[idx * 0x18 : (idx + 1) * 0x18]
        fallback_ptr, key_ptr, row_offset = struct.unpack("<QQQ", chunk)
        parsed.append((fallback_ptr, key_ptr, row_offset))
    assert parsed == [
        (0x14793CA40, 0x14793CA50, 0x10),
        (0x14793CA78, 0x14793CA90, 0x14),
        (0x14793CAB8, 0x14793CAC8, 0x18),
        (0x14793CAF0, 0x14793CB08, 0x1C),
    ]
    assert [(d["field"], d["row_offset"], d["key"], d["fallback"]) for d in probe.DESCRIPTORS] == [
        ("AlcoholMax", 0x10, "SYS_05BTN_MNU_020", "酔い度上限"),
        ("TrickCount", 0x14, "SYS_05BTN_MNU_022", "初期トリック使用可能数"),
        ("HandLimit", 0x18, "SYS_05BTN_MNU_023", "手札上限"),
        ("LP", 0x1C, "SYS_05BTN_MNU_021", "残機（ロウソクの数）"),
    ]


def test_u04_vectors_and_excluded_fields():
    v = probe.build_vectors()["u04"]
    row1 = v["get_level_params_row1_ja"]["result"]
    assert len(row1) == 4
    assert [r["ParameterName"] for r in row1] == [
        "酔い度上限",
        "初期トリック使用可能数",
        "手札上限",
        "残機（ロウソクの数）",
    ]
    assert [r["DisplayName"] for r in row1] == [
        "酔い度上限",
        "初期手札枚数",
        "手札上限",
        "残機（ロウソクの数）",
    ]
    assert row1[1]["ParameterName"] != row1[1]["DisplayName"]
    assert [(r["OldValue"], r["NewValue"]) for r in row1] == [(15, 15), (0, 0), (2, 2), (0, 0)]
    # No-localization fallback path.
    fb = v["get_level_params_row1_no_localization_fallback"]["result"]
    assert [r["DisplayName"] for r in fb] == [d["fallback"] for d in probe.DESCRIPTORS]
    # 1 -> 10 emits all four fields and their exact values.
    d110 = v["get_level_up_param_diff_row1_to_row10_ja"]["result"]
    assert [(r["field"], r["OldValue"], r["NewValue"]) for r in d110] == [
        ("AlcoholMax", 15, 24),
        ("TrickCount", 0, 1),
        ("HandLimit", 2, 4),
        ("LP", 0, 3),
    ]
    # 4 -> 5 changes SoulCapacity + XP fields, but only AlcoholMax is emitted.
    d45 = v["get_level_up_param_diff_row4_to_row5_ja"]["result"]
    assert len(d45) == 1
    assert (d45[0]["field"], d45[0]["OldValue"], d45[0]["NewValue"]) == ("AlcoholMax", 18, 19)
    # 7 -> 8 changes SoulVariety + XP fields, but only AlcoholMax is emitted.
    d78 = v["get_level_up_param_diff_row7_to_row8_ja"]["result"]
    assert len(d78) == 1
    assert (d78[0]["field"], d78[0]["OldValue"], d78[0]["NewValue"]) == ("AlcoholMax", 21, 22)
    assert v["get_level_up_param_diff_same_row_empty"]["result"] == []
    assert all(x == [] for x in v["missing_row_cases"].values())


def test_signed_number_text_vectors():
    v = probe.build_vectors()["signed_number_text"]
    assert v["literal_args"] == {
        "pattern": "{0}{1}{2}",
        "arg0": "sign",
        "arg1": "space_prefix",
        "arg2": "abs_number",
    }
    got = {
        (x["value"], x["use_space_format"]): (
            x["components"]["sign"],
            x["components"]["prefix"],
            x["components"]["abs64"],
            x["text_identity_decimal"],
        )
        for x in v["vectors"]
    }
    assert got[(0, False)] == ("+", "", 0, "+0")
    assert got[(0, True)] == ("+", " ", 0, "+ 0")
    assert got[(28, False)] == ("+", "", 28, "+28")
    assert got[(28, True)] == ("+", " ", 28, "+ 28")
    assert got[(-28, False)] == ("-", "", 28, "-28")
    assert got[(-28, True)] == ("-", " ", 28, "- 28")
    # int32 minimum: 64-bit abs is 2147483648, sign is negative. The decimal
    # identity text is a contract vector only; AsNumber group/locale formatting
    # for >=1000 is an explicit runtime blocker (B1).
    assert got[(-2147483648, False)] == ("-", "", 2147483648, "-2147483648")
    assert probe.make_signed_number_text(1000, True, format_abs=lambda n: f"<{n}>") == "+ <1000>"


def test_u16_predicate_vectors():
    u16 = probe.build_vectors()["u16"]
    retry = [
        (x["bHideRetryButton"], x["override"], x["default"], x["result"])
        for x in u16["resolve_retry_button_text"]
    ]
    assert retry == [
        (True, "Override", "Default", ""),
        (False, "Override", "Default", "Override"),
        (False, "", "Default", "Default"),
        (False, "", "", ""),
    ]
    assert probe.challenge_check(False, 1) is True
    assert probe.challenge_check(True, 1) is False
    assert probe.challenge_check(False, 0) is False
    assert [o["result"] for o in u16["get_retry_open_level_options"]] == [
        "From=NewGame?",
        "From=NewGame?",
        "",
        "",
        "From=NewGame?",
        "From=Continue?",
        "",
        "",
        "From=NewGame?",
    ]
    assert u16["setup_challenge_game_over"][0]["flag_after"] is False
    assert u16["setup_challenge_game_over"][1]["flag_after"] is False
    assert u16["setup_challenge_game_over"][2]["flag_after"] is True
    assert u16["setup_challenge_game_over"][3]["post_action_invoked"] is True
    assert u16["notify_growth_finished"][0]["result"]["invoked"] == ["d0", "d1"]
    assert u16["notify_growth_finished"][1]["result"]["invoked"] == []
    paths = [x["result"]["path"] for x in u16["apply_game_over_growth"]]
    assert paths == [
        "copy_0x100_from_1c8_plus_0x280_to_3d8_plus_0x280",
        "reset_zero_0x100_at_3d8_plus_0x280",
        "reset_zero_0x100_at_3d8_plus_0x280",
        "no_widget",
    ]


def test_overkill_vectors():
    ov = probe.build_vectors()["overkill"]
    assert ov["defaults"]["SlideInDuration"] == 0.15
    assert ov["defaults"]["SlideInOffsetX"] == -120.0
    assert ov["defaults"]["FadeOutDuration"] == 0.2
    start = ov["show_start"]
    assert (start["slide_active"], start["fade_active"], start["state_word"]) == (True, False, 1)
    assert (start["opacity"], start["translation_x"], start["translation_y"]) == (0.0, -120.0, 0.0)
    half = ov["tick_slide_in_half"]
    assert half["opacity"] == pytest.approx(0.5)
    assert half["translation_x"] == pytest.approx(-60.0)
    assert half["slide_active"] is True
    done = ov["tick_slide_in_done"]
    assert done["opacity"] == pytest.approx(1.0)
    assert done["translation_x"] == pytest.approx(0.0)
    assert done["slide_active"] is False and done["state_word"] == 0
    assert ov["hide_nonpositive_duration"]["removed"] is True
    fade_half = ov["tick_fade_half"]
    assert fade_half["opacity"] == pytest.approx(0.5)
    assert fade_half["translation_x"] == pytest.approx(-60.0)
    assert fade_half["translation_y"] == pytest.approx(0.0)
    assert fade_half["removed"] is False
    fade_done = ov["tick_fade_done"]
    assert fade_done["opacity"] == pytest.approx(0.0)
    assert fade_done["translation_x"] == pytest.approx(-120.0)
    assert fade_done["removed"] is True
    assert ov["show_plans"][0]["plan"] == {
        "create_widget": True,
        "call_show": True,
        "restart_slide": True,
        "set_text": True,
    }
    assert ov["show_plans"][1]["plan"]["restart_slide"] is True
    assert ov["show_plans"][1]["plan"]["create_widget"] is False
    assert ov["show_plans"][2]["plan"]["restart_slide"] is False


def test_repo_crosschecks_pass():
    result = probe.crosscheck_repo(REPO_ROOT)
    assert result["failures"] == []
    assert result["status"] == "verified"
    assert len(result["checks"]) == 26
    assert all(c["ok"] for c in result["checks"])
    assert result["level_table"]["rowCount"] == 20
    assert result["level_table"]["rowStruct"] == "BCS_PlayerLevelTableRow"
    assert result["localization"]["entryCount"] == 172
    assert result["localization"]["entries"]["SYS_05BTN_MNU_022"] == {
        "ja": "初期手札枚数",
        "en": "Starting Hand Size",
    }
    assert result["localization"]["descriptor_mnu022_fallback"] == "初期トリック使用可能数"
    assert result["event_scripts"]["asset_count"] == 126
    assert result["event_scripts"]["export_total"] == 6547


def test_artifact_provenance_and_invariants():
    assert ARTIFACT_PATH.exists()
    d = load_artifact()
    assert d["schema"] == "dgps4.rev.p07_agent56_verify/1"
    assert d["agent"] == 56 and d["task"] == "p07" and d["role"] == "helper"
    prov = d["provenance"]
    assert prov["binary_name"] == "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    assert prov["binary_size"] == 151_393_064
    assert prov["binary_sha256"] == probe.EXE_SHA256
    assert prov["image_base"] == "0x140000000"
    assert prov["sha256_verified"] is True
    assert "binary_cache_path" not in prov
    ver = d["verification"]
    assert ver["model_self_tests"] == {"passed": 62, "failed": 0}
    assert ver["binary_verification"]["status"] == "verified"
    assert ver["binary_verification"]["sha256"] == probe.EXE_SHA256
    assert ver["binary_verification"]["size"] == 151_393_064
    assert ver["binary_verification"]["function_anchors_checked"] == len(probe.FUNCTION_ANCHORS) == 41
    assert ver["binary_verification"]["literals_checked"] == len(probe.LITERALS) == 24
    assert ver["binary_verification"]["instruction_patterns_checked"] == len(probe.INSTRUCTION_PATTERNS) == 11
    assert ver["binary_verification"]["descriptor_entries_checked"] == 4
    assert ver["repo_crosscheck"] == {"status": "verified", "checks_passed": 26, "checks_total": 26, "failures": []}

    desc = d["u04"]["descriptor_table"]
    assert desc["va"] == "0x14793c9e0"
    assert desc["entry_size"] == 0x18 and desc["count"] == 4
    assert desc["raw_hex"] == probe.DESCRIPTOR_RAW_HEX
    assert desc["raw_ok"] is True
    assert [(e["fallback_ptr"], e["key_ptr"], e["row_offset"]) for e in desc["entries"]] == [
        ("0x14793ca40", "0x14793ca50", 0x10),
        ("0x14793ca78", "0x14793ca90", 0x14),
        ("0x14793cab8", "0x14793cac8", 0x18),
        ("0x14793caf0", "0x14793cb08", 0x1C),
    ]
    assert d["u04"]["element_size"] == "0x28"
    assert [p["name"] for p in d["u04"]["schema58"]["properties"]] == [
        "ParameterName",
        "DisplayName",
        "OldValue",
        "NewValue",
    ]
    assert d["signed_number_text"]["format_argument_order"] == {
        "0": "sign",
        "1": "space_prefix",
        "2": "abs_number",
    }
    assert d["signed_number_text"]["int32_min"] == {"value": -2147483648, "abs64": 2147483648, "sign": "-"}
    assert d["u16"]["property_offsets"]["bLevelUpOnly"] == "0x328"
    assert d["u16"]["property_offsets"]["RetryButtonTextOverride"].startswith("0x330")
    assert d["u16"]["property_offsets"]["bHideRetryButton"] == "0x340"
    assert d["u16"]["property_offsets"]["notified_guard"] == "0x390"
    ow = d["overkill_widget"]
    assert ow["vtable"] == "0x147917ac0"
    assert ow["defaults"]["SlideInDuration"] == {"offset": "0x470", "float": 0.15, "bits": "0x3e19999a"}
    assert ow["defaults"]["SlideInOffsetX"] == {"offset": "0x474", "float": -120.0, "bits": "0xc2f00000"}
    assert ow["defaults"]["FadeOutDuration"] == {"offset": "0x478", "float": 0.2, "bits": "0x3e4ccccd"}
    assert ow["state_machine"]["show_start_0x144e762c0"].startswith("word[+0x4a0]=0x0001")
    targets = [c["target"] for c in d["corrections"]]
    assert len(targets) == 4
    assert any("p42" in t for t in targets)
    assert any("agent-56" in t for t in targets)
    assert [b["id"] for b in d["blockers"]] == ["B1", "B2", "B3", "B4"]
    assert all(b["status"] and b["next_probe"] for b in d["blockers"])
    # Every recorded binary function anchor has its expected VA and entry bytes in the artifact.
    assert len(d["functions"]) == 41
    for fn in d["functions"]:
        assert fn["name"] in probe.FUNCTION_ANCHORS
        expected_va, expected_entry = probe.FUNCTION_ANCHORS[fn["name"]]
        assert fn["va"] == expected_va
        assert fn["entry16"] == expected_entry


def test_artifact_vectors_match_current_probe_model():
    d = load_artifact()
    fresh = probe.build_vectors()
    assert d["u04"]["vectors"] == fresh["u04"]
    assert d["signed_number_text"]["vectors"] == fresh["signed_number_text"]["vectors"]
    u16 = d["u16"]
    assert u16["resolve_retry_button_text"]["vectors"] == fresh["u16"]["resolve_retry_button_text"]
    assert u16["is_level_up_only"]["vectors"] == fresh["u16"]["is_level_up_only"]
    assert u16["get_retry_open_level_options"]["vectors"] == fresh["u16"]["get_retry_open_level_options"]
    assert u16["setup_challenge_game_over"]["vectors"] == fresh["u16"]["setup_challenge_game_over"]
    assert u16["notify_growth_finished"]["vectors"] == fresh["u16"]["notify_growth_finished"]
    assert u16["apply_game_over_growth"]["vectors"] == fresh["u16"]["apply_game_over_growth"]
    assert d["overkill_widget"]["vectors"] == fresh["overkill"]
    assert d["verification"]["model_self_tests"]["passed"] == probe.run_model_self_tests()["passed"]


def test_report_gate_and_sections():
    assert REPORT_PATH.exists()
    text = REPORT_PATH.read_text(encoding="utf-8")
    assert len(text.encode("utf-8")) >= 400
    for heading in ["## Summary", "## Findings", "## Changes", "## Verification", "## Handoff / Next steps"]:
        assert heading in text
    assert "- [ ]" not in text
    assert "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082" in text
    assert "B1" in text and "B2" in text and "B3" in text and "B4" in text


@pytest.mark.skipif(not probe.DEFAULT_EXE.exists(), reason="shipping executable not present in canonical cache")
def test_binary_verification_optional():
    result = probe.verify_binary(probe.DEFAULT_EXE)
    assert result["status"] == "verified"
    assert result["sha256"] == probe.EXE_SHA256
    assert result["size"] == 151_393_064
    assert result["function_anchor_count"] == 41
    assert result["literal_count"] == 24
    assert result["instruction_pattern_count"] == 11
    assert result["descriptor_table"]["count"] == 4
    assert result["failures"] == []
