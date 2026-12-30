#!/usr/bin/env python3
"""Unit tests for dg-parity-trace-v1 contract, samples, schema mirror and replay.py.

Pure standard library. Runtime-dependent roundtrip checks are skipped when no
``dg_runtime`` binary is available (the committed samples are still validated
and hash-checked unconditionally).
"""
from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools" / "parity"
SAMPLES_DIR = REPO_ROOT / "tests" / "parity" / "samples"
SCHEMA_PATH = REPO_ROOT / "schemas" / "parity" / "dg-parity-trace-v1.schema.json"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import replay  # noqa: E402
import trace_contract as tc  # noqa: E402


def _serialize(record):
    return json.dumps(record, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def _build_trace(records):
    return "\n".join(_serialize(record) for record in records) + "\n"


def _load_records(name):
    text = (SAMPLES_DIR / name).read_text(encoding="utf-8")
    return [json.loads(line) for line in text[:-1].split("\n")]


def _find(records, rtype):
    for record in records:
        if record["type"] == rtype:
            return record
    raise AssertionError(f"no {rtype} record in trace")


class CommittedSampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(
            (SAMPLES_DIR / "manifest.json").read_text(encoding="utf-8"))
        cls.by_scenario = {entry["scenario"]: entry
                           for entry in cls.manifest["samples"]}
        cls.records = {
            entry["scenario"]: _load_records(entry["trace_file"])
            for entry in cls.manifest["samples"]
        }

    def test_manifest_and_samples_validate(self):
        self.assertEqual(self.manifest["contract"], "dg-parity-samples")
        self.assertEqual(self.manifest["version"], 1)
        self.assertEqual(self.manifest["schema"], tc.SCHEMA_ID)
        result = replay.check_samples_manifest(SAMPLES_DIR / "manifest.json")
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["samples"]), 3)
        self.assertEqual(
            sorted(self.by_scenario),
            ["ds4_boot_to_settings", "keyboard_fast_flow", "rng_probe_seed42"])
        for entry in self.manifest["samples"]:
            self.assertEqual(entry["source"], "host")
            self.assertIs(entry["synthetic"], True)
            trace_path = SAMPLES_DIR / entry["trace_file"]
            sidecar = SAMPLES_DIR / entry["sha256_file"]
            self.assertEqual(
                sidecar.read_text(encoding="utf-8"),
                f"{entry['trace_sha256']}  {entry['trace_file']}\n")
            self.assertEqual(entry["trace_bytes"], trace_path.stat().st_size)
            info = tc.validate_trace_text(
                trace_path.read_text(encoding="utf-8"))
            self.assertEqual(info["records"], entry["records"])
            self.assertEqual(info["record_counts"], entry["record_counts"])
            self.assertEqual(info["ticks_run"], entry["ticks_run"])
            self.assertEqual(info["final_state"], entry["final_state"])

    def test_all_record_types_covered_by_samples(self):
        present = set()
        for records in self.records.values():
            present.update(record["type"] for record in records)
        self.assertEqual(present, set(tc.RECORD_TYPES))

    def test_rng_probe_sample_values(self):
        records = self.records["rng_probe_seed42"]
        header = records[0]
        self.assertEqual(header["seed"], 42)
        self.assertEqual(header["scenario"], "rng_probe_seed42")
        rng = [record for record in records if record["type"] == "rng"]
        self.assertEqual(
            [(r["tick"], r["draw"], r["stream"], r["value"]) for r in rng],
            [
                (0, 1, "parity_probe", "13679457532755275413"),
                (0, 2, "parity_probe", "2949826092126892291"),
                (0, 3, "parity_probe", "5139283748462763858"),
            ])
        summary = records[-1]
        self.assertEqual(summary["rng_draws"], 3)
        self.assertEqual(summary["record_counts"]["rng"], 3)

    def test_ds4_boot_sample_cues(self):
        records = self.records["ds4_boot_to_settings"]
        summary = records[-1]
        self.assertEqual(summary["final_state"], "gameplay")
        self.assertEqual(summary["score"], 20)
        video = [r for r in records if r["type"] == "video_cue"]
        self.assertEqual([r["action"] for r in video], ["play", "stop"])
        self.assertEqual(video[0]["uri"], "Movie/Logo/T_PRERENDER_OP_EN.mp4")
        self.assertEqual(video[0]["variant"], "EN")
        saves = [r for r in records if r["type"] == "save_event"]
        self.assertEqual(len(saves), 2)
        self.assertTrue(all(r["scope"] == "boot_system" for r in saves))
        self.assertEqual(saves[0]["save_writes"], 1)
        self.assertEqual(saves[1]["save_writes"], 2)
        scores = [r for r in records if r["type"] == "score"]
        self.assertEqual([(r["delta"], r["value"]) for r in scores],
                         [(10, 10), (10, 20)])
        cues = [r for r in records if r["type"] == "audio_cue"]
        self.assertTrue(cues)
        self.assertTrue(all(r["channel"] == "ui" for r in cues))
        self.assertTrue(all(r["cue"] in ("ui_confirm", "ui_cancel")
                            for r in cues))
        inputs = [r for r in records if r["type"] == "input"]
        self.assertEqual(len(inputs), 220)
        self.assertEqual([r["tick"] for r in inputs],
                         list(range(1, 221)))
        self.assertTrue(any(r["pad_buttons"] for r in inputs))
        self.assertTrue(any(r["source"] == "gamepad" for r in inputs))

    def test_keyboard_sample_inputs(self):
        records = self.records["keyboard_fast_flow"]
        inputs = [r for r in records if r["type"] == "input"]
        self.assertEqual(len(inputs), 44)
        pressed = [r for r in inputs if "Confirm" in r["just_pressed"]]
        self.assertTrue(pressed)
        self.assertTrue(all(r["source"] == "keyboard" for r in pressed))
        self.assertTrue(all(set(r["keys"]) <= {"Enter", "Space"}
                            for r in pressed))
        self.assertTrue(any("Enter" in r["keys"] for r in pressed))
        self.assertTrue(any("Space" in r["keys"] for r in pressed))
        summary = records[-1]
        self.assertEqual(summary["final_state"], "gameplay")
        self.assertEqual(summary["score"], 20)
        self.assertEqual(summary["counts"]["confirms"], 3)
        self.assertEqual(summary["counts"]["cancels"], 2)
        self.assertTrue(summary["opened_pause"])
        self.assertTrue(summary["opened_settings"])
        self.assertEqual(summary["record_counts"].get("score"), 2)


class TamperRejectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = _load_records("keyboard_fast_flow.jsonl")
        cls.base_rng = _load_records("rng_probe_seed42.jsonl")

    def _assert_invalid(self, text, label):
        with self.subTest(case=label):
            with self.assertRaises(tc.TraceValidationError):
                tc.validate_trace_text(text)

    def test_tamper_cases(self):
        base = self.base
        valid_text = _build_trace(base)

        def mutate(fn):
            records = copy.deepcopy(base)
            fn(records)
            return _build_trace(records)

        cases = []

        cases.append(("crlf", valid_text.replace("\n", "\r\n")))
        cases.append(("no_final_newline", valid_text[:-1]))
        cases.append(("double_newline", valid_text + "\n"))
        cases.append(("blank_line", valid_text.replace("\n", "\n\n", 1)))

        # Unsorted keys on the header line.
        header = base[0]
        reversed_header = dict(reversed(list(header.items())))
        unsorted_lines = [
            json.dumps(reversed_header, separators=(",", ":"))
        ] + [_serialize(record) for record in base[1:]]
        cases.append(("unsorted_keys",
                      "\n".join(unsorted_lines) + "\n"))

        def bump_seq(records):
            records[2]["seq"] += 1

        cases.append(("seq_gap", mutate(bump_seq)))

        def header_original_with_synthetic(records):
            records[0]["source"] = "original"
            records[0]["synthetic"] = True

        cases.append(("original_synthetic_true",
                      mutate(header_original_with_synthetic)))

        def header_host_not_synthetic(records):
            records[0]["synthetic"] = False

        cases.append(("host_synthetic_false",
                      mutate(header_host_not_synthetic)))

        def header_synthetic_source(records):
            records[0]["source"] = "synthetic"
            records[0]["synthetic"] = False

        cases.append(("synthetic_false", mutate(header_synthetic_source)))

        def bad_scenario(records):
            records[0]["scenario"] = "bad scenario name"

        cases.append(("bad_scenario", mutate(bad_scenario)))

        def long_scenario(records):
            records[0]["scenario"] = "x" * 65

        cases.append(("long_scenario", mutate(long_scenario)))

        def bad_fixed_dt(records):
            records[0]["fixed_dt"] = 0

        cases.append(("bad_fixed_dt", mutate(bad_fixed_dt)))

        def missing_header_field(records):
            del records[0]["width"]

        cases.append(("missing_header_field", mutate(missing_header_field)))

        def extra_header_field(records):
            records[0]["extra"] = 1

        cases.append(("extra_header_field", mutate(extra_header_field)))

        def input_missing_keys(records):
            _find(records, "input").pop("keys")

        cases.append(("input_missing_keys", mutate(input_missing_keys)))

        def input_extra(records):
            _find(records, "input")["bogus"] = True

        cases.append(("input_extra", mutate(input_extra)))

        def input_pressed_not_held(records):
            record = _find(records, "input")
            record["just_pressed"] = ["Confirm"]
            record["held"] = []
            record["repeated"] = []

        cases.append(("pressed_not_held", mutate(input_pressed_not_held)))

        def input_released_held(records):
            record = _find(records, "input")
            record["held"] = ["Confirm"]
            record["just_pressed"] = ["Confirm"]
            record["just_released"] = ["Confirm"]
            record["repeated"] = []

        cases.append(("released_overlaps_held", mutate(input_released_held)))

        def input_dup_keys(records):
            record = _find(records, "input")
            record["keys"] = ["Enter", "Enter"]

        cases.append(("duplicate_keys", mutate(input_dup_keys)))

        def input_bad_trigger(records):
            _find(records, "input")["triggers"] = [0, 1.5]

        cases.append(("bad_trigger_range", mutate(input_bad_trigger)))

        def input_bad_pad_button(records):
            _find(records, "input")["pad_buttons"] = ["touchpad"]

        cases.append(("bad_pad_button", mutate(input_bad_pad_button)))

        def input_dup_pad_buttons(records):
            _find(records, "input")["pad_buttons"] = ["cross", "cross"]

        cases.append(("duplicate_pad_buttons",
                      mutate(input_dup_pad_buttons)))

        def input_bad_source(records):
            _find(records, "input")["source"] = "pad"

        cases.append(("bad_input_source", mutate(input_bad_source)))

        def input_bad_action(records):
            _find(records, "input")["held"] = ["Jump"]
            _find(records, "input")["just_pressed"] = ["Jump"]

        cases.append(("bad_logical_action", mutate(input_bad_action)))

        def input_zero_frame_index(records):
            _find(records, "input")["frame_index"] = 0

        cases.append(("zero_frame_index", mutate(input_zero_frame_index)))

        def input_tick_zero(records):
            _find(records, "input")["tick"] = 0

        cases.append(("input_tick_zero", mutate(input_tick_zero)))

        def input_tick_backwards(records):
            inputs = [r for r in records if r["type"] == "input"]
            inputs[5]["tick"] = inputs[4]["tick"]

        cases.append(("input_tick_not_increasing",
                      mutate(input_tick_backwards)))

        transition_cases = [
            ("transition_rejected_depth",
             lambda t: t.update(rejected=True)),
            ("transition_bad_kind", lambda t: t.update(kind="swap")),
            ("transition_bad_depth_after",
             lambda t: t.update(depth_after=t["depth_after"] + 1)),
            ("transition_top_mismatch", lambda t: t.update(top="elsewhere")),
        ]
        for name, fn in transition_cases:
            def mutate_transition(records, fn=fn):
                fn(_find(records, "state_transition"))
            cases.append((name, mutate(mutate_transition)))

        def screen_mismatch(records):
            _find(records, "screen")["screen"] = "not_top"

        cases.append(("screen_mismatch", mutate(screen_mismatch)))

        def screen_empty_stack(records):
            record = _find(records, "screen")
            record["stack"] = []
            record["top"] = "-"
            record["screen"] = "-"

        cases.append(("screen_empty_stack", mutate(screen_empty_stack)))

        def score_zero_delta(records):
            _find(records, "score")["delta"] = 0

        cases.append(("score_zero_delta", mutate(score_zero_delta)))

        def score_negative_value(records):
            _find(records, "score")["value"] = -1

        cases.append(("score_negative_value",
                      mutate(score_negative_value)))

        def audio_missing_channel(records):
            _find(records, "audio_cue").pop("channel")

        cases.append(("audio_missing_channel",
                      mutate(audio_missing_channel)))

        def summary_counts_mismatch(records):
            records[-1]["record_counts"]["input"] += 1

        cases.append(("summary_counts_mismatch",
                      mutate(summary_counts_mismatch)))

        def summary_records_total(records):
            records[-1]["records_total"] += 1

        cases.append(("summary_records_total",
                      mutate(summary_records_total)))

        def summary_tick_mismatch(records):
            records[-1]["tick"] -= 1

        cases.append(("summary_tick_mismatch",
                      mutate(summary_tick_mismatch)))

        def summary_ticks_requested(records):
            records[-1]["ticks_requested"] += 1

        cases.append(("summary_ticks_requested",
                      mutate(summary_ticks_requested)))

        def summary_bad_hash(records):
            records[-1]["hashes"]["boot_trace_hash"] = "XYZ"

        cases.append(("summary_bad_hash", mutate(summary_bad_hash)))

        def summary_boot_hash_mismatch(records):
            records[-1]["boot"]["trace_hash"] = "0" * 16

        cases.append(("summary_boot_hash_mismatch",
                      mutate(summary_boot_hash_mismatch)))

        def summary_missing(records):
            records.pop()

        cases.append(("summary_missing", mutate(summary_missing)))

        def unknown_type(records):
            records[1]["type"] = "mystery"

        cases.append(("unknown_type", mutate(unknown_type)))

        def extra_summary(records):
            records.append(copy.deepcopy(records[-1]))
            records[-1]["seq"] = len(records) - 1

        cases.append(("duplicate_summary", mutate(extra_summary)))

        # RNG-specific cases use the rng probe sample.
        for name, fn in [
            ("rng_over_u64",
             lambda r: r.update(value="18446744073709551616")),
            ("rng_not_decimal", lambda r: r.update(value="0x10")),
            ("rng_zero_draw", lambda r: r.update(draw=0)),
            ("rng_empty_stream", lambda r: r.update(stream="")),
            ("rng_bound_without_result", lambda r: r.update(bound=10)),
            ("rng_result_without_bound", lambda r: r.update(result=3)),
            ("rng_result_out_of_range",
             lambda r: r.update(bound=10, result=10)),
        ]:
            def mutate_rng(records, fn=fn):
                rng = [r for r in records if r["type"] == "rng"][0]
                fn(rng)
            records = copy.deepcopy(self.base_rng)
            mutate_rng(records)
            cases.append((name, _build_trace(records)))

        records = copy.deepcopy(self.base_rng)
        rng_record = records.pop(3)
        records.insert(5, rng_record)
        for index, record in enumerate(records):
            record["seq"] = index
        cases.append(("rng_pre_roll_after_tick", _build_trace(records)))

        for label, text in cases:
            self._assert_invalid(text, label)

    def test_valid_build_roundtrip(self):
        text = _build_trace(self.base)
        info = tc.validate_trace_text(text)
        self.assertEqual(info["scenario"], "keyboard_fast_flow")
        self.assertEqual(info["records"], len(self.base))

    def test_optional_rng_bound_and_result_accepted(self):
        records = copy.deepcopy(self.base_rng)
        rng_record = [r for r in records if r["type"] == "rng"][0]
        rng_record["bound"] = 100
        rng_record["result"] = 42
        info = tc.validate_trace_text(_build_trace(records))
        self.assertEqual(info["records"], len(records))


class SchemaMirrorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_record_defs_mirror_contract_keys(self):
        expected = {
            "header": tc.HEADER_KEYS,
            "input": tc.INPUT_KEYS,
            "state_transition": tc.TRANSITION_KEYS,
            "screen": tc.SCREEN_KEYS,
            "score": tc.SCORE_KEYS,
            "audio_cue": tc.AUDIO_CUE_KEYS,
            "video_cue": tc.VIDEO_CUE_KEYS,
            "save_event": tc.SAVE_EVENT_KEYS,
            "rng": tc.RNG_KEYS,
            "summary": tc.SUMMARY_KEYS,
        }
        defs = self.schema["$defs"]
        one_of_defs = set(ref["$ref"].split("/")[-1]
                          for ref in self.schema["oneOf"])
        self.assertEqual(one_of_defs, set(expected))
        for rtype, keys in expected.items():
            definition = defs[rtype]
            optional = {"bound", "result"} if rtype == "rng" else set()
            self.assertEqual(set(definition["properties"]), set(keys) | optional,
                             f"schema properties drift for {rtype}")
            required = set(definition["required"])
            self.assertEqual(required, set(keys), f"schema required drift for {rtype}")

    def test_summary_nested_defs_mirror_contract(self):
        summary = self.schema["$defs"]["summary"]["properties"]
        for group, keys in tc.SUMMARY_NESTED_KEYS.items():
            node = summary[group]
            self.assertEqual(set(node["properties"]), set(keys),
                             f"schema summary.{group} drift")
            self.assertEqual(set(node["required"]), set(keys),
                             f"schema summary.{group} required drift")

    def test_schema_constants(self):
        header = self.schema["$defs"]["header"]["properties"]
        self.assertEqual(header["schema"]["const"], tc.SCHEMA_ID)
        self.assertEqual(header["source"]["enum"],
                         ["host", "original", "synthetic"])
        rng = self.schema["$defs"]["rng"]
        self.assertEqual(rng["dependentRequired"],
                         {"bound": ["result"], "result": ["bound"]})
        self.assertEqual(self.schema["$defs"]["score"]["properties"]["type"]["const"],
                         "score")


class ReplayUtilityTests(unittest.TestCase):
    def test_load_scenarios(self):
        scenarios = replay.load_scenarios()
        self.assertEqual([s["name"] for s in scenarios],
                         ["ds4_boot_to_settings", "keyboard_fast_flow",
                          "rng_probe_seed42"])
        for scenario in scenarios:
            self.assertIsNotNone(scenario["script_path"])
            self.assertTrue(scenario["script_path"].is_file())
            self.assertEqual(scenario["backend"], "software")
        rng_config = replay._resolve_run_config("rng_probe_seed42")
        self.assertEqual(rng_config["seed"], 42)
        self.assertEqual(rng_config["rng_probe"], 3)
        self.assertEqual(rng_config["ticks"], 8)
        self.assertEqual(rng_config["flags"],
                         ["--skip-boot-flow", "--skip-splash"])
        overridden = replay._resolve_run_config(
            "keyboard_fast_flow", ticks=12, seed=7, rng_probe=2, width=64,
            height=36, fixed_dt=0.02, extra_flags=["--no-such-flag"])
        self.assertEqual(overridden["ticks"], 12)
        self.assertEqual(overridden["seed"], 7)
        self.assertEqual(overridden["rng_probe"], 2)
        self.assertEqual(overridden["width"], 64)
        self.assertEqual(overridden["height"], 36)
        self.assertEqual(overridden["fixed_dt"], 0.02)
        self.assertIn("--no-such-flag", overridden["flags"])
        cmd = replay._runtime_command(Path("dg_runtime"), Path("/data"),
                                      Path("/out/trace.jsonl"), overridden)
        self.assertIn("--jsonl-trace", cmd)
        self.assertIn("--fixed-dt", cmd)
        self.assertIn("--script", cmd)

    def test_bad_scenario_specs(self):
        with self.assertRaises(replay.ReplayError):
            replay._resolve_run_config("no_such_scenario_xyz")
        with self.assertRaises(replay.ReplayError):
            replay.load_scenarios(Path("does-not-exist.json"))

    def test_scenario_manifest_rejections(self):
        valid = {
            "contract": "dg-parity-scenarios",
            "version": 1,
            "scenarios": [{
                "name": "ok",
                "description": "ok",
                "script": "scenarios/rng_probe_seed42.script",
                "ticks": 8,
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            def load(doc):
                path = Path(tmp) / "scenarios.json"
                path.write_text(json.dumps(doc), encoding="utf-8")
                return replay.load_scenarios(path)

            self.assertEqual(load(valid)[0]["name"], "ok")

            def broken(mutator):
                doc = copy.deepcopy(valid)
                mutator(doc)
                with self.assertRaises(replay.ReplayError):
                    load(doc)

            broken(lambda d: d.update(contract="wrong"))
            broken(lambda d: d.update(version=2))
            broken(lambda d: d.update(scenarios=[]))
            broken(lambda d: d["scenarios"][0].update(name="bad name"))
            broken(lambda d: d["scenarios"][0].update(name="a" * 65))
            broken(lambda d: d["scenarios"][0].update(extra_key=1))
            broken(lambda d: d["scenarios"][0].update(ticks=0))
            broken(lambda d: d["scenarios"][0].update(seed=-1))
            broken(lambda d: d["scenarios"][0].update(seed=1 << 64))
            broken(lambda d: d["scenarios"][0].update(rng_probe=100_001))
            broken(lambda d: d["scenarios"][0].update(width=0))
            broken(lambda d: d["scenarios"][0].update(height=16385))
            broken(lambda d: d["scenarios"][0].update(backend="gnm"))
            broken(lambda d: d["scenarios"][0].update(fixed_dt=0.0))
            broken(lambda d: d["scenarios"][0].update(flags=[""]))
            broken(lambda d: d["scenarios"][0].update(script="scenarios/missing.script"))
            broken(lambda d: d["scenarios"][0].update(script="../scenarios.json"))
            broken(lambda d: d["scenarios"].append(
                copy.deepcopy(d["scenarios"][0])))

    def test_run_manifest_check_from_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            source_trace = SAMPLES_DIR / "rng_probe_seed42.jsonl"
            trace_bytes = source_trace.read_bytes()
            (run_dir / "trace.jsonl").write_bytes(trace_bytes)
            digest = replay.sha256_bytes(trace_bytes)
            (run_dir / "trace.sha256").write_text(
                f"{digest}  trace.jsonl\n", encoding="utf-8")
            records = _load_records("rng_probe_seed42.jsonl")
            header, summary = records[0], records[-1]
            manifest = {
                "contract": "dg-parity-trace-run",
                "version": 1,
                "schema": header["schema"],
                "scenario": header["scenario"],
                "source": header["source"],
                "synthetic": header["synthetic"],
                "ticks_requested": header["ticks_requested"],
                "ticks_run": summary["ticks_run"],
                "width": header["width"],
                "height": header["height"],
                "backend": header["backend"],
                "seed": header["seed"],
                "rng_probe": summary["rng_draws"],
                "trace_file": "trace.jsonl",
                "sha256_file": "trace.sha256",
                "trace_sha256": digest,
                "trace_bytes": len(trace_bytes),
                "records": len(records),
                "final_state": summary["final_state"],
                "final_stack": summary["final_stack"],
                "score": summary["score"],
                "record_counts": summary["record_counts"],
                "script_sha256": header["input_script_sha256"],
                "input_script_frames": header["input_script_frames"],
                "hashes": summary["hashes"],
            }
            (run_dir / "manifest.json").write_text(
                json.dumps(manifest, sort_keys=True, indent=2) + "\n",
                encoding="utf-8")
            result = replay.check_paths([str(run_dir)])
            self.assertTrue(result["ok"])
            self.assertEqual(result["kind"], "run")
            self.assertEqual(result["records"], len(records))

            # Tamper the manifest's score field.
            broken = copy.deepcopy(manifest)
            broken["score"] = 99
            (run_dir / "manifest.json").write_text(
                json.dumps(broken, sort_keys=True, indent=2) + "\n",
                encoding="utf-8")
            with self.assertRaises(replay.ReplayError):
                replay.check_paths([str(run_dir)])

            # Restore manifest; tamper trace bytes -> hash mismatch.
            (run_dir / "manifest.json").write_text(
                json.dumps(manifest, sort_keys=True, indent=2) + "\n",
                encoding="utf-8")
            (run_dir / "trace.jsonl").write_bytes(trace_bytes + b" ")
            with self.assertRaises(replay.ReplayError):
                replay.check_paths([str(run_dir)])

            # Restore trace; tamper sidecar -> sidecar mismatch.
            (run_dir / "trace.jsonl").write_bytes(trace_bytes)
            (run_dir / "trace.sha256").write_text(
                f"{'0' * 64}  trace.jsonl\n", encoding="utf-8")
            with self.assertRaises(replay.ReplayError):
                replay.check_paths([str(run_dir)])

    def test_samples_dir_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy_dir = Path(tmp) / "samples"
            shutil.copytree(SAMPLES_DIR, copy_dir)
            self.assertTrue(replay.check_paths([str(copy_dir)])["ok"])

            trace_path = copy_dir / "keyboard_fast_flow.jsonl"
            original = trace_path.read_bytes()
            trace_path.write_bytes(original + b"\n")
            with self.assertRaises(replay.ReplayError):
                replay.check_paths([str(copy_dir)])
            trace_path.write_bytes(original)

            sidecar_path = copy_dir / "keyboard_fast_flow.sha256"
            sidecar_original = sidecar_path.read_bytes()
            sidecar_path.write_bytes(sidecar_original.replace(b" ", b"  ", 1))
            with self.assertRaises(replay.ReplayError):
                replay.check_paths([str(copy_dir)])
            sidecar_path.write_bytes(sidecar_original)

            manifest_path = copy_dir / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["samples"][0]["records"] += 1
            manifest_path.write_text(
                json.dumps(manifest, sort_keys=True, indent=2) + "\n",
                encoding="utf-8")
            with self.assertRaises(replay.ReplayError):
                replay.check_paths([str(copy_dir)])

    def test_compare_traces(self):
        path = SAMPLES_DIR / "rng_probe_seed42.jsonl"
        same = replay.compare_traces(path, path)
        self.assertTrue(same["equal"])
        self.assertEqual(same["expected_sha256"], same["actual_sha256"])

        with tempfile.TemporaryDirectory() as tmp:
            records = _load_records("rng_probe_seed42.jsonl")
            records[-1]["score"] = 5
            other = Path(tmp) / "other.jsonl"
            other.write_text(_build_trace(records), encoding="utf-8")
            with self.assertRaises(replay.ReplayError) as ctx:
                replay.compare_traces(path, other)
            message = str(ctx.exception)
            self.assertIn("trace mismatch at seq=", message)
            self.assertIn("$.score", message)

            # Different record counts (both valid traces).
            keyboard = SAMPLES_DIR / "keyboard_fast_flow.jsonl"
            with self.assertRaises(replay.ReplayError):
                replay.compare_traces(path, keyboard)

    def test_cli_validate_hash_and_list(self):
        import io
        from contextlib import redirect_stdout
        out = io.StringIO()
        with redirect_stdout(out):
            rc = replay.main(["validate", str(SAMPLES_DIR / "rng_probe_seed42.jsonl")])
        self.assertEqual(rc, 0)
        self.assertIn("PASS", out.getvalue())
        self.assertIn("synthetic=true", out.getvalue())

        out = io.StringIO()
        with redirect_stdout(out):
            rc = replay.main(["hash", str(SAMPLES_DIR / "rng_probe_seed42.jsonl")])
        self.assertEqual(rc, 0)
        self.assertEqual(out.getvalue().strip(),
                         replay.sha256_file(SAMPLES_DIR / "rng_probe_seed42.jsonl"))

        out = io.StringIO()
        with redirect_stdout(out):
            rc = replay.main(["list"])
        self.assertEqual(rc, 0)
        self.assertIn("ds4_boot_to_settings", out.getvalue())

    def test_runtime_roundtrip_when_available(self):
        try:
            runtime = replay.find_runtime()
        except replay.ReplayError:
            self.skipTest("dg_runtime binary not available")
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "a"
            second = Path(tmp) / "b"
            manifest_a = replay.run_replay(
                "rng_probe_seed42", first, runtime_path=str(runtime))
            manifest_b = replay.run_replay(
                "rng_probe_seed42", second, runtime_path=str(runtime))
            self.assertEqual(manifest_a["validation"]["records"],
                             manifest_b["validation"]["records"])
            self.assertEqual(manifest_a["trace_sha256"],
                             manifest_b["trace_sha256"])
            self.assertEqual((first / "trace.jsonl").read_bytes(),
                             (second / "trace.jsonl").read_bytes())
            self.assertEqual(manifest_a["rng_probe"], 3)
            self.assertEqual(manifest_a["final_state"], "title")
            checked = replay.check_paths([str(first)])
            self.assertTrue(checked["ok"])
            compared = replay.compare_traces(first / "trace.jsonl",
                                             second / "trace.jsonl")
            self.assertTrue(compared["equal"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
