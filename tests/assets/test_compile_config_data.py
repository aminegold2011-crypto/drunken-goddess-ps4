#!/usr/bin/env python3
"""Determinism, schema and referential-integrity tests for task x11 config bundles.

Run from the repository root:

  python tests/assets/test_compile_config_data.py -v
  python -m unittest discover -s tests/assets -p "test_compile_config_data.py" -v

The tests are stdlib-only and use the committed clean-room sources and compiled
payloads under data/config/, schemas/config/ and analysis/config/. No original
game files are required or read.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
for _p in (str(TOOLS_ASSETS),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import compile_config_data as ccd  # noqa: E402

TOOL = TOOLS_ASSETS / "compile_config_data.py"
BUILD_TOOL = TOOLS_ASSETS / "build_manifest.py"
VALIDATOR_TOOL = REPO_ROOT / "tools" / "ps4" / "validate_asset_manifest.py"
FIXED_UTC = "2026-12-29T00:00:00Z"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(rel: str):
    return json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))


def payload_bytes(dataset: str) -> bytes:
    return (REPO_ROOT / ccd.DATASET_SPECS[dataset]["payload_file"]).read_bytes()


class CompileOutputTests(unittest.TestCase):
    def test_committed_outputs_match_compiler(self):
        _, outputs = ccd.compile_outputs(REPO_ROOT)
        self.assertEqual(
            sorted(outputs),
            sorted(
                [ccd.DATASET_SPECS[d]["payload_file"] for d in ccd.DATASET_ORDER]
                + [ccd.INDEX_FILE, ccd.FRAGMENT_FILE]
            ),
        )
        for rel, expected in sorted(outputs.items()):
            path = REPO_ROOT / rel
            self.assertTrue(path.is_file(), f"missing committed output {rel}")
            self.assertEqual(
                path.read_bytes(), expected, f"{rel} differs from compiler output"
            )

    def test_check_cli_succeeds(self):
        proc = subprocess.run(
            [sys.executable, str(TOOL), "--check"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("OK: 7 outputs match compiled bytes", proc.stdout)

    def test_check_cli_detects_missing_and_modified_files(self):
        outputs = {"data/config/example.json": b"alpha\n"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with mock.patch.object(
                ccd, "compile_outputs", return_value=({}, outputs)
            ):
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
                    io.StringIO()
                ):
                    self.assertEqual(
                        ccd.main(["--repo-root", str(root), "--check"]), 1
                    )
                    target = root / "data" / "config" / "example.json"
                    target.parent.mkdir(parents=True)
                    target.write_bytes(b"beta\n")
                    self.assertEqual(
                        ccd.main(["--repo-root", str(root), "--check"]), 1
                    )
                    target.write_bytes(b"alpha\n")
                    self.assertEqual(
                        ccd.main(["--repo-root", str(root), "--check"]), 0
                    )

    def test_compile_outputs_are_deterministic_across_runs(self):
        # fix01 (agent-40): the WIP boot_sequence.cpp edit initially left
        # committed provenance hashes stale. Compiling the same sources twice
        # (with --check in between) must produce byte-identical payloads,
        # index and fragment, with no run-dependent fields and no absolute
        # checkout path embedded in provenance.
        _, first = ccd.compile_outputs(REPO_ROOT)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            self.assertEqual(ccd.main(["--repo-root", str(REPO_ROOT), "--check"]), 0)
        _, second = ccd.compile_outputs(REPO_ROOT)
        self.assertEqual(sorted(first), sorted(second))
        for rel in sorted(first):
            self.assertEqual(first[rel], second[rel], rel)
        index = json.loads(first[ccd.INDEX_FILE].decode("utf-8"))
        self.assertTrue(index["build"]["deterministic"])
        self.assertNotIn("generated_at", index["build"])
        self.assertNotIn("timestamp", index["build"])
        self.assertNotIn(str(REPO_ROOT), first[ccd.INDEX_FILE].decode("utf-8"))
        self.assertNotIn(str(REPO_ROOT), first[ccd.FRAGMENT_FILE].decode("utf-8"))

    def test_outputs_are_canonical_utf8_json(self):
        for dataset in ccd.DATASET_ORDER:
            raw = payload_bytes(dataset)
            self.assertTrue(raw.endswith(b"\n"), dataset)
            self.assertNotIn(b"\r\n", raw, dataset)
            parsed = json.loads(raw.decode("utf-8"))
            self.assertEqual(ccd.canonical_bytes(parsed), raw, dataset)
            self.assertEqual(parsed["dataset"], dataset)
            self.assertEqual(parsed["schema"], ccd.DATASET_SPECS[dataset]["schema_id"])
            self.assertEqual(parsed["generator"], ccd.GENERATOR)
            self.assertEqual(parsed["generator_version"], ccd.GENERATOR_VERSION)
        raw_fragment = (REPO_ROOT / ccd.FRAGMENT_FILE).read_bytes()
        self.assertEqual(
            ccd.canonical_bytes(json.loads(raw_fragment.decode("utf-8"))), raw_fragment
        )
        raw_index = (REPO_ROOT / ccd.INDEX_FILE).read_bytes()
        self.assertEqual(
            ccd.canonical_bytes(json.loads(raw_index.decode("utf-8"))), raw_index
        )

    def test_index_matches_payload_files_and_sources(self):
        index = read_json(ccd.INDEX_FILE)
        self.assertEqual(index["schema"], "dg.config.index/1")
        self.assertEqual(index["fragment"], ccd.FRAGMENT_FILE)
        self.assertEqual(
            [item["dataset"] for item in index["datasets"]], ccd.DATASET_ORDER
        )
        for item in index["datasets"]:
            dataset = item["dataset"]
            spec = ccd.DATASET_SPECS[dataset]
            raw = payload_bytes(dataset)
            self.assertEqual(item["payload_file"], spec["payload_file"])
            self.assertEqual(item["schema_file"], spec["schema_file"])
            self.assertEqual(item["asset_path"], spec["asset_path"])
            self.assertEqual(item["schema"], spec["schema_id"])
            self.assertEqual(item["residency"], spec["residency"])
            self.assertEqual(item["priority"], spec["priority"])
            self.assertEqual(item["bytes"], len(raw))
            self.assertEqual(item["sha256"], sha256_bytes(raw))
        self.assertGreater(len(index["sources"]), 10)
        for source in index["sources"]:
            data = (REPO_ROOT / source["path"]).read_bytes()
            self.assertEqual(source["bytes"], len(data), source["path"])
            self.assertEqual(source["sha256"], sha256_bytes(data), source["path"])
        self.assertTrue(index["build"]["deterministic"])
        self.assertTrue(index["build"]["schema_validated"])
        self.assertFalse(index["build"]["embeds_original_game_files"])

    def test_committed_payloads_validate_against_schemas(self):
        for dataset in ccd.DATASET_ORDER:
            schema_path = REPO_ROOT / ccd.DATASET_SPECS[dataset]["schema_file"]
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            self.assertEqual(
                schema["$schema"], "https://json-schema.org/draft/2020-12/schema"
            )
            self.assertIn("$id", schema)
            payload = read_json(ccd.DATASET_SPECS[dataset]["payload_file"])
            errors = ccd.validate_schema(payload, schema)
            self.assertEqual(errors, [], f"{dataset}: {errors[:5]}")

    def test_provenance_hashes_match_current_sources(self):
        for dataset in ccd.DATASET_ORDER:
            payload = read_json(ccd.DATASET_SPECS[dataset]["payload_file"])
            prov = payload["provenance"]
            self.assertGreaterEqual(len(prov["sources"]), 1)
            for ref in prov["sources"]:
                data = (REPO_ROOT / ref["path"]).read_bytes()
                self.assertEqual(ref["bytes"], len(data), ref["path"])
                self.assertEqual(ref["sha256"], sha256_bytes(data), ref["path"])
            self.assertTrue(prov["notes"])

    def test_schema_rejects_tampering(self):
        def errors_for(dataset, mutate):
            payload = copy.deepcopy(
                read_json(ccd.DATASET_SPECS[dataset]["payload_file"])
            )
            mutate(payload)
            schema = json.loads(
                (REPO_ROOT / ccd.DATASET_SPECS[dataset]["schema_file"]).read_text(
                    encoding="utf-8"
                )
            )
            return ccd.validate_schema(payload, schema)

        def drop_dataset(p):
            del p["dataset"]

        def add_unknown(p):
            p["unexpected"] = 1

        def wrong_schema(p):
            p["schema"] = "dg.config.other/1"

        for dataset in ccd.DATASET_ORDER:
            for mutate in (drop_dataset, add_unknown, wrong_schema):
                self.assertTrue(
                    errors_for(dataset, mutate), f"{dataset}: mutation not rejected"
                )

        self.assertTrue(
            errors_for("input_map", lambda p: p["logical_actions"][0].__setitem__("id", "Bad Id!"))
        )
        self.assertTrue(
            errors_for("input_map", lambda p: p["input_config_defaults"].__setitem__("stick_deadzone", 2.0))
        )
        self.assertTrue(
            errors_for("input_map", lambda p: p["cross_references"]["checks"].__setitem__("binding_count_matches_source_coverage", False))
        )

        def bad_audio_path(p):
            key = sorted(p["assets"])[0]
            p["assets"][key]["x02_logical_path"] = "audio/BAD PATH"

        def bad_audio_src(p):
            p["cues"]["CS_Battle_Draw"]["src"] = "ZZ"

        def bad_sound_class(p):
            p["sound_classes"]["SC_BGM"]["parent"] = 3

        for mutate in (bad_audio_path, bad_audio_src, bad_sound_class):
            self.assertTrue(errors_for("audio_cues", mutate))

        self.assertTrue(
            errors_for("boot_config", lambda p: p["events"].__setitem__("kNavigateUp", 999))
        )
        self.assertTrue(
            errors_for(
                "boot_config",
                lambda p: p["notice_text"].__setitem__("heading_key", "SYS_STARTUP_000"),
            )
        )
        self.assertTrue(
            errors_for(
                "boot_config",
                lambda p: p["logo_variant_rule"]["switch_cases"].__setitem__("zh-Hant", "SC"),
            )
        )
        self.assertTrue(
            errors_for(
                "boot_config",
                lambda p: p["notice_timeline"].__setitem__("total_seconds", 1.5),
            )
        )
        self.assertTrue(
            errors_for(
                "boot_config",
                lambda p: p["question_resolution"][0].__setitem__("status", "unknown"),
            )
        )
        self.assertTrue(
            errors_for(
                "boot_config",
                lambda p: p["timing_seconds"].__setitem__("logo_fallback_duration_seconds", 1.5),
            )
        )
        self.assertTrue(
            errors_for("boot_config", lambda p: p["languages"][0].__setitem__("display_key", "bad"))
        )
        self.assertTrue(
            errors_for("save_schema", lambda p: p["schemas"]["user_settings"].__setitem__("schema_version", 1))
        )
        self.assertTrue(
            errors_for("save_schema", lambda p: p["schemas"]["user_settings"]["fields"][0].__setitem__("type", "bogus"))
        )
        self.assertTrue(
            errors_for("save_schema", lambda p: p["format_compatibility"].__setitem__("compatible_with_original_saves", True))
        )
        self.assertTrue(
            errors_for("replay_version", lambda p: p["header_defaults"]["input_config"].__setitem__("stick_deadzone", 2.0))
        )
        self.assertTrue(
            errors_for("replay_version", lambda p: p["formats"]["binary"].__setitem__("end_magic_hex", "00"))
        )


class InputMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = read_json("data/config/input_map.json")
        cls.replay = read_json("data/config/replay_version.json")

    def test_logical_actions_cover_control_map_and_action_sets(self):
        actions = self.p["logical_actions"]
        ids = [a["id"] for a in actions]
        self.assertEqual(len(actions), 15)
        self.assertEqual(len(set(ids)), 15)
        for action in actions:
            self.assertEqual(set(action), set(ccd.INPUT_ACTION_KEYS))
            for control in action["ps4_controls"]:
                if control["layout_field"] is not None:
                    self.assertRegex(control["layout_field"], r"^[a-z][a-z0-9_]*$")
                    self.assertRegex(control["mask"], r"^0x[0-9A-F]{8}$")
                if control["sdk_button"] is not None:
                    self.assertRegex(control["sdk_button"], r"^[A-Z][A-Z0-9_]*$")
        action_logicals = {
            a["logical_action"]
            for s in self.p["action_sets"]
            for a in s["actions"]
        }
        self.assertGreaterEqual(len(action_logicals), 1)
        self.assertEqual(
            action_logicals, set(self.replay["cross_references"]["logical_action_names"])
        )
        for action in actions:
            if action["vdf_logical_action"] is not None:
                self.assertIn(action["vdf_logical_action"], action_logicals)
            for sa in action["steam_actions"]:
                self.assertIn(sa["action_set"], self.p["cross_references"]["action_set_names"])
                if action["vdf_logical_action"] is not None:
                    self.assertEqual(sa["action_set"], "GameControls" if sa["action"] in self._set_actions("GameControls") else "SearchControls")

    def _set_actions(self, set_name: str) -> set[str]:
        for s in self.p["action_sets"]:
            if s["name"] == set_name:
                return {a["name"] for a in s["actions"]}
        self.fail(f"missing action set {set_name}")

    def test_action_sets_bindings_and_masks(self):
        sets = self.p["action_sets"]
        self.assertEqual([s["name"] for s in sets], ["GameControls", "SearchControls"])
        self.assertEqual(self.p["action_set_switching"]["default_set"], "GameControls")
        self.assertEqual(
            self.p["action_set_switching"]["sets"],
            ["GameControls", "SearchControls"],
        )
        disposition_masks = {d["mask"] for d in self.p["ds4_physical_disposition"]}
        mapped_by_source = {
            c["vdf_source"]: c for c in self.p["ds4_controls"]["mapped_controls"]
        }
        mapped_masks = {
            c["openorbis_mask_hex"]
            for c in self.p["ds4_controls"]["mapped_controls"]
            if c["openorbis_mask_hex"] is not None
        }
        logical = {
            a["logical_action"] for s in sets for a in s["actions"]
        }
        for action_set in sets:
            self.assertEqual(action_set["action_count"], len(action_set["actions"]))
            names = [a["name"] for a in action_set["actions"]]
            self.assertEqual(len(names), len(set(names)))
            for action in action_set["actions"]:
                self.assertIn(action["logical_action"], logical)
                self.assertGreaterEqual(len(action["bindings"]), 1)
                for binding in action["bindings"]:
                    self.assertEqual(binding["preset"], action_set["name"])
                    self.assertIn(binding["vdf_source"], mapped_by_source)
                    self.assertNotEqual(binding["openorbis_read"], "")
                    self.assertNotEqual(binding["processing_rule"], "")
                    if binding["openorbis_mask_hex"] is not None:
                        self.assertIn(binding["openorbis_mask_hex"], disposition_masks)
                        self.assertIn(binding["openorbis_mask_hex"], mapped_masks)
                    if binding["bit"] is not None:
                        self.assertEqual(
                            binding["bit"],
                            mapped_by_source[binding["vdf_source"]]["bit"],
                        )
                    if binding["openorbis_constant"] is not None:
                        self.assertIn("ORBIS_PAD_BUTTON_", binding["openorbis_constant"])

    def test_ds4_controls_and_disposition(self):
        controls = self.p["ds4_controls"]
        self.assertEqual(len(controls["mapped_controls"]), 11)
        self.assertEqual(len(controls["unbound_controls"]), 9)
        self.assertEqual(len(controls["unavailable_system_buttons"]), 1)
        self.assertEqual(
            controls["unavailable_system_buttons"][0]["control_id"], "share_ps"
        )
        disposition = self.p["ds4_physical_disposition"]
        self.assertEqual(len(disposition), 16)
        fields = [d["layout_field"] for d in disposition]
        self.assertEqual(len(fields), len(set(fields)))
        self.assertEqual(len({d["mask"] for d in disposition}), 16)
        self.assertEqual(len({d["openorbis_name"] for d in disposition}), 16)
        by_field = {d["layout_field"]: d for d in disposition}
        action_names = {
            f"{s['name']}.{a['name']}" for s in self.p["action_sets"] for a in s["actions"]
        }
        for mapped in controls["mapped_controls"]:
            field = mapped["ps4_pad_layout_field"]
            if mapped["openorbis_mask_hex"] is None:
                # Analog sticks are mapped through normalized axis reads, not a button mask.
                self.assertIsNone(field)
                self.assertIsNone(mapped["openorbis_constant"])
                self.assertRegex(mapped["openorbis_read"], r"state\.(left|right)Stick\.x")
            else:
                self.assertIn(field, by_field)
                self.assertEqual(mapped["openorbis_mask_hex"], by_field[field]["mask"])
                self.assertRegex(
                    mapped["openorbis_constant"], r"^ORBIS_PAD_BUTTON_[A-Z0-9_]+$"
                )
                suffix = by_field[field]["openorbis_name"].removeprefix("DPAD_")
                self.assertEqual(
                    mapped["openorbis_constant"], f"ORBIS_PAD_BUTTON_{suffix}"
                )
            self.assertTrue(mapped["used_by"])
            for used in mapped["used_by"]:
                self.assertIn(used, action_names)
        for unbound in controls["unbound_controls"] + controls["unavailable_system_buttons"]:
            self.assertTrue(unbound["status"])

    def test_cross_references_and_counts(self):
        x = self.p["cross_references"]
        self.assertTrue(all(x["checks"].values()))
        self.assertEqual(x["logical_action_ids"], [a["id"] for a in self.p["logical_actions"]])
        self.assertEqual(x["action_set_names"], ["GameControls", "SearchControls"])
        self.assertEqual(len(x["logical_action_ids"]), len(set(x["logical_action_ids"])))
        actions = self.p["logical_actions"]
        native_only = [a["id"] for a in actions if a["vdf_logical_action"] is None]
        self.assertEqual(
            sorted(x["native_only_logical_actions"]), sorted(native_only)
        )
        self.assertEqual(
            len(x["native_only_logical_actions"]), len(set(native_only))
        )
        vdf_names = {
            a["vdf_logical_action"] for a in actions if a["vdf_logical_action"] is not None
        }
        self.assertEqual(set(x["vdf_logical_action_names"]), vdf_names)
        binding_count = sum(
            len(a["bindings"]) for s in self.p["action_sets"] for a in s["actions"]
        )
        counts = x["counts"]
        self.assertEqual(counts["logical_actions"], 15)
        self.assertEqual(counts["action_sets"], 2)
        self.assertEqual(counts["action_set_actions"], 21)
        self.assertEqual(counts["action_set_bindings"], binding_count)
        self.assertEqual(counts["ds4_mapped_controls"], 11)
        self.assertEqual(counts["ds4_unbound_controls"], 9)
        self.assertEqual(counts["ds4_unavailable_controls"], 1)
        self.assertEqual(counts["ds4_physical_disposition"], 16)
        self.assertEqual(counts["source_vdf_bindings_total"], binding_count)
        self.assertEqual(counts["vdf_logical_actions"], len(vdf_names))
        self.assertEqual(counts["native_only_logical_actions"], len(native_only))

    def test_input_config_defaults(self):
        d = self.p["input_config_defaults"]
        self.assertEqual(
            set(d),
            {
                "stick_deadzone",
                "stick_outer_deadzone",
                "stick_as_dpad_threshold",
                "trigger_deadzone",
                "repeat_delay_frames",
                "repeat_interval_frames",
            },
        )
        for key in (
            "stick_deadzone",
            "stick_outer_deadzone",
            "stick_as_dpad_threshold",
            "trigger_deadzone",
        ):
            self.assertGreaterEqual(d[key], 0.0)
            self.assertLessEqual(d[key], 1.0)
        self.assertEqual(d["repeat_delay_frames"], 12)
        self.assertEqual(d["repeat_interval_frames"], 4)
        self.assertEqual(d, self.replay["input_config_defaults"])
        self.assertEqual(d, self.replay["header_defaults"]["input_config"])


class AudioCueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = read_json("data/config/audio_cues.json")

    def test_asset_ids_and_predicted_x02_paths(self):
        assets = self.p["assets"]
        self.assertEqual(len(assets), 890)
        paths = []
        for key, entry in assets.items():
            self.assertEqual(entry["asset_id"], key)
            self.assertEqual(entry["x02_asset_id"], key)
            self.assertEqual(entry["x02_link_status"], "predicted_pending_x02")
            path = entry["x02_logical_path"]
            self.assertEqual(path, "audio/" + key.lower())
            self.assertRegex(path, r"^audio/[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")
            self.assertLessEqual(len(path), 120)
            for segment in path.split("/"):
                self.assertLessEqual(len(segment), 64)
            self.assertTrue(key.startswith(entry["cat"] + "/"))
            paths.append(path)
        self.assertEqual(len(paths), len(set(paths)))
        self.assertEqual(self.p["x02_linkage"]["status"], "predicted_pending_x02")
        self.assertFalse(self.p["x02_linkage"]["x02_artifact_present"])

    def test_cue_asset_refs_and_cross_refs_resolve(self):
        assets = self.p["assets"]
        cues = self.p["cues"]
        direct_refs: list[str] = []
        cue_refs: list[tuple[str, str, str]] = []
        for name, cue in cues.items():
            if cue["src"] == "SC":
                self.assertTrue(cue["variants"])
                direct_refs.extend(cue["variants"])
                for target in cue.get("cs_refs", []):
                    cue_refs.append((name, "cs_refs", target))
            elif cue["src"] == "CS":
                self.assertIn("pkg", cue)
                for category, refs in cue["refs"].items():
                    self.assertIn(category, ("bgm", "se", "me", "voice"))
                    for ref in refs:
                        self.assertTrue(ref.startswith(category + "/"), ref)
                    direct_refs.extend(refs)
                for target in cue.get("cues", []):
                    cue_refs.append((name, "cues", target))
            else:
                self.fail(f"unknown cue src in {name}")
        dangling_assets = sorted({r for r in direct_refs if r not in assets})
        dangling_cues = sorted({t for _, _, t in cue_refs if t not in cues})
        self.assertEqual(dangling_assets, [])
        self.assertEqual(dangling_cues, [])
        for name, field, target in cue_refs:
            source_cue = cues[name]
            target_cue = cues[target]
            if field == "cs_refs":
                self.assertEqual(source_cue["src"], "SC")
                self.assertEqual(target_cue["src"], "CS")
                self.assertIn(name, target_cue.get("cues", []))
            else:
                self.assertEqual(source_cue["src"], "CS")
                self.assertEqual(target_cue["src"], "SC")
                self.assertIn(name, target_cue.get("cs_refs", []))

        x = self.p["cross_references"]
        self.assertTrue(all(x["checks"].values()))
        referenced = set(direct_refs)
        unreferenced = sorted(set(assets) - referenced)
        self.assertEqual(x["unreferenced_manifest_asset_keys"], unreferenced)
        self.assertEqual(
            sorted(self.p["unresolved"]["unmapped_waves"]), unreferenced
        )
        expected_cross_refs = sorted(
            (
                {"from": s, "field": f, "to": t}
                for s, f, t in cue_refs
            ),
            key=lambda item: (item["from"], item["field"], item["to"]),
        )
        actual_cross_refs = sorted(
            x["cue_cross_refs"],
            key=lambda item: (item["from"], item["field"], item["to"]),
        )
        self.assertEqual(actual_cross_refs, expected_cross_refs)
        self.assertEqual(
            len(actual_cross_refs),
            len({(i["from"], i["field"], i["to"]) for i in actual_cross_refs}),
        )
        counts = x["counts"]
        self.assertEqual(counts["assets"], len(assets))
        self.assertEqual(counts["cues"], len(cues))
        self.assertEqual(counts["sc_cues"], sum(1 for c in cues.values() if c["src"] == "SC"))
        self.assertEqual(counts["cs_cues"], sum(1 for c in cues.values() if c["src"] == "CS"))
        self.assertEqual(counts["direct_asset_refs"], len(direct_refs))
        self.assertEqual(counts["distinct_referenced_assets"], len(referenced))
        self.assertEqual(counts["unreferenced_manifest_assets"], len(unreferenced))
        self.assertEqual(counts["cue_cross_refs"], len(cue_refs))
        self.assertEqual(counts["sound_classes"], len(self.p["sound_classes"]))
        self.assertEqual(counts["controls"], len(self.p["controls"]))
        self.assertEqual(counts["x02_logical_paths"], len(assets))
        self.assertEqual(counts["x02_logical_path_collisions"], 0)
        self.assertEqual(x["asset_ids"], sorted(assets))
        self.assertEqual(x["cue_ids"], sorted(cues))

    def test_sound_classes_controls_and_mix(self):
        sound_classes = self.p["sound_classes"]
        self.assertEqual(
            set(sound_classes), {"SC_Master", "SC_BGM", "SC_SE", "SC_Voice"}
        )
        for name, sc in sound_classes.items():
            self.assertIn(sc["bus"], self.p["mix"]["buses"])
            if sc["parent"] is not None:
                self.assertIn(sc["parent"], sound_classes)
            for child in sc["children"]:
                self.assertIn(child, sound_classes)
        self.assertEqual(sound_classes["SC_Master"]["parent"], None)
        for cue in self.p["cues"].values():
            if cue["src"] == "SC":
                self.assertIn(cue["bus"], self.p["mix"]["buses"])
        mix = self.p["mix"]
        self.assertEqual(mix["sample_rate"], 48000)
        self.assertEqual(mix["channels"], 2)
        self.assertEqual(mix["bgm_slots"], ["A", "B"])
        self.assertGreater(mix["se_pool_max_size"], mix["se_pool_size"] - 1)
        self.assertTrue(mix["ducking"])

    def test_source_summary_and_unresolved_preserved(self):
        summary = self.p["source_summary"]
        assets = self.p["assets"]
        cues = self.p["cues"]
        self.assertEqual(summary["waves"], len(assets))
        self.assertEqual(summary["total_cues"], len(cues))
        self.assertEqual(summary["sc_cues"], sum(1 for c in cues.values() if c["src"] == "SC"))
        self.assertEqual(summary["cs_cues"], sum(1 for c in cues.values() if c["src"] == "CS"))
        self.assertEqual(summary["controls"], len(self.p["controls"]))
        self.assertEqual(summary["unmapped_waves"], len(self.p["unresolved"]["unmapped_waves"]))
        self.assertEqual(summary["name_collisions"], len(self.p["name_collisions"]))
        self.assertAlmostEqual(
            summary["coverage_percent"],
            100.0 * summary["mapped_assets"] / summary["waves"],
            places=2,
        )
        unresolved = self.p["unresolved"]
        self.assertEqual(unresolved["pending_conversion"]["pending"], len(assets))
        self.assertEqual(unresolved["pending_conversion"]["converted"], 0)
        self.assertEqual(unresolved["ambiguous_name_refs"], [])
        self.assertEqual(unresolved["unresolved_refs"], [])
        self.assertEqual(len(unresolved["unresolved_sound_class"]), 4)


class BootConfigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = read_json("data/config/boot_config.json")
        cls.save = read_json("data/config/save_schema.json")

    def test_languages_match_save_cultures_and_display_keys(self):
        languages = self.p["languages"]
        self.assertEqual(len(languages), 15)
        codes = [item["code"] for item in languages]
        self.assertEqual(codes, self.save["enums"]["cultures"])
        self.assertEqual(codes, self.save["cross_references"]["cultures"])
        display_keys = [item["display_key"] for item in languages]
        self.assertEqual(len(set(codes)), 15)
        self.assertEqual(len(set(display_keys)), 15)
        self.assertEqual(
            display_keys,
            [f"SYS_05BTN_LNG_{index * 10:03d}" for index in range(15)],
        )
        self.assertEqual(self.p["default_language"], "en")
        self.assertIn(self.p["default_language"], codes)

    def test_logo_variants_and_rules(self):
        self.assertEqual(self.p["logo_variants"], ["EN", "JP", "SC"])
        self.assertEqual(
            self.p["logo_movies"],
            {
                "EN": "Movie/Logo/T_PRERENDER_OP_EN.mp4",
                "JP": "Movie/Logo/T_PRERENDER_OP_JP.mp4",
                "SC": "Movie/Logo/T_PRERENDER_OP_SC.mp4",
            },
        )
        mapping = self.p["logo_variant_for_language"]
        self.assertEqual(set(mapping), {item["code"] for item in self.p["languages"]})
        for code, variant in mapping.items():
            if code == "ja":
                expected = "JP"
            elif code == "zh-Hans":
                expected = "SC"
            else:
                expected = "EN"
            self.assertEqual(variant, expected, code)
        self.assertEqual(mapping["ja"], "JP")
        self.assertEqual(mapping["zh-Hans"], "SC")
        self.assertEqual(mapping["zh-Hant"], "EN")
        self.assertEqual(mapping["en"], "EN")
        rules = {rule["variant"]: rule for rule in self.p["logo_variant_rules"]}
        self.assertEqual(set(rules), {"EN", "JP", "SC"})
        self.assertEqual(rules["JP"]["codes"], ["ja"])
        self.assertEqual(rules["SC"]["codes"], ["zh-Hans"])
        self.assertEqual(rules["EN"], {"variant": "EN", "fallback": True})
        rule = self.p["logo_variant_rule"]
        self.assertEqual(rule["switch_cases"], {"en": "EN", "ja": "JP", "zh-Hans": "SC"})
        self.assertEqual(rule["default"], "EN")
        self.assertEqual(rule["widget_switcher_index"], {"EN": 0, "JP": 1, "SC": 2})
        self.assertEqual(
            rule["non_aliases"], ["zh-Hant", "zh", "jp", "zh-hans-CN", "ja-JP"]
        )
        x = self.p["cross_references"]
        self.assertEqual(x["logo_variant_for_language"], mapping)
        partition: list[str] = []
        for variant in ("EN", "JP", "SC"):
            partition.extend(x["logo_variant_languages"][variant])
        self.assertEqual(sorted(partition), sorted(mapping))

    def test_switches_events_assets_and_questions(self):
        # fix01 / original p49+a34 fresh launch: the white Alliance Arts splash
        # is shown (after the Legal Notice) and the notice waits for Confirm.
        self.assertTrue(self.p["show_splash"])
        self.assertTrue(self.p["splash_skippable"])
        self.assertFalse(self.p["notice_auto_advance"])
        notice = self.p["notice_text"]
        self.assertEqual(notice["table"], "DA_LocalizeTextData_UI")
        self.assertEqual(notice["heading_key"], "SYS_ATTENTION_010")
        self.assertEqual(notice["body_key"], "SYS_ATTENTION_020")
        self.assertEqual(notice["heading_en"], "A Request from Hell's Bar")
        self.assertIn("depictions of alcohol and drinking", notice["body_en"])
        self.assertEqual(len(notice["languages"]), 15)
        self.assertEqual(
            notice["unrelated_system_keys"],
            {"SYS_STARTUP_000": "Pact sealed.", "SYS_STARTUP_010": "Welcome to Hell."},
        )
        self.assertEqual(self.p["timing_seconds"]["logo_fallback_duration_seconds"], 40.541667)
        sw = self.p["switches"]
        self.assertEqual(
            sw["defaults"],
            {"skip_splash": False, "replay_boot_flow": False, "offline": True},
        )
        self.assertEqual(
            sw["aliases"]["skip_splash"], ["nosplash", "no-splash", "skip-splash"]
        )
        self.assertEqual(
            sw["aliases"]["replay_boot_flow"],
            ["replay-boot-flow", "replaybootflow"],
        )
        self.assertEqual(sw["aliases"]["offline"], ["noeos", "no-eos"])
        self.assertEqual(
            self.p["events"],
            {
                "kNavigateUp": 1100,
                "kNavigateDown": 1101,
                "kNavigateLeft": 1102,
                "kNavigateRight": 1103,
                "kConfirm": 10,
                "kCancel": 11,
                "kQuit": 1,
            },
        )
        self.assertEqual(self.p["event_namespaces"]["boot_navigation"], [1100, 1101, 1102, 1103])
        self.assertEqual(self.p["title_actions"], ["NewGame", "Continue", "Settings", "Exit"])
        self.assertEqual(self.p["title_menu_items"], self.p["title_actions"])
        required = self.p["required_assets"]
        self.assertEqual(len(required), 12)
        self.assertEqual(len(set(required)), 12)
        for token in ("Boot.umap", "WB_LanguageSelect", "WB_Title", "WB_Setting"):
            self.assertIn(token, required)
        self.assertEqual(
            [q["id"] for q in self.p["open_questions"]],
            [f"u{i}" for i in range(1, 8)],
        )
        for key, value in self.p["timing_seconds"].items():
            self.assertGreater(value, 0.0, key)
        self.assertTrue(all(self.p["cross_references"]["checks"].values()))
        orders = [item["order"] for item in self.p["sequence_digest"]]
        self.assertEqual(orders, sorted(orders))
        self.assertEqual(len({item["id"] for item in self.p["sequence_digest"]}), len(orders))

    def test_b18_confirmed_evidence_and_question_resolution(self):
        ev = read_json("analysis/gameplay/boot_b18_evidence.json")
        confirmed = ev["confirmed"]
        for key in (
            "notice_text",
            "notice_timeline",
            "logo_media",
            "logo_variant_rule",
            "save_system_class",
            "window_title",
            "engine_media_notes",
        ):
            self.assertEqual(self.p[key], confirmed[key], key)
        self.assertEqual(self.p["question_resolution"], ev["questions"])
        timeline = self.p["notice_timeline"]
        self.assertEqual(timeline["source"], "WB_Boot Start_INST export 41")
        self.assertEqual(timeline["fam_clip"], "T_FAM_STANDBY_A_TYPEC_07")
        self.assertEqual(timeline["ticks_per_second"], 60000)
        self.assertEqual(timeline["fade_in_end_ticks"], 30000)
        self.assertEqual(timeline["hold_end_ticks"], 300000)
        self.assertEqual(timeline["fade_out_start_ticks"], 300000)
        self.assertEqual(timeline["playback_range_end_exclusive_ticks"], 330001)
        self.assertEqual(timeline["fade_in_seconds"], 0.5)
        self.assertEqual(timeline["hold_seconds"], 4.5)
        self.assertEqual(timeline["fade_out_seconds"], 0.5)
        self.assertEqual(timeline["total_seconds"], 5.5)
        self.assertEqual(timeline["display_rate"], "20/1")
        self.assertEqual(timeline["fam_transform"]["rotation_end_deg"], 90.0)
        self.assertEqual(timeline["fam_transform"]["scale_end"], 0.0)
        self.assertEqual(timeline["widgets"]["AA_logo"]["material"], "MP_Logo_Video_Mat")
        self.assertEqual(timeline["widgets"]["AA_logo"]["initial_visibility"], "Collapsed")
        self.assertEqual(timeline["widgets"]["Fam"]["material"], "MI_Boot_Fam_ChromaKey")
        self.assertEqual(timeline["widgets"]["SkipButton"], "WB_Common_SkipButton_C")
        logo = self.p["logo_media"]
        self.assertEqual(logo["movie_duration_seconds"], 40.541667)
        for variant, path in self.p["logo_movies"].items():
            self.assertEqual(path, "Movie/" + logo["movies"][variant]["relative_path"])
            self.assertEqual(
                logo["movies"][variant]["companion_asset"],
                "Bacchus/Movie/" + logo["movies"][variant]["relative_path"].replace(".mp4", ".uasset"),
            )
        self.assertEqual(logo["movies"]["EN"]["bytes"], 83715183)
        self.assertEqual(logo["movies"]["JP"]["bytes"], 83685215)
        self.assertEqual(logo["movies"]["SC"]["bytes"], 53918832)
        self.assertEqual(logo["fam_clip"]["name"], "T_FAM_STANDBY_A_TYPEC_07")
        self.assertEqual(logo["fam_clip"]["relative_path"], "Fam/T_FAM_STANDBY_A_TYPEC_07.mp4")
        self.assertEqual(logo["fam_clip"]["bytes"], 445146)
        self.assertEqual(logo["fam_clip"]["duration_seconds"], 1.0)
        save_cls = self.p["save_system_class"]
        self.assertEqual(save_cls["class"], "BCS_SystemSaveGame")
        self.assertEqual(
            [p["name"] for p in save_cls["confirmed_reflected_properties"]],
            ["SaveDataVersion", "CultureName"],
        )
        self.assertEqual(save_cls["slot_filenames_observed"], [])
        self.assertEqual(
            save_cls["clean_room_projection_fields"],
            self.p["cross_references"]["save_system_keys"],
        )
        self.assertIn("SaveDataVersion", self.p["boot_system_data"]["save_mapping_status"])
        self.assertIn("u4", self.p["boot_system_data"]["save_mapping_status"])
        self.assertEqual(self.p["window_title"]["localization_key"], "SYS_WINDOW_TITLE_010")
        self.assertEqual(
            self.p["window_title"]["exe_string_offsets"]["LastWindowTitle"],
            ["0x7554a70", "0x7939c68"],
        )
        self.assertEqual(self.p["engine_media_notes"]["plugin"], "ElectraPlayer")
        self.assertEqual(self.p["engine_media_notes"]["logo_companions_carrying_electra_strings"], 3)
        self.assertFalse(self.p["engine_media_notes"]["runtime_decode_performed"])
        statuses = {q["id"]: q["status"] for q in self.p["question_resolution"]}
        self.assertEqual(
            statuses,
            {
                "u1": "resolved",
                "u2": "narrowed",
                "u3": "resolved",
                "u4": "narrowed",
                "u5": "narrowed",
                "u6": "narrowed",
                "u7": "narrowed",
            },
        )
        for q in self.p["question_resolution"]:
            self.assertTrue(q["summary"])
            self.assertTrue(q["remaining"])
            self.assertTrue(q["confirmed"])
            self.assertTrue(q["evidence"])
        checks = self.p["cross_references"]["checks"]
        for check in (
            "notice_keys_match_b18",
            "notice_timeline_consistent",
            "logo_media_matches_config",
            "question_resolution_ids_u1_to_u7",
            "question_resolution_statuses_valid",
        ):
            self.assertTrue(checks[check], check)
        self.assertEqual(
            sorted(self.p["timing_seconds"]),
            sorted(
                [
                    "splash_lead_in_seconds",
                    "splash_seconds",
                    "min_loading_seconds",
                    "load_timeout_seconds",
                    "fade_in_seconds",
                    "hold_seconds",
                    "min_input_seconds",
                    "timeout_seconds",
                    "logo_fallback_duration_seconds",
                ]
            ),
        )
        self.assertEqual(self.p["timing_seconds"]["splash_lead_in_seconds"], 4.0)
        self.assertEqual(self.p["timing_seconds"]["splash_seconds"], 11.5)

    def test_boot_system_data_maps_to_save_system_fields(self):
        system_fields = self.save["cross_references"]["system_fields"]
        x = self.p["cross_references"]
        self.assertEqual(x["save_system_keys"], system_fields)
        self.assertEqual(x["language_codes"], [item["code"] for item in self.p["languages"]])
        system_default = self.save["schemas"]["system"]["default_payload"]
        self.assertEqual(system_default["language"], "")
        self.assertTrue(system_default["noLanguageSelect"])
        self.assertFalse(system_default["bootFlowPlayed"])
        bsd = self.p["boot_system_data"]
        self.assertFalse(bsd["defaults"]["has_played_boot_flow"])
        self.assertFalse(bsd["defaults"]["has_saved_language"])
        self.assertEqual(bsd["save_mapping"]["has_played_boot_flow"], "system.bootFlowPlayed")
        self.assertEqual(bsd["save_mapping"]["language_code"], "system.language")
        counts = x["counts"]
        self.assertEqual(counts["languages"], len(self.p["languages"]))
        self.assertEqual(counts["required_assets"], len(self.p["required_assets"]))
        self.assertEqual(counts["logo_variants"], len(self.p["logo_variants"]))
        self.assertEqual(counts["states"], len(self.p["states"]))
        self.assertEqual(counts["phases"], len(self.p["phases"]))
        self.assertEqual(counts["title_actions"], len(self.p["title_actions"]))
        self.assertEqual(counts["error_codes"], len(self.p["error_codes"]))
        self.assertEqual(counts["open_questions"], len(self.p["open_questions"]))
        self.assertEqual(counts["question_resolution"], len(self.p["question_resolution"]))


class SaveSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = read_json("data/config/save_schema.json")
        cls.boot = read_json("data/config/boot_config.json")

    def _check_field_default(self, field, value):
        ftype = field["type"]
        self.assertIn("default", field)
        if ftype == "string":
            self.assertIsInstance(value, str)
            self.assertLessEqual(len(value), field.get("maxLength", 10**9))
        elif ftype == "integer":
            self.assertIsInstance(value, int)
            self.assertNotIsInstance(value, bool)
            self.assertGreaterEqual(value, field["minimum"])
            self.assertLessEqual(value, field["maximum"])
        elif ftype == "number":
            self.assertIsInstance(value, (int, float))
            self.assertNotIsInstance(value, bool)
            self.assertGreaterEqual(value, field["minimum"])
            self.assertLessEqual(value, field["maximum"])
        elif ftype == "boolean":
            self.assertIsInstance(value, bool)
        elif ftype == "enum":
            self.assertIn(value, field["enum"])
        elif ftype == "array":
            self.assertIsInstance(value, list)
            self.assertLessEqual(len(value), field["maxItems"])
            if "uniqueItems" in field and field["uniqueItems"]:
                self.assertEqual(len(value), len(set(map(json.dumps, value))))
        elif ftype == "object":
            self.assertIsInstance(value, dict)
            self.assertLessEqual(len(value), field.get("maxProperties", 10**9))
            if "fields" in field:
                nested = {f["key"]: f for f in field["fields"]}
                self.assertEqual(set(value), set(nested))
                for key, nested_field in nested.items():
                    self._check_field_default(nested_field, value[key])
        else:
            self.fail(f"unknown field type {ftype}")

    def test_user_settings_fields_defaults_and_groups(self):
        section = self.p["schemas"]["user_settings"]
        self.assertEqual(section["schema_version"], 2)
        self.assertEqual(section["legacy_schema_version"], 1)
        fields = section["fields"]
        self.assertEqual(len(fields), 36)
        keys = [f["key"] for f in fields]
        self.assertEqual(len(keys), len(set(keys)))
        default = section["default_payload"]
        self.assertEqual(default["schemaVersion"], 2)
        self.assertEqual(set(default), {"schemaVersion"} | set(keys))
        for field in fields:
            self._check_field_default(field, default[field["key"]])
        groups = section["field_groups"]
        grouped: list[str] = []
        for group_name in (
            "bcs_confirmed_names",
            "bcs_inferred_names",
            "engine_base_fields",
            "language_mirror",
        ):
            grouped.extend(groups[group_name])
        self.assertEqual(len(grouped), len(set(grouped)))
        self.assertEqual(set(grouped), set(keys))
        by_key = {f["key"]: f for f in fields}
        self.assertEqual(by_key["textSpeedType"]["enum"], ["Slow", "Normal", "Fast", "Maximum"])
        self.assertEqual(by_key["soundVolumeMaster"]["maximum"], 100)
        self.assertEqual(by_key["lookSensitivityMouse"]["minimum"], 0.1)
        self.assertEqual(by_key["lookSensitivityMouse"]["maximum"], 5.0)
        self.assertEqual(by_key["moveKeyPreset"]["maximum"], 1024)
        self.assertEqual(by_key["keyMappings"]["maxItems"], 256)
        self.assertEqual(by_key["keySwaps"]["maxItems"], 256)
        self.assertEqual(by_key["frameRateIndex"]["maximum"], 64)
        self.assertEqual(by_key["windowModeIndex"]["maximum"], 64)
        self.assertEqual(by_key["qualityIndex"]["maximum"], 3)
        self.assertEqual(by_key["resolutionSizeX"]["minimum"], 640)
        self.assertEqual(by_key["resolutionSizeX"]["maximum"], 7680)
        self.assertEqual(by_key["resolutionSizeY"]["minimum"], 360)
        self.assertEqual(by_key["resolutionSizeY"]["maximum"], 4320)
        self.assertEqual(by_key["searchFieldOfView"]["minimum"], 60.0)
        self.assertEqual(by_key["searchFieldOfView"]["maximum"], 120.0)
        self.assertEqual(by_key["searchMoveSpeedPercent"]["minimum"], 10.0)
        self.assertEqual(by_key["searchMoveSpeedPercent"]["maximum"], 200.0)
        self.assertEqual(by_key["dialogueTextSpeedScale"]["maximum"], 2.0)
        self.assertEqual(by_key["frameRateLimit"]["maximum"], 1000.0)
        self.assertEqual(by_key["audioQualityLevel"]["maximum"], 10)
        self.assertEqual(by_key["language"]["enum"], self.p["enums"]["cultures"])
        self.assertEqual(by_key["borderlessRenderResolution"]["enum"], self.p["enums"]["resolutions"])

    def test_profile_search_challenge_system_achievements_defaults(self):
        schemas = self.p["schemas"]
        self.assertEqual(set(schemas), {"user_settings", "profile", "challenge", "system", "achievements"})
        expected_counts = {
            "profile": (36, 2),
            "challenge": (5, 1),
            "system": (4, 1),
            "achievements": (2, 1),
        }
        for name, (field_count, version) in expected_counts.items():
            section = schemas[name]
            fields = section["fields"]
            keys = [f["key"] for f in fields]
            self.assertEqual(len(fields), field_count, name)
            self.assertEqual(len(keys), len(set(keys)), name)
            self.assertEqual(section["schema_version"], version)
            self.assertEqual(section["default_payload"]["schemaVersion"], version)
            self.assertEqual(set(section["default_payload"]), {"schemaVersion"} | set(keys))
            for field in fields:
                self._check_field_default(field, section["default_payload"][field["key"]])
        profile = schemas["profile"]
        search = next(f for f in profile["fields"] if f["key"] == "search")
        self.assertEqual(len(search["fields"]), 14)
        self.assertEqual(len(profile["search_fields"]), 14)
        self.assertEqual(profile["default_payload"]["search"], search["default"])
        self.assertEqual(set(search["default"]), {f["key"] for f in search["fields"]})
        for field in search["fields"]:
            self._check_field_default(field, search["default"][field["key"]])
        search_keys = {f["key"] for f in search["fields"]}
        self.assertTrue(
            {"bInProgress", "bWin", "soulAssignments", "rabbitAssignments", "bBarDrinkUsed"}
            <= search_keys
        )
        ach = schemas["achievements"]
        records = ach["fields"][0]
        stats = ach["fields"][1]
        self.assertEqual(records["key"], "records")
        self.assertEqual(stats["key"], "stats")
        self.assertEqual(records["maxProperties"], 256)
        self.assertEqual(stats["maxProperties"], 512)
        self.assertEqual(set(records["item_default"]), {"unlocked", "unlockedAtUtc", "pending"})
        self.assertEqual(set(stats["item_default"]), {"value", "pendingDelta"})
        system_fields = {f["key"]: f for f in schemas["system"]["fields"]}
        self.assertEqual(system_fields["language"]["enum"], [""] + self.p["enums"]["cultures"])
        self.assertTrue(system_fields["noLanguageSelect"]["default"])
        self.assertEqual(system_fields["lastWindowTitle"]["maxLength"], 256)
        challenge_fields = {f["key"]: f for f in schemas["challenge"]["fields"]}
        self.assertEqual(challenge_fields["bgmGameLevel"]["maximum"], 1000000000)

    def test_profile_v2_fields_and_v1_v2_migration(self):
        profile = self.p["schemas"]["profile"]
        self.assertEqual(profile["schema_version"], 2)
        self.assertEqual(profile["default_payload"]["schemaVersion"], 2)
        fields = {f["key"]: f for f in profile["fields"]}
        self.assertEqual(len(fields), 36)
        default = profile["default_payload"]
        for key in ("gameLevel", "levelWinCount"):
            self.assertEqual(fields[key]["type"], "integer")
            self.assertEqual(fields[key]["default"], 0)
            self.assertEqual(fields[key]["minimum"], 0)
            self.assertEqual(fields[key]["maximum"], 1000000000)
            self.assertEqual(default[key], 0)
            self.assertEqual(fields[key]["clamp"], "integer clamp [0, 1000000000]")
        for key in ("skillItemRanks", "seenSkillRanks"):
            self.assertEqual(fields[key]["type"], "object")
            self.assertEqual(fields[key]["default"], {})
            self.assertEqual(default[key], {})
            self.assertEqual(fields[key]["maxProperties"], 1024)
            self.assertEqual(
                fields[key]["additionalProperties"],
                {"type": "integer", "minimum": 0, "maximum": 1000000000},
            )
        for key in (
            "bHasWonAgainstFam",
            "bBarDrinkBonusPending",
            "bFamRoomMorningTalkPending",
            "bFamInRoom",
        ):
            self.assertEqual(fields[key]["type"], "boolean")
            self.assertIs(fields[key]["default"], False)
            self.assertIs(default[key], False)
        self.assertEqual(
            [f["key"] for f in profile["fields"]][-8:],
            [
                "gameLevel",
                "levelWinCount",
                "skillItemRanks",
                "seenSkillRanks",
                "bHasWonAgainstFam",
                "bBarDrinkBonusPending",
                "bFamRoomMorningTalkPending",
                "bFamInRoom",
            ],
        )
        mig = self.p["migrations"]["profile_v1_to_v2"]
        self.assertEqual(mig["codec_kind"], "profile")
        self.assertEqual(mig["from_version"], 1)
        self.assertEqual(mig["to_version"], 2)
        self.assertEqual(
            mig["added_fields"],
            {
                "gameLevel": 0,
                "levelWinCount": 0,
                "skillItemRanks": {},
                "seenSkillRanks": {},
                "bHasWonAgainstFam": False,
                "bBarDrinkBonusPending": False,
                "bFamRoomMorningTalkPending": False,
                "bFamInRoom": False,
            },
        )
        self.assertIn("MigrationFailed", mig["invalid_payload"])
        self.assertIn("migrate_profile_v1_to_v2", mig["trigger"])
        self.assertEqual(self.p["migrations"]["settings_legacy_v1_to_v2"]["to_version"], 2)
        self.assertIn("profile_v1_to_v2", self.p["migrations"])

    def test_caps_envelope_and_paths(self):
        caps = self.p["caps"]
        self.assertEqual(caps["max_id_entries"], 1024)
        self.assertEqual(caps["max_id_length"], 64)
        self.assertEqual(caps["max_assignments"], 256)
        self.assertEqual(caps["max_timestamp_length"], 64)
        self.assertEqual(caps["max_text_length"], 128)
        self.assertEqual(caps["max_window_title_length"], 256)
        self.assertEqual(caps["max_achievement_records"], 256)
        self.assertEqual(caps["max_achievement_stats"], 512)
        self.assertEqual(caps["max_gameplay_counter"], 1000000000)
        self.assertEqual(caps["max_key_mapping_entries"], 256)
        self.assertEqual(caps["max_key_field_length"], 64)
        env = self.p["dgrs_envelope"]
        self.assertEqual(env["magic"], "DGRS")
        self.assertEqual(env["magic_hex"], "44475253")
        self.assertEqual(env["header_size"], 48)
        self.assertEqual(env["max_payload_bytes"], 64 * 1024 * 1024)
        layout = env["header_layout"]
        self.assertEqual([f["offset"] for f in layout], [0, 4, 6, 8, 12, 16])
        self.assertEqual([f["size"] for f in layout], [4, 2, 2, 4, 4, 32])
        self.assertEqual(sum(f["size"] for f in layout), 48)
        cursor = 0
        for item in layout:
            self.assertEqual(item["offset"], cursor)
            cursor += item["size"]
        self.assertEqual(layout[0]["field"], "magic")
        self.assertEqual(layout[0]["value"], "DGRS")
        self.assertEqual(layout[-1]["field"], "payload_sha256")
        self.assertEqual(layout[-1]["size"], 32)
        compat = self.p["format_compatibility"]
        self.assertTrue(compat["clean_room_only"])
        self.assertFalse(compat["compatible_with_original_saves"])
        paths = self.p["paths"]
        self.assertEqual(paths["ps4_root"], "/data/DGR-PS4")
        self.assertEqual(paths["ps4_legacy_root"], "/data/drunken-goddess-reflux")
        self.assertEqual(paths["host_root"], "dg-savedata")
        self.assertEqual(paths["env_override"], "DG_SAVE_DIR")
        self.assertEqual(
            set(paths["dgrs_files"]),
            {"profile", "challenge", "system", "settings", "achievements", "benchmark_marker"},
        )
        self.assertEqual(paths["dgrs_files"]["profile"], "save/profile.sav")
        self.assertEqual(paths["dgrs_files"]["settings"], "config/settings.sav")

    def test_migrations_and_cross_references(self):
        mig = self.p["migrations"]["settings_legacy_v1_to_v2"]
        self.assertEqual(mig["codec_kind"], "settings")
        self.assertEqual(mig["from_version"], 1)
        self.assertEqual(mig["to_version"], 2)
        mapping = mig["text_speed_mapping"]
        self.assertEqual(
            mapping["scale_lt_0.75"], "Slow"
        )
        self.assertEqual(mapping["scale_0.75_to_1.25"], "Normal")
        self.assertEqual(mapping["scale_gt_1.25_to_1.75"], "Fast")
        self.assertEqual(mapping["scale_gt_1.75"], "Maximum")
        for value in mapping.values():
            if value in ("Slow", "Normal", "Fast", "Maximum"):
                self.assertIn(value, self.p["enums"]["text_speed_types"])
        self.assertIn("UnsupportedNewerVersion", self.p["migrations"]["newer_versions"])
        self.assertIn("muted", mig["dropped_legacy_fields"])
        x = self.p["cross_references"]
        self.assertTrue(all(x["checks"].values()))
        self.assertEqual(x["user_settings_fields"], [f["key"] for f in self.p["schemas"]["user_settings"]["fields"]])
        self.assertEqual(x["profile_fields"], [f["key"] for f in self.p["schemas"]["profile"]["fields"]])
        self.assertEqual(x["profile_search_fields"], [f["key"] for f in self.p["schemas"]["profile"]["search_fields"]])
        self.assertEqual(x["challenge_fields"], [f["key"] for f in self.p["schemas"]["challenge"]["fields"]])
        self.assertEqual(x["system_fields"], [f["key"] for f in self.p["schemas"]["system"]["fields"]])
        self.assertEqual(x["achievements_fields"], [f["key"] for f in self.p["schemas"]["achievements"]["fields"]])
        self.assertEqual(x["cultures"], self.boot["cross_references"]["language_codes"])
        self.assertEqual(x["resolutions"], self.p["enums"]["resolutions"])
        self.assertEqual(x["text_speed_types"], self.p["enums"]["text_speed_types"])
        self.assertEqual(x["counts"]["user_settings_fields"], 36)
        self.assertEqual(x["counts"]["profile_fields"], 36)
        self.assertEqual(x["counts"]["profile_search_fields"], 14)
        self.assertEqual(x["counts"]["challenge_fields"], 5)
        self.assertEqual(x["counts"]["system_fields"], 4)
        self.assertEqual(x["counts"]["achievements_fields"], 2)


class ReplayVersionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = read_json("data/config/replay_version.json")
        cls.input = read_json("data/config/input_map.json")

    def test_constants_limits_and_defaults(self):
        self.assertEqual(self.p["replay_format_version"], 1)
        self.assertEqual(self.p["limits"], {
            "max_scenario_length": 128,
            "max_frames": 1000000,
            "max_events_per_frame": 4096,
        })
        self.assertRegex(self.p["project"]["version"], r"^[0-9]+\.[0-9]+\.[0-9]+$")
        self.assertEqual(self.p["project"]["name"], "drunken_goddess")
        cmake_text = (REPO_ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        match = re.search(
            r"project\(\s*drunken_goddess\s+VERSION\s+([0-9]+\.[0-9]+\.[0-9]+)\s",
            cmake_text,
        )
        self.assertIsNotNone(match)
        self.assertEqual(self.p["project"]["version"], match.group(1))
        self.assertEqual(self.p["header_defaults"]["input_config"], self.input["input_config_defaults"])
        self.assertEqual(self.p["header_defaults"]["scenario"], "default")
        self.assertEqual(self.p["header_defaults"]["max_fixed_steps_per_frame"], 8)
        self.assertEqual(self.p["header_defaults"]["stop_on_empty_stack"], True)
        self.assertEqual(self.p["header_defaults"]["expected_trace_hash"], "")
        self.assertEqual(self.p["input_config_defaults"], self.input["input_config_defaults"])
        binary = self.p["formats"]["binary"]
        self.assertEqual(binary["magic_ascii"], "DGRP")
        self.assertEqual(binary["magic_hex"], b"DGRP".hex())
        self.assertEqual(binary["end_magic_hex"], b"DGRPEND\x00".hex())
        self.assertEqual(binary["extension"], ".dgrp")
        self.assertEqual(binary["format_version"], 1)

    def test_event_kinds_and_json_key_sets(self):
        kinds = self.p["event_kinds"]
        self.assertEqual([k["id"] for k in kinds], [1, 2, 3, 4, 5])
        self.assertEqual(
            [k["json_kind"] for k in kinds],
            ["keyboard", "gamepad", "action_set", "logical", "core_event"],
        )
        self.assertEqual(
            [k["enum"] for k in kinds],
            ["RawKeyboard", "RawGamepad", "ActionSet", "LogicalAction", "CoreEvent"],
        )
        json_format = self.p["formats"]["json"]
        self.assertEqual(json_format["format_string"], "dg-replay")
        self.assertEqual(json_format["version"], 1)
        self.assertEqual(
            json_format["root_keys"],
            ["format", "version", "scenario", "config", "expected_trace_hash", "frames"],
        )
        self.assertEqual(
            sorted(json_format["input_keys"]),
            sorted(self.p["input_config_defaults"].keys()),
        )
        self.assertEqual(
            json_format["input_keys"],
            [
                "stick_deadzone",
                "stick_outer_deadzone",
                "stick_as_dpad_threshold",
                "trigger_deadzone",
                "repeat_delay_frames",
                "repeat_interval_frames",
            ],
        )
        self.assertEqual(
            set(json_format["event_kind_fields"]), {k["json_kind"] for k in kinds}
        )
        for kind in kinds:
            self.assertEqual(
                json_format["event_kind_fields"][kind["json_kind"]], kind["json_fields"]
            )
            self.assertEqual(len(kind["json_fields"]), len(set(kind["json_fields"])))
            self.assertGreaterEqual(len(kind["binary_payload_fields"]), 1)

    def test_binary_layout_and_cross_references(self):
        binary = self.p["formats"]["binary"]
        header_names = [f["name"] for f in binary["header_fields"]]
        self.assertEqual(len(header_names), 18)
        self.assertEqual(header_names[0], "magic")
        self.assertEqual(header_names[-1], "body_crc32")
        self.assertEqual(binary["header_fields"][1]["value"], 1)
        self.assertEqual(len(binary["frame_fields"]), 5)
        self.assertEqual(len(binary["event_prefix_fields"]), 2)
        self.assertEqual(len(binary["trailer_fields"]), 2)
        self.assertEqual(binary["trailer_fields"][1]["hex"], binary["end_magic_hex"])
        x = self.p["cross_references"]
        self.assertEqual(
            x["action_set_names"], [s["name"] for s in self.input["action_sets"]]
        )
        action_logicals = {
            a["logical_action"] for s in self.input["action_sets"] for a in s["actions"]
        }
        self.assertEqual(set(x["logical_action_names"]), action_logicals)
        self.assertEqual(len(x["logical_action_names"]), len(set(x["logical_action_names"])))
        self.assertEqual(x["input_payload_file"], "data/config/input_map.json")
        self.assertTrue((REPO_ROOT / x["input_payload_file"]).is_file())
        self.assertTrue(all(x["checks"].values()))
        self.assertEqual(x["counts"]["event_kinds"], len(self.p["event_kinds"]))
        self.assertEqual(x["counts"]["action_sets"], len(self.input["action_sets"]))
        self.assertEqual(x["counts"]["logical_actions"], len(x["logical_action_names"]))
        self.assertEqual(x["counts"]["header_fields"], len(binary["header_fields"]))
        self.assertEqual(x["counts"]["json_root_keys"], len(self.p["formats"]["json"]["root_keys"]))


class FragmentAndManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fragment = read_json(ccd.FRAGMENT_FILE)

    def test_fragment_entries_match_payloads(self):
        frag = self.fragment
        self.assertEqual(frag["schema"], "dg.asset-fragment/1")
        self.assertEqual(frag["producer"], "x11-config/1.0")
        self.assertEqual(frag["source_root"], "../..")
        self.assertEqual(frag["generated_utc"], FIXED_UTC)
        entries = frag["entries"]
        self.assertEqual(len(entries), 5)
        self.assertEqual(
            [e["meta"]["dataset"] for e in entries], ccd.DATASET_ORDER
        )
        seen_paths = set()
        for entry in entries:
            dataset = entry["meta"]["dataset"]
            spec = ccd.DATASET_SPECS[dataset]
            raw = payload_bytes(dataset)
            self.assertEqual(entry["path"], spec["asset_path"])
            self.assertRegex(
                entry["path"], r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$"
            )
            self.assertNotIn(entry["path"], seen_paths)
            seen_paths.add(entry["path"])
            self.assertEqual(entry["type"], "data")
            self.assertEqual(entry["format"], "json")
            self.assertEqual(entry["source"], spec["payload_file"])
            self.assertTrue(
                (
                    (REPO_ROOT / ccd.FRAGMENT_FILE).parent
                    / frag["source_root"]
                    / entry["source"]
                )
                .resolve()
                .is_file()
            )
            self.assertEqual(entry["residency"], spec["residency"])
            self.assertEqual(entry["priority"], spec["priority"])
            self.assertEqual(
                entry["meta"],
                {
                    "dataset": dataset,
                    "encoding": "utf-8",
                    "schema": spec["schema_id"],
                },
            )
            self.assertEqual(entry["sha256"], sha256_bytes(raw))
            self.assertEqual(entry["raw_size"], len(raw))
            self.assertTrue(entry["note"])
        self.assertEqual(
            [e["residency"] for e in entries],
            ["resident", "preload", "resident", "resident", "ondemand"],
        )
        self.assertEqual(
            [e["priority"] for e in entries], [12, 24, 0, 8, 96]
        )

    def test_build_manifest_with_real_payloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest_path = tmp_path / "manifest.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(BUILD_TOOL),
                    "--fragment",
                    str(REPO_ROOT / ccd.FRAGMENT_FILE),
                    "--out",
                    str(manifest_path),
                    "--generated-utc",
                    FIXED_UTC,
                    "--verify",
                    "--no-jsonschema",
                    "--json",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            summary = json.loads(proc.stdout)
            self.assertTrue(summary["verified"])
            self.assertEqual(summary["entries"], 5)
            self.assertEqual(summary["fragment_entries"], 5)
            self.assertEqual(summary["duplicates_removed"], 0)
            self.assertEqual(summary["loose_entries"], 0)
            self.assertEqual(summary["total_bytes"], summary["pack_bytes"])
            packs = {p["id"]: p for p in summary["packs"]}
            self.assertEqual(packs["core"]["stored_entries"], 3)
            self.assertEqual(packs["core"]["zlib_entries"], 0)
            self.assertEqual(packs["data"]["zlib_entries"], 2)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["schema"], "dg.asset-manifest/1")
            self.assertEqual(len(manifest["entries"]), 5)
            by_path = {e["path"]: e for e in manifest["entries"]}
            for dataset in ccd.DATASET_ORDER:
                spec = ccd.DATASET_SPECS[dataset]
                entry = by_path[spec["asset_path"]]
                raw = payload_bytes(dataset)
                self.assertEqual(entry["type"], "data")
                self.assertEqual(entry["format"], "json")
                self.assertEqual(entry["sha256"], sha256_bytes(raw))
                self.assertEqual(entry["raw_size"], len(raw))
                self.assertEqual(entry["residency"], spec["residency"])
                self.assertEqual(entry["priority"], spec["priority"])
                self.assertEqual(entry["meta"]["schema"], spec["schema_id"])
                self.assertEqual(entry["meta"]["dataset"], dataset)
                self.assertEqual(entry["meta"]["encoding"], "utf-8")
                self.assertEqual(entry["storage"], "pack")
            for rel in ("packs/core.dgpack", "packs/data.dgpack"):
                self.assertTrue((tmp_path / rel).is_file(), rel)

            validate = subprocess.run(
                [
                    sys.executable,
                    str(VALIDATOR_TOOL),
                    str(manifest_path),
                    "--root",
                    str(tmp_path),
                    "--verify-payloads",
                    "--no-jsonschema",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(validate.returncode, 0, validate.stderr + validate.stdout)
            self.assertIn("payloads=verified", validate.stdout + validate.stderr)


if __name__ == "__main__":
    unittest.main()
