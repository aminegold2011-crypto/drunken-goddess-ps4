"""Deterministic checks over committed p45 agent-12 evidence artifacts.

No original exe, p12/p73 worktree, compiler, or network is required: every
assertion reads the committed JSON manifests, capture files and live vectors
under analysis/rev/ and tests/rev/p45_agent12_live/.

Run from the repository root:
    python -m unittest discover -s tests/rev -p "test_p45_agent12_conformance.py" -v
"""
from __future__ import annotations

import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ANALYSIS = ROOT / "analysis" / "rev"
LIVE_DIR = ROOT / "tests" / "rev" / "p45_agent12_live"
TOOLS = ROOT / "tools" / "rev"

EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
CAPTURE_SETTINGS_SHA = "f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7"
CAPTURE_UINAV_SHA = "1ebb2aef795b99213497c0bf13880278651fdb5cf1a7bfc27205bd336dd1660d"
BASELINE_SHA = CAPTURE_SETTINGS_SHA


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def bcs_values(case: dict) -> dict:
    return case["settings_bcs_values"]


def parse_ini(raw: bytes) -> dict[str, list[tuple[str, str]]]:
    """Minimal INI reader that keeps duplicate keys (order preserved)."""
    sections: dict[str, list[tuple[str, str]]] = {}
    cur = ""
    for line in raw.decode("utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("[") and s.endswith("]"):
            cur = s[1:-1]
            sections.setdefault(cur, [])
        elif "=" in s:
            k, v = s.split("=", 1)
            sections.setdefault(cur, []).append((k.strip(), v.strip()))
    return sections


def values_for(raw: bytes, section: str, key: str) -> list[str]:
    return [v for k, v in parse_ini(raw).get(section, []) if k == key]


def raw_case_file(name: str, direction: str, kind: str = "GameUserSettings") -> bytes:
    return (LIVE_DIR / f"{name}.{direction}.{kind}.ini").read_bytes()


class TestAnchors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = load_json(ANALYSIS / "p45_agent12_anchors.json")

    def test_exe_and_pe_identity(self):
        a = self.a
        self.assertEqual(a["task"], "p45")
        self.assertEqual(a["agent"], 12)
        self.assertEqual(a["exe_bytes"], 151393064)
        self.assertEqual(a["exe_sha256"], EXE_SHA)
        self.assertTrue(a["all_anchors_verified"])
        pe = a["pe"]
        self.assertEqual(pe["image_base"], "0x140000000")
        self.assertEqual(pe["image_size"], "0x93de000")
        self.assertEqual(pe["section_count"], 8)
        self.assertEqual(
            [s["name"] for s in pe["sections"]],
            [".text", ".rdata", ".data", ".pdata", ".msvcjmc", "_RDATA", ".rsrc", ".reloc"],
        )

    def test_code_anchors(self):
        checks = {c["id"]: c for c in self.a["code_anchors"]["checks"]}
        self.assertTrue(self.a["code_anchors"]["all_matched"])
        self.assertEqual(set(checks), {
            "gvas_magic_cmp", "gvas_file_version_cmp", "load_settings_version_gate_5"
        })
        gvas = checks["gvas_magic_cmp"]
        self.assertTrue(gvas["matched"])
        self.assertEqual(gvas["va"], "0x142890283")
        self.assertEqual(gvas["immediate_ascii"], "GVAS")
        ver = checks["gvas_file_version_cmp"]
        self.assertTrue(ver["matched"])
        self.assertEqual(ver["va"], "0x1428902f1")
        insns = ver["instructions"]
        self.assertEqual(insns[0]["mnemonic"], "cmp")
        self.assertEqual(insns[0]["op_str"], "dword ptr [rsp + 0x54], 3")
        self.assertEqual(insns[1]["mnemonic"], "jl")
        gate = checks["load_settings_version_gate_5"]
        self.assertTrue(gate["matched"])
        self.assertEqual(gate["function_va"], "0x142895750")
        self.assertEqual(gate["cmp"]["addr"], "0x142895841")
        self.assertEqual(gate["cmp"]["bytes"], "837c245405")
        self.assertEqual(gate["cmp"]["op_str"], "dword ptr [rsp + 0x54], 5")
        self.assertEqual(gate["branch"]["addr"], "0x142895846")
        self.assertEqual(gate["branch"]["op_str"], "0x142895a44")

    def test_vtables_and_functions(self):
        vt = self.a["vtables_and_functions"]
        base = vt["vtables"]["ugus_base"]
        bcs = vt["vtables"]["bcs_game_user_settings"]
        self.assertEqual(base["base_va"], "0x146f10d60")
        self.assertEqual(bcs["base_va"], "0x147906290")
        self.assertTrue(base["all_matched"])
        self.assertTrue(bcs["all_matched"])
        self.assertEqual(base["slots"]["+0x2d8"]["actual"], "0x1428a1f90")
        self.assertEqual(base["slots"]["+0x2e0"]["actual"], "0x142890ae0")
        self.assertEqual(base["slots"]["+0x2e8"]["actual"], "0x14289afd0")
        self.assertEqual(base["slots"]["+0x318"]["actual"], "0x14289c640")
        self.assertEqual(bcs["slots"]["+0x2d8"]["actual"], "0x144db8e50")
        self.assertEqual(bcs["slots"]["+0x2e0"]["actual"], "0x142890ae0")
        self.assertEqual(bcs["slots"]["+0x2e8"]["actual"], "0x144d19b70")
        self.assertEqual(bcs["slots"]["+0x318"]["actual"], "0x14289c640")
        fns = vt["functions"]
        self.assertEqual(fns["bcs_game_user_settings_save_settings_vfunc_2e8"]["va"], "0x144d19b70")
        call = fns["bcs_game_user_settings_save_settings_vfunc_2e8"]["calls_base_save_settings"]
        self.assertEqual(len(call), 1)
        self.assertEqual(call[0]["op_str"], "0x14289afd0")
        tail = fns["bcs_game_user_settings_save_settings_vfunc_2e8"]["tail_jumps"]
        self.assertEqual(len(tail), 1)
        self.assertEqual(tail[0]["op_str"], "0x14118e5b0")
        self.assertEqual(fns["bcs_get_save_dir_func_0x1461b1090"]["va"], "0x1461b1090")
        self.assertEqual(fns["bcs_enumerate_saves_func_0x1461b0cf0"]["va"], "0x1461b0cf0")
        for name, fn in fns.items():
            self.assertGreater(fn["insn_count_until_ret"], 0, name)
        for name, s in self.a["strings"]["strings"].items():
            self.assertTrue(s["ascii_count"] > 0 or s["utf16_count"] > 0, name)

    def test_save_path_rip_refs(self):
        refs = self.a["save_path_rip_refs"]["path_functions"]
        self.assertTrue(refs["0x1461b1090"]["all_matched"])
        self.assertTrue(refs["0x1461b0cf0"]["all_matched"])
        m1 = refs["0x1461b1090"]["matches"]
        for label, expected in (
            ("LOCALAPPDATA", "LOCALAPPDATA"),
            ("DrunkenGoddessReflux", "DrunkenGoddessReflux"),
            ("LocalLow", "LocalLow"),
            ("AllianceArts", "AllianceArts"),
            ("PUKEY_GODDESS_SHOT_TRICK", "PUKEY_GODDESS_SHOT_TRICK"),
            ("%s.sav", "%s.sav"),
        ):
            self.assertTrue(m1[label]["found"], label)
            self.assertEqual(m1[label]["text_at_target"], expected)
        m2 = refs["0x1461b0cf0"]["matches"]
        for label, expected in (
            ("LocalLow", "LocalLow"), ("AllianceArts", "AllianceArts"), ("*.sav", "*.sav")
        ):
            self.assertTrue(m2[label]["found"], label)
            self.assertEqual(m2[label]["text_at_target"], expected)


class TestLiveMatrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = load_json(ANALYSIS / "p45_agent12_live_matrix.json")
        cls.cases = {c["name"]: c for c in cls.m["cases"]}

    def case(self, name: str) -> dict:
        self.assertIn(name, self.cases)
        return self.cases[name]

    def test_matrix_integrity(self):
        m = self.m
        self.assertEqual(m["task"], "p45")
        self.assertEqual(m["agent"], 12)
        self.assertEqual(m["exe_name"], "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
        self.assertEqual(m["exe_bytes"], 151393064)
        self.assertEqual(m["exe_sha256"], EXE_SHA)
        self.assertEqual(
            m["args_baseline"],
            ["-nullrhi", "-nosound", "-windowed", "-ResX=640", "-ResY=360", "-unattended"],
        )
        cases = m["cases"]
        self.assertEqual(len(cases), 120)
        self.assertEqual(len({c["name"] for c in cases}), 120)
        self.assertTrue(all(not c["exited_early"] and not c["timed_out"] for c in cases))
        self.assertTrue(all(c["killed"] for c in cases))
        self.assertEqual(
            {c["name"] for c in cases if c["no_rewrite_observed"]},
            {"control_rewrite_baseline", "readonly_file", "uinav_control_rewrite", "uinav_nondefault"},
        )
        self.assertEqual(
            {c["name"] for c in cases if not c["rewritten"]},
            {"control_rewrite_baseline", "readonly_file", "uinav_control_rewrite", "uinav_nondefault"},
        )
        for c in cases:
            produced = c["produced_files"]
            self.assertEqual(len(produced), 3, c["name"])
            self.assertTrue(any(p.endswith("Saved/Config/Windows/GameUserSettings.ini") for p in produced))
            self.assertTrue(any(p.endswith("Saved/Config/Windows/UINavigation.ini") for p in produced))
            crash = [p for p in produced if p.startswith("Saved/Config/CrashReportClient/UECC-Windows-")]
            self.assertEqual(len(crash), 1, c["name"])
            self.assertTrue(crash[0].endswith("/CrashReportClient.ini"))

    def test_capture_files_match_matrix(self):
        cap = self.m["capture"]
        gus = (ANALYSIS / "p45_agent12_capture" / "GameUserSettings.ini").read_bytes()
        uin = (ANALYSIS / "p45_agent12_capture" / "UINavigation.ini").read_bytes()
        self.assertEqual(len(gus), 1932)
        self.assertEqual(sha256_bytes(gus), CAPTURE_SETTINGS_SHA)
        self.assertEqual(len(uin), 9060)
        self.assertEqual(sha256_bytes(uin), CAPTURE_UINAV_SHA)
        self.assertEqual(cap["GameUserSettings.ini"], {"bytes": 1932, "sha256": CAPTURE_SETTINGS_SHA})
        self.assertEqual(cap["UINavigation.ini"], {"bytes": 9060, "sha256": CAPTURE_UINAV_SHA})

    def test_vector_files_exact_and_hash_consistent(self):
        cases = self.m["cases"]
        expected: dict[str, tuple[int, str]] = {}
        for c in cases:
            n = c["name"]
            s_in = c["input"]["settings"]
            s_out = c["output"]["settings"]
            self.assertIsNotNone(s_out, n)
            expected[f"{n}.out.GameUserSettings.ini"] = (s_out["bytes"], s_out["sha256"])
            if s_in is not None:
                expected[f"{n}.in.GameUserSettings.ini"] = (s_in["bytes"], s_in["sha256"])
            u_out = c["output"]["uinav"]
            self.assertIsNotNone(u_out, n)
            if n.startswith("fresh_"):
                expected[f"{n}.out.UINavigation.ini"] = (u_out["bytes"], u_out["sha256"])
            if n in ("uinav_control_rewrite", "uinav_nondefault", "uinav_garbage"):
                u_in = c["input"]["uinav"]
                self.assertIsNotNone(u_in, n)
                expected[f"{n}.in.UINavigation.ini"] = (u_in["bytes"], u_in["sha256"])
                expected[f"{n}.out.UINavigation.ini"] = (u_out["bytes"], u_out["sha256"])
        # Byte-exact fixtures must stay -text so CRLF/BOM/invalid-UTF-8 cases keep their hashes.
        live_attrs = (LIVE_DIR / ".gitattributes").read_text(encoding="utf-8")
        self.assertIn("-text", live_attrs)
        cap_attrs = (ANALYSIS / "p45_agent12_capture" / ".gitattributes").read_text(encoding="utf-8")
        self.assertIn("-text", cap_attrs)
        actual = {p.name: p for p in LIVE_DIR.iterdir() if p.is_file() and p.suffix == ".ini"}
        self.assertEqual(set(actual), set(expected))
        self.assertEqual(len(actual), 246)
        self.assertEqual(sum(p.stat().st_size for p in actual.values()), 533387)
        for name, (size, digest) in expected.items():
            data = actual[name].read_bytes()
            self.assertEqual(len(data), size, name)
            self.assertEqual(sha256_bytes(data), digest, name)

    def test_fresh_defaults_and_section_layout(self):
        c = self.case("fresh_default_640x360")
        self.assertIsNone(c["input"]["settings"])
        self.assertEqual(c["output"]["settings"]["sha256"], CAPTURE_SETTINGS_SHA)
        self.assertEqual(
            c["settings_other_sections"],
            [
                "ScalabilityGroups",
                "/Script/Bacchus.BCS_GameUserSettings",
                "/Script/Engine.GameUserSettings",
                "/Script/Bacchus.BCS_UserSettingsSubsystem",
            ],
        )
        bcs = bcs_values(c)
        expected_bcs = {
            "TextSpeedType": "EBCS_TextSpeedType_Normal",
            "SoundVolumeMaster": "100",
            "SoundVolumeBGM": "100",
            "SoundVolumeSE": "100",
            "SoundVolumeVoice": "100",
            "LookSensitivityMouse": "3",
            "LookSensitivityGamepad": "3",
            "bSpecialScreenEffect": "True",
            "SearchFieldOfView": "80",
            "SearchMoveSpeedPercent": "100",
            "bInvertLookYMouse": "False",
            "bInvertLookYGamepad": "False",
            "MoveKeyPreset": "WASD",
            "BorderlessRenderResolution": "(X=0,Y=0)",
            "bBacchusDefaultsApplied": "True",
            "bMoveKeyPresetInitialized": "True",
            "bUseVSync": "False",
            "bUseDynamicResolution": "False",
            "ResolutionSizeX": "640",
            "ResolutionSizeY": "360",
            "FullscreenMode": "1",
            "PreferredFullscreenMode": "1",
            "Version": "5",
            "AudioQualityLevel": "0",
            "FrameRateLimit": "30.000000",
            "DesiredScreenWidth": "1280",
            "DesiredScreenHeight": "720",
            "bUseHDRDisplayOutput": "False",
            "HDRDisplayOutputNits": "1000",
            "HDRPaperWhiteNits": "203.000000",
        }
        for k, v in expected_bcs.items():
            self.assertEqual(bcs.get(k), v, k)
        self.assertEqual(len(bcs), 49)
        self.assertEqual(c["settings_engine_values"]["sg.ResolutionQuality"], "100")
        self.assertEqual(len(c["settings_engine_values"]), 12)
        raw = raw_case_file("fresh_default_640x360", "out")
        self.assertEqual(raw[:3], b";ME")
        self.assertEqual(raw.count(b"\r\n"), 72)
        self.assertEqual(raw.count(b"\n"), 72)
        parsed = parse_ini(raw)
        self.assertEqual(parsed["/Script/Engine.GameUserSettings"], [("bUseDesiredScreenHeight", "False")])
        self.assertEqual(
            parsed["/Script/Bacchus.BCS_UserSettingsSubsystem"],
            [("LastWindowTitle", "Drunken Goddess Reflux")],
        )

    def test_fresh_resolution_environment_observation(self):
        for name in ("fresh_1280x720", "fresh_ultrawide_1920x1080"):
            c = self.case(name)
            self.assertEqual(c["output"]["settings"]["sha256"], "c9d5053983b9" + c["output"]["settings"]["sha256"][12:])
            self.assertEqual(bcs_values(c)["ResolutionSizeX"], "853")
            self.assertEqual(bcs_values(c)["ResolutionSizeY"], "640")
            self.assertEqual(bcs_values(c)["DesiredScreenWidth"], "1280")
            self.assertEqual(bcs_values(c)["DesiredScreenHeight"], "720")
        c = self.case("fresh_fullscreen_1280x720")
        self.assertEqual(bcs_values(c)["ResolutionSizeX"], "1024")
        self.assertEqual(bcs_values(c)["ResolutionSizeY"], "768")

    def test_version_gate_precedence_and_reset(self):
        # BCS Version is everything when present, even 4/6/missing vs Engine 5.
        for name in ("version_4", "version_6", "version_missing", "version_bad_word"):
            c = self.case(name)
            b = bcs_values(c)
            self.assertEqual(b["Version"], "5", name)
            self.assertEqual(b["FrameRateLimit"], "0.000000", name)
            self.assertEqual(b["bUseVSync"], "False", name)
            self.assertEqual(b["TextSpeedType"], "EBCS_TextSpeedType_Fast", name)
            self.assertEqual(b["SoundVolumeMaster"], "42", name)
            self.assertEqual(c["output"]["settings"]["sha256"], "f52e596d80d4" + c["output"]["settings"]["sha256"][12:], name)
        c = self.case("version_empty")
        self.assertEqual(bcs_values(c)["FrameRateLimit"], "0.000000")
        self.assertEqual(bcs_values(c)["TextSpeedType"], "EBCS_TextSpeedType_Normal")
        self.assertEqual(c["output"]["settings"]["sha256"][:12], "00a8f2f35b8e")

        # Full non-default control: passes when Version=5 and keeps engine keys.
        ctl = self.case("version_5_all_control")
        b = bcs_values(ctl)
        self.assertEqual(b["Version"], "5")
        self.assertEqual(b["FrameRateLimit"], "60.000000")
        self.assertEqual(b["bUseVSync"], "True")
        self.assertEqual(b["ResolutionSizeX"], "1024")
        self.assertEqual(b["ResolutionSizeY"], "576")
        self.assertEqual(b["FullscreenMode"], "2")
        self.assertEqual(b["PreferredFullscreenMode"], "2")
        self.assertEqual(b["FrameRateLimit"], "60.000000")
        self.assertEqual(b["HDRDisplayOutputNits"], "500")
        self.assertEqual(b["DesiredScreenWidth"], "1000")
        self.assertEqual(b["bUseDynamicResolution"], "True")
        self.assertEqual(b["bUseHDRDisplayOutput"], "False")  # forced False with -windowed here
        self.assertEqual(b["MoveKeyPreset"], "ArrowKeys")
        self.assertEqual(b["BorderlessRenderResolution"], "(X=11,Y=22)")

        # Version=4 with full engine payload resets engine keys but keeps BCS keys.
        v4 = self.case("version_4_with_engine")
        b = bcs_values(v4)
        self.assertEqual(b["Version"], "5")
        self.assertEqual(b["FrameRateLimit"], "0.000000")
        self.assertEqual(b["bUseVSync"], "False")
        self.assertEqual(b["ResolutionSizeX"], "640")
        self.assertEqual(b["ResolutionSizeY"], "360")
        self.assertEqual(b["FullscreenMode"], "1")
        self.assertEqual(b["bUseDynamicResolution"], "False")
        self.assertEqual(b["bUseHDRDisplayOutput"], "False")
        self.assertEqual(b["DesiredScreenWidth"], "1280")
        self.assertEqual(b["DesiredScreenHeight"], "720")
        self.assertEqual(b["HDRDisplayOutputNits"], "1000")
        # BCS-owned values survive; PreferredFullscreenMode=2 was observed preserved.
        self.assertEqual(b["TextSpeedType"], "EBCS_TextSpeedType_Fast")
        self.assertEqual(b["SoundVolumeMaster"], "42")
        self.assertEqual(b["LookSensitivityMouse"], "7")
        self.assertEqual(b["SearchFieldOfView"], "85")
        self.assertEqual(b["MoveKeyPreset"], "ArrowKeys")
        self.assertEqual(b["BorderlessRenderResolution"], "(X=11,Y=22)")
        self.assertEqual(b["PreferredFullscreenMode"], "2")
        self.assertEqual(v4["settings_engine_values"]["sg.ResolutionQuality"], "2.86457992")

        # Engine-section Version is a fallback only when BCS Version is absent/unparseable.
        self.assertEqual(self.case("version_engine_5_only")["output"]["settings"]["sha256"][:12], "1cb0a3870786")
        self.assertEqual(self.case("version_engine_5_only")["settings_bcs_values"]["FrameRateLimit"], "60.000000")
        for name in ("version_engine_4_only", "version_engine_bad_only", "version_bcs4_engine5"):
            c = self.case(name)
            self.assertEqual(c["output"]["settings"]["sha256"], "b3437df65c8a" + c["output"]["settings"]["sha256"][12:], name)
            self.assertEqual(bcs_values(c)["Version"], "5", name)
            self.assertEqual(bcs_values(c)["FrameRateLimit"], "0.000000", name)
            raw = raw_case_file(name, "out")
            self.assertEqual(values_for(raw, "/Script/Engine.GameUserSettings", "Version"), [], name)
        # BCS Version=5 wins over conflicting Engine Version (4 or abc), preserving it.
        for name in ("version_bcs_bad_engine5", "version_both_5"):
            c = self.case(name)
            self.assertEqual(c["output"]["settings"]["sha256"], "40f25333bcb7" + c["output"]["settings"]["sha256"][12:], name)
            self.assertEqual(bcs_values(c)["FrameRateLimit"], "60.000000", name)
            self.assertEqual(bcs_values(c)["bUseVSync"], "True", name)
            self.assertEqual(values_for(raw_case_file(name, "out"), "/Script/Engine.GameUserSettings", "Version"), ["5"], name)
        c = self.case("version_bcs5_engine4")
        self.assertEqual(c["output"]["settings"]["sha256"][:12], "9dad97078cd4")
        self.assertEqual(c["settings_bcs_values"]["FrameRateLimit"], "60.000000")
        self.assertEqual(values_for(raw_case_file("version_bcs5_engine4", "out"), "/Script/Engine.GameUserSettings", "Version"), ["4"])
        c = self.case("version_bcs5_engine_bad")
        self.assertEqual(c["output"]["settings"]["sha256"][:12], "0e1f4c20366f")
        self.assertEqual(values_for(raw_case_file("version_bcs5_engine_bad", "out"), "/Script/Engine.GameUserSettings", "Version"), ["abc"])
        c = self.case("version_only_in_engine_section")
        self.assertEqual(c["settings_bcs_values"]["Version"], "5")
        self.assertEqual(c["settings_bcs_values"]["FrameRateLimit"], "30.000000")

    def test_framerate_60_vsync_rule(self):
        c = self.case("frame_limit_fps60_vsync_false")
        self.assertEqual(bcs_values(c)["FrameRateLimit"], "60.000000")
        self.assertEqual(bcs_values(c)["bUseVSync"], "True")
        self.assertEqual(c["output"]["settings"]["sha256"][:12], "bbce83a95980")
        c = self.case("frame_limit_fps60_vsync_true")
        self.assertEqual(bcs_values(c)["bUseVSync"], "True")
        self.assertEqual(c["output"]["settings"]["sha256"], self.case("frame_limit_fps60_vsync_false")["output"]["settings"]["sha256"])
        for name in ("frame_limit_fps144_vsync_false", "frame_limit_fps0_vsync_false"):
            c = self.case(name)
            self.assertEqual(bcs_values(c)["bUseVSync"], "False", name)
            self.assertEqual(bcs_values(c)["FrameRateLimit"] in ("144.000000", "0.000000"), True, name)
        # Gate-failing Version=4 resets FrameRateLimit to 0 and leaves VSync False.
        v4 = self.case("version_4")
        self.assertEqual(bcs_values(v4)["FrameRateLimit"], "0.000000")
        self.assertEqual(bcs_values(v4)["bUseVSync"], "False")

    def test_enum_and_bool_tokens(self):
        baseline = BASELINE_SHA
        for name in ("enum_colon_prefix", "enum_bare_member", "enum_invalid_member", "enum_sentinel_max"):
            self.assertEqual(self.case(name)["output"]["settings"]["sha256"], baseline, name)
        for name in ("enum_lowercase", "enum_spaces"):
            c = self.case(name)
            self.assertEqual(bcs_values(c)["TextSpeedType"], "EBCS_TextSpeedType_Fast")
            self.assertEqual(c["output"]["settings"]["sha256"][:12], "1b8e0a880f44")
        # Bool live token behavior.
        self.assertEqual(bcs_values(self.case("bool_lowercase"))["bInvertLookYMouse"], "True")
        self.assertEqual(bcs_values(self.case("bool_bad_word"))["bInvertLookYMouse"], "True")  # yes
        self.assertEqual(bcs_values(self.case("bool_empty"))["bInvertLookYMouse"], "False")
        self.assertEqual(bcs_values(self.case("bool_empty_default_true"))["bSpecialScreenEffect"], "True")
        self.assertEqual(bcs_values(self.case("bool_numeric_1_0"))["bInvertLookYMouse"], "True")
        self.assertEqual(bcs_values(self.case("bool_numeric_1_0"))["bSpecialScreenEffect"], "False")
        for name in ("bool_tok_0", "bool_tok_FALSE", "bool_tok_false_trailing_space"):
            c = self.case(name)
            self.assertEqual(bcs_values(c)["bSpecialScreenEffect"], "False", name)
            self.assertEqual(bcs_values(c)["bInvertLookYMouse"], "False", name)
        for name in ("bool_tok_1", "bool_tok_TRUE"):
            c = self.case(name)
            self.assertEqual(bcs_values(c)["bInvertLookYMouse"], "True", name)
            self.assertEqual(bcs_values(c)["bSpecialScreenEffect"], "True", name)
        self.assertEqual(bcs_values(self.case("bool_tok_no"))["bSpecialScreenEffect"], "False")
        for name in ("bool_tok_off", "bool_tok_on", "bool_tok_2", "bool_tok_neg1", "bool_tok_random"):
            self.assertEqual(self.case(name)["output"]["settings"]["sha256"], baseline, name)

    def test_int_and_intpoint_parsing(self):
        self.assertEqual(bcs_values(self.case("int_bad_alpha"))["SoundVolumeMaster"], "100")
        self.assertEqual(self.case("int_out_of_range")["settings_bcs_values"]["SoundVolumeMaster"], "2147483647")
        self.assertEqual(bcs_values(self.case("int_negative"))["SoundVolumeMaster"], "-5")
        self.assertEqual(bcs_values(self.case("int_plus_sign"))["SoundVolumeMaster"], "37")
        self.assertEqual(bcs_values(self.case("int_tok_3p5"))["SoundVolumeMaster"], "3")
        self.assertEqual(bcs_values(self.case("int_tok_empty"))["SoundVolumeMaster"], "100")
        self.assertEqual(bcs_values(self.case("int_tok_0x10"))["SoundVolumeMaster"], "0")
        self.assertEqual(bcs_values(self.case("int_tok_42"))["SoundVolumeMaster"], "42")
        self.assertEqual(bcs_values(self.case("int_tok_neg99999999999"))["SoundVolumeMaster"], "-2147483648")
        self.assertEqual(bcs_values(self.case("int_tok_007"))["SoundVolumeMaster"], "7")
        self.assertEqual(bcs_values(self.case("int_tok_42abc"))["SoundVolumeMaster"], "42")
        # Invalid/empty LookSensitivityMouse stays at class default 5, not migrated 3.
        for name in ("int_bad_alpha_sens", "int_empty_sens"):
            c = self.case(name)
            self.assertEqual(bcs_values(c)["LookSensitivityMouse"], "5", name)
            self.assertEqual(c["output"]["settings"]["sha256"], "39061052bfec" + c["output"]["settings"]["sha256"][12:], name)
        # IntPoint
        for name in ("intpoint_spaces", "intpoint_lowercase", "intpoint_trailing_junk"):
            c = self.case(name)
            self.assertEqual(bcs_values(c)["BorderlessRenderResolution"], "(X=11,Y=22)", name)
            self.assertEqual(c["output"]["settings"]["sha256"][:12], "64ff1fb78d71", name)
        self.assertEqual(bcs_values(self.case("intpoint_bare_tuple"))["BorderlessRenderResolution"], "(X=0,Y=0)")
        self.assertEqual(bcs_values(self.case("intpoint_negative"))["BorderlessRenderResolution"], "(X=-11,Y=-22)")
        self.assertEqual(bcs_values(self.case("intpoint_overflow"))["BorderlessRenderResolution"], "(X=2147483647,Y=1)")

    def test_migration_flags(self):
        c = self.case("bacchus_defaults_applied_false")
        self.assertEqual(c["output"]["settings"]["sha256"], BASELINE_SHA)
        c = self.case("move_key_preset_initialized_false")
        self.assertEqual(c["output"]["settings"]["sha256"], BASELINE_SHA)
        c = self.case("bacchus_defaults_key_missing")
        self.assertEqual(bcs_values(c)["bBacchusDefaultsApplied"], "True")
        self.assertEqual(bcs_values(c)["SoundVolumeMaster"], "100")
        c = self.case("move_key_preset_initialized_missing")
        self.assertEqual(bcs_values(c)["bMoveKeyPresetInitialized"], "True")
        self.assertEqual(bcs_values(c)["MoveKeyPreset"], "WASD")

        c = self.case("bacchus_migration_full")
        b = bcs_values(c)
        self.assertEqual(b["bBacchusDefaultsApplied"], "True")
        self.assertEqual(b["TextSpeedType"], "EBCS_TextSpeedType_Normal")
        for k in ("SoundVolumeMaster", "SoundVolumeBGM", "SoundVolumeSE", "SoundVolumeVoice"):
            self.assertEqual(b[k], "100", k)
        self.assertEqual(b["LookSensitivityMouse"], "3")
        self.assertEqual(b["LookSensitivityGamepad"], "3")
        self.assertEqual(b["bUseVSync"], "False")
        self.assertEqual(b["FullscreenMode"], "1")
        self.assertEqual(b["FrameRateLimit"], "30.000000")
        # Non-migrated keys preserved.
        self.assertEqual(b["bSpecialScreenEffect"], "False")
        self.assertEqual(b["SearchFieldOfView"], "85")
        self.assertEqual(b["SearchMoveSpeedPercent"], "110")
        self.assertEqual(b["bInvertLookYMouse"], "True")
        self.assertEqual(b["bInvertLookYGamepad"], "True")
        self.assertEqual(b["MoveKeyPreset"], "ArrowKeys")
        self.assertEqual(b["BorderlessRenderResolution"], "(X=11,Y=22)")
        self.assertEqual(b["ResolutionSizeX"], "1024")
        self.assertEqual(b["ResolutionSizeY"], "576")
        self.assertEqual(b["PreferredFullscreenMode"], "2")
        self.assertEqual(b["bUseDynamicResolution"], "True")
        self.assertEqual(b["Version"], "5")

        c = self.case("move_key_migration_full")
        b = bcs_values(c)
        self.assertEqual(b["MoveKeyPreset"], "WASD")
        self.assertEqual(b["bMoveKeyPresetInitialized"], "True")
        self.assertEqual(b["TextSpeedType"], "EBCS_TextSpeedType_Fast")
        self.assertEqual(b["SoundVolumeMaster"], "42")
        self.assertEqual(b["LookSensitivityMouse"], "7")
        self.assertEqual(b["FrameRateLimit"], "60.000000")
        self.assertEqual(b["bUseVSync"], "True")
        self.assertEqual(b["FullscreenMode"], "2")

        self.assertEqual(self.case("version_4_bacchus_false")["output"]["settings"]["sha256"], BASELINE_SHA)
        c = self.case("version_4_movekey_false")
        self.assertEqual(c["output"]["settings"]["sha256"][:12], "b3437df65c8a")
        self.assertEqual(bcs_values(c)["MoveKeyPreset"], "WASD")

    def test_writer_and_ini_edge_cases(self):
        # BOM stripped, invalid UTF-8 line dropped, LF/no-EOL/comments/space-equals normalize.
        c = self.case("bom_utf8_nondefault")
        self.assertEqual(c["input"]["settings"]["bytes"], 1933)
        self.assertEqual(c["output"]["settings"]["bytes"], 1931)
        self.assertEqual(c["output"]["settings"]["sha256"][:12], "8ff10c850079")
        raw_out = raw_case_file("bom_utf8_nondefault", "out")
        self.assertFalse(raw_out.startswith(b"\xef\xbb\xbf"))
        c = self.case("invalid_utf8_comment")
        self.assertEqual(c["input"]["settings"]["bytes"], 1952)
        self.assertEqual(c["output"]["settings"]["bytes"], 1931)
        raw_in = raw_case_file("invalid_utf8_comment", "in")
        self.assertEqual(raw_in.count(b"\n"), 73)
        raw_out = raw_case_file("invalid_utf8_comment", "out")
        self.assertEqual(raw_out.count(b"\n"), 72)
        self.assertEqual(c["output"]["settings"]["sha256"][:12], "8ff10c850079")
        for name in ("key_spaces_around_equals", "lf_only_line_endings", "no_trailing_newline"):
            c = self.case(name)
            self.assertEqual(c["output"]["settings"]["sha256"][:12], "8ff10c850079", name)
        for name in ("crlf_comment_hash", "comment_semicolon_in_bcs", "comment_semicolon_top",
                     "blank_line_in_bcs", "garbage_line_in_bcs", "garbage_line_top",
                     "empty_existing_file", "garbage_only_file", "missing_section_bcs"):
            self.assertEqual(self.case(name)["output"]["settings"]["sha256"], BASELINE_SHA, name)
        # Unknown section preserved; [BCS ] variant dropped by live exe; missing engine section re-appended.
        c = self.case("extra_unknown_section")
        self.assertIn("ExtraUnknownSection", c["settings_other_sections"])
        self.assertEqual(c["output"]["settings"]["sha256"][:12], "4de33402071c")
        c = self.case("section_name_trailing_space")
        self.assertEqual(c["output"]["settings"]["sha256"], BASELINE_SHA)
        c = self.case("missing_section_engine")
        self.assertEqual(
            c["settings_other_sections"],
            ["ScalabilityGroups", "/Script/Bacchus.BCS_GameUserSettings",
             "/Script/Bacchus.BCS_UserSettingsSubsystem", "/Script/Engine.GameUserSettings"],
        )
        # Unknown/GVAS-only/lowercase keys preserved; values trimmed/normalized as observed.
        c = self.case("unknown_key_spaces")
        self.assertEqual(values_for(raw_case_file("unknown_key_spaces", "out"),
                                    "/Script/Bacchus.BCS_GameUserSettings", "UnknownConfigKey"), ["hello"])
        c = self.case("unknown_key_in_bcs")
        self.assertEqual(values_for(raw_case_file("unknown_key_in_bcs", "out"),
                                    "/Script/Bacchus.BCS_GameUserSettings", "UnknownConfigKey"), ["foo"])
        for name, key, val in (
            ("gvas_only_keys_present", "DialogueTextSpeedScale", "2.5"),
            ("gvas_only_keys_present", "bDialogueIgnoreUserTextSpeed", "True"),
            ("gvas_only_float_nan", "DialogueTextSpeedScale", "nan"),
            ("gvas_only_float_garbage", "DialogueTextSpeedScale", "abc"),
            ("gvas_only_float_scientific", "DialogueTextSpeedScale", "1e2"),
            ("gvas_only_float_space", "DialogueTextSpeedScale", "2.5"),
            ("gvas_only_float_2p500000", "DialogueTextSpeedScale", "2.500000"),
            ("gvas_only_float_0p5", "DialogueTextSpeedScale", "0.5"),
            ("gvas_only_ignore_lower", "bDialogueIgnoreUserTextSpeed", "true"),
        ):
            out = raw_case_file(name, "out")
            self.assertEqual(values_for(out, "/Script/Bacchus.BCS_GameUserSettings", key), [val], name)
        c = self.case("key_case_lowercase_soundvolume")
        out = raw_case_file("key_case_lowercase_soundvolume", "out")
        self.assertEqual(values_for(out, "/Script/Bacchus.BCS_GameUserSettings", "soundvolumemaster"), ["42"])
        self.assertEqual(values_for(out, "/Script/Bacchus.BCS_GameUserSettings", "SoundVolumeMaster"), [])
        for name, val in (("fullscreen_mode_0", "0"), ("fullscreen_mode_3", "3")):
            self.assertEqual(bcs_values(self.case(name))["FullscreenMode"], val, name)
        # Read-only file stays untouched (canary retained); UINavigation still canonical.
        c = self.case("readonly_file")
        self.assertEqual(c["input"]["settings"]["sha256"], c["output"]["settings"]["sha256"])
        self.assertEqual(c["output"]["settings"]["sha256"][:12], "53bdb01963e6")
        self.assertTrue(c["outputs_identical_to_input"]["settings"])
        self.assertEqual(c["output"]["uinav"]["sha256"], CAPTURE_UINAV_SHA)

    def test_duplicate_keys_observed(self):
        def tv(name, direction):
            return values_for(raw_case_file(name, direction), "/Script/Bacchus.BCS_GameUserSettings", "TextSpeedType")
        self.assertEqual(tv("duplicate_key_textspeed", "in"),
                         ["EBCS_TextSpeedType_Slow", "EBCS_TextSpeedType_Normal"])
        self.assertEqual(tv("duplicate_key_textspeed", "out"),
                         ["EBCS_TextSpeedType_Slow", "EBCS_TextSpeedType_Normal"])
        expected = {
            "dup_invalid_then_fast": ("Bogus", "Fast"),
            "dup_slow_then_fast": ("Slow", "Fast"),
            "dup_fast_then_slow": ("Fast", "Slow"),
            "dup_bogus_then_slow": ("Bogus", "Slow"),
        }
        for name, members in expected.items():
            want = [f"EBCS_TextSpeedType_{m}" for m in members]
            self.assertEqual(tv(name, "in"), want, name)
            self.assertEqual(tv(name, "out"), want, name)
        self.assertEqual(
            tv("dup_fast_then_bogus", "in"),
            ["EBCS_TextSpeedType_Fast", "EBCS_TextSpeedType_Bogus"],
        )
        self.assertEqual(
            tv("dup_fast_then_bogus", "out"),
            ["EBCS_TextSpeedType_Fast", "EBCS_TextSpeedType_Normal"],
        )

    def test_uinavigation_behavior(self):
        c = self.case("uinav_control_rewrite")
        self.assertEqual(c["input"]["uinav"]["sha256"], CAPTURE_UINAV_SHA)
        self.assertEqual(c["output"]["uinav"]["sha256"], CAPTURE_UINAV_SHA)
        self.assertFalse(c["rewritten"])
        c = self.case("uinav_nondefault")
        self.assertEqual(c["input"]["uinav"]["bytes"], 9084)
        self.assertEqual(c["output"]["uinav"]["sha256"], c["input"]["uinav"]["sha256"])
        self.assertEqual(c["output"]["uinav"]["sha256"][:12], "a9c42a59e683")
        raw = raw_case_file("uinav_nondefault", "out", "UINavigation")
        self.assertIn(b"DefaultInputVersion=7", raw)
        self.assertIn(b"CustomUnknownKey=hello", raw)
        c = self.case("uinav_garbage")
        self.assertEqual(c["output"]["uinav"]["bytes"], 9060)
        self.assertEqual(c["output"]["uinav"]["sha256"], CAPTURE_UINAV_SHA)
        self.assertTrue(c["rewritten"])


class TestConformance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.j = load_json(ANALYSIS / "p45_agent12_conformance.json")
        cls.g = cls.j["gvas"]
        cls.i = cls.j["ini"]

    def test_toolchain_provenance_hashes(self):
        t = self.j["toolchain"]
        self.assertEqual(t["source_sha256"], sha256_bytes((TOOLS / "p45_agent12_conformance.py").read_bytes()))
        self.assertEqual(t["driver_source_sha256"], sha256_bytes((TOOLS / "p45_agent12_p73_driver.cpp").read_bytes()))
        self.assertRegex(t["driver_exe_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(t["p12_codec_sha256"], "7330025dd32aad82cb2d6fa4215b70352f47c2b4b384631797c628f4fb61361f")
        self.assertEqual(t["p12_codec_bytes"], 81811)
        self.assertEqual(t["p73_source_count"], 14)
        self.assertRegex(t["p73_sources_sha256"], r"^[0-9a-f]{64}$")
        self.assertIn("14.2.0", t["cxx_version"])

    def test_gvas_summary_recomputed(self):
        cases = self.g["cases"]
        self.assertEqual(len(cases), 16)
        self.assertEqual(len({c["name"] for c in cases}), 16)
        all_agree = [c["name"] for c in cases if c["all_agree"]]
        sem_agree = [c["name"] for c in cases if c["semantic_agree"]]
        self.assertEqual(len(all_agree), 15)
        self.assertEqual(len(sem_agree), 16)
        self.assertEqual([c["name"] for c in cases if not c["all_agree"]], ["p12_savegame_forward_props.sav"])
        generic_ok = sum(1 for c in cases if c["p12"]["generic_ok"] and c["p73"]["generic_ok"])
        typed_ok = sum(1 for c in cases if c["p12"]["typed_ok"] and c["p73"]["typed_ok"])
        typed_fail = sum(1 for c in cases if c["p12"]["typed_ok"] is False and c["p73"]["typed_ok"] is False)
        resave = sum(1 for c in cases if c["agreements"].get("resave_bytes_equal") is True)
        self.assertEqual(generic_ok, 14)
        self.assertEqual(typed_ok, 13)
        self.assertEqual(typed_fail, 3)
        self.assertEqual(resave, 13)
        s = self.g["summary"]
        self.assertEqual(s["total"], 16)
        self.assertEqual(s["all_agree"], 15)
        self.assertEqual(s["semantic_agree"], 16)
        self.assertEqual(s["disagree"], ["p12_savegame_forward_props.sav"])
        self.assertEqual(s["semantic_disagree"], [])
        self.assertEqual(s["generic_ok_true"], 14)
        self.assertEqual(s["typed_ok_both"], 13)
        self.assertEqual(s["typed_fail_both"], 3)
        self.assertEqual(s["resave_bytes_equal_count"], 13)
        self.assertEqual(s["resave_equals_input_both"], 13)

    def test_gvas_forward_props_order_only_difference(self):
        c = next(c for c in self.g["cases"] if c["name"] == "p12_savegame_forward_props.sav")
        a = c["agreements"]
        self.assertTrue(c["semantic_agree"])
        self.assertFalse(c["all_agree"])
        self.assertFalse(a["unknown_fields_equal"])
        self.assertTrue(a["unknown_fields_set_equal"])
        self.assertTrue(a["values_equal"])
        self.assertTrue(a["resave_bytes_equal"])
        self.assertEqual(a["unknown_fields_p12"], [
            "BCS_SaveGame.FutureByte (Int8Property)",
            "BCS_SaveGame.FutureStruct (StructProperty)",
            "BCS_SaveGame.SearchState.FutureNested (IntProperty)",
        ])
        self.assertEqual(a["unknown_fields_p73"], [
            "BCS_SaveGame.SearchState.FutureNested (IntProperty)",
            "BCS_SaveGame.FutureByte (Int8Property)",
            "BCS_SaveGame.FutureStruct (StructProperty)",
        ])
        for name in ("bcs_savegame_file_version4.sav", "bcs_savegame_future_data_version.sav", "p12_file_version2.sav"):
            fc = next(x for x in self.g["cases"] if x["name"] == name)
            self.assertFalse(fc["p12"]["typed_ok"], name)
            self.assertFalse(fc["p73"]["typed_ok"], name)
            self.assertTrue(fc["semantic_agree"], name)
        self.assertFalse(next(x for x in self.g["cases"] if x["name"] == "bcs_savegame_file_version4.sav")["p12"]["generic_ok"])
        self.assertFalse(next(x for x in self.g["cases"] if x["name"] == "bcs_savegame_file_version4.sav")["p73"]["generic_ok"])
        self.assertFalse(next(x for x in self.g["cases"] if x["name"] == "p12_file_version2.sav")["p12"]["generic_ok"])
        self.assertFalse(next(x for x in self.g["cases"] if x["name"] == "p12_file_version2.sav")["p73"]["generic_ok"])
        fut = next(x for x in self.g["cases"] if x["name"] == "bcs_savegame_future_data_version.sav")
        self.assertTrue(fut["p12"]["generic_ok"] and fut["p73"]["generic_ok"])

    def test_ini_summary_recomputed(self):
        cases = self.i["cases"]
        labels = [l for c in cases for l in c["labels"]]
        self.assertEqual(sum(1 for c in cases if c["all_agree"]), 166)
        self.assertEqual(sum(1 for c in cases if c["semantic_agree"]), 173)
        self.assertEqual(sum(1 for c in cases if not c["all_agree"]), 15)
        self.assertEqual(sum(1 for c in cases if not c["semantic_agree"]), 8)
        s = self.i["summary"]
        self.assertEqual(s["unique_inputs"], 181)
        self.assertEqual(len({c["input_sha256"] for c in cases}), 181)
        self.assertEqual(s["labels_total"], 253)
        self.assertEqual(len(labels), 253)
        self.assertEqual(s["all_agree"], 166)
        self.assertEqual(s["semantic_agree"], 173)
        self.assertEqual(s["disagree_count"], 15)
        self.assertEqual(s["semantic_disagree_count"], 8)
        self.assertEqual(s["disagreement_categories"], {
            "applied_equal": 8,
            "applied_semantic_equal": 1,
            "parse_ok_agree": 2,
            "typed_ok_agree": 5,
            "unknown_keys_equal": 1,
            "unknown_keys_sorted_equal": 1,
        })
        parse_ok_true = sum(1 for c in cases if c["p12"].get("parse_ok") and c["p73"].get("parse_ok"))
        typed_both = sum(1 for c in cases if c["p12"].get("typed_ok") is True and c["p73"].get("typed_ok") is True)
        typed_fail = sum(1 for c in cases if c["p12"].get("typed_ok") is False and c["p73"].get("typed_ok") is False)
        self.assertEqual(parse_ok_true, 174)
        self.assertEqual(typed_both, 137)
        self.assertEqual(typed_fail, 32)
        self.assertEqual(s["parse_ok_true"], 174)
        self.assertEqual(s["typed_ok_both"], 137)
        self.assertEqual(s["typed_fail_both"], 32)

    def test_ini_semantic_disagreements_exact(self):
        bad = {c["id"]: c for c in self.i["cases"] if not c["semantic_agree"]}
        self.assertEqual(set(bad), {7, 14, 16, 18, 111, 117, 119, 142})
        expected_labels = {
            7: "live/bom_utf8_nondefault.in.GameUserSettings.ini",
            14: "live/bool_numeric_1_0.in.GameUserSettings.ini",
            16: "live/bool_tok_0.in.GameUserSettings.ini",
            18: "live/bool_tok_1.in.GameUserSettings.ini",
            111: "live/intpoint_lowercase.in.GameUserSettings.ini",
            117: "live/intpoint_spaces.in.GameUserSettings.ini",
            119: "live/invalid_utf8_comment.in.GameUserSettings.ini",
            142: "live/section_name_trailing_space.in.GameUserSettings.ini",
        }
        for cid, label in expected_labels.items():
            self.assertEqual(bad[cid]["labels"], [label], cid)
        # BOM and invalid UTF-8: p12 rejects at parse; p73 accepts/typed_ok; live accepts.
        for cid in (7, 119):
            self.assertFalse(bad[cid]["p12"]["parse_ok"], cid)
            self.assertTrue(bad[cid]["p73"]["parse_ok"], cid)
            self.assertTrue(bad[cid]["p73"]["typed_ok"], cid)
        # bool 0/1+ and intpoint lowercase/spaces: p12 typed fails; p73 typed ok; live accepts.
        for cid in (14, 16, 18, 111, 117):
            self.assertTrue(bad[cid]["p12"]["parse_ok"], cid)
            self.assertFalse(bad[cid]["p12"]["typed_ok"], cid)
            self.assertTrue(bad[cid]["p73"]["typed_ok"], cid)
        for cid in (111, 117):
            self.assertIn("IntPoint", bad[cid]["p12"]["typed_error"])
        for cid in (16, 18):
            self.assertIn("invalid bool", bad[cid]["p12"]["typed_error"])
        # trailing-space section: p12 foreign section (33 unknown engine keys, applied unchanged),
        # p73 trims name/injects 16 BCS keys (2396 B); live drops the bogus section.
        c = bad[142]
        a = c["agreements"]
        self.assertEqual(len(a["unknown_keys_p12"]), 33)
        self.assertEqual(a["unknown_keys_p73"], [])
        self.assertFalse(a["unknown_keys_equal"])
        self.assertFalse(a["applied_equal"])
        self.assertFalse(a["applied_semantic_equal"])
        self.assertEqual(a["applied_len_p12"], 1972)
        self.assertEqual(a["applied_len_p73"], 2396)
        self.assertEqual(len(a["applied_semantic_diffs"]), 16)
        self.assertEqual(bad[142]["p12"]["applied_sha256"], bad[142]["input_sha256"])
        live = load_json(ANALYSIS / "p45_agent12_live_matrix.json")
        lc = next(x for x in live["cases"] if x["name"] == "section_name_trailing_space")
        self.assertEqual(lc["output"]["settings"]["sha256"], BASELINE_SHA)

    def test_ini_byte_only_ordering_differences(self):
        byte_only = {c["id"]: c for c in self.i["cases"] if not c["all_agree"] and c["semantic_agree"]}
        self.assertEqual(set(byte_only), {2, 120, 121, 124, 132, 177, 179})
        for cid, c in byte_only.items():
            self.assertFalse(c["agreements"]["applied_equal"], cid)
            self.assertTrue(c["agreements"]["applied_semantic_equal"], cid)
        self.assertEqual(byte_only[2]["labels"], ["live/bacchus_defaults_key_missing.in.GameUserSettings.ini"])
        self.assertEqual(byte_only[120]["labels"], ["live/key_case_lowercase_soundvolume.in.GameUserSettings.ini"])
        self.assertEqual(byte_only[121]["labels"], ["live/key_case_lowercase_soundvolume.out.GameUserSettings.ini"])
        self.assertEqual(byte_only[124]["labels"], ["live/missing_keys_volume_and_preset.in.GameUserSettings.ini"])
        self.assertEqual(byte_only[132]["labels"], ["live/move_key_preset_initialized_missing.in.GameUserSettings.ini"])
        self.assertEqual(byte_only[177]["labels"], ["p12_static/p12_settings_gvas_keys.ini"])
        self.assertEqual(byte_only[179]["labels"], [
            "p12_static/p12_settings_minimal.ini",
            "p73_fixture/game_user_settings_minimal.ini",
        ])

    def test_ini_typed_fail_both_set(self):
        fail = sorted(c["id"] for c in self.i["cases"]
                      if c["p12"].get("typed_ok") is False and c["p73"].get("typed_ok") is False)
        names = sorted(c["labels"][0] for c in self.i["cases"]
                       if c["labels"] and c["p12"].get("typed_ok") is False and c["p73"].get("typed_ok") is False)
        self.assertEqual(len(fail), 32)
        for probe in (
            "live/bool_bad_word.in.GameUserSettings.ini",
            "live/bool_empty.in.GameUserSettings.ini",
            "live/bool_tok_on.in.GameUserSettings.ini",
            "live/enum_lowercase.in.GameUserSettings.ini",
            "live/enum_sentinel_max.in.GameUserSettings.ini",
            "live/gvas_only_float_nan.in.GameUserSettings.ini",
            "live/gvas_only_float_garbage.in.GameUserSettings.ini",
            "live/int_tok_42abc.in.GameUserSettings.ini",
            "live/intpoint_trailing_junk.in.GameUserSettings.ini",
        ):
            self.assertIn(probe, names)
        # Every typed failure is paired with parse_ok=True on both sides.
        for c in self.i["cases"]:
            if c["p12"].get("typed_ok") is False and c["p73"].get("typed_ok") is False:
                self.assertTrue(c["p12"]["parse_ok"] and c["p73"]["parse_ok"], c["id"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
