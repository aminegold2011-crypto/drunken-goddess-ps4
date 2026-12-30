#!/usr/bin/env python3
"""Independent pure-Python oracles for the p19 acceptance/parity harness.

This module does not import, link, or execute any code from the host runtime
under test.  It independently models the externally documented contracts of
the recovered formats so ``p19_acceptance.py`` can compare the runtime's real
output against an independent implementation:

* UE 5.8 BCS save GVAS stream (property parser + deterministic writer)
* BCS GameUserSettings.ini layout, known/unknown key accounting and bus gains
* recovered UINavPCComponent float32 repeat timer (0.5 s wait / 0.15 s repeat)
* input-script hold/repeat push timeline
* canonical runtime trace parser and replay digest (config line excluded)
* DGRP v1 binary and JSON replay codecs (strict parser + binary encoder)
* 48 kHz stereo PCM16 WAV fixture builder + RIFF/PCM oracle
* small JSON canonicalisation / CLI capture helpers

Python 3 standard library only.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import struct
import zlib
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

SCHEMA = "dgps4.p19_acceptance/v1"

# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------


def f32(value: float) -> float:
    """Round a Python float to the nearest IEEE-754 binary32 value."""
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def f32_bits(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", float(value)))[0]


def sha256_hex(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _need(data: bytes, offset: int, size: int, what: str) -> None:
    if offset < 0 or size < 0 or offset + size > len(data):
        raise ValueError(
            f"truncated {what}: need {size} bytes at offset {offset}, have {len(data)}"
        )


# ---------------------------------------------------------------------------
# UE 5.8 GVAS property stream (save game SystemData.sav)
# ---------------------------------------------------------------------------

GVAS_HEADER_LENGTH = 1756  # verified against recovered BCS fixtures; see report
GVAS_TRAILER = b"\x00\x00\x00\x00"


def read_fstring(data: bytes, offset: int, what: str = "FString") -> tuple[str, int]:
    """Read an Unreal FString (i32 length; >0 = ASCII/UTF-8+NUL, <0 = UTF-16LE)."""
    _need(data, offset, 4, what + " length")
    (length,) = struct.unpack_from("<i", data, offset)
    offset += 4
    if length == 0:
        return "", offset
    if length > 0:
        _need(data, offset, length, what + " data")
        raw = data[offset : offset + length]
        offset += length
        if raw[-1:] != b"\x00":
            raise ValueError(f"{what}: positive FString is not NUL terminated")
        return raw[:-1].decode("utf-8"), offset
    units = -length
    _need(data, offset, units * 2, what + " data")
    raw = data[offset : offset + units * 2]
    offset += units * 2
    if raw[-2:] != b"\x00\x00":
        raise ValueError(f"{what}: negative FString is not NUL terminated")
    return raw[:-2].decode("utf-16-le"), offset


def encode_fstring(text: str) -> bytes:
    raw = text.encode("utf-8") + b"\x00"
    if len(raw) > 0x7FFFFFFF:
        raise ValueError("FString too long")
    return struct.pack("<i", len(raw)) + raw


def _parse_gvas_header(data: bytes, header_len: int) -> dict[str, Any]:
    _need(data, 0, header_len, "GVAS header")
    if data[:4] != b"GVAS":
        raise ValueError("GVAS: bad magic (expected 'GVAS')")
    file_version, ue4_version, ue5_version = struct.unpack_from("<III", data, 4)
    if file_version != 3:
        raise ValueError(f"GVAS: unsupported save file version {file_version}")
    return {
        "header_len": header_len,
        "file_version": file_version,
        "ue4_version": ue4_version,
        "ue5_version": ue5_version,
    }


def _decode_property_value(type_name: str, raw: bytes) -> Any:
    if type_name == "IntProperty":
        if len(raw) != 4:
            raise ValueError(f"IntProperty payload must be 4 bytes, got {len(raw)}")
        return struct.unpack("<i", raw)[0]
    if type_name == "StrProperty":
        value, end = read_fstring(raw, 0, "StrProperty value")
        if end != len(raw):
            raise ValueError("StrProperty value has trailing bytes")
        return value
    if type_name == "BoolProperty":
        if len(raw) not in (0, 1):
            raise ValueError("BoolProperty payload must be 0 or 1 bytes")
        return bool(raw[0]) if raw else False
    if type_name == "FloatProperty":
        if len(raw) != 4:
            raise ValueError("FloatProperty payload must be 4 bytes")
        return struct.unpack("<f", raw)[0]
    return raw


def parse_gvas(data: bytes, header_len: int = GVAS_HEADER_LENGTH) -> dict[str, Any]:
    """Parse a BCS scalar-property GVAS save stream.

    The stream is: recovered 1756-byte GVAS header, property list terminated
    by a ``None`` FString, and a 4-byte zero trailer.  Any unparsed property
    bytes or trailing garbage raise ``ValueError`` so the oracle is strict.
    """
    header = _parse_gvas_header(data, header_len)
    offset = header_len
    props: list[dict[str, Any]] = []
    while True:
        name, offset = read_fstring(data, offset, "property name")
        if name == "None":
            break
        if not name:
            raise ValueError("GVAS: empty property name before terminator")
        type_name, offset = read_fstring(data, offset, f"{name} type")
        if not type_name:
            raise ValueError(f"GVAS: empty type for property {name}")
        _need(data, offset, 9, f"{name} property header")
        # Scalar TypeTree node: u32 child_count (0), i32 size, u8 tag byte.
        child_count, size, tag_byte = struct.unpack_from("<IiB", data, offset)
        offset += 9
        if child_count != 0:
            raise ValueError(f"GVAS: scalar property {name} has {child_count} type-tree children")
        if size < 0:
            raise ValueError(f"GVAS: negative property size for {name}")
        _need(data, offset, size, f"{name} value")
        raw = data[offset : offset + size]
        offset += size
        props.append(
            {
                "name": name,
                "type": type_name,
                "size": size,
                "child_count": child_count,
                "tag_byte": tag_byte,
                "raw": raw,
                "value": _decode_property_value(type_name, raw),
            }
        )
    _need(data, offset, 4, "GVAS trailer")
    trailer = data[offset : offset + 4]
    if trailer != GVAS_TRAILER:
        raise ValueError(f"GVAS: expected 4 zero trailer bytes, got {trailer.hex()}")
    offset += 4
    if offset != len(data):
        raise ValueError(f"GVAS: {len(data) - offset} trailing bytes after trailer")
    return {"header": header, "properties": props, "bytes": len(data)}


def serialize_gvas(
    header: bytes,
    properties: Sequence[Mapping[str, Any] | tuple[str, str, bytes]],
) -> bytes:
    """Encode a BCS scalar GVAS stream (scalar TypeTree child_count=0, tag=0)."""
    _parse_gvas_header(header, len(header))
    body = bytearray()
    for prop in properties:
        if isinstance(prop, Mapping):
            name = prop["name"]
            type_name = prop["type"]
            if "raw" in prop:
                raw = bytes(prop["raw"])
            else:
                value = prop["value"]
                if type_name == "IntProperty":
                    raw = struct.pack("<i", int(value))
                elif type_name == "StrProperty":
                    raw = encode_fstring(str(value))
                elif type_name == "BoolProperty":
                    raw = b"\x01" if value else b""
                elif type_name == "FloatProperty":
                    raw = struct.pack("<f", float(value))
                else:
                    raise ValueError(f"unsupported property type {type_name}")
        else:
            name, type_name, raw = prop
            raw = bytes(raw)
        body += encode_fstring(name)
        body += encode_fstring(type_name)
        body += struct.pack("<IiB", 0, len(raw), 0)
        body += raw
    return bytes(header) + bytes(body) + encode_fstring("None") + GVAS_TRAILER


def gvas_system_bytes(
    header: bytes,
    version: int | None = None,
    culture: str | None = None,
    extra_int: tuple[str, int] | None = None,
) -> bytes:
    props: list[tuple[str, str, bytes]] = []
    if version is not None:
        props.append(("SaveDataVersion", "IntProperty", struct.pack("<i", version)))
    if culture is not None:
        props.append(("CultureName", "StrProperty", encode_fstring(culture)))
    if extra_int is not None:
        props.append(
            (extra_int[0], "IntProperty", struct.pack("<i", extra_int[1]))
        )
    return serialize_gvas(header, props)


def gvas_property_map(parsed: Mapping[str, Any]) -> dict[str, Any]:
    return {p["name"]: p["value"] for p in parsed["properties"]}


# ---------------------------------------------------------------------------
# BCS GameUserSettings.ini model
# ---------------------------------------------------------------------------

BCS_SETTINGS_SECTION = "/Script/Bacchus.BCS_GameUserSettings"

# Known keys from docs/gameplay/save_format_host.md and the recovered BCS
# settings layout; keys in the BCS section outside this set are counted as
# unknown by summary_save.settings_unknown.
BCS_KNOWN_KEYS = frozenset(
    {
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
        "DialogueTextSpeedScale",
        "bDialogueIgnoreUserTextSpeed",
        "bBacchusDefaultsApplied",
        "bMoveKeyPresetInitialized",
    }
)

DEFAULT_SETTINGS_LINES = [
    "[/Script/Bacchus.BCS_GameUserSettings]",
    "TextSpeedType=EBCS_TextSpeedType_Normal",
    "SoundVolumeMaster=100",
    "SoundVolumeBGM=100",
    "SoundVolumeSE=100",
    "SoundVolumeVoice=100",
    "LookSensitivityMouse=3",
    "LookSensitivityGamepad=3",
    "bSpecialScreenEffect=True",
    "SearchFieldOfView=80",
    "SearchMoveSpeedPercent=100",
    "bInvertLookYMouse=False",
    "bInvertLookYGamepad=False",
    "MoveKeyPreset=WASD",
    "BorderlessRenderResolution=(X=0,Y=0)",
    "bBacchusDefaultsApplied=True",
    "bMoveKeyPresetInitialized=True",
]
DEFAULT_SETTINGS_BYTES = ("\r\n".join(DEFAULT_SETTINGS_LINES) + "\r\n").encode("ascii")
DEFAULT_SETTINGS_SHA256 = (
    "e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83"
)

# Recovered host test fixture layout (51 lines, 1386 bytes).  Synthetic
# non-default values used to verify INI loading and bus gain propagation.
FIXTURE_SETTINGS_TEXT = """;METADATA=(Diff=true, UseCommands=true)
; Synthetic fixture: same section/key layout as the original game's
; GameUserSettings.ini, with non-default values for host round-trip tests.
[ScalabilityGroups]
sg.ResolutionQuality=75
sg.ViewDistanceQuality=2
sg.AntiAliasingQuality=2
sg.ShadowQuality=2
sg.GlobalIlluminationQuality=2
sg.ReflectionQuality=2
sg.PostProcessQuality=2
sg.TextureQuality=2
sg.EffectsQuality=3
sg.FoliageQuality=2
sg.ShadingQuality=2
sg.LandscapeQuality=2

[/Script/Bacchus.BCS_GameUserSettings]
TextSpeedType=EBCS_TextSpeedType_Fast
SoundVolumeMaster=80
SoundVolumeBGM=70
SoundVolumeSE=60
SoundVolumeVoice=90
LookSensitivityMouse=4
LookSensitivityGamepad=5
bSpecialScreenEffect=False
SearchFieldOfView=95
SearchMoveSpeedPercent=120
bInvertLookYMouse=True
bInvertLookYGamepad=True
MoveKeyPreset=IJKL
BorderlessRenderResolution=(X=1280,Y=720)
bBacchusDefaultsApplied=True
bMoveKeyPresetInitialized=True
bUseVSync=True
bUseDynamicResolution=False
ResolutionSizeX=1280
ResolutionSizeY=720
LastUserConfirmedResolutionSizeX=1280
LastUserConfirmedResolutionSizeY=720
FullscreenMode=1
Version=5
FrameRateLimit=60.000000
bUseHDRDisplayOutput=False
HDRDisplayOutputNits=1000

[/Script/Engine.GameUserSettings]
bUseDesiredScreenHeight=False

[/Script/Bacchus.BCS_UserSettingsSubsystem]
LastWindowTitle=Drunken Goddess Reflux
"""
FIXTURE_SETTINGS_BYTES = FIXTURE_SETTINGS_TEXT.replace("\n", "\r\n").encode("ascii")
FIXTURE_SETTINGS_SHA256 = (
    "f0170b0810659efe1bb413205aac73003c869b82082a9c5c92931a77103215ce"
)
FIXTURE_SETTINGS_UNKNOWN_KEYS = 11


@dataclass
class IniDocument:
    sections: list[str] = field(default_factory=list)
    values: list[tuple[str, str, str]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def section_map(self) -> dict[str, dict[str, str]]:
        out: dict[str, dict[str, str]] = {}
        for section, key, value in self.values:
            out.setdefault(section, {})[key] = value
        return out


def parse_ini(text: str) -> IniDocument:
    """Parse an Unreal-style INI, recording malformed lines as errors."""
    doc = IniDocument()
    current = ""
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(";") or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            if current not in doc.sections:
                doc.sections.append(current)
            continue
        if "=" not in line:
            doc.errors.append(f"line {lineno}: missing '='")
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            doc.errors.append(f"line {lineno}: empty key")
            continue
        doc.values.append((current, key, value.strip()))
    return doc


def bcs_settings_keys(doc: IniDocument) -> list[tuple[str, str]]:
    return [(k, v) for s, k, v in doc.values if s == BCS_SETTINGS_SECTION]


def bcs_unknown_keys(doc: IniDocument) -> list[str]:
    return [k for k, _ in bcs_settings_keys(doc) if k not in BCS_KNOWN_KEYS]


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def settings_bus_gains(doc: IniDocument) -> dict[str, float]:
    """Expected linear bus gains from BCS INI scalar volume percentages."""
    lookup = {"SoundVolumeMaster": 100.0,
              "SoundVolumeBGM": 100.0,
              "SoundVolumeSE": 100.0,
              "SoundVolumeVoice": 100.0}
    for key, value in bcs_settings_keys(doc):
        if key in lookup:
            try:
                lookup[key] = float(value)
            except ValueError:
                pass
    return {
        "bus_master": round(clamp01(lookup["SoundVolumeMaster"] / 100.0), 4),
        "bus_bgm": round(clamp01(lookup["SoundVolumeBGM"] / 100.0), 4),
        "bus_sfx": round(clamp01(lookup["SoundVolumeSE"] / 100.0), 4),
        "bus_voice": round(clamp01(lookup["SoundVolumeVoice"] / 100.0), 4),
    }


# ---------------------------------------------------------------------------
# Recovered UINavPCComponent float32 repeat timer
# ---------------------------------------------------------------------------

WAIT_TIME_F32_BITS = 0x3F000000  # InputHeldWaitTime = 0.5f
REPEAT_FREQ_F32_BITS = 0x3E19999A  # NavigationChainFrequency = 0.15f
WAIT_TIME_F32 = struct.unpack("<f", struct.pack("<I", WAIT_TIME_F32_BITS))[0]
REPEAT_FREQ_F32 = struct.unpack("<f", struct.pack("<I", REPEAT_FREQ_F32_BITS))[0]


class Float32RepeatOracle:
    """Independent model of the recovered UINavPCComponent hold chain timer.

    state 1 (initial wait): each held tick adds dt in f32; when timer >= 0.5f
    the tick fires, 0.5f is subtracted once in f32, and state becomes 2.
    state 2 (repeat): each held tick adds dt in f32; when timer >= 0.15f the
    tick fires and 0.15f is subtracted once in f32.  Releasing the key resets
    state to 1 and timer to 0.0f.
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.state = 1
        self.timer = f32(0.0)

    def tick(self, dt: float) -> bool:
        dt32 = f32(dt)
        self.timer = f32(self.timer + dt32)
        if self.state == 1:
            if self.timer >= WAIT_TIME_F32:
                self.timer = f32(self.timer - WAIT_TIME_F32)
                self.state = 2
                return True
            return False
        if self.timer >= REPEAT_FREQ_F32:
            self.timer = f32(self.timer - REPEAT_FREQ_F32)
            return True
        return False


def simulate_repeat_ticks(
    dt: float, ticks: int
) -> list[tuple[int, int]]:
    """Return ``(zero_based_tick, phase)`` fires for a continuously held key."""
    oracle = Float32RepeatOracle()
    fires: list[tuple[int, int]] = []
    for tick in range(ticks):
        phase = oracle.state
        if oracle.tick(dt):
            fires.append((tick, phase))
    return fires


def repeat_fire_ticks(dt: float, ticks: int) -> list[int]:
    return [tick for tick, _ in simulate_repeat_ticks(dt, ticks)]


def oracle_script_repeat_pushes(
    hold_start_tick_1based: int, hold_ticks: int, dt: float
) -> list[int]:
    """Push ticks (1-based trace ticks) for ``idle 4 / press menu / hold down``.

    The first held tick is the press tick itself (counts one dt and emits the
    just-pressed push); subsequent pushes come from the repeat oracle.  The
    trace uses 1-based tick numbers, matching ``idle 4`` (ticks 1-4),
    ``press menu`` (press tick 5, idle tick 6), then ``hold down`` at tick 7.
    """
    oracle = Float32RepeatOracle()
    pushes = [hold_start_tick_1based]
    for i in range(hold_ticks):
        if oracle.tick(dt):
            pushes.append(hold_start_tick_1based + i)
    return pushes


def repeat_pushes_from_trace(
    ticks: Sequence[Mapping[str, Any]], key_name: str
) -> tuple[list[int], list[int]]:
    """Extract held trace ticks and 1-based push ticks for ``key_name``."""
    held: list[int] = []
    pushes: list[int] = []
    for row in ticks:
        if row.get("input") != key_name:
            continue
        tick = int(row["tick"])
        held.append(tick)
        if int(row.get("pushes", "0")) > 0:
            pushes.append(tick)
    return held, pushes


# ---------------------------------------------------------------------------
# Canonical runtime trace + CLI stdout parsing
# ---------------------------------------------------------------------------

TRACE_MAGIC = "dg_runtime_trace_v1"


def parse_kv_tokens(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for token in text.split():
        if "=" in token:
            key, value = token.split("=", 1)
            out[key] = value
    return out


def parse_summary_save_line(line: str) -> dict[str, str]:
    """Parse ``summary_save ... last_detail=<free text with spaces>``."""
    body = line[len("summary_save ") :] if line.startswith("summary_save ") else line
    if " last_detail=" in body:
        head, detail = body.split(" last_detail=", 1)
        out = parse_kv_tokens(head)
        out["last_detail"] = detail
        return out
    if body.startswith("last_detail="):
        return {"last_detail": body[len("last_detail=") :]}
    if "last_detail=" in body:
        head, detail = body.split("last_detail=", 1)
        out = parse_kv_tokens(head)
        out["last_detail"] = detail
        return out
    return parse_kv_tokens(body)


def parse_trace_text(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    result: dict[str, Any] = {
        "lines": lines,
        "magic": lines[0] if lines else "",
        "config": {},
        "ticks": [],
        "boot": [],
        "summary": {},
        "summary_save": {},
        "summary_audio": {},
        "other": [],
    }
    for line in lines[1:]:
        if line.startswith("config "):
            result["config"] = parse_kv_tokens(line[len("config ") :])
        elif line.startswith("tick="):
            result["ticks"].append(parse_kv_tokens(line))
        elif line.startswith("boot "):
            result["boot"].append(parse_kv_tokens(line[len("boot ") :]))
        elif line.startswith("summary_save "):
            result["summary_save"] = parse_summary_save_line(line)
        elif line.startswith("summary_audio "):
            result["summary_audio"] = parse_kv_tokens(line[len("summary_audio ") :])
        elif line.startswith("summary "):
            result["summary"] = parse_kv_tokens(line[len("summary ") :])
        elif line != "assets status=none":
            result["other"].append(line)
    return result


def sha256_nonconfig_trace(text: str) -> str:
    """Replay trace digest: all canonical lines except the config line."""
    kept = [line for line in text.splitlines() if not line.startswith("config ")]
    return sha256_hex(("\n".join(kept) + "\n").encode("utf-8"))


def parse_stdout_fields(stdout: str) -> dict[str, str]:
    """Parse ``dg_runtime: key=value ...`` stdout summary lines."""
    out: dict[str, str] = {}
    for line in stdout.splitlines():
        line = line.strip()
        if line.startswith("dg_runtime:"):
            line = line[len("dg_runtime:") :].strip()
        out.update(parse_kv_tokens(line))
    return out


def audio_nonzero_tick_numbers(trace: Mapping[str, Any]) -> list[int]:
    return [int(row["tick"]) for row in trace["ticks"] if row.get("audio_nz") == "1"]


def trace_audio_frames(trace: Mapping[str, Any]) -> list[int]:
    return [int(row.get("audio_frames", "-1")) for row in trace["ticks"]]


# ---------------------------------------------------------------------------
# Deterministic 48 kHz stereo PCM16 WAV fixture builder + RIFF oracle
# ---------------------------------------------------------------------------

WAV_SAMPLE_RATE = 48000
WAV_CHANNELS = 2
WAV_FRAMES_100MS = 4800  # 6 runtime ticks at 800 frames/tick
PEAK_AMPLITUDE = 0.5
PEAK_SAMPLE = 16384  # round(0.5 * 32767 * sin(pi/2))


def build_pcm16_tone_wav(
    frequency_hz: float,
    amplitude: float = PEAK_AMPLITUDE,
    frames: int = WAV_FRAMES_100MS,
    sample_rate: int = WAV_SAMPLE_RATE,
    channels: int = WAV_CHANNELS,
) -> bytes:
    """Build a deterministic RIFF/WAVE stereo PCM16 sine fixture."""
    if channels != 2:
        raise ValueError("tone fixture builder is stereo only")
    samples = bytearray()
    scale = amplitude * 32767.0
    for i in range(frames):
        value = int(round(scale * math.sin(2.0 * math.pi * frequency_hz * i / sample_rate)))
        value = max(-32768, min(32767, value))
        samples += struct.pack("<hh", value, value)
    data_size = len(samples)
    byte_rate = sample_rate * channels * 2
    block_align = channels * 2
    header = (
        b"RIFF"
        + struct.pack("<I", 36 + data_size)
        + b"WAVE"
        + b"fmt "
        + struct.pack("<IHHIIHH", 16, 1, channels, sample_rate, byte_rate, block_align, 16)
        + b"data"
        + struct.pack("<I", data_size)
    )
    return header + bytes(samples)


def parse_pcm16_wav(data: bytes) -> dict[str, Any]:
    """Strictly parse a RIFF/WAVE PCM16 file and compute peak sample stats."""
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("WAV: missing RIFF/WAVE header")
    (riff_size,) = struct.unpack_from("<I", data, 4)
    if riff_size != len(data) - 8:
        raise ValueError(f"WAV: RIFF size {riff_size} does not match {len(data) - 8}")
    offset = 12
    fmt: dict[str, int] | None = None
    pcm: bytes | None = None
    while offset + 8 <= len(data):
        chunk_id = data[offset : offset + 4]
        (chunk_size,) = struct.unpack_from("<I", data, offset + 4)
        offset += 8
        if offset + chunk_size > len(data):
            raise ValueError("WAV: truncated chunk")
        payload = data[offset : offset + chunk_size]
        offset += chunk_size + (chunk_size & 1)
        if chunk_id == b"fmt ":
            if len(payload) < 16:
                raise ValueError("WAV: short fmt chunk")
            audio_format, channels, rate, byte_rate, align, bits = struct.unpack_from(
                "<HHIIHH", payload, 0
            )
            fmt = {
                "format": audio_format,
                "channels": channels,
                "sample_rate": rate,
                "byte_rate": byte_rate,
                "block_align": align,
                "bits": bits,
            }
        elif chunk_id == b"data":
            pcm = payload
    if fmt is None or pcm is None:
        raise ValueError("WAV: missing fmt or data chunk")
    if fmt["format"] != 1 or fmt["bits"] != 16:
        raise ValueError("WAV: not PCM16")
    if fmt["channels"] != 2 or fmt["sample_rate"] != WAV_SAMPLE_RATE:
        raise ValueError("WAV: expected 48 kHz stereo")
    frame_bytes = fmt["channels"] * 2
    if len(pcm) % frame_bytes:
        raise ValueError("WAV: partial sample frame")
    count = len(pcm) // 2
    samples = struct.unpack(f"<{count}h", pcm) if count else ()
    peak = max((abs(s) for s in samples), default=0)
    return {
        "fmt": fmt,
        "frames": len(pcm) // frame_bytes,
        "samples": count,
        "peak_sample": peak,
        "peak_amplitude": peak / 32768.0,
        "pcm_sha256": sha256_hex(pcm),
    }


def expected_peak_output(
    wav_peak_amplitude: float, master: float, sfx: float
) -> float:
    return round(wav_peak_amplitude * master * sfx, 4)


def write_pcm16_tone(
    path: Any,
    frequency_hz: float,
    amplitude: float = PEAK_AMPLITUDE,
    frames: int = WAV_FRAMES_100MS,
) -> dict[str, Any]:
    from pathlib import Path

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = build_pcm16_tone_wav(frequency_hz, amplitude, frames)
    path.write_bytes(data)
    parsed = parse_pcm16_wav(data)
    parsed["bytes"] = len(data)
    parsed["sha256"] = sha256_hex(data)
    return parsed


# ---------------------------------------------------------------------------
# DGRP v1 deterministic replay codec (binary + JSON)
# ---------------------------------------------------------------------------

DGRP_MAGIC = b"DGRP"
DGRP_END = b"DGRPEND\x00"
DGRP_VERSION = 1
DGRP_JSON_ROOT_KEYS = [
    "format",
    "version",
    "scenario",
    "config",
    "expected_trace_hash",
    "frames",
]
DGRP_CONFIG_KEYS = [
    "fixed_dt",
    "max_fixed_steps_per_frame",
    "max_frame_dt",
    "stop_on_empty_stack",
    "input",
]
DGRP_INPUT_KEYS = [
    "stick_deadzone",
    "stick_outer_deadzone",
    "stick_as_dpad_threshold",
    "trigger_deadzone",
    "repeat_delay_frames",
    "repeat_interval_frames",
]
ACTION_IDS = {
    "Up": 0,
    "Down": 1,
    "Left": 2,
    "Right": 3,
    "Confirm": 4,
    "Cancel": 5,
    "Menu": 6,
    "TabLeft": 7,
    "TabRight": 8,
    "CameraStick": 9,
    "MoveStick": 10,
}
ACTION_NAMES = {v: k for k, v in ACTION_IDS.items()}
ACTION_SET_IDS = {"GameControls": 0, "SearchControls": 1}
ACTION_SET_NAMES = {v: k for k, v in ACTION_SET_IDS.items()}
KEY_COUNT = 37
KEY_BITS_MASK = (1 << KEY_COUNT) - 1
DEFAULT_INPUT_CONFIG = {
    "stick_deadzone": 0.2,
    "stick_outer_deadzone": 0.95,
    "stick_as_dpad_threshold": 0.5,
    "trigger_deadzone": 0.1,
    "repeat_delay_frames": 12,
    "repeat_interval_frames": 4,
}


class ReplayFormatError(ValueError):
    """Raised when a DGRP binary or JSON document violates the v1 contract."""


def _check(cond: bool, message: str) -> None:
    if not cond:
        raise ReplayFormatError(message)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _bin_str(text: str) -> bytes:
    raw = text.encode("utf-8")
    _check(len(raw) <= 0xFFFF, "string exceeds u16 length")
    return struct.pack("<H", len(raw)) + raw


def _read_bin_str(data: bytes, offset: int, what: str) -> tuple[str, int]:
    _need(data, offset, 2, what + " length")
    (length,) = struct.unpack_from("<H", data, offset)
    offset += 2
    _need(data, offset, length, what)
    try:
        text = data[offset : offset + length].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ReplayFormatError(f"binary: invalid UTF-8 in {what}") from exc
    return text, offset + length


def _validate_replay_model(model: Mapping[str, Any]) -> None:
    _check(isinstance(model, Mapping), "replay model must be an object")
    scenario = model.get("scenario")
    _check(isinstance(scenario, str), "scenario must be a string")
    _check(len(scenario.encode("utf-8")) <= 128, "scenario longer than 128 bytes")
    _check(
        re.fullmatch(r"[A-Za-z0-9_.:/-]*", scenario) is not None,
        "scenario contains invalid characters",
    )
    config = model.get("config")
    _check(isinstance(config, Mapping), "config must be an object")
    _check(set(config.keys()) == set(DGRP_CONFIG_KEYS), "config has wrong keys")
    fixed_dt = config["fixed_dt"]
    _check(_is_finite_number(fixed_dt) and 0.0 < float(fixed_dt) <= 10.0,
           "fixed_dt must be in (0, 10]")
    steps = config["max_fixed_steps_per_frame"]
    _check(_is_int(steps) and 1 <= steps <= 1024,
           "max_fixed_steps_per_frame must be in [1, 1024]")
    max_dt = config["max_frame_dt"]
    _check(_is_finite_number(max_dt) and 0.0 <= float(max_dt) <= 60.0,
           "max_frame_dt must be in [0, 60]")
    _check(isinstance(config["stop_on_empty_stack"], bool),
           "stop_on_empty_stack must be bool")
    inp = config["input"]
    _check(isinstance(inp, Mapping), "config.input must be an object")
    _check(set(inp.keys()) == set(DGRP_INPUT_KEYS), "config.input has wrong keys")
    for name in DGRP_INPUT_KEYS[:4]:
        value = inp[name]
        _check(_is_finite_number(value) and 0.0 <= float(value) <= 1.0,
               f"{name} must be in [0, 1]")
    for name in DGRP_INPUT_KEYS[4:]:
        value = inp[name]
        _check(_is_int(value) and 0 <= value <= 1_000_000,
               f"{name} must be integer in [0, 1000000]")
    expected = model.get("expected_trace_hash")
    _check(isinstance(expected, str), "expected_trace_hash must be a string")
    _check(expected == "" or re.fullmatch(r"[0-9a-f]{64}", expected) is not None,
           "expected_trace_hash must be empty or 64 lowercase hex chars")
    frames = model.get("frames")
    _check(isinstance(frames, list), "frames must be an array")
    _check(len(frames) <= 1_000_000, "too many replay frames")
    prev_frame_ts = -1
    prev_event_ts = -1
    for fi, frame in enumerate(frames):
        _check(isinstance(frame, Mapping), f"frame {fi} must be an object")
        _check(set(frame.keys()) == {"t_ns", "real_dt", "paused", "events"},
               f"frame {fi} has wrong keys")
        ts = frame["t_ns"]
        _check(_is_int(ts) and ts >= 0, f"frame {fi} timestamp invalid")
        _check(ts >= prev_frame_ts, f"frame {fi} timestamp decreased")
        prev_frame_ts = ts
        real_dt = frame["real_dt"]
        _check(_is_finite_number(real_dt) and 0.0 <= float(real_dt) <= 3600.0,
               f"frame {fi} real_dt out of range")
        _check(isinstance(frame["paused"], bool), f"frame {fi} paused must be bool")
        events = frame["events"]
        _check(isinstance(events, list), f"frame {fi} events must be an array")
        _check(len(events) <= 4096, f"frame {fi} has too many events")
        for ei, event in enumerate(events):
            _validate_event(event, fi, ei, ts, prev_event_ts)
            prev_event_ts = event["t_ns"]


def _validate_event(event: Mapping[str, Any], fi: int, ei: int,
                    frame_ts: int, prev_event_ts: int) -> None:
    _check(isinstance(event, Mapping), f"frame {fi} event {ei} must be object")
    what = f"frame {fi} event {ei}"
    kind = event.get("kind")
    _check(kind in {"keyboard", "gamepad", "action_set", "logical", "core_event"},
           f"{what}: unknown kind")
    ts = event.get("t_ns")
    _check(_is_int(ts) and ts >= frame_ts,
           f"{what}: timestamp earlier than frame")
    _check(ts >= prev_event_ts, f"{what}: timestamp decreased")
    if kind == "keyboard":
        _check(set(event.keys()) == {"t_ns", "kind", "bits"}, f"{what}: wrong keys")
        bits = event["bits"]
        _check(_is_int(bits) and 0 <= bits <= 0xFFFFFFFFFFFFFFFF, f"{what}: bits invalid")
        _check((bits & ~KEY_BITS_MASK) == 0, f"{what}: keyboard bits outside kKeyCount")
    elif kind == "gamepad":
        _check(set(event.keys()) == {"t_ns", "kind", "buttons", "lx", "ly", "rx", "ry",
                                     "lt", "rt", "connected"}, f"{what}: wrong keys")
        _check(_is_int(event["buttons"]) and 0 <= event["buttons"] <= 0xFFFFFFFF,
               f"{what}: buttons invalid")
        for name in ("lx", "ly", "rx", "ry"):
            _check(_is_finite_number(event[name]) and -1.001 <= float(event[name]) <= 1.001,
                   f"{what}: {name} out of range")
        for name in ("lt", "rt"):
            _check(_is_finite_number(event[name]) and 0.0 <= float(event[name]) <= 1.0,
                   f"{what}: {name} out of range")
        _check(isinstance(event["connected"], bool), f"{what}: connected must be bool")
    elif kind == "action_set":
        _check(set(event.keys()) == {"t_ns", "kind", "set"}, f"{what}: wrong keys")
        _check(event["set"] in ACTION_SET_IDS, f"{what}: invalid action set")
    elif kind == "logical":
        _check(set(event.keys()) == {"t_ns", "kind", "action", "set", "held",
                                     "just_pressed", "just_released", "repeated",
                                     "held_frames", "x", "y", "magnitude"},
               f"{what}: wrong keys")
        _check(event["action"] in ACTION_IDS, f"{what}: invalid action")
        _check(event["set"] in ACTION_SET_IDS, f"{what}: invalid action set")
        for name in ("held", "just_pressed", "just_released", "repeated"):
            _check(isinstance(event[name], bool), f"{what}: {name} must be bool")
        _check(_is_int(event["held_frames"]) and 0 <= event["held_frames"] <= 1_000_000_000,
               f"{what}: held_frames out of range")
        for name, lo, hi in (("x", -1.001, 1.001), ("y", -1.001, 1.001),
                             ("magnitude", 0.0, 2.0)):
            _check(_is_finite_number(event[name]) and lo <= float(event[name]) <= hi,
                   f"{what}: {name} out of range")
    else:  # core_event
        _check(set(event.keys()) == {"t_ns", "kind", "type", "payload"},
               f"{what}: wrong keys")
        _check(_is_int(event["type"]) and 1 <= event["type"] <= 0xFFFFFFFF,
               f"{what}: core event type invalid")
        payload = event["payload"]
        _check(isinstance(payload, (bytes, bytearray)) or
               (isinstance(payload, str) and re.fullmatch(r"(?:[0-9a-f]{2})*", payload)),
               f"{what}: payload must be lowercase hex or bytes")
        raw = bytes.fromhex(payload) if isinstance(payload, str) else bytes(payload)
        _check(len(raw) <= 32, f"{what}: core event payload > 32 bytes")


def parse_dgrp_binary(data: bytes) -> dict[str, Any]:
    """Strictly parse a DGRP v1 binary replay into the common model."""
    _need(data, 0, 8, "DGRP header")
    if data[:4] != DGRP_MAGIC:
        raise ReplayFormatError("binary: bad magic")
    version, reserved = struct.unpack_from("<HH", data, 4)
    if version != DGRP_VERSION:
        raise ReplayFormatError(f"binary: unsupported version {version}")
    if reserved != 0:
        raise ReplayFormatError("binary: header reserved field must be 0")
    offset = 8
    scenario, offset = _read_bin_str(data, offset, "scenario")
    _need(data, offset, 20, "DGRP fixed config")
    fixed_dt, max_steps, max_frame_dt = struct.unpack_from("<dId", data, offset)
    offset += 20
    _need(data, offset, 1, "DGRP stop_on_empty_stack")
    stop_raw = data[offset]
    offset += 1
    if stop_raw > 1:
        raise ReplayFormatError("binary: stop_on_empty_stack must be 0 or 1")
    _need(data, offset, 16 + 8, "DGRP input config")
    deadzones = struct.unpack_from("<ffff", data, offset)
    offset += 16
    repeat_delay, repeat_interval = struct.unpack_from("<II", data, offset)
    offset += 8
    expected, offset = _read_bin_str(data, offset, "expected_trace_hash")
    _need(data, offset, 12, "DGRP body header")
    frame_count, body_size, body_crc = struct.unpack_from("<III", data, offset)
    offset += 12
    _need(data, offset, body_size + len(DGRP_END), "DGRP body/end marker")
    body = data[offset : offset + body_size]
    offset += body_size
    if data[offset : offset + len(DGRP_END)] != DGRP_END:
        raise ReplayFormatError("binary: missing or corrupt end marker")
    offset += len(DGRP_END)
    if offset != len(data):
        raise ReplayFormatError("binary: trailing bytes after end marker")
    if (zlib.crc32(body) & 0xFFFFFFFF) != body_crc:
        raise ReplayFormatError("binary: body CRC-32 mismatch")
    if frame_count > 1_000_000:
        raise ReplayFormatError("binary: frame count exceeds limit")

    pos = 0
    frames: list[dict[str, Any]] = []
    for fi in range(frame_count):
        if pos + 19 > len(body):
            raise ReplayFormatError(f"binary: truncated frame {fi}")
        ts, real_dt, flags, event_count = struct.unpack_from("<QdBH", body, pos)
        pos += 19
        if flags & ~0x01:
            raise ReplayFormatError(f"binary: frame {fi} unknown frame flag bits")
        if event_count > 4096:
            raise ReplayFormatError(f"binary: frame {fi} event count exceeds limit")
        events: list[dict[str, Any]] = []
        for ei in range(event_count):
            if pos + 9 > len(body):
                raise ReplayFormatError(f"binary: truncated event {ei} in frame {fi}")
            ets, kind = struct.unpack_from("<QB", body, pos)
            pos += 9
            ev: dict[str, Any] = {"t_ns": ets}
            if kind == 1:
                if pos + 8 > len(body):
                    raise ReplayFormatError(f"binary: truncated keyboard event in frame {fi}")
                (bits,) = struct.unpack_from("<Q", body, pos)
                pos += 8
                ev.update({"kind": "keyboard", "bits": bits})
            elif kind == 2:
                if pos + 29 > len(body):
                    raise ReplayFormatError(f"binary: truncated gamepad event in frame {fi}")
                vals = struct.unpack_from("<IffffffB", body, pos)
                pos += 29
                ev.update({"kind": "gamepad", "buttons": vals[0],
                           "lx": vals[1], "ly": vals[2], "rx": vals[3], "ry": vals[4],
                           "lt": vals[5], "rt": vals[6], "connected": bool(vals[7])})
            elif kind == 3:
                if pos + 1 > len(body):
                    raise ReplayFormatError(f"binary: truncated action_set event in frame {fi}")
                (aset,) = struct.unpack_from("<B", body, pos)
                pos += 1
                if aset not in ACTION_SET_NAMES:
                    raise ReplayFormatError(f"binary: frame {fi} event {ei}: invalid action set {aset}")
                ev.update({"kind": "action_set", "set": ACTION_SET_NAMES[aset]})
            elif kind == 4:
                if pos + 19 > len(body):
                    raise ReplayFormatError(f"binary: truncated logical event in frame {fi}")
                action, aset, eflags, held_frames, x, y, mag = struct.unpack_from(
                    "<BBBIfff", body, pos
                )
                pos += 19
                if action not in ACTION_NAMES:
                    raise ReplayFormatError(f"binary: frame {fi} event {ei}: invalid logical action {action}")
                if aset not in ACTION_SET_NAMES:
                    raise ReplayFormatError(f"binary: frame {fi} event {ei}: invalid action set {aset}")
                if eflags & ~0x0F:
                    raise ReplayFormatError(f"binary: frame {fi} event {ei}: unknown logical flags {eflags}")
                ev.update({
                    "kind": "logical",
                    "action": ACTION_NAMES[action],
                    "set": ACTION_SET_NAMES[aset],
                    "held": bool(eflags & 1),
                    "just_pressed": bool(eflags & 2),
                    "just_released": bool(eflags & 4),
                    "repeated": bool(eflags & 8),
                    "held_frames": held_frames,
                    "x": x,
                    "y": y,
                    "magnitude": mag,
                })
            elif kind == 5:
                if pos + 5 > len(body):
                    raise ReplayFormatError(f"binary: truncated core_event event in frame {fi}")
                etype, plen = struct.unpack_from("<IB", body, pos)
                pos += 5
                if plen > 32 or pos + plen > len(body):
                    raise ReplayFormatError(f"binary: truncated/invalid core_event payload in frame {fi}")
                payload = body[pos : pos + plen]
                pos += plen
                ev.update({"kind": "core_event", "type": etype, "payload": payload.hex()})
            else:
                raise ReplayFormatError(f"binary: frame {fi} event {ei}: unknown event kind {kind}")
            events.append(ev)
        frames.append({
            "t_ns": ts,
            "real_dt": real_dt,
            "paused": bool(flags & 1),
            "events": events,
        })
    if pos != len(body):
        raise ReplayFormatError(f"binary: {len(body) - pos} leftover bytes inside body")

    model = {
        "format": "dg-replay",
        "version": 1,
        "scenario": scenario,
        "config": {
            "fixed_dt": fixed_dt,
            "max_fixed_steps_per_frame": max_steps,
            "max_frame_dt": max_frame_dt,
            "stop_on_empty_stack": bool(stop_raw),
            "input": {
                "stick_deadzone": deadzones[0],
                "stick_outer_deadzone": deadzones[1],
                "stick_as_dpad_threshold": deadzones[2],
                "trigger_deadzone": deadzones[3],
                "repeat_delay_frames": repeat_delay,
                "repeat_interval_frames": repeat_interval,
            },
        },
        "expected_trace_hash": expected,
        "frames": frames,
    }
    _validate_replay_model(model)
    return model


def _json_pairs_no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ReplayFormatError(f"json: duplicate object key '{key}'")
        out[key] = value
    return out


def parse_dgrp_json(text: str | bytes) -> dict[str, Any]:
    """Strictly parse a DGRP v1 canonical JSON replay into the common model."""
    if isinstance(text, bytes):
        try:
            text = text.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ReplayFormatError("json: invalid UTF-8") from exc
    try:
        root = json.loads(
            text,
            object_pairs_hook=_json_pairs_no_duplicates,
            parse_constant=lambda token: (_ for _ in ()).throw(
                ReplayFormatError(f"json: invalid constant {token}")
            ),
        )
    except ReplayFormatError:
        raise
    except (json.JSONDecodeError, ValueError) as exc:
        raise ReplayFormatError(f"json: {exc}") from exc
    _check(isinstance(root, dict), "json: root must be object")
    _check(list(root.keys()) == DGRP_JSON_ROOT_KEYS, "json: root: wrong number of keys")
    _check(root["format"] == "dg-replay", "json: unsupported format")
    _check(root["version"] == 1 and _is_int(root["version"]),
           f"json: unsupported version {root['version']}")
    cfg = root["config"]
    _check(isinstance(cfg, dict) and list(cfg.keys()) == DGRP_CONFIG_KEYS,
           "json: config wrong keys")
    inp = cfg["input"]
    _check(isinstance(inp, dict) and list(inp.keys()) == DGRP_INPUT_KEYS,
           "json: config.input wrong keys")
    frames_out: list[dict[str, Any]] = []
    _check(isinstance(root["frames"], list), "json: frames must be array")
    for fi, fr in enumerate(root["frames"]):
        _check(isinstance(fr, dict) and set(fr.keys()) == {"t_ns", "real_dt", "paused", "events"},
               f"json: frame {fi} wrong keys")
        _check(isinstance(fr["events"], list), f"json: frame {fi} events must be array")
        events: list[dict[str, Any]] = []
        for ei, ev in enumerate(fr["events"]):
            _check(isinstance(ev, dict), f"json: frame {fi} event {ei} must be object")
            kind = ev.get("kind")
            ets = ev.get("t_ns")
            out: dict[str, Any] = {"t_ns": ets, "kind": kind}
            if kind == "keyboard":
                _check(set(ev.keys()) == {"t_ns", "kind", "bits"}, f"json: frame {fi} event {ei} wrong keys")
                out["bits"] = ev["bits"]
            elif kind == "gamepad":
                _check(set(ev.keys()) == {"t_ns", "kind", "buttons", "lx", "ly", "rx",
                                          "ry", "lt", "rt", "connected"},
                       f"json: frame {fi} event {ei} wrong keys")
                for name in ("buttons", "lx", "ly", "rx", "ry", "lt", "rt", "connected"):
                    out[name] = ev[name]
            elif kind == "action_set":
                _check(set(ev.keys()) == {"t_ns", "kind", "set"}, f"json: frame {fi} event {ei} wrong keys")
                _check(ev["set"] in ACTION_SET_IDS, f"json: frame {fi} event {ei} invalid set")
                out["set"] = ev["set"]
            elif kind == "logical":
                _check(set(ev.keys()) == {"t_ns", "kind", "action", "set", "held",
                                          "just_pressed", "just_released", "repeated",
                                          "held_frames", "x", "y", "magnitude"},
                       f"json: frame {fi} event {ei} wrong keys")
                _check(ev["action"] in ACTION_IDS, f"json: frame {fi} event {ei} invalid action")
                _check(ev["set"] in ACTION_SET_IDS, f"json: frame {fi} event {ei} invalid set")
                for name in ("action", "set", "held", "just_pressed", "just_released",
                             "repeated", "held_frames", "x", "y", "magnitude"):
                    out[name] = ev[name]
            elif kind == "core_event":
                _check(set(ev.keys()) == {"t_ns", "kind", "type", "payload"},
                       f"json: frame {fi} event {ei} wrong keys")
                _check(_is_int(ev["type"]) and ev["type"] != 0,
                       f"json: frame {fi} event {ei}: core event type 0 is invalid")
                _check(isinstance(ev["payload"], str), f"json: frame {fi} event {ei} payload must be hex string")
                out["type"] = ev["type"]
                out["payload"] = ev["payload"]
            else:
                raise ReplayFormatError(f"json: frame {fi} event {ei}: unknown kind {kind!r}")
            events.append(out)
        frames_out.append({
            "t_ns": fr["t_ns"],
            "real_dt": fr["real_dt"],
            "paused": fr["paused"],
            "events": events,
        })
    model = {
        "format": "dg-replay",
        "version": 1,
        "scenario": root["scenario"],
        "config": {
            "fixed_dt": cfg["fixed_dt"],
            "max_fixed_steps_per_frame": cfg["max_fixed_steps_per_frame"],
            "max_frame_dt": cfg["max_frame_dt"],
            "stop_on_empty_stack": cfg["stop_on_empty_stack"],
            "input": {k: inp[k] for k in DGRP_INPUT_KEYS},
        },
        "expected_trace_hash": root["expected_trace_hash"],
        "frames": frames_out,
    }
    _validate_replay_model(model)
    return model


def encode_dgrp_binary(model: Mapping[str, Any]) -> bytes:
    """Encode a common replay model to canonical DGRP v1 binary."""
    _validate_replay_model(model)
    cfg = model["config"]
    inp = cfg["input"]
    body = bytearray()
    for frame in model["frames"]:
        flags = 1 if frame["paused"] else 0
        events = frame["events"]
        body += struct.pack("<QdBH", frame["t_ns"], float(frame["real_dt"]),
                            flags, len(events))
        for ev in events:
            kind = ev["kind"]
            if kind == "keyboard":
                body += struct.pack("<QBQ", ev["t_ns"], 1, ev["bits"])
            elif kind == "gamepad":
                body += struct.pack(
                    "<QBIffffffB", ev["t_ns"], 2, ev["buttons"],
                    float(ev["lx"]), float(ev["ly"]), float(ev["rx"]), float(ev["ry"]),
                    float(ev["lt"]), float(ev["rt"]), 1 if ev["connected"] else 0,
                )
            elif kind == "action_set":
                body += struct.pack("<QBB", ev["t_ns"], 3, ACTION_SET_IDS[ev["set"]])
            elif kind == "logical":
                eflags = (
                    (1 if ev["held"] else 0)
                    | (2 if ev["just_pressed"] else 0)
                    | (4 if ev["just_released"] else 0)
                    | (8 if ev["repeated"] else 0)
                )
                body += struct.pack(
                    "<QBBBBIfff", ev["t_ns"], 4, ACTION_IDS[ev["action"]],
                    ACTION_SET_IDS[ev["set"]], eflags, ev["held_frames"],
                    float(ev["x"]), float(ev["y"]), float(ev["magnitude"]),
                )
            elif kind == "core_event":
                raw = bytes.fromhex(ev["payload"]) if isinstance(ev["payload"], str) else bytes(ev["payload"])
                body += struct.pack("<QBIB", ev["t_ns"], 5, ev["type"], len(raw)) + raw
            else:
                raise ReplayFormatError(f"cannot encode event kind {kind}")
    body_bytes = bytes(body)
    header = bytearray()
    header += DGRP_MAGIC
    header += struct.pack("<HH", DGRP_VERSION, 0)
    header += _bin_str(model["scenario"])
    header += struct.pack("<dId", float(cfg["fixed_dt"]), cfg["max_fixed_steps_per_frame"],
                          float(cfg["max_frame_dt"]))
    header += struct.pack("<B", 1 if cfg["stop_on_empty_stack"] else 0)
    header += struct.pack("<ffff", float(inp["stick_deadzone"]),
                          float(inp["stick_outer_deadzone"]),
                          float(inp["stick_as_dpad_threshold"]),
                          float(inp["trigger_deadzone"]))
    header += struct.pack("<II", inp["repeat_delay_frames"], inp["repeat_interval_frames"])
    header += _bin_str(model["expected_trace_hash"])
    header += struct.pack("<III", len(model["frames"]), len(body_bytes),
                          zlib.crc32(body_bytes) & 0xFFFFFFFF)
    return bytes(header) + body_bytes + DGRP_END


def load_replay(path: Any) -> dict[str, Any]:
    """Load DGRP binary or JSON replay by content sniffing."""
    from pathlib import Path

    data = Path(path).read_bytes()
    if data[:4] == DGRP_MAGIC:
        return parse_dgrp_binary(data)
    return parse_dgrp_json(data)


def _json_float32(value: float) -> float:
    """Format an f32 value with %.9g like the canonical JSON encoder."""
    return float(f"{f32(value):.9g}")


def _jdouble(value: float) -> str:
    return format(float(value), ".17g")


def _jf32(value: float) -> str:
    return format(f32(float(value)), ".9g")


def _jstr(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def encode_replay_json(model: Mapping[str, Any]) -> str:
    """Encode a common replay model to canonical single-line ASCII JSON.

    Mirrors the documented ``%.17g`` double / ``%.9g`` float formatting and
    fixed key order of the recovered replay codec.
    """
    _validate_replay_model(model)
    cfg = model["config"]
    inp = cfg["input"]
    frame_texts: list[str] = []
    for frame in model["frames"]:
        event_texts: list[str] = []
        for ev in frame["events"]:
            kind = ev["kind"]
            if kind == "keyboard":
                event_texts.append(
                    f'{{"t_ns":{ev["t_ns"]},"kind":"keyboard","bits":{ev["bits"]}}}'
                )
            elif kind == "gamepad":
                event_texts.append(
                    f'{{"t_ns":{ev["t_ns"]},"kind":"gamepad","buttons":{ev["buttons"]},'
                    f'"lx":{_jf32(ev["lx"])},"ly":{_jf32(ev["ly"])},'
                    f'"rx":{_jf32(ev["rx"])},"ry":{_jf32(ev["ry"])},'
                    f'"lt":{_jf32(ev["lt"])},"rt":{_jf32(ev["rt"])},'
                    f'"connected":{"true" if ev["connected"] else "false"}}}'
                )
            elif kind == "action_set":
                event_texts.append(
                    f'{{"t_ns":{ev["t_ns"]},"kind":"action_set","set":{_jstr(ev["set"])}}}'
                )
            elif kind == "logical":
                event_texts.append(
                    f'{{"t_ns":{ev["t_ns"]},"kind":"logical",'
                    f'"action":{_jstr(ev["action"])},"set":{_jstr(ev["set"])},'
                    f'"held":{"true" if ev["held"] else "false"},'
                    f'"just_pressed":{"true" if ev["just_pressed"] else "false"},'
                    f'"just_released":{"true" if ev["just_released"] else "false"},'
                    f'"repeated":{"true" if ev["repeated"] else "false"},'
                    f'"held_frames":{ev["held_frames"]},'
                    f'"x":{_jf32(ev["x"])},"y":{_jf32(ev["y"])},'
                    f'"magnitude":{_jf32(ev["magnitude"])}}}'
                )
            else:
                raw = bytes.fromhex(ev["payload"]) if isinstance(ev["payload"], str) else bytes(ev["payload"])
                event_texts.append(
                    f'{{"t_ns":{ev["t_ns"]},"kind":"core_event",'
                    f'"type":{ev["type"]},"payload":{_jstr(raw.hex())}}}'
                )
        frame_texts.append(
            f'{{"t_ns":{frame["t_ns"]},"real_dt":{_jdouble(frame["real_dt"])},'
            f'"paused":{"true" if frame["paused"] else "false"},'
            f'"events":[{",".join(event_texts)}]}}'
        )
    text = (
        '{"format":"dg-replay","version":1,'
        f'"scenario":{_jstr(model["scenario"])},'
        '"config":{'
        f'"fixed_dt":{_jdouble(cfg["fixed_dt"])},'
        f'"max_fixed_steps_per_frame":{cfg["max_fixed_steps_per_frame"]},'
        f'"max_frame_dt":{_jdouble(cfg["max_frame_dt"])},'
        f'"stop_on_empty_stack":{"true" if cfg["stop_on_empty_stack"] else "false"},'
        '"input":{'
        f'"stick_deadzone":{_jf32(inp["stick_deadzone"])},'
        f'"stick_outer_deadzone":{_jf32(inp["stick_outer_deadzone"])},'
        f'"stick_as_dpad_threshold":{_jf32(inp["stick_as_dpad_threshold"])},'
        f'"trigger_deadzone":{_jf32(inp["trigger_deadzone"])},'
        f'"repeat_delay_frames":{inp["repeat_delay_frames"]},'
        f'"repeat_interval_frames":{inp["repeat_interval_frames"]}'
        '}},'
        f'"expected_trace_hash":{_jstr(model["expected_trace_hash"])},'
        f'"frames":[{",".join(frame_texts)}]}}'
    )
    return text + "\n"


