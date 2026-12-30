#!/usr/bin/env python3
"""Offline tests for agent-53's p45 real-capture vectors and verifier.

These tests need no original game binary, p12 branch or p73 C++ build: they
validate the committed capture manifest/hashes/layout invariants and run the
verifier in ``--captures-only`` mode. Full exe + p12/p73 conformance is run by
``tools/rev/p45_agent53_verify.py`` and recorded in
``analysis/rev/p45_agent53_verification.json``.

Run from the repo root or anywhere:

    python tests/rev/test_p45_agent53_vectors.py
    python -m unittest discover -s tests/rev -p test_p45_agent53_vectors.py
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_DIR = REPO_ROOT / "tests" / "rev" / "p45_agent53_vectors"
VERIFY_SCRIPT = REPO_ROOT / "tools" / "rev" / "p45_agent53_verify.py"
HARNESS_SRC = REPO_ROOT / "tools" / "rev" / "p45_agent53_cpp_harness.cpp"

SHA_640 = "f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7"
SHA_1280 = "c9d5053983b93a91342f49416c24c2ed1115ea95cfada1afb656bd09d49fab5f"
SHA_UINAV = "1ebb2aef795b99213497c0bf13880278651fdb5cf1a7bfc27205bd336dd1660d"

SCALABILITY = [
    ("sg.ResolutionQuality", "100"),
    ("sg.ViewDistanceQuality", "1"),
    ("sg.AntiAliasingQuality", "1"),
    ("sg.ShadowQuality", "1"),
    ("sg.GlobalIlluminationQuality", "1"),
    ("sg.ReflectionQuality", "1"),
    ("sg.PostProcessQuality", "1"),
    ("sg.TextureQuality", "1"),
    ("sg.EffectsQuality", "3"),
    ("sg.FoliageQuality", "1"),
    ("sg.ShadingQuality", "1"),
    ("sg.LandscapeQuality", "1"),
]
BCS_OBSERVED = [
    "TextSpeedType",
    "SoundVolumeMaster",
    "SoundVolumeBGM",
    "SoundVolumeSE",
    "SoundVolumeVoice",
    "LookSensitivityMouse",
    "LookSensitivityGamepad",
    "bSpecialScreenEffect",
    "SearchFieldOfView",
    "SearchMoveSpeedPercent",
    "bInvertLookYMouse",
    "bInvertLookYGamepad",
    "MoveKeyPreset",
    "BorderlessRenderResolution",
    "bBacchusDefaultsApplied",
    "bMoveKeyPresetInitialized",
]
BCS_INHERITED = [
    "bUseVSync",
    "bUseDynamicResolution",
    "ResolutionSizeX",
    "ResolutionSizeY",
    "LastUserConfirmedResolutionSizeX",
    "LastUserConfirmedResolutionSizeY",
    "FullscreenMode",
    "LastConfirmedFullscreenMode",
    "PreferredFullscreenMode",
    "DisplayID",
    "DisplayIndex",
    "LastUserConfirmedDisplayID",
    "LastUserConfirmedDisplayIndex",
    "Version",
    "AudioQualityLevel",
    "LastConfirmedAudioQualityLevel",
    "FrameRateLimit",
    "DynamicResolutionFrameTarget",
    "DesiredScreenWidth",
    "DesiredScreenHeight",
    "LastUserConfirmedDesiredScreenWidth",
    "LastUserConfirmedDesiredScreenHeight",
    "LastRecommendedScreenWidth",
    "LastRecommendedScreenHeight",
    "LastCPUBenchmarkResult",
    "LastGPUBenchmarkResult",
    "LastGPUBenchmarkMultiplier",
    "bUseHDRDisplayOutput",
    "bUseHDRDisplayCalibration",
    "HDRDisplayOutputNits",
    "HDRPaperWhiteNits",
    "HDRUILuminanceNits",
    "bIsHDRUILuminanceSeparate",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_crlf_ini(raw: bytes):
    lines = raw.split(b"\r\n")
    if lines and lines[-1] == b"":
        lines = lines[:-1]
    sections: list[tuple[str, list[tuple[str, str]]]] = []
    cur: list[tuple[str, str]] | None = None
    for line_b in lines:
        line = line_b.decode("utf-8")
        if line.startswith("[") and line.endswith("]"):
            cur = []
            sections.append((line[1:-1], cur))
        elif line and not line.startswith(";") and not line.startswith("#"):
            assert cur is not None
            key, sep, value = line.partition("=")
            assert sep == "="
            cur.append((key, value))
    return [x.decode("utf-8") for x in lines], sections


class CaptureVectorsTest(unittest.TestCase):
    def test_manifest_and_hashes(self) -> None:
        manifest = json.loads((VECTORS_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], "p45_agent53_capture_manifest_v1")
        self.assertEqual(
            manifest["provenance"]["exe_sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        expected = {
            "capture_640x360_GameUserSettings.ini": (SHA_640, 1932),
            "capture_1280x720_GameUserSettings.ini": (SHA_1280, 1932),
            "capture_UINavigation.ini": (SHA_UINAV, 9060),
        }
        for name, (digest, size) in expected.items():
            path = VECTORS_DIR / name
            self.assertTrue(path.is_file(), name)
            self.assertEqual(path.stat().st_size, size, name)
            self.assertEqual(sha256(path), digest, name)
            meta = manifest["files"][name]
            self.assertEqual(meta["sha256"], digest, name)
            self.assertEqual(meta["bytes"], size, name)
            self.assertFalse(path.read_bytes().startswith(b"\xef\xbb\xbf"), name)

    def test_committed_files_are_small_text_only(self) -> None:
        files = sorted(p for p in VECTORS_DIR.iterdir() if p.is_file())
        self.assertEqual(
            [p.name for p in files],
            [
                "capture_1280x720_GameUserSettings.ini",
                "capture_640x360_GameUserSettings.ini",
                "capture_UINavigation.ini",
                "manifest.json",
            ],
        )
        for path in files:
            self.assertIn(path.suffix, (".ini", ".json"))
            self.assertLess(path.stat().st_size, 16384)

    def test_640_capture_layout_and_exact_values(self) -> None:
        raw = (VECTORS_DIR / "capture_640x360_GameUserSettings.ini").read_bytes()
        self.assertEqual(raw.count(b"\r\n"), 72)
        self.assertEqual(raw.count(b"\n"), 72)
        self.assertEqual(raw.count(b"\r"), 72)
        self.assertTrue(raw.endswith(b"\r\n"))
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
        lines, sections = parse_crlf_ini(raw)
        self.assertEqual(len(lines), 72)
        self.assertEqual(lines[0], ";METADATA=(Diff=true, UseCommands=true)")
        self.assertEqual(sum(1 for line in lines if line == ""), 4)
        self.assertEqual(
            [name for name, _ in sections],
            [
                "ScalabilityGroups",
                "/Script/Bacchus.BCS_GameUserSettings",
                "/Script/Engine.GameUserSettings",
                "/Script/Bacchus.BCS_UserSettingsSubsystem",
            ],
        )
        sec = dict(sections)
        self.assertEqual(sec["ScalabilityGroups"], SCALABILITY)
        bcs = sec["/Script/Bacchus.BCS_GameUserSettings"]
        self.assertEqual(len(bcs), 49)
        self.assertEqual([k for k, _ in bcs[:16]], BCS_OBSERVED)
        self.assertEqual([k for k, _ in bcs[16:]], BCS_INHERITED)
        self.assertEqual(BCS_OBSERVED + BCS_INHERITED, [k for k, _ in bcs])
        bcs_map = dict(bcs)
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
            "LastUserConfirmedResolutionSizeX": "640",
            "LastUserConfirmedResolutionSizeY": "360",
            "FullscreenMode": "1",
            "LastConfirmedFullscreenMode": "1",
            "PreferredFullscreenMode": "1",
            "DisplayID": "",
            "DisplayIndex": "-1",
            "LastUserConfirmedDisplayID": "",
            "LastUserConfirmedDisplayIndex": "-1",
            "Version": "5",
            "AudioQualityLevel": "0",
            "LastConfirmedAudioQualityLevel": "0",
            "FrameRateLimit": "30.000000",
            "DynamicResolutionFrameTarget": "0.000000",
            "DesiredScreenWidth": "1280",
            "DesiredScreenHeight": "720",
            "LastUserConfirmedDesiredScreenWidth": "1280",
            "LastUserConfirmedDesiredScreenHeight": "720",
            "LastRecommendedScreenWidth": "-1.000000",
            "LastRecommendedScreenHeight": "-1.000000",
            "LastCPUBenchmarkResult": "-1.000000",
            "LastGPUBenchmarkResult": "-1.000000",
            "LastGPUBenchmarkMultiplier": "1.000000",
            "bUseHDRDisplayOutput": "False",
            "bUseHDRDisplayCalibration": "False",
            "HDRDisplayOutputNits": "1000",
            "HDRPaperWhiteNits": "203.000000",
            "HDRUILuminanceNits": "203.000000",
            "bIsHDRUILuminanceSeparate": "False",
        }
        self.assertEqual(bcs_map, expected_bcs)
        self.assertEqual([k for k, _ in bcs].index("Version"), 29)
        self.assertEqual(sec["/Script/Engine.GameUserSettings"], [("bUseDesiredScreenHeight", "False")])
        self.assertEqual(
            sec["/Script/Bacchus.BCS_UserSettingsSubsystem"],
            [("LastWindowTitle", "Drunken Goddess Reflux")],
        )

    def test_1280_capture_differs_only_in_four_resolution_lines(self) -> None:
        a = (VECTORS_DIR / "capture_640x360_GameUserSettings.ini").read_bytes().split(b"\r\n")
        b = (VECTORS_DIR / "capture_1280x720_GameUserSettings.ini").read_bytes().split(b"\r\n")
        self.assertEqual(len(a), len(b))
        diffs = [(i, x, y) for i, (x, y) in enumerate(zip(a, b), 1) if x != y]
        self.assertEqual(
            diffs,
            [
                (35, b"ResolutionSizeX=640", b"ResolutionSizeX=853"),
                (36, b"ResolutionSizeY=360", b"ResolutionSizeY=640"),
                (37, b"LastUserConfirmedResolutionSizeX=640", b"LastUserConfirmedResolutionSizeX=853"),
                (38, b"LastUserConfirmedResolutionSizeY=360", b"LastUserConfirmedResolutionSizeY=640"),
            ],
        )

    def test_uinavigation_capture_layout(self) -> None:
        raw = (VECTORS_DIR / "capture_UINavigation.ini").read_bytes()
        self.assertEqual(raw.count(b"\r\n"), 5)
        lines, sections = parse_crlf_ini(raw)
        self.assertEqual(len(lines), 5)
        self.assertEqual(lines[0], ";METADATA=(Diff=true, UseCommands=true)")
        self.assertEqual([name for name, _ in sections], ["/Script/UINavigation.UINavDefaultInputSettings"])
        keys = sections[0][1]
        self.assertEqual(len(keys), 2)
        self.assertEqual([k for k, _ in keys], ["DefaultEnhancedInputMappings", "DefaultInputVersion"])
        self.assertEqual(keys[1][1], "0")
        self.assertIn('IMC_Menu.IMC_Menu', keys[0][1])

    def test_verifier_captures_only_mode_passes(self) -> None:
        self.assertTrue(VERIFY_SCRIPT.is_file())
        with tempfile.TemporaryDirectory(prefix="p45_agent53_test_") as td:
            out = Path(td) / "captures_only.json"
            cp = subprocess.run(
                [sys.executable, str(VERIFY_SCRIPT), "--captures-only", "--out", str(out)],
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
            result = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(result["summary"]["status"], "pass")
            self.assertEqual(result["summary"]["failure_count"], 0)
            self.assertEqual(result["failures"], [])
            self.assertEqual(result["captures"]["status"], "pass")
            self.assertEqual(len(result["captures"]["files"]), 3)
            self.assertEqual(len(result["captures"]["diff_640_vs_1280"]), 4)

    def test_harness_source_has_required_commands(self) -> None:
        self.assertTrue(HARNESS_SRC.is_file())
        src = HARNESS_SRC.read_text(encoding="utf-8")
        for token in (
            "cmd_defaults",
            "cmd_paths",
            "cmd_apply",
            "cmd_ini",
            "cmd_sav",
            "ini-quiet",
            "bcs_game_user_settings_from_ini",
            "apply_bcs_game_user_settings_to_ini",
            "load_bcs_savegame_file",
            "save_bcs_savegame_file",
        ):
            self.assertIn(token, src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
