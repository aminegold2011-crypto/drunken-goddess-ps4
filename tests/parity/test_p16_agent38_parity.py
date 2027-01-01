#!/usr/bin/env python3
"""Tests for the p16 agent-38 recovered-model reference traces (separate corpus).

Standard library only.  Run from the repository root::

    python -m unittest discover -s tests/parity -p "test_*.py" -v

The p16 corpus is explicitly synthetic: traces are computed from the committed
recovered p06/p07/p08 Python models and are NOT original executable captures or
port output.  These tests pin the corpus hashes, replay specs, manifest gating
and curated edge-case values, and regenerate the corpus in a temporary mini
repository to prove byte-for-byte determinism.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.parity import diff as parity_diff  # noqa: E402
from tools.parity import goldens as parity_goldens  # noqa: E402
from tools.parity import p16_agent38_emit as emit  # noqa: E402
from tools.parity import runner as parity_runner  # noqa: E402
from tools.parity import run_parity  # noqa: E402
from tools.parity import schema as parity_schema  # noqa: E402

PARITY_DIR = REPO_ROOT / "tools" / "parity"
P16_MANIFEST = PARITY_DIR / "p16_agent38_manifest.json"
P16_GOLDENS = PARITY_DIR / "p16_agent38_goldens"
P16_REPLAYS = P16_GOLDENS / "replays"

EXPECTED = {
    "p16_agent38_search_flow": {
        "entry_id": "p16_agent38.search_flow",
        "records": 77,
        "sha256": "d7f0e0713135b3098c067a0d12777849acf09449027be01e1e031a928b64fc18",
        "provenance": "synthetic-p16-recovered-search-rules",
        "screens": ["search"],
        "last_tick": 17,
    },
    "p16_agent38_scoring_flow": {
        "entry_id": "p16_agent38.scoring_flow",
        "records": 169,
        "sha256": "2db2e45eeb224c1a56d0d40fcacfb6cd28d0d735d8ed1e1eec2df98d337c1652",
        "provenance": "synthetic-p16-recovered-scoring-rules",
        "screens": ["bar_round", "result"],
        "last_tick": 126,
    },
    "p16_agent38_fam_flow": {
        "entry_id": "p16_agent38.fam_flow",
        "records": 77,
        "sha256": "159be26820b3d3301327a5126c8cf5b13d9a56ec5c477739441714407986318d",
        "provenance": "synthetic-p16-recovered-fam-rules",
        "screens": ["bar_round"],
        "last_tick": 9,
    },
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_trace(name: str) -> list:
    return parity_schema.parse_trace_file(P16_GOLDENS / f"{name}.jsonl")


def events(records: list, name: str) -> list:
    return [r["data"] for r in records if r.get("type") == "event" and r.get("name") == name]


def call_run_parity(args: list) -> tuple:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = run_parity.main([str(a) for a in args])
    return rc, out.getvalue(), err.getvalue()


def make_minimal_repo(dst: Path) -> Path:
    """Create a tiny repo tree containing only what the emitter needs."""
    parity = dst / "tools" / "parity"
    gameplay = dst / "tools" / "gameplay"
    data = dst / "analysis" / "gameplay" / "extracted" / "data"
    (data / "tables").mkdir(parents=True)
    parity.mkdir(parents=True, exist_ok=True)
    gameplay.mkdir(parents=True, exist_ok=True)
    for name in ("__init__.py", "schema.py", "diff.py", "goldens.py", "p16_agent38_emit.py"):
        shutil.copy2(PARITY_DIR / name, parity / name)
    for name in ("p06_search_rules_oracle.py", "p07_scoring_model.py", "fam_runtime_model.py"):
        shutil.copy2(REPO_ROOT / "tools" / "gameplay" / name, gameplay / name)
    source_data = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data"
    for rel in (
        "tables/DT_PlayerLevelStatus.json",
        "skill_items.json",
        "game_levels.json",
        "key_items.json",
        "main_game_rule.json",
    ):
        target = data / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_data / rel, target)
    return dst


class ManifestAndCorpusTests(unittest.TestCase):
    def test_manifest_entries_are_synthetic_and_pinned(self) -> None:
        manifest = parity_goldens.load_manifest(P16_MANIFEST)
        self.assertEqual(manifest["schema"], "dg-parity-golden-index")
        self.assertEqual(manifest["version"], 1)
        self.assertEqual(len(manifest["entries"]), 3)
        by_scenario = {entry["scenario"]: entry for entry in manifest["entries"]}
        self.assertEqual(set(by_scenario), set(EXPECTED))
        for scenario, expected in EXPECTED.items():
            entry = by_scenario[scenario]
            self.assertEqual(entry["id"], expected["entry_id"])
            self.assertEqual(entry["source"], "synthetic")
            self.assertEqual(entry["provenance"], expected["provenance"])
            self.assertTrue(entry["provenance"].startswith("synthetic-p16-recovered-"))
            self.assertEqual(entry["tolerance_profile"], "exact")
            self.assertTrue(entry["gate"])
            self.assertEqual(entry["records"], expected["records"])
            self.assertEqual(entry["sha256"], expected["sha256"])
            self.assertEqual(entry["screens"], expected["screens"])
            self.assertEqual(entry["added_by"], "agent-38")
            self.assertEqual(entry["path"], f"p16_agent38_goldens/{scenario}.jsonl")
            self.assertEqual(
                entry["replay"], f"p16_agent38_goldens/replays/{scenario}.replay.json"
            )
            golden_path = PARITY_DIR / entry["path"]
            self.assertEqual(sha256_file(golden_path), expected["sha256"])
            self.assertEqual(golden_path.stat().st_size, entry["bytes"])
            self.assertIsNotNone(parity_goldens.REPLAY_PATH_RE.match(entry["replay"]))

    def test_golden_traces_are_canonical_labelled_and_not_original(self) -> None:
        manifest = parity_goldens.load_manifest(P16_MANIFEST)
        for entry in manifest["entries"]:
            path = PARITY_DIR / entry["path"]
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn("\r", raw)
            self.assertTrue(raw.endswith("\n"))
            records = parity_schema.parse_trace_text(raw, origin=entry["path"])
            self.assertEqual(
                raw, parity_schema.canonical_trace_text(records), entry["scenario"]
            )
            self.assertEqual(len(records), entry["records"])
            header = records[0]
            self.assertEqual(header["source"], "synthetic")
            self.assertNotEqual(header["source"], "original")
            self.assertNotIn("original_exe_sha256", header)
            self.assertEqual(header["scenario"], entry["scenario"])
            self.assertEqual(header["provenance"], entry["provenance"])
            self.assertEqual(header["screens"], entry["screens"])
            self.assertEqual(header["tick_rate"], 60)
            self.assertEqual(header["session"], entry["scenario"])
            self.assertIn("not an original executable capture", header["evidence"])
            self.assertEqual(header["capture_tool"], "p16_agent38_recovered_model_emitter")
            summary = records[-1]
            self.assertEqual(summary["result"], "ok")
            self.assertIn(summary["final_screen"], header["screens"])
            self.assertEqual(summary["tick"], EXPECTED[entry["scenario"]]["last_tick"])
            self.assertEqual(summary["counters"]["body_records"], len(records) - 2)

    def test_replay_specs_use_command_producer_with_placeholders(self) -> None:
        manifest = parity_goldens.load_manifest(P16_MANIFEST)
        for entry in manifest["entries"]:
            replay_path = PARITY_DIR / entry["replay"]
            raw_text = replay_path.read_text(encoding="utf-8")
            self.assertTrue(raw_text.endswith("\n"))
            spec = parity_runner.load_replay_spec(replay_path)
            self.assertEqual(parity_runner.validate_replay_spec(spec), [])
            self.assertEqual(spec["schema"], "dg-parity-replay-v1")
            self.assertEqual(spec["id"], entry["scenario"])
            self.assertEqual(spec["scenario"], entry["scenario"])
            self.assertEqual(spec["producer"], "command")
            self.assertEqual(spec["tick_rate"], 60)
            self.assertEqual(spec["ticks"], EXPECTED[entry["scenario"]]["last_tick"] + 1)
            self.assertEqual(spec["screens"], entry["screens"])
            self.assertLessEqual(spec["timeout_s"], 60)
            argv = spec["argv"]
            self.assertIn("tools/parity/p16_agent38_emit.py", argv)
            self.assertIn("--replay", argv)
            self.assertIn("{replay}", argv)
            self.assertIn("--out", argv)
            self.assertIn("{out}", argv)
            self.assertIn("--repo", argv)
            self.assertIn("{repo}", argv)
            self.assertEqual(set(spec), {
                "schema", "id", "scenario", "producer", "argv", "tick_rate",
                "ticks", "screens", "description", "timeout_s",
            })

    def test_replays_execute_byte_identically_to_goldens(self) -> None:
        manifest = parity_goldens.load_manifest(P16_MANIFEST)
        for entry in manifest["entries"]:
            replay_path = PARITY_DIR / entry["replay"]
            records, meta = parity_runner.execute_replay(
                replay_path, repo_root=REPO_ROOT
            )
            self.assertEqual(meta["producer"], "command")
            self.assertEqual(meta["id"], entry["scenario"])
            self.assertEqual(parity_schema.validate_trace(records), [])
            self.assertEqual(len(records), entry["records"])
            self.assertEqual(parity_schema.trace_sha256(records), entry["sha256"])
            golden_records = load_trace(entry["scenario"])
            report = parity_diff.diff_traces(
                golden_records, records, parity_diff.PROFILES["exact"]
            )
            self.assertTrue(report["pass"], entry["scenario"])
            self.assertEqual(report["counts"]["mismatches"], 0)
            self.assertEqual(
                report["counts"]["compared_record_pairs"], entry["records"] - 1
            )

    def test_separate_manifest_gate_passes_with_documented_coverage_gaps(self) -> None:
        manifest = parity_goldens.load_manifest(P16_MANIFEST)
        gaps = parity_goldens.coverage_gaps(manifest)
        self.assertEqual(
            set(gaps), {"boot", "title", "menu", "save", "load", "settings"}
        )
        matrix = parity_goldens.coverage(manifest["entries"])
        covered = {screen for screen, data in matrix.items() if data["gate"]}
        self.assertEqual(covered, {"search", "bar_round", "result"})
        rc, out, err = call_run_parity(
            [
                "gate",
                "--manifest",
                str(P16_MANIFEST),
                "--allow-coverage-gaps",
            ]
        )
        self.assertEqual(rc, 0, err)
        self.assertIn("PARITY GATE PASS", out)
        self.assertIn("gate_passed=3 gate_failed=0", out)
        self.assertIn("sources={'original': 0, 'synthetic': 3}", out)
        # The corpus is deliberately separate: all entries are synthetic and
        # only cover p16 gameplay screens, so the strict gate reports FAIL.
        rc_strict, out_strict, _err_strict = call_run_parity(
            ["gate", "--manifest", str(P16_MANIFEST)]
        )
        self.assertEqual(rc_strict, 1)
        self.assertIn("PARITY GATE FAIL", out_strict)
        self.assertIn("gate_passed=3 gate_failed=0", out_strict)

    def test_write_corpus_regenerates_committed_files_byte_for_byte(self) -> None:
        committed = [P16_MANIFEST]
        committed += sorted(P16_GOLDENS.glob("*.jsonl"))
        committed += sorted(P16_REPLAYS.glob("*.replay.json"))
        self.assertEqual(len(committed), 7)
        with tempfile.TemporaryDirectory(prefix="p16-a38-regen-") as tmp:
            repo = make_minimal_repo(Path(tmp))
            proc = subprocess.run(
                [
                    sys.executable,
                    str(repo / "tools" / "parity" / "p16_agent38_emit.py"),
                    "--write-corpus",
                    "--repo",
                    str(repo),
                ],
                cwd=str(repo),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("WROTE corpus manifest=p16_agent38_manifest.json entries=3", proc.stdout)
            for original in committed:
                rel = original.relative_to(PARITY_DIR)
                generated = repo / "tools" / "parity" / rel
                self.assertTrue(generated.is_file(), str(rel))
                self.assertEqual(
                    generated.read_bytes(),
                    original.read_bytes(),
                    f"regenerated {rel.as_posix()} drifted from committed bytes",
                )
            manifest_sha = hashlib.sha256(
                (repo / "tools" / "parity" / "p16_agent38_manifest.json").read_bytes()
            ).hexdigest()
            self.assertEqual(
                manifest_sha,
                "406d36b9df6c363d2128b9423e4cfb9627643cbfed7fe88751dcbea4f1ceef92",
            )

    def test_emitter_rejects_malformed_replay_inputs(self) -> None:
        base_spec = {
            "id": "p16_agent38_scoring_flow",
            "scenario": "p16_agent38_scoring_flow",
            "screens": ["bar_round", "result"],
            "tick_rate": 60,
        }
        with self.assertRaises(emit.EmitError):
            emit.build_trace({**base_spec, "scenario": "no_such_scenario"}, REPO_ROOT)
        with self.assertRaises(emit.EmitError):
            emit.build_trace({**base_spec, "id": ""}, REPO_ROOT)
        with self.assertRaises(emit.EmitError):
            emit.build_trace({**base_spec, "screens": ["search"]}, REPO_ROOT)
        for bad_rate in (0, 1001, True, "60", None):
            with self.assertRaises(emit.EmitError):
                emit.build_trace({**base_spec, "tick_rate": bad_rate}, REPO_ROOT)
        with self.assertRaises(emit.EmitError):
            emit.build_trace({**base_spec, "description": "x" * 2001}, REPO_ROOT)

    def test_emitter_cli_usage_error_exit_code(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(PARITY_DIR / "p16_agent38_emit.py")],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("usage:", proc.stderr)


class RecoveredModelEdgeTests(unittest.TestCase):
    """Pin curated edge values carried by the synthetic reference traces."""

    def test_search_flow_edges(self) -> None:
        records = load_trace("p16_agent38_search_flow")
        self.assertEqual(records[2]["value"], 2506959427)
        self.assertEqual(records[2]["stream"], "search.lcg")
        self.assertEqual(
            events(records, "search.rng.lcg")[0],
            {"seed": 305419896, "new_seed": 2506959427, "unit": 0.5836969614028931},
        )
        self.assertEqual(events(records, "search.rng_index")[0]["index"], 58)
        self.assertEqual(events(records, "search.pass1_select_byte")[0]["byte"], 7)
        self.assertEqual(
            events(records, "search.fisher_yates.result")[0],
            {"items": "C,E,D,B,A", "result_seed": 2911442828, "seed": 305419896, "swaps": 4},
        )
        self.assertEqual(events(records, "search.pick_grouped")[0]["picked_id"], "b")
        self.assertEqual(events(records, "search.pick_grouped")[0]["result_seed"], 3713445706)
        self.assertEqual(events(records, "search.pick_weighted")[0]["picked_id"], "y")
        self.assertEqual(events(records, "search.slot_choice")[0]["cap"], 60)
        acquire_reasons = [e["reason"] for e in events(records, "search.acquire_soul")]
        self.assertEqual(
            acquire_reasons,
            ["acquired", "already_acquired", "insufficient_coin", "acquired",
             "acquired", "disabled", "not_found", "no_progress"],
        )
        self.assertEqual(
            events(records, "search.soul_eligibility")[0],
            {"case": "non_unique_acquired_blocked", "eligible": False},
        )
        reduce_cases = events(records, "search.reduce_search_count")
        self.assertEqual(reduce_cases[1]["touched"], False)
        self.assertEqual(reduce_cases[1]["skip_flag_after"], 0)
        self.assertEqual(
            events(records, "search.can_search")[0],
            {"count_0": False, "count_2": True},
        )
        self.assertEqual(
            events(records, "search.save_count_clamp")[0], {"sum_9": 5, "sum_neg3": 0}
        )
        self.assertEqual(
            events(records, "search.quantize_speed")[0],
            {"q_200": 130, "q_50": 50, "q_97_5": 100},
        )
        self.assertEqual(events(records, "search.search_speed")[0]["bits"], "43a50000")
        self.assertEqual(events(records, "search.search_speed")[0]["value"], 330.0)
        finish = events(records, "search.confirm_finish_search")
        self.assertEqual(
            [(e["case"], e["command"], e["target"]) for e in finish],
            [
                ("fam_in_room_stool", "ShowBlackBelt", ""),
                ("silver_level1", "RunScript", "CS_EVENT_040_00"),
                ("gold_level2", "RunScript", "CS_EVENT_070_00"),
                ("silver_gold_level3", "RunScript", "CS_EVENT_120_00"),
                ("default_fam_talk", "RunScript", "CS_Search_FamTalk_Normal"),
            ],
        )
        grants = events(records, "search.grant_key_item")
        self.assertEqual([g["reason"] for g in grants], ["granted", "not_found", "challenge_gate"])
        advance = events(records, "search.advance_level")[0]
        self.assertEqual(advance["level"], 2)
        self.assertEqual(advance["removed"], "KEY_SILVER")
        self.assertEqual(advance["win_count"], 0)
        self.assertEqual(
            [e["reason"] for e in events(records, "search.advance_level")],
            ["advanced", "locked", "gate", "max_level"],
        )
        # Recovered gate 0x144e13590: (win+1)+N <= required_wins; the fixture
        # uses required_wins=20 so both skip_5 calls succeed.
        self.assertEqual(
            events(records, "search.can_advance_challenge")[0],
            {"n5": True, "n10": True},
        )
        challenge = events(records, "search.advance_challenge")
        self.assertEqual([c["ok"] for c in challenge], [False, True, True])
        self.assertEqual([c["win_count"] for c in challenge], [0, 5, 10])
        self.assertEqual([c["coins"] for c in challenge], [1000, 600, 200])
        self.assertEqual(
            [c["reason"] for c in challenge],
            ["cost_mismatch", "", ""],
        )
        summary = records[-1]["counters"]
        self.assertEqual(summary["rng_draws"], 6)
        self.assertEqual(summary["soul_acquisitions"], 3)

    def test_scoring_flow_edges(self) -> None:
        records = load_trace("p16_agent38_scoring_flow")
        tables = events(records, "scoring.xp_table")
        self.assertEqual(tables[0]["max_xp"], 1372)
        self.assertEqual(tables[1]["max_xp"], 1934)
        self.assertEqual(tables[0]["level2"], 30)
        self.assertEqual(tables[1]["level2"], 33)
        levels = [
            (e["difficulty"], e["xp"], e["level"])
            for e in events(records, "scoring.calc_level")
        ]
        self.assertEqual(
            levels,
            [
                (0, 0, 1), (0, 29, 1), (0, 30, 2), (0, 62, 2), (0, 63, 3),
                (1, 32, 1), (1, 33, 2), (1, 70, 2), (1, 71, 3),
            ],
        )
        xp = events(records, "scoring.battle_xp")
        self.assertEqual([(e["amount"], e["total_xp"], e["level"]) for e in xp],
                         [(29, 29, 1), (34, 63, 3), (100, 163, 5)])
        self.assertEqual([e["leveled_up"] for e in xp], [False, True, True])
        self.assertEqual([e["level_up_params"] for e in xp], [0, 3, 1])
        zero = events(records, "scoring.battle_xp_zero")[0]
        self.assertEqual(zero["total_xp"], 10)
        self.assertEqual(zero["run_alcohol_consumed"], 0)
        self.assertEqual(zero["broadcast_flag"], 1)
        victory = {e["case"]: e for e in events(records, "scoring.victory_coin")}
        self.assertEqual(victory["no_overkill"]["reward"], 56)
        self.assertEqual(victory["overkill_scaled_multipliers"]["reward"], 720)
        self.assertTrue(victory["overkill_scaled_multipliers"]["overkill"])
        self.assertEqual(victory["overkill_blocked_status_flag"]["reward"], 165)
        self.assertFalse(victory["overkill_blocked_status_flag"]["overkill"])
        self.assertEqual(victory["negative_level_multiplier"]["reward"], 0)
        self.assertEqual(victory["negative_level_multiplier"]["multiplier"], 0)
        self.assertEqual(victory["null_level_multiplier_fallback"]["multiplier"], 2)
        self.assertEqual(victory["null_level_multiplier_fallback"]["reward"], 30)
        self.assertEqual(victory["overkill_exact_margin"]["reward"], 90)
        self.assertTrue(victory["overkill_exact_margin"]["overkill"])
        self.assertEqual(victory["overkill_below_margin"]["reward"], 39)
        self.assertFalse(victory["overkill_below_margin"]["overkill"])
        decks = {e["case"]: e for e in events(records, "scoring.deck_bonus")}
        self.assertEqual(decks["pair_same_2"]["bonus"], 45)
        self.assertEqual(decks["triple_same_3"]["bonus"], 58)
        self.assertEqual(decks["triple_same_3_scaled"]["bonus"], 87)
        self.assertEqual(decks["quad_same_4_no_type_bonus"]["bonus"], 8)
        self.assertEqual(decks["empty"]["bonus"], 0)
        self.assertEqual(decks["single_special"]["bonus"], 8)
        signed = [
            (e["value"], e["leading_space"], e["text"])
            for e in events(records, "scoring.signed_text")
        ]
        self.assertEqual(
            signed,
            [
                (5, False, "+5"), (5, True, "+ 5"),
                (0, False, "+0"), (0, True, "+ 0"),
                (-5, False, "-5"), (-5, True, "- 5"),
                (-28, False, "-28"), (-28, True, "- 28"),
            ],
        )
        plans = {e["case"]: e for e in events(records, "scoring.overkill_plan")}
        self.assertEqual(plans["absent"]["call_show"], True)
        self.assertEqual(plans["exists_fading"]["call_show"], False)
        self.assertEqual(plans["exists_fading"]["restart_slide"], True)
        self.assertEqual(plans["exists_idle"]["restart_slide"], False)
        overkill = {e["case"]: e["overkill"] for e in events(records, "scoring.overkill")}
        self.assertEqual(
            overkill,
            {
                "excess_9_below_margin": False,
                "excess_10_exact_margin": True,
                "excess_15_status_flag_set": False,
                "fam_null": False,
                "player_status_null": False,
            },
        )
        self.assertEqual(
            events(records, "scoring.wb_coin_done")[0],
            {"goal": 1000, "final": 1000, "ticks": 97, "first_step": 28, "last_step": 1},
        )
        self.assertEqual(
            events(records, "scoring.wb_coin_down")[0],
            {"current": 100, "goal": 40, "step": 3, "next": 97},
        )
        coin_scores = [r for r in records if r.get("type") == "score" and r["target"] == "coin_display"]
        self.assertEqual(len(coin_scores), 97)
        self.assertEqual(coin_scores[-1]["value"], 1000)

    def test_fam_flow_edges(self) -> None:
        records = load_trace("p16_agent38_fam_flow")
        inner = {e["case"]: e["eligible"] for e in events(records, "fam.eligible_inner")}
        self.assertEqual(inner["no_requirements"], True)
        self.assertEqual(inner["three_special_unlocked_excludes_transform"], False)
        self.assertEqual(inner["required_ids_missing"], False)
        eligible = {e["case"]: e["eligible"] for e in events(records, "fam.eligible")}
        self.assertEqual(eligible["below_percent_4_of_10"], False)
        self.assertEqual(eligible["exact_percent_5_of_10"], True)
        self.assertEqual(eligible["ignore_alcohol_condition"], True)
        self.assertEqual(eligible["max_zero_with_requirement"], False)
        scaling = events(records, "fam.weight_scaling")
        self.assertEqual(scaling[1]["value"], 0.5)
        self.assertEqual(scaling[2]["value"], 0.3333333432674408)  # F32 rounding of 1/3
        self.assertEqual(scaling[3]["value"], 1.0)  # clamp above max
        self.assertEqual(scaling[4]["value"], 0.0)  # max 0 guard
        self.assertEqual(scaling[5]["value"], 2.0)
        weighted = events(records, "fam.weighted_pick_rand15")
        self.assertEqual([w["chosen_id"] for w in weighted], [1, 3])
        fallback = {e["case"]: e["chosen_id"] for e in events(records, "fam.weighted_pick_fallback")}
        self.assertEqual(fallback, {"zero_scaled_falls_back_to_raw": 1, "zero_total_returns_null": -1})
        combos = events(records, "fam.combine_categories")
        self.assertEqual(combos[0]["result"], 5)
        self.assertEqual(combos[4]["result"], 9)
        bad = [c for c in combos if not c["matches_reference"]]
        self.assertEqual(len(bad), 3)
        self.assertTrue(all(c["result"] == 0 for c in bad))
        cutin = events(records, "fam.cutin_branch")[0]
        self.assertEqual(cutin["category_0"], "fullscreen_movie")
        self.assertEqual(cutin["category_4"], "in_scene_cutin")
        gauge = {e["case"]: e for e in events(records, "fam.gauge")}
        self.assertEqual(gauge["add_4_overflow"]["overflow"], 3)
        self.assertEqual(gauge["add_4_overflow"]["gauge"], 3)
        self.assertTrue(gauge["add_4_overflow"]["full"])
        self.assertEqual(gauge["reset_carry"]["gauge"], 1)
        self.assertEqual(gauge["reset_carry"]["overflow"], 0)
        blessing = {e["case"]: e for e in events(records, "fam.blessing")}
        self.assertEqual(blessing["increment_once_skips_flagged_and_skip"]["after"], 48)
        self.assertEqual(blessing["increment_once_skips_flagged_and_skip"]["updated"], 1)
        self.assertEqual(blessing["count_cap_16"]["applied"], 0)
        self.assertEqual(blessing["alcohol_clamped_99"]["after"], 99)
        costs = {e["case"]: e["cost"] for e in events(records, "fam.cost_scaler")}
        # Native-exact CostScaler (0x144decd20): float32 b/c (0.9f = 0.899999976...),
        # 1.0f invalid-input fallbacks, clamp 2147483647 (agent-32 real-exe vectors).
        self.assertEqual(costs, {"basic": 134, "negative_b_fallback": 89,
                                 "negative_c_fallback": 100, "clamp_cap": 700000000})
        changes = {e["case"]: e["cost"] for e in events(records, "fam.rule_change_cost")}
        self.assertEqual(changes["non_combo_third_change"], 269)
        self.assertEqual(changes["combo_cached_cost"], 44)
        reroll_events = {e["case"]: e for e in events(records, "fam.reroll_cost")}
        rerolls = {case: e["cost"] for case, e in reroll_events.items()}
        self.assertEqual(rerolls["epoch_match_count1_free1"], 0)
        self.assertEqual(rerolls["epoch_match_count2_free1"], 44)
        self.assertEqual(rerolls["epoch_mismatch_count5_free1"], 0)
        # Erratum D1 (0x144df0c30 jge path, p87 agent-11): same-epoch
        # count>=cached_max keeps +0x670 (cached_max) unchanged (0 here);
        # only the epoch-mismatch path writes count (5).
        self.assertEqual(
            {case: e["new_cached_max"] for case, e in reroll_events.items()},
            {
                "epoch_match_count0_free1": 0,
                "epoch_match_count1_free1": 0,
                "epoch_match_count2_free1": 0,
                "epoch_mismatch_count5_free1": 5,
            },
        )
        selects = {e["case"]: e for e in events(records, "fam.select_skill")}
        self.assertEqual(selects["single_rand15_0"]["item_id"], 1)
        self.assertEqual(selects["single_rand15_29000"]["item_id"], 5)
        self.assertTrue(selects["explicit_combo_forced"]["is_combo"])
        self.assertTrue(selects["random_pair_boundary"]["is_combo"])
        self.assertEqual(selects["chance_hit"]["combo_cost"], 77)
        self.assertFalse(selects["chance_miss"]["is_combo"])
        self.assertEqual(
            events(records, "fam.selector_eligible")[0]["eligible_ids"], "1,2,3,5"
        )
        self.assertEqual(
            events(records, "fam.selector_weight_scaling")[0]["id2_scale"],
            0.800000011920929,
        )
        summary = records[-1]["counters"]
        self.assertEqual(summary["rng_draws"], 2)
        self.assertEqual(summary["selector_combos"], 3)
        self.assertEqual(summary["selector_singles"], 3)


if __name__ == "__main__":
    unittest.main()
