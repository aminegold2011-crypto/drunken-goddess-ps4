#!/usr/bin/env python3
"""Unit tests for the independent p19 acceptance/parity oracles (agent-43)."""

from __future__ import annotations

import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_P19 = REPO_ROOT / "tools" / "p19"
if str(TOOLS_P19) not in sys.path:
    sys.path.insert(0, str(TOOLS_P19))

import p19_acceptance as A  # noqa: E402
import p19_oracles as O  # noqa: E402


def synthetic_gvas_header() -> bytes:
    header = b"GVAS" + struct.pack("<III", 3, 522, 1018)
    return header + b"\x00" * (O.GVAS_HEADER_LENGTH - len(header))


def small_replay_model() -> dict:
    """Replay model exercising all five event kinds with exact f32 values."""
    return {
        "format": "dg-replay",
        "version": 1,
        "scenario": "unit_flow",
        "config": {
            "fixed_dt": 1.0 / 60.0,
            "max_fixed_steps_per_frame": 8,
            "max_frame_dt": 0.25,
            "stop_on_empty_stack": True,
            "input": {
                "stick_deadzone": 0.25,
                "stick_outer_deadzone": 0.75,
                "stick_as_dpad_threshold": 0.5,
                "trigger_deadzone": 0.125,
                "repeat_delay_frames": 12,
                "repeat_interval_frames": 4,
            },
        },
        "expected_trace_hash": "ab" * 32,
        "frames": [
            {
                "t_ns": 0,
                "real_dt": 1.0 / 60.0,
                "paused": False,
                "events": [
                    {"t_ns": 0, "kind": "keyboard", "bits": 0x40000000},
                    {"t_ns": 0, "kind": "gamepad", "buttons": 3,
                     "lx": 0.5, "ly": -0.25, "rx": 0.0, "ry": 0.0,
                     "lt": 0.0, "rt": 1.0, "connected": True},
                    {"t_ns": 0, "kind": "action_set", "set": "SearchControls"},
                    {"t_ns": 0, "kind": "logical", "action": "Confirm",
                     "set": "GameControls", "held": True, "just_pressed": True,
                     "just_released": False, "repeated": False, "held_frames": 1,
                     "x": 0.5, "y": 0.0, "magnitude": 0.5},
                    {"t_ns": 0, "kind": "core_event", "type": 7, "payload": "0102"},
                ],
            },
            {
                "t_ns": 16666667,
                "real_dt": 0.0,
                "paused": True,
                "events": [],
            },
        ],
    }


def dgrp_offsets(data: bytes, scenario: str, expected_hash: str) -> dict[str, int]:
    """Compute header/body field offsets for a valid DGRP binary."""
    off = 8
    n = struct.unpack_from("<H", data, off)[0]
    assert data[off + 2 : off + 2 + n].decode() == scenario
    off += 2 + n
    fixed_off = off
    off += 20
    stop_off = off
    off += 1 + 16 + 8
    n = struct.unpack_from("<H", data, off)[0]
    assert data[off + 2 : off + 2 + n].decode() == expected_hash
    off += 2 + n
    frame_count, body_size, crc = struct.unpack_from("<III", data, off)
    body_crc_off = off + 8
    body_off = off + 12
    assert body_off + body_size + len(O.DGRP_END) == len(data)
    return {
        "version": 4, "reserved": 6, "fixed_dt": fixed_off, "stop": stop_off,
        "body_crc": body_crc_off, "body": body_off, "body_size": body_size,
        "frame_count": frame_count,
    }


class TestHelpersAndGvas(unittest.TestCase):
    def test_float32_helpers(self) -> None:
        self.assertEqual(O.f32_bits(0.5), 0x3F000000)
        self.assertEqual(O.f32_bits(0.15), 0x3E19999A)
        self.assertEqual(O.WAIT_TIME_F32, 0.5)
        self.assertEqual(O.REPEAT_FREQ_F32_BITS, 0x3E19999A)
        self.assertAlmostEqual(O.REPEAT_FREQ_F32, 0.15000000596046448, places=15)
        self.assertEqual(O.f32(0.1), 0.10000000149011612)

    def test_fstring_round_trip_and_unicode(self) -> None:
        for text in ("", "en", "SaveDataVersion", "日本語"):
            encoded = O.encode_fstring(text)
            decoded, end = O.read_fstring(encoded, 0)
            self.assertEqual(decoded, text)
            self.assertEqual(end, len(encoded))
        # Negative length is UTF-16LE with NUL terminator.
        raw = "en".encode("utf-16-le") + b"\x00\x00"
        utf16 = struct.pack("<i", -3) + raw
        decoded, end = O.read_fstring(utf16, 0)
        self.assertEqual(decoded, "en")
        self.assertEqual(end, len(utf16))
        with self.assertRaises(ValueError):
            O.read_fstring(struct.pack("<i", 4) + b"abcd", 0, "bad")
        with self.assertRaises(ValueError):
            O.read_fstring(b"\x04\x00\x00\x00abc", 0, "truncated")

    def test_gvas_round_trip_scalar_properties(self) -> None:
        header = synthetic_gvas_header()
        data = O.gvas_system_bytes(header, version=3, culture="en-US",
                                   extra_int=("FutureField", 4242))
        parsed = O.parse_gvas(data)
        self.assertEqual(parsed["header"]["file_version"], 3)
        self.assertEqual(
            [[p["name"], p["value"]] for p in parsed["properties"]],
            [["SaveDataVersion", 3], ["CultureName", "en-US"],
             ["FutureField", 4242]],
        )
        self.assertEqual([p["size"] for p in parsed["properties"]], [4, 10, 4])
        self.assertTrue(all(p["tag_byte"] == 0 for p in parsed["properties"]))
        self.assertEqual(O.serialize_gvas(header, parsed["properties"]), data)
        # Explicit wire layout: FString name, FString type, u32 child_count=0,
        # i32 size, u8 tag, payload.
        expected = (
            header
            + O.encode_fstring("SaveDataVersion")
            + O.encode_fstring("IntProperty")
            + struct.pack("<IiB", 0, 4, 0)
            + struct.pack("<i", 3)
            + O.encode_fstring("None")
            + b"\x00\x00\x00\x00"
        )
        single = O.gvas_system_bytes(header, version=3)
        self.assertEqual(single, expected)
        self.assertEqual(O.gvas_property_map(O.parse_gvas(single)),
                         {"SaveDataVersion": 3})

    def test_gvas_float_bool_and_default_header(self) -> None:
        header = synthetic_gvas_header()
        data = O.serialize_gvas(header, [
            ("Flag", "BoolProperty", b"\x01"),
            ("Scale", "FloatProperty", struct.pack("<f", 1.5)),
        ])
        parsed = O.parse_gvas(data)
        self.assertEqual(O.gvas_property_map(parsed), {"Flag": True, "Scale": 1.5})
        self.assertEqual(O.serialize_gvas(header, parsed["properties"]), data)
        # Header-only fixture parses with zero properties and 4-byte trailer.
        empty = header + O.encode_fstring("None") + b"\x00\x00\x00\x00"
        self.assertEqual(O.parse_gvas(empty)["properties"], [])

    def test_gvas_rejects_malformed_streams(self) -> None:
        header = synthetic_gvas_header()
        valid = O.gvas_system_bytes(header, version=3, culture="en")
        bad_cases = [
            b"XXXX" + valid[4:],  # magic
            b"GVAS" + struct.pack("<I", 2) + valid[8:],  # file version
            valid[:-4],  # missing trailer
            valid[:-1] + b"\x01",  # non-zero trailer
            valid + b"\x00",  # trailing garbage
            header,  # truncated property list
        ]
        # Truncated value payload.
        bad_cases.append(valid[: O.GVAS_HEADER_LENGTH + 30])
        # Positive FString without NUL terminator.
        bad_name = struct.pack("<i", 4) + b"Name" + O.encode_fstring("IntProperty")
        bad_name += struct.pack("<IiB", 0, 4, 0) + struct.pack("<i", 1)
        bad_name += O.encode_fstring("None") + b"\x00\x00\x00\x00"
        bad_cases.append(header + bad_name)
        # Negative IntProperty size.
        neg = (O.encode_fstring("X") + O.encode_fstring("IntProperty")
               + struct.pack("<IiB", 0, -4, 0) + O.encode_fstring("None")
               + b"\x00\x00\x00\x00")
        bad_cases.append(header + neg)
        # Scalar TypeTree child_count must be 0.
        child = (O.encode_fstring("X") + O.encode_fstring("IntProperty")
                 + struct.pack("<IiB", 1, 4, 0) + struct.pack("<i", 1)
                 + O.encode_fstring("None") + b"\x00\x00\x00\x00")
        bad_cases.append(header + child)
        # IntProperty payload wrong length.
        wrong = (O.encode_fstring("X") + O.encode_fstring("IntProperty")
                 + struct.pack("<IiB", 0, 2, 0) + b"\x01\x02"
                 + O.encode_fstring("None") + b"\x00\x00\x00\x00")
        bad_cases.append(header + wrong)
        # Short header.
        bad_cases.append(valid[:100])
        for index, data in enumerate(bad_cases):
            with self.subTest(index=index):
                with self.assertRaises(ValueError):
                    O.parse_gvas(data)


class TestIniModel(unittest.TestCase):
    def test_embedded_defaults_and_fixture_bytes(self) -> None:
        self.assertEqual(len(O.DEFAULT_SETTINGS_BYTES), 464)
        self.assertEqual(O.sha256_hex(O.DEFAULT_SETTINGS_BYTES), O.DEFAULT_SETTINGS_SHA256)
        self.assertEqual(O.DEFAULT_SETTINGS_BYTES.count(b"\r\n"), 17)
        self.assertTrue(O.DEFAULT_SETTINGS_BYTES.startswith(
            b"[/Script/Bacchus.BCS_GameUserSettings]\r\n"
        ))
        self.assertEqual(len(O.FIXTURE_SETTINGS_BYTES), 1386)
        self.assertEqual(O.sha256_hex(O.FIXTURE_SETTINGS_BYTES),
                         O.FIXTURE_SETTINGS_SHA256)
        self.assertEqual(O.FIXTURE_SETTINGS_BYTES.count(b"\r\n"), 51)

    def test_fixture_ini_unknown_key_accounting(self) -> None:
        doc = O.parse_ini(O.FIXTURE_SETTINGS_TEXT)
        self.assertEqual(doc.errors, [])
        self.assertEqual(doc.sections, [
            "ScalabilityGroups",
            "/Script/Bacchus.BCS_GameUserSettings",
            "/Script/Engine.GameUserSettings",
            "/Script/Bacchus.BCS_UserSettingsSubsystem",
        ])
        bcs = O.bcs_settings_keys(doc)
        self.assertEqual(len(bcs), 27)
        values = dict(bcs)
        self.assertEqual(values["TextSpeedType"], "EBCS_TextSpeedType_Fast")
        self.assertEqual(values["SoundVolumeMaster"], "80")
        self.assertEqual(values["MoveKeyPreset"], "IJKL")
        self.assertEqual(values["BorderlessRenderResolution"], "(X=1280,Y=720)")
        self.assertEqual(O.bcs_unknown_keys(doc), [
            "bUseVSync", "bUseDynamicResolution", "ResolutionSizeX",
            "ResolutionSizeY", "LastUserConfirmedResolutionSizeX",
            "LastUserConfirmedResolutionSizeY", "FullscreenMode", "Version",
            "FrameRateLimit", "bUseHDRDisplayOutput", "HDRDisplayOutputNits",
        ])
        self.assertEqual(len(O.bcs_unknown_keys(doc)), O.FIXTURE_SETTINGS_UNKNOWN_KEYS)
        self.assertEqual(O.settings_bus_gains(doc), {
            "bus_master": 0.8, "bus_bgm": 0.7, "bus_sfx": 0.6, "bus_voice": 0.9,
        })

    def test_partial_clamped_and_malformed_ini(self) -> None:
        minimal = O.parse_ini(
            "[/Script/Bacchus.BCS_GameUserSettings]\nSoundVolumeMaster=55\n"
        )
        self.assertEqual(O.settings_bus_gains(minimal), {
            "bus_master": 0.55, "bus_bgm": 1.0, "bus_sfx": 1.0, "bus_voice": 1.0,
        })
        empty = O.parse_ini("[/Script/Bacchus.BCS_GameUserSettings]\n")
        self.assertEqual(O.settings_bus_gains(empty), {
            "bus_master": 1.0, "bus_bgm": 1.0, "bus_sfx": 1.0, "bus_voice": 1.0,
        })
        clamped = O.parse_ini(
            "[/Script/Bacchus.BCS_GameUserSettings]\r\n"
            "SoundVolumeMaster=150\r\nSoundVolumeBGM=70\r\n"
            "SoundVolumeSE=-20\r\nSoundVolumeVoice=90\r\n"
        )
        self.assertEqual(O.settings_bus_gains(clamped), {
            "bus_master": 1.0, "bus_bgm": 0.7, "bus_sfx": 0.0, "bus_voice": 0.9,
        })
        corrupt = O.parse_ini(
            "[ScalabilityGroups]\nsg.ResolutionQuality=100\nthis line has no equals sign\n"
        )
        self.assertEqual(len(corrupt.errors), 1)
        self.assertEqual(corrupt.section_map()["ScalabilityGroups"],
                         {"sg.ResolutionQuality": "100"})
        # Scalability/other-section keys are not counted as BCS unknown keys.
        other = O.parse_ini(
            "[ScalabilityGroups]\nsg.ResolutionQuality=75\n"
            "[Other]\nFoo=Bar\n"
            "[/Script/Bacchus.BCS_GameUserSettings]\n"
            "SoundVolumeMaster=80\nbUseVSync=True\n"
        )
        self.assertEqual(O.bcs_unknown_keys(other), ["bUseVSync"])


class TestFloat32Repeat(unittest.TestCase):
    def test_owner_vector_fire_ticks(self) -> None:
        cases = [
            (1.0 / 60.0, 120, [29, 38, 47, 56, 65, 74, 83, 92, 101, 110, 119]),
            (0.02, 120, [24, 32, 39, 47, 55, 62, 70, 77, 85, 92, 100, 107]),
            (0.01, 120, [50, 65, 80, 95, 110]),
            (0.15, 30, [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14]),
        ]
        for dt, ticks, expected_prefix in cases:
            with self.subTest(dt=dt):
                fires = O.repeat_fire_ticks(dt, ticks)
                self.assertEqual(fires[: len(expected_prefix)], expected_prefix)
        self.assertEqual(O.simulate_repeat_ticks(1.0 / 60.0, 30),
                         [(29, 1)])
        self.assertEqual(O.repeat_fire_ticks(1.0 / 60.0, 60), [29, 38, 47, 56])

    def test_script_push_ticks_observed_runtime_values(self) -> None:
        self.assertEqual(O.oracle_script_repeat_pushes(7, 60, 1.0 / 60.0),
                         [7, 36, 45, 54, 63])
        self.assertEqual(O.oracle_script_repeat_pushes(7, 60, 0.02),
                         [7, 31, 39, 46, 54, 62])
        self.assertEqual(O.oracle_script_repeat_pushes(7, 10, 0.15),
                         [7, 10, 11, 12, 13, 14, 15, 16])
        # 60 Hz on a 120-tick hold repeats past one second.
        pushes_100hz = O.oracle_script_repeat_pushes(7, 120, 0.01)
        self.assertEqual(pushes_100hz[:6], [7, 57, 72, 87, 102, 117])
        self.assertEqual(pushes_100hz[-1], 7 + 110)

    def test_oracle_state_reset_and_f32_accumulation(self) -> None:
        oracle = O.Float32RepeatOracle()
        # 30 increments of f32(1/60) reach 0.5 on the 30th tick (index 29).
        fired = [oracle.tick(1.0 / 60.0) for _ in range(29)]
        self.assertFalse(any(fired))
        self.assertEqual(oracle.state, 1)
        self.assertTrue(oracle.tick(1.0 / 60.0))
        self.assertEqual(oracle.state, 2)
        # f32 accumulation crosses 0.5f with a tiny remainder after subtracting
        # the 0.5f wait once; the state transitions to repeat.
        self.assertGreaterEqual(oracle.timer, 0.0)
        self.assertLess(oracle.timer, 1e-4)
        oracle.reset()
        self.assertEqual((oracle.state, oracle.timer), (1, 0.0))
        # dt=0.15: wait fires at 4th held tick, then every tick as remainder
        # carries (0.15*4-0.5=0.1; +0.15=0.25 -> fire -> 0.1).
        oracle = O.Float32RepeatOracle()
        self.assertEqual([oracle.tick(0.15) for _ in range(6)],
                         [False, False, False, True, True, True])


class TestTraceAndWav(unittest.TestCase):
    def test_trace_parser_and_replay_digest(self) -> None:
        trace_text = (
            "dg_runtime_trace_v1\n"
            "config ticks=2 dt=0.016666667 backend=software script_frames=1\n"
            "tick=000001 state=title input=- pushes=0 audio_frames=800 audio_nz=0\n"
            "tick=000002 state=gameplay input=Enter pushes=1 audio_frames=800 audio_nz=1\n"
            "summary_save kind=disk loads=1 saves=2 settings_found=0 "
            "last_detail=bcs:SystemData.sav version=3 culture=en\n"
            "summary_audio blocks=2 nonzero_blocks=1 frames=1600 "
            "peak=0.2400 last_cue=se/CancelSelected last_status=Ok bus_master=0.8000\n"
            "assets status=none\n"
        )
        trace = O.parse_trace_text(trace_text)
        self.assertEqual(trace["magic"], O.TRACE_MAGIC)
        self.assertEqual(trace["config"]["ticks"], "2")
        self.assertEqual(len(trace["ticks"]), 2)
        self.assertEqual(trace["summary_save"]["kind"], "disk")
        self.assertEqual(trace["summary_save"]["last_detail"],
                         "bcs:SystemData.sav version=3 culture=en")
        self.assertEqual(trace["summary_audio"]["last_status"], "Ok")
        self.assertEqual(O.audio_nonzero_tick_numbers(trace), [2])
        self.assertEqual(O.trace_audio_frames(trace), [800, 800])
        digest = O.sha256_nonconfig_trace(trace_text)
        kept = [line for line in trace_text.splitlines()
                if not line.startswith("config ")]
        self.assertEqual(digest, hashlib.sha256(
            ("\n".join(kept) + "\n").encode("utf-8")).hexdigest())
        changed_config = trace_text.replace("ticks=2", "ticks=999")
        self.assertEqual(O.sha256_nonconfig_trace(changed_config), digest)
        changed_tick = trace_text.replace("tick=000002", "tick=000003")
        self.assertNotEqual(O.sha256_nonconfig_trace(changed_tick), digest)
        out = O.parse_stdout_fields(
            "dg_runtime: ticks_run=30 final_state=gameplay replay=recorded\n"
        )
        self.assertEqual(out, {"ticks_run": "30", "final_state": "gameplay",
                               "replay": "recorded"})

    def test_wav_builder_and_parser_oracle(self) -> None:
        data = O.build_pcm16_tone_wav(440.0, 0.5, 4800)
        self.assertEqual(len(data), 44 + 4800 * 2 * 2)
        self.assertEqual(data[:4], b"RIFF")
        self.assertEqual(data[8:12], b"WAVE")
        parsed = O.parse_pcm16_wav(data)
        self.assertEqual(parsed["fmt"], {
            "format": 1, "channels": 2, "sample_rate": 48000,
            "byte_rate": 192000, "block_align": 4, "bits": 16,
        })
        self.assertEqual(parsed["frames"], 4800)
        self.assertEqual(parsed["samples"], 9600)
        self.assertEqual(parsed["peak_sample"], 16384)
        self.assertEqual(parsed["peak_amplitude"], 0.5)
        self.assertEqual(len(parsed["pcm_sha256"]), 64)
        # Deterministic PCM payload; different frequency changes hash.
        other = O.parse_pcm16_wav(O.build_pcm16_tone_wav(660.0, 0.5, 4800))
        self.assertNotEqual(other["pcm_sha256"], parsed["pcm_sha256"])
        silent = O.parse_pcm16_wav(O.build_pcm16_tone_wav(440.0, 0.0, 4800))
        self.assertEqual(silent["peak_sample"], 0)
        self.assertEqual(silent["peak_amplitude"], 0.0)
        self.assertEqual(O.expected_peak_output(0.5, 0.8, 0.6), 0.24)
        self.assertEqual(f"{O.expected_peak_output(0.5, 0.5, 0.5):.4f}", "0.1250")
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "se" / "ClickButton.wav"
            meta = O.write_pcm16_tone(path, 440.0)
            self.assertEqual(meta["bytes"], 19244)
            self.assertEqual(O.parse_pcm16_wav(path.read_bytes())["peak_sample"], 16384)
        for bad in (b"", b"not a wav file", data[:20], data[:44]):
            with self.subTest(bad_len=len(bad)):
                with self.assertRaises(ValueError):
                    O.parse_pcm16_wav(bad)
        bad_size = bytearray(data)
        struct.pack_into("<I", bad_size, 4, len(data))
        with self.assertRaises(ValueError):
            O.parse_pcm16_wav(bytes(bad_size))


class TestDgrpCodecAndFlowModel(unittest.TestCase):
    def test_binary_and_json_round_trip_all_event_kinds(self) -> None:
        model = small_replay_model()
        binary = O.encode_dgrp_binary(model)
        self.assertEqual(binary[:4], O.DGRP_MAGIC)
        self.assertTrue(binary.endswith(O.DGRP_END))
        parsed_bin = O.parse_dgrp_binary(binary)
        self.assertEqual(parsed_bin, model)
        self.assertEqual(O.encode_dgrp_binary(parsed_bin), binary)
        text = O.encode_replay_json(model)
        self.assertTrue(text.isascii())
        self.assertTrue(text.endswith("\n"))
        self.assertEqual(list(json.loads(text).keys()), O.DGRP_JSON_ROOT_KEYS)
        self.assertIn('"fixed_dt":0.016666666666666666', text)
        self.assertIn('"real_dt":0.016666666666666666', text)
        parsed_json = O.parse_dgrp_json(text)
        self.assertEqual(parsed_json, model)
        self.assertEqual(O.encode_dgrp_binary(parsed_json), binary)
        self.assertEqual(O.encode_replay_json(parsed_bin), text)
        # JSON array round-trip through parse/encode canonical bytes.
        model2 = small_replay_model()
        model2["config"]["input"]["stick_deadzone"] = 0.2
        model2["config"]["input"]["stick_outer_deadzone"] = 0.95
        model2["config"]["input"]["stick_as_dpad_threshold"] = 0.5
        model2["config"]["input"]["trigger_deadzone"] = 0.1
        text2 = O.encode_replay_json(model2)
        self.assertIn('"stick_deadzone":0.200000003', text2)
        self.assertIn('"stick_outer_deadzone":0.949999988', text2)
        self.assertIn('"trigger_deadzone":0.100000001', text2)
        self.assertIn('"magnitude":0.5', text2)
        # JSON decimal f32 values re-encode to the same binary bits as the
        # exact binary32 model values.
        self.assertEqual(O.encode_dgrp_binary(O.parse_dgrp_json(text2)),
                         O.encode_dgrp_binary(model2))

    def test_load_replay_sniffs_binary_and_json(self) -> None:
        model = small_replay_model()
        with tempfile.TemporaryDirectory() as td:
            binary = Path(td) / "r.dgrp"
            binary.write_bytes(O.encode_dgrp_binary(model))
            text_file = Path(td) / "r.json"
            text_file.write_text(O.encode_replay_json(model), encoding="utf-8")
            self.assertEqual(O.load_replay(binary), model)
            self.assertEqual(O.load_replay(text_file), model)

    def test_binary_parser_rejects_mutations(self) -> None:
        model = small_replay_model()
        binary = O.encode_dgrp_binary(model)
        offsets = dgrp_offsets(binary, model["scenario"], model["expected_trace_hash"])
        cases: list[tuple[str, bytes]] = []
        cases.append(("bad_magic", b"XXXX" + binary[4:]))
        m = bytearray(binary); struct.pack_into("<H", m, 4, 2)
        cases.append(("version", bytes(m)))
        m = bytearray(binary); struct.pack_into("<H", m, 6, 1)
        cases.append(("reserved", bytes(m)))
        m = bytearray(binary); m[offsets["stop"]] = 2
        cases.append(("stop_flag", bytes(m)))
        cases.append(("truncated", binary[: len(binary) // 2]))
        cases.append(("bad_end", binary[:-1] + b"A"))
        cases.append(("trailing", binary + b"JUNK"))
        m = bytearray(binary); m[offsets["body"] + 5] ^= 0x55
        cases.append(("bad_crc", bytes(m)))
        body = offsets["body"]
        size = offsets["body_size"]
        m = bytearray(binary)
        struct.pack_into("<H", m, body + 16, 2)  # frame flags bit 1 set
        struct.pack_into("<I", m, offsets["body_crc"],
                         zlib.crc32(bytes(m[body : body + size])) & 0xFFFFFFFF)
        cases.append(("frame_flags", bytes(m)))
        m = bytearray(binary)
        m[body + 19 + 8] = 99  # first event kind byte
        struct.pack_into("<I", m, offsets["body_crc"],
                         zlib.crc32(bytes(m[body : body + size])) & 0xFFFFFFFF)
        cases.append(("event_kind", bytes(m)))
        # Frame 0 carries 5 events; corrupt event_count/body mismatch with
        # valid CRC to hit leftover body bytes.
        m = bytearray(binary)
        struct.pack_into("<H", m, body + 18, 4)  # claim 4 events, 1 leftover
        struct.pack_into("<I", m, offsets["body_crc"],
                         zlib.crc32(bytes(m[body : body + size])) & 0xFFFFFFFF)
        cases.append(("leftover_body", bytes(m)))
        for name, data in cases:
            with self.subTest(case=name):
                with self.assertRaises(ValueError):
                    O.parse_dgrp_binary(data)

    def test_json_parser_rejects_malformed_and_validation_errors(self) -> None:
        model = small_replay_model()
        text = O.encode_replay_json(model)
        hash_hex = model["expected_trace_hash"]
        bad_texts = [
            "",
            "{",
            text[:-1] + " {}",
            text.replace('"version":1', '"version":1,"version":1', 1),
            text.replace('"format":"dg-replay"', '"format":"dg-replay","extra":1', 1),
            text.replace('"version":1', '"version":2', 1),
            text.replace('"kind":"core_event","type":7',
                          '"kind":"core_event","type":0', 1),
            text.replace('"scenario":"unit_flow"', '"scenario":"bad scenario"', 1),
            text.replace(hash_hex, "xyz", 1),
        ]
        for index, bad in enumerate(bad_texts):
            with self.subTest(index=index):
                with self.assertRaises(O.ReplayFormatError):
                    O.parse_dgrp_json(bad)
        # Missing root/config/frame/event keys.
        for mutation in (
            lambda d: d.pop("frames"),
            lambda d: d["config"].pop("input"),
            lambda d: d["config"]["input"].pop("repeat_delay_frames"),
            lambda d: d["frames"][0].pop("paused"),
            lambda d: d["frames"][0]["events"][4].pop("payload"),
        ):
            with self.subTest(mutation=mutation):
                root = json.loads(text)
                mutation(root)
                with self.assertRaises(O.ReplayFormatError):
                    O.parse_dgrp_json(json.dumps(root))
        # Model validation rejects out-of-contract values before encoding.
        for mutate in (
            lambda m: m["config"].__setitem__("fixed_dt", 0.0),
            lambda m: m["config"].__setitem__("max_fixed_steps_per_frame", 0),
            lambda m: m["config"]["input"].__setitem__("stick_deadzone", 1.5),
            lambda m: m.__setitem__("expected_trace_hash", "AB" * 32),
            lambda m: m.__setitem__("scenario", "bad scenario"),
            lambda m: m["frames"][0]["events"][0].__setitem__("bits", 1 << 40),
            lambda m: m["frames"][0]["events"][3].__setitem__("held_frames", 2_000_000_000),
            lambda m: m["frames"][0]["events"][4].__setitem__("payload", "00" * 33),
        ):
            with self.subTest(mutate=mutate):
                bad = small_replay_model()
                mutate(bad)
                with self.assertRaises(O.ReplayFormatError):
                    O.encode_dgrp_binary(bad)

    def test_expected_flow_model_hashes_match_observed_runtime(self) -> None:
        model = A.expected_flow_model()
        binary = O.encode_dgrp_binary(model)
        text = O.encode_replay_json(model).encode("ascii")
        self.assertEqual(O.sha256_hex(binary), A.FLOW_BINARY_SHA256)
        self.assertEqual(len(text), 9028)
        self.assertEqual(O.sha256_hex(text),
                         "0985b6478334f1b1c25dd3a607fe6f1a2889ad4a277af18491f36ba26e987afb")
        self.assertEqual(model["expected_trace_hash"], A.FLOW_TRACE_HASH)
        self.assertEqual(len(model["frames"]), 30)
        self.assertEqual(sum(len(f["events"]) for f in model["frames"]), 48)
        kinds = [e["kind"] for f in model["frames"] for e in f["events"]]
        self.assertEqual(kinds.count("keyboard"), 20)
        self.assertEqual(kinds.count("logical"), 28)
        self.assertEqual(O.parse_dgrp_binary(binary), model)
        self.assertEqual(O.encode_dgrp_binary(O.parse_dgrp_json(text)), binary)


class TestOptionalRuntimeEndToEnd(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("P19_RUNTIME"),
                         "set P19_RUNTIME to a built dg_runtime.exe for CLI smoke")
    def test_acceptance_smoke_against_runtime(self) -> None:
        runtime = Path(os.environ["P19_RUNTIME"])
        repo = Path(os.environ.get("P19_REPO", str(REPO_ROOT)))
        fixture = repo / "src" / "save" / "tests" / "fixtures" / "bcs_system_default.sav"
        if not runtime.is_file() or not fixture.is_file():
            self.skipTest("runtime or recovered BCS fixture not available")
        scope = os.environ.get("P19_SCOPE", "self_test,input")
        with tempfile.TemporaryDirectory(prefix="p19_unittest_") as td:
            cmd = [
                sys.executable, str(TOOLS_P19 / "p19_acceptance.py"),
                "--runtime", str(runtime), "--repo", str(repo),
                "--work-dir", td, "--scope", scope,
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            self.assertEqual(proc.returncode, 0,
                             msg=proc.stdout[-2000:] + proc.stderr[-2000:])
            self.assertIn("p19 acceptance: total=", proc.stdout)


if __name__ == "__main__":
    unittest.main()

