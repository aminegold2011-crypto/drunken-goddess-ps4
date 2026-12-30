#!/usr/bin/env python3
"""p45 helper agent-57: BCS_SystemSaveGame / SystemData.sav and
BCS_UserSettingsSubsystem LastWindowTitle INI slice.

Stdlib-only (no pefile/capstone at runtime).  Two independent parts:

1. Static exe anchor verification against the original shipping executable
   (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, 151393064 bytes, sha256
   9c657b78...5aa082, image base 0x140000000).  The executable is never
   committed; pass its path with --exe (default under C:\\dgps4-cache\\original).
   Anchor checks decode RIP-relative operands from the instruction bytes and
   verify wide/ASCII literals, class records, property descriptors, vtables,
   the 18-entry function table, config-name globals and code-range SHA-256.

2. Host codec + vectors for the recovered serialization:
   * GVAS BCS_SystemSaveGame (SaveDataVersion Int32 @+0x28, CultureName FString
     @+0x30; slot "SystemData"; omit-default writer).
   * GameUserSettings.ini section [/Script/Bacchus.BCS_UserSettingsSubsystem]
     key LastWindowTitle (config-only; read with GConfig GetString, written with
     GConfig SetString + Flush).  It is NOT a reflected save property.

Labels: CONFIRMED = exe bytes / decoded instruction / captured file;
HYPOTHESIS = plausible but not fully decompiled; HOST-POLICY = port choice not
proven from the shipping code.  Full dossier:
analysis/rev/p45_agent57_system_save.json and docs/rev/p45_agent57_system_save.md.
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

IMAGE_BASE = 0x140000000
EXPECTED_EXE_SIZE = 151393064
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_VECTOR_DIR = REPO_ROOT / "tests" / "rev" / "p45_agent57_vectors"

# ---------------------------------------------------------------------------
# GVAS constants (BCS_SystemSaveGame)
# ---------------------------------------------------------------------------

GVAS_MAGIC = b"GVAS"
SAVE_FILE_VERSION = 3
UE4_VERSION = 522
UE5_VERSION = 1018
ENGINE_MAJOR = 5
ENGINE_MINOR = 8
ENGINE_PATCH = 4
ENGINE_CHANGELIST = 58902052
ENGINE_BRANCH = "++UE5+Release-5.8"
CUSTOM_VERSION_FORMAT = 3
CLASS_SYSTEM_SAVEGAME = "/Script/Bacchus.BCS_SystemSaveGame"
SLOT_SYSTEM_DATA = "SystemData"
MAX_CUSTOM_VERSIONS = 4096
MAX_TYPE_DEPTH = 32
MAX_TYPE_CHILDREN = 256

# Exact 83-entry writer custom-version table (header bytes 0x038..0x6b3 of the
# default capture; writer serializer 0x1428a2480 -> 0x1412fb1f0).
CUSTOM_VERSIONS: tuple[tuple[str, int], ...] = (
    ("22d5549cbe4f26a846072194d082b461", 44),
    ("a35c9162f74b8e1cc7120ea3f79d21c8", 44),
    ("240d40cc7b4ee9e083a2f99b27c0c0dc", 0),
    ("e432d8b00d4f891fb77ecfaca24afd36", 10),
    ("2843c6e1534d2ca2868e6ca38cbd1764", 0),
    ("3cc15e37fb48e406f08400b57e712a26", 4),
    ("ed68b0e4e94294f40bda31a241bb462e", 40),
    ("3f74fccf8044b043df14919373201d17", 37),
    ("b5492bb0e94420bbb73204a36003e452", 3),
    ("5c10e4a4b549a159c440c5a7eedf7e54", 0),
    ("c931c839dc47e65a179c449a7c8e1c3e", 0),
    ("331bf078984feaebea84b4b9a25ab9cc", 20),
    ("0f383166e0434d2d27cf09805aa95669", 0),
    ("9f8bf812fc4a75880cd97ca629bd3a38", 49),
    ("4ce75a7b104c70d2985758a95a2a210b", 13),
    ("186929d7dd4bd61da864e29d8438c13c", 3),
    ("7852a1c2fe4ae7bfff90176c55f71d53", 1),
    ("d4a3ac6ec14cec40ed8b86b7c58f4209", 3),
    ("dd75e5292746a3e076d2109deadc2c23", 17),
    ("5da643af4749d37f8e3e739805bbc1d9", 15),
    ("ec6c266b8f4bc71ed9e40ba307fc4209", 1),
    ("613df70dea473fa2e98927b79a49410c", 1),
    ("86181d60844f64acded316aad6c7ea0d", 268),
    ("5b2cbc8de043a754bbfc68a76090a27d", 8),
    ("b7064c5bf84a632470bf5b80ddd0f5cd", 15),
    ("686308e7584c236b701b3984915e2616", 20),
    ("d6bcff9d58014f49821221e288a8923c", 11),
    ("acd0aef26f41fe9a7faa6486fcd626fa", 1),
    ("0b1f4f17a545c6b4e82e3fb17d91fbd0", 10),
    ("834af9356c4058e2f50918a37c241096", 41),
    ("6ec18fb6e2421b8b5c2153b4fe448805", 1),
    ("0685e1b2c2cf7342bbf44ea507ba8b75", 1),
    ("3689f564ba421bfd897296ba4efad0d5", 1),
    ("81d57d69ab414fe6ec514aaa28b6b7be", 123),
    ("425e9bd8464dbd24a8ac1284791764df", 68),
    ("525dda5948493212785978b88be9b870", 9),
    ("27d80e6f954809a68d99919ca40e1890", 2),
    ("e38bd5308242ea9559b1e3a66ab0ebd8", 1),
    ("e79e7f713a49b0e93291b3880781381b", 24),
    ("aa1c1ee25e4247afd46abf89bba8444c", 0),
    ("7e154a13a349e2d53c844e8d319efe98", 5),
    ("fc09c46886499570d2ac6389835186c4", 3),
    ("2e20139579b2a1ebbae57ff1f2c390ab", 5),
    ("1c1be3b6ec119fd2859f7e85e270996f", 1),
    ("40eb564adc11f5107e34d392e76ac9b2", 3),
    ("f215c2dcd04cb46ca0a29396236d6abe", 2),
    ("8a991784ec43c0bb19d1b38122272d07", 19),
    ("004a8ad7974658e8b519a8bab4467d48", 18),
    ("86f879551f4c3a937b08ba832fb96163", 2),
    ("52be2f610b4053da914f0d917c85b19f", 1),
    ("0153d279f841af47e710cfad165c4197", 2),
    ("753f4e80494b8870068cd6a4dcb67e3c", 5),
    ("f448d01e684c2e2fa453d0892d108ff1", 1),
    ("eab762a43a4e99f41fecc199b2e12482", 4),
    ("4f359d502f49e6f6b28549a71c633c07", 0),
    ("bdfdb52e104dac018ff33681daa59333", 5),
    ("78563412785634127856341278563412", 5),
    ("8ee1af23584ee14c52c2618db7be53b9", 11),
    ("3ef0a495e4490b7e56d343bad987ff94", 7),
    ("194d0c4370495471699b6987e5b090df", 15),
    ("bd32feaa144c9553255e6ab6ddd13210", 1),
    ("f20a68fba34bef59b519a8ba3d44c873", 2),
    ("0eb75099174e1ab40dfaccbbd67f8157", 1),
    ("fa7af5fc8342765058e6a9b9322da0ff", 93),
    ("3113e22823471f5064fa10811eda10ea", 19),
    ("def0c460344c268b017293aacc09ff5d", 1),
    ("a98ccb8b7c492b64549875abe15c8744", 1),
    ("27c22654b245314b1fed9b9b26b17f32", 2),
    ("ed0a3111614d552ea39a67af2c08a1c5", 17),
    ("ed0a3111614d552ea39a67af2a08a1c5", 7),
    ("4e7ce782a5432333c5136bb4f30d3197", 0),
    ("7b47250901403d7673d6919d11b4750b", 1),
    ("1b218842c6164845b267761a002a7a50", 1),
    ("e7a30463594f5900bd21fc8c4efd2177", 0),
    ("9b9549dce74dc05388ea5691395d7c5e", 25),
    ("fb0c82a75943a720142c548c50cf2396", 43),
    ("1a5c8ae60dcac342b24114b0ddf2c128", 33),
    ("85d2f3b7085e1c4a719f6b2d148a0ec5", 6),
    ("aae1ed937573ca10288af94da057b149", 14),
    ("78bbdff6e4a050bb4db8184023afcb60", 14),
    ("9b3549dce74dc05388ea2691395d1c5e", 0),
    ("965196abfc08d8458d22d7b79e56ad78", 1),
    ("cdb08acbde4b8ce7931362a862efe914", 0),
)

# ---------------------------------------------------------------------------
# Errors + UE FString
# ---------------------------------------------------------------------------

ERROR_CODES = (
    "INVALID_ENVELOPE",
    "UNSUPPORTED_VERSION",
    "PARSE_ERROR",
    "KIND_MISMATCH",
    "VALIDATION_FAILED",
)


class CodecError(Exception):
    def __init__(self, code: str, message: str):
        assert code in ERROR_CODES, code
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclasses.dataclass(frozen=True)
class FString:
    """UE FString wire value with its exact raw payload (NUL included)."""

    raw: bytes = b""
    utf16: bool = False
    text: str = ""

    @classmethod
    def empty(cls) -> "FString":
        return cls()

    @classmethod
    def from_text(cls, text: str) -> "FString":
        if not isinstance(text, str):
            raise CodecError("VALIDATION_FAILED", f"FString must be str, got {type(text).__name__}")
        if text == "":
            return cls()
        try:
            raw = text.encode("ascii") + b"\x00"
            return cls(raw, False, text)
        except UnicodeEncodeError:
            raw = (text + "\x00").encode("utf-16-le")
            return cls(raw, True, text)

    @classmethod
    def decode(cls, raw: bytes, utf16: bool) -> "FString":
        if utf16:
            if len(raw) % 2:
                raise CodecError("PARSE_ERROR", "UTF-16 FString payload has odd byte length")
            text = raw.decode("utf-16-le", errors="surrogatepass").rstrip("\x00")
        else:
            text = raw.decode("latin-1").rstrip("\x00")
        return cls(raw, utf16, text)

    def encode(self) -> bytes:
        if not self.raw:
            return struct.pack("<i", 0)
        if self.utf16:
            if len(self.raw) % 2:
                raise CodecError("VALIDATION_FAILED", "UTF-16 FString payload has odd byte length")
            return struct.pack("<i", -(len(self.raw) // 2)) + self.raw
        return struct.pack("<i", len(self.raw)) + self.raw

    def __eq__(self, other: object) -> bool:
        return isinstance(other, FString) and self.raw == other.raw and self.utf16 == other.utf16


def encode_fstring(text: str) -> bytes:
    return FString.from_text(text).encode()


def decode_fstring_at(data: bytes, pos: int) -> tuple[FString, int]:
    if pos + 4 > len(data):
        raise CodecError("PARSE_ERROR", f"truncated FString length at offset {pos}")
    (n,) = struct.unpack_from("<i", data, pos)
    pos += 4
    if n == 0:
        return FString.empty(), pos
    if n > 0:
        if n > len(data) - pos:
            raise CodecError("PARSE_ERROR", f"truncated FString payload at offset {pos}")
        raw = data[pos:pos + n]
        return FString.decode(raw, False), pos + n
    units = -n
    if units > (len(data) - pos) // 2:
        raise CodecError("PARSE_ERROR", f"truncated UTF-16 FString payload at offset {pos}")
    raw = data[pos:pos + units * 2]
    return FString.decode(raw, True), pos + units * 2


# ---------------------------------------------------------------------------
# Static PE reader + anchor verification (stdlib only)
# ---------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class PESection:
    name: str
    va: int  # RVA start
    vsize: int
    raw: int
    rsize: int


class PEImage:
    def __init__(self, data: bytes):
        self.data = data
        if len(data) < 0x40 or data[:2] != b"MZ":
            raise ValueError("not an MZ image")
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        _machine, nsec, _ts, _sym, _nsym, opt_size, _chars = struct.unpack_from("<HHIIIHH", data, pe + 4)
        opt = pe + 24
        (magic,) = struct.unpack_from("<H", data, opt)
        if magic != 0x20B:
            raise ValueError(f"not PE32+, optional magic 0x{magic:x}")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        sec_off = opt + opt_size
        sections: list[PESection] = []
        for i in range(nsec):
            off = sec_off + i * 40
            name = data[off:off + 8].split(b"\0", 1)[0].decode("ascii", errors="replace")
            vsize, va, rsize, raw = struct.unpack_from("<IIII", data, off + 8)
            sections.append(PESection(name, va, vsize, raw, rsize))
        self.sections = sections

    def va_to_off(self, va: int, size: int = 1) -> int:
        rva = va - self.image_base
        if rva < 0:
            raise ValueError(f"VA 0x{va:x} below image base")
        for s in self.sections:
            span = max(s.vsize, s.rsize)
            if s.va <= rva < s.va + span:
                delta = rva - s.va
                off = s.raw + delta
                if delta + size > s.rsize or off + size > len(self.data):
                    raise ValueError(f"VA 0x{va:x}+{size} outside raw section {s.name}")
                return off
        raise ValueError(f"VA 0x{va:x} not in any section")

    def read(self, va: int, size: int) -> bytes:
        off = self.va_to_off(va, size)
        return self.data[off:off + size]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def cstring(self, va: int, maxlen: int = 256) -> str:
        off = self.va_to_off(va, 1)
        end = self.data.find(b"\0", off, off + maxlen)
        if end < 0:
            raise ValueError(f"unterminated ASCII string at 0x{va:x}")
        return self.data[off:end].decode("ascii")

    def wstring(self, va: int, maxchars: int = 256) -> str:
        off = self.va_to_off(va, 2)
        out = bytearray()
        for i in range(maxchars):
            ch = self.data[off + 2 * i:off + 2 * i + 2]
            if len(ch) < 2:
                raise ValueError(f"unterminated UTF-16 string at 0x{va:x}")
            if ch == b"\0\0":
                return out.decode("utf-16-le")
            out += ch
        raise ValueError(f"unterminated UTF-16 string at 0x{va:x}")


def rip_target(pe: PEImage, va: int, kind: str) -> int:
    """Decode one RIP-relative operand from the instruction bytes at va."""
    b = pe.read(va, 7)
    if kind == "lea":
        if b[0] not in (0x48, 0x4C, 0x49, 0x4D) or b[1] != 0x8D:
            raise ValueError(f"expected REX.W lea, got {b.hex()}")
        modrm = b[2]
        if (modrm >> 6) != 0 or (modrm & 7) != 5:
            raise ValueError(f"expected RIP-relative lea, modrm 0x{modrm:02x}")
        disp = struct.unpack_from("<i", b, 3)[0]
        return (va + 7 + disp) & 0xFFFFFFFFFFFFFFFF
    if kind == "mov_rip":
        if b[0] not in (0x48, 0x4C, 0x49, 0x4D) or b[1] != 0x8B:
            raise ValueError(f"expected REX.W mov r64,[rip+], got {b.hex()}")
        modrm = b[2]
        if (modrm >> 6) != 0 or (modrm & 7) != 5:
            raise ValueError(f"expected RIP-relative mov, modrm 0x{modrm:02x}")
        disp = struct.unpack_from("<i", b, 3)[0]
        return (va + 7 + disp) & 0xFFFFFFFFFFFFFFFF
    if kind == "call":
        if b[0] != 0xE8:
            raise ValueError(f"expected call rel32, got {b.hex()}")
        disp = struct.unpack_from("<i", b, 1)[0]
        return (va + 5 + disp) & 0xFFFFFFFFFFFFFFFF
    if kind == "jmp":
        if b[0] != 0xE9:
            raise ValueError(f"expected jmp rel32, got {b.hex()}")
        disp = struct.unpack_from("<i", b, 1)[0]
        return (va + 5 + disp) & 0xFFFFFFFFFFFFFFFF
    raise ValueError(f"unknown rip kind {kind}")


# Anchors are (VA, kind, expected).  kinds: lea/call/jmp/mov_rip (decoded
# RIP-relative target VA), qword, bytes (hex), wide (UTF-16LE NUL string),
# ascii (NUL-terminated ASCII string).
ANCHORS: dict[str, list[tuple[int, str, object]]] = {
    "system_savegame": [
        (0x144D2D36D, "lea", 0x148AFFE48),
        (0x144D2D37F, "lea", 0x147931D40),
        (0x144D2D391, "lea", 0x1478458C0),
        (0x144D2D3A0, "lea", 0x14447E850),
        (0x144D2D3AB, "lea", 0x144D31700),
        (0x144D2D3B6, "lea", 0x1469550C8),
        (0x144D2D3E1, "call", 0x1413EC640),
        (0x144D2D3FE, "lea", 0x1479274D0),
        (0x144D2D405, "lea", 0x148AFFE50),
        (0x144D2D40C, "call", 0x1414EDC40),
        (0x147931D40, "wide", "BCS_SystemSaveGame"),
        (0x1478458C0, "wide", "/Script/Bacchus"),
        (0x1469550C8, "wide", "Engine"),
        (0x1479276F8, "qword", 0x144D2D340),
        (0x147927700, "qword", 0x147927718),
        (0x147927718, "wide", "UBCS_SystemSaveGame"),
        (0x147927708, "qword", 0x148AFFE48),
        (0x147927710, "qword", 0),
        (0x144D31714, "call", 0x1420F8210),
        (0x144D31719, "lea", 0x147931AA0),
        (0x147931AA0, "qword", 0x144D32CB0),
        (0x147931AA8, "qword", 0x141148E30),
        (0x147931AB0, "qword", 0x1414C90B0),
        # two reflected property descriptors, stride 0x38
        (0x1479273C0, "qword", 0x1478E1480),
        (0x1478E1480, "ascii", "SaveDataVersion"),
        (0x1479273C8, "qword", 0),
        (0x1479273D0, "qword", 0x0010000001000014),
        (0x1479273D8, "qword", 3),  # IntProperty
        (0x1479273E0, "qword", 0),
        (0x1479273E8, "qword", 0),
        (0x1479273F0, "qword", 0x280001),  # offset 0x28, dim 1
        (0x1479273F8, "qword", 0x1478A07F0),
        (0x1478A07F0, "ascii", "CultureName"),
        (0x147927400, "qword", 0),
        (0x147927408, "qword", 0x0010000001000014),
        (0x147927410, "qword", 0x15),  # StrProperty
        (0x147927418, "qword", 0),
        (0x147927420, "qword", 0),
        (0x147927428, "qword", 0x300001),  # offset 0x30, dim 1
        # property pointer array (2 entries; 0x147927440 is the next class's
        # EndingID descriptor, not a third entry)
        (0x147927430, "qword", 0x1479273C0),
        (0x147927438, "qword", 0x1479273F8),
        (0x147927440, "qword", 0x14784D0F8),
        (0x14784D0F8, "ascii", "EndingID"),
        # class metadata payload 0x1479274b8..0x147927520
        (0x1479274B8, "qword", 0x14447C650),
        (0x1479274D0, "qword", 0x144D2D340),
        (0x1479274E8, "qword", 0x14874D2A8),
        (0x1479274F8, "qword", 0x147927430),
        (0x147927510, "qword", 0x146963990),
        (0x147927518, "qword", 0),
    ],
    "user_settings_registration": [
        (0x144D2CBFF, "mov_rip", 0x148AFFFE0),
        (0x144D2CC0F, "lea", 0x141148E30),
        (0x144D2CC1A, "lea", 0x144D34070),
        (0x144D2CC21, "lea", 0x14297D260),
        (0x144D2CC2C, "lea", 0x148AFFFE0),
        (0x144D2CC33, "lea", 0x142D953C0),
        (0x144D2CC3E, "lea", 0x1479347F0),
        (0x144D2CC4D, "lea", 0x1478458C0),
        (0x144D2CC54, "lea", 0x14447E850),
        (0x144D2CC5F, "lea", 0x144D31B70),
        (0x144D2CC6A, "lea", 0x1469550C8),
        (0x144D2CC95, "call", 0x1413EC640),
        (0x144D2CCB2, "lea", 0x14792AD50),
        (0x144D2CCB9, "lea", 0x148AFFFE8),
        (0x144D2CCC0, "call", 0x1414EDC40),
        (0x1479347F0, "wide", "BCS_UserSettingsSubsystem"),
        (0x14792B7E8, "qword", 0x144D2CBF0),
        (0x14792B7F0, "qword", 0x14792B808),
        (0x14792B7F8, "qword", 0x148AFFFE0),
        (0x14792B800, "qword", 0),
        (0x14792B808, "wide", "UBCS_UserSettingsSubsystem"),
        (0x144D31B88, "call", 0x142EF0F70),
        (0x144D31B8F, "lea", 0x147934410),
        # vtable 0x147934410 slots
        (0x147934690, "qword", 0x141453580),  # +0x280
        (0x147934698, "qword", 0x141148E30),  # +0x288
        (0x1479346A0, "qword", 0x141148E30),  # +0x290
        (0x1479346A8, "qword", 0x141199070),  # +0x298
        (0x1479346B0, "qword", 0x14113CB30),  # +0x2a0
        (0x1479346B8, "qword", 0x144DBF700),  # +0x2a8 Initialize override
        (0x1479346C0, "qword", 0x144DBD700),  # +0x2b0 Deinitialize override
        (0x1479346C8, "qword", 0),  # +0x2b8 null terminator
    ],
    "initialize": [
        (0x144DBF777, "lea", 0x14793AA88),
        (0x144DBF78D, "call", 0x14287C260),
        (0x144DBF7AA, "lea", 0x14793AA88),
        (0x144DBF7C0, "call", 0x1428905B0),
        (0x144DBF7CF, "call", 0x144D2D340),
        (0x144DBF810, "call", 0x14115F950),
        (0x144DBF81C, "lea", 0x148842FD0),
        (0x144DBF82C, "lea", 0x146944F38),
        (0x144DBF837, "lea", 0x146941860),
        (0x144DBF842, "call", 0x141287620),
        (0x144DBF862, "call", 0x144DBC590),
        (0x144DBF86A, "bytes", "c7402801000000"),
        (0x144DBF88C, "lea", 0x14793AA88),
        (0x144DBF8A6, "call", 0x14289AF20),
        (0x144DBF8E8, "lea", 0x146944F38),
        (0x144DBF8F2, "lea", 0x146941860),
        (0x144DBF8F9, "call", 0x141291B50),
        (0x144DBF90A, "call", 0x1412823B0),
        (0x144DBF912, "call", 0x144DBCAF0),
    ],
    "title_delegate": [
        (0x144DBCDF5, "lea", 0x148842FC0),  # Game.ini (ProjectDisplayedTitle)
        (0x144DBCE05, "lea", 0x146EEBE50),
        (0x144DBCE0C, "lea", 0x1469E6950),
        (0x144DBCE13, "call", 0x141287C90),
        (0x144DBCF93, "bytes", "41c686c001000001"),
        (0x144DBD11D, "lea", 0x148842FD0),  # GameUserSettings.ini
        (0x144DBD12D, "lea", 0x14793AA68),
        (0x144DBD138, "lea", 0x14793AA10),
        (0x144DBD143, "call", 0x141287620),
        (0x144DBD189, "lea", 0x14793AA68),
        (0x144DBD195, "lea", 0x14793AA10),
        (0x144DBD19F, "call", 0x141295300),
        (0x144DBD1B0, "call", 0x1412823B0),
    ],
    "deinitialize": [
        (0x144DBD71B, "lea", 0x14869D9E8),
        (0x144DBD722, "call", 0x1411A2ED0),
        (0x144DBD737, "call", 0x1411FE4F0),
        (0x144DBD767, "lea", 0x1486CB840),
        (0x144DBD786, "lea", 0x1486CD070),
        (0x144DBD7A5, "lea", 0x148651AE8),
    ],
    "delete_saved_language": [
        (0x144DBD7DC, "call", 0x141178AB0),
        (0x144DBD7E1, "lea", 0x14793AA88),
        (0x144DBD7ED, "call", 0x14115EC10),
        (0x144DBD7F9, "call", 0x14287C260),
        (0x144DBD82C, "call", 0x14287B720),
        (0x144D34805, "jmp", 0x144DBD7D0),
    ],
    "needs_first_language_select": [
        (0x144DC0759, "call", 0x1412842C0),
        (0x144DC0761, "lea", 0x14793ABC0),
        (0x144DC0768, "call", 0x1412D38C0),
        (0x144D35A9E, "call", 0x144DC0750),
    ],
    "save_system_data": [
        (0x144DC1935, "call", 0x144DBC590),
        (0x144DC1944, "bytes", "c7402801000000"),
        (0x144DC194B, "call", 0x14115F950),
        (0x144DC1950, "lea", 0x14793AA88),
        (0x144DC195C, "call", 0x14115EC10),
        (0x144DC196C, "call", 0x14289AF20),
    ],
    "language_save_flow": [
        (0x144DC1A00, "call", 0x144DBF460),
        (0x144DC1A70, "call", 0x14296FA50),
        (0x144DC1AAA, "call", 0x144DB3C30),
        (0x144DC1B04, "call", 0x144DC1920),
        (0x144D36615, "jmp", 0x144DC19C0),
        (0x144DC1F07, "call", 0x144CEC630),
        (0x144DC1F48, "call", 0x14297B170),
        (0x144DC1F53, "call", 0x144DC1920),
        (0x144D36C2E, "call", 0x144DC1EF0),
    ],
    "new_system_savegame": [
        (0x144DBC5B5, "call", 0x1414EC840),
        (0x144DBC5BC, "call", 0x144D2D340),
        (0x144DBC5C9, "call", 0x1414E9AA0),
        (0x144DBC5D8, "call", 0x1414FDDA0),
    ],
    "startup_restore": [
        (0x14446C690, "call", 0x1412842C0),
        (0x14446C698, "lea", 0x1475558D0),
        (0x14446C69F, "call", 0x1412D38C0),
        (0x14446C6D0, "lea", 0x148842FD0),
        (0x14446C6E9, "lea", 0x147555870),
        (0x14446C6F0, "lea", 0x1475557B0),
        (0x14446C6F7, "call", 0x141287620),
        (0x14446C70F, "lea", 0x146939A30),
        (0x14446C71B, "call", 0x141304720),
        (0x14446C727, "lea", 0x148842FC0),
        (0x14446C731, "call", 0x141280120),
        (0x14446C74E, "call", 0x14126FEF0),
        (0x14446C782, "call", 0x1411EF900),
        (0x14446C78A, "lea", 0x146EEBE50),
        (0x14446C791, "lea", 0x147555810),
        (0x14446C79C, "call", 0x141295500),
        (0x14446C7E7, "call", 0x141299E50),
        (0x14446C80A, "lea", 0x1475558F0),
        (0x14446C816, "call", 0x141304720),
        (0x14446C81B, "lea", 0x1475558F0),
        (0x14446C82A, "call", 0x14115EC10),
        (0x14446C84B, "call", 0x141273F70),
        (0x14446C87F, "call", 0x1412717A0),
    ],
    "config_globals_init": [
        (0x141289797, "lea", 0x146956128),
        (0x1412897A8, "lea", 0x148842F10),
        (0x1412897FA, "lea", 0x146956130),
        (0x14128980E, "lea", 0x148842FC0),
        (0x14128985D, "lea", 0x146956138),
        (0x141289871, "lea", 0x148842FB0),
        (0x1412898C0, "lea", 0x146956140),
        (0x1412898D4, "lea", 0x148843000),
        (0x141289923, "lea", 0x146956150),
        (0x141289937, "lea", 0x148842FD0),
        (0x146956128, "ascii", "Engine"),
        (0x146956130, "ascii", "Game"),
        (0x146956138, "ascii", "Input"),
        (0x146956140, "ascii", "DeviceProfiles"),
        (0x146956150, "ascii", "GameUserSettings"),
    ],
    "literals": [
        (0x14793AA68, "wide", "LastWindowTitle"),
        (0x147555870, "wide", "LastWindowTitle"),
        (0x14793AA10, "wide", "/Script/Bacchus.BCS_UserSettingsSubsystem"),
        (0x1475557B0, "wide", "/Script/Bacchus.BCS_UserSettingsSubsystem"),
        (0x14793AA88, "wide", "SystemData"),
        (0x14793ABC0, "wide", "NoLanguageSelect"),
        (0x146941860, "wide", "Internationalization"),
        (0x146944F38, "wide", "Culture"),
        (0x146EEBE50, "wide", "ProjectDisplayedTitle"),
        (0x1469E6950, "wide", "/Script/EngineSettings.GeneralProjectSettings"),
        (0x147555810, "wide", "/Script/EngineSettings.GeneralProjectSettings"),
        (0x146939A30, "wide", "Game"),
        (0x1475558D0, "wide", "NoEOS"),
        (0x1475558F0, "wide", "BacchusBootWindowTitle"),
    ],
}

# Direct native method table at 0x1479346d0: (name VA, name, fn VA).
FUNCTION_TABLE: list[tuple[int, str, int]] = [
    (0x147929280, "AddGameMenuBlock", 0x144D34230),
    (0x147929408, "ApplySavedSoundVolumes", 0x144D342C0),
    (0x147929560, "ApplySoundVolumes", 0x144D342E0),
    (0x147929740, "CanOpenGameMenu", 0x144D34560),
    (0x1479297D0, "DeleteSavedLanguage", 0x144D347F0),
    (0x147929950, "GetCurrentLanguageIndex", 0x144D34990),
    (0x147929A28, "GetDefaultCulture", 0x144D34B40),
    (0x147929BC8, "GetSavedSoundVolumes", 0x144D34FE0),
    (0x147929D08, "IsGameMenuOpen", 0x144D358F0),
    (0x147929E00, "IsSettingMenuOpen", 0x144D35A30),
    (0x147929ED0, "NeedsFirstLanguageSelect", 0x144D35A80),
    (0x1478F5560, "OpenGameMenu", 0x144D35EF0),
    (0x14792A1D8, "OpenSettingMenu", 0x144D36040),
    (0x14792A250, "RemoveGameMenuBlock", 0x144D36290),
    (0x14792A510, "RunGameMenuScript", 0x144D36460),
    (0x14792A6B8, "RunSettingMenuScript", 0x144D36530),
    (0x14792A6F8, "SaveCurrentLanguageIfNotSaved", 0x144D36600),
    (0x14792A848, "SetLanguageByIndex", 0x144D36BC0),
]
FUNCTION_TABLE_VA = 0x1479346D0

# (label, VA, length, sha256) over raw bytes via PE VA->raw mapping.
CODE_DIGESTS: list[tuple[str, int, int, str]] = [
    ("system_savegame_registration", 0x144D2D340, 221,
     "1ef4c94fbb18e45b58057441a1f3bb6b317e6eb0fe2958c179b96f20c995fe3c"),
    ("system_savegame_ctor", 0x144D31700, 54,
     "ab98941338f85ff56a9e039f305fee0655e662eed53d8fffe78beb564a2e16f8"),
    ("user_settings_subsystem_registration", 0x144D2CBF0, 225,
     "ed11c58513ae9d9615c02501bd3916951184ef24e21ef80ab292d6bc64f1024a"),
    ("user_settings_subsystem_ctor", 0x144D31B70, 395,
     "256f9f44b9c828acde02b5e3d486277f4e9ea079550541f7eb5fb10e712d4f6b"),
    ("initialize", 0x144DBF700, 1103,
     "ac5985be2a54df0e3301e77b909b096bbcee8624302b413fdea09d304086ffea"),
    ("title_delegate", 0x144DBCC90, 1416,
     "bd5c010980d37445c9faac2ae85d137ab0394bce98fa80387346cf13c5045d8f"),
    ("deinitialize", 0x144DBD700, 195,
     "7a25a8b9bb3dbb0a91a2c897b2d61c21c36152c54447c2ff227e8ddc68826708"),
    ("delete_saved_language_impl", 0x144DBD7D0, 118,
     "2841b7f4fc8cfe581589f25ccd155aedabd6dafb4e88fb6b26cdce1552c27054"),
    ("save_system_data_helper", 0x144DC1920, 151,
     "a6a702e203658a37dd9f846c723f08aaa150c3058a8a5d8467838f796089f0c6"),
    ("save_current_language_impl", 0x144DC19C0, 345,
     "ea1929b0d71844a561d8a03b8424ff7276790630e16e21799da343b8b0a2a384"),
    ("set_language_by_index_impl", 0x144DC1EF0, 120,
     "3f495630e0a5b1d32f74868e7f2a679513dd85cd0a5b3b77ae846565176f8d76"),
    ("needs_first_language_select_impl", 0x144DC0750, 54,
     "9b24a56d1df90a337b5a86819598de2a83e4b97c1342880768df606c1063f9a4"),
    ("new_system_savegame_helper", 0x144DBC590, 142,
     "cb164613c4cf3335ddcec6c61076b054dde690f7e15258c042e9a64c18ea5414"),
    ("config_globals_init", 0x141289590, 2262,
     "d7edb81268658c781c9e40431c83176800ec91433f512bebb203d4d1fe2b06a8"),
]


def _check_anchor(pe: PEImage, va: int, kind: str, expected: object) -> object:
    if kind == "wide":
        return pe.wstring(va)
    if kind == "ascii":
        return pe.cstring(va)
    if kind == "qword":
        return pe.u64(va)
    if kind == "bytes":
        exp = str(expected).lower()
        return pe.read(va, len(bytes.fromhex(exp))).hex()
    if kind in ("lea", "call", "jmp", "mov_rip"):
        return rip_target(pe, va, kind)
    raise ValueError(f"unknown anchor kind {kind}")


def check_exe_anchors(exe_path: str | Path = DEFAULT_EXE) -> dict[str, Any]:
    """Verify all static anchors + code digests against the shipping exe."""
    path = Path(exe_path)
    result: dict[str, Any] = {
        "exe_path": str(path),
        "expected_sha256": EXPECTED_EXE_SHA256,
        "expected_size": EXPECTED_EXE_SIZE,
    }
    if not path.is_file():
        result["status"] = "exe_missing"
        return result
    data = path.read_bytes()
    result["size"] = len(data)
    result["sha256"] = hashlib.sha256(data).hexdigest()
    if len(data) != EXPECTED_EXE_SIZE or result["sha256"] != EXPECTED_EXE_SHA256:
        result["status"] = "exe_mismatch"
        return result
    try:
        pe = PEImage(data)
    except Exception as exc:  # noqa: BLE001
        result["status"] = "pe_error"
        result["error"] = str(exc)
        return result
    result["pe_image_base"] = f"0x{pe.image_base:x}"
    if pe.image_base != IMAGE_BASE:
        result["status"] = "pe_error"
        result["error"] = f"image base 0x{pe.image_base:x} != 0x{IMAGE_BASE:x}"
        return result

    groups: dict[str, dict[str, int]] = {}
    failures: list[dict[str, Any]] = []
    total = 0
    for group, anchors in ANCHORS.items():
        g_total = 0
        for va, kind, expected in anchors:
            total += 1
            g_total += 1
            try:
                actual = _check_anchor(pe, va, kind, expected)
                ok = actual == expected
                err = None if ok else f"expected {expected!r}, got {actual!r}"
            except Exception as exc:  # noqa: BLE001
                actual = None
                ok = False
                err = f"{type(exc).__name__}: {exc}"
            if not ok:
                failures.append({"group": group, "va": f"0x{va:x}", "kind": kind,
                                 "expected": expected, "actual": actual, "error": err})
        groups[group] = {"anchors": g_total}

    # Function table: pointer + name pointer + ascii name per entry.
    ft_total = 0
    for idx, (name_va, name, fn_va) in enumerate(FUNCTION_TABLE):
        entry_va = FUNCTION_TABLE_VA + idx * 16
        for va, kind, expected, label in (
            (entry_va, "qword", name_va, f"table[{idx}].name_ptr"),
            (name_va, "ascii", name, f"table[{idx}].name"),
            (entry_va + 8, "qword", fn_va, f"table[{idx}].fn"),
        ):
            total += 1
            ft_total += 1
            try:
                actual = _check_anchor(pe, va, kind, expected)
                ok = actual == expected
                err = None if ok else f"expected {expected!r}, got {actual!r}"
            except Exception as exc:  # noqa: BLE001
                ok = False
                actual = None
                err = f"{type(exc).__name__}: {exc}"
            if not ok:
                failures.append({"group": "function_table", "va": f"0x{va:x}",
                                 "kind": kind, "expected": expected,
                                 "actual": actual, "error": err, "label": label})
    groups["function_table"] = {"anchors": ft_total}

    digest_failures: list[dict[str, Any]] = []
    for label, va, size, expected in CODE_DIGESTS:
        try:
            actual = hashlib.sha256(pe.read(va, size)).hexdigest()
            if actual != expected:
                digest_failures.append({"label": label, "va": f"0x{va:x}", "length": size,
                                        "expected": expected, "actual": actual})
        except Exception as exc:  # noqa: BLE001
            digest_failures.append({"label": label, "va": f"0x{va:x}", "length": size,
                                    "expected": expected, "error": str(exc)})

    result["anchors_total"] = total
    result["anchors_failed"] = failures
    result["code_digests_total"] = len(CODE_DIGESTS)
    result["code_digests_failed"] = digest_failures
    result["groups"] = groups
    result["status"] = "ok" if not failures and not digest_failures else "anchor_mismatch"
    return result


# ---------------------------------------------------------------------------
# GVAS header / property codec (BCS_SystemSaveGame)
# ---------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class LoadPolicy:
    """GVAS container policy.

    HOST_POLICY is the port default (stricter than the observed exe loader):
    FileVersion == 3, UE4Version >= 522, UE5Version >= 1018, sanity bound 64.
    ORIGINAL_TOLERANT_POLICY mirrors p12 probe31 observations of the exe
    loader: FileVersion >= 3 all take the v3 layout and package minimums are
    not checked.  FileVersion < 3 is always refused (legacy UE4 branch not
    emitted by this build).
    """

    strict_file_version: bool = True
    max_file_version: int | None = 64
    strict_package_versions: bool = True


HOST_POLICY = LoadPolicy()
ORIGINAL_TOLERANT_POLICY = LoadPolicy(
    strict_file_version=False, max_file_version=None, strict_package_versions=False
)


@dataclasses.dataclass
class GvasHeader:
    magic: bytes = GVAS_MAGIC
    file_version: int = SAVE_FILE_VERSION
    ue4_version: int = UE4_VERSION
    ue5_version: int = UE5_VERSION
    engine_major: int = ENGINE_MAJOR
    engine_minor: int = ENGINE_MINOR
    engine_patch: int = ENGINE_PATCH
    engine_changelist: int = ENGINE_CHANGELIST
    engine_branch: FString = dataclasses.field(default_factory=lambda: FString.from_text(ENGINE_BRANCH))
    custom_version_format: int = CUSTOM_VERSION_FORMAT
    custom_versions: tuple[tuple[str, int], ...] = CUSTOM_VERSIONS
    class_name: FString = dataclasses.field(default_factory=lambda: FString.from_text(CLASS_SYSTEM_SAVEGAME))


def default_header() -> GvasHeader:
    return GvasHeader()


def serialize_header(header: GvasHeader) -> bytes:
    if header.magic != GVAS_MAGIC:
        raise CodecError("VALIDATION_FAILED", f"header magic must be {GVAS_MAGIC!r}")
    if header.file_version < 3:
        raise CodecError("UNSUPPORTED_VERSION", f"writer emits FileVersion 3, refusing {header.file_version}")
    if header.custom_version_format != CUSTOM_VERSION_FORMAT:
        raise CodecError("UNSUPPORTED_VERSION", "writer supports CustomVersionFormat 3 only")
    if not (0 <= header.engine_changelist <= 0xFFFFFFFF):
        raise CodecError("VALIDATION_FAILED", "EngineChangelist out of u32 range")
    for label, val in (("EngineMajor", header.engine_major), ("EngineMinor", header.engine_minor),
                       ("EnginePatch", header.engine_patch)):
        if not (0 <= val <= 0xFFFF):
            raise CodecError("VALIDATION_FAILED", f"{label} out of u16 range")
    if len(header.custom_versions) > MAX_CUSTOM_VERSIONS:
        raise CodecError("VALIDATION_FAILED", "custom version table too large")
    out = bytearray(header.magic)
    out += struct.pack("<i", header.file_version)
    out += struct.pack("<ii", header.ue4_version, header.ue5_version)
    out += struct.pack("<HHHI", header.engine_major, header.engine_minor,
                       header.engine_patch, header.engine_changelist)
    out += header.engine_branch.encode()
    out += struct.pack("<i", header.custom_version_format)
    out += struct.pack("<i", len(header.custom_versions))
    for guid_hex, version in header.custom_versions:
        try:
            guid = bytes.fromhex(guid_hex)
        except ValueError as exc:
            raise CodecError("VALIDATION_FAILED", f"bad custom version GUID {guid_hex!r}") from exc
        if len(guid) != 16:
            raise CodecError("VALIDATION_FAILED", f"custom version GUID must be 16 bytes: {guid_hex!r}")
        if not (-0x80000000 <= version <= 0x7FFFFFFF):
            raise CodecError("VALIDATION_FAILED", f"custom version number out of i32 range: {version}")
        out += guid + struct.pack("<i", version)
    out += header.class_name.encode()
    return bytes(out)


class _Reader:
    def __init__(self, data: bytes, label: str = "GVAS"):
        self.data = data
        self.pos = 0
        self.label = label

    def remaining(self) -> int:
        return len(self.data) - self.pos

    def read(self, n: int, what: str) -> bytes:
        if n < 0 or n > self.remaining():
            raise CodecError("PARSE_ERROR", f"truncated {what} at offset {self.pos} (need {n}, have {self.remaining()})")
        out = self.data[self.pos:self.pos + n]
        self.pos += n
        return out

    def u8(self, what: str) -> int:
        return self.read(1, what)[0]

    def i32(self, what: str) -> int:
        return struct.unpack("<i", self.read(4, what))[0]

    def fstring(self, what: str) -> FString:
        if self.pos + 4 > len(self.data):
            raise CodecError("PARSE_ERROR", f"truncated {what} length at offset {self.pos}")
        (n,) = struct.unpack_from("<i", self.data, self.pos)
        pos = self.pos + 4
        if n == 0:
            self.pos = pos
            return FString.empty()
        if n > 0:
            if n > len(self.data) - pos:
                raise CodecError("PARSE_ERROR", f"truncated {what} data at offset {pos}")
            raw = self.data[pos:pos + n]
            self.pos = pos + n
            return FString.decode(raw, False)
        units = -n
        if units > (len(self.data) - pos) // 2:
            raise CodecError("PARSE_ERROR", f"truncated UTF-16 {what} data at offset {pos}")
        raw = self.data[pos:pos + units * 2]
        self.pos = pos + units * 2
        return FString.decode(raw, True)


def parse_header(r: _Reader, policy: LoadPolicy = HOST_POLICY) -> GvasHeader:
    magic = r.read(4, "magic")
    if magic != GVAS_MAGIC:
        raise CodecError("INVALID_ENVELOPE", f"bad magic {magic!r} (expected {GVAS_MAGIC!r})")
    file_version = r.i32("FileVersion")
    if file_version < 3:
        raise CodecError("UNSUPPORTED_VERSION", f"FileVersion {file_version} older than recovered v3 layout")
    if policy.strict_file_version and file_version != SAVE_FILE_VERSION:
        raise CodecError("UNSUPPORTED_VERSION", f"FileVersion {file_version} refused by strict policy (expected 3)")
    if policy.max_file_version is not None and file_version > policy.max_file_version:
        raise CodecError("UNSUPPORTED_VERSION", f"FileVersion {file_version} exceeds sanity bound {policy.max_file_version}")
    ue4_version = r.i32("UE4Version")
    ue5_version = r.i32("UE5Version")
    if policy.strict_package_versions:
        if ue4_version < UE4_VERSION:
            raise CodecError("UNSUPPORTED_VERSION", f"UE4Version {ue4_version} below strict minimum {UE4_VERSION}")
        if ue5_version < UE5_VERSION:
            raise CodecError("UNSUPPORTED_VERSION", f"UE5Version {ue5_version} below strict minimum {UE5_VERSION}")
    engine_major, engine_minor, engine_patch, engine_changelist = struct.unpack(
        "<HHHI", r.read(10, "FEngineVersion")
    )
    engine_branch = r.fstring("EngineBranch")
    custom_version_format = r.i32("CustomVersionFormat")
    if custom_version_format != CUSTOM_VERSION_FORMAT:
        raise CodecError("UNSUPPORTED_VERSION", f"CustomVersionFormat {custom_version_format} not supported (only 3)")
    count = r.i32("CustomVersionCount")
    if count < 0 or count > MAX_CUSTOM_VERSIONS:
        raise CodecError("PARSE_ERROR", f"invalid CustomVersionCount {count}")
    if count * 20 > r.remaining():
        raise CodecError("PARSE_ERROR", f"custom version table truncated: count {count} needs {count * 20} bytes")
    custom_versions: list[tuple[str, int]] = []
    for _ in range(count):
        guid = r.read(16, "custom version GUID")
        version = r.i32("custom version number")
        custom_versions.append((guid.hex(), version))
    class_name = r.fstring("SaveGameClassName")
    return GvasHeader(
        magic=magic, file_version=file_version, ue4_version=ue4_version, ue5_version=ue5_version,
        engine_major=engine_major, engine_minor=engine_minor, engine_patch=engine_patch,
        engine_changelist=engine_changelist, engine_branch=engine_branch,
        custom_version_format=custom_version_format, custom_versions=tuple(custom_versions),
        class_name=class_name,
    )


@dataclasses.dataclass
class TypeNode:
    name: FString
    children: list["TypeNode"] = dataclasses.field(default_factory=list)

    def encode(self) -> bytes:
        if len(self.children) > MAX_TYPE_CHILDREN:
            raise CodecError("VALIDATION_FAILED", "type tree has too many children")
        out = bytearray(self.name.encode())
        out += struct.pack("<i", len(self.children))
        for child in self.children:
            out += child.encode()
        return bytes(out)


def _parse_type_node(r: _Reader, depth: int = 0) -> TypeNode:
    if depth > MAX_TYPE_DEPTH:
        raise CodecError("PARSE_ERROR", "type tree nesting exceeds limit")
    name = r.fstring("type name")
    count = r.i32("type child count")
    if count < 0 or count > MAX_TYPE_CHILDREN:
        raise CodecError("PARSE_ERROR", f"invalid type tree child count {count}")
    if count > r.remaining() // 8:
        raise CodecError("PARSE_ERROR", f"type tree child count {count} exceeds remaining input")
    children = [_parse_type_node(r, depth + 1) for _ in range(count)]
    return TypeNode(name, children)


@dataclasses.dataclass
class RawProperty:
    name: FString
    type_tree: TypeNode
    tag: int
    payload: bytes

    def encode(self) -> bytes:
        if not (0 <= self.tag <= 0xFF):
            raise CodecError("VALIDATION_FAILED", "property tag out of u8 range")
        out = bytearray(self.name.encode())
        out += self.type_tree.encode()
        out += struct.pack("<i", len(self.payload))
        out.append(self.tag)
        out += self.payload
        return bytes(out)


def _parse_property_list(r: _Reader) -> list[RawProperty]:
    props: list[RawProperty] = []
    seen: set[str] = set()
    while True:
        name = r.fstring("property name")
        if name.text == "None":
            return props
        if name.text in seen:
            raise CodecError("PARSE_ERROR", f"duplicate property name {name.text!r}")
        seen.add(name.text)
        tree = _parse_type_node(r)
        size = r.i32("property payload size")
        if size < 0 or size > r.remaining():
            raise CodecError("PARSE_ERROR", f"property {name.text!r} declares invalid payload size {size}")
        tag = r.u8("property tag")
        payload = r.read(size, f"property {name.text!r} payload")
        props.append(RawProperty(name, tree, tag, payload))


@dataclasses.dataclass
class SystemSaveDocument:
    """Typed view of BCS_SystemSaveGame.

    Defaults follow the writer's omit-default behaviour: SaveDataVersion=0 and
    CultureName="" are absent on the wire.  Unknown properties are preserved
    raw and re-emitted after the known properties (order of unknown props is
    preserved; interleaving with known props is canonicalized to known-first).

    Trailer = i32 GUID presence flag: 0 = EOF (nothing follows), 1 = 16-byte
    FGuid follows.  This matches agent-11's GVAS core finding (writer emits
    only 0/1; serializing path rejects >1 at 0x1412fd4a4..0x1412fd4ac); the
    post-class leading byte semantics remain undecoded and are preserved as-is.
    """

    header: GvasHeader = dataclasses.field(default_factory=default_header)
    leading_byte: int = 0
    save_data_version: int = 0
    culture_name: FString = dataclasses.field(default_factory=lambda: FString.empty())
    extra_properties: list[RawProperty] = dataclasses.field(default_factory=list)
    trailer_flag: int = 0
    trailer_guid: bytes = b""

    def serialize(self) -> bytes:
        if not (0 <= self.leading_byte <= 0xFF):
            raise CodecError("VALIDATION_FAILED", "leading byte out of u8 range")
        if self.trailer_flag not in (0, 1):
            raise CodecError("VALIDATION_FAILED", f"GUID presence flag must be 0 or 1, got {self.trailer_flag}")
        if self.trailer_flag == 0 and self.trailer_guid:
            raise CodecError("VALIDATION_FAILED", "trailer_guid set while trailer_flag is 0")
        if self.trailer_flag == 1 and len(self.trailer_guid) != 16:
            raise CodecError("VALIDATION_FAILED", f"trailer_guid must be 16 bytes when flag is 1, got {len(self.trailer_guid)}")
        out = bytearray(serialize_header(self.header))
        out.append(self.leading_byte)
        if self.save_data_version != 0:
            out += encode_int_property("SaveDataVersion", self.save_data_version).encode()
        if self.culture_name.raw:
            out += encode_str_property("CultureName", self.culture_name).encode()
        for prop in self.extra_properties:
            out += prop.encode()
        out += FString.from_text("None").encode()
        out += struct.pack("<i", self.trailer_flag)
        if self.trailer_flag == 1:
            out += self.trailer_guid
        return bytes(out)


def encode_int_property(name: str, value: int) -> RawProperty:
    if isinstance(value, bool) or not isinstance(value, int):
        raise CodecError("VALIDATION_FAILED", f"{name}: expected int, got {type(value).__name__}")
    if not (-0x80000000 <= value <= 0x7FFFFFFF):
        raise CodecError("VALIDATION_FAILED", f"{name}: int32 out of range: {value}")
    tree = TypeNode(FString.from_text("IntProperty"))
    return RawProperty(FString.from_text(name), tree, 0, struct.pack("<i", value))


def encode_str_property(name: str, value: FString) -> RawProperty:
    if not isinstance(value, FString):
        raise CodecError("VALIDATION_FAILED", f"{name}: expected FString")
    tree = TypeNode(FString.from_text("StrProperty"))
    return RawProperty(FString.from_text(name), tree, 0, value.encode())


def parse_system_save(data: bytes, policy: LoadPolicy = HOST_POLICY) -> SystemSaveDocument:
    """Parse a GVAS BCS_SystemSaveGame stream.

    This checks the container/header policy and structural integrity; the host
    SaveDataVersion range check is separate in validate_system_save().
    """
    r = _Reader(data, "GVAS stream")
    header = parse_header(r, policy)
    if header.class_name.text != CLASS_SYSTEM_SAVEGAME:
        raise CodecError("KIND_MISMATCH", f"expected class {CLASS_SYSTEM_SAVEGAME!r}, got {header.class_name.text!r}")
    leading = r.u8("post-class leading byte")
    props = _parse_property_list(r)
    if r.remaining() < 4:
        raise CodecError("PARSE_ERROR", f"missing GUID presence flag after None terminator ({r.remaining()} bytes left)")
    trailer_flag = r.i32("GUID presence flag")
    trailer_guid = b""
    if trailer_flag == 0:
        if r.remaining() != 0:
            raise CodecError("PARSE_ERROR", f"{r.remaining()} unexpected trailing bytes after flag-0 trailer")
    elif trailer_flag == 1:
        trailer_guid = r.read(16, "trailer FGuid")
        if r.remaining() != 0:
            raise CodecError("PARSE_ERROR", f"{r.remaining()} unexpected trailing bytes after GUID trailer")
    else:
        raise CodecError("PARSE_ERROR", f"invalid GUID presence flag {trailer_flag} (writer emits only 0/1)")
    version = 0
    culture = FString.empty()
    extras: list[RawProperty] = []
    for prop in props:
        pname = prop.name.text
        if pname == "SaveDataVersion":
            if (prop.type_tree.name.text != "IntProperty" or prop.type_tree.children or prop.tag != 0
                    or len(prop.payload) != 4):
                raise CodecError("KIND_MISMATCH", "SaveDataVersion must be tag-0 IntProperty payload of 4 bytes")
            version = struct.unpack("<i", prop.payload)[0]
        elif pname == "CultureName":
            if (prop.type_tree.name.text != "StrProperty" or prop.type_tree.children or prop.tag != 0):
                raise CodecError("KIND_MISMATCH", "CultureName must be tag-0 StrProperty")
            value, end = decode_fstring_at(prop.payload, 0)
            if end != len(prop.payload):
                raise CodecError("PARSE_ERROR", "CultureName StrProperty has trailing payload bytes")
            culture = value
        else:
            extras.append(prop)
    return SystemSaveDocument(header=header, leading_byte=leading, save_data_version=version,
                              culture_name=culture, extra_properties=extras,
                              trailer_flag=trailer_flag, trailer_guid=trailer_guid)


def validate_system_save(doc: SystemSaveDocument) -> SystemSaveDocument:
    """HOST-POLICY value validation for BCS_SystemSaveGame.

    Allowed SaveDataVersion range 0..3 (p12 host policy refusals: >3
    UNSUPPORTED_VERSION, <0 VALIDATION_FAILED).  CONFIRMED exe facts: the
    in-exe writers set SaveDataVersion=1 (Initialize path 0x144dbf86a and
    SaveSystemData helper 0x144dc1944); real captured SystemData.sav files
    show 3.  No exe-side upper-bound check on this field was located, so the
    0..3 gate is explicitly a port policy, not claimed original behaviour.
    """
    if doc.save_data_version > 3:
        raise CodecError("UNSUPPORTED_VERSION",
                         f"SaveDataVersion {doc.save_data_version} > host max 3 (writer sets 1; captures show 3)")
    if doc.save_data_version < 0:
        raise CodecError("VALIDATION_FAILED", f"SaveDataVersion {doc.save_data_version} is negative")
    return doc


def load_system_save(data: bytes, policy: LoadPolicy = HOST_POLICY, validate: bool = True) -> SystemSaveDocument:
    doc = parse_system_save(data, policy)
    if validate:
        validate_system_save(doc)
    return doc


# ---------------------------------------------------------------------------
# GameUserSettings.ini: LastWindowTitle section (lossless line-preserving host)
# ---------------------------------------------------------------------------

INI_SECTION = "/Script/Bacchus.BCS_UserSettingsSubsystem"
INI_KEY = "LastWindowTitle"


def _split_eol(line: str) -> tuple[str, str]:
    if line.endswith("\r\n"):
        return line[:-2], "\r\n"
    if line.endswith("\n"):
        return line[:-1], "\n"
    if line.endswith("\r"):
        return line[:-1], "\r"
    return line, ""


def _dominant_eol(text: str) -> str:
    crlf = text.count("\r\n")
    lf = text.count("\n") - crlf
    cr = text.count("\r") - crlf
    if crlf > 0 and crlf >= lf and crlf >= cr:
        return "\r\n"
    if lf > 0 and lf >= cr:
        return "\n"
    if cr > 0:
        return "\r"
    return "\r\n"


def _ini_line_info(line: str) -> tuple[str, str, str]:
    """Return (kind, name-or-key, value-or-section) without EOL."""
    content, _ = _split_eol(line)
    probe = content.lstrip("\ufeff").strip()
    if probe.startswith("[") and probe.endswith("]"):
        return "section", probe[1:-1], ""
    if not probe or probe[0] in (";", "#"):
        return "other", "", ""
    if "=" in content:
        key, _, val = content.partition("=")
        return "key", key.strip(), val
    return "other", "", ""


def decode_ini(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CodecError("VALIDATION_FAILED", f"INI text is not valid UTF-8: {exc}") from exc


def encode_ini(text: str) -> bytes:
    return text.encode("utf-8")


def get_last_window_title(text: str) -> str | None:
    """Return the LastWindowTitle value in the BCS section, else None."""
    in_target = False
    for line in text.splitlines(keepends=True):
        kind, name, value = _ini_line_info(line)
        if kind == "section":
            in_target = name.lower() == INI_SECTION.lower()
        elif kind == "key" and in_target and name.lower() == INI_KEY.lower():
            return value.strip()
    return None


def set_last_window_title(text: str, title: str) -> str:
    """Set LastWindowTitle, preserving all unrelated lines and EOL styles."""
    if not isinstance(title, str):
        raise CodecError("VALIDATION_FAILED", "title must be str")
    if "\r" in title or "\n" in title:
        raise CodecError("VALIDATION_FAILED", "title must not contain CR/LF (INI line injection refused)")
    nl = _dominant_eol(text)
    lines = text.splitlines(keepends=True)
    target_hdr = None
    target_end = len(lines)
    for i, line in enumerate(lines):
        kind, name, _ = _ini_line_info(line)
        if kind == "section":
            if target_hdr is not None:
                target_end = i
                break
            if name.lower() == INI_SECTION.lower():
                target_hdr = i
    if target_hdr is not None:
        for i in range(target_hdr + 1, target_end):
            kind, name, _ = _ini_line_info(lines[i])
            if kind == "key" and name.lower() == INI_KEY.lower():
                content, eol = _split_eol(lines[i])
                eq = content.find("=")
                lines[i] = content[:eq + 1] + title + eol
                return "".join(lines)
        header = lines[target_hdr]
        _hcontent, heol = _split_eol(header)
        if heol == "":
            lines[target_hdr] = header + nl
        lines.insert(target_hdr + 1, f"{INI_KEY}={title}{nl}")
        return "".join(lines)
    base = text
    if base and not base.endswith(("\n", "\r")):
        base += nl
    if base and not base.endswith(nl + nl):
        base += nl
    return base + f"[{INI_SECTION}]{nl}{INI_KEY}={title}{nl}"


def read_ini_title(data: bytes) -> str | None:
    return get_last_window_title(decode_ini(data))


def write_ini_title(data: bytes, title: str) -> bytes:
    return encode_ini(set_last_window_title(decode_ini(data), title))


# ---------------------------------------------------------------------------
# Deterministic test vectors
# ---------------------------------------------------------------------------

VECTOR_INI_REAL_SECTION = (
    b"[/Script/Bacchus.BCS_UserSettingsSubsystem]\r\n"
    b"LastWindowTitle=Drunken Goddess Reflux\r\n\r\n"
)


GUID_TRAILER_VECTOR = bytes.fromhex("000102030405060708090a0b0c0d0e0f")


def build_system_save(version: int = 0, culture: str = "",
                      extra_properties: list[RawProperty] | None = None,
                      trailer_flag: int = 0,
                      trailer_guid: bytes = b"") -> bytes:
    doc = SystemSaveDocument(
        save_data_version=version,
        culture_name=FString.from_text(culture),
        extra_properties=list(extra_properties or []),
        trailer_flag=trailer_flag,
        trailer_guid=trailer_guid,
    )
    return doc.serialize()


def build_vectors() -> dict[str, bytes]:
    return {
        # capture-identical p12 vectors (independently reproduced here)
        "bcs_system_default.sav": build_system_save(),
        "bcs_system_culture_v3_enus.sav": build_system_save(3, "en-US"),
        "bcs_system_v3_utf16_ja.sav": build_system_save(3, "日本語"),
        # agent-57 additional vectors
        "agent57_system_v1_enus.sav": build_system_save(1, "en-US"),
        "agent57_system_v1_noculture.sav": build_system_save(1, ""),
        "agent57_system_unknown_prop.sav": build_system_save(
            1, "en-US", [encode_int_property("ExtraFlag", 7)]
        ),
        "agent57_system_v4_newer.sav": build_system_save(4, "en-US"),
        # GUID presence flag=1 followed by a 16-byte FGuid (agent-11 GVAS rule)
        "agent57_system_guid_trailer.sav": build_system_save(
            1, "en-US", trailer_flag=1, trailer_guid=GUID_TRAILER_VECTOR
        ),
        "agent57_ini_real_section.ini": VECTOR_INI_REAL_SECTION,
        "agent57_ini_section_no_key.ini": (
            b"[/Script/Bacchus.BCS_UserSettingsSubsystem]\r\nSomeOtherKey=1\r\n\r\n"
        ),
        "agent57_ini_no_section.ini": (
            b"[ScalabilityGroups]\r\nsg.ResolutionQuality=100\r\n\r\n"
            b"[Script/Engine.GameUserSettings]\r\nbUseVSync=False\r\n"
        ),
        "agent57_ini_lf_section.ini": (
            b"[/Script/Bacchus.BCS_UserSettingsSubsystem]\n"
            b"LastWindowTitle=Drunken Goddess Reflux\n"
        ),
    }


def emit_vectors(directory: str | Path) -> dict[str, dict[str, Any]]:
    out_dir = Path(directory)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict[str, Any]] = {}
    for name, data in build_vectors().items():
        path = out_dir / name
        path.write_bytes(data)
        manifest[name] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    return manifest


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="p45 agent-57 BCS_SystemSaveGame / LastWindowTitle probe")
    ap.add_argument("--check", action="store_true", help="verify static anchors against the original exe")
    ap.add_argument("--exe", default=str(DEFAULT_EXE), help="path to shipping executable (never committed)")
    ap.add_argument("--require-exe", action="store_true", help="fail --check when the exe is missing")
    ap.add_argument("--emit-vectors", metavar="DIR", help="write deterministic .sav/.ini vectors to DIR")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = ap.parse_args(argv)
    if not args.check and not args.emit_vectors:
        ap.print_help()
        return 0
    result: dict[str, Any] = {}
    rc = 0
    if args.check:
        exe_result = check_exe_anchors(args.exe)
        result["exe_check"] = exe_result
        status = exe_result["status"]
        if status == "exe_missing":
            if args.require_exe:
                rc = 1
        elif status != "ok":
            rc = 1
    if args.emit_vectors:
        result["vectors"] = emit_vectors(args.emit_vectors)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return rc
    if args.check:
        ec = result["exe_check"]
        status = ec["status"]
        if status == "exe_missing":
            print(f"EXE CHECK {'FAILED' if args.require_exe else 'SKIPPED'}: exe not found at {ec['exe_path']}")
        elif status == "exe_mismatch":
            print(f"EXE CHECK FAILED: size={ec.get('size')} sha256={ec.get('sha256')}")
            print(f"  expected size={EXPECTED_EXE_SIZE} sha256={EXPECTED_EXE_SHA256}")
        elif status == "pe_error":
            print(f"EXE CHECK FAILED: {ec.get('error')}")
        else:
            print(f"EXE CHECK {status.upper()}: anchors={ec['anchors_total']} "
                  f"failed={len(ec['anchors_failed'])} code_digests={ec['code_digests_total']} "
                  f"digest_failed={len(ec['code_digests_failed'])} sha256={ec['sha256'][:16]}...")
            for fail in ec["anchors_failed"][:25]:
                print(f"  ANCHOR FAIL {fail['group']} {fail['va']} {fail['kind']}: {fail.get('error')}")
            for fail in ec["code_digests_failed"][:25]:
                print(f"  DIGEST FAIL {fail['label']} {fail['va']}: {fail.get('error') or fail.get('actual')}")
    if args.emit_vectors:
        print(f"VECTORS WRITTEN: {args.emit_vectors}")
        for name, info in result["vectors"].items():
            print(f"  {name} {info['size']} {info['sha256']}")
    return rc


if __name__ == "__main__":
    sys.exit(main())



