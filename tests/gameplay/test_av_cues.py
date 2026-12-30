#!/usr/bin/env python3
"""Deterministic tests for p13 recovered audio/video cue semantics and tables.

Run from the repository root:

  python tests/gameplay/test_av_cues.py -v

No original game files are required: the tests use the committed derived
manifests plus the generated ``analysis/gameplay/av_cues_recovered.json``. One
optional test runs ``tools/gameplay/verify_av_cues_exe.py`` against the local
original cache exe and skips cleanly when the exe / pefile / capstone are
unavailable.
"""
from __future__ import annotations

import collections
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_GAMEPLAY = REPO_ROOT / "tools" / "gameplay"
for _p in (str(TOOLS_GAMEPLAY),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import av_cue_rules as rules  # noqa: E402

JSON_PATH = REPO_ROOT / "analysis" / "gameplay" / "av_cues_recovered.json"
GENERATOR = TOOLS_GAMEPLAY / "recover_av_cues.py"
VERIFIER = TOOLS_GAMEPLAY / "verify_av_cues_exe.py"
RENDERER = TOOLS_GAMEPLAY / "render_av_cues_doc.py"
DOC_PATH = REPO_ROOT / "docs" / "gameplay" / "av_cues_recovered.md"
EXE_PATH = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

JSON_SHA256 = "25f47d646129ac437d171a33358c6ec7e9cf89024f5481737607dd5f15f73b73"
JSON_BYTES = 6852781
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_doc() -> dict:
    return json.loads(JSON_PATH.read_text(encoding="utf-8"))


class TestJsonArtifactAndProvenance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load_doc()
        cls.cmds = cls.doc["command_semantics"]
        cls.events = cls.doc["cue_events"]
        cls.assets = cls.doc["assets"]

    def test_pinned_json_hash_and_size(self):
        self.assertEqual(JSON_PATH.stat().st_size, JSON_BYTES)
        self.assertEqual(sha256_file(JSON_PATH), JSON_SHA256)

    def test_generator_check_passes(self):
        proc = subprocess.run(
            [sys.executable, str(GENERATOR), "--check"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=180,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK", proc.stdout)
        self.assertIn(f"sha256={JSON_SHA256}", proc.stdout)
        self.assertIn(f"bytes={JSON_BYTES}", proc.stdout)

    def test_top_level_schema_and_source(self):
        d = self.doc
        self.assertEqual(d["schema"], "dgps4.av-cues-recovered/1")
        self.assertEqual(d["generator_version"], "1.2.0")
        self.assertEqual(d["task"], "p13")
        self.assertEqual(d["generator"], "tools/gameplay/recover_av_cues.py")
        self.assertEqual(d["source_exe"]["sha256"], EXE_SHA256)
        self.assertEqual(d["source_exe"]["size_bytes"], EXE_SIZE)
        self.assertFalse(d["source_exe"]["committed"])
        self.assertIn("0x140000000", d["source_exe"]["address_convention"])
        self.assertEqual(d["provenance"]["source_exe_sha256"], EXE_SHA256)
        self.assertTrue(d["provenance"]["no_ios_port_used"])
        self.assertFalse(d["provenance"]["original_game_files_committed"])
        self.assertEqual(sorted(d["scope"]["audio_video_commands_recovered"]), sorted(self.cmds))

    def test_inputs_exist_and_hash_match(self):
        inputs = self.doc["inputs"]
        self.assertEqual(len(inputs), 18)
        self.assertEqual(len({i["path"] for i in inputs}), 18)
        for item in inputs:
            p = REPO_ROOT / item["path"]
            self.assertTrue(p.is_file(), item["path"])
            self.assertEqual(p.stat().st_size, item["bytes"], item["path"])
            self.assertEqual(sha256_file(p), item["sha256"], item["path"])

    def test_evidence_level_labels(self):
        self.assertEqual(
            set(self.doc["evidence_levels"]),
            {"confirmed_exe", "confirmed_exe_ctor_defaults", "confirmed_script",
             "confirmed_asset", "context_dependent", "hypothesis_name_convention", "blocker"},
        )

    def test_doc_renderer_check_and_full_coverage(self):
        proc = subprocess.run(
            [sys.executable, str(RENDERER), "--check"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=180,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK", proc.stdout)
        text = DOC_PATH.read_text(encoding="utf-8")
        self.assertIn("# Audio/Video Cue Semantics and Trigger Tables \u2014 Recovered (p13)", text)
        for cmd in self.cmds:
            self.assertIn(f"#### {cmd}\n", text, cmd)
        for s in self.doc["scripts"]:
            self.assertIn(f"#### {s['basename']} (", text, s["basename"])
        # Every resolved hash/catalog hash cited by an event ref appears in the doc.
        hashes = set()
        for ref in (r for e in self.events for r in e["asset_refs"]):
            if ref.get("sha256"):
                hashes.add(ref["sha256"])
            for h in ref.get("member_sha256s") or []:
                hashes.add(h)
            if ref.get("main_export_public_hash"):
                hashes.add(ref["main_export_public_hash"])
            for a in ref.get("direct_assets") or []:
                if a.get("sha256"):
                    hashes.add(a["sha256"])
        self.assertEqual(len(hashes), 803)
        missing = [h for h in sorted(hashes) if h not in text]
        self.assertEqual(missing, [])
        # Key control-reason literals and video rules are documented.
        for literal in ("Replaced", "Failed", "Timeout", "Abort", "Hidden", "Stopped"):
            self.assertIn(literal, text)


class TestCommandSemantics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load_doc()
        cls.cmds = cls.doc["command_semantics"]
        cls.events = cls.doc["cue_events"]
        cls.assets = cls.doc["assets"]

    # Every handler entry/vtable independently confirmed by verify_av_cues_exe.py.
    EXPECTED_ADDRESSES = {
        "AcceptDialogue": ("0x144d7b410", "0x144d7b470", "0x147861570"),
        "ChoiceDialogue": ("0x144d7b440", "0x144d7b470", "0x147861278"),
        "ClearVoiceEffect": ("0x144d643f0", "0x144d64420", "0x147861c38"),
        "CountUpFamAlcoholMax": ("0x144d69380", "0x144d69520", "0x1478628f8"),
        "Dialogue": ("0x144d7bee0", "0x144d7c790", "0x147860f98"),
        "DialogueNoVoice": ("0x144d7e720", "0x144d7c790", "0x147860f98"),
        "HideDeathCall": ("0x144d7ee30", "0x144d7ee70", "0x147865c98"),
        "HideEnding": ("0x144d7ef80", "0x144d7f010", "0x147865fc0"),
        "HideFullscreenMovie": ("0x144d7f400", "0x144d7f430", "0x14786f238"),
        "PauseMovie": ("0x144d80080", "0x144d800b0", "0x1478721f0"),
        "PlayBGM": ("0x144d646d0", "0x144d64890", "0x147872510"),
        "PlayFamAnim": ("0x144d6a120", "0x144d6a3b0", "0x147872b68"),
        "PlayFamAnimKeepCamera": ("0x144d6a900", "0x144d6a3b0", "0x1478731b8"),
        "PlayFamAnimNoVoice": ("0x144d6b7c0", "0x144d6a3b0", "0x147872ec0"),
        "PlayFamTrickCutIn": ("0x144d6c0e0", "0x144d6c2b0", "0x147873888"),
        "PlayFullscreenFlipbook": ("0x144d804d0", "0x144d809c0", "0x147873bb8"),
        "PlayFullscreenMovie": ("0x144d80f90", "0x144d812a0", "0x147873ef0"),
        "PlayMovie": ("0x144d81600", "0x144d81860", "0x147874230"),
        "PlaySE": ("0x144d64c20", "0x144d64e40", "0x1478748a0"),
        "PlaySearchFamAnim": ("0x144d6c510", "0x144d6c540", "0x147874bb8"),
        "PlaySequence": ("0x144d66ba0", "0x144d673b0", "0x147874ef8"),
        "PlaySkillMovie": ("0x144d81d30", "0x144d81e90", "0x147875230"),
        "PlayStaffRoll": ("0x144d828e0", "0x144d82ad0", "0x147875560"),
        "PreloadFamAnim": ("0x144d6c580", "0x144d6c720", "0x147875bb0"),
        "PreloadFamTrickCutIn": ("0x144d6c8b0", "0x144d6c8e0", "0x147875ef0"),
        "PreloadMovie": ("0x144d834e0", "0x144d83600", "0x147876230"),
        "SetBGMVolume": ("0x144d65230", "0x144d653e0", "0x14787b1f8"),
        "SetChallengeBGMLevel": ("0x144d73be0", "0x144d73c10", "0x14787bb78"),
        "SetVoiceEffect": ("0x144d65570", "0x144d655b0", "0x14787f1f8"),
        "ShowBoardPlayerAlcoholMaxPreview": ("0x144d716a0", "0x144d717a0", "0x1478801e0"),
        "ShowComicFlipbook": ("0x144d84f60", "0x144d84fc0", "0x147880868"),
        "ShowDeathCall": ("0x144d859f0", "0x144d85c10", "0x147881208"),
        "ShowEnding": ("0x144d86520", "0x144d86610", "0x147881858"),
        "StopBGM": ("0x144d65760", "0x144d65790", "0x14788f2f8"),
        "StopFullscreenFlipbook": ("0x144d8c130", "0x144d8c290", "0x14788fcc8"),
        "StopMovie": ("0x144d8c4e0", "0x144d8c510", "0x147890338"),
        "StopSE": ("0x144d657d0", "0x144d65810", "0x147890658"),
        "VanishActor": ("0x144d632b0", "0x144d639b0", "0x147890ff8"),
        "VoiceSyncDialogue": ("0x144d8c660", "0x144d7c790", "0x147891320"),
        "WaitFullscreenMovie": ("0x144d8e590", "0x144d8e6a0", "0x147892668"),
        "WaitMovieTime": ("0x144d8e8b0", "0x144d8e9c0", "0x1478929a0"),
        "WaitPickKeyItems": ("0x144d76870", "0x144d77b90", "0x147892fe8"),
    }

    def test_all_commands_and_addresses(self):
        self.assertEqual(len(self.cmds), 42)
        self.assertEqual(set(self.cmds), set(self.EXPECTED_ADDRESSES))
        for name, (ctor, execute, vtable) in self.EXPECTED_ADDRESSES.items():
            spec = self.cmds[name]
            self.assertEqual((spec["ctor"], spec["execute"], spec["vtable"]),
                             (ctor, execute, vtable), name)
            self.assertIn(spec["confidence"],
                          {"confirmed_exe", "confirmed_exe_ctor_defaults"}, name)
            for key in ("av_kind", "channels", "action", "defaults",
                        "property_offsets", "rules", "evidence"):
                self.assertIn(key, spec, f"{name}.{key}")
            self.assertTrue(spec["rules"], name)
            self.assertTrue(spec["evidence"], name)
        # Three Execute addresses are shared by related subclasses (families).
        shared = collections.Counter(v["execute"] for v in self.cmds.values())
        self.assertEqual(sum(1 for c in shared.values() if c > 1), 3)
        self.assertEqual(shared["0x144d6a3b0"], 3)  # PlayFamAnim family
        self.assertEqual(shared["0x144d7b470"], 2)  # Accept/ChoiceDialogue
        self.assertEqual(shared["0x144d7c790"], 3)  # Dialogue family
        # 23 fully confirmed Execute handlers + 19 ctor-default-only handlers.
        self.assertEqual(sum(1 for v in self.cmds.values() if v["confidence"] == "confirmed_exe"), 23)
        partial = {n for n, v in self.cmds.items() if v["confidence"] == "confirmed_exe_ctor_defaults"}
        self.assertEqual(partial, set(self.doc["unresolved"]["partial_or_ctor_only_handlers"]))
        self.assertEqual(len(partial), 19)

    def test_script_counts_match_scope(self):
        counts = collections.Counter(e["command"] for e in self.events)
        self.assertEqual(counts, collections.Counter(self.doc["cross_checks"]["counts_by_command"]))
        self.assertEqual(set(counts), set(self.cmds))
        self.assertEqual(sum(counts.values()), 1782)
        for name in self.cmds:
            self.assertGreater(counts[name], 0, name)

    def test_bgm_and_se_defaults(self):
        self.assertEqual(
            self.cmds["PlayBGM"]["defaults"],
            {"FadeInTime": 1.0, "FadeOutTime": 1.0, "Sound": None, "bKeepAfterScriptEnd": False},
        )
        self.assertEqual(
            self.cmds["PlaySE"]["defaults"],
            {"FadeInTime": 0.0, "Loop": False, "Name": "", "Sound": None,
             "Volume": 1.0, "bKeepAfterScriptEnd": False},
        )
        self.assertEqual(self.cmds["StopBGM"]["defaults"], {"FadeOutTime": 1.0})
        self.assertEqual(self.cmds["StopSE"]["defaults"], {"FadeOutTime": 0.5, "Name": ""})
        self.assertEqual(self.cmds["SetBGMVolume"]["defaults"],
                         {"Duration": 0.5, "Volume": 1.0, "Wait": False})
        self.assertEqual(self.cmds["SetChallengeBGMLevel"]["defaults"], {"Level": 0})
        self.assertEqual(self.cmds["SetVoiceEffect"]["defaults"], {"Fade": -1.0, "Profile": ""})
        self.assertEqual(self.cmds["ClearVoiceEffect"]["defaults"], {"Fade": -1.0})

    def test_video_defaults_and_controls(self):
        self.assertEqual(
            self.cmds["PlayFullscreenMovie"]["defaults"],
            {"ChromaKey": False, "KeepOnEnd": False, "MaxWaitSeconds": 15.0,
             "Movie": None, "Wait": True},
        )
        self.assertEqual(self.cmds["WaitFullscreenMovie"]["defaults"], {"MaxWaitSeconds": 15.0})
        self.assertEqual(self.cmds["HideFullscreenMovie"]["defaults"], {})
        self.assertEqual(self.cmds["PauseMovie"]["defaults"], {})
        self.assertEqual(self.cmds["StopMovie"]["defaults"], {})
        self.assertEqual(
            self.cmds["PlayMovie"]["defaults"],
            {"AnimationProxy": None, "MaxWaitSeconds": 10.0, "Movie": None, "WaitForStart": True},
        )
        self.assertEqual(self.cmds["PlaySkillMovie"]["defaults"],
                         {"MaxWaitSeconds": 15.0, "Movie": None, "Script": None})
        self.assertEqual(self.cmds["PreloadMovie"]["defaults"],
                         {"MaxWaitSeconds": 10.0, "Movie": None, "Wait": False})
        self.assertEqual(self.cmds["WaitMovieTime"]["defaults"],
                         {"MaxWaitSeconds": 10.0, "Seconds": 0.0})
        self.assertIn("0x144d55af0", " ".join(self.cmds["PreloadMovie"]["rules"]))
        self.assertEqual(self.cmds["PreloadMovie"]["helpers"]["preload_start"], "0x144d55af0")
        rules_text = " ".join(self.cmds["PlayFullscreenMovie"]["rules"])
        for reason in ("Replaced", "Timeout", "Abort", "Failed"):
            self.assertIn(reason, rules_text)
        self.assertIn("Hidden", " ".join(self.cmds["HideFullscreenMovie"]["rules"]))
        self.assertIn("no ResumeMovie class exists", " ".join(self.cmds["PauseMovie"]["rules"]))
        self.assertIn("0x144d5a180", rules_text)

    def test_playfullscreenmovie_observed_controls(self):
        ev = [e for e in self.events if e["command"] == "PlayFullscreenMovie"]
        self.assertEqual(len(ev), 9)
        self.assertTrue(all(e["effective_properties"]["Wait"] is False for e in ev))
        self.assertEqual(sum(e["effective_properties"]["ChromaKey"] is True for e in ev), 6)
        self.assertEqual(sum(e["effective_properties"]["KeepOnEnd"] is True for e in ev), 3)
        self.assertTrue(all(e["effective_properties"]["MaxWaitSeconds"] == 15.0 for e in ev))
        for e in ev:
            p = rules.select_play_fullscreen_movie(
                wait=e["effective_properties"]["Wait"],
                keep_on_end=e["effective_properties"]["KeepOnEnd"],
                chroma_key=e["effective_properties"]["ChromaKey"],
                max_wait_seconds=e["effective_properties"]["MaxWaitSeconds"],
            )
            self.assertFalse(p["blocks"])
            self.assertTrue(p["bind_script_delegate"])
            self.assertIsNone(p["timer_seconds"])
        # If interrupted by a replacement movie, reason is Replaced.
        self.assertEqual(rules.select_play_fullscreen_movie(another_movie_active=True)["replaced_reason"],
                         "Replaced")

    def test_wait_and_hide_fullscreen_movie_rules(self):
        ev = [e for e in self.events if e["command"] == "WaitFullscreenMovie"]
        self.assertEqual(len(ev), 4)
        self.assertTrue(all(e["effective_properties"]["MaxWaitSeconds"] == 15.0 for e in ev))
        self.assertTrue(rules.select_wait_fullscreen_movie(active=True, handle_id=7, max_wait_seconds=15.0)["blocks"])
        self.assertEqual(rules.select_wait_fullscreen_movie(active=True, handle_id=0)["outcome"],
                         "immediate_return_false")
        self.assertEqual(rules.select_wait_fullscreen_movie(active=False, handle_id=3)["outcome"],
                         "immediate_return_false")
        hidden = rules.select_hide_fullscreen_movie(active=True, hidden=False)
        self.assertEqual(hidden["emit_reason"], "Hidden")
        self.assertTrue(hidden["keeps_active_handle"])
        self.assertFalse(hidden["cleanup"])
        self.assertTrue(rules.select_hide_fullscreen_movie(active=False, hidden=False)["cleanup"])

    def test_movie_preload_and_wait_time_rules(self):
        ev = [e for e in self.events if e["command"] == "PreloadMovie"]
        self.assertEqual(len(ev), 2)
        self.assertTrue(all(e["effective_properties"]["Wait"] is False for e in ev))
        self.assertEqual(rules.select_preload_movie(wait=False)["outcome"],
                         "preload_started_fire_and_forget")
        self.assertFalse(rules.select_preload_movie(wait=False)["returns"])
        self.assertEqual(rules.select_preload_movie(wait=True, already_open_finished=True)["outcome"],
                         "preload_already_finished")
        wait_true = rules.select_preload_movie(wait=True, max_wait_seconds=10.0)
        self.assertTrue(wait_true["blocks"])
        self.assertTrue(wait_true["returns"])
        self.assertEqual(wait_true["timer_seconds"], 10.0)

        wmt = [e for e in self.events if e["command"] == "WaitMovieTime"]
        self.assertEqual(len(wmt), 2)
        self.assertTrue(all(e["effective_properties"]["Seconds"] == 1.9 for e in wmt))
        self.assertTrue(all(e["effective_properties"]["MaxWaitSeconds"] == 10.0 for e in wmt))
        self.assertEqual(rules.select_wait_movie_time(skip=True)["outcome"], "immediate_return_false")
        self.assertEqual(rules.select_wait_movie_time(playing=False, paused=False, current_seconds=0.0, seconds=1.9)["outcome"],
                         "immediate_return_false")
        self.assertEqual(rules.select_wait_movie_time(playing=True, current_seconds=1.9, seconds=1.9)["outcome"],
                         "immediate_return_false")
        w = rules.select_wait_movie_time(playing=True, current_seconds=0.2, seconds=1.9, max_wait_seconds=10.0)
        self.assertTrue(w["blocks"])
        self.assertEqual(w["timer_seconds"], 10.0)
        self.assertFalse(rules.wait_movie_time_tick_done(active=True, skip=False, current_seconds=0.5,
                                                         seconds=1.9, playing=True, paused=False))
        self.assertTrue(rules.wait_movie_time_tick_done(active=True, skip=False, current_seconds=1.9,
                                                        seconds=1.9, playing=True, paused=False))
        self.assertTrue(rules.wait_movie_time_tick_done(active=True, skip=True, current_seconds=0.5,
                                                        seconds=1.9, playing=True, paused=False))
        # Paused media keeps waiting (tick re-registers); stopped media finishes.
        self.assertFalse(rules.wait_movie_time_tick_done(active=True, skip=False, current_seconds=0.5,
                                                         seconds=1.9, playing=False, paused=True))
        self.assertTrue(rules.wait_movie_time_tick_done(active=True, skip=False, current_seconds=0.5,
                                                        seconds=1.9, playing=False, paused=False))
        self.assertEqual(rules.movie_time_seconds(19000000), 1.9)
        self.assertEqual(rules.select_pause_movie(playing=True)["outcome"], "pause")
        self.assertEqual(rules.select_pause_movie(playing=False)["outcome"], "noop")
        self.assertFalse(rules.select_pause_movie(playing=True)["has_resume_command"])

    def test_playmovie_and_skillmovie(self):
        pm = [e for e in self.events if e["command"] == "PlayMovie"]
        self.assertEqual(len(pm), 13)
        self.assertTrue(all(e["effective_properties"]["WaitForStart"] is True for e in pm))
        self.assertTrue(all(e["effective_properties"]["MaxWaitSeconds"] == 10.0 for e in pm))
        self.assertTrue(all(e["effective_properties"]["AnimationProxy"] is None for e in pm))
        self.assertEqual(len({r["logical_path"] for e in pm for r in e["asset_refs"]}), 11)
        # All 13 PlayMovie exports resolve through DA_ComicMovie to a real MP4.
        for e in pm:
            self.assertEqual(len(e["asset_refs"]), 1)
            ref = e["asset_refs"][0]
            self.assertEqual(ref["status"], "resolved")
            self.assertIn("da_comic_movie", ref)
            self.assertTrue(ref["prepared"]["ok"])

        sm = [e for e in self.events if e["command"] == "PlaySkillMovie"]
        self.assertEqual(len(sm), 2)
        self.assertTrue(all(e["effective_properties"]["MaxWaitSeconds"] == 15.0 for e in sm))
        by_movie = {e["effective_properties"]["Movie"]: e for e in sm}
        self.assertEqual(set(by_movie), {
            "/Game/Bacchus/Movie/Player/T_PLAYER_PUKEYKISS_A",
            "/Game/Bacchus/Movie/Player/T_PLAYER_PRAY_SOUL_A",
        })
        kiss = by_movie["/Game/Bacchus/Movie/Player/T_PLAYER_PUKEYKISS_A"]
        self.assertEqual(kiss["effective_properties"]["Script"], "/Game/Bacchus/EventScript/Trick/CS_Trick_PukeyKiss")
        self.assertEqual({r["kind"] for r in kiss["asset_refs"]}, {"video_movie", "event_script"})
        pray = by_movie["/Game/Bacchus/Movie/Player/T_PLAYER_PRAY_SOUL_A"]
        self.assertIsNone(pray["effective_properties"]["Script"])

    def test_visual_commands_defaults_and_events(self):
        # PlayFullscreenFlipbook: nominal Loop=false overridden to true by its single use.
        self.assertEqual(self.cmds["PlayFullscreenFlipbook"]["defaults"], {
            "FadeIn": 0.0, "FadeOut": 0.0, "Flipbook": None, "Height": 100.0,
            "Loop": False, "MaxWaitSeconds": 10.0, "Opacity": 1.0, "Wait": True,
        })
        fb = [e for e in self.events if e["command"] == "PlayFullscreenFlipbook"]
        self.assertEqual(len(fb), 1)
        self.assertEqual(fb[0]["effective_properties"]["Loop"], True)
        self.assertEqual(fb[0]["effective_properties"]["Opacity"], 0.8)
        self.assertEqual(fb[0]["effective_properties"]["Height"], 220.0)
        self.assertEqual(fb[0]["effective_properties"]["FadeIn"], 0.5)
        self.assertEqual(fb[0]["effective_properties"]["FadeOut"], 0.5)
        ref = fb[0]["asset_refs"][0]
        self.assertEqual(ref["logical_path"],
                         "/Game/Bacchus/Art/Effect/TrickEffect/Animation/PF_TRICKEFFECT_CONFUSE_A")
        self.assertEqual(ref["frame_count"], 35)
        self.assertEqual(ref["fps"], {"num": 15, "den": 1})
        self.assertEqual(self.cmds["StopFullscreenFlipbook"]["defaults"],
                         {"FadeOut": -1.0, "Wait": False})
        stopfb = [e for e in self.events if e["command"] == "StopFullscreenFlipbook"]
        self.assertEqual(len(stopfb), 1)
        self.assertEqual(stopfb[0]["effective_properties"], {"FadeOut": -1.0, "Wait": False})
        self.assertIn("Stopped", " ".join(self.cmds["StopFullscreenFlipbook"]["rules"]))

        # PlaySequence only references the unresolved LS_PukePlayer path.
        self.assertEqual(self.cmds["PlaySequence"]["defaults"],
                         {"HideHud": False, "HidePlayer": False, "Sequence": None})
        seq = [e for e in self.events if e["command"] == "PlaySequence"]
        self.assertEqual(len(seq), 1)
        seq_ref = seq[0]["asset_refs"][0]
        self.assertEqual(seq_ref["logical_path"], "/Game/Bacchus/Art/LevelSequence/LS_PukePlayer")
        self.assertEqual(seq_ref["status"], "path_only_unresolved_hash")
        self.assertIsNone(seq_ref.get("sha256"))

        # PlayStaffRoll has no audio properties on its data assets.
        self.assertEqual(self.cmds["PlayStaffRoll"]["defaults"], {
            "Data": None, "FadeSeconds": 0.5, "KeepOnEnd": False,
            "MaxWaitSeconds": 0.0, "Wait": True,
        })
        staff = [e for e in self.events if e["command"] == "PlayStaffRoll"]
        self.assertEqual(len(staff), 2)
        staff_by_script = {e["script_basename"]: e for e in staff}
        self.assertEqual(staff_by_script["CS_EVENT_END02_00"]["effective_properties"]["FadeSeconds"], 1.0)
        self.assertEqual(staff_by_script["CS_EVENT_END02_00"]["effective_properties"]["Data"],
                         "/Game/Bacchus/EventScript/StaffRoll/DA_StaffRoll_END020")
        self.assertEqual(staff_by_script["CS_EVENT_END10_00"]["effective_properties"]["FadeSeconds"], 0.5)
        staff_assets = {a["logical_path"]: a for a in self.assets["data_assets"]
                        if "StaffRoll" in a["logical_path"]}
        self.assertEqual(len(staff_assets), 3)
        for a in staff_assets.values():
            props = a.get("cue4parse_property_names") or []
            self.assertFalse(any("sound" in p.lower() or "audio" in p.lower() or "music" in p.lower()
                                 for p in props), a["logical_path"])

    def test_showcomicflipbook_ctor_double_vector2d(self):
        spec = self.cmds["ShowComicFlipbook"]
        self.assertEqual(spec["defaults"], {
            "Angle": 0.0, "Center": {"x": 50.0, "y": 50.0}, "FadeSeconds": 0.3,
            "Flipbook": None, "Height": 0.0,
        })
        self.assertEqual(spec["property_offsets"]["Center"], "0xb0 (Vector2D double 16B)")
        self.assertEqual(spec["property_offsets"]["Height"], "0xc0 (float32)")
        self.assertEqual(spec["property_offsets"]["Angle"], "0xc4 (float32)")
        self.assertEqual(spec["confidence"], "confirmed_exe_ctor_defaults")
        ev = [e for e in self.events if e["command"] == "ShowComicFlipbook"]
        self.assertEqual(len(ev), 3)
        for e in ev:
            self.assertEqual(e["effective_properties"]["Angle"], 0.0)
            self.assertEqual(e["effective_properties"]["FadeSeconds"],
                             0.3 if e["export_index"] == 30 else 0.0)
        self.assertEqual([e["effective_properties"]["FadeSeconds"] for e in ev], [0.0, 0.3, 0.0])
        self.assertEqual([e["effective_properties"]["Height"] for e in ev], [81.0, 128.0, 82.0])

    def test_showdeathcall_ctor_defaults(self):
        spec = self.cmds["ShowDeathCall"]
        d = spec["defaults"]
        self.assertEqual(d["FadeSeconds"], 2.5)
        self.assertEqual(d["BandHeight"], 18.0)
        self.assertEqual(d["BandColor"], "0xd9280404")
        self.assertEqual(d["Color"], "0xffff0000")
        self.assertEqual(d["LetterSpacing"], 150.0)
        self.assertEqual(d["Scale"], 1.1)
        self.assertEqual(d["ScaleSeconds"], 6.0)
        self.assertEqual(d["Size"], 7.0)
        self.assertEqual(d["Volume"], 1.0)
        self.assertIs(d["Band"], True)
        self.assertIs(d["Background"], True)
        self.assertIs(d["Wait"], True)
        self.assertEqual(spec["property_offsets"]["FadeSeconds"], "0xe8 (float32)")
        self.assertEqual(spec["property_offsets"]["Sound"], "0xb0 (InstancedStruct 16B)")
        ev = [e for e in self.events if e["command"] == "ShowDeathCall"]
        self.assertEqual(len(ev), 1)
        e = ev[0]
        self.assertEqual((e["script_basename"], e["export_index"]), ("CS_EVENT_END05_00", 14))
        self.assertEqual(e["effective_properties"]["FadeSeconds"], 2.5)
        self.assertEqual(e["effective_properties"]["Band"], False)
        self.assertIn("FadeSeconds", e["defaulted_properties"])
        self.assertEqual(e["asset_refs"][0]["logical_path"], "/Game/Bacchus/Audio/SE/Blackout")
        self.assertEqual(e["asset_refs"][0]["status"], "resolved")

    def test_hidedeathcall_and_hideending_semantics(self):
        hdc = self.cmds["HideDeathCall"]
        self.assertEqual(hdc["confidence"], "confirmed_exe")
        self.assertEqual(hdc["defaults"], {"FadeSeconds": 1.0, "Wait": True})
        self.assertEqual((hdc["action"], hdc["av_kind"], hdc["channels"]),
                         ("hide_call", "visual", ["ending_call"]))
        self.assertEqual(hdc["helpers"]["apply_fade"], "0x144d57dc0")
        self.assertEqual(hdc["helpers"]["entry_lookup"], "0x142f072e0")
        self.assertEqual(hdc["helpers"]["timer_set"], "0x144d563d0")
        self.assertEqual(hdc["property_offsets"],
                         {"FadeSeconds": "0x98 (float32)", "Wait": "0x9c (bool8)"})
        ev = [e for e in self.events if e["command"] == "HideDeathCall"]
        self.assertEqual(len(ev), 1)
        self.assertEqual((ev[0]["script_basename"], ev[0]["export_index"]),
                         ("CS_EVENT_END05_00", 6))
        self.assertEqual(ev[0]["effective_properties"], {"FadeSeconds": 1.0, "Wait": True})
        self.assertEqual(sorted(ev[0]["defaulted_properties"]), ["FadeSeconds", "Wait"])
        self.assertEqual(ev[0]["asset_refs"], [])
        r = rules.select_hide_death_call(
            fade_seconds=ev[0]["effective_properties"]["FadeSeconds"],
            wait=ev[0]["effective_properties"]["Wait"],
        )
        self.assertTrue(r["blocks"])
        self.assertEqual(r["timer_seconds"], 1.0)

        he = self.cmds["HideEnding"]
        self.assertEqual(he["confidence"], "confirmed_exe")
        self.assertEqual(he["defaults"],
                         {"FadeSeconds": 0.0, "KeepBackSeconds": 0.0, "Wait": True})
        self.assertEqual((he["action"], he["av_kind"], he["channels"]),
                         ("hide", "visual", ["ending_call"]))
        self.assertEqual(he["helpers"]["apply_hide"], "0x144d99770")
        self.assertEqual(he["helpers"]["finish_callback"], "0x144d7f1f0")
        self.assertEqual(he["helpers"]["base_finish"], "0x144d56700")
        self.assertEqual(he["property_offsets"]["FadeSeconds"], "0x98 (float32)")
        self.assertEqual(he["property_offsets"]["KeepBackSeconds"], "0x9c (float32)")
        self.assertEqual(he["property_offsets"]["Wait"], "0xa0 (bool8)")
        events = [e for e in self.events if e["command"] == "HideEnding"]
        self.assertEqual(len(events), 11)
        self.assertEqual({e["script_basename"] for e in events}, {
            "CS_Battle_GameOver", "CS_EVENT_100_00", "CS_EVENT_CHALLENGE_100_00",
            "CS_EVENT_END02_00", "CS_EVENT_END03_00", "CS_EVENT_END05_00",
            "CS_EVENT_END06_00", "CS_EVENT_END07_01", "CS_EVENT_END08_00",
            "CS_EVENT_END09_00", "CS_EVENT_END10_00",
        })
        self.assertEqual(collections.Counter(
            (e["effective_properties"]["FadeSeconds"],
             e["effective_properties"]["KeepBackSeconds"]) for e in events),
            {(0.3, 0.2): 1, (0.3, 0.7): 9, (0.3, 1.0): 1})
        for e in events:
            self.assertIs(e["effective_properties"]["Wait"], True)
            self.assertEqual(e["defaulted_properties"], ["Wait"])
            self.assertEqual(e["asset_refs"], [])
            rr = rules.select_hide_ending(
                wait=e["effective_properties"]["Wait"],
                fade_seconds=e["effective_properties"]["FadeSeconds"],
                keep_back_seconds=e["effective_properties"]["KeepBackSeconds"],
            )
            self.assertTrue(rr["apply_hide"])
            self.assertTrue(rr["blocks"])
            self.assertEqual(rr["fade_seconds"], e["effective_properties"]["FadeSeconds"])
            self.assertEqual(rr["keep_back_seconds"], e["effective_properties"]["KeepBackSeconds"])

    def test_vanishactor_and_waitpickkeyitems_defaults(self):
        va = self.cmds["VanishActor"]
        self.assertEqual(va["defaults"], {
            "DestroyAtEnd": True, "FadeParameter": "", "FrameLifts": [], "FrameRate": 24.0,
            "FrameScales": [], "LiftUnit": 30.0, "Name": "", "SE": None, "Wait": True,
        })
        self.assertEqual(va["property_offsets"]["SE"], "0xd8 (InstancedStruct 16B)")
        ev = [e for e in self.events if e["command"] == "VanishActor"]
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["effective_properties"]["Wait"], True)
        self.assertEqual(ev[0]["effective_properties"]["DestroyAtEnd"], True)
        self.assertEqual(ev[0]["effective_properties"]["Name"], "GoddessFragment")
        self.assertEqual(ev[0]["asset_refs"][0]["logical_path"], "/Game/Bacchus/Audio/SE/SelectGlass")

        wp = self.cmds["WaitPickKeyItems"]
        d = wp["defaults"]
        self.assertEqual(d["MoveTime"], 0.35)
        self.assertEqual(d["HoverScale"], 1.15)
        self.assertEqual(d["AppearTime"], 1.1)
        self.assertEqual(d["AppearOffset"], {"x": 0.0, "y": 0.0, "z": -8.0})
        self.assertEqual(d["AppearStartScale"], 1.0)
        self.assertEqual(d["AppearInterval"], 0.15)
        self.assertEqual(d["AppearStyle"], "EBCS_ChobiKeyAppearStyle::Drop")
        self.assertEqual(d["DropHeight"], 8.2)
        self.assertEqual(d["DropHoldTime"], 0.083333)
        self.assertEqual(d["DropTime"], 0.0)
        self.assertEqual(d["DropStretch"], {"x": 1.0, "y": 0.88, "z": 1.04})
        self.assertEqual(d["LandSquash"], {"x": 1.0, "y": 1.08, "z": 0.95})
        self.assertEqual(d["LandSquashTime"], 0.083333)
        self.assertTrue(d["ShowInfo"])
        self.assertEqual(wp["property_offsets"]["DropSE"], "0x128 (InstancedStruct) -> resolved ptr stored +0x160")
        self.assertEqual(wp["property_offsets"]["PickSE"], "0x140 (InstancedStruct) -> resolved ptr stored +0x158")
        events = [e for e in self.events if e["command"] == "WaitPickKeyItems"]
        self.assertEqual(len(events), 2)
        for e in events:
            self.assertEqual(e["effective_properties"]["DropSE"], "/Game/Bacchus/Audio/SE/PutGlass")
            self.assertEqual(e["effective_properties"]["PickSE"], "/Game/Bacchus/Audio/SE/RewardKey")
            self.assertEqual(e["effective_properties"]["DropHeight"], 120.0)
            self.assertEqual(e["effective_properties"]["DropTime"], 0.5)
            self.assertEqual(sorted(r["logical_path"] for r in e["asset_refs"]),
                             ["/Game/Bacchus/Audio/SE/PutGlass", "/Game/Bacchus/Audio/SE/RewardKey"])
        self.assertEqual([e["effective_properties"]["ShowInfo"] for e in events], [True, False])
        self.assertEqual([len(e["asset_refs"]) for e in events], [2, 2])

    def test_fam_command_defaults(self):
        base = self.cmds["PlayFamAnim"]
        self.assertEqual(base["defaults"],
                         {"Anim": None, "HoldFirstFrame": 0.0, "MaxWaitSeconds": 30.0, "Wait": True})
        for name in ("PlayFamAnimNoVoice", "PlayFamAnimKeepCamera"):
            d = self.cmds[name]["defaults"]
            self.assertEqual(d["Wait"], True)
            self.assertEqual(d["MaxWaitSeconds"], 30.0)
            self.assertEqual(d["HoldFirstFrame"], 0.0)
            self.assertFalse(d["NoAnimationObjects"])
            self.assertIsNone(d["PlayerAnim"])
            self.assertEqual(d["PlayerAnimMaxFrame"], 0)
            self.assertIs(d["PlayerAnimAutoRemove"], True)
            self.assertFalse(d["CameraOffsetOnPlay"])
            self.assertEqual(d["CameraOffset"], {"x": 0.0, "y": 0.0, "z": 0.0})
            self.assertIsNone(d["Script"])
            self.assertEqual(self.cmds[name]["property_offsets"]["CameraOffset"], "0xe8 (Vector double 24B)")
            self.assertEqual(self.cmds[name]["property_offsets"]["Script"], "0x100 (InstancedStruct 16B)")
        self.assertEqual(self.cmds["PlaySearchFamAnim"]["defaults"], base["defaults"])
        self.assertEqual(self.cmds["PlayFamTrickCutIn"]["defaults"], {"Table": None})
        self.assertEqual(self.cmds["PreloadFamAnim"]["defaults"], {"Anim": None})
        self.assertEqual(self.cmds["PreloadFamTrickCutIn"]["defaults"], {"Table": None})

    def test_dialogue_family_rules_and_events(self):
        base = self.cmds["Dialogue"]
        expected = {"Auto": False, "MaxWaitSeconds": 30.0,
                    "Style": "EBCS_DialogueStyle::Default", "TextSpeed": 1.0,
                    "Voice": None, "WaitTimeAfterFinishTextAnimation": 0.0}
        self.assertEqual(base["defaults"], expected)
        self.assertEqual(self.cmds["DialogueNoVoice"]["defaults"],
                         {k: v for k, v in expected.items() if k != "Voice"})
        self.assertEqual(self.cmds["VoiceSyncDialogue"]["defaults"], expected)
        self.assertEqual(self.cmds["DialogueNoVoice"]["property_offsets"]["no_voice_flag"], "0xc0 (byte=1 in ctor)")
        self.assertEqual(self.cmds["VoiceSyncDialogue"]["property_offsets"]["voice_sync_flag"], "0xc1 (byte=1 in ctor)")
        by_cmd = collections.defaultdict(list)
        for e in self.events:
            if e["command"] in ("Dialogue", "DialogueNoVoice", "VoiceSyncDialogue",
                                "AcceptDialogue", "ChoiceDialogue"):
                by_cmd[e["command"]].append(e)
        self.assertEqual({k: len(v) for k, v in by_cmd.items()}, {
            "Dialogue": 978, "DialogueNoVoice": 42, "VoiceSyncDialogue": 12,
            "AcceptDialogue": 3, "ChoiceDialogue": 1,
        })
        self.assertTrue(all(e["effective_properties"]["Auto"] is True for e in by_cmd["VoiceSyncDialogue"]))
        self.assertEqual(sum(e["effective_properties"]["TextSpeed"] == 0.0 for e in by_cmd["VoiceSyncDialogue"]), 4)
        explicit = [e for cmd in ("AcceptDialogue", "ChoiceDialogue", "Dialogue")
                    for e in by_cmd[cmd]
                    if any(r.get("explicit_voice") for r in e["asset_refs"])]
        self.assertEqual(len(explicit), 5)
        self.assertTrue(all(any(r["logical_path"] == "/Game/Bacchus/Audio/SE/TextType_SOUL" for r in e["asset_refs"])
                            for e in explicit))
        # DialogueNoVoice never emits voice candidate refs.
        for e in by_cmd["DialogueNoVoice"]:
            self.assertTrue(all(r["kind"] != "voice_key_candidate" for r in e["asset_refs"]))

    def test_voice_effect_and_countup_events(self):
        sv = [e for e in self.events if e["command"] == "SetVoiceEffect"]
        self.assertEqual(len(sv), 4)
        self.assertTrue(all(e["effective_properties"] == {"Fade": -1.0, "Profile": "Abyss"} for e in sv))
        for e in sv:
            ref = e["asset_refs"][0]
            self.assertEqual(ref["status"], "candidates")
            self.assertEqual(ref["confidence"], "context_dependent")
            self.assertEqual(ref["candidate_count"], 5)
            self.assertEqual({c["asset_name"] for c in ref["candidates"]}, {
                "SEP_VoiceAbyss_Reflections", "SEP_VoiceAbyss_Reverb",
                "SEP_VoiceAbyss_ReverbBand", "SMX_VoiceAbyss_Reflections",
                "SMX_VoiceAbyss_Reverb",
            })
        cv = [e for e in self.events if e["command"] == "ClearVoiceEffect"]
        self.assertEqual(len(cv), 4)
        self.assertTrue(all(e["effective_properties"] == {"Fade": -1.0} for e in cv))
        self.assertTrue(all(not e["asset_refs"] for e in cv))
        sc = [e for e in self.events if e["command"] == "SetChallengeBGMLevel"]
        self.assertEqual(len(sc), 5)
        self.assertEqual(sorted(e["effective_properties"]["Level"] for e in sc), [1, 2, 3, 4, 5])

        for cmd in ("CountUpFamAlcoholMax", "ShowBoardPlayerAlcoholMaxPreview"):
            ev = [e for e in self.events if e["command"] == cmd]
            self.assertTrue(all(e["effective_properties"]["StepSound"] ==
                                "/Game/Bacchus/Audio/SE/SoundCue/SC_MainGame_Board_Count_Up" for e in ev), cmd)
            for e in ev:
                ref = e["asset_refs"][0]
                self.assertEqual(ref["kind"], "audio_sound_cue")
                self.assertEqual(ref["asset_name"], "SC_MainGame_Board_Count_Up")
                self.assertEqual(len(ref["members"]), 9)

    def test_showending_voice_hypothesis_and_defaults(self):
        spec = self.cmds["ShowEnding"]
        self.assertEqual(spec["defaults"], {
            "FadeSeconds": 0.5, "FocusX": 0.5, "FocusY": 0.5, "Heading": "",
            "Image": None, "Layout": 1, "Name": "", "Voice": "", "Wait": False, "Zoom": 1.0,
        })
        ev = [e for e in self.events if e["command"] == "ShowEnding"]
        self.assertEqual(len(ev), 11)
        self.assertEqual(collections.Counter(e["effective_properties"]["FadeSeconds"] for e in ev),
                         {0.3: 9, 0.0: 2})
        self.assertEqual(sum(e["effective_properties"]["Layout"] == "EBCS_EndingLayout::Full" for e in ev), 2)
        for e in ev:
            key = e["effective_properties"]["Voice"]["key"]
            self.assertRegex(key, r"^END_\d{3}_VOICE$")
            ref = e["asset_refs"][0]
            self.assertEqual(ref["logical_path"], f"/Game/Bacchus/Audio/Voice/{key}")
            self.assertEqual(ref["confidence"], "hypothesis_name_convention")
            self.assertEqual(ref["status"], "resolved")
            self.assertEqual(len(ref["sha256"]), 64)


class TestCueSelectionRules(unittest.TestCase):
    """Deterministic selection vectors from recovered exe decision rules."""

    @classmethod
    def setUpClass(cls):
        cls.doc = load_doc()
        cls.events = cls.doc["cue_events"]
        cls.assets = cls.doc["assets"]

    def test_playbgm_vectors_and_events(self):
        p = rules.select_play_bgm()
        self.assertEqual(p["outcome"], "play_bgm")
        self.assertEqual((p["fade_in_effective"], p["fade_out_effective"]), (1.0, 1.0))
        self.assertTrue(p["lifetime_bound"])
        self.assertFalse(p["returns"])
        skip = rules.select_play_bgm(fade_in_time=2.0, fade_out_time=0.5, skip=True)
        self.assertEqual((skip["fade_in_effective"], skip["fade_out_effective"]), (0.0, 0.0))
        keep = rules.select_play_bgm(keep_after_script_end=True, fade_in_time=0.5,
                                     fade_out_time=0.5, owner_present=False)
        self.assertEqual(keep["outcome"], "play_bgm")
        self.assertFalse(keep["lifetime_bound"])
        self.assertEqual(rules.select_play_bgm(owner_present=False)["outcome"], "no_play")
        neg = rules.select_play_bgm(fade_in_time=-2.0, fade_out_time=-1.0)
        self.assertEqual((neg["fade_in_effective"], neg["fade_out_effective"]), (0.0, 0.0), "max(x,0)")

        ev = [e for e in self.events if e["command"] == "PlayBGM"]
        self.assertEqual(len(ev), 38)
        self.assertEqual(collections.Counter(r["kind"] for e in ev for r in e["asset_refs"]),
                         {"audio_wave": 36, "audio_sound_cue": 2})
        self.assertEqual(sum(e["effective_properties"]["bKeepAfterScriptEnd"] for e in ev), 17)
        for e in ev:
            p = rules.select_play_bgm(
                keep_after_script_end=e["effective_properties"]["bKeepAfterScriptEnd"],
                fade_in_time=e["effective_properties"]["FadeInTime"],
                fade_out_time=e["effective_properties"]["FadeOutTime"],
            )
            self.assertEqual(p["outcome"], "play_bgm")
            self.assertTrue(p["lifetime_bound"] != e["effective_properties"]["bKeepAfterScriptEnd"])

    def test_playse_vectors_and_events(self):
        simple = rules.select_play_se()
        self.assertEqual(simple["outcome"], "simple_oneshot")
        self.assertEqual(simple["play_api"], "0x144d4ec80")
        self.assertEqual(simple["fade_in_effective"], 0.0)
        # Skip drops a plain one-shot.
        self.assertEqual(rules.select_play_se(skip=True)["outcome"], "no_play")
        self.assertEqual(rules.select_play_se(skip=True)["reason"], "skip_plain_oneshot")
        # Skip keeps loop/loop-cue/named/keep cues but forces fade-in to zero.
        for kwargs in ({"loop": True}, {"sound_cue_loop": True}, {"name": "EndNoise"},
                       {"keep_after_script_end": True}):
            r = rules.select_play_se(skip=True, fade_in_time=1.0, **kwargs)
            self.assertNotEqual(r["outcome"], "no_play", kwargs)
            self.assertEqual(r["fade_in_effective"], 0.0, kwargs)
            self.assertEqual(r["route"], "skip_continue_forced_fade_zero", kwargs)
        # Extended path conditions.
        self.assertEqual(rules.select_play_se(name="OverkillVoice")["play_api"], "0x144d4e820")
        self.assertEqual(rules.select_play_se(fade_in_time=0.25)["play_api"], "0x144d4e820")
        self.assertEqual(rules.select_play_se(sound_cue_loop=True)["play_api"], "0x144d4e820")
        self.assertEqual(rules.select_play_se(keep_after_script_end=True)["play_api"], "0x144d4e820")
        self.assertEqual(rules.select_play_se(owner_present=False)["outcome"], "no_play")
        self.assertEqual(rules.select_play_se(owner_present=False, keep_after_script_end=True)["outcome"],
                         "extended")
        self.assertEqual(rules.select_play_se(volume=0.0)["volume"], 0.0)

        ev = [e for e in self.events if e["command"] == "PlaySE"]
        self.assertEqual(len(ev), 116)
        self.assertEqual(sum(e["effective_properties"]["Loop"] is True for e in ev), 4)
        self.assertEqual(collections.Counter(e["effective_properties"]["Name"] for e in ev if e["effective_properties"]["Name"]),
                         {"OverkillVoice": 7, "EndNoise": 2, "Painful": 1, "WinJingle": 1,
                          "END02_Footstep": 1})
        self.assertTrue(all(e["effective_properties"]["FadeInTime"] == 0.0 for e in ev))
        self.assertTrue(all(e["effective_properties"]["bKeepAfterScriptEnd"] is False for e in ev))
        self.assertEqual(len({r["logical_path"] for e in ev for r in e["asset_refs"]}), 74)
        outcomes = collections.Counter()
        for e in ev:
            ep = e["effective_properties"]
            # All PlaySE refs are non-looping audio waves, so sound_cue_loop=False.
            r = rules.select_play_se(
                loop=ep["Loop"], sound_cue_loop=False, name=ep["Name"],
                keep_after_script_end=ep["bKeepAfterScriptEnd"],
                fade_in_time=ep["FadeInTime"], volume=ep["Volume"],
            )
            outcomes[r["outcome"]] += 1
            self.assertEqual(r["outcome"], "extended" if ep["Name"] else "simple_oneshot")
        self.assertEqual(outcomes, {"simple_oneshot": 104, "extended": 12})

    def test_stop_and_volume_vectors_and_events(self):
        sb = rules.select_stop_bgm(fade_out_time=-1.0)
        self.assertEqual(sb["fade_out_effective"], 0.0)
        self.assertEqual(sb["target"], "current_bgm_track")
        self.assertEqual(sb["audio_director_call"], "0x144d4d070")
        self.assertEqual(rules.select_stop_bgm(director_present=False)["outcome"], "noop")
        self.assertEqual(rules.select_stop_se(name="Painful", fade_out_time=0.2)["name"], "Painful")
        self.assertTrue(rules.select_stop_se()["targets_untagged_se"])

        ev_bgm = [e for e in self.events if e["command"] == "StopBGM"]
        ev_se = [e for e in self.events if e["command"] == "StopSE"]
        self.assertEqual(len(ev_bgm), 24)
        self.assertEqual(collections.Counter(e["effective_properties"]["FadeOutTime"] for e in ev_bgm),
                         {1.0: 21, 0.5: 2, 0.0: 1})
        self.assertEqual(collections.Counter((e["effective_properties"]["Name"],
                                              e["effective_properties"]["FadeOutTime"]) for e in ev_se),
                         {("Painful", 0.3): 1, ("END02_Footstep", 0.3): 1,
                          ("EndNoise", 0.2): 1, ("EndNoise", 0.0): 1})

        vol = rules.select_set_bgm_volume()
        self.assertFalse(vol["blocks"])
        self.assertEqual(vol["duration_effective"], 0.5)
        blocks = rules.select_set_bgm_volume(wait=True, duration=0.3)
        self.assertTrue(blocks["blocks"])
        self.assertEqual(blocks["timer_seconds"], 0.3)
        self.assertFalse(rules.select_set_bgm_volume(wait=True, duration=0.0)["blocks"])
        self.assertFalse(rules.select_set_bgm_volume(wait=True, duration=0.3, skip=True)["blocks"])
        self.assertEqual(rules.select_set_bgm_volume(wait=True, duration=0.3, skip=True)["duration_effective"], 0.0)
        ev_vol = [e for e in self.events if e["command"] == "SetBGMVolume"]
        self.assertEqual(len(ev_vol), 59)
        self.assertTrue(all(e["effective_properties"]["Wait"] is False for e in ev_vol))
        self.assertEqual(len(ev_vol), sum(1 for e in ev_vol if not rules.select_set_bgm_volume(
            volume=e["effective_properties"]["Volume"], duration=e["effective_properties"]["Duration"],
            wait=e["effective_properties"]["Wait"])["blocks"]))

    def test_fam_anim_selection_and_timers(self):
        self.assertEqual(rules.fam_anim_wait_timer_seconds(wait=True, max_wait_seconds=30.0, hold_first_frame=0.0), 30.0)
        self.assertEqual(rules.fam_anim_wait_timer_seconds(wait=True, max_wait_seconds=30.0, hold_first_frame=2.5), 32.5)
        self.assertEqual(rules.fam_anim_wait_timer_seconds(wait=True, max_wait_seconds=30.0, hold_first_frame=-1.0), 30.0)
        self.assertEqual(rules.fam_anim_wait_timer_seconds(wait=False, max_wait_seconds=30.0, hold_first_frame=5.0), 30.0)
        self.assertEqual(rules.fam_anim_wait_timer_seconds(wait=True, max_wait_seconds=0.0, hold_first_frame=5.0), 0.0)
        asset = rules.select_play_fam_anim(tag_instanced_struct=False)
        self.assertEqual((asset["outcome"], asset["play_call"]), ("play_by_asset", "0x144daf620"))
        self.assertTrue(asset["returns"])
        self.assertEqual(asset["callbacks"], ["HandlePlayed", "HandleFinished"])
        tag = rules.select_play_fam_anim(tag_instanced_struct=True, wait=False, max_wait_seconds=30.0,
                                         hold_first_frame=1.0, handle_created=True)
        self.assertEqual((tag["outcome"], tag["play_call"]), ("play_by_tag", "0x144daf560"))
        self.assertEqual(tag["waiting"], False)
        self.assertEqual(tag["timer_seconds"], 30.0)
        self.assertEqual(tag["callbacks"], ["HandlePlayed", "HandleFinished"])
        self.assertEqual(rules.select_play_fam_anim(has_anim_data=False)["outcome"], "no_play")
        self.assertEqual(rules.select_play_fam_anim(handle_created=False)["outcome"], "no_handle")

        fam_cmds = {"PlayFamAnim", "PlayFamAnimNoVoice", "PlayFamAnimKeepCamera",
                    "PlaySearchFamAnim", "PreloadFamAnim"}
        ev = [e for e in self.events if e["command"] in fam_cmds]
        refs = collections.Counter(r["kind"] for e in ev for r in e["asset_refs"])
        self.assertEqual(refs["fam_animation"], 388)
        self.assertEqual(refs["fam_gameplay_tag"], 26)
        self.assertEqual(refs["event_script"], 5)
        self.assertEqual(sum(1 for e in self.events if e["command"] == "PlaySkillMovie"
                             for r in e["asset_refs"] if r["kind"] == "event_script"), 1)
        self.assertEqual(sum(1 for e in self.events for r in e["asset_refs"] if r["kind"] == "event_script"), 6)
        # Every PlayFamAnim-family event has a concrete asset or tag reference.
        for e in ev:
            self.assertTrue(any(r["kind"] in ("fam_animation", "fam_gameplay_tag") for r in e["asset_refs"]),
                            e["node_id"])
        # Context-dependent tag refs carry direct candidate rows/hashes.
        tag_refs = [r for e in ev for r in e["asset_refs"] if r["kind"] == "fam_gameplay_tag"]
        self.assertEqual(sum(r["status"] == "resolved" for r in tag_refs), 4)
        self.assertEqual(sum(r["status"] == "candidates" for r in tag_refs), 22)
        for r in tag_refs:
            if r["status"] == "candidates":
                self.assertEqual(r["confidence"], "context_dependent")

    def test_dialogue_voice_routing_vectors(self):
        self.assertEqual(rules.select_dialogue_voice(no_voice_flag=True)["voice_route"],
                         "suppressed_no_voice")
        self.assertEqual(rules.select_dialogue_voice(outer_skip=True)["voice_route"], "skipped_voice_branch")
        self.assertEqual(rules.select_dialogue_voice(active_instance_valid=False)["voice_route"],
                         "skipped_voice_branch")
        ex = rules.select_dialogue_voice(explicit_voice=True, text_key="EVE_000_000")
        self.assertEqual(ex["voice_route"], "explicit_voice_instanced_struct")
        self.assertEqual(ex["confidence"], "confirmed_exe")
        auto = rules.select_dialogue_voice(text_key="EVE_000_000")
        self.assertEqual(auto["voice_asset"], "/Game/Bacchus/Audio/Voice/EVE_000_000")
        self.assertEqual(auto["voice_route"], "auto_voice_by_text_key_hypothesis")
        self.assertEqual(auto["confidence"], "hypothesis_name_convention")
        self.assertEqual(rules.select_dialogue_voice()["voice_route"], "none")

    def test_playfullscreenmovie_rule_vectors(self):
        default = rules.select_play_fullscreen_movie()
        self.assertTrue(default["blocks"])
        self.assertFalse(default["bind_script_delegate"])
        self.assertEqual(default["finish_callback"], "0x144d81550")
        self.assertEqual(default["timer_seconds"], 15.0)
        self.assertEqual(default["timeout_reason"], "Timeout")
        self.assertEqual(default["abort_reason"], "Abort")
        self.assertEqual(default["hide_reason"], "Hidden")
        keep = rules.select_play_fullscreen_movie(wait=False, keep_on_end=True)
        self.assertFalse(keep["blocks"])
        self.assertTrue(keep["bind_script_delegate"])
        self.assertEqual(keep["script_delegate"], "0x144d80dc0")
        nonblock = rules.select_play_fullscreen_movie(wait=False, keep_on_end=False)
        self.assertFalse(nonblock["blocks"])
        self.assertTrue(nonblock["bind_script_delegate"])
        self.assertIsNone(nonblock["finish_callback"])
        chroma = rules.select_play_fullscreen_movie(wait=False, chroma_key=True)
        self.assertEqual(chroma["chroma_key"], True)
        replaced = rules.select_play_fullscreen_movie(another_movie_active=True)
        self.assertTrue(replaced["replaces_active"])
        self.assertEqual(replaced["replaced_reason"], "Replaced")

    def test_hide_death_call_and_hide_ending_rule_vectors(self):
        default = rules.select_hide_death_call()
        self.assertEqual(default["outcome"], "dismiss_and_wait")
        self.assertEqual(default["fade_effective"], 1.0)
        self.assertTrue(default["blocks"])
        self.assertEqual(default["timer_seconds"], 1.0)
        self.assertEqual(default["confidence"], "confirmed_exe")
        skipped = rules.select_hide_death_call(skip=True)
        self.assertEqual(skipped["outcome"], "dismiss_immediately")
        self.assertEqual(skipped["fade_effective"], 0.0)
        self.assertTrue(skipped["apply_fade"])
        self.assertFalse(skipped["blocks"])
        self.assertIsNone(skipped["timer_seconds"])
        self.assertFalse(rules.select_hide_death_call(wait=False)["blocks"])
        self.assertFalse(rules.select_hide_death_call(fade_seconds=0.0)["blocks"])
        for kwargs in ({"world_present": False}, {"handle_present": False}, {"entry_found": False}):
            r = rules.select_hide_death_call(**kwargs)
            self.assertEqual(r["outcome"], "noop", kwargs)
            self.assertFalse(r["apply_fade"], kwargs)
            self.assertFalse(r["returns"], kwargs)

        default = rules.select_hide_ending()
        self.assertEqual(default["outcome"], "apply_hide_and_wait")
        self.assertEqual(default["apply_hide_call"], "0x144d99770")
        self.assertTrue(default["apply_hide"])
        self.assertTrue(default["blocks"])
        self.assertEqual(default["timer_seconds"], 0.0)
        self.assertEqual(default["finish_callback"], "0x144d7f1f0")
        self.assertEqual(default["finish_jump"], "0x144d56700")
        self.assertEqual(default["abort_call"], "0x144d7efc0")
        self.assertEqual(default["base_cancel_call"], "0x144d563a0")
        nowait = rules.select_hide_ending(wait=False, fade_seconds=0.3, keep_back_seconds=0.7)
        self.assertEqual(nowait["outcome"], "apply_hide_and_return_false")
        self.assertEqual(nowait["reason"], "wait_false")
        self.assertTrue(nowait["apply_hide"])
        self.assertFalse(nowait["blocks"])
        self.assertIsNone(nowait["finish_callback"])
        self.assertEqual((nowait["fade_seconds"], nowait["keep_back_seconds"]), (0.3, 0.7))
        already = rules.select_hide_ending(already_hiding=True)
        self.assertEqual(already["outcome"], "apply_hide_and_return_false")
        self.assertEqual(already["reason"], "ending_already_hiding_obj_flag_0x3b4")
        self.assertTrue(already["apply_hide"])
        self.assertFalse(already["blocks"])
        for kwargs in ({"target_found": False}, {"object_found": False}):
            r = rules.select_hide_ending(**kwargs)
            self.assertEqual(r["outcome"], "noop", kwargs)
            self.assertFalse(r["apply_hide"], kwargs)
            self.assertFalse(r["returns"], kwargs)


class TestScriptsAndAssetTables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load_doc()
        cls.cmds = cls.doc["command_semantics"]
        cls.events = cls.doc["cue_events"]
        cls.assets = cls.doc["assets"]
        cls.scripts = cls.doc["scripts"]

    def test_scripts_traversal_and_event_merge(self):
        d = self.doc
        self.assertEqual(len(self.scripts), 126)
        self.assertEqual(sum(s["cue_event_count"] for s in self.scripts), 1782)
        self.assertEqual(sum(1 for s in self.scripts if s["cue_event_count"] > 0), 106)
        self.assertEqual(sum(1 for s in self.scripts if s["cue_event_count"] == 0), 20)
        self.assertEqual(len({e["node_id"] for e in self.events}), len(self.events))
        self.assertEqual(collections.Counter(s["category"] for s in self.scripts),
                         {"Event": 37, "Search": 27, "Battle": 20, "Trick": 20,
                          "Comic": 9, "FamAnim": 8, "Title": 4, "Menu": 1})
        by_script = collections.Counter(e["script_id"] for e in self.events)
        for s in self.scripts:
            self.assertEqual(s["cue_event_count"], by_script.get(s["script_id"], 0), s["basename"])
            self.assertEqual(sum(s["cue_counts_by_command"].values()), s["cue_event_count"])
        traversal = d["cross_checks"]["traversal_checks"]
        self.assertEqual(traversal["scripts_scanned"], 126)
        self.assertEqual(traversal["scripts_total"], 126)
        self.assertEqual(traversal["av_exports_total"], 1782)
        self.assertEqual(traversal["av_exports_visited"], 1782)
        self.assertEqual(traversal["orphan_av_exports"], [])
        self.assertEqual(traversal["root_commands_mismatch_count"], 0)
        self.assertEqual(traversal["root_commands_match_execution_order_count"], 126)

        for e in self.events:
            spec = self.cmds[e["command"]]
            defaults = spec["defaults"]
            observed = e["observed_properties"]
            effective = e["effective_properties"]
            self.assertEqual(set(e["defaulted_properties"]), set(defaults) - set(observed), e["node_id"])
            merged = {k: (observed[k] if k in observed else v) for k, v in defaults.items()}
            merged.update({k: v for k, v in observed.items() if k not in merged})
            self.assertEqual(effective, merged, e["node_id"])
            self.assertEqual(e["handler_confidence"], spec["confidence"])
            self.assertEqual(e["script_evidence"], "confirmed_script")

    def test_asset_ref_statuses_and_hashes(self):
        refs = [r for e in self.events for r in e["asset_refs"]]
        self.assertEqual(len(refs), 1521)
        self.assertEqual(collections.Counter(r["status"] for r in refs),
                         {"resolved": 1489, "candidates": 26, "unresolved": 5,
                          "path_only_unresolved_hash": 1})
        self.assertEqual(collections.Counter(r["confidence"] for r in refs),
                         {"confirmed_asset": 597, "hypothesis_name_convention": 888,
                          "context_dependent": 30, "blocker": 6})
        for r in refs:
            self.assertIn("logical_path", r)
            self.assertIn("kind", r)
            if r.get("sha256") is not None:
                self.assertRegex(r["sha256"], r"^[0-9a-f]{64}$")
            if r["status"] == "resolved":
                hashed = (
                    (r.get("sha256") and len(r["sha256"]) == 64)
                    or (r.get("kind") == "audio_sound_cue" and r.get("member_sha256s")
                        and all(len(h) == 64 for h in r["member_sha256s"]))
                    or (r.get("kind") == "data_asset" and str(r.get("main_export_public_hash", "")).startswith("0x"))
                    or (r.get("kind") == "fam_gameplay_tag" and r.get("direct_assets"))
                )
                self.assertTrue(hashed, f"resolved ref without hash evidence: {r['kind']} {r['logical_path']}")
            else:
                self.assertTrue(r.get("confidence") in ("context_dependent", "blocker"), r.get("kind"))
                self.assertTrue(r.get("blockers"), f"non-resolved ref lacks blockers: {r}")

    def test_audio_wave_table(self):
        waves = self.assets["audio_waves"]
        self.assertEqual(len(waves), 769)
        self.assertTrue(all(w["status"] == "resolved" for w in waves))
        self.assertTrue(all(w["confidence"] in ("confirmed_asset", "hypothesis_name_convention")
                            for w in waves))
        # Explicit scripts/SE/BGM/ME waves are confirmed; auto text-key voice links are hypotheses.
        self.assertEqual(collections.Counter(w["confidence"] for w in waves),
                         {"confirmed_asset": 113, "hypothesis_name_convention": 656})
        # Text-key voice waves (Dialogue auto + ShowEnding Voice) stay hypothesis-labelled;
        # every wave reached through a script-serialized Sound/SE/Voice property is confirmed.
        hyp = [w for w in waves if w["confidence"] == "hypothesis_name_convention"]
        self.assertEqual(len(hyp), 656)
        self.assertTrue(all(w["category"] == "voice" and w.get("role") in ("voice_auto_text_key", "Voice")
                            for w in hyp))
        self.assertTrue(all(w["confidence"] == "confirmed_asset" for w in waves
                            if w.get("role") not in ("voice_auto_text_key",)
                            and not (w.get("role") == "Voice" and w["category"] == "voice"
                                     and w["asset_name"] != "TextType_SOUL")))
        self.assertTrue(all(w["format"] == "pcm_s16le" for w in waves))
        self.assertTrue(all(len(w["sha256"]) == 64 for w in waves))
        self.assertTrue(all(w["fragment_path"].startswith("audio/") for w in waves))
        self.assertTrue(all(w["hash_kind"] == "pcm_s16le" for w in waves))
        self.assertEqual(collections.Counter(w["category"] for w in waves),
                         {"bgm": 12, "me": 6, "se": 93, "voice": 658})
        # 4 Footstep waves need the category+name fallback because their package path has a Footstep/ subfolder.
        footstep_waves = [w for w in waves if w["asset_name"] in
                          ("Footstep_Bar_L", "Footstep_Bar_R", "Footstep_Toilet_L", "Footstep_Toilet_R")]
        self.assertEqual(len(footstep_waves), 4)
        self.assertEqual({w["fragment_path"] for w in footstep_waves}, {
            "audio/se/footstep_bar_l", "audio/se/footstep_bar_r",
            "audio/se/footstep_toilet_l", "audio/se/footstep_toilet_r",
        })

    def test_audio_sound_cues_and_member_hashes(self):
        cues = self.assets["audio_sound_cues"]
        self.assertEqual(len(cues), 5)
        by_name = {c["asset_name"]: c for c in cues}
        self.assertEqual(set(by_name), {
            "SC_bgm010_Once", "SC_bgm210_Once", "SC_MainGame_Board_Count_Up",
            "SC_MainGame_Board_Count_Down", "SC_MainGame_Serach_FootStep",
        })
        self.assertEqual([m["asset_name"] for m in by_name["SC_bgm010_Once"]["members"]], ["bgm010"])
        self.assertEqual([m["asset_name"] for m in by_name["SC_bgm210_Once"]["members"]], ["bgm210"])
        self.assertEqual([m["asset_name"] for m in by_name["SC_MainGame_Board_Count_Up"]["members"]],
                         [f"Baccuhs_NumberUp_{i}" for i in range(1, 10)])
        self.assertEqual([m["asset_name"] for m in by_name["SC_MainGame_Board_Count_Down"]["members"]],
                         [f"Baccuhs_NumberDown_{i}" for i in range(1, 10)])
        self.assertEqual([m["asset_name"] for m in by_name["SC_MainGame_Serach_FootStep"]["members"]],
                         ["Footstep_Bar_L", "Footstep_Bar_R", "Footstep_Toilet_L", "Footstep_Toilet_R"])
        waves = {w["logical_path"]: w for w in self.assets["audio_waves"]}
        member_count = 0
        for c in cues:
            self.assertEqual(c["status"], "resolved")
            self.assertEqual(c["hash_kind"], "members")
            self.assertIsNone(c["sha256"])
            self.assertEqual(len(c["members"]), len(c["member_sha256s"]))
            for m, h in zip(c["members"], c["member_sha256s"]):
                member_count += 1
                self.assertEqual(m["sha256"], h)
                self.assertEqual(waves[m["logical_path"]]["sha256"], h)
        self.assertEqual(member_count, 24)
        self.assertEqual(by_name["SC_MainGame_Board_Count_Up"]["selection"]["confidence"], "context_dependent")
        self.assertEqual(by_name["SC_MainGame_Board_Count_Up"]["selection"]["switch_params"], ["Index"])
        self.assertEqual(by_name["SC_bgm010_Once"]["selection"]["confidence"], "confirmed_asset")

    def test_audio_b12_fragment_cross_check(self):
        cc = self.doc["cross_checks"]["audio_b12_fragment_cross_check"]
        b12 = cc["b12_audio_cues"]
        self.assertEqual(b12["assets_total"], 906)
        self.assertEqual(b12["sound_wave_assets"], 890)
        self.assertEqual(b12["sound_cue_assets"], 5)
        self.assertEqual(b12["voice_effect_presets"], 5)
        self.assertEqual(b12["attenuation"], 1)
        self.assertEqual(b12["sound_mixes"], 1)
        self.assertEqual(b12["counts_by_kind"]["sound_wave"], 890)
        frag = cc["x02_audio_fragment"]
        self.assertEqual(frag["entries"], 890)
        self.assertEqual(frag["b12_sound_waves_with_fragment_entry"], 890)
        self.assertEqual(frag["fragment_path_matches_rule"], 890)
        self.assertEqual(frag["raw_bytes_total"], 988820236)
        self.assertEqual(frag["fragment_path_rule"], "audio/<category>/<lowercased asset name>")
        ours = cc["our_audio_table"]
        self.assertEqual(ours["waves_total"], 769)
        self.assertEqual(ours["waves_present_in_b12"], 769)
        self.assertEqual(ours["waves_with_fragment_and_pcm_sha256"], 769)
        self.assertEqual(ours["fragment_direct_path_lookup"], 765)
        self.assertEqual(ours["fragment_cat_name_fallback_lookup"], 4)
        self.assertEqual(ours["wave_fragment_sha_mismatches"], 0)
        self.assertEqual(ours["sound_cue_members_total"], 24)
        self.assertEqual(ours["sound_cue_members_with_sha_matching_fragment"], 24)
        self.assertEqual(ours["b12_waves_not_in_our_cue_table"], 121)
        self.assertEqual(cc["audio_inventory_note"]["audio_inventory_sound_wave_records"], 899)
        self.assertEqual(cc["audio_inventory_note"]["engine_ui_records_excluded_from_b12"], 8)

        # Recompute the 890 fragment path rule directly from the committed fragment.
        fragment = json.loads((REPO_ROOT / "analysis/audio/audio_fragment.json").read_text(encoding="utf-8"))
        frag_by_path = {e["path"]: e for e in fragment["entries"]}
        self.assertEqual(len(fragment["entries"]), 890)
        self.assertEqual(len(frag_by_path), 890)
        b12_waves = [a for a in json.loads(
            (REPO_ROOT / "analysis/audio/audio_cues.json").read_text(encoding="utf-8"))["assets"]
            if a.get("kind") == "sound_wave"]
        self.assertEqual(len(b12_waves), 890)
        for a in b12_waves:
            expect = f"audio/{a['category']}/{a['name'].lower()}"
            self.assertIn(expect, frag_by_path, a["path"])
        # All 769 table waves exist in the fragment with matching sha256.
        for w in self.assets["audio_waves"]:
            self.assertIn(w["fragment_path"], frag_by_path)
            self.assertEqual(frag_by_path[w["fragment_path"]]["sha256"], w["sha256"])

    def test_movie_table_and_video_cross_checks(self):
        movies = self.assets["movies"]
        self.assertEqual(len(movies), 20)
        self.assertEqual(len({m["logical_path"] for m in movies}), 20)
        self.assertTrue(all(m["status"] == "resolved" for m in movies))
        self.assertTrue(all(len(m["sha256"]) == 64 for m in movies))
        self.assertTrue(all(len(m["prepared"]["sha256"]) == 64 for m in movies))
        self.assertTrue(all(len(m["uniform720"]["sha256"]) == 64 for m in movies))
        self.assertTrue(all(m["prepared"]["ok"] for m in movies))
        self.assertTrue(all(m["uniform720"]["width"] == 1280 and m["uniform720"]["height"] == 720 for m in movies))
        self.assertEqual(collections.Counter(m["prepared"]["has_audio"] for m in movies), {True: 19, False: 1})
        self.assertEqual(collections.Counter(m["uniform720"]["has_audio"] for m in movies), {True: 19, False: 1})
        no_audio = [m for m in movies if not m["uniform720"]["has_audio"]]
        self.assertEqual([m["movie_name"] for m in no_audio], ["T_FAM_RULE_CUTIN"])
        self.assertEqual(collections.Counter((m["prepared"]["width"], m["prepared"]["height"]) for m in movies),
                         {(1920, 1080): 14, (1280, 720): 5, (1320, 600): 1})
        for m in movies:
            self.assertEqual(m["prepared"]["app0_path"], "/app0/" + m["prepared"]["output_relpath"])
            self.assertTrue(m["uniform720"]["app0_path"].startswith("/app0/assets/video/"))
            self.assertEqual(m["uniform720"]["app0_path"], "/app0/assets/" + m["uniform720"]["path"])
            self.assertRegex(m["uniform720"]["note"],
                             r"^index \d+ .+\.mp4 action=(copy|remux_faststart|transcode)$")

        cc = self.doc["cross_checks"]["video_uniform720_prepared_cross_check"]
        self.assertTrue(cc["reconciliation_ok"])
        self.assertEqual(cc["script_movies"], {
            "total": 20, "uniform720_1280x720": 20, "with_prepared_action_sha256": 20,
            "with_source_sha256": 20, "with_uniform720_sha256": 20,
        })
        self.assertEqual(cc["uniform720_fragment"], {
            "all_entries_1280x720": True,
            "app0_path_rule": "video/movie_XX.mp4 -> /app0/assets/video/movie_XX.mp4",
            "audio_codecs": ["aac"], "entries": 85, "entries_with_audio": 84,
            "producer": "x10-video/1.0", "raw_bytes_total": 118386369,
            "schema": "dg.asset-fragment/1", "video_codecs": ["h264"],
        })
        self.assertEqual(cc["action_fragment"], {
            "duration_ms_matches_uniform720": 85, "entries": 85,
            "identical_sha256_to_uniform720": 66, "producer": "x10-video/1.0",
            "raw_bytes_total": 376766973, "same_paths_as_uniform720": True,
            "schema": "dg.asset-fragment/1", "transcoded_differing_sha256": 19,
        })
        self.assertEqual(cc["prepared_movies_manifest"], {
            "actions": {"copy": 18, "remux_faststart": 1, "transcode": 66},
            "failed": 0, "matches_action_fragment_raw_size": 85,
            "matches_action_fragment_sha256": 85,
            "matches_uniform720_index_name_duration": 85,
            "output_bytes_total": 376766973, "passed": 85, "policy": "action",
            "schema": "dgps4.prepared-movies.v1", "videos": 85,
        })

        # Every video asset ref has source MP4 + prepared action MP4 + uniform720 alternative.
        video_refs = [r for e in self.events for r in e["asset_refs"] if r["kind"] == "video_movie"]
        self.assertEqual(len(video_refs), 26)
        for r in video_refs:
            self.assertEqual(r["status"], "resolved")
            self.assertEqual(len(r["prepared"]["sha256"]), 64)
            self.assertEqual(r["uniform720"]["width"], 1280)
            self.assertEqual(r["uniform720"]["height"], 720)
            self.assertEqual(r["uniform720"]["app0_path"], "/app0/assets/" + r["uniform720"]["path"])
            if r.get("da_comic_movie"):
                self.assertEqual(r["da_comic_movie"]["media_source"],
                                 r["movie_package_path"])
                self.assertTrue(r["movie_package_path"].endswith("/" + r["movie_name"]))

    def test_voice_links_summary_and_missing_keys(self):
        vl = self.doc["voice_links"]
        s = vl["summary"]
        self.assertEqual(s["distinct_tables"], 6)
        self.assertEqual(s["distinct_text_keys"], 663)
        self.assertEqual(s["matched_text_keys"], 658)
        self.assertEqual(s["matched_with_pcm_sha256"], 658)
        self.assertEqual(s["missing_text_keys"], 5)
        self.assertEqual(s["explicit_voice_occurrences"], 5)
        self.assertEqual(s["explicit_voice_distinct_assets"], 1)
        self.assertEqual(s["confidence"], "hypothesis_name_convention")
        self.assertFalse(s["exe_lookup_proven"])
        self.assertEqual([m["text_key"] for m in vl["missing_keys"]],
                         ["EVE_090_035", "EVE_220_000_00", "EVE_220_000_01",
                          "EVE_220_000_02", "EVE_END02_045"])
        self.assertEqual(len(vl["keys"]), 663)
        self.assertEqual(sum(1 for k in vl["keys"] if k["status"] == "resolved"), 658)
        self.assertEqual(len(vl["explicit_voice_assets"]), 1)
        soul = vl["explicit_voice_assets"][0]
        self.assertEqual(soul["logical_path"], "/Game/Bacchus/Audio/SE/TextType_SOUL")
        self.assertEqual(len(soul["sha256"]), 64)
        self.assertEqual(len(soul["occurrences"]), 5)
        self.assertTrue(all(o["role"] == "Voice" for o in soul["occurrences"]))
        auto_refs = [r for e in self.events for r in e["asset_refs"]
                     if r.get("role") == "voice_auto_text_key"]
        self.assertEqual(len(auto_refs), 882)
        self.assertEqual(sum(r["kind"] == "audio_wave" and r["status"] == "resolved"
                             and r["confidence"] == "hypothesis_name_convention" for r in auto_refs), 877)
        self.assertEqual(sum(r["kind"] == "voice_key_candidate" and r["status"] == "unresolved"
                             for r in auto_refs), 5)
        self.assertEqual(sum(r["confidence"] == "hypothesis_name_convention"
                             for e in self.events if e["command"] == "ShowEnding"
                             for r in e["asset_refs"]), 11)

    def test_other_asset_tables_and_unresolved(self):
        a = self.assets
        self.assertEqual(len(a["flipbooks"]), 94)
        self.assertTrue(all(f["status"] == "resolved" for f in a["flipbooks"]))
        self.assertTrue(all(f.get("sha256") for f in a["flipbooks"]))
        self.assertTrue(all(f.get("atlas_pages") for f in a["flipbooks"]))
        self.assertEqual(len(a["fam_animations"]), 69)
        self.assertTrue(all(f["status"] == "resolved" and len(f["sha256"]) == 64 for f in a["fam_animations"]))
        self.assertEqual(len(a["fam_tags"]), 16)
        self.assertEqual(collections.Counter(f["status"] for f in a["fam_tags"]),
                         {"resolved": 2, "candidates": 14})
        self.assertEqual(len(a["data_assets"]), 15)
        self.assertTrue(all(d["status"] == "resolved" and d["main_export_public_hash"] for d in a["data_assets"]))
        self.assertEqual(len(a["event_scripts"]), 6)
        self.assertTrue(all(e["status"] == "resolved" and len(e["sha256"]) == 64 for e in a["event_scripts"]))
        # Script references expose canonical full asset paths; bare tokens are kept only
        # in reference_token where the script serialized one (CS_Battle_FamRule_CutIn flow script).
        for e in a["event_scripts"]:
            self.assertTrue(e["logical_path"].startswith("/Game/Bacchus/EventScript/"), e)
            self.assertEqual(e["logical_path"], e["asset_path"], e)
            self.assertNotIn("#", e["logical_path"])
        famrule = [e for e in a["event_scripts"] if e["basename"] == "CS_Battle_FamRule_CutIn"][0]
        self.assertEqual(famrule["reference_token"], "CS_Battle_FamRule_CutIn")
        for e in self.events:
            for r in e["asset_refs"]:
                if r["kind"] == "event_script":
                    self.assertEqual(r["status"], "resolved")
                    self.assertTrue(r["logical_path"].startswith("/Game/Bacchus/EventScript/"), r)
                    self.assertTrue(r["logical_path"].endswith("/" + r["basename"]), r)
        self.assertEqual(len(a["voice_effect_profiles"]), 1)
        self.assertEqual(a["voice_effect_profiles"][0]["status"], "candidates")
        self.assertEqual(len(a["voice_key_candidates"]), 5)
        self.assertTrue(all(v["status"] == "unresolved" for v in a["voice_key_candidates"]))
        self.assertEqual(len(a["other_assets"]), 1)
        self.assertEqual(a["other_assets"][0]["logical_path"],
                         "/Game/Bacchus/Art/LevelSequence/LS_PukePlayer")
        self.assertIsNone(a["other_assets"][0]["sha256"])

        u = self.doc["unresolved"]
        self.assertEqual(u["summary"]["orphan_av_exports"], 0)
        self.assertEqual(u["summary"]["missing_or_partial_asset_count"], 6)
        self.assertEqual(u["summary"]["context_dependent_asset_count"], 15)
        self.assertEqual(u["summary"]["known_semantic_blockers_count"], 9)
        self.assertEqual(len(u["missing_or_partial_assets"]), 6)
        self.assertEqual(len(u["context_dependent_assets"]), 15)
        self.assertEqual(len(u["known_semantic_blockers"]), 9)
        self.assertEqual(len(u["partial_or_ctor_only_handlers"]), 19)

    def test_config_cross_check(self):
        c = self.doc["cross_checks"]["config_cross_check"]
        self.assertEqual(c["config_cue_scripts"], 100)
        self.assertEqual(c["overlap_script_count"], 95)
        self.assertEqual(c["identical_ref_set_scripts"], 82)
        self.assertEqual(c["differing_ref_set_scripts"], 13)
        self.assertEqual(c["script_corpus_count"], 126)
        self.assertEqual(c["event_scripts_missing_from_config_count"], 31)
        self.assertEqual(c["jaccard_on_overlap"], 0.912184)
        self.assertEqual(c["source"], "data/config/audio_cues.json")
        self.assertEqual(len(c["config_keys_not_event_scripts"]), 5)


@unittest.skipUnless(EXE_PATH.is_file(), "original shipping exe not present in local cache")
class TestExeVerificationTool(unittest.TestCase):
    def test_verify_tool_passes_on_original_exe(self):
        proc = subprocess.run(
            [sys.executable, str(VERIFIER), "--exe", str(EXE_PATH), "--quiet"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=180,
        )
        if proc.returncode == 2:
            self.skipTest(proc.stdout.strip() or "verifier skipped (missing deps)")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_verify_tool_skips_missing_exe(self):
        proc = subprocess.run(
            [sys.executable, str(VERIFIER), "--exe", str(REPO_ROOT / "does-not-exist.exe"), "--quiet"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("SKIP", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
