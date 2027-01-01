#!/usr/bin/env python3
"""Tests for the p47 original A/V cue function dossier (schema /1).

Run from the repository root:

  python -X utf8 -m unittest tests.rev.test_av_cue_dossier -v

The tests validate the committed deterministic artifacts
(``analysis/rev/av_cue_functions.json`` and ``docs/rev/av_cue_dossier.md``)
against their source semantics, the independent exe verification record, the
p13 cross-check, and the 107 deterministic evaluator vectors.  No original
binary or media file is needed unless the optional exe reproducibility test is
run with ``DGPS4_ORIGINAL_EXE`` (or the default fleet cache path) present.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
REV_TOOLS = REPO_ROOT / "tools" / "rev"
if str(REV_TOOLS) not in sys.path:
    sys.path.insert(0, str(REV_TOOLS))

import av_cue_semantics as S  # noqa: E402
import av_cue_vectors as V  # noqa: E402

JSON_PATH = REPO_ROOT / "analysis" / "rev" / "av_cue_functions.json"
MD_PATH = REPO_ROOT / "docs" / "rev" / "av_cue_dossier.md"
BUILDER = REV_TOOLS / "build_av_cue_dossier.py"
VERIFIER = REV_TOOLS / "verify_av_cue_exe.py"
VERIFICATION = REPO_ROOT / "analysis" / "rev" / "av_cue_exe_verification.json"
CROSSCHECK = REPO_ROOT / "analysis" / "rev" / "av_cue_p13_crosscheck.json"
PSEUDOCODE = REPO_ROOT / "analysis" / "rev" / "av_cue_pseudocode.json"

# Pinned hashes/lengths of the committed deterministic outputs.
# Re-pinned for the wave-5 uniform720 prepared_movies_manifest (370f53cf), which
# changed the recorded input size/hash and the rendered dossier (same bytes for
# the Markdown, +28 bytes in JSON for the new 292,017/370f53cf input record).
PINNED_JSON_BYTES = 4610629
PINNED_JSON_SHA256 = "9d9d1387db856a0cf9e8a959016945f8734dd490a8fca673f85a3565c636e26c"
PINNED_MD_BYTES = 1380734
PINNED_MD_SHA256 = "caa534dd0ebe9129d43f5fbb445ab4e9f564cf5137d0a8c81d6eeb2d5a886d9b"

MISSING_VOICE_KEYS = [
    "EVE_090_035", "EVE_220_000_00", "EVE_220_000_01",
    "EVE_220_000_02", "EVE_END02_045", "EVE_END03_020",
    "EVE_END10_001", "EVE_END10_002", "EVE_END10_003", "EVE_END10_004",
]

# 23 commands in the canonical p47 order with ctor/execute/vtable addresses.
EXPECTED_ADDRESSES = {
    "PlayBGM": ("0x144d646d0", "0x144d64890", "0x147872510"),
    "PlaySE": ("0x144d64c20", "0x144d64e40", "0x1478748a0"),
    "StopBGM": ("0x144d65760", "0x144d65790", "0x14788f2f8"),
    "StopSE": ("0x144d657d0", "0x144d65810", "0x147890658"),
    "SetBGMVolume": ("0x144d65230", "0x144d653e0", "0x14787b1f8"),
    "SetChallengeBGMLevel": ("0x144d73be0", "0x144d73c10", "0x14787bb78"),
    "SetVoiceEffect": ("0x144d65570", "0x144d655b0", "0x14787f1f8"),
    "ClearVoiceEffect": ("0x144d643f0", "0x144d64420", "0x147861c38"),
    "PlayMovie": ("0x144d81600", "0x144d81860", "0x147874230"),
    "PlayFullscreenMovie": ("0x144d80f90", "0x144d812a0", "0x147873ef0"),
    "PlaySkillMovie": ("0x144d81d30", "0x144d81e90", "0x147875230"),
    "PreloadMovie": ("0x144d834e0", "0x144d83600", "0x147876230"),
    "PauseMovie": ("0x144d80080", "0x144d800b0", "0x1478721f0"),
    "StopMovie": ("0x144d8c4e0", "0x144d8c510", "0x147890338"),
    "HideFullscreenMovie": ("0x144d7f400", "0x144d7f430", "0x14786f238"),
    "WaitFullscreenMovie": ("0x144d8e590", "0x144d8e6a0", "0x147892668"),
    "WaitMovieTime": ("0x144d8e8b0", "0x144d8e9c0", "0x1478929a0"),
    "PlaySequence": ("0x144d66ba0", "0x144d673b0", "0x147874ef8"),
    "Dialogue": ("0x144d7bee0", "0x144d7c790", "0x147860f98"),
    "DialogueNoVoice": ("0x144d7e720", "0x144d7c790", "0x147860f98"),
    "VoiceSyncDialogue": ("0x144d8c660", "0x144d7c790", "0x147891320"),
    "AcceptDialogue": ("0x144d7b410", "0x144d7b470", "0x147861570"),
    "ChoiceDialogue": ("0x144d7b440", "0x144d7b470", "0x147861278"),
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class AvCueDossierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.json_bytes = JSON_PATH.read_bytes()
        cls.md_bytes = MD_PATH.read_bytes()
        cls.doc = json.loads(cls.json_bytes.decode("utf-8"))
        cls.md = cls.md_bytes.decode("utf-8")

    def test_files_are_lf_and_pinned(self):
        self.assertNotIn(b"\r", self.json_bytes, "JSON must use LF endings")
        self.assertNotIn(b"\r", self.md_bytes, "Markdown must use LF endings")
        self.assertEqual(len(self.json_bytes), PINNED_JSON_BYTES)
        self.assertEqual(_sha256(self.json_bytes), PINNED_JSON_SHA256)
        self.assertEqual(len(self.md_bytes), PINNED_MD_BYTES)
        self.assertEqual(_sha256(self.md_bytes), PINNED_MD_SHA256)
        self.assertIn(PINNED_JSON_SHA256, self.md)
        self.assertIn(str(PINNED_JSON_BYTES), self.md)
        self.assertLess(len(self.json_bytes), 5 * 1024 * 1024)

    def test_builder_check_mode(self):
        proc = subprocess.run(
            [sys.executable, str(BUILDER), "--check"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=300)
        self.assertEqual(proc.returncode, 0,
                         "builder --check failed:\n%s\n%s" % (proc.stdout, proc.stderr))
        self.assertIn("check OK", proc.stdout)
        self.assertIn(PINNED_JSON_SHA256, proc.stdout)
        self.assertIn(PINNED_MD_SHA256, proc.stdout)

    def test_schema_and_scope(self):
        doc = self.doc
        self.assertEqual(doc["schema"], "dgps4.av-cue-functions/1")
        self.assertEqual(doc["task"], "p47")
        self.assertEqual(doc["generator"], "tools/rev/build_av_cue_dossier.py")
        self.assertEqual(doc["generator_version"], S.GENERATOR_VERSION)
        scope = doc["scope"]
        self.assertEqual(scope["commands"], S.COMMANDS)
        self.assertEqual(len(scope["commands"]), 23)
        self.assertEqual(len(scope["audio_commands"]), 8)
        self.assertEqual(len(scope["video_commands"]), 10)
        self.assertEqual(len(scope["dialogue_commands"]), 5)
        self.assertEqual(
            set(scope["audio_commands"]) | set(scope["video_commands"]) |
            set(scope["dialogue_commands"]), set(scope["commands"]))
        self.assertTrue(set(scope["audio_commands"]).isdisjoint(scope["video_commands"]))
        self.assertTrue(set(scope["audio_commands"]).isdisjoint(scope["dialogue_commands"]))
        self.assertTrue(set(scope["video_commands"]).isdisjoint(scope["dialogue_commands"]))
        self.assertFalse(doc["source_exe"]["committed"])
        self.assertEqual(doc["source_exe"]["sha256"], S.EXE_SHA256)
        self.assertEqual(doc["source_exe"]["size_bytes"], S.EXE_SIZE_BYTES)
        self.assertTrue(doc["source_exe"]["verification"]["identity_ok"])

    def test_headline_counts(self):
        s = self.doc["summary"]
        self.assertEqual(s["commands"], 23)
        self.assertEqual(s["commands_by_kind"], {"audio": 8, "video": 10, "dialogue": 5})
        self.assertEqual(s["functions"], 147)
        self.assertEqual(s["vtables"], 24)
        self.assertEqual(s["rule_matrix"], 19)
        self.assertEqual(s["literal_checks"], 24)
        self.assertEqual(s["cue_events"], 1328)
        self.assertEqual(s["unique_node_ids"], 1328)
        self.assertEqual(s["scripts_total"], 126)
        self.assertEqual(s["scripts_with_cue_events"], 106)
        self.assertEqual(s["events_by_av_kind"],
                         {"audio": 254, "video": 38, "dialogue": 1036})
        self.assertEqual(s["asset_refs_total"], 1062)
        self.assertEqual(s["asset_ref_status_counts"],
                         {"resolved": 1051, "candidates": 4,
                          "path_only_unresolved_hash": 1, "unresolved": 6})
        self.assertEqual(s["events_with_asset_refs"], 1060)
        self.assertEqual(s["events_without_asset_refs"], 268)
        self.assertEqual(s["events_with_unresolved_refs"], 11)
        self.assertEqual(s["events_with_blockers"], 11)
        self.assertEqual(s["unique_assets_total"], 755)
        self.assertEqual(s["unique_assets_by_kind"], {
            "asset_other": 1, "audio_sound_cue": 2, "audio_wave": 724,
            "event_script": 1, "video_movie": 20,
            "voice_effect_preset_candidates": 1, "voice_key_candidate": 6,
        })
        self.assertEqual(s["vectors"]["vectors"], 107)
        self.assertEqual(s["vectors"]["commands_covered"], 23)
        self.assertEqual(s["exe_verification"]["passed_checks"], 774)
        self.assertEqual(s["exe_verification"]["total_checks"], 774)
        self.assertEqual(s["exe_verification"]["failed_checks"], 0)
        self.assertEqual(s["blockers"], 6)
        self.assertEqual(s["pseudocode_lines"], 10720)
        self.assertEqual(s["pseudocode_bytes"], 325372)

    def test_commands_addresses_defaults_and_verification(self):
        commands = self.doc["commands"]
        self.assertEqual(set(commands), set(S.COMMANDS))
        for cmd in S.COMMANDS:
            rec = commands[cmd]
            ctor, execute, vtable = EXPECTED_ADDRESSES[cmd]
            self.assertEqual((rec["ctor"], rec["execute"], rec["vtable"]),
                             (ctor, execute, vtable), cmd)
            sem = S.COMMAND_SEMANTICS[cmd]
            self.assertEqual(rec["defaults"], S.COMMAND_DEFAULTS[cmd], cmd)
            self.assertEqual(rec["defaults"], sem["defaults"], cmd)
            self.assertEqual(rec["av_kind"], sem["av_kind"], cmd)
            self.assertEqual(rec["channels"], sem["channels"], cmd)
            self.assertEqual(rec["rules"], sem["rules"], cmd)
            self.assertEqual(rec["confidence"], sem["confidence"], cmd)
            # Constructor / executor evidence from the independent exe checker.
            cv = rec["ctor_verification"]
            self.assertIsNotNone(cv, cmd)
            self.assertEqual(cv["ctor_va"], ctor, cmd)
            self.assertTrue(cv["vtable_stored_ok"], cmd)
            self.assertTrue(all(x["ok"] for x in cv["store_checks"]), cmd)
            ev = rec["executor_verification"]
            self.assertIsNotNone(ev, cmd)
            self.assertEqual(ev["execute_va"], execute, cmd)
            self.assertTrue(ev["ok"], cmd)
            self.assertEqual(ev["missing"], [], cmd)
            # Vtable slots / labels.
            self.assertEqual(rec["vtable_slots"]["0x2a0"]["target"], execute, cmd)
            self.assertEqual(rec["vtable_slots"]["0x2a0"]["label"],
                             self._function_label(execute), cmd)
            self.assertEqual(len(rec["vtable_slots"]), 6, cmd)
            # Helpers preserve semantic VAs and resolve most labels.
            self.assertEqual(set(rec["helpers"]), set(sem["helpers"]), cmd)
            for name, h in rec["helpers"].items():
                self.assertEqual(h["va"], sem["helpers"][name], (cmd, name))
                self.assertRegex(h["va"], r"^0x[0-9a-f]+$")
                if h["label"] is not None:
                    self.assertTrue(isinstance(h["label"], str) and h["label"])
                self.assertEqual(h["in_pseudocode"],
                                 h["va"].lower() in self._fn_labels(), (cmd, name))
            usage = rec["script_usage"]
            for prop, count in usage["observed_properties"].items():
                self.assertTrue(0 < count <= usage["events"], (cmd, prop))
            for prop, count in usage["defaulted_properties"].items():
                self.assertTrue(0 < count <= usage["events"], (cmd, prop))
                self.assertIn(prop, rec["defaults"], (cmd, prop))
        # Exactly the three non-pseudocode helper addresses without a label.
        unresolved = sorted(
            (cmd, name, h["va"]) for cmd in S.COMMANDS
            for name, h in commands[cmd]["helpers"].items()
            if h["label"] is None)
        self.assertEqual(unresolved, [
            ("PlaySequence", "sequence_play", "0x1443b7df0"),
            ("PlaySequence", "sequence_start", "0x143ec2d40"),
            ("SetVoiceEffect", "profile_fname_from_string", "0x141304720"),
        ])

    def _fn_labels(self):
        if not hasattr(type(self), "_fn_label_cache"):
            type(self)._fn_label_cache = {
                f["entry_va"].lower(): f["label"] for f in self.doc["functions"]}
        return type(self)._fn_label_cache

    def _function_label(self, va):
        return self._fn_labels().get(va.lower())

    def test_rule_matrix_skip_pause_loop_sync(self):
        rules = {r["rule_id"]: r for r in self.doc["rule_matrix"]}
        self.assertEqual(len(rules), 19)
        expected_ids = {
            "audio_skip_flag", "play_se_skip_early_exit", "play_bgm_owner_lifetime",
            "play_se_loop_and_named_paths", "bgm_volume_wait",
            "voice_effect_profile", "fullscreen_wait_keep_chroma",
            "fullscreen_replace_timeout_abort", "fullscreen_hide_keeps_wait",
            "movie_pause_no_resume", "wait_movie_time_media_clock",
            "play_movie_wait_for_start", "skill_movie_play_wait",
            "preload_movie_wait", "play_sequence_wait_audio_blocker",
            "dialogue_voice_gate_and_sync_flag", "dialogue_voice_lookup",
            "dialogue_wait_abort_timeout", "voice_sync_p13_correction",
        }
        self.assertEqual(set(rules), expected_ids)
        for rid, r in rules.items():
            self.assertTrue(r["summary"])
            self.assertTrue(r["evidence"])
            self.assertTrue(r["status"])
            self.assertTrue(set(r["commands"]).issubset(set(S.COMMANDS)), rid)
        self.assertEqual(rules["audio_skip_flag"]["status"], "confirmed_exe")
        self.assertEqual(rules["movie_pause_no_resume"]["status"], "confirmed_exe")
        self.assertEqual(rules["play_se_loop_and_named_paths"]["status"], "confirmed_exe")
        self.assertEqual(rules["wait_movie_time_media_clock"]["status"], "confirmed_exe")
        self.assertIn("+0x135", rules["audio_skip_flag"]["summary"])
        self.assertIn("No ResumeMovie", rules["movie_pause_no_resume"]["summary"])
        self.assertEqual(rules["play_sequence_wait_audio_blocker"]["status"],
                         "blocked_asset_internal_cues")
        self.assertEqual(rules["voice_sync_p13_correction"]["status"],
                         "confirmed_exe_correction")
        # The corrected active-dialogue voice-lookup numbers must match the data.
        vl = self.doc["cue_tables"]["voice_links"]["summary"]
        s = rules["dialogue_voice_lookup"]["summary"]
        self.assertIn("%d of %d distinct active Dialogue keys" % (
            vl["active_dialogue_matched_keys"],
            vl["active_dialogue_distinct_keys"]), s)
        self.assertIn("10 missing auto-voice keys", " ".join(
            rules["dialogue_voice_lookup"]["evidence"]))

    def test_functions_vtables_and_pseudocode(self):
        pc = json.loads(PSEUDOCODE.read_text(encoding="utf-8"))
        funcs = self.doc["functions"]
        self.assertEqual(len(funcs), 147)
        vas = [f["entry_va"].lower() for f in funcs]
        self.assertEqual(len(set(vas)), 147)
        self.assertEqual(vas, sorted(vas, key=lambda v: int(v, 16)))
        pc_by_va = {f["entry_va"].lower(): f for f in pc["functions"]}
        self.assertEqual(set(vas), set(pc_by_va))
        cat = Counter(f["category"] for f in funcs)
        self.assertEqual(dict(cat), {"audio_director": 25, "command_handler": 51,
                                     "dialogue_runtime": 17, "video_media": 54})
        for f in funcs:
            self.assertIn("pseudocode_text", f)
            self.assertTrue(f["pseudocode_text"])
            self.assertEqual(len(f["pseudocode_text"].encode("utf-8")),
                             f["pseudocode_bytes"], f["label"])
            self.assertEqual(_sha256(f["pseudocode_text"].encode("utf-8")),
                             f["pseudocode_sha256"], f["label"])
            src = pc_by_va[f["entry_va"].lower()]
            self.assertEqual(f["pseudocode_text"], src["pseudocode_text"])
            self.assertIsInstance(f["command_roles"], list)
            self.assertIsInstance(f["helper_for"], list)
            self.assertIsInstance(f["vtable_slot_refs"], list)
        # Every command's ctor/exec must appear among function roles.
        roles = {(r["command"], r["role"]) for f in funcs for r in f["command_roles"]}
        for cmd in S.COMMANDS:
            self.assertIn((cmd, "ctor"), roles)
            self.assertIn((cmd, "execute"), roles)
        # Non-.pdata whitelist.
        non_pdata = self.doc["non_pdata_functions"]
        self.assertEqual(len(non_pdata), 14)
        whitelisted = {f["entry_va"].lower() for f in funcs
                       if f.get("is_non_pdata_whitelisted")}
        self.assertEqual(whitelisted, {v.lower() for v in non_pdata.values()})
        for f in funcs:
            if f["entry_va"].lower() in whitelisted:
                self.assertIn("non_pdata_identity", f)
            else:
                self.assertNotIn("non_pdata_identity", f)
        # 24 vtables x 6 slots = 144 slot entries.
        vts = self.doc["vtables"]
        self.assertEqual(len(vts), 24)
        self.assertEqual(sum(len(v["slots"]) for v in vts), 144)
        slot_offsets = [hex(x) for x in S.VTABLE_SLOT_OFFSETS]
        self.assertEqual(slot_offsets,
                         ["0x2a0", "0x2a8", "0x2b0", "0x2b8", "0x2c0", "0x2c8"])
        for vt in vts:
            self.assertEqual(sorted(vt["slots"]), slot_offsets, vt["label"])
            self.assertEqual(set(vt["slot_labels"]), set(slot_offsets))
            for slot, target in vt["slots"].items():
                self.assertRegex(target, r"^0x[0-9a-f]+$")
                self.assertEqual(vt["slot_labels"][slot],
                                 self._function_label(target), (vt["label"], slot))
        vt_by_label = {v["label"]: v for v in vts}
        self.assertEqual(vt_by_label["dialogue_ctor"]["vtable_va"],
                         vt_by_label["dialoguenovoice_ctor"]["vtable_va"])
        self.assertEqual(vt_by_label["accept_ctor"]["slot_labels"]["0x2a0"],
                         "accept_choice_exec")
        self.assertEqual(vt_by_label["dialogue_ctor"]["slot_labels"]["0x2a0"],
                         "dialogue_exec")
        # Ghidra function labels are present in the helper label table.
        helper_labels = {int(h["va"], 16): h["label"] for h in self.doc["helper_labels"]}
        self.assertEqual(len(helper_labels), 85)
        self.assertEqual(helper_labels, {int(k): v for k, v in S.HELPER_LABELS.items()})

    def test_literals_and_ctor_checks(self):
        lits = self.doc["literal_checks"]
        self.assertEqual(len(lits), 24)
        self.assertTrue(all(x["ok"] for x in lits))
        self.assertEqual(
            [(int(x["va"], 16), x["encoding"], x["text"]) for x in lits],
            [(int(str(va), 16), enc, text) for va, enc, text in S.LITERAL_CHECKS])
        texts = {x["text"] for x in lits}
        for needle in ("Replaced", "Failed", "Timeout", "Abort", "Hidden",
                       "StopSE", "PlaySkillMovie", "PreloadMovie", "None"):
            self.assertTrue(any(needle in t for t in texts), needle)
        self.assertEqual(len(S.CTOR_CHECKS), 23)
        self.assertEqual(set(S.CTOR_CHECKS), set(S.COMMANDS))

    def test_cue_tables_events_and_assets(self):
        cue = self.doc["cue_tables"]
        events = cue["events"]
        assets = cue["assets"]
        self.assertEqual(len(events), 1328)
        self.assertEqual(len({e["node_id"] for e in events}), 1328)
        self.assertEqual(Counter(e["command"] for e in events),
                         Counter(self.doc["summary"]["events_by_command"]))
        self.assertEqual(Counter(e["command"] for e in events), Counter({
            "PlayBGM": 38, "PlaySE": 116, "StopBGM": 24, "StopSE": 4,
            "SetBGMVolume": 59, "SetChallengeBGMLevel": 5, "SetVoiceEffect": 4,
            "ClearVoiceEffect": 4, "PlayMovie": 13, "PlayFullscreenMovie": 9,
            "PlaySkillMovie": 2, "PreloadMovie": 2, "PauseMovie": 1,
            "StopMovie": 1, "HideFullscreenMovie": 3, "WaitFullscreenMovie": 4,
            "WaitMovieTime": 2, "PlaySequence": 1, "Dialogue": 978,
            "DialogueNoVoice": 42, "VoiceSyncDialogue": 12,
            "AcceptDialogue": 3, "ChoiceDialogue": 1,
        }))
        # Assets are unique by logical path; every event ref resolves to one.
        self.assertEqual(len(assets), 755)
        paths = Counter(a["logical_path"] for a in assets)
        self.assertFalse([p for p, n in paths.items() if n > 1])
        by_path = {a["logical_path"]: a for a in assets}
        self.assertEqual(sum(a["occurrence_count"] for a in assets), 1062)
        ref_count = 0
        for ev in events:
            self.assertIn("effective_properties", ev)
            self.assertIn("defaulted_properties", ev)
            for rf in ev["asset_refs"]:
                ref_count += 1
                self.assertIn(rf["logical_path"], by_path, ev["node_id"])
                asset = by_path[rf["logical_path"]]
                self.assertEqual(asset.get("kind"), rf.get("kind"), rf["logical_path"])
                self.assertIn(ev["command"], asset["commands"])
            # The five dialogue commands carry the exe voice-gate flags.
            if ev["command"] in S.DIALOGUE_COMMANDS:
                self.assertIn("voice_playback_suppressed", ev, ev["node_id"])
                self.assertIn("voice_sync_flag", ev, ev["node_id"])
            else:
                self.assertNotIn("voice_playback_suppressed", ev, ev["node_id"])
                self.assertNotIn("voice_sync_flag", ev, ev["node_id"])
        self.assertEqual(ref_count, 1062)
        # Voice gate: 54 suppressed events (DialogueNoVoice + VoiceSyncDialogue).
        suppressed = [e for e in events if e.get("voice_playback_suppressed")]
        self.assertEqual(len(suppressed), 54)
        self.assertEqual({e["command"] for e in suppressed},
                         {"DialogueNoVoice", "VoiceSyncDialogue"})
        for ev in events:
            if ev["command"] in ("DialogueNoVoice", "VoiceSyncDialogue"):
                self.assertTrue(ev["voice_playback_suppressed"])
                self.assertEqual(ev["asset_refs"], [])
                self.assertEqual(ev["suppressed_properties"], ["Voice"])
            else:
                self.assertFalse(ev.get("voice_playback_suppressed", False))
                if ev["command"] in S.DIALOGUE_COMMANDS:
                    self.assertEqual(ev.get("suppressed_properties", []), [])
                self.assertEqual([r for r in ev["asset_refs"]
                                  if r.get("explicit_voice")],
                                 [] if ev["command"] not in (
                                     "Dialogue", "AcceptDialogue", "ChoiceDialogue")
                                 else [r for r in ev["asset_refs"]
                                       if r.get("role") == "Voice"])
        voicesync = [e for e in events if e["command"] == "VoiceSyncDialogue"]
        self.assertEqual(len(voicesync), 12)
        self.assertTrue(all(e["voice_sync_flag"] for e in voicesync))
        self.assertTrue(all(not e.get("voice_sync_flag", False) for e in events
                            if e["command"] != "VoiceSyncDialogue"))
        self.assertEqual(self.doc["commands"]["VoiceSyncDialogue"]["channels"], ["text"])
        self.assertEqual(self.doc["commands"]["DialogueNoVoice"]["channels"], ["text"])
        self.assertEqual(self.doc["commands"]["Dialogue"]["channels"], ["voice", "text"])
        # Explicit Voice occurrences: 5 exports, all TextType_SOUL.
        explicit = [(e["node_id"], r["logical_path"]) for e in events
                    for r in e["asset_refs"] if r.get("explicit_voice")]
        self.assertEqual(len(explicit), 5)
        self.assertEqual({p for _, p in explicit},
                         {"/Game/Bacchus/Audio/SE/TextType_SOUL"})
        self.assertIn("cs_event_end03_00#8", {n for n, _ in explicit})
        # Resolved assets carry real converted paths + hashes.
        waves = [a for a in assets if a["kind"] == "audio_wave"]
        self.assertEqual(len(waves), 724)
        for a in waves:
            self.assertEqual(a["status"], "resolved")
            self.confirmed_asset_fields(a)
            self.assertFalse(a["wav_path"].startswith("/"))
        self.assertEqual(sum(1 for a in waves if a.get("confidence") == "confirmed_asset"),
                         87)
        self.assertEqual(sum(1 for a in waves
                             if a.get("confidence") == "hypothesis_name_convention"),
                         637)
        conf_kinds = Counter((a["kind"], a.get("confidence")) for a in assets)
        self.assertEqual(conf_kinds[("audio_sound_cue", "confirmed_asset")], 2)
        self.assertEqual(conf_kinds[("video_movie", "confirmed_asset")], 20)
        self.assertEqual(conf_kinds[("event_script", "confirmed_asset")], 1)
        self.assertEqual(conf_kinds[("audio_wave", "hypothesis_name_convention")], 637)
        self.assertEqual(conf_kinds[("voice_key_candidate", "blocker")], 6)
        self.assertEqual(conf_kinds[("voice_effect_preset_candidates",
                                     "context_dependent")], 1)
        self.assertEqual(conf_kinds[("asset_other", "blocker")], 1)
        # SoundCues resolve to exact member waves.
        cues = {a["logical_path"]: a for a in assets
                if a["kind"] == "audio_sound_cue"}
        self.assertEqual(set(cues), {
            "/Game/Bacchus/Audio/BGM/SC_bgm010_Once",
            "/Game/Bacchus/Audio/BGM/SC_bgm210_Once",
        })
        for a in cues.values():
            self.assertEqual(a["status"], "resolved")
            self.assertEqual(len(a["members"]), 1)
            self.assertEqual(len(a["member_sha256s"]), 1)
            m = a["members"][0]
            self.assertEqual(m["sha256"], a["member_sha256s"][0])
            self.assertTrue(m["wav_path"] and m["wav_sha256"])
            self.assertEqual(by_path[m["logical_path"]]["wav_path"], m["wav_path"])
        # 20 video movies with source MP4 + uniform720 hashes and metadata.
        videos = [a for a in assets if a["kind"] == "video_movie"]
        self.assertEqual(len(videos), 20)
        for a in videos:
            self.assertEqual(a["status"], "resolved")
            self.assertRegex(a["sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(a["movie_package_path"].startswith("/Game/Bacchus/Movie/"))
            self.assertTrue(a["relative_path"].endswith(".mp4"))
            u = a["uniform720"]
            self.assertRegex(u["sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(u["path"].startswith("video/movie_"))
            meta = u["meta"]
            self.assertEqual((meta["width"], meta["height"]), (1280, 720))
            self.assertIn(meta["video_codec"], ("h264", "hevc"))
        # Non-resolved asset records: profile candidates (1), path-only sequence (1),
        # and the 6 active Dialogue missing-key candidates. The 4 DialogueNoVoice
        # missing keys are voice-suppressed and never appear as asset refs.
        non_resolved = {a["logical_path"]: a for a in assets
                        if a["status"] != "resolved"}
        self.assertEqual(set(non_resolved), {
            "Abyss",
            "/Game/Bacchus/Art/LevelSequence/LS_PukePlayer",
            *["/Game/Bacchus/Audio/Voice/" + k for k in MISSING_VOICE_KEYS
              if not k.startswith("EVE_END10_")],
        })
        self.assertEqual(non_resolved["Abyss"]["kind"],
                         "voice_effect_preset_candidates")
        self.assertEqual(non_resolved["Abyss"]["candidate_count"], 5)
        self.assertEqual(len(non_resolved["Abyss"]["candidates"]), 5)
        for a in non_resolved["Abyss"]["candidates"]:
            self.assertIn(a["asset_name"], {
                "SEP_VoiceAbyss_Reflections", "SEP_VoiceAbyss_Reverb",
                "SEP_VoiceAbyss_ReverbBand", "SMX_VoiceAbyss_Reflections",
                "SMX_VoiceAbyss_Reverb"})
        seq = non_resolved["/Game/Bacchus/Art/LevelSequence/LS_PukePlayer"]
        self.assertEqual(seq["status"], "path_only_unresolved_hash")
        self.assertEqual(seq["commands"], ["PlaySequence"])

    def confirmed_asset_fields(self, a):
        """Resolved WAV references must carry PCM + WAV identities."""
        self.assertRegex(a["sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(a["wav_sha256"], r"^[0-9a-f]{64}$")
        self.assertTrue(a["wav_path"].endswith(".wav"))
        self.assertTrue(a.get("fragment_path"))
        self.assertEqual(a.get("format"), "pcm_s16le")
        self.assertGreater(a["duration_ms"], 0)
        self.assertIn(a["channels"], (1, 2))

    def test_voice_links(self):
        vl = self.doc["cue_tables"]["voice_links"]
        s = vl["summary"]
        self.assertEqual(len(vl["keys"]), 684)
        self.assertEqual(s["distinct_text_keys"], 684)
        self.assertEqual(s["distinct_tables"], 6)
        self.assertEqual(s["matched_text_keys"], 674)
        self.assertEqual(s["matched_with_pcm_sha256"], 674)
        self.assertEqual(s["missing_text_keys"], 10)
        self.assertEqual(s["active_dialogue_distinct_keys"], 643)
        self.assertEqual(s["active_dialogue_matched_keys"], 637)
        self.assertEqual(s["active_dialogue_resolved_event_refs"], 865)
        self.assertEqual(s["suppressed_command_keys"], 41)
        self.assertEqual(s["explicit_voice_occurrences"], 5)
        self.assertEqual(s["explicit_voice_distinct_assets"], 1)
        self.assertFalse(vl["exe_lookup_proven"])
        self.assertEqual(vl["confidence"], "hypothesis_name_convention")
        self.assertEqual(sorted(m["key"] for m in vl["missing_keys"]),
                         sorted(MISSING_VOICE_KEYS))
        for m in vl["missing_keys"]:
            self.assertEqual(m["table_id"], "DA_LocalizeTextData_Event")
            self.assertEqual(m["event_count"], 1)
            if m["key"].startswith("EVE_END10_"):
                self.assertEqual(m["commands"], ["DialogueNoVoice"])
            else:
                self.assertEqual(m["commands"], ["Dialogue"])
        # Key table consistency.
        matched = [k for k in vl["keys"] if k["matched"]]
        self.assertEqual(len(matched), 674)
        self.assertTrue(all(k["voice_status"] == "resolved" for k in matched))
        self.assertTrue(all(k["wav_path"] and k["wav_sha256"] and k["pcm_sha256"]
                            for k in matched))
        self.assertTrue(all(k["auto_voice_playback_active"] ==
                            ("Dialogue" in k["commands"]) for k in vl["keys"]))
        self.assertEqual(sum(1 for k in vl["keys"] if k["auto_voice_playback_active"]),
                         643)
        self.assertEqual(sum(1 for k in vl["keys"]
                             if k["auto_voice_playback_active"] and k["matched"]), 637)
        self.assertEqual(vl["by_table"]["DA_LocalizeTextData_Event"]["total_keys"], 171)
        self.assertEqual(vl["by_table"]["DA_LocalizeTextData_Event"]["matched_keys"], 161)
        self.assertEqual(vl["by_table"]["DA_LocalizeTextData_Event"]["missing_keys"], 10)
        self.assertEqual(len(vl["explicit_voice_assets"]), 1)
        ev = vl["explicit_voice_assets"][0]
        self.assertEqual(ev["logical_path"], "/Game/Bacchus/Audio/SE/TextType_SOUL")
        self.assertEqual(len(ev["occurrences"]), 5)
        self.assertEqual({o["command"] for o in ev["occurrences"]},
                         {"Dialogue", "AcceptDialogue", "ChoiceDialogue"})
        # The 6 active Dialogue missing keys map to unresolved event asset refs;
        # the 4 DialogueNoVoice missing keys are suppressed and never become refs.
        unresolved_paths = {a["logical_path"] for a in self.doc["cue_tables"]["assets"]
                            if a["status"] == "unresolved"}
        self.assertEqual(unresolved_paths, {
            "/Game/Bacchus/Audio/Voice/" + k for k in MISSING_VOICE_KEYS
            if not k.startswith("EVE_END10_")})

    def test_p13_crosscheck(self):
        cross = self.doc["p13_crosscheck"]
        self.assertEqual(cross["peer_input"]["sha256"],
                         "25f47d646129ac437d171a33358c6ec7e9cf89024f5481737607dd5f15f73b73")
        self.assertEqual(cross["peer_input"]["bytes"], 6852781)
        cs = cross["summary"]
        self.assertTrue(cs["all_23_command_counts_match"])
        self.assertEqual(cs["intersection"], 1328)
        self.assertEqual(cs["own_only"], 0)
        self.assertEqual(cs["p13_only_in_scope"], 0)
        self.assertEqual(cs["own_asset_refs_total"], 1062)
        self.assertEqual(cs["event_asset_ref_differences"], 13)
        self.assertEqual(cs["event_asset_ref_differences_by_command"],
                         {"Dialogue": 1, "VoiceSyncDialogue": 12})
        self.assertEqual(cs["effective_property_semantic_deltas"], 0)
        self.assertEqual(cs["effective_property_presence_deltas"], 3)
        self.assertEqual(cs["effective_property_float_rounding_deltas"], 42)
        self.assertEqual(cs["default_delta_commands"],
                         ["AcceptDialogue", "ChoiceDialogue", "DialogueNoVoice"])
        self.assertEqual(cs["p13_out_of_scope_cue_events"], 454)
        self.assertEqual(cs["p13_out_of_scope_audio_kind_events"], 8)
        self.assertEqual(cs["voice_sync_voice_ref_delta"], 12)
        self.assertEqual(cs["p13_partial_handlers_in_p47_scope"],
                         ["AcceptDialogue", "ChoiceDialogue", "Dialogue",
                          "DialogueNoVoice", "VoiceSyncDialogue"])
        # VoiceSync gating correction evidence.
        vsc = cross["voice_sync_gating_correction"]
        self.assertEqual(vsc["delta_count"], 12)
        ev = vsc["evidence"]
        self.assertEqual(ev["command"], "VoiceSyncDialogue")
        self.assertEqual(ev["own_channel_policy"], ["text"])
        self.assertEqual(ev["peer_channel_policy"], ["voice", "text"])
        self.assertEqual(len(vsc["affected_event_node_ids"]), 12)
        addrs = ev["addresses"]
        self.assertEqual(addrs["VoiceSyncDialogue_ctor"], "0x144d8c660")
        self.assertEqual(addrs["DialogueNoVoice_ctor"], "0x144d7e720")
        self.assertEqual(addrs["Dialogue_ctor"], "0x144d7bee0")
        self.assertEqual(addrs["VoiceSyncDialogue_vtable"], "0x147891320")
        self.assertEqual(addrs["dialogue_exec"], "0x144d7c790")
        # 13 event asset-ref deltas: 12 VoiceSync + 1 EVE_END03_020.
        deltas = cross["event_asset_ref_deltas"]
        self.assertEqual(len(deltas), 13)
        vs_deltas = [d for d in deltas if d["command"] == "VoiceSyncDialogue"]
        self.assertEqual(len(vs_deltas), 12)
        self.assertEqual({d["classification"] for d in vs_deltas},
                         {"p13_auto_voice_ref_over_attribution"})
        self.assertTrue(all(d["own_refs"] == [] for d in vs_deltas))
        self.assertTrue(all(len(d["p13_refs"]) == 1 for d in vs_deltas))
        dlg = [d for d in deltas if d["command"] == "Dialogue"]
        self.assertEqual(len(dlg), 1)
        self.assertEqual(dlg[0]["node_id"], "cs_event_end03_00#8")
        self.assertEqual(dlg[0]["classification"],
                         "p13_omits_dialogue_auto_voice_candidate")
        self.assertEqual([r[0] for r in dlg[0]["own_refs"]],
                         ["Voice", "voice_auto_text_key"])
        self.assertEqual(dlg[0]["own_refs"][1][2],
                         "/Game/Bacchus/Audio/Voice/EVE_END03_020")
        # Voice link delta.
        vld = cross["voice_links_delta"]["key_set_comparison"]
        self.assertEqual((vld["own_keys"], vld["p13_keys"]), (684, 663))
        self.assertEqual(vld["intersection"], 652)
        self.assertEqual(vld["own_only"], 32)
        self.assertEqual(vld["p13_only"], 11)
        self.assertEqual(vld["matched_mismatches"], [])
        self.assertEqual(len(cross["p13_known_semantic_blockers"]), 9)
        self.assertEqual(len(cross["p13_audio_like_out_of_scope_events"]), 8)
        self.assertEqual(len(cross["differences_to_carry_into_dossier"]), 5)
        self.assertEqual(
            cross["asset_ref_set_comparison"]["resolved_hash_mismatches"], [])
        self.assertEqual(cross["asset_ref_set_comparison"]["own_only"], [
            {"kind": "voice_key_candidate",
             "logical_path": "/Game/Bacchus/Audio/Voice/EVE_END03_020"}])

    def test_vectors_evaluate(self):
        vectors = self.doc["vectors"]
        self.assertEqual(vectors["schema"], "dgps4.av-cue-vectors/1")
        self.assertEqual(vectors["counts"]["vectors"], 107)
        self.assertEqual(vectors["counts"]["commands_covered"], 23)
        self.assertEqual(vectors, V.build_vector_document())
        ids = [v["id"] for v in vectors["vectors"]]
        self.assertEqual(len(ids), len(set(ids)))
        by_id = {v["id"]: v for v in vectors["vectors"]}
        for v in vectors["vectors"]:
            got = V.evaluate(v["command"], v["properties"], v["context"])
            self.assertEqual(got, v["expected"], v["id"])
        # Spot-check key exe rules encoded in vectors.
        v = by_id["playbgm_skip_clamps_fades"]["expected"]
        self.assertTrue(v["dispatched"])
        self.assertEqual((v["params"]["fade_in"], v["params"]["fade_out"]), (0.0, 0.0))
        self.assertEqual((v["params"]["fade_in_raw"], v["params"]["fade_out_raw"]),
                         (3.0, 2.0))
        self.assertFalse(by_id["playse_skip_drops_simple"]["expected"]["dispatched"])
        self.assertEqual(by_id["playse_skip_drops_simple"]["expected"]["reason"],
                         "skip_drops_untagged_oneshot")
        v = by_id["setbgmvolume_wait_positive_duration"]["expected"]
        self.assertTrue(v["blocks"])
        self.assertEqual(v["wait_seconds"], 0.7)
        self.assertEqual(by_id["setbgmvolume_wait_skip_clears_wait"]["expected"]["blocks"],
                         False)
        v = by_id["voicesyncdialogue_suppressed_voice_sync_flag"]["expected"]
        self.assertEqual(v["params"]["no_voice_gate"], 1)
        self.assertEqual(v["params"]["voice_sync_flag"], 1)
        self.assertIsNone(v["params"]["voice_asset"])
        v = by_id["dialoguenovoice_text_only"]["expected"]
        self.assertEqual((v["params"]["no_voice_gate"], v["params"]["voice_sync_flag"]),
                         (1, 0))
        self.assertEqual(by_id["waitfs_hidden_still_blocks"]["expected"]["blocks"], True)
        self.assertEqual(by_id["playmovie_wait_for_start_default"]["expected"]["wait_seconds"],
                         10.0)
        self.assertEqual(by_id["playfullscreen_wait_default_chroma"]["expected"]["blocks"],
                         True)
        self.assertEqual(by_id["playfullscreen_wait_default_chroma"]["expected"]["wait_seconds"],
                         15.0)
        self.assertEqual(by_id["dialogue_textspeed_clamped_high"]["expected"]["params"]["ui_text_speed"],
                         10.0)
        self.assertEqual(by_id["dialogue_textspeed_clamped_low"]["expected"]["params"]["ui_text_speed"],
                         0.1)

    def test_blockers_and_handoff(self):
        blockers = self.doc["blockers"]
        self.assertEqual([b["id"] for b in blockers],
                         ["BLK-AV-01", "BLK-AV-02", "BLK-AV-03",
                          "BLK-AV-04", "BLK-AV-05", "BLK-AV-06"])
        for b in blockers:
            self.assertTrue(b["detail"])
            self.assertTrue(b["next_probe"])
            self.assertTrue(set(b["affected_commands"]).issubset(S.COMMANDS))
        by_id = {b["id"]: b for b in blockers}
        self.assertEqual(by_id["BLK-AV-02"]["affected_commands"], ["SetVoiceEffect"])
        self.assertEqual(by_id["BLK-AV-03"]["affected_commands"], ["PlaySequence"])
        self.assertEqual(by_id["BLK-AV-04"]["affected_commands"], ["VoiceSyncDialogue"])
        self.assertIn("6 active Dialogue", by_id["BLK-AV-05"]["detail"])
        self.assertIn("4 suppressed DialogueNoVoice", by_id["BLK-AV-05"]["detail"])
        handoff = self.doc["handoff"]
        self.assertEqual(set(handoff), {"p13_reconciliation", "p56_audio",
                                        "p63_video", "p64_dialogue"})
        self.assertEqual(len(handoff["p56_audio"]), 3)
        self.assertEqual(len(handoff["p63_video"]), 3)
        self.assertEqual(len(handoff["p64_dialogue"]), 3)
        self.assertEqual(len(handoff["p13_reconciliation"]), 5)
        self.assertIn("637 active Dialogue keys + 37 voice-suppressed keys",
                      " ".join(handoff["p64_dialogue"]))

    def test_inputs_hashes_and_no_host_paths(self):
        inputs = self.doc["inputs"]
        self.assertEqual(len(inputs), 14)
        self.assertEqual({i["path"] for i in inputs}, {
            "analysis/audio/audio_cues.json",
            "analysis/audio/audio_fragment.json",
            "analysis/audio/extracted_manifest.json",
            "analysis/gameplay/classes.json",
            "analysis/gameplay/data_assets.json",
            "analysis/gameplay/event_scripts_decoded.json",
            "analysis/gameplay/extracted/ui/comic_movies.json",
            "analysis/gameplay/story_bundle.json",
            "analysis/rev/av_cue_exe_verification.json",
            "analysis/rev/av_cue_p13_crosscheck.json",
            "analysis/rev/av_cue_pseudocode.json",
            "analysis/video/prepared_movies_manifest.json",
            "analysis/video/video_fragment_uniform720.json",
            "analysis/video/video_inventory.json",
        })
        for rec in inputs:
            data = (REPO_ROOT / rec["path"]).read_bytes()
            self.assertEqual(len(data), rec["bytes"], rec["path"])
            self.assertEqual(_sha256(data), rec["sha256"], rec["path"])
        # Generated content carries no workspace-specific host path.
        text = self.json_bytes.decode("utf-8") + self.md
        for bad in ("C:\\Users\\", "C:/Users/", "dgps4-a36", "/home/"):
            self.assertNotIn(bad, text)
        # Raw original binary/media is never embedded.
        self.assertNotIn("MZ\x90\x00", text)

    def test_markdown_sections(self):
        md = self.md
        for heading in (
            "# p47 ", "## 1. Source identity", "## 3. Headline counts",
            "## 4. Command index", "## 5. Command functions in detail",
            "## 6. Skip / pause / loop / sync / transition rule matrix",
            "## 7. Vtables (24 records)", "## 8. Literal checks",
            "## 9. Function index", "## 10. Cue tables",
            "### 10.4 Full event cue table (1328 events)",
            "### 10.5 Asset tables", "## 11. Dialogue voice links",
            "## 12. Cross-check with p13",
            "## 13. Deterministic cue vectors (107)",
            "## 14. Blockers and next probes", "## 15. Handoff notes",
            "## 16. Reproduction and validation",
        ):
            self.assertIn(heading, md)
        for cmd in S.COMMANDS:
            self.assertIn("#### %s" % cmd, md)
        # Every event node id appears in the full event table.
        for ev in self.doc["cue_tables"]["events"]:
            self.assertIn("| %s |" % ev["node_id"], md)
        # Selected pseudocode excerpts are fenced C blocks plus one shell block.
        self.assertEqual(md.count("```c"), 16)
        self.assertEqual(md.count("```powershell"), 1)
        self.assertEqual(md.count("```"), 2 * (16 + 1))

    def test_exe_verification_is_reproducible(self):
        """Optional: needs the original exe (skipped when not available)."""
        exe = os.environ.get("DGPS4_ORIGINAL_EXE")
        if not exe:
            exe = ("C:\\dgps4-cache\\original\\" +
                   S.EXE_RELATIVE.replace("/", "\\"))
        if not Path(exe).is_file():
            self.skipTest("original exe not present at %s" % exe)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "verify.json"
            proc = subprocess.run(
                [sys.executable, str(VERIFIER), "--exe", exe, "--out", str(out)],
                cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=300)
            self.assertEqual(proc.returncode, 0,
                             "exe verifier failed:\n%s\n%s" % (proc.stdout, proc.stderr))
            self.assertIn("passed_checks=774/774", proc.stdout)
            fresh = out.read_bytes()
        committed = VERIFICATION.read_bytes()
        self.assertEqual(_sha256(fresh), _sha256(committed))
        self.assertEqual(len(fresh), len(committed))
        self.assertEqual(fresh, committed)
        # The builder inputs pin the verification record it was built from.
        pin = [i for i in self.doc["inputs"]
               if i["path"] == "analysis/rev/av_cue_exe_verification.json"][0]
        self.assertEqual(pin["sha256"], _sha256(committed))
        self.assertEqual(pin["bytes"], len(committed))


if __name__ == "__main__":
    unittest.main()
