"""Unit tests for tools/input/ps4_mapping.py (c07 DS4 mapping generator).

Run with:
  python -m unittest discover -s tools/input -p "test_*.py" -v

Tests that need the real shipped Steam Input VDFs locate the original cache
the same way test_extract_manifest.py does and are skipped when it is absent.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))

import ps4_mapping as pm  # noqa: E402

STEAMINPUT_SUBPATH = Path("PUKEY_GODDESS_SHOT_TRICK") / "Config" / "SteamInput"
MANIFEST_NAME = "game_actions_4150720.vdf"
COMMITTED_JSON = REPO_ROOT / "analysis" / "input" / "ps4_mapping.json"
D07_MANIFEST_JSON = REPO_ROOT / "data" / "input" / "steaminput_manifest.json"


def find_steaminput_dir() -> Path | None:
    candidates = []
    env = __import__("os").environ.get("DG_ORIGINAL_CACHE")
    if env:
        candidates.append(Path(env))
    candidates.append(Path(r"C:\dgps4-cache\original"))
    candidates.append(REPO_ROOT.parent / "dgps4-cache" / "original")
    for root in candidates:
        for sub in (root / STEAMINPUT_SUBPATH, root / "Config" / "SteamInput", root):
            if (sub / MANIFEST_NAME).is_file():
                return sub
    return None


CACHE_DIR = find_steaminput_dir()


class PureMappingPayloadTests(unittest.TestCase):
    """Checks that only need the committed derived JSON (no game cache)."""

    def setUp(self) -> None:
        self.assertTrue(COMMITTED_JSON.is_file(), f"missing {COMMITTED_JSON}")
        self.mapping = json.loads(COMMITTED_JSON.read_text(encoding="utf-8"))

    def test_schema_and_status(self) -> None:
        self.assertEqual(self.mapping["schema"], pm.SCHEMA)
        self.assertEqual(self.mapping["task"], "c07")
        self.assertEqual(self.mapping["generated_by"], "tools/input/ps4_mapping.py")

    def test_committed_json_self_validates(self) -> None:
        pm.validate_mapping(self.mapping)

    def test_two_action_sets_21_actions(self) -> None:
        sets = {s["name"]: s for s in self.mapping["action_sets"]}
        self.assertEqual(list(sets), ["GameControls", "SearchControls"])
        self.assertEqual(len(sets["GameControls"]["actions"]), 10)
        self.assertEqual(len(sets["SearchControls"]["actions"]), 11)
        self.assertEqual(sum(len(s["actions"]) for s in self.mapping["action_sets"]), 21)

    def test_coverage_checklist_is_complete_and_checked(self) -> None:
        checklist = self.mapping["coverage"]["checklist"]
        self.assertEqual(len(checklist), 22)
        for item in checklist:
            self.assertTrue(item.startswith("[x] "), item)
        self.assertEqual(self.mapping["coverage"]["vdf_actions_covered"], 21)
        self.assertEqual(self.mapping["coverage"]["vdf_bindings_total"], 25)
        self.assertEqual(self.mapping["coverage"]["vdf_bindings_mapped_to_ds4"], 25)
        self.assertEqual(self.mapping["coverage"]["vdf_actions_analog"], 3)
        self.assertEqual(self.mapping["coverage"]["vdf_actions_digital"], 18)

    def test_physical_buttons_have_openorbis_masks(self) -> None:
        mapped = self.mapping["ds4_controls"]["mapped_controls"]
        self.assertEqual(len(mapped), 11)
        for entry in mapped:
            if entry["kind"] == "button":
                mask = int(entry["openorbis_mask_hex"], 16)
                self.assertGreater(mask, 0)
                self.assertEqual(mask.bit_count(), 1, entry)
                self.assertEqual(entry["bit"], mask.bit_length() - 1)
                self.assertTrue(entry["openorbis_constant"].startswith("ORBIS_PAD_BUTTON_"))
                self.assertIn("state.buttons", entry["openorbis_read"])

    def test_no_invented_bindings_for_unbound_controls(self) -> None:
        vdf_sources = {
            b["vdf_source"] for s in self.mapping["action_sets"] for a in s["actions"] for b in a["bindings"]
        }
        for entry in self.mapping["ds4_controls"]["unbound_controls"]:
            self.assertEqual(entry["status"], "unbound_in_all_shipped_vdfs")
            source = entry["vdf_source"].split(" ", 1)[0]
            self.assertNotIn(source, vdf_sources)
            self.assertIn("port_policy", entry)
        self.assertEqual(len(self.mapping["ds4_controls"]["unbound_controls"]), 9)
        self.assertEqual(len(self.mapping["ds4_controls"]["unavailable_system_buttons"]), 1)

    def test_deadzone_and_repeat_policy_matches_d07(self) -> None:
        proc = self.mapping["input_processing"]
        self.assertEqual(proc["sticks"]["inner_deadzone"], 0.20)
        self.assertEqual(proc["sticks"]["outer_deadzone"], 0.95)
        self.assertEqual(proc["left_stick_as_dpad"]["threshold"], 0.50)
        self.assertEqual(proc["triggers"]["deadzone"], 0.10)
        hr = self.mapping["hold_repeat"]["defaults"]
        self.assertEqual(hr["repeat_delay_frames"], 12)
        self.assertEqual(hr["repeat_interval_frames"], 4)
        self.assertEqual(hr["at_60hz"]["delay_ms"], 200.0)
        self.assertEqual(hr["at_60hz"]["interval_ms"], 66.667)

    def test_openorbis_masks_are_literal_citations(self) -> None:
        ds4 = self.mapping["ds4_controls"]
        entries = ds4["mapped_controls"] + ds4["unbound_controls"]
        masks = {
            e["openorbis_constant"]: e["openorbis_mask_hex"]
            for e in entries
            if (e.get("openorbis_constant") or "").startswith("ORBIS_PAD_BUTTON_")
        }
        self.assertEqual(masks["ORBIS_PAD_BUTTON_L3"], "0x00000002")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_R3"], "0x00000004")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_OPTIONS"], "0x00000008")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_UP"], "0x00000010")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_RIGHT"], "0x00000020")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_DOWN"], "0x00000040")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_LEFT"], "0x00000080")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_L2"], "0x00000100")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_R2"], "0x00000200")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_L1"], "0x00000400")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_R1"], "0x00000800")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_TRIANGLE"], "0x00001000")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_CIRCLE"], "0x00002000")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_CROSS"], "0x00004000")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_SQUARE"], "0x00008000")
        self.assertEqual(masks["ORBIS_PAD_BUTTON_TOUCH_PAD"], "0x00100000")

    def test_every_mapped_binding_has_citation_fields(self) -> None:
        for s in self.mapping["action_sets"]:
            for action in s["actions"]:
                self.assertTrue(action["covered"], action["name"])
                self.assertIsNotNone(action["logical_action"], action["name"])
                self.assertTrue(action["bindings"], action["name"])
                for b in action["bindings"]:
                    self.assertTrue(b["openorbis_read"])
                    self.assertTrue(b["openorbis_ref"])
                    self.assertIn("Pad.h" if "Pad.h" in b["openorbis_ref"] else "pad.h", b["openorbis_ref"])
                    self.assertTrue(b["processing_rule"])

    def test_d07_manifest_cross_check(self) -> None:
        self.assertTrue(D07_MANIFEST_JSON.is_file(), D07_MANIFEST_JSON)
        d07 = json.loads(D07_MANIFEST_JSON.read_text(encoding="utf-8"))
        self.assertEqual(len(d07["controller_files"]), 9)
        self.assertEqual(len(d07["canonical_bindings"]), 25)
        self.assertEqual(len(d07["configurations"]), 9)
        d07_ps4 = next(c for c in d07["controller_files"] if c["file"] == "ps4_controller.vdf")
        src = self.mapping["source"]
        self.assertEqual(src["manifest"]["file"], d07["source"]["manifest_file"])
        self.assertEqual(src["manifest"]["sha256"], d07["source"]["manifest_sha256"])
        self.assertEqual(src["controller"]["bytes"], d07_ps4["bytes"])
        self.assertEqual(src["controller"]["sha256"], d07_ps4["sha256"])
        self.assertEqual(src["vdf_equivalence"]["controller_vdfs_checked"], 9)

    def test_vdf_equivalence_lists_all_nine_controller_vdfs(self) -> None:
        eq = self.mapping["source"]["vdf_equivalence"]
        self.assertEqual(eq["controller_vdfs_checked"], 9)
        self.assertTrue(eq["all_canonical_bindings_equal_to_ps4"])
        extras = eq["extra_non_game_bindings"]
        self.assertEqual(sorted(extras), ["steam_controller_2026.vdf", "steam_deck_controller.vdf"])
        for rows in extras.values():
            self.assertEqual(len(rows), 2)
            for row in rows:
                self.assertEqual(row["source"], "right_trackpad")
                self.assertEqual(row["binding"], "mouse_button LEFT")

    def test_hardware_verification_requirements_are_present(self) -> None:
        impl = self.mapping["openorbis_implementation"]
        self.assertGreaterEqual(len(impl["hardware_verification_required"]), 4)
        blob = " ".join(impl["hardware_verification_required"])
        self.assertIn("scePadReadState", blob)
        self.assertIn("Cross", blob)
        blockers = " ".join(self.mapping["hypotheses_and_blockers"])
        self.assertIn("hardware", blockers.lower())


@unittest.skipIf(CACHE_DIR is None, "original game cache not available")
class RealVdfCacheTests(unittest.TestCase):
    """Checks against the real extracted original Steam Input VDFs."""

    def test_build_validate_all_equal_and_cross_check_d07(self) -> None:
        mapping = pm.build_mapping(CACHE_DIR)
        pm.validate_mapping(mapping)
        self.assertEqual(mapping["coverage"]["vdf_actions_covered"], 21)
        self.assertEqual(mapping["coverage"]["vdf_bindings_total"], 25)
        self.assertEqual(mapping["source"]["vdf_equivalence"]["controller_vdfs_checked"], 9)
        self.assertTrue(mapping["source"]["vdf_equivalence"]["all_canonical_bindings_equal_to_ps4"])

        d07 = json.loads(D07_MANIFEST_JSON.read_text(encoding="utf-8"))
        self.assertEqual(mapping["source"]["manifest"]["sha256"], d07["source"]["manifest_sha256"])
        # Every d07 canonical binding has a corresponding DS4 binding entry.
        ps4_rows = {
            (b["preset"], b["vdf_source"], b["vdf_binding_kind"], b.get("direction", "none"), b.get("vdf_activator"))
            for s in mapping["action_sets"]
            for a in s["actions"]
            for b in a["bindings"]
        }
        d07_rows = {
            (b["preset"], b["source"], b["kind"], b.get("direction", "none"), b.get("activator"))
            for b in d07["canonical_bindings"]
        }
        # d07 kind names are normalized differently; compare preset/source counts.
        ps4_counts = sorted((p, s) for p, s, *_ in ps4_rows)
        d07_counts = sorted((p, s) for p, s, *_ in d07_rows)
        self.assertEqual(ps4_counts, d07_counts)

    def test_committed_json_matches_fresh_build(self) -> None:
        fresh = pm.render_json(pm.build_mapping(CACHE_DIR)).encode("utf-8")
        committed = COMMITTED_JSON.read_bytes()
        self.assertEqual(committed, fresh, "rerun: python tools/input/ps4_mapping.py")

    def test_check_cli_passes_for_committed_json(self) -> None:
        self.assertEqual(pm.main(["--check", "--steaminput-dir", str(CACHE_DIR)]), 0)

    def test_synthetic_missing_action_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp)
            for f in CACHE_DIR.iterdir():
                if f.is_file():
                    shutil.copy2(f, dst / f.name)
            manifest = dst / MANIFEST_NAME
            text = manifest.read_text(encoding="utf-8")
            self.assertIn("Interact", text)
            # Rename only the logical action key in the manifest so the PS4
            # binding references an action the manifest no longer defines.
            modified = text.replace('"Interact"', '"Interact_Renamed"')
            self.assertNotEqual(modified, text)
            manifest.write_text(modified, encoding="utf-8")
            with self.assertRaises((pm.MappingError, pm.vdf.VdfError)):
                pm.build_mapping(dst)

    def test_synthetic_wrong_activator_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp)
            for f in CACHE_DIR.iterdir():
                if f.is_file():
                    shutil.copy2(f, dst / f.name)
            ps4 = dst / "ps4_controller.vdf"
            text = ps4.read_text(encoding="utf-8")
            self.assertIn("Full_Press", text)
            ps4.write_text(text.replace("Full_Press", "Soft_Press"), encoding="utf-8")
            with self.assertRaises(pm.MappingError):
                pm.build_mapping(dst)

    def test_cli_check_detects_stale_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stale = Path(tmp) / "stale.json"
            stale.write_text("{}\n", encoding="utf-8")
            self.assertEqual(
                pm.main(["--check", "--steaminput-dir", str(CACHE_DIR), "--out", str(stale)]), 1
            )
            fresh = Path(tmp) / "fresh.json"
            self.assertEqual(
                pm.main(["--steaminput-dir", str(CACHE_DIR), "--out", str(fresh)]), 0
            )
            self.assertEqual(
                pm.main(["--check", "--steaminput-dir", str(CACHE_DIR), "--out", str(fresh)]), 0
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
